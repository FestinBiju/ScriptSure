import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiException, decodeBase64Bytes, type PhiApiClient, type ProcessableDocument } from '../api';
import { App } from '../App';
import * as imageEditor from '../imageEditor';
import type { HealthResponse, MaskResult } from '../types';

const SAMPLE_PNG_BASE64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC';

function makeResult(overrides?: Partial<MaskResult>): MaskResult {
  return {
    image: decodeBase64Bytes(SAMPLE_PNG_BASE64),
    maskHistory: [],
    text: 'Patient name: Example',
    rawText: 'Patient name: Example',
    maskedText: 'Patient name: [NAME]',
    entities: [{ kind: 'NAME', text: 'Example', source: 'field' }],
    regions: [{ kind: 'NAME', box: [10, 10, 40, 20], scope: 'word' }],
    warnings: [],
    milliseconds: 100,
    lowConfidenceLines: 0,
    width: 100,
    height: 100,
    handwritingReviews: [],
    manualMasks: 0,
    ...overrides,
  };
}

interface Deferred<T> {
  promise: Promise<T>;
  resolve: (value: T) => void;
  reject: (reason?: unknown) => void;
}

function createDeferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

class MockPhiApi implements PhiApiClient {
  status: string = 'ready';
  model: string = 'PP-OCRv6 small';
  requests: string[] = [];
  responses: Array<Deferred<MaskResult>> = [];

  async health(): Promise<HealthResponse> {
    if (this.status === 'offline') {
      throw new ApiException('Backend unavailable');
    }
    return { status: this.status, model: this.model };
  }

  process(document: ProcessableDocument): Promise<MaskResult> {
    this.requests.push(document.name);
    const deferred = createDeferred<MaskResult>();
    this.responses.push(deferred);
    return deferred.promise;
  }
}

function makeFile(name: string, type = 'image/png', sizeBytes?: number): File {
  const file = new File(['png-bytes'], name, { type });
  if (sizeBytes !== undefined) {
    Object.defineProperty(file, 'size', { value: sizeBytes });
  }
  return file;
}

