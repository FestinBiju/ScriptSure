import { useState } from 'react';
import { Check, Download, Square } from 'lucide-react';
import { applyPixelMask, type NormalizedRect } from '../imageEditor';
import { entityLabel, type UploadDocument } from '../types';
import { HandwritingReviewList } from './HandwritingReviewList';
import { MaskImage } from './MaskImage';

type TextTab = 'phi' | 'raw' | 'masked';

interface ResultViewProps {
  document: UploadDocument;
  onDownload: () => void;
  onMaskApplied: (docId: string, bytes: Uint8Array) => void;
  onMaskBusy: (busy: boolean) => void;
}

export function ResultView({
  document,
  onDownload,
  onMaskApplied,
  onMaskBusy,
}: ResultViewProps) {
  const [editing, setEditing] = useState(false);
  const [savingMask, setSavingMask] = useState(false);
  const [textTab, setTextTab] = useState<TextTab>('phi');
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

  return (
    <div className="result-grid">
      <section className="surface panel">
        <div className="panel__header-row">
          <h2 className="panel__title">Masked image</h2>
          <button
            type="button"
            className="btn-text"
            disabled={savingMask}
            onClick={() => setEditing((prev) => !prev)}
          >
            {editing ? <Check size={17} /> : <Square size={17} />}
            <span>{editing ? 'Done adding masks' : 'Add mask'}</span>
          </button>
        </div>

        {editing && (
          <p className="editing-hint">Drag over any remaining information to cover it.</p>
        )}

        {maskError && <div className="message-box">{maskError}</div>}

        <div className="mask-frame">
          <MaskImage
            bytes={result.image}
            width={result.width}
            height={result.height}
            editing={editing}
            onMask={handleAddMask}
          />
        </div>

        <div className="panel__actions">
          <button
            type="button"
            className="btn-filled"
            disabled={savingMask}
            onClick={onDownload}
          >
            <Download size={18} />
            <span>Download image</span>
          </button>
          {result.manualMasks > 0 && (
            <span className="muted-caption">{result.manualMasks} manual mask(s)</span>
          )}
        </div>
      </section>

      <section className="surface panel">
        <h2 className="panel__title">Extracted information</h2>
        <p className="muted-caption panel__submeta">
          {result.entities.length} PHI item(s) · {(result.milliseconds / 1000).toFixed(1)} s
        </p>

        <div className="tab-row" role="tablist" aria-label="Extracted text views">
          {(
            [
              ['phi', 'Detected PHI'],
              ['raw', 'Full text'],
              ['masked', 'Masked text'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={textTab === key}
              className={`chip ${textTab === key ? 'chip--selected' : ''}`}
              onClick={() => setTextTab(key)}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="tab-body">
          {textTab === 'phi' ? (
            result.entities.length === 0 ? (
              <p className="muted-text">
                No PHI was detected. Review the image for anything missed.
              </p>
            ) : (
              <div className="entity-list">
                {result.entities.map((entity, index) => (
                  <div key={`${entity.kind}-${entity.text}-${index}`} className="entity-item">
                    <div className="entity-item__kind">{entityLabel(entity.kind).toUpperCase()}</div>
                    <div className="entity-item__value">{entity.text}</div>
                  </div>
                ))}
              </div>
            )
          ) : (
            <pre className="extracted-pre">
              {(textTab === 'raw' ? result.text : result.maskedText) ||
                'No readable text was found.'}
            </pre>
          )}

          {textTab === 'masked' && result.manualMasks > 0 && (
            <p className="muted-caption manual-note">
              Manual masks change the image only. This text shows the automatic detection.
            </p>
          )}

          {textTab !== 'masked' && result.handwritingReviews.length > 0 && (
            <HandwritingReviewList reviews={result.handwritingReviews} />
          )}

          {result.warnings.map((warning, index) => (
            <div key={`${warning}-${index}`} className="message-box warning-box">
              {warning}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
