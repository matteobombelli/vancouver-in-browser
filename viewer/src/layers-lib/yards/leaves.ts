// The leaf pictures of pipeline/yards/leaves.py, fetched when the first garden comes near. `sprays`: 4 x 2 cut-out sprays for the cards (r = brightness, g = hue, b = flower,
// a = cut-out); `wall`: three seamless layers of dense foliage for the solid middle of hedges and bushes (broad, small, cedar; r, g the same; b, a = tilt of each leaf).
import { DataArrayTexture, DataTexture, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, RGBAFormat } from 'three'

export const SPRAY = { broad: 0, small: 1, cedar: 2, blades: 3, mophead: 4, maple: 5, spikes: 6, daisies: 7 } as const
const T = 256, COLS = 4, S = 512
/** Halve an RGBA picture; colours are averaged over the leaves only. */
function half(t: Uint8Array, w: number) {
  const W = w >> 1, o = new Uint8Array(W * W * 4)
  for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) {
    const p = (y * 2 * w + x * 2) * 4, q = [p, p + 4, p + w * 4, p + w * 4 + 4]; let a = 0; for (const i of q) a += t[i + 3]
    for (let c = 0; c < 3; c++) { let v = 0; for (const i of q) v += t[i + c] * (a ? t[i + 3] : 64); o[(y * W + x) * 4 + c] = v / (a || 256) }
    o[(y * W + x) * 4 + 3] = a >> 2
  }
  return o
}
const blank = () => { const t = new DataTexture(new Uint8Array(4), 1, 1, RGBAFormat); t.needsUpdate = true; return t }
const blankWall = () => { const t = new DataArrayTexture(new Uint8Array([90, 128, 128, 128]), 1, 1, 1); t.needsUpdate = true; return t }
export const empty = { sprays: blank, wall: blankWall }
const wait = () => new Promise(r => setTimeout(r)) // a few milliseconds of work at a time
export async function leaves() {
  const b = await fetch('/tiles/yards/leaves.webp').then(r => { if (!r.ok) throw new Error('leaves ' + r.status); return r.blob() }).then(b => createImageBitmap(b, { colorSpaceConversion: 'none' }))
  const g = new OffscreenCanvas(S, S).getContext('2d', { willReadFrequently: true })!
  const cut = (x: number, y: number, n: number) => { g.drawImage(b, x, y, n, n, 0, 0, n, n); return new Uint8Array(g.getImageData(0, 0, n, n).data.buffer) }
  const level: { t: Uint8Array; cover: number }[] = []
  for (let k = 0; k < COLS * 2; k++) {
    const x = k % COLS * T, y = (k / COLS | 0) * T, t = cut(x, y, T), a = cut(x, y + S, T); let n = 0, r = 0, m = 0
    for (let i = 0; i < t.length; i += 4) if (a[i] > 127) { n++; r += t[i]; m += t[i + 1]; t[i + 3] = 255 } else t[i + 3] = 0
    for (let i = 0; i < t.length; i += 4) if (!t[i + 3]) { t[i] = r / n; t[i + 1] = m / n; t[i + 2] = 0 }
    level.push({ t, cover: n / (T * T) }); await wait()
  }
  const mips: { data: Uint8Array<ArrayBuffer>; width: number; height: number }[] = []
  for (let s = T; s >= 1; s >>= 1) {
    const all = new Uint8Array(s * COLS * s * 2 * 4)
    for (const [k, { t, cover }] of level.entries()) {
      let gain = 1 // as many texels pass the test as in the full picture, so bushes do not thin out far away
      if (s < T) { const n = new Uint32Array(256); for (let i = 3; i < t.length; i += 4) n[t[i]]++; let v = 255, sum = n[255]; while (sum < cover * s * s && v > 1) sum += n[--v]; gain = 128 / v }
      for (let y = 0; y < s; y++) for (let x = 0; x < s; x++) { const f = (y * s + x) * 4, o = (((k / COLS | 0) * s + y) * s * COLS + (k % COLS) * s + x) * 4; all[o] = t[f]; all[o + 1] = t[f + 1]; all[o + 2] = t[f + 2]; all[o + 3] = Math.min(255, t[f + 3] * gain) }
      if (s > 1) level[k] = { t: half(t, s), cover }
      if (s > 64) await wait()
    }
    mips.push({ data: all, width: s * COLS, height: s * 2 })
  }
  mips.push({ data: mips.at(-1)!.data.slice(0, 8), width: 2, height: 1 }, { data: mips.at(-1)!.data.slice(0, 4), width: 1, height: 1 })
  const sprays = new DataTexture(mips[0].data, T * COLS, T * 2, RGBAFormat); sprays.mipmaps = mips; sprays.generateMipmaps = false; sprays.minFilter = LinearMipmapLinearFilter; sprays.magFilter = LinearFilter; sprays.anisotropy = 4; sprays.needsUpdate = true
  const data = new Uint8Array(S * S * 4 * 3)
  for (let k = 0; k < 3; k++) { const p = cut(k * S, S * 2, S); await wait(); const q = cut(k * S, S * 3, S), o = k * S * S * 4; for (let i = 0; i < p.length; i += 4) { data[o + i] = p[i]; data[o + i + 1] = p[i + 1]; data[o + i + 2] = q[i]; data[o + i + 3] = q[i + 1] } await wait() }
  const wall = new DataArrayTexture(data, S, S, 3); wall.wrapS = wall.wrapT = RepeatWrapping; wall.minFilter = LinearMipmapLinearFilter; wall.magFilter = LinearFilter; wall.generateMipmaps = true; wall.anisotropy = 4; wall.needsUpdate = true
  b.close(); return { sprays, wall }
}
