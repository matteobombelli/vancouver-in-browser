// A 2x2 atlas of leaf clusters, drawn at start-up: r = leaf brightness, g = hue, a = leaf or gap.
// Tiles 0, 1 and 3 are broadleaf sprays, tile 2 is a conifer bough (root at u = 0, tip at u = 1).
// The mips are made here so that the share of texels passing the alpha test stays the same: crowns don't thin with distance.
import { DataTexture, LinearFilter, LinearMipmapLinearFilter, RGBAFormat } from 'three'

const TILE = 256
export function leafAtlas() {
  let seed = 7
  const rand = () => (seed = seed * 16807 % 2147483647) / 2147483647
  const canvas = new OffscreenCanvas(TILE, TILE), g = canvas.getContext('2d', { willReadFrequently: true })!
  const leaf = (x: number, y: number, angle: number, long: number, wide: number) => {
    g.fillStyle = `rgb(${150 + rand() * 105 | 0},${rand() * 255 | 0},0)`
    g.beginPath(); g.ellipse(x, y, long, wide, angle, 0, Math.PI * 2); g.fill()
  }
  const tiles = [0, 1, 2, 3].map(tile => {
    g.clearRect(0, 0, TILE, TILE)
    if (tile === 2) for (let i = 0; i < 520; i++) { // needles on side twigs, narrowing to the tip
      const t = rand(), half = (1 - t * .85) * 100 * (.75 + .25 * Math.abs(Math.sin(t * 22))), side = rand() * 2 - 1
      leaf(8 + t * 214 + Math.abs(side) * 14, 128 + side * half, side * .9 + (rand() - .5) * .7, 13 + rand() * 7, 3.6)
    } else for (let i = 0; i < 190; i++) { // twigs of leaves, fuller in the middle and ragged at the rim
      const a = rand() * Math.PI * 2, d = Math.sqrt(rand()) * (80 + 24 * Math.sin(a * 5 + tile * 2))
      leaf(128 + Math.cos(a) * d, 128 + Math.sin(a) * d, a + (rand() - .5) * 2.2, 11 + rand() * 7, 6 + rand() * 3)
    }
    for (const [x, y, w, h] of [[0, 0, TILE, 8], [0, TILE - 8, TILE, 8], [0, 0, 8, TILE], [TILE - 8, 0, 8, TILE]]) g.clearRect(x, y, w, h) // no bleeding between tiles
    return new Uint8Array(g.getImageData(0, 0, TILE, TILE).data.buffer)
  })
  const mips: { data: Uint8Array<ArrayBuffer>, width: number, height: number }[] = []
  const small = tiles.map(t => {
    // gaps take the mean leaf colour, so that filtering doesn't darken the rims
    let n = 0, r = 0
    for (let i = 0; i < t.length; i += 4) if (t[i + 3] > 127) { n++; r += t[i] }
    for (let i = 0; i < t.length; i += 4) if (t[i + 3] < 128) { t[i] = r / n; t[i + 1] = 128 }
    return { data: t, cover: n / (TILE * TILE) }
  })
  let level = small.map(s => s.data)
  for (let size = TILE; size >= 1; size >>= 1) {
    const all = new Uint8Array(size * size * 16)
    level.forEach((t, k) => {
      // alpha gain that keeps level 0's coverage: the (1 - cover) quantile must reach the test
      let gain = 1
      if (size < TILE) {
        const a = Array.from({ length: size * size }, (_, i) => t[i * 4 + 3]).sort((x, y) => y - x)
        gain = 128 / Math.max(a[Math.max(0, Math.round(small[k].cover * a.length) - 1)], 1)
      }
      for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
        const from = (y * size + x) * 4, to = ((y + (k >> 1) * size) * size * 2 + x + (k & 1) * size) * 4
        all[to] = t[from]; all[to + 1] = t[from + 1]; all[to + 3] = Math.min(255, t[from + 3] * gain)
      }
    })
    mips.push({ data: all, width: size * 2, height: size * 2 })
    if (size > 1) level = level.map(t => {
      const half = size >> 1, out = new Uint8Array(half * half * 4)
      for (let y = 0; y < half; y++) for (let x = 0; x < half; x++) for (let c = 0; c < 4; c++) {
        const i = (y * 2 * size + x * 2) * 4 + c
        out[(y * half + x) * 4 + c] = (t[i] + t[i + 4] + t[i + size * 4] + t[i + size * 4 + 4] + 2) >> 2
      }
      return out
    })
  }
  mips.push({ data: mips[mips.length - 1].data.slice(0, 4), width: 1, height: 1 })
  const tex = new DataTexture(mips[0].data, TILE * 2, TILE * 2, RGBAFormat)
  tex.mipmaps = mips; tex.generateMipmaps = false; tex.minFilter = LinearMipmapLinearFilter; tex.magFilter = LinearFilter
  tex.anisotropy = 4; tex.needsUpdate = true
  return tex
}
