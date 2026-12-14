import JSZip from 'jszip';

export function exportName(index: number): string {
  return `document-${String(index + 1).padStart(3, '0')}-masked.png`;
}

export function downloadBytes(bytes: Uint8Array, filename: string, mimeType: string): void {
  const buffer = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
  const blob = new Blob([buffer], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  document.body?.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
}

export async function buildZipArchive(
  items: ReadonlyArray<{ filename: string; bytes: Uint8Array }>,
): Promise<Uint8Array> {
  const zip = new JSZip();
  for (const item of items) {
    zip.file(item.filename, item.bytes);
  }
  return zip.generateAsync({ type: 'uint8array' });
}
