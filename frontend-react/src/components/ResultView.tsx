import { AnimatePresence, motion } from 'motion/react';
import { useState } from 'react';
import {
  Check,
  Download,
  Eye,
  EyeOff,
  Info,
  Keyboard,
  Maximize2,
  Minimize2,
  Square,
  Undo2,
} from 'lucide-react';
import { applyPixelMask, type NormalizedRect } from '../imageEditor';
import type { UploadDocument } from '../types';
import { InspectorPanel } from './InspectorPanel';
import { MaskImage } from './MaskImage';

interface ResultViewProps {
  document: UploadDocument;
  onDownload: () => void;
  onMaskApplied: (docId: string, bytes: Uint8Array) => void;
  onUndoMask: (docId: string) => void;
  onMaskBusy: (busy: boolean) => void;
}

const DEFAULT_KEYBOARD_BOX: NormalizedRect = {
  left: 0.35,
  top: 0.42,
  right: 0.65,
  bottom: 0.5,
};

export function ResultView({
  document,
  onDownload,
  onMaskApplied,
  onUndoMask,
  onMaskBusy,
}: ResultViewProps) {
  const [editing, setEditing] = useState(false);
  const [savingMask, setSavingMask] = useState(false);
  const [showRegions, setShowRegions] = useState(false);
  const [zoomActual, setZoomActual] = useState(false);
  const [showPolicyPopover, setShowPolicyPopover] = useState(false);
  const [keyboardBox, setKeyboardBox] = useState<NormalizedRect | null>(null);
  const [maskError, setMaskError] = useState<string | null>(null);

  const result = document.result;
  if (!result) return null;

  async function handleAddMask(rect: NormalizedRect) {
    if (!result) return;
    onMaskBusy(true);
    setSavingMask(true);
    setMaskError(null);
    try {
      const updated = await applyPixelMask(result.image, rect);
      onMaskApplied(document.id, updated);
    } catch {
      setMaskError('The mask could not be saved. Please try again.');
    } finally {
      setSavingMask(false);
      onMaskBusy(false);
    }
  }

  async function handleCommitKeyboardBox() {
    if (!keyboardBox) return;
    const box = keyboardBox;
    setKeyboardBox(null);
    await handleAddMask(box);
  }

  return (
    <div className="studio-panels">
      <section className="apple-card viewer-card" aria-label="Masked image viewer">
        <div className="viewer-card__head">
          <div className="viewer-card__info">
            <h2 className="panel-title">Masked image</h2>
            <p className="panel-meta">
              <span>{document.name}</span>
              <span aria-hidden="true"> · </span>
              <span>
                {result.width} × {result.height}&nbsp;px
              </span>
              <span aria-hidden="true"> · </span>
              <span>{result.regions.length} auto mask(s)</span>
            </p>
          </div>

          <div className="viewer-card__tools">
            {result.regions.length > 0 && (
              <button
                type="button"
                className={`tool-pill ${showRegions ? 'tool-pill--active' : ''}`}
                aria-pressed={showRegions}
                onClick={() => setShowRegions((prev) => !prev)}
                title="Highlight automatic mask bounding boxes"
              >
                {showRegions ? (
                  <EyeOff size={14} aria-hidden="true" />
                ) : (
                  <Eye size={14} aria-hidden="true" />
                )}
                <span>{showRegions ? 'Hide bounds' : 'Mask bounds'}</span>
              </button>
            )}

            <button
              type="button"
              className={`tool-pill ${zoomActual ? 'tool-pill--active' : ''}`}
              aria-pressed={zoomActual}
              onClick={() => setZoomActual((prev) => !prev)}
              title={zoomActual ? 'Fit image to viewport' : 'Inspect at 100% pixel scale'}
            >
              {zoomActual ? (
                <Minimize2 size={14} aria-hidden="true" />
              ) : (
                <Maximize2 size={14} aria-hidden="true" />
              )}
              <span>{zoomActual ? 'Fit' : '100%'}</span>
            </button>

            {result.maskHistory.length > 0 && (
              <button
                type="button"
                className="tool-pill"
                disabled={savingMask}
                onClick={() => onUndoMask(document.id)}
                title="Undo last manual mask"
              >
                <Undo2 size={14} aria-hidden="true" />
                <span>Undo mask</span>
              </button>
            )}

            <button
              type="button"
              className={`btn-mask-toggle ${editing ? 'btn-mask-toggle--active' : ''}`}
              aria-pressed={editing}
              disabled={savingMask}
              onClick={() => setEditing((prev) => !prev)}
            >
              {editing ? (
                <Check size={14} aria-hidden="true" />
              ) : (
                <Square size={14} aria-hidden="true" />
              )}
              <span>{editing ? 'Done adding masks' : 'Add mask'}</span>
            </button>

            <div className="popover-anchor">
              <button
                type="button"
                className={`tool-pill ${showPolicyPopover ? 'tool-pill--active' : ''}`}
                aria-expanded={showPolicyPopover}
                aria-label="Redaction policy details"
                onClick={() => setShowPolicyPopover((prev) => !prev)}
              >
                <Info size={14} aria-hidden="true" />
              </button>

              <AnimatePresence>
                {showPolicyPopover && (
                  <motion.div
                    className="apple-popover glass-surface"
                    role="dialog"
                    aria-label="Active redaction policy"
                    initial={{ opacity: 0, scale: 0.94, y: -4 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.96, y: -2 }}
                    transition={{ type: 'spring', bounce: 0, visualDuration: 0.2 }}
                  >
                    <div className="apple-popover__title">Active masking policy</div>
                    <p className="apple-popover__item">
                      <strong>Masked:</strong> Names, street &amp; postal locations, phones, SSNs,
                      account IDs.
                    </p>
                    <p className="apple-popover__item">
                      <strong>Retained:</strong> Dates (including DOB), dosages, vitals, clinical
                      notes.
                    </p>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </div>

        {editing && (
          <motion.div
            className="editing-banner glass-hud"
            role="status"
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.14 }}
          >
            <span>
              Drag across missed text, or use keyboard placement (<kbd>Arrows</kbd> move,{' '}
              <kbd>Alt</kbd>+<kbd>Arrows</kbd> resize, <kbd>Enter</kbd> stamp, <kbd>Esc</kbd> exit).
            </span>
            <div className="editing-banner__actions">
              {!keyboardBox ? (
                <button
                  type="button"
                  className="tool-pill"
                  disabled={savingMask}
                  onClick={() => setKeyboardBox(DEFAULT_KEYBOARD_BOX)}
                >
                  <Keyboard size={13} aria-hidden="true" />
                  <span>Keyboard box</span>
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    className="btn-apple btn-apple-filled btn-xs-capsule"
                    disabled={savingMask}
                    onClick={() => void handleCommitKeyboardBox()}
                  >
                    Apply box
                  </button>
                  <button
                    type="button"
                    className="tool-pill"
                    disabled={savingMask}
                    onClick={() => setKeyboardBox(null)}
                  >
                    Cancel box
                  </button>
                </>
              )}
            </div>
          </motion.div>
        )}

        {showRegions && result.regions.length > 0 && (
          <div className="bounds-legend" role="note">
            <span className="bounds-legend__item">
              <span className="bounds-swatch bounds-swatch--word" aria-hidden="true" />
              Word-level ({result.regions.filter((r) => r.scope === 'word').length})
            </span>
            <span className="bounds-legend__item">
              <span className="bounds-swatch bounds-swatch--line" aria-hidden="true" />
              Line fallback ({result.regions.filter((r) => r.scope === 'line').length})
            </span>
            <span className="bounds-legend__hint">Hover any box for category</span>
          </div>
        )}

        {maskError && (
          <div className="message-box viewer-alert" role="alert">
            {maskError}
          </div>
        )}

        <div className={`inspection-well ${zoomActual ? 'inspection-well--scroll' : ''}`}>
          <div className="document-sheet">
            <MaskImage
              bytes={result.image}
              width={result.width}
              height={result.height}
              editing={editing}
              showRegions={showRegions}
              regions={result.regions}
              zoomActual={zoomActual}
              keyboardBox={keyboardBox}
              onKeyboardBoxChange={setKeyboardBox}
              onMask={handleAddMask}
              onCancelEditing={() => setEditing(false)}
            />
          </div>
        </div>

        <div className="viewer-card__foot">
          <div className="viewer-card__foot-left">
            <button
              type="button"
              className="btn-apple btn-apple-filled"
              disabled={savingMask}
              onClick={onDownload}
            >
              <Download size={16} aria-hidden="true" />
              <span>Download image</span>
            </button>
            {result.manualMasks > 0 && (
              <span className="manual-counter">{result.manualMasks} manual mask(s)</span>
            )}
          </div>
          <span className="viewer-card__foot-note">EXIF &amp; metadata stripped on export</span>
        </div>
      </section>

      <InspectorPanel result={result} />
    </div>
  );
}
