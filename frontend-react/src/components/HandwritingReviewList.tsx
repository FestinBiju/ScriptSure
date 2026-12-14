import { useState } from 'react';
import { ChevronDown, ChevronRight, Sparkles } from 'lucide-react';
import type { HandwritingReview } from '../types';

interface HandwritingReviewListProps {
  reviews: HandwritingReview[];
}

export function HandwritingReviewList({ reviews }: HandwritingReviewListProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="hw-review">
      <button
        type="button"
        className="hw-review__toggle"
        aria-expanded={expanded}
        onClick={() => setExpanded((prev) => !prev)}
      >
        <div className="hw-review__lead">
          <span className="hw-review__icon" aria-hidden="true">
            <Sparkles size={15} />
          </span>
          <div>
            <div className="hw-review__title">Check handwriting ({reviews.length})</div>
            <div className="hw-review__subtitle">Compare these readings with the image.</div>
          </div>
        </div>
        {expanded ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
      </button>

      {expanded && (
        <div className="hw-review__list">
          {reviews.map((review, index) => (
            <div key={`${review.kind}-${review.original}-${index}`} className="hw-review__item">
              <div className="hw-review__top">
                <span
                  className={`hw-review__kind ${
                    review.kind === 'DATE' ? 'hw-review__kind--date' : 'hw-review__kind--name'
                  }`}
                >
                  {review.kind === 'DATE' ? 'Date · kept visible' : 'Name · masked'}
                </span>
                {review.applied && <span className="hw-review__applied">Ensemble applied</span>}
              </div>
              <div className="hw-review__reading">{review.reading}</div>
              {review.applied && (
                <div className="hw-review__meta">First reading: {review.original}</div>
              )}
              {review.alternatives.length > 0 && (
                <div className="hw-review__meta">
                  Other readings: {review.alternatives.join(' / ')}
                </div>
              )}
              <div className="hw-review__meta">{review.reason}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
