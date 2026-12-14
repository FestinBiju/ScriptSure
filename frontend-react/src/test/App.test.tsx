import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiException, decodeBase64Bytes, type PhiApiClient, type ProcessableDocument } from '../api';
import { App } from '../App';
import type { HealthResponse, MaskResult } from '../types';

const SAMPLE_PNG_BASE64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC';

function makeResult(overrides?: Partial<MaskResult>): MaskResult {
  return {
    image: decodeBase64Bytes(SAMPLE_PNG_BASE64),
    text: 'Patient name: Example',
    maskedText: 'Patient name: [NAME]',
    entities: [{ kind: 'NAME', text: 'Example' }],
    warnings: [],
    milliseconds: 100,
    width: 1,
    height: 1,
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
  requests: string[] = [];
  responses: Array<Deferred<MaskResult>> = [];

  async health(): Promise<HealthResponse> {
    if (this.status === 'offline') {
      throw new ApiException('Backend unavailable');
    }
    return { status: this.status };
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

    const input = screen.getByTestId('file-input') as HTMLInputElement;
    fireEvent.change(input, {
      target: { files: [makeFile('first.png'), makeFile('second.png')] },
    });
    await flushMicrotasks();

    expect(api.requests).toEqual(['first.png']);
    expect(screen.getByText('Processing 1 of 2…')).toBeInTheDocument();

    // A 5s health poll while already processing must not start a duplicate call.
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

  it('loads the bundled example and shows handwriting reviews except on Masked text tab', async () => {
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
    fireEvent.click(screen.getByRole('button', { name: /Check handwriting \(2\)/i }));
    expect(screen.getByText('Date · kept visible')).toBeInTheDocument();
    expect(screen.getByText('Name · masked')).toBeInTheDocument();
    expect(screen.getByText('25/4/2024')).toBeInTheDocument();
    expect(screen.getByText('First reading: 251412024')).toBeInTheDocument();
    expect(screen.getByText('Other readings: John')).toBeInTheDocument();

    // Switching to Masked text must hide Check handwriting because it holds unmasked names.
    fireEvent.click(screen.getByRole('tab', { name: 'Masked text' }));
    expect(screen.queryByText('Check handwriting (2)')).not.toBeInTheDocument();
    expect(screen.getByText('Patient name: [NAME]')).toBeInTheDocument();
  });
});
