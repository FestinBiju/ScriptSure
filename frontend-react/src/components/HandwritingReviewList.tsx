import { AnimatePresence, motion } from 'motion/react';
import { useState } from 'react';
import { ChevronRight, Sparkles } from 'lucide-react';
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
        <motion.span
          className="hw-review__chevron"
          animate={{ rotate: expanded ? 90 : 0 }}
          transition={{ type: 'spring', bounce: 0, visualDuration: 0.25 }}
          aria-hidden="true"
        >
          <ChevronRight size={17} />
        </motion.span>
      </button>

      <AnimatePresence initial={false}>
        {expanded && (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ type: 'spring', bounce: 0, visualDuration: 0.24 }}
            className="hw-review__list"
          >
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
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
