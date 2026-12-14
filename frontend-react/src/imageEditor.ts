export interface NormalizedRect {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

function loadImageElement(bytes: Uint8Array): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const buffer = bytes.buffer.slice(
      bytes.byteOffset,
      bytes.byteOffset + bytes.byteLength,
    ) as ArrayBuffer;
    const blob = new Blob([buffer], { type: 'image/png' });
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('Failed to decode masked image.'));
    };
    img.src = url;
  });
}

/** Flattens each manual mask into opaque black pixels on the exported PNG. */
export async function applyPixelMask(
  bytes: Uint8Array,
  normalized: NormalizedRect,
): Promise<Uint8Array> {
  const image = await loadImageElement(bytes);
  const width = image.naturalWidth || image.width;
  const height = image.naturalHeight || image.height;
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) {
    throw new Error('Canvas 2D context is unavailable.');
  }

  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(image, 0, 0, width, height);

  const x0 = Math.floor(normalized.left * width);
  const y0 = Math.floor(normalized.top * height);
  const x1 = Math.ceil(normalized.right * width);
  const y1 = Math.ceil(normalized.bottom * height);

  ctx.fillStyle = '#000000';
  ctx.fillRect(x0, y0, Math.max(1, x1 - x0), Math.max(1, y1 - y0));

  const blob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob((output) => {
      if (output) {
        resolve(output);
      } else {
        reject(new Error('Failed to encode masked PNG.'));
      }
    }, 'image/png');
  });
  return new Uint8Array(await blob.arrayBuffer());
}
