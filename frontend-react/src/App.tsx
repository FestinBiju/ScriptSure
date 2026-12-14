import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Download,
  FileUp,
  Hourglass,
  Image as ImageIcon,
  ImagePlus,
  RefreshCw,
  X,
} from 'lucide-react';
import { ApiException, PhiApi, type PhiApiClient } from './api';
import { buildZipArchive, downloadBytes, exportName } from './download';
import { ResultView } from './components/ResultView';
import type { HealthStatus, UploadDocument } from './types';

const MAX_FILES = 20;
const MAX_FILE_BYTES = 15 * 1024 * 1024;
const MAX_BATCH_BYTES = 80 * 1024 * 1024;
const ALLOWED_EXTENSIONS = new Set(['png', 'jpg', 'jpeg', 'webp']);

interface AppProps {
  api?: PhiApiClient;
}

function nextDocumentId(indexSeed: number): string {
  return `doc-${Date.now()}-${indexSeed}-${Math.random().toString(36).slice(2, 7)}`;
}

function fileExtension(name: string): string {
  const idx = name.lastIndexOf('.');
  return idx >= 0 ? name.slice(idx + 1).toLowerCase() : '';
}

function healthText(status: HealthStatus): string {
  switch (status) {
    case 'loading':
      return 'Loading OCR models…';
    case 'checking':
      return 'Connecting to backend…';
    case 'error':
      return 'Model setup failed';
    default:
      return 'Backend unavailable';
  }
}

