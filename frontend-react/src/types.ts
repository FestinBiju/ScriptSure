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

export interface RedactedRegion {
  kind: PhiKind | string;
  box: [number, number, number, number];
  scope: 'word' | 'line';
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
  maskHistory: Uint8Array[];
  text: string;
  rawText: string;
  maskedText: string;
  entities: PhiEntity[];
  regions: RedactedRegion[];
  warnings: string[];
  milliseconds: number;
  lowConfidenceLines: number;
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

export function entitySourceLabel(source?: string): string | null {
  switch (source) {
    case 'patient-form':
      return 'Form field';
    case 'field':
      return 'Labeled field';
    case 'identifier-field':
      return 'ID field';
    case 'ssn-pattern':
      return 'SSN pattern';
    case 'phone-number':
    case 'pattern':
      return 'Pattern match';
    case 'postal-line':
      return 'Postal line';
    case 'ner':
      return 'NER context';
    default:
      return source ?? null;
  }
}
