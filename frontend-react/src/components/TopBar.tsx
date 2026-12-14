import { Lock, RefreshCw, Shield } from 'lucide-react';
import type { HealthStatus } from '../types';

interface TopBarProps {
  health: HealthStatus;
  modelName: string | null;
  onRetryHealth: () => void;
  hasDocuments: boolean;
  processing: boolean;
  completedCount: number;
}

function healthLabel(status: HealthStatus, modelName: string | null): string {
  switch (status) {
    case 'ready':
      return modelName ? `Ready: ${modelName}` : 'Engine ready';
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

export function TopBar({
  health,
  modelName,
  onRetryHealth,
  hasDocuments,
  processing,
  completedCount,
}: TopBarProps) {
  const stepIndex = processing ? 2 : completedCount > 0 ? 3 : 1;
  const engineStatusText = healthLabel(health, modelName);

  return (
    <header className="topbar">
      <a href="#main-content" className="skip-link">
        Skip to workspace
      </a>

      <div className="topbar__inner">
        <div className="brand">
          <span className="brand__mark" aria-hidden="true">
            <Shield size={18} strokeWidth={2.2} />
          </span>
          <div className="brand__text">
            <span className="brand__name">ScriptSure</span>
            <span className="brand__sub">Clinical PHI Redaction</span>
          </div>
        </div>

        {hasDocuments ? (
          <nav className="topbar__steps" aria-label="Workflow progress">
            <StepItem number="01" label="Queue" active={stepIndex === 1} done={stepIndex > 1} />
            <StepItem number="02" label="Redact" active={stepIndex === 2} done={stepIndex > 2} />
            <StepItem number="03" label="Review" active={stepIndex === 3} done={false} />
          </nav>
        ) : (
          <nav className="topbar__nav" aria-label="Section navigation">
            <a href="#intake-dropzone" className="nav-anchor">
              Upload
            </a>
            <a href="#pipeline-bento" className="nav-anchor">
              Workflow
            </a>
            <a href="#policy-overview" className="nav-anchor">
              Clinical Policy
            </a>
          </nav>
        )}

        <div className="topbar__status">
          <span className="telemetry-pill" title="OCR and NER run strictly on local CPU">
            <Lock size={12} aria-hidden="true" />
            <span>On-device CPU</span>
          </span>

          <div
            className={`engine-pill engine-pill--${health}`}
            role="status"
            aria-live="polite"
            title={engineStatusText}
          >
            <span
              className={`status-dot ${health === 'ready' ? 'status-dot--ready' : ''}`}
              aria-hidden="true"
            />
            <span className="engine-pill__text">{engineStatusText}</span>
            {(health === 'offline' || health === 'error') && (
              <button
                type="button"
                className="btn-icon btn-icon--compact"
                aria-label="Retry backend connection"
                title="Retry connection"
                onClick={onRetryHealth}
              >
                <RefreshCw size={13} aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}

function StepItem({
  number,
  label,
  active,
  done,
}: {
  number: string;
  label: string;
  active: boolean;
  done: boolean;
}) {
  return (
    <span className={`step-pill ${active ? 'step-pill--active' : ''} ${done ? 'step-pill--done' : ''}`}>
      <span className="step-pill__num">{number}</span>
      <span>{label}</span>
    </span>
  );
}
