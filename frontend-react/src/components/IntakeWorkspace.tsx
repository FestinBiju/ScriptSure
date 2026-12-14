import { motion } from 'motion/react';
import { useState } from 'react';
import {
  ArrowUpRight,
  CalendarCheck2,
  Cpu,
  FileCheck2,
  FileUp,
  ImagePlus,
  Lock,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

interface IntakeWorkspaceProps {
  picking: boolean;
  processing: boolean;
  savingMask: boolean;
  draggingOver: boolean;
  notice: string | null;
  onDragState: (dragging: boolean) => void;
  onDropFiles: (files: FileList | null) => void;
  onChooseClick: () => void;
  onLoadExample: () => void;
}

export function IntakeWorkspace({
  picking,
  processing,
  savingMask,
  draggingOver,
  notice,
  onDragState,
  onDropFiles,
  onChooseClick,
  onLoadExample,
}: IntakeWorkspaceProps) {
  const [loupe, setLoupe] = useState<{ x: number; y: number } | null>(null);
  const busy = picking || processing || savingMask;

  return (
    <div className="intake-page">
      {/* Act 1: Apple Editorial Product Hero + Specimen Liquid Glass Showcase */}
      <section className="hero-apple" aria-labelledby="hero-heading">
        <div className="hero-apple__backdrop" aria-hidden="true" />

        <div className="section-shell hero-grid">
          <div className="hero-copy-col">
            <div className="eyebrow-glass">
              <ShieldCheck size={14} aria-hidden="true" />
              <span>Local CPU · Clinical De-Identification</span>
            </div>

            <h1 id="hero-heading" className="hero-title">
              Keep clinical clarity. <span className="hero-title__muted">Mask identity on-device.</span>
            </h1>

            <p className="hero-lead">
              Process printed prescriptions, laboratory sheets, and handwritten bedside notes
              strictly on your workstation. Identifiers flatten into permanent black pixels while
              dates and dosages remain readable.
            </p>

            <div className="hero-cta-row">
              <button
                type="button"
                className="btn-apple btn-apple-filled btn-apple-lg"
                disabled={busy}
                onClick={onChooseClick}
              >
                <ImagePlus size={16} aria-hidden="true" />
                <span>{picking ? 'Opening files…' : 'Choose images'}</span>
              </button>

              <button
                type="button"
                className="btn-apple btn-apple-tinted btn-apple-lg"
                disabled={busy}
                onClick={onLoadExample}
              >
                <span>Try an example</span>
                <ArrowUpRight size={16} aria-hidden="true" />
              </button>
            </div>

            <motion.div
              id="intake-dropzone"
              className={`dropzone-sheet ${draggingOver ? 'dropzone-sheet--active' : ''}`}
              animate={{ scale: draggingOver ? 1.015 : 1 }}
              transition={{ type: 'spring', bounce: 0, visualDuration: 0.24 }}
              onDragEnter={(event) => {
                event.preventDefault();
                onDragState(true);
              }}
              onDragOver={(event) => {
                event.preventDefault();
                onDragState(true);
              }}
              onDragLeave={(event) => {
                if (event.currentTarget.contains(event.relatedTarget as Node)) return;
                onDragState(false);
              }}
              onDrop={(event) => {
                event.preventDefault();
                onDragState(false);
                onDropFiles(event.dataTransfer.files);
              }}
            >
              <div className="dropzone-sheet__inner">
                <span className="dropzone-sheet__icon" aria-hidden="true">
                  <FileUp size={18} />
                </span>
                <div>
                  <div className="dropzone-sheet__title">Drop medical scans anywhere in this tray</div>
                  <div className="dropzone-sheet__meta">
                    PNG, JPEG, still WebP · Up to 20 images · 15 MB per scan · 80 MB batch
                  </div>
                </div>
              </div>

              {notice && (
                <div className="message-box dropzone-notice" role="alert">
                  {notice}
                </div>
              )}
            </motion.div>

            <div className="guarantee-inline" aria-label="Privacy guarantees">
              <span className="guarantee-item">
                <Lock size={13} aria-hidden="true" />
                <span>Zero cloud uploads</span>
              </span>
              <span className="guarantee-item">
                <CalendarCheck2 size={13} aria-hidden="true" />
                <span>Clinical dates preserved</span>
              </span>
              <span className="guarantee-item">
                <FileCheck2 size={13} aria-hidden="true" />
                <span>EXIF stripped cleanly</span>
              </span>
            </div>
          </div>

          {/* Right: macOS Preview Specimen Frame with Interactive Optical Loupe + Liquid Glass Bar */}
          <div className="hero-showcase-col">
            <div className="specimen-shell squircle-surface">
              <div className="specimen-shell__chrome">
                <div className="chrome-dots" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </div>
                <span className="specimen-shell__title">example.png · 1400 × 1550 px</span>
                <span className="specimen-shell__tag">Specimen</span>
              </div>

              <div
                className="specimen-stage"
                onMouseMove={(event) => {
                  const rect = event.currentTarget.getBoundingClientRect();
                  const x = ((event.clientX - rect.left) / rect.width) * 100;
                  const y = ((event.clientY - rect.top) / rect.height) * 100;
                  setLoupe({
                    x: Math.max(0, Math.min(100, x)),
                    y: Math.max(0, Math.min(100, y)),
                  });
                }}
                onMouseLeave={() => setLoupe(null)}
              >
                <img
                  src="/example.png"
                  alt="Sample clinical visit note containing fictional patient details ready for local PHI masking"
                  className="specimen-stage__img"
                />

                {loupe && (
                  <div
                    className="specimen-loupe"
                    aria-hidden="true"
                    style={{
                      left: `${loupe.x}%`,
                      top: `${loupe.y}%`,
                      backgroundImage: 'url(/example.png)',
                      backgroundPosition: `${loupe.x}% ${loupe.y}%`,
                    }}
                  />
                )}

                <div className="specimen-glass-hud glass--liquid">
                  <div>
                    <div className="specimen-glass-hud__kicker">Interactive specimen</div>
                    <div className="specimen-glass-hud__sub">Move cursor to inspect print detail</div>
                  </div>
                  <button
                    type="button"
                    className="btn-apple btn-apple-filled btn-xs-capsule"
                    disabled={busy}
                    onClick={onLoadExample}
                  >
                    <ScanSearch size={14} aria-hidden="true" />
                    <span>Process sample</span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Act 2: Apple Bento Grid — Local Silicon & Deterministic Pipeline */}
      <section id="pipeline-bento" className="apple-section" aria-labelledby="pipeline-heading">
        <div className="section-shell">
          <div className="section-header-apple">
            <span className="section-kicker">Architecture</span>
            <h2 id="pipeline-heading" className="section-headline">
              Designed like an optical darkroom. Built to stay offline.
            </h2>
          </div>

          <div className="apple-bento-grid">
            <article className="bento-tile bento-tile--hardware squircle-surface">
              <div className="bento-tile__badge">
                <Cpu size={16} aria-hidden="true" />
                <span>On-Device Engine</span>
              </div>
              <h3 className="bento-tile__headline">
                Four deterministic stages from scan intake to stripped PNG export.
              </h3>
              <ol className="pipeline-steps-list">
                <li>
                  <span className="step-index">01</span>
                  <div>
                    <strong>Client validation</strong>
                    <span>Format and size verification for up to 20 files before processing.</span>
                  </div>
                </li>
                <li>
                  <span className="step-index">02</span>
                  <div>
                    <strong>Local OCR &amp; ensemble</strong>
                    <span>PP-OCRv6 models run strictly on CPU alongside handwriting reads.</span>
                  </div>
                </li>
                <li>
                  <span className="step-index">03</span>
                  <div>
                    <strong>Opaque pixel masking</strong>
                    <span>Patient names, locations, phones, SSNs, and IDs turn pure black.</span>
                  </div>
                </li>
                <li>
                  <span className="step-index">04</span>
                  <div>
                    <strong>Manual verify &amp; ZIP</strong>
                    <span>Zoom 100%, stamp extra boxes, undo history, strip EXIF cleanly.</span>
                  </div>
                </li>
              </ol>
            </article>

            <article className="bento-tile apple-card squircle-surface">
              <span className="tile-icon-box tile-icon-box--green" aria-hidden="true">
                <CalendarCheck2 size={18} />
              </span>
              <h3 className="bento-tile__title">Chronology stays intact</h3>
              <p className="bento-tile__desc">
                Dates of birth, appointment timestamps, drug dosages, and bedside instructions remain
                unmasked by clinical policy.
              </p>
            </article>

            <article className="bento-tile apple-card squircle-surface">
              <span className="tile-icon-box tile-icon-box--blue" aria-hidden="true">
                <FileCheck2 size={18} />
              </span>
              <h3 className="bento-tile__title">Zero leftover metadata</h3>
              <p className="bento-tile__desc">
                Every saved document renders into a fresh RGB canvas with camera EXIF stripped and
                neutral export names (<code className="inline-code">redacted-document-N.png</code>).
              </p>
            </article>
          </div>
        </div>
      </section>

      {/* Act 3: Inset Grouped Policy List + Redacted Transcript Anatomy */}
      <section id="policy-overview" className="apple-section apple-section--grouped" aria-labelledby="policy-heading">
        <div className="section-shell policy-split">
          <div className="transcript-showcase apple-card squircle-surface" aria-hidden="true">
            <div className="transcript-showcase__head">
              <span>Redacted transcript view</span>
              <span className="policy-pill">
                <ShieldCheck size={12} />
                <span>Dates kept</span>
              </span>
            </div>
            <div className="transcript-showcase__code">
              <div>
                <span className="preview-key">Patient name:</span>{' '}
                <span className="redacted-token">[NAME]</span>
              </div>
              <div>
                <span className="preview-key">DOB:</span> 14/03/1987
              </div>
              <div>
                <span className="preview-key">Address:</span>{' '}
                <span>
                  <span className="redacted-token">[GEOGRAPHIC]</span>, Illinois
                </span>
              </div>
              <div>
                <span className="preview-key">Phone:</span>{' '}
                <span className="redacted-token">[PHONE]</span>
              </div>
              <div className="transcript-divider" />
              <div>
                <span className="preview-key">Clinical notes:</span> Mild cough for three days.
              </div>
            </div>
            <div className="transcript-showcase__note glass-subtle">
              <Sparkles size={15} className="note-icon" />
              <div>
                <strong>Handwriting alternatives reviewed separately</strong>
                <span>Never blended blindly into your final redacted text.</span>
              </div>
            </div>
          </div>

          <div className="policy-details-col">
            <span className="section-kicker">Policy &amp; Trust</span>
            <h2 id="policy-heading" className="section-headline">
              Transparent redaction rules without sacrificing care context.
            </h2>

            <div className="ios-grouped-list">
              <div className="ios-grouped-row">
                <span className="tile-icon-box tile-icon-box--red" aria-hidden="true">
                  <ShieldAlert size={16} />
                </span>
                <div>
                  <h3 className="ios-grouped-row__title">Identifiers masked immediately</h3>
                  <p className="ios-grouped-row__desc">
                    Patient, relative, and employer names alongside addresses, postal codes, phones,
                    SSNs, and clinical record IDs.
                  </p>
                </div>
              </div>

              <div className="ios-grouped-row">
                <span className="tile-icon-box tile-icon-box--green" aria-hidden="true">
                  <CalendarCheck2 size={16} />
                </span>
                <div>
                  <h3 className="ios-grouped-row__title">Clinical meaning preserved</h3>
                  <p className="ios-grouped-row__desc">
                    Prescription schedules, visit chronology, allergies, and clinical notes stay
                    clearly readable for review.
                  </p>
                </div>
              </div>

              <div className="ios-grouped-row">
                <span className="tile-icon-box tile-icon-box--blue" aria-hidden="true">
                  <FileCheck2 size={16} />
                </span>
                <div>
                  <h3 className="ios-grouped-row__title">Keyboard &amp; pointer refinement</h3>
                  <p className="ios-grouped-row__desc">
                    Toggle automatic bounding boxes or draw manual redaction boxes using pointer
                    drag or keyboard arrows before saving.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Act 4: Restrained Launch Strip & Clean Footer */}
      <section className="apple-section" aria-label="Start redacting">
        <div className="section-shell">
          <div className="launch-panel apple-card squircle-surface">
            <div className="launch-panel__copy">
              <h2 className="launch-panel__title">Ready to inspect clinical records locally?</h2>
              <p className="launch-panel__desc">
                Select scans from your workstation or launch the built-in specimen note in seconds.
              </p>
            </div>
            <div className="launch-panel__actions">
              <button
                type="button"
                className="btn-apple btn-apple-filled btn-apple-lg"
                disabled={busy}
                onClick={onChooseClick}
              >
                <ImagePlus size={16} aria-hidden="true" />
                <span>Select patient scans</span>
              </button>
              <button
                type="button"
                className="btn-apple btn-apple-tinted btn-apple-lg"
                disabled={busy}
                onClick={onLoadExample}
              >
                <span>Launch sample review</span>
                <ArrowUpRight size={16} aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      </section>

      <footer className="site-footer">
        <div className="section-shell site-footer__inner">
          <span>ScriptSure · On-device Clinical PHI Redaction</span>
          <span>Zero cloud telemetry · Verify automated masks prior to sharing</span>
        </div>
      </footer>
    </div>
  );
}
