import { MotionConfig } from 'motion/react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ApiException, PhiApi, type PhiApiClient } from './api';
import { BatchSidebar } from './components/BatchSidebar';
import { IntakeWorkspace } from './components/IntakeWorkspace';
import { ResultView } from './components/ResultView';
import { TopBar } from './components/TopBar';
import { buildZipArchive, downloadBytes, exportName } from './download';
import type { HealthStatus, UploadDocument } from './types';

const MAX_FILES = 20;
const MAX_FILE_BYTES = 15 * 1024 * 1024;
const MAX_BATCH_BYTES = 80 * 1024 * 1024;
const ALLOWED_EXTENSIONS = new Set(['png', 'jpg', 'jpeg', 'webp']);
const THEME_STORAGE_KEY = 'scriptsure-theme';

export type ThemeAppearance = 'light' | 'dark';

interface AppProps {
  api?: PhiApiClient;
}

function getInitialTheme(): ThemeAppearance {
  try {
    const stored = window.localStorage?.getItem(THEME_STORAGE_KEY);
    if (stored === 'light' || stored === 'dark') {
      return stored;
    }
    if (window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
      return 'dark';
    }
  } catch {
    // Restricted storage/matchMedia in tests or private browsing.
  }
  return 'light';
}

function nextDocumentId(indexSeed: number): string {
  return `doc-${Date.now()}-${indexSeed}-${Math.random().toString(36).slice(2, 7)}`;
}

function fileExtension(name: string): string {
  const idx = name.lastIndexOf('.');
  return idx >= 0 ? name.slice(idx + 1).toLowerCase() : '';
}

export function App({ api: injectedApi }: AppProps) {
  const api = useMemo(() => injectedApi ?? new PhiApi(), [injectedApi]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [theme, setTheme] = useState<ThemeAppearance>(getInitialTheme);
  const [documents, setDocuments] = useState<UploadDocument[]>([]);
  const [health, setHealth] = useState<HealthStatus>('checking');
  const [modelName, setModelName] = useState<string | null>(null);
  const [processing, setProcessing] = useState(false);
  const [picking, setPicking] = useState(false);
  const [savingMask, setSavingMask] = useState(false);
  const [draggingOver, setDraggingOver] = useState(false);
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
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage?.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage failures.
    }
  }, [theme]);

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
        if (result.model) setModelName(result.model);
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

  function handleRemoveDocument(id: string) {
    setDocuments((prev) => {
      const next = prev.filter((item) => item.id !== id);
      setSelected((current) => (next.length === 0 ? 0 : Math.min(current, next.length - 1)));
      return next;
    });
  }

  function handleMaskApplied(docId: string, bytes: Uint8Array) {
    setDocuments((prev) =>
      prev.map((doc) =>
        doc.id === docId && doc.result
          ? {
              ...doc,
              result: {
                ...doc.result,
                maskHistory: [...doc.result.maskHistory, doc.result.image],
                image: bytes,
                manualMasks: doc.result.manualMasks + 1,
              },
            }
          : doc,
      ),
    );
  }

  function handleUndoMask(docId: string) {
    setDocuments((prev) =>
      prev.map((doc) => {
        if (doc.id !== docId || !doc.result || doc.result.maskHistory.length === 0) {
          return doc;
        }
        const nextHistory = doc.result.maskHistory.slice(0, -1);
        const restoredImage = doc.result.maskHistory[doc.result.maskHistory.length - 1];
        return {
          ...doc,
          result: {
            ...doc.result,
            image: restoredImage,
            maskHistory: nextHistory,
            manualMasks: Math.max(0, doc.result.manualMasks - 1),
          },
        };
      }),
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
  const isEmpty = documents.length === 0;

  return (
    <MotionConfig reducedMotion="user">
      <div className="app-shell">
        {/* Shared SVG displacement filter for progressive Liquid Glass edge refraction */}
        <svg className="sr-svg" width="0" height="0" aria-hidden="true">
          <filter id="liquid-refraction" x="-20%" y="-20%" width="140%" height="140%">
            <feTurbulence
              type="fractalNoise"
              baseFrequency="0.008 0.012"
              numOctaves={2}
              seed={4}
              result="noise"
            />
            <feGaussianBlur in="noise" stdDeviation={2} result="soft" />
            <feDisplacementMap
              in="SourceGraphic"
              in2="soft"
              scale={14}
              xChannelSelector="R"
              yChannelSelector="G"
            />
          </filter>
        </svg>

        <TopBar
          health={health}
          modelName={modelName}
          onRetryHealth={() => void checkHealth()}
          hasDocuments={!isEmpty}
          processing={processing}
          completedCount={completed}
          theme={theme}
          onToggleTheme={() => setTheme((prev) => (prev === 'light' ? 'dark' : 'light'))}
        />

        <main id="main-content" className="page">
          <div className="container">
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

            {isEmpty ? (
              <IntakeWorkspace
                picking={picking}
                processing={processing}
                savingMask={savingMask}
                draggingOver={draggingOver}
                notice={notice}
                onDragState={setDraggingOver}
                onDropFiles={handleChooseFiles}
                onChooseClick={() => fileInputRef.current?.click()}
                onLoadExample={() => void handleLoadExample()}
              />
            ) : (
              <div className="workbench-layout">
                <BatchSidebar
                  documents={documents}
                  selectedIndex={clampedSelected}
                  maxFiles={MAX_FILES}
                  processing={processing}
                  picking={picking}
                  savingMask={savingMask}
                  health={health}
                  attempted={attempted}
                  completed={completed}
                  hasFailed={hasFailed}
                  notice={notice}
                  onSelect={setSelected}
                  onRemove={handleRemoveDocument}
                  onAddImages={() => fileInputRef.current?.click()}
                  onRetryFailed={handleRetryFailed}
                  onDownloadAll={() => void handleDownloadAll()}
                  onClear={() => {
                    setDocuments([]);
                    setSelected(0);
                    setNotice(null);
                  }}
                />

                <div className="workbench-stage">
                  {active?.error && (
                    <div className="message-box active-error" role="alert">
                      {active.error}
                    </div>
                  )}

                  {active?.result ? (
                    <ResultView
                      key={active.id}
                      document={active}
                      onMaskBusy={setSavingMask}
                      onMaskApplied={handleMaskApplied}
                      onUndoMask={handleUndoMask}
                      onDownload={() => {
                        if (!active.result) return;
                        downloadBytes(active.result.image, exportName(clampedSelected), 'image/png');
                      }}
                    />
                  ) : (
                    active &&
                    !active.error && (
                      <section className="apple-card pending-stage" aria-live="polite">
                        <div className="spinner" aria-hidden="true" />
                        <div>
                          <h2 className="pending-stage__title">
                            {active.status === 'processing'
                              ? `Redacting ${active.name}…`
                              : `${active.name} is queued`}
                          </h2>
                          <p className="pending-stage__desc">
                            {health === 'ready'
                              ? 'Running local OCR, PHI detection, and pixel masking.'
                              : 'Waiting for local OCR models to finish loading.'}
                          </p>
                        </div>
                      </section>
                    )
                  )}
                </div>
              </div>
            )}
          </div>
        </main>
      </div>
    </MotionConfig>
  );
}
