export type UploadStatus = 'queued' | 'processing' | 'complete' | 'error';

export type PhiKind = 'NAME' | 'GEOGRAPHIC' | 'DATE' | 'PHONE' | 'SSN' | 'IDENTIFIER';

export type HealthStatus = 'checking' | 'loading' | 'ready' | 'error' | 'offline';

export interface PhiEntity {
  kind: PhiKind | string;
  text: string;
  start?: number;
  end?: number;
  source?: string;
}

export interface HandwritingReview {
  kind: 'NAME' | 'DATE' | string;
  original: string;
  reading: string;
  alternatives: string[];
  applied: boolean;
  reason: string;
}

export interface MaskResult {
  image: Uint8Array;
  text: string;
  maskedText: string;
  entities: PhiEntity[];
  warnings: string[];
  milliseconds: number;
  width: number;
  height: number;
  handwritingReviews: HandwritingReview[];
  manualMasks: number;
}

export interface UploadDocument {
  id: string;
  name: string;
  file: Blob;
  size: number;
  status: UploadStatus;
  result?: MaskResult;
  error?: string;
}

export interface HealthResponse {
  status: string;
  model?: string;
  language?: string;
  max_files?: number;
  max_file_bytes?: number;
}

export function entityLabel(kind: string): string {
  switch (kind) {
    case 'NAME':
      return 'Name';
    case 'GEOGRAPHIC':
      return 'Location';
    case 'DATE':
      return 'Date';
    case 'PHONE':
      return 'Phone';
    case 'SSN':
      return 'SSN';
    case 'IDENTIFIER':
      return 'Patient ID';
    default:
      return kind;
  }
}