export function App({ api: injectedApi }: AppProps) {
  const api = useMemo(() => injectedApi ?? new PhiApi(), [injectedApi]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [documents, setDocuments] = useState<UploadDocument[]>([]);
  const [health, setHealth] = useState<HealthStatus>('checking');
  const [processing, setProcessing] = useState(false);
  const [picking, setPicking] = useState(false);
  const [savingMask, setSavingMask] = useState(false);
  const [selected, setSelected] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);

  const documentsRef = useRef(documents);
  documentsRef.current = documents;
  const healthRef = useRef(health);
  healthRef.current = health;
  const processingRef = useRef(processing);
  processingRef.current = processing;
  const pickingRef = useRef(picking);
  pickingRef.current = picking;
  const savingMaskRef = useRef(savingMask);
  savingMaskRef.current = savingMask;
  const checkingHealthRef = useRef(false);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const processDocuments = useCallback(async () => {
    if (
      !mountedRef.current ||
      processingRef.current ||
      pickingRef.current ||
      savingMaskRef.current ||
      healthRef.current !== 'ready'
    ) {
      return;
    }

    if (!documentsRef.current.some((doc) => doc.status === 'queued')) {
      return;
    }

    processingRef.current = true;
    setProcessing(true);

    try {
      while (mountedRef.current) {
        const nextDoc = documentsRef.current.find((doc) => doc.status === 'queued');
        if (!nextDoc) break;

        setDocuments((prev) =>
          prev.map((doc) =>
            doc.id === nextDoc.id ? { ...doc, status: 'processing', error: undefined } : doc,
          ),
        );

        try {
          const result = await api.process({ name: nextDoc.name, file: nextDoc.file });
          if (!mountedRef.current) return;
          setDocuments((prev) => {
            const updated = prev.map((doc) =>
              doc.id === nextDoc.id ? { ...doc, status: 'complete' as const, result } : doc,
            );
            const completedIdx = updated.findIndex((doc) => doc.id === nextDoc.id);
            if (completedIdx >= 0) setSelected(completedIdx);
            return updated;
          });
        } catch (error) {
          if (!mountedRef.current) return;
          const message =
            error instanceof ApiException ? error.message : 'Processing failed. Please retry.';
          setDocuments((prev) =>
            prev.map((doc) =>
              doc.id === nextDoc.id ? { ...doc, status: 'error', error: message } : doc,
            ),
          );
        }
      }
    } finally {
      processingRef.current = false;
      if (mountedRef.current) {
        setProcessing(false);
      }
    }
  }, [api]);

  const checkHealth = useCallback(async () => {
    if (checkingHealthRef.current) return;
    checkingHealthRef.current = true;
    try {
      const result = await api.health();
      if (mountedRef.current) {
        const nextStatus = (result.status as HealthStatus) || 'error';
        healthRef.current = nextStatus;
        setHealth(nextStatus);
      }
    } catch {
      if (mountedRef.current) {
        healthRef.current = 'offline';
        setHealth('offline');
      }
    } finally {
      checkingHealthRef.current = false;
    }
    void processDocuments();
  }, [api, processDocuments]);

  useEffect(() => {
    void checkHealth();
    const timer = setInterval(() => {
      void checkHealth();
    }, 5_000);
    return () => clearInterval(timer);
  }, [checkHealth]);

  useEffect(() => {
    if (health === 'ready' && documents.some((doc) => doc.status === 'queued')) {
      void processDocuments();
    }
  }, [documents, health, processDocuments]);

  function handleChooseFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    if (processing || picking || savingMask || documents.length >= MAX_FILES) return;

    const files = Array.from(fileList);
    const rejected: string[] = [];
    const accepted: UploadDocument[] = [];
    let totalBytes = documents.reduce((sum, doc) => sum + doc.size, 0);

    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      if (documents.length + accepted.length >= MAX_FILES) {
        rejected.push('You can add up to 20 images.');
        break;
      }
      if (!ALLOWED_EXTENSIONS.has(fileExtension(file.name))) {
        rejected.push(`${file.name}: use a PNG, JPEG, or WebP image.`);
        continue;
      }
      if (file.size > MAX_FILE_BYTES) {
        rejected.push(`${file.name}: choose an image smaller than 15 MB.`);
        continue;
      }
      if (totalBytes + file.size > MAX_BATCH_BYTES) {
        rejected.push('The batch must be smaller than 80 MB.');
        break;
      }
      accepted.push({
        id: nextDocumentId(i),
        name: file.name,
        file,
        size: file.size,
        status: 'queued',
      });
      totalBytes += file.size;
    }

    setDocuments((prev) => [...prev, ...accepted]);
    setNotice(rejected.length === 0 ? null : rejected.join('\n'));
  }

  async function handleLoadExample() {
    if (processing || picking || savingMask || documents.length > 0) return;
    setPicking(true);
    pickingRef.current = true;
    try {
      const response = await fetch('/example.png');
      if (!response.ok) {
        throw new Error('Could not load example.png');
      }
      const blob = await response.blob();
      if (!mountedRef.current) return;
      const doc: UploadDocument = {
        id: nextDocumentId(0),
        name: 'example.png',
        file: blob,
        size: blob.size,
        status: 'queued',
      };
      setDocuments((prev) => {
        const next = [...prev, doc];
        setSelected(next.length - 1);
        return next;
      });
      setNotice(null);
    } catch {
      if (mountedRef.current) {
        setNotice('Could not load the example. Please choose an image.');
      }
    } finally {
      pickingRef.current = false;
      if (mountedRef.current) {
        setPicking(false);
        void processDocuments();
      }
    }
  }

  function handleRetryFailed() {
    setDocuments((prev) =>
      prev.map((doc) =>
        doc.status === 'error' ? { ...doc, status: 'queued', error: undefined } : doc,
      ),
    );
  }

  async function handleDownloadAll() {
    const completedItems = documents
      .map((doc, index) =>
        doc.result ? { filename: exportName(index), bytes: doc.result.image } : null,
      )
      .filter((item): item is { filename: string; bytes: Uint8Array } => item !== null);
    if (completedItems.length === 0) return;
    const zipBytes = await buildZipArchive(completedItems);
    downloadBytes(zipBytes, 'masked-documents.zip', 'application/zip');
  }

  function handleMaskApplied(docId: string, bytes: Uint8Array) {
    setDocuments((prev) =>
      prev.map((doc) =>
        doc.id === docId && doc.result
          ? {
              ...doc,
              result: {
                ...doc.result,
                image: bytes,
                manualMasks: doc.result.manualMasks + 1,
              },
            }
          : doc,
      ),
    );
  }

  const completed = documents.filter((doc) => doc.status === 'complete').length;
  const attempted = documents.filter(
    (doc) => doc.status === 'complete' || doc.status === 'error',
  ).length;
  const hasFailed = documents.some((doc) => doc.status === 'error');
  const clampedSelected =
    documents.length === 0 ? 0 : Math.min(Math.max(selected, 0), documents.length - 1);
  const active = documents.length === 0 ? null : documents[clampedSelected];

  return (
    <main className="page">
      <div className="container">
        <h1 className="app-title">ScriptSure</h1>
        <p className="app-subtitle">Remove patient information from medical images.</p>

        <div className="steps" aria-label="Workflow steps">
          <StepLabel number="1" label="Upload images" active={!processing && completed === 0} />
          <StepLabel number="2" label="Extract & mask" active={processing} />
          <StepLabel number="3" label="Review & download" active={!processing && completed > 0} />
        </div>

        <section className="surface upload-card">
          {documents.length === 0 && (
            <>
              <FileUp className="upload-empty-icon" size={32} />
              <h2 className="upload-empty-title">Add your documents</h2>
              <p className="upload-empty-subtitle">
                Printed, handwritten, or both. One image or a batch.
              </p>
            </>
          )}

          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
            hidden
            data-testid="file-input"
            onChange={(event) => {
              handleChooseFiles(event.target.files);
              event.target.value = '';
            }}
          />

          <div className="action-row">
            <button
              type="button"
              className="btn-outlined"
              disabled={processing || picking || savingMask || documents.length >= MAX_FILES}
              onClick={() => fileInputRef.current?.click()}
            >
              <ImagePlus size={19} />
              <span>
                {picking
                  ? 'Opening files…'
                  : documents.length === 0
                    ? 'Choose images'
                    : 'Add images'}
              </span>
            </button>

            {documents.length === 0 && (
              <button
                type="button"
                className="btn-text"
                disabled={picking}
                onClick={() => void handleLoadExample()}
              >
                Try an example
              </button>
            )}

            {processing && (
              <span className="processing-text">
                Processing {attempted + 1} of {documents.length}…
              </span>
            )}

            {hasFailed && !processing && (
              <button
                type="button"
                className="btn-outlined"
                disabled={picking || savingMask || health !== 'ready'}
                onClick={handleRetryFailed}
              >
                <RefreshCw size={18} />
                <span>Retry failed images</span>
              </button>
            )}

            {completed > 1 && (
              <button
                type="button"
                className="btn-outlined"
                disabled={processing || savingMask}
                onClick={() => void handleDownloadAll()}
              >
                <Download size={19} />
                <span>Download all ({completed})</span>
              </button>
            )}

            {documents.length > 0 && (
              <button
                type="button"
                className="btn-text"
                disabled={processing || picking || savingMask}
                onClick={() => {
                  setDocuments([]);
                  setSelected(0);
                  setNotice(null);
                }}
              >
                Clear
              </button>
            )}
          </div>

          <p className="constraints-hint">
            PNG, JPG, WebP · Up to 20 images · 15 MB per image
          </p>

          {health !== 'ready' && (
            <div className="health-row">
              <span className="health-dot" />
              <span>{healthText(health)}</span>
              {(health === 'offline' || health === 'error') && (
                <button
                  type="button"
                  className="btn-icon"
                  aria-label="Retry connection"
                  title="Retry connection"
                  onClick={() => void checkHealth()}
                >
                  <RefreshCw size={16} />
                </button>
              )}
            </div>
          )}

          {notice && <div className="message-box">{notice}</div>}

          {documents.length > 0 && (
            <>
              <hr className="doc-divider" />
              <div className="doc-list">
                {documents.map((doc, index) => {
                  const statusColor =
                    doc.status === 'processing' || doc.status === 'complete'
                      ? 'var(--teal)'
                      : doc.status === 'error'
                        ? 'var(--error)'
                        : 'var(--muted)';
                  const statusLabel =
                    doc.status === 'queued'
                      ? 'Queued'
                      : doc.status === 'processing'
                        ? 'Processing'
                        : doc.status === 'complete'
                          ? 'Processed'
                          : 'Failed';
                  return (
                    <div
                      key={doc.id}
                      role="button"
                      tabIndex={0}
                      className={`doc-row ${clampedSelected === index ? 'doc-row--selected' : ''}`}
                      onClick={() => {
                        if (!savingMask) setSelected(index);
                      }}
                      onKeyDown={(event) => {
                        if ((event.key === 'Enter' || event.key === ' ') && !savingMask) {
                          event.preventDefault();
                          setSelected(index);
                        }
                      }}
                    >
                      <span style={{ color: statusColor, display: 'inline-flex' }}>
                        {doc.status === 'queued' && <ImageIcon size={18} />}
                        {doc.status === 'processing' && <Hourglass size={18} />}
                        {doc.status === 'complete' && <CheckCircle2 size={18} />}
                        {doc.status === 'error' && <AlertCircle size={18} />}
                      </span>
                      <span className="doc-row__name">{doc.name}</span>
                      <span className="doc-row__status" style={{ color: statusColor }}>
                        {statusLabel}
                      </span>
                      <button
                        type="button"
                        className="btn-icon"
                        aria-label={`Remove ${doc.name}`}
                        title="Remove image"
                        disabled={processing || picking || savingMask}
                        onClick={(event) => {
                          event.stopPropagation();
                          setDocuments((prev) => {
                            const next = prev.filter((item) => item.id !== doc.id);
                            setSelected((current) =>
                              next.length === 0 ? 0 : Math.min(current, next.length - 1),
                            );
                            return next;
                          });
                        }}
                      >
                        <X size={16} />
                      </button>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </section>

        {processing && documents.length > 0 && (
          <div
            className="progress-track"
            role="progressbar"
            aria-valuenow={attempted}
            aria-valuemin={0}
            aria-valuemax={documents.length}
          >
            <div
              className="progress-bar"
              style={{ width: `${(attempted / documents.length) * 100}%` }}
            />
          </div>
        )}

        {active?.error && <div className="message-box active-error">{active.error}</div>}

        {active?.result && (
          <ResultView
            key={active.id}
            document={active}
            onMaskBusy={setSavingMask}
            onMaskApplied={handleMaskApplied}
            onDownload={() => {
              if (!active.result) return;
              downloadBytes(active.result.image, exportName(clampedSelected), 'image/png');
            }}
          />
        )}
      </div>
    </main>
  );
}

function StepLabel({
  number,
  label,
  active,
}: {
  number: string;
  label: string;
  active: boolean;
}) {
  return (
    <div className="step-label">
      <span className={`step-label__badge ${active ? 'step-label__badge--active' : ''}`}>
        {number}
      </span>
      <span className={`step-label__text ${active ? 'step-label__text--active' : ''}`}>
        {label}
      </span>
    </div>
  );
}
