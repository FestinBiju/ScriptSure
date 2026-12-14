import { useMemo, useRef, useState } from 'react';
import { encodeBytesToDataUrl } from '../api';
import type { NormalizedRect } from '../imageEditor';

interface MaskImageProps {
  bytes: Uint8Array;
  width: number;
  height: number;
  editing: boolean;
  onMask: (rect: NormalizedRect) => Promise<void>;
}

interface Point {
  x: number;
  y: number;
}

function clamp01(value: number): number {
  return Math.max(0, Math.min(1, value));
}

export function MaskImage({ bytes, width, height, editing, onMask }: MaskImageProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [start, setStart] = useState<Point | null>(null);
  const [end, setEnd] = useState<Point | null>(null);
  const [saving, setSaving] = useState(false);

  const imageSrc = useMemo(() => encodeBytesToDataUrl(bytes), [bytes]);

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
    setStart(point);
    setEnd(point);
  }

  function handlePointerMove(event: React.PointerEvent<HTMLDivElement>) {
    if (!editing || saving || !start) return;
    const point = normalizePointer(event.clientX, event.clientY);
    if (point) setEnd(point);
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

  function handlePointerCancel() {
    setStart(null);
    setEnd(null);
  }

  const previewRect =
    start && end
      ? {
          left: `${Math.min(start.x, end.x) * 100}%`,
          top: `${Math.min(start.y, end.y) * 100}%`,
          width: `${Math.abs(end.x - start.x) * 100}%`,
          height: `${Math.abs(end.y - start.y) * 100}%`,
        }
      : null;

  return (
    <div
      ref={containerRef}
      className={`mask-stage ${editing ? 'mask-stage--editing' : ''}`}
      style={{ aspectRatio: `${width} / ${height}` }}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={() => void finishSelection()}
      onPointerCancel={handlePointerCancel}
    >
      <img
        src={imageSrc}
        alt="Document with detected patient information masked"
        className="mask-stage__img"
        draggable={false}
      />
      {previewRect && <div className="mask-stage__preview" style={previewRect} />}
      {saving && (
        <div className="mask-stage__saving" role="status" aria-label="Saving mask">
          <div className="spinner" />
        </div>
      )}
    </div>
  );
}
