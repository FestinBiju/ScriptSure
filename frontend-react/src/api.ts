import type {
  HandwritingReview,
  HealthResponse,
  MaskResult,
  PhiEntity,
  RedactedRegion,
} from './types';

export class ApiException extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'ApiException';
  }
}

export interface ProcessableDocument {
  name: string;
  file: Blob;
}

export interface PhiApiClient {
  health(): Promise<HealthResponse>;
  process(document: ProcessableDocument): Promise<MaskResult>;
}

interface RawDocumentResult {
  status: string;
  error?: string | null;
  extracted_text: string;
  raw_extracted_text?: string;
  masked_text: string;
  entities: PhiEntity[];
  regions?: RedactedRegion[];
  warnings: string[];
  processing_ms: number;
  low_confidence_lines?: number;
  width: number;
  height: number;
  masked_image_base64: string;
  handwriting_reviews?: HandwritingReview[];
}

export function decodeBase64Bytes(base64: string): Uint8Array {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

export function encodeBytesToDataUrl(bytes: Uint8Array, mimeType = 'image/png'): string {
  let binary = '';
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return `data:${mimeType};base64,${btoa(binary)}`;
}

async function fetchWithTimeout(
  fetchImpl: typeof fetch,
  input: RequestInfo | URL,
  init: RequestInit,
  timeoutMs: number,
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetchImpl(input, { ...init, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

export class PhiApi implements PhiApiClient {
  readonly baseUrl: string;
  private readonly fetchImpl: typeof fetch;

  constructor(options?: { baseUrl?: string; fetchImpl?: typeof fetch }) {
    this.baseUrl = options?.baseUrl ?? import.meta.env.VITE_API_BASE_URL ?? '';
    this.fetchImpl = options?.fetchImpl ?? ((input, init) => globalThis.fetch(input, init));
  }

  endpoint(path: string): string {
    if (!this.baseUrl) {
      return path;
    }
    return `${this.baseUrl.replace(/\/$/, '')}${path}`;
  }

  async health(): Promise<HealthResponse> {
    const response = await fetchWithTimeout(
      this.fetchImpl,
      this.endpoint('/api/health'),
      { method: 'GET' },
      8_000,
    );
    return (await response.json()) as HealthResponse;
  }

  async process(document: ProcessableDocument): Promise<MaskResult> {
    const form = new FormData();
    form.append('files', document.file, document.name);

    let response: Response;
    try {
      response = await fetchWithTimeout(
        this.fetchImpl,
        this.endpoint('/api/process'),
        { method: 'POST', body: form },
        180_000,
      );
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') {
        throw new ApiException('Processing took too long. Try a smaller image or retry.');
      }
      throw new ApiException('Cannot reach the backend. Check that it is running and retry.');
    }

    let json: Record<string, unknown>;
    try {
      json = (await response.json()) as Record<string, unknown>;
    } catch {
      throw new ApiException(
        'The backend returned an unexpected response. Check its URL and retry.',
      );
    }

    if (!response.ok) {
      const detail = json.detail;
      throw new ApiException(
        typeof detail === 'string'
          ? detail
          : 'The backend could not process this image. Please retry.',
      );
    }

    const docs = json.documents;
    if (!Array.isArray(docs) || docs.length !== 1) {
      throw new ApiException(
        'The backend returned an unexpected response. Check its URL and retry.',
      );
    }

    const result = docs[0] as RawDocumentResult;
    if (result.status === 'error') {
      throw new ApiException(result.error ?? 'Processing failed. Please retry.');
    }

    return {
      image: decodeBase64Bytes(result.masked_image_base64),
      maskHistory: [],
      text: result.extracted_text,
      rawText: result.raw_extracted_text ?? result.extracted_text,
      maskedText: result.masked_text,
      entities: result.entities,
      regions: result.regions ?? [],
      warnings: result.warnings,
      milliseconds: result.processing_ms,
      lowConfidenceLines: result.low_confidence_lines ?? 0,
      width: result.width,
      height: result.height,
      handwritingReviews: result.handwriting_reviews ?? [],
      manualMasks: 0,
    };
  }
}
