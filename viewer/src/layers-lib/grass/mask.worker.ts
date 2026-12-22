// Decodes a grass mask (lossless WebP, grey) off the main thread.
onmessage = async ({ data: url }) => {
  const img = await createImageBitmap(await (await fetch(url)).blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })
  const g = new OffscreenCanvas(img.width, img.height).getContext('2d', { willReadFrequently: true })!; g.drawImage(img, 0, 0)
  const rgba = g.getImageData(0, 0, img.width, img.height).data, out = new Uint8Array(img.width * img.height)
  for (let i = 0; i < out.length; i++) out[i] = rgba[i * 4]
  postMessage({ url, out }, { transfer: [out.buffer] })
}
