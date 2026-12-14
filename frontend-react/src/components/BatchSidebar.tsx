import { motion } from 'motion/react';
import {
  AlertCircle,
  CheckCircle2,
  Download,
  Hourglass,
  Image as ImageIcon,
  ImagePlus,
  RefreshCw,
  X,
} from 'lucide-react';
import type { HealthStatus, UploadDocument } from '../types';

interface BatchSidebarProps {
  documents: UploadDocument[];
  selectedIndex: number;
  maxFiles: number;
  processing: boolean;
  picking: boolean;
  savingMask: boolean;
  health: HealthStatus;
  attempted: number;
  completed: number;
  hasFailed: boolean;
  notice: string | null;
  onSelect: (index: number) => void;
  onRemove: (id: string) => void;
  onAddImages: () => void;
  onRetryFailed: () => void;
  onDownloadAll: () => void;
  onClear: () => void;
}

export function BatchSidebar({
  documents,
  selectedIndex,
  maxFiles,
  processing,
  picking,
  savingMask,
  health,
  attempted,
  completed,
  hasFailed,
  notice,
  onSelect,
  onRemove,
  onAddImages,
  onRetryFailed,
  onDownloadAll,
  onClear,
}: BatchSidebarProps) {
  function handleRowKeyDown(event: React.KeyboardEvent<HTMLButtonElement>, index: number) {
    if (savingMask) return;
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      onSelect(Math.min(documents.length - 1, index + 1));
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      onSelect(Math.max(0, index - 1));
    }
  }

  return (
    <aside className="apple-card batch-card" aria-label="Document queue">
      <div className="batch-card__head">
        <div>
          <h2 className="panel-title">Batch queue</h2>
          <p className="panel-meta">
            {documents.length} / {maxFiles} files
          </p>
        </div>

        <button
          type="button"
          className="btn-tinted-sm"
          disabled={processing || picking || savingMask}
          onClick={onClear}
        >
          Clear
        </button>
      </div>

      <div className="batch-card__controls">
        <button
          type="button"
          className="btn-apple btn-apple-tinted btn-full"
          disabled={processing || picking || savingMask || documents.length >= maxFiles}
          onClick={onAddImages}
        >
          <ImagePlus size={15} aria-hidden="true" />
          <span>{picking ? 'Opening files…' : 'Add images'}</span>
        </button>

        {hasFailed && !processing && (
          <button
            type="button"
            className="btn-apple btn-apple-neutral btn-full"
            disabled={picking || savingMask || health !== 'ready'}
            onClick={onRetryFailed}
          >
            <RefreshCw size={15} aria-hidden="true" />
            <span>Retry failed images</span>
          </button>
        )}

        {completed > 1 && (
          <button
            type="button"
            className="btn-apple btn-apple-filled btn-full"
            disabled={processing || savingMask}
            onClick={onDownloadAll}
          >
            <Download size={15} aria-hidden="true" />
            <span>Download all ({completed})</span>
          </button>
        )}
      </div>

      {processing && (
        <div className="batch-progress" role="status" aria-live="polite">
          <div className="batch-progress__label">
            Processing {Math.min(attempted + 1, documents.length)} of {documents.length}…
          </div>
          <div className="progress-track">
            <motion.div
              className="progress-track__fill"
              initial={false}
              animate={{ width: `${(attempted / Math.max(documents.length, 1)) * 100}%` }}
              transition={{ type: 'spring', bounce: 0, visualDuration: 0.35 }}
            />
          </div>
        </div>
      )}

      {notice && (
        <div className="message-box batch-notice" role="alert">
          {notice}
        </div>
      )}

      <div className="queue-list" role="list">
        {documents.map((doc, index) => {
          const isSelected = index === selectedIndex;
          const phiCount = doc.result?.entities.length ?? 0;

          return (
            <div
              key={doc.id}
              role="listitem"
              className={`queue-row ${isSelected ? 'queue-row--selected' : ''} ${
                doc.status === 'error' ? 'queue-row--error' : ''
              }`}
            >
              <button
                type="button"
                className="queue-row__select"
                aria-current={isSelected ? 'true' : undefined}
                disabled={savingMask}
                onClick={() => onSelect(index)}
                onKeyDown={(event) => handleRowKeyDown(event, index)}
              >
                <span className="queue-row__status-icon" aria-hidden="true">
                  <StatusIcon status={doc.status} />
                </span>

                <span className="queue-row__text">
                  <span className="queue-row__name">{doc.name}</span>
                  <span className={`queue-row__state queue-row__state--${doc.status}`}>
                    {statusText(doc.status)}
                    {doc.status === 'complete' && (
                      <span className="queue-row__count"> · {phiCount} PHI</span>
                    )}
                  </span>
                </span>
              </button>

              {doc.status !== 'processing' && !savingMask && (
                <button
                  type="button"
                  className="queue-row__remove"
                  aria-label={`Remove ${doc.name}`}
                  title={`Remove ${doc.name}`}
                  onClick={() => onRemove(doc.id)}
                >
                  <X size={14} aria-hidden="true" />
                </button>
              )}
            </div>
          );
        })}
      </div>
    </aside>
  );
}

function StatusIcon({ status }: { status: UploadDocument['status'] }) {
  switch (status) {
    case 'queued':
      return <Hourglass size={15} className="status-ico--muted" />;
    case 'processing':
      return <ImageIcon size={15} className="status-ico--accent" />;
    case 'complete':
      return <CheckCircle2 size={15} className="status-ico--green" />;
    case 'error':
      return <AlertCircle size={15} className="status-ico--red" />;
  }
}

function statusText(status: UploadDocument['status']): string {
  switch (status) {
    case 'queued':
      return 'Queued';
    case 'processing':
      return 'Processing';
    case 'complete':
      return 'Processed';
    case 'error':
      return 'Failed';
  }
}