async function flushMicrotasks() {
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

describe('App', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('processes uploads sequentially and avoids duplicate polling requests', async () => {
    const api = new MockPhiApi();
    render(<App api={api} />);
    await flushMicrotasks();

    expect(screen.getByText('Ready: PP-OCRv6 small')).toBeInTheDocument();

    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, {
      target: { files: [makeFile('first.png'), makeFile('second.png')] },
    });
    await flushMicrotasks();

    expect(api.requests).toEqual(['first.png']);
    expect(screen.getByText('Processing 1 of 2…')).toBeInTheDocument();

    await act(async () => {
      vi.advanceTimersByTime(5_000);
    });
    await flushMicrotasks();
    expect(api.requests).toEqual(['first.png']);

    api.responses[0].resolve(makeResult());
    await flushMicrotasks();
    expect(api.requests).toEqual(['first.png', 'second.png']);
    expect(screen.getByText('Processing 2 of 2…')).toBeInTheDocument();

    api.responses[1].resolve(makeResult());
    await flushMicrotasks();
    expect(screen.getAllByText('Processed')).toHaveLength(2);

    fireEvent.change(input, { target: { files: [makeFile('third.png')] } });
    await flushMicrotasks();
    expect(api.requests).toEqual(['first.png', 'second.png', 'third.png']);

    api.responses[2].resolve(makeResult());
    await flushMicrotasks();
    expect(screen.getByText('Download all (3)')).toBeInTheDocument();
  });

  it.each(['loading', 'offline'])('waits while %s and starts once ready', async (initialStatus) => {
    const api = new MockPhiApi();
    api.status = initialStatus;
    render(<App api={api} />);
    await flushMicrotasks();

    const input = screen.getByTestId('file-input');
    fireEvent.change(input, { target: { files: [makeFile('waiting.png')] } });
    await flushMicrotasks();

    expect(api.requests).toEqual([]);
    expect(screen.getByText('Queued')).toBeInTheDocument();

    api.status = 'ready';
    await act(async () => {
      vi.advanceTimersByTime(5_000);
    });
    await flushMicrotasks();

    expect(api.requests).toEqual(['waiting.png']);
    api.responses[0].resolve(makeResult());
    await flushMicrotasks();
    expect(screen.getByText('Processed')).toBeInTheDocument();
  });

  it('continues queue on error and supports Retry failed images', async () => {
    const api = new MockPhiApi();
    render(<App api={api} />);
    await flushMicrotasks();

    const input = screen.getByTestId('file-input');
    fireEvent.change(input, {
      target: { files: [makeFile('failed.png'), makeFile('good.png')] },
    });
    await flushMicrotasks();

    api.responses[0].reject(new ApiException('Please retry this image.'));
    await flushMicrotasks();
    expect(api.requests).toEqual(['failed.png', 'good.png']);

    api.responses[1].resolve(makeResult());
    await flushMicrotasks();

    const retryButton = screen.getByRole('button', { name: /Retry failed images/i });
    expect(retryButton).toBeInTheDocument();

    fireEvent.click(retryButton);
    await flushMicrotasks();
    expect(api.requests).toEqual(['failed.png', 'good.png', 'failed.png']);

    api.responses[2].resolve(makeResult());
    await flushMicrotasks();
    expect(screen.queryByRole('button', { name: /Retry failed images/i })).not.toBeInTheDocument();
    expect(screen.getAllByText('Processed')).toHaveLength(2);
  });

  it('rejects oversized and unsupported files while processing valid ones', async () => {
    const api = new MockPhiApi();
    render(<App api={api} />);
    await flushMicrotasks();

    const input = screen.getByTestId('file-input');
    fireEvent.change(input, {
      target: {
        files: [
          makeFile('large.png', 'image/png', 16 * 1024 * 1024),
          makeFile('notes.pdf', 'application/pdf', 100),
          makeFile('valid.png', 'image/png', 100),
        ],
      },
    });
    await flushMicrotasks();

    expect(api.requests).toEqual(['valid.png']);
    expect(screen.getByText(/large\.png: choose an image smaller than 15 MB\./)).toBeInTheDocument();
    expect(screen.getByText(/notes\.pdf: use a PNG, JPEG, or WebP image\./)).toBeInTheDocument();

    api.responses[0].resolve(makeResult());
    await flushMicrotasks();
    expect(screen.getByText('Processed')).toBeInTheDocument();
  });

  it('loads example, filters PHI categories, toggles bounds, and hides handwriting on Masked text', async () => {
    vi.useRealTimers();
    const api = new MockPhiApi();
    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValue(new Response(new Blob(['example'], { type: 'image/png' }), { status: 200 }));

    render(<App api={api} />);

    fireEvent.click(screen.getByRole('button', { name: 'Try an example' }));
    await waitFor(() => expect(api.requests).toEqual(['example.png']));
    expect(fetchSpy).toHaveBeenCalledWith('/example.png');

    api.responses[0].resolve(
      makeResult({
        entities: [
          { kind: 'NAME', text: 'Alex Morgan', source: 'field' },
          { kind: 'GEOGRAPHIC', text: 'Springfield', source: 'field' },
        ],
        handwritingReviews: [
          {
            kind: 'DATE',
            original: '251412024',
            reading: '25/4/2024',
            alternatives: [],
            applied: true,
            reason: 'Date separators were inferred.',
          },
          {
            kind: 'NAME',
            original: 'Jahn',
            reading: 'Jahn',
            alternatives: ['John'],
            applied: false,
            reason: 'Readers disagree.',
          },
        ],
      }),
    );

    await screen.findByText('Check handwriting (2)');

    // Filter PHI entities by category.
    fireEvent.click(screen.getByRole('button', { name: 'Location (1)' }));
    expect(screen.getByText('Springfield')).toBeInTheDocument();
    expect(screen.queryByText('Alex Morgan')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'All (2)' }));
    expect(screen.getByText('Alex Morgan')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Check handwriting \(2\)/i }));
    expect(screen.getByText('Date · kept visible')).toBeInTheDocument();
    expect(screen.getByText('Name · masked')).toBeInTheDocument();
    expect(screen.getByText('25/4/2024')).toBeInTheDocument();
    expect(screen.getByText('First reading: 251412024')).toBeInTheDocument();
    expect(screen.getByText('Other readings: John')).toBeInTheDocument();

    const boundsBtn = screen.getByRole('button', { name: /Mask bounds/i });
    fireEvent.click(boundsBtn);
    expect(boundsBtn).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTitle('Name (word mask)')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Add mask' }));
    const editor = screen.getByRole('application');
    expect(screen.getByRole('button', { name: 'Done adding masks' })).toBeInTheDocument();
    fireEvent.keyDown(editor, { key: 'Escape' });
    expect(screen.getByRole('button', { name: 'Add mask' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Masked text' }));
    expect(screen.queryByText('Check handwriting (2)')).not.toBeInTheDocument();
    expect(screen.getByText('[NAME]')).toBeInTheDocument();
  });

  it('applies manual mask via pointer drag or keyboard box and allows undoing it', async () => {
    vi.useRealTimers();
    const api = new MockPhiApi();
    const maskedBytes = new Uint8Array([9, 8, 7]);
    const maskSpy = vi.spyOn(imageEditor, 'applyPixelMask').mockResolvedValue(maskedBytes);

    render(<App api={api} />);
    const input = screen.getByTestId('file-input');
    fireEvent.change(input, { target: { files: [makeFile('scan.png')] } });

    await waitFor(() => expect(api.responses).toHaveLength(1));
    api.responses[0].resolve(makeResult());

    await screen.findByRole('button', { name: 'Add mask' });
    fireEvent.click(screen.getByRole('button', { name: 'Add mask' }));

    // Keyboard mask placement alternative.
    fireEvent.click(screen.getByRole('button', { name: 'Keyboard box' }));
    const stage = screen.getByRole('application');
    fireEvent.keyDown(stage, { key: 'ArrowRight' });
    fireEvent.click(screen.getByRole('button', { name: 'Apply box' }));

    await screen.findByText('1 manual mask(s)');
    expect(maskSpy).toHaveBeenCalledTimes(1);

    const undoBtn = screen.getByRole('button', { name: 'Undo mask' });
    fireEvent.click(undoBtn);
    expect(screen.queryByText('1 manual mask(s)')).not.toBeInTheDocument();

    // Pointer drag mask.
    vi.spyOn(stage, 'getBoundingClientRect').mockReturnValue({
      left: 0,
      top: 0,
      width: 200,
      height: 200,
      right: 200,
      bottom: 200,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    });

    fireEvent.pointerDown(stage, { clientX: 20, clientY: 20, pointerId: 1 });
    fireEvent.pointerMove(stage, { clientX: 120, clientY: 120, pointerId: 1 });
    fireEvent.pointerUp(stage, { clientX: 120, clientY: 120, pointerId: 1 });

    await screen.findByText('1 manual mask(s)');
  });
});
