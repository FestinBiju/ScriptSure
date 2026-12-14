import { describe, expect, it, vi } from 'vitest';
import { ApiException, PhiApi } from '../api';
import { exportName } from '../download';

describe('PhiApi', () => {
  it('resolves relative and absolute endpoints', () => {
    const sameOrigin = new PhiApi({ baseUrl: '' });
    expect(sameOrigin.endpoint('/api/health')).toBe('/api/health');

    const separate = new PhiApi({ baseUrl: 'http://127.0.0.1:8000/' });
    expect(separate.endpoint('/api/process')).toBe('http://127.0.0.1:8000/api/process');
  });

  it('throws ApiException on partial-batch document error', async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          documents: [{ status: 'error', error: 'Invalid image' }],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );
    const api = new PhiApi({ baseUrl: 'http://localhost', fetchImpl: mockFetch });
    await expect(
      api.process({ name: 'bad.png', file: new Blob(['bad'], { type: 'image/png' }) }),
    ).rejects.toThrowError(new ApiException('Invalid image'));
  });

  it('throws ApiException with server detail on non-200 response', async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'The backend is busy. Please retry shortly.' }), {
        status: 429,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    const api = new PhiApi({ baseUrl: 'http://localhost', fetchImpl: mockFetch });
    await expect(
      api.process({ name: 'scan.png', file: new Blob(['ok'], { type: 'image/png' }) }),
    ).rejects.toThrowError('The backend is busy. Please retry shortly.');
  });

  it('parses masked image, entities, and handwriting reviews', async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          model: 'PP-OCRv6 small',
          documents: [
            {
              status: 'needs_review',
              extracted_text: 'Patient name: Alex Morgan',
              masked_text: 'Patient name: [NAME]',
              entities: [{ kind: 'NAME', text: 'Alex Morgan', start: 14, end: 25, source: 'field' }],
              warnings: ['Review automatic masks before sharing.'],
              processing_ms: 420,
              width: 1,
              height: 1,
              masked_image_base64: 'AQID',
              handwriting_reviews: [
                {
                  kind: 'DATE',
                  original: '251412024',
                  reading: '25/4/2024',
                  alternatives: [],
                  applied: true,
                  reason: 'Date separators were inferred.',
                },
              ],
            },
          ],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );
    const api = new PhiApi({ baseUrl: '', fetchImpl: mockFetch });
    const result = await api.process({
      name: 'scan.png',
      file: new Blob(['ok'], { type: 'image/png' }),
    });
    expect(Array.from(result.image)).toEqual([1, 2, 3]);
    expect(result.entities).toHaveLength(1);
    expect(result.handwritingReviews[0].reading).toBe('25/4/2024');
  });

  it('formats neutral export filenames', () => {
    expect(exportName(0)).toBe('document-001-masked.png');
    expect(exportName(9)).toBe('document-010-masked.png');
  });
});
