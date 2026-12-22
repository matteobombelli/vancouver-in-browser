// Decodes a grey WebP to bytes off the main thread.
onmessage = async ({ data: { id, url } }) => {
  try {
    const r = await fetch(url); if (!r.ok || !r.headers.get('content-type')?.includes('image')) throw 0
    const img = await createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }), g = new OffscreenCanvas(img.width, img.height).getContext('2d', { willReadFrequently: true })!; g.drawImage(img, 0, 0)
    const rgba = g.getImageData(0, 0, img.width, img.height).data, out = new Uint8Array(img.width * img.height); for (let i = 0; i < out.length; i++) out[i] = rgba[i * 4]
    postMessage({ id, out }, { transfer: [out.buffer] })
  } catch { postMessage({ id, out: null }) }
}
