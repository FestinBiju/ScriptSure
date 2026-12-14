import { useEffect, useMemo, useRef, useState } from 'react';
import { encodeBytesToDataUrl } from '../api';
import type { NormalizedRect } from '../imageEditor';
import { entityLabel, type RedactedRegion } from '../types';

interface MaskImageProps {
  bytes: Uint8Array;
  width: number;
  height: number;
  editing: boolean;
  showRegions: boolean;
  regions: RedactedRegion[];
  zoomActual: boolean;
  keyboardBox: NormalizedRect | null;
  onKeyboardBoxChange: (next: NormalizedRect | null) => void;
  onMask: (rect: NormalizedRect) => Promise<void>;
  onCancelEditing?: () => void;
}

interface Point {
  x: number;
  y: number;
}

function clamp01(value: number): number {
  return Math.max(0, Math.min(1, value));
}

function moveBox(box: NormalizedRect, dx: number, dy: number): NormalizedRect {
  const w = box.right - box.left;
  const h = box.bottom - box.top;
  const left = Math.max(0, Math.min(1 - w, box.left + dx));
  const top = Math.max(0, Math.min(1 - h, box.top + dy));
  return { left, top, right: left + w, bottom: top + h };
}

function resizeBox(box: NormalizedRect, dw: number, dh: number): NormalizedRect {
  const right = Math.max(box.left + 0.03, Math.min(1, box.right + dw));
  const bottom = Math.max(box.top + 0.02, Math.min(1, box.bottom + dh));
  return { ...box, right, bottom };
}

