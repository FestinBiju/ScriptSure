import { motion } from 'motion/react';
import { useEffect, useState } from 'react';
import { Lock, Moon, RefreshCw, ShieldCheck, Sun } from 'lucide-react';
import type { ThemeAppearance } from '../App';
import type { HealthStatus } from '../types';

interface TopBarProps {
  health: HealthStatus;
  modelName: string | null;
  onRetryHealth: () => void;
  hasDocuments: boolean;
  processing: boolean;
  completedCount: number;
  theme: ThemeAppearance;
  onToggleTheme: () => void;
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
  theme,
  onToggleTheme,
}: TopBarProps) {
  const [condensed, setCondensed] = useState(false);

  useEffect(() => {
    function handleScroll() {
      setCondensed(window.scrollY > 36);
    }
    handleScroll();
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  const stepIndex = processing ? 2 : completedCount > 0 ? 3 : 1;
  const engineStatusText = healthLabel(health, modelName);

  return (
    <div className="topbar-wrap">
      <header className={`topbar glass-nav ${condensed ? 'topbar--condensed' : ''}`}>
        <a href="#main-content" className="skip-link">
          Skip to workspace
        </a>

        <div className="topbar__inner">
          <div className="brand">
            <span className="brand__squircle" aria-hidden="true">
              <ShieldCheck size={17} strokeWidth={2.2} />
            </span>
            <div className="brand__text">
              <span className="brand__name">ScriptSure</span>
              <span className="brand__sub">Clinical PHI Redaction</span>
            </div>
          </div>

          {hasDocuments ? (
            <nav className="segmented-track topbar__steps" aria-label="Workflow progress">
              <StepItem number="01" label="Queue" active={stepIndex === 1} done={stepIndex > 1} />
              <StepItem number="02" label="Redact" active={stepIndex === 2} done={stepIndex > 2} />
              <StepItem number="03" label="Review" active={stepIndex === 3} done={false} />
            </nav>
          ) : (
            <nav className="topbar__nav" aria-label="Section navigation">
              <a href="#intake-dropzone" className="nav-pill">
                Overview
              </a>
              <a href="#pipeline-bento" className="nav-pill">
                Pipeline
              </a>
              <a href="#policy-overview" className="nav-pill">
                Privacy
              </a>
            </nav>
          )}

          <div className="topbar__status">
            <button
              type="button"
              className="theme-toggle"
              onClick={onToggleTheme}
              aria-label={theme === 'dark' ? 'Switch to light appearance' : 'Switch to dark appearance'}
              title={theme === 'dark' ? 'Light appearance' : 'Dark appearance'}
            >
              {theme === 'dark' ? (
                <Sun size={14} aria-hidden="true" />
              ) : (
                <Moon size={14} aria-hidden="true" />
              )}
              <span className="theme-toggle__label">{theme === 'dark' ? 'Light' : 'Dark'}</span>
            </button>

            <span className="telemetry-chip" title="OCR and NER run strictly on local CPU">
              <Lock size={12} aria-hidden="true" />
              <span>On-device</span>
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
      <div className="nav-scrim" aria-hidden="true" />
    </div>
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
    <span
      className={`step-seg ${active ? 'step-seg--active' : ''} ${done ? 'step-seg--done' : ''}`}
    >
      {active && (
        <motion.span
          layoutId="topbar-step-indicator"
          className="segmented-thumb"
          transition={{ type: 'spring', bounce: 0.15, visualDuration: 0.3 }}
          aria-hidden="true"
        />
      )}
      <span className="step-seg__content">
        <span className="step-seg__num">{number}</span>
        <span>{label}</span>
      </span>
    </span>
  );
}
