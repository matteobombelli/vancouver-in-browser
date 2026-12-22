// Takes the picture sheets of the trees apart into the layers of a texture array, off the main thread.
onmessage = async ({ data: { url, count, size, across } }) => {
  const img = await createImageBitmap(await (await fetch(url)).blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })
  const g = new OffscreenCanvas(size, size).getContext('2d', { willReadFrequently: true })!, out = new Uint8Array(size * size * 4 * count)
  for (let k = 0; k < count; k++) {
    g.clearRect(0, 0, size, size); g.drawImage(img, k % across * size, Math.floor(k / across) * size, size, size, 0, 0, size, size)
    const d = g.getImageData(0, 0, size, size).data
    for (let i = 0; i < d.length; i += 4) if (d[i + 3] < 24) d[i] = d[i + 1] = d[i + 2] = 128 // gaps take the mean leaf colour, or filtering would darken the rims
    out.set(d, k * size * size * 4)
  }
  postMessage(out, { transfer: [out.buffer] })
}