export function MaskImage({
  bytes,
  width,
  height,
  editing,
  showRegions,
  regions,
  zoomActual,
  keyboardBox,
  onKeyboardBoxChange,
  onMask,
  onCancelEditing,
}: MaskImageProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [start, setStart] = useState<Point | null>(null);
  const [end, setEnd] = useState<Point | null>(null);
  const [saving, setSaving] = useState(false);

  const imageSrc = useMemo(() => encodeBytesToDataUrl(bytes), [bytes]);

  useEffect(() => {
    if (!editing) {
      setStart(null);
      setEnd(null);
      onKeyboardBoxChange(null);
    }
  }, [editing, onKeyboardBoxChange]);

  function normalizePointer(clientX: number, clientY: number): Point | null {
    const el = containerRef.current;
    if (!el) return null;
    const bounds = el.getBoundingClientRect();
    if (bounds.width <= 0 || bounds.height <= 0) return null;
    return {
      x: clamp01((clientX - bounds.left) / bounds.width),
      y: clamp01((clientY - bounds.top) / bounds.height),
    };
  }

  function handlePointerDown(event: React.PointerEvent<HTMLDivElement>) {
    if (!editing || saving) return;
    const point = normalizePointer(event.clientX, event.clientY);
    if (!point) return;
    event.currentTarget.setPointerCapture?.(event.pointerId);
    onKeyboardBoxChange(null);
    setStart(point);
    setEnd(point);
  }

  function handlePointerMove(event: React.PointerEvent<HTMLDivElement>) {
    if (!editing || saving || !start) return;
    const point = normalizePointer(event.clientX, event.clientY);
    if (point) setEnd(point);
  }

  async function commitMask(rect: NormalizedRect) {
    if ((rect.right - rect.left) * width < 2 || (rect.bottom - rect.top) * height < 2) {
      return;
    }
    setSaving(true);
    try {
      await onMask(rect);
    } finally {
      setSaving(false);
    }
  }

  async function finishSelection() {
    if (!start || !end) return;
    const rect: NormalizedRect = {
      left: Math.min(start.x, end.x),
      top: Math.min(start.y, end.y),
      right: Math.max(start.x, end.x),
      bottom: Math.max(start.y, end.y),
    };
    setStart(null);
    setEnd(null);
    await commitMask(rect);
  }

  function handlePointerCancel() {
    setStart(null);
    setEnd(null);
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      if (start || keyboardBox) {
        setStart(null);
        setEnd(null);
        onKeyboardBoxChange(null);
      } else if (editing && onCancelEditing) {
        onCancelEditing();
      }
      return;
    }

    if (!editing || saving) return;

    if (keyboardBox) {
      const step = event.shiftKey ? 0.06 : 0.015;
      if (event.altKey) {
        if (event.key === 'ArrowRight') {
          event.preventDefault();
          onKeyboardBoxChange(resizeBox(keyboardBox, step, 0));
        } else if (event.key === 'ArrowLeft') {
          event.preventDefault();
          onKeyboardBoxChange(resizeBox(keyboardBox, -step, 0));
        } else if (event.key === 'ArrowDown') {
          event.preventDefault();
          onKeyboardBoxChange(resizeBox(keyboardBox, 0, step));
        } else if (event.key === 'ArrowUp') {
          event.preventDefault();
          onKeyboardBoxChange(resizeBox(keyboardBox, 0, -step));
        }
        return;
      }

      if (event.key === 'ArrowRight') {
        event.preventDefault();
        onKeyboardBoxChange(moveBox(keyboardBox, step, 0));
      } else if (event.key === 'ArrowLeft') {
        event.preventDefault();
        onKeyboardBoxChange(moveBox(keyboardBox, -step, 0));
      } else if (event.key === 'ArrowDown') {
        event.preventDefault();
        onKeyboardBoxChange(moveBox(keyboardBox, 0, step));
      } else if (event.key === 'ArrowUp') {
        event.preventDefault();
        onKeyboardBoxChange(moveBox(keyboardBox, 0, -step));
      } else if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        const boxToCommit = keyboardBox;
        onKeyboardBoxChange(null);
        void commitMask(boxToCommit);
      }
    }
  }

  const activeRect: NormalizedRect | null =
    start && end
      ? {
          left: Math.min(start.x, end.x),
          top: Math.min(start.y, end.y),
          right: Math.max(start.x, end.x),
          bottom: Math.max(start.y, end.y),
        }
      : keyboardBox;

  const previewStyle = activeRect
    ? {
        left: `${activeRect.left * 100}%`,
        top: `${activeRect.top * 100}%`,
        width: `${(activeRect.right - activeRect.left) * 100}%`,
        height: `${(activeRect.bottom - activeRect.top) * 100}%`,
      }
    : null;

  const dragPixels = activeRect
    ? {
        w: Math.round((activeRect.right - activeRect.left) * width),
        h: Math.round((activeRect.bottom - activeRect.top) * height),
      }
    : null;

  return (
    <div
      ref={containerRef}
      tabIndex={editing ? 0 : -1}
      role={editing ? 'application' : undefined}
      aria-label={
        editing
          ? 'Manual mask editor active. Drag to cover patient information, use the keyboard mask button to move with arrow keys, or press Escape to exit.'
          : undefined
      }
      className={`mask-stage ${editing ? 'mask-stage--editing' : ''}`}
      style={{
        aspectRatio: `${width} / ${height}`,
        width: zoomActual ? `${width}px` : '100%',
      }}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={() => void finishSelection()}
      onPointerCancel={handlePointerCancel}
      onKeyDown={handleKeyDown}
    >
      <img
        src={imageSrc}
        width={width}
        height={height}
        alt="Document with detected patient information masked"
        className="mask-stage__img"
        draggable={false}
      />

      {showRegions &&
        regions.map((region, index) => {
          const [x0, y0, x1, y1] = region.box;
          return (
            <div
              key={`${region.kind}-${x0}-${y0}-${index}`}
              className={`region-overlay region-overlay--${region.scope}`}
              title={`${entityLabel(region.kind)} (${region.scope} mask)`}
              style={{
                left: `${(x0 / width) * 100}%`,
                top: `${(y0 / height) * 100}%`,
                width: `${((x1 - x0) / width) * 100}%`,
                height: `${((y1 - y0) / height) * 100}%`,
              }}
            >
              <span className="region-overlay__tag">
                {entityLabel(region.kind)}
                {region.scope === 'line' ? ' · line' : ''}
              </span>
            </div>
          );
        })}

      {previewStyle && (
        <div
          className={`mask-stage__preview ${keyboardBox ? 'mask-stage__preview--kbd' : ''}`}
          style={previewStyle}
        >
          {dragPixels && dragPixels.w >= 4 && dragPixels.h >= 4 && (
            <span className="mask-stage__dims">
              {dragPixels.w} × {dragPixels.h}&nbsp;px
            </span>
          )}
        </div>
      )}

      {saving && (
        <div className="mask-stage__saving" role="status" aria-label="Saving mask">
          <div className="spinner" />
        </div>
      )}
    </div>
  );
}
