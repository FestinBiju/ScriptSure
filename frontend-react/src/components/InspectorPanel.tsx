import { Fragment, useState } from 'react';
import { AlertTriangle, Check, Copy, ShieldCheck } from 'lucide-react';
import { entityLabel, entitySourceLabel, type MaskResult } from '../types';
import { HandwritingReviewList } from './HandwritingReviewList';

type TextTab = 'phi' | 'raw' | 'masked';

interface InspectorPanelProps {
  result: MaskResult;
}

const TOKEN_PATTERN = /(\[(?:NAME|GEOGRAPHIC|DATE|PHONE|SSN|IDENTIFIER)\])/g;

function renderHighlightedMaskedText(text: string) {
  if (!text) return 'No readable text was found.';
  const parts = text.split(TOKEN_PATTERN);
  return parts.map((part, index) => {
    if (TOKEN_PATTERN.test(part)) {
      TOKEN_PATTERN.lastIndex = 0;
      return (
        <mark key={index} className="redacted-token" translate="no">
          {part}
        </mark>
      );
    }
    return <Fragment key={index}>{part}</Fragment>;
  });
}

function entityToneClass(kind: string): string {
  switch (kind) {
    case 'NAME':
      return 'tone-name';
    case 'GEOGRAPHIC':
      return 'tone-geo';
    case 'PHONE':
      return 'tone-phone';
    case 'SSN':
      return 'tone-ssn';
    case 'IDENTIFIER':
      return 'tone-id';
    default:
      return 'tone-default';
  }
}

export function InspectorPanel({ result }: InspectorPanelProps) {
  const [textTab, setTextTab] = useState<TextTab>('phi');
  const [kindFilter, setKindFilter] = useState<string>('ALL');
  const [copiedTab, setCopiedTab] = useState<TextTab | null>(null);

  const uniqueKinds = Array.from(new Set(result.entities.map((e) => e.kind)));
  const activeFilter = kindFilter === 'ALL' || uniqueKinds.includes(kindFilter) ? kindFilter : 'ALL';
  const filteredEntities =
    activeFilter === 'ALL'
      ? result.entities
      : result.entities.filter((entity) => entity.kind === activeFilter);

  async function handleCopyText(tab: 'raw' | 'masked') {
    const content = tab === 'raw' ? result.text : result.maskedText;
    if (!content || !navigator.clipboard?.writeText) return;
    try {
      await navigator.clipboard.writeText(content);
      setCopiedTab(tab);
      setTimeout(() => {
        setCopiedTab((prev) => (prev === tab ? null : prev));
      }, 2_000);
    } catch {
      // Clipboard API unavailable in restricted contexts.
    }
  }

  return (
    <aside className="inspector-card" aria-label="Extracted information">
      <div className="inspector-card__head">
        <div>
          <h2 className="panel-title">Extracted information</h2>
          <p className="panel-meta">
            <span>{result.entities.length} PHI item(s)</span>
            <span aria-hidden="true"> / </span>
            <span>{(result.milliseconds / 1000).toFixed(1)}&nbsp;s</span>
            {result.lowConfidenceLines > 0 && (
              <>
                <span aria-hidden="true"> / </span>
                <span>{result.lowConfidenceLines} low-confidence</span>
              </>
            )}
          </p>
        </div>

        <span
          className="policy-badge"
          title="Dates are intentionally kept visible under the active policy"
        >
          <ShieldCheck size={13} aria-hidden="true" />
          <span>Dates kept</span>
        </span>
      </div>

      <div className="segmented-tabs" role="tablist" aria-label="Extracted text views">
        {(
          [
            ['phi', `Detected PHI (${result.entities.length})`],
            ['raw', 'Full text'],
            ['masked', 'Masked text'],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={textTab === key}
            className={`seg-tab ${textTab === key ? 'seg-tab--active' : ''}`}
            onClick={() => setTextTab(key)}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="inspector-card__body">
        {textTab === 'phi' ? (
          result.entities.length === 0 ? (
            <div className="empty-entities">
              No PHI was detected. Review the image for anything missed.
            </div>
          ) : (
            <>
              {uniqueKinds.length > 1 && (
                <div className="filter-strip" role="group" aria-label="Filter detected PHI by category">
                  <button
                    type="button"
                    className={`filter-pill ${activeFilter === 'ALL' ? 'filter-pill--active' : ''}`}
                    aria-pressed={activeFilter === 'ALL'}
                    onClick={() => setKindFilter('ALL')}
                  >
                    All ({result.entities.length})
                  </button>
                  {uniqueKinds.map((kind) => {
                    const count = result.entities.filter((e) => e.kind === kind).length;
                    return (
                      <button
                        key={kind}
                        type="button"
                        className={`filter-pill ${
                          activeFilter === kind ? 'filter-pill--active' : ''
                        }`}
                        aria-pressed={activeFilter === kind}
                        onClick={() => setKindFilter(kind)}
                      >
                        {entityLabel(kind)} ({count})
                      </button>
                    );
                  })}
                </div>
              )}

              <div className="entity-ledger">
                {filteredEntities.map((entity, index) => {
                  const sourceLabel = entitySourceLabel(entity.source);
                  return (
                    <div
                      key={`${entity.kind}-${entity.text}-${index}`}
                      className={`entity-row ${entityToneClass(entity.kind)}`}
                    >
                      <div className="entity-row__head">
                        <span className="entity-row__kind">{entityLabel(entity.kind)}</span>
                        {sourceLabel && <span className="entity-row__src">{sourceLabel}</span>}
                      </div>
                      <div className="entity-row__val">{entity.text}</div>
                    </div>
                  );
                })}
              </div>
            </>
          )
        ) : (
          <div className="transcript-wrap">
            {(textTab === 'raw' ? result.text : result.maskedText) && (
              <div className="transcript-toolbar">
                <span className="transcript-label">
                  {textTab === 'raw' ? 'OCR transcription' : 'Redacted transcript'}
                </span>
                <button
                  type="button"
                  className="btn-ghost-pill"
                  onClick={() => void handleCopyText(textTab)}
                >
                  {copiedTab === textTab ? (
                    <>
                      <Check size={13} aria-hidden="true" />
                      <span>Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy size={13} aria-hidden="true" />
                      <span>Copy text</span>
                    </>
                  )}
                </button>
              </div>
            )}

            {textTab === 'raw' ? (
              <pre className="extracted-pre">
                {result.text || 'No readable text was found.'}
              </pre>
            ) : (
              <pre className="extracted-pre">{renderHighlightedMaskedText(result.maskedText)}</pre>
            )}
          </div>
        )}

        {textTab === 'masked' && result.manualMasks > 0 && (
          <p className="manual-note">
            Manual masks change the image only. This text shows the automatic detection.
          </p>
        )}

        {textTab !== 'masked' && result.handwritingReviews.length > 0 && (
          <HandwritingReviewList reviews={result.handwritingReviews} />
        )}

        {result.warnings.length > 0 && (
          <div className="warnings-stack">
            {result.warnings.map((warning, index) => (
              <div key={`${warning}-${index}`} className="message-box warning-box">
                <AlertTriangle size={15} className="warning-box__icon" aria-hidden="true" />
                <span>{warning}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}
