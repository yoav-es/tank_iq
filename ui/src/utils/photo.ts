// ui/src/utils/photo.ts
//
// Photos are shrunk in the browser before they are sent to be read: a phone's
// photo is 3 to 12 MB, and the reader works at 2000 pixels on the longer side
// anyway. Redrawing the picture also leaves its metadata behind (the GPS
// location, phone model and time a phone stores in a photo), so the server
// never receives it (privacy policy, docs/design.md section 11).

/** The longer side, in pixels, that the reader works at (reader/src/reader/privacy.py). */
export const MAX_SIDE = 2000;

/** JPEG quality: small files, and digits stay sharp. */
const QUALITY = 0.9;

/** The size a picture is drawn at: within MAX_SIDE, proportions kept, never enlarged. */
export function fitWithin(
  width: number,
  height: number,
  maxSide: number = MAX_SIDE,
): { width: number; height: number } {
  const scale = Math.min(1, maxSide / Math.max(width, height));
  return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

/**
 * A copy of the photo, upright (as the phone took it), shrunk and saved as a
 * JPEG without metadata. Throws when the browser cannot open the file as a picture.
 */
export async function shrinkPhoto(file: Blob): Promise<Blob> {
  const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
  try {
    const { width, height } = fitWithin(bitmap.width, bitmap.height);
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('This browser cannot prepare the photo.');
    context.drawImage(bitmap, 0, 0, width, height);
    return await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(
        (blob) =>
          blob ? resolve(blob) : reject(new Error('This browser cannot prepare the photo.')),
        'image/jpeg',
        QUALITY,
      ),
    );
  } finally {
    bitmap.close();
  }
}
