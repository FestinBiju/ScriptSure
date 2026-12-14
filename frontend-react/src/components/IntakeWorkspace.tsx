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
      {/* Band 1: Luminous Clinical Hero Split + Layered Specimen Showcase */}
      <section className="hero-band" aria-labelledby="hero-heading">
        <div className="hero-grid">
          <div className="hero-copy-col">
            <div className="hero-pill">
              <ShieldCheck size={14} aria-hidden="true" />
              <span>Local CPU · Clinical De-Identification</span>
            </div>

            <h1 id="hero-heading" className="hero-title">
              Keep clinical scans readable.{' '}
              <span className="hero-title__accent">Redact patient identity.</span>
            </h1>

            <p className="hero-lead">
              Process printed prescriptions, laboratory sheets, and handwritten notes strictly on
              your machine. Names, addresses, phones, and IDs become opaque black pixels while
              clinical dates and dosages remain legible.
            </p>

            <div className="trust-strip" aria-label="Local privacy guarantees">
              <span className="trust-item">
                <span className="trust-item__icon" aria-hidden="true">
                  <Lock size={14} />
                </span>
                <span>Zero cloud uploads</span>
              </span>
              <span className="trust-item">
                <span className="trust-item__icon" aria-hidden="true">
                  <CalendarCheck2 size={14} />
                </span>
                <span>Clinical dates kept</span>
              </span>
              <span className="trust-item">
                <span className="trust-item__icon" aria-hidden="true">
                  <FileCheck2 size={14} />
                </span>
                <span>EXIF stripped cleanly</span>
              </span>
            </div>

            <div
              id="intake-dropzone"
              className={`dropzone-card ${draggingOver ? 'dropzone-card--active' : ''}`}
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
              <div className="dropzone-card__head">
                <span className="medallion medallion--soft" aria-hidden="true">
                  <FileUp size={20} />
                </span>
                <div>
                  <h2 className="dropzone-card__title">Drop scans here or select files</h2>
                  <p className="dropzone-card__specs">
                    PNG, JPEG, still WebP — max 20&nbsp;images, 15&nbsp;MB per scan, 80&nbsp;MB batch
                  </p>
                </div>
              </div>

              <div className="dropzone-card__actions">
                <button
                  type="button"
                  className="btn-primary-pill btn-with-circle"
                  disabled={busy}
                  onClick={onChooseClick}
                >
                  <span>{picking ? 'Opening files…' : 'Choose images'}</span>
                  <span className="btn-circle-badge" aria-hidden="true">
                    <ImagePlus size={14} />
                  </span>
                </button>

                <button
                  type="button"
                  className="btn-secondary-pill"
                  disabled={busy}
                  onClick={onLoadExample}
                >
                  <span>Try an example</span>
                  <ArrowUpRight size={15} aria-hidden="true" />
                </button>
              </div>

              {notice && (
                <div className="message-box" role="alert">
                  {notice}
                </div>
              )}
            </div>
          </div>

          <div className="hero-showcase-col">
            <div className="showcase-stage">
              <div className="showcase-stage__top">
                <span className="specimen-chip">
                  <span className="specimen-chip__dot" aria-hidden="true" />
                  <span>Specimen plate · 1400 × 1550 px</span>
                </span>
                <span className="specimen-meta-tag">Fictional test record</span>
              </div>

              <div
                className="specimen-frame"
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
                  className="specimen-frame__img"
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
              </div>

              <div className="showcase-float-card">
                <div className="showcase-float-card__copy">
                  <span className="showcase-float-card__label">Interactive verification</span>
                  <strong className="showcase-float-card__title">
                    Inspect sample OCR &amp; mask coverage
                  </strong>
                </div>
                <button
                  type="button"
                  className="btn-primary-pill btn-sm-pill"
                  disabled={busy}
                  onClick={onLoadExample}
                >
                  <ScanSearch size={15} aria-hidden="true" />
                  <span>Process sample</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Band 2: Ref 2/4 Numbered Bento Pipeline Grid */}
      <section id="pipeline-bento" className="pipeline-section" aria-labelledby="pipeline-heading">
        <div className="section-shell">
          <div className="section-head-split">
            <div>
              <span className="section-tag">Redaction workflow</span>
              <h2 id="pipeline-heading" className="section-title">
                Four deterministic stages from scan to clean export
              </h2>
            </div>
            <p className="section-lead">
              Built for busy clinical teams who need repeatable automatic masking paired with full
              human oversight before records ever leave the workstation.
            </p>
          </div>

          <div className="bento-grid">
            <article className="bento-card">
              <div className="bento-card__top">
                <span className="bento-num" aria-hidden="true">
                  01
                </span>
                <span className="medallion medallion--soft" aria-hidden="true">
                  <FileUp size={18} />
                </span>
              </div>
              <h3 className="bento-card__title">Validate &amp; queue scans</h3>
              <p className="bento-card__body">
                Drop up to 20 PNG, JPEG, or still WebP records at once with immediate client-side
                format and size checks.
              </p>
              <span className="bento-card__foot">Sequential safe queue</span>
            </article>

            <article className="bento-card bento-card--cobalt">
              <div className="bento-card__top">
                <span className="bento-num bento-num--inverse" aria-hidden="true">
                  02
                </span>
                <span className="medallion medallion--inverse" aria-hidden="true">
                  <Cpu size={18} />
                </span>
              </div>
              <h3 className="bento-card__title">On-device OCR &amp; ensemble</h3>
              <p className="bento-card__body">
                Local PP-OCRv6 models and crop ensembles extract printed labels and handwritten
                alternatives entirely offline.
              </p>
              <span className="bento-pill-inverse">100% local CPU execution</span>
            </article>

            <article className="bento-card">
              <div className="bento-card__top">
                <span className="bento-num" aria-hidden="true">
                  03
                </span>
                <span className="medallion medallion--soft" aria-hidden="true">
                  <ShieldAlert size={18} />
                </span>
              </div>
              <h3 className="bento-card__title">Surgical PHI masking</h3>
              <p className="bento-card__body">
                Names, street locations, phones, SSNs, and medical IDs are flattened to opaque black
                pixels while dates stay legible.
              </p>
              <span className="bento-card__foot">Dates preserved by policy</span>
            </article>

            <article className="bento-card">
              <div className="bento-card__top">
                <span className="bento-num" aria-hidden="true">
                  04
                </span>
                <span className="medallion medallion--soft" aria-hidden="true">
                  <FileCheck2 size={18} />
                </span>
              </div>
              <h3 className="bento-card__title">Manual verify &amp; export</h3>
              <p className="bento-card__body">
                Inspect bounds at 100% scale, stamp extra boxes with pointer or keyboard, undo
                edits, and save stripped PNGs or ZIPs.
              </p>
              <span className="bento-card__foot">Zero EXIF metadata</span>
            </article>
          </div>
        </div>
      </section>

      {/* Band 3: Ref 3/5 Split Clinical Policy & Audit Structure */}
      <section id="policy-overview" className="policy-section" aria-labelledby="policy-heading">
        <div className="section-shell policy-split">
          <div className="policy-preview-well" aria-hidden="true">
            <div className="policy-preview-card">
              <div className="policy-preview-card__head">
                <span>Redacted transcript view</span>
                <span className="preview-emerald-tag">Dates kept</span>
              </div>
              <div className="policy-preview-lines">
                <div>
                  <span className="preview-key">Patient name:</span>{' '}
                  <span className="preview-token">[NAME]</span>
                </div>
                <div>
                  <span className="preview-key">DOB:</span> 14/03/1987
                </div>
                <div>
                  <span className="preview-key">Address:</span>{' '}
                  <span className="preview-token">[GEOGRAPHIC]</span>, Illinois
                </div>
                <div>
                  <span className="preview-key">Phone:</span>{' '}
                  <span className="preview-token">[PHONE]</span>
                </div>
                <div className="preview-divider" />
                <div>
                  <span className="preview-key">Clinical notes:</span> Mild cough for three days.
                </div>
              </div>
            </div>

            <div className="policy-preview-float">
              <Sparkles size={15} className="policy-preview-float__icon" />
              <div>
                <strong>Handwriting alternatives reviewed separately</strong>
                <span>Stay isolated from final redacted text</span>
              </div>
            </div>
          </div>

          <div className="policy-details-col">
            <span className="section-tag">Governance &amp; output safety</span>
            <h2 id="policy-heading" className="section-title">
              Transparent redaction rules without sacrificing clinical meaning
            </h2>

            <div className="policy-rows">
              <div className="policy-row">
                <span className="medallion medallion--cobalt-soft" aria-hidden="true">
                  <ShieldAlert size={18} />
                </span>
                <div>
                  <h3 className="policy-row__title">Sensitive identifiers redacted</h3>
                  <p className="policy-row__desc">
                    Patient, relative, and employer names alongside street addresses, postal codes,
                    phone numbers, SSNs, and account identifiers.
                  </p>
                </div>
              </div>

              <div className="policy-row">
                <span className="medallion medallion--cobalt-soft" aria-hidden="true">
                  <CalendarCheck2 size={18} />
                </span>
                <div>
                  <h3 className="policy-row__title">Clinical chronology &amp; dosages retained</h3>
                  <p className="policy-row__desc">
                    Dates (including DOB), clinician instructions, drug dosages, vitals, and
                    handwritten bedside observations stay readable for downstream care.
                  </p>
                </div>
              </div>

              <div className="policy-row">
                <span className="medallion medallion--cobalt-soft" aria-hidden="true">
                  <FileCheck2 size={18} />
                </span>
                <div>
                  <h3 className="policy-row__title">Irreversible pixel &amp; metadata flattening</h3>
                  <p className="policy-row__desc">
                    Exports render into fresh opaque RGB PNG frames with all EXIF metadata
                    stripped and neutral anonymized filenames (<code className="inline-code">redacted-document-N.png</code>).
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Band 4: Ref 1/3 Full-Width Cobalt Intake Band */}
      <section className="cta-band-section" aria-label="Start redacting">
        <div className="section-shell">
          <div className="cta-banner">
            <div className="cta-banner__copy">
              <h2 className="cta-banner__title">Ready to prepare clinical documents safely?</h2>
              <p className="cta-banner__desc">
                Select scans from your workstation or inspect the built-in specimen note with live
                bounding-box tools.
              </p>
            </div>
            <div className="cta-banner__actions">
              <button
                type="button"
                className="btn-white-pill"
                disabled={busy}
                onClick={onChooseClick}
              >
                <ImagePlus size={16} aria-hidden="true" />
                <span>Select patient scans</span>
              </button>
              <button
                type="button"
                className="btn-cobalt-outline-pill"
                disabled={busy}
                onClick={onLoadExample}
              >
                <span>Launch sample review</span>
                <ArrowUpRight size={15} aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      </section>

      <footer className="site-footer">
        <div className="section-shell site-footer__inner">
          <span>ScriptSure · On-device Clinical PHI Redaction Workbench</span>
          <span>Zero external telemetry · Always review automated masks before release</span>
        </div>
      </footer>
    </div>
  );
}
