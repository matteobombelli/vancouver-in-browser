import { DataArrayTexture, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping } from 'three'
import type { MAT } from './maker'
// Patterns, prints and shelves of the rooms (material.ts) as pictures, painted here once, a sheet at a time while the page loads: worked out in the shader, each with a branch of its own,
// they took Direct3D two seconds to build, twice. A picture says: this colour (rgb, square root) + the thing's own colour x 2 a.
type V3 = [number, number, number]; type Paint = (u: number, v: number, w: number /* a pixel */, i: number /* which variant */) => [number, number, number, number]
const N = 256, fract = (x: number) => x - Math.floor(x), step = (a: number, x: number) => +(x >= a), mod = (a: number, b: number) => a - Math.floor(a / b) * b
const smooth = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }
const hash3 = (x: number, y: number): V3 => { let a = fract(x * .1031), b = fract(y * .103), c = fract(x * .0973); const d = a * (b + 33.33) + b * (a + 33.33) + c * (c + 33.33); a += d; b += d; c += d; return [fract((a + b) * c), fract((a + c) * b), fract((b + c) * a)] }
const hash = (x: number, y: number) => hash3(x + .37, y + 1.7)[0], mixed = (a: V3, b: V3, t: number): V3 => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t], muted = (a: V3, t = .5) => { const g = (a[0] + a[1] + a[2]) / 3; return mixed([g, g, g], a, t) }
/** 1 within half a width w of 0, softened by the pixel size f */
const bar = (x: number, w: number, f: number) => Math.min(1, Math.max(0, (w / 2 - Math.abs(x)) / f + .5)) * Math.min(1, w / f), own = (k: number): [number, number, number, number] => [0, 0, 0, k]
/** a over what is there, t of the way; a = [r, g, b, share of its own colour] */
const over = (c: number[], a: number[], t: number) => c.map((v, i) => v + ((a[i] ?? 0) - v) * t) as [number, number, number, number]

interface Sheet { /** metres a picture covers, or 1: as wide as the thing */ size: [number, number]; /** how many lie side by side and above each other on a sheet; how many there are */ grid?: [number, number]; n?: number; /** which of them: 255 x the fourth number of a corner x this + its red x that */ by?: [number, number]; paint: Paint }
/** prints and landscapes: 4 of each of 8 kinds, muted, as prints on a wall are */
const art: Paint = (u, v, w, s) => {
  let a = muted(hash3(s, 1)); const b = muted(hash3(s, 2)), kind = s % 8, paper = [.8, .77, .7]; a = a.map(x => x * x) as V3; let c = own(1); w *= 1.5
  if (kind === 0) for (let i = 0; i < 4; i++) { const h = hash3(s, i + 5); c = over(c, mixed([h[1] * .8, h[1] * .8, h[1] * .8], h.map(x => x * x) as V3, .45), smooth(w, -w, Math.hypot(u - h[0], (v - h[1]) * 1.2) - .1 - .25 * h[2])) }
  else if (kind === 1) { c = over([.72, .74, .74, 0], mixed([.45, .55, .65], a, .3), v); for (let i = 0; i < 5; i++) c = over(c, mixed([.5, .56, .6], mixed([.02, .035, .04], b.map(x => x * .1) as V3, .4), i / 4), smooth(w, -w, v - .74 + .14 * i - .07 * Math.sin(u * (4 + i * 2) + s + i * 2) - .03 * Math.sin(u * (13 + i * 5) + s * i))) } // ranges in the haze
  else if (kind === 2) { const sea = smooth(.36 + w, .36 - w, v); c = over([.78, .5, .3, 0], mixed([.25, .33, .45], a, .3), v); c = over(c, [.86, .7, .48], smooth(w, -w, Math.hypot((u - .3 - .4 * a[0]) * 1.2, v - .5) - .09)); c = over(c, mixed([.08, .13, .18], [.6, .42, .28], smooth(.2, .9, .5 + .5 * Math.sin(v * 160 + 3 * Math.sin(u * 9 + s))) * Math.exp(-14 * Math.abs(u - .3 - .4 * a[0]))), sea) } // the sun over the sea
  else if (kind === 3) { const x = u - .5 - .06 * Math.sin(v * 4 + s), y = v - Math.abs(x) * .7, id = Math.floor(y * 9), f = (fract(y * 9) - .5) / 9; const e = Math.max(smooth(w + .006, .004, Math.abs(x)) * step(.08, v) * step(v, .86), smooth(w, -w, Math.abs(f) - .04 * Math.sin(Math.min(1, Math.abs(x) / (.3 - .025 * id)) * Math.PI)) * step(1, id) * step(id, 7)); c = over([...paper, 0], mixed([.05, .13, .08], a.map(x => x * .3) as V3, .4), e) } // a pressed twig
  else if (kind === 4) { const x = u * 15, h = hash(Math.floor(x), s); c = over([.7, .7, .68, 0], [.35, .4, .46], v); c = over(c, [.32, .35, .38], smooth(w, -w, v - .3 - .45 * hash(Math.floor(x + .5), s + 3))); const lit = .5 * step(.72, hash(Math.floor(x * 4) + s, Math.floor(v * 42) + s)) * step(.35, fract(x * 4)) * step(.4, fract(v * 42)); c = over(c, [.05 + lit, .06 + .8 * lit, .07 + .5 * lit], smooth(w, -w, v - .1 - .4 * h * h)) } // a skyline at dusk
  else if (kind === 5) { const d = Math.hypot(u - .5, (v - .12) * 1.1) * 9, i = Math.floor(d) % 3; if (d > 7 || v < .12) return [paper[0], paper[1], paper[2], 0]; c = over(i === 2 ? c : [...(i ? b : a), 0], paper, smooth(.82, .82 + w * 9, fract(d))) } // arcs
  else if (kind === 6) { const y = v * 22 + 1.6 * Math.sin(u * 5 + s) * Math.sin(v * 4 + s * .3); c = over([...paper, 0], a.map(x => x * .25), smooth(.12 + w * 22, .1, Math.abs(fract(y) - .5)) * step(.08, v) * step(v, .92)) } // drawn lines
  else c = over(c, a, smooth(.5 - w * 3, .5 + w * 3, Math.abs(fract(u * (2 + Math.floor(a[0] * 3)) + v * a[1] * 2) * 2 - 1)))
  return c
}
const SHEETS: Partial<Record<keyof typeof MAT, Sheet>> = {
  marble: { size: [.8, .8], paint: (u, v, w) => own(1 - .3 * Math.max(bar(fract(u + .5) - .5, .006, w), bar(fract(v + .5) - .5, .006, w))) },
  terrazzo: { size: [.5, .5], paint: (u, v) => { let c = own(1); for (const n of [22, 41]) { const x = u * n, y = v * n, h = hash3(Math.floor(x) + n, Math.floor(y) + n * 3), d = Math.hypot(fract(x) - .3 - .4 * h[0], fract(y) - .3 - .4 * h[1]); c = over(c, h[2] > .66 ? [.5, .36, .27] : h[2] > .33 ? [.75, .75, .75] : [.12, .12, .12], smooth(.34, .26, d) * .6) } return c } },
  checker: { size: [1.2, 1.2], paint: (u, v, w) => { const x = u * 4, y = v * 4; return own(((Math.floor(x) + Math.floor(y)) % 2 ? .12 : 1) * (.9 + .2 * hash(Math.floor(x), Math.floor(y))) * (1 - .35 * Math.max(bar(fract(x + .5) - .5, .012, w * 4), bar(fract(y + .5) - .5, .012, w * 4)))) } },
  hex: { size: [.385, .667], paint: (u, v, w) => { const x = u * 7, y = v * 12.124; let d = 9, dark = false; for (let j = Math.floor(y / .866) - 1; j < y / .866 + 1; j++) for (let i = Math.floor(x - j / 2); i <= x - j / 2 + 1; i++) { const a = Math.abs(x - i - j / 2), b = Math.abs(y - j * .866), e = Math.max(a, a / 2 + b * .866); if (e < d) { d = e; dark = mod(i + 3 * j, 7) === 0 } } return own((dark ? .25 : .95) * (1 - .5 * smooth(.46 - w * 7, .46 + w * 7, d))) } },
  subway: { size: [1.2, 1.2], paint: (u, v, w) => { const y = v * 16, x = u * 8 + (Math.floor(y) % 2 ? .5 : 0); return own((.93 + .12 * hash(Math.floor(x) % 8, Math.floor(y))) * (1 - .45 * Math.max(bar(fract(x + .5) - .5, .03, w * 8), bar(fract(y + .5) - .5, .05, w * 16)))) } },
  slats: { size: [.36, .36], paint: u => { const e = fract(u * 8); return own(.25 + .8 * smooth(0, .25, e) * smooth(1, .72, e)) } },
  wallpaper: { size: [.64, .64], paint: (u, v) => { const y = v * 2, x = u * 2 + (Math.floor(y) % 2 ? .5 : 0), a = fract(x) - .5, b = fract(y) - .5, k = smooth(.03, 0, Math.hypot(a, b) - .2 - .14 * Math.cos(Math.atan2(b, a) * 4)) * .5; return [.04 * k, .04 * k, .04 * k, 1 + .5 * k] } },
  herringbone: { size: [.84, .84], paint: (u, v, w) => { const x = u * 12, y = v * 12, ex = Math.floor(x), ey = Math.floor(y), t = mod(ex - ey, 12), lying = t < 6, X = lying ? mod(ex - t, 12) : ex, Y = lying ? ey : mod(ey - 11 + t, 12), a = lying ? t + fract(x) : 11 - t + fract(y), b = fract(lying ? y : x), h = hash(X + (lying ? 0 : 57), Y); w *= 12 // blocks of 70 x 420 mm
    return own((.82 + .36 * h) * (1 - .4 * Math.max(bar(b - 1, .06, w) + bar(b, .06, w), bar(a - 6, .06, w) + bar(a, .06, w)))) } },
  rug: { size: [1, 1], grid: [2, 1], n: 2, by: [1 / 128, 0], paint: (u, v, _, i) => { const d = Math.max(Math.abs(u - .5), Math.abs(v - .5)), k = Math.max(step(.43, d) * step(d, .455), step(d, .4) * step(Math.abs(fract(u * 9) - .5) + Math.abs(fract(v * 13) - .5), .26) * .7); return over(own(1), i ? own(.35) : [.6, .52, .4, 0], k) } },
  books: { size: [.992, 1 / 3.1], paint: (u, v, w) => { const at = u * 32, id = Math.floor(at), h = muted(hash3(id, 40), .45), e = fract(at), y = fract(v + h[0]); let c = over(own(1), h.map(x => x * x * .6), .55); c = over(c, [.8, .72, .5], step(.25, e) * step(e, .75) * step(.35, y) * step(y, .5) * step(.35, h[1]) * .8); const k = .45 + .55 * smooth(0, .2, e) * smooth(1, .8, e); return c.map(x => x * k) as never } },
  // the front of a carton: a brand block, a picture, lines of print
  label: { size: [1, 1], grid: [4, 4], n: 16, by: [1, 0], paint: (u, v, _, i) => { const s = i * 13, h = hash3(s, 3), a = h[0] > .5 ? [.86, .85, .8, 0] : own(.3), b = muted(hash3(s, 9)).map(x => x * x), ink = h[0] > .5 ? own(.4) : [.86, .86, .86, 0]; let t = over(own(1), a, step(h[1] * .3 + .45, v) * step(v, h[1] * .3 + .68))
    t = over(t, b, step(h[2] > .5 ? Math.hypot(u - .5, (v - .3) * 1.2) : Math.max(Math.abs(u - .5), Math.abs(v - .3)), .22)); t = over(t, ink, step(Math.abs(v - h[1] * .3 - .57), .05) * step(.12, u) * step(u, .88) * step(.3, hash(Math.floor(u * 13), s))); t = over(t, a, step(Math.abs(v - .08), .015) * step(.15, u) * step(u, .8)); const k = .5 + .5 * smooth(0, .03, Math.min(u, 1 - u)); return t.map(x => x * k) as never } },
  bottle: { size: [1, .4], grid: [16, 1], n: 16, by: [0, 91], paint: (_, v, __, i) => { const y = v * .4, a = muted(hash3(i * 7, 21)); if (y > .22) return over([.05, .05, .05, 0], a.map(x => x * x), .6); return over(own(1), y < .15 ? (a[0] >= .5 ? a : [.82, .8, .72]) : own(1), step(.035, y) * step(y, .105)) } },
  // a shelf of things seen from afar: boxes with a band, books, bottles, folded cloth, boxes
  goods: { size: [1.2, 1], grid: [1, 4], n: 8, by: [1 / 16, 0], paint: (u, v, _, i) => { const kind = i > 4 ? 4 : i, n = [9, 37, 16, 4, 9][kind], at = u * n, id = Math.floor(at), e = fract(at), h = muted(hash3(id, i * 17 + 5), kind === 1 ? .4 : .6), top = (kind === 1 ? .7 : kind === 2 ? .8 : .55) + h[0] * .3; let b = over(own(1), h.map(x => x * x * .7), kind === 3 ? .25 : .6)
    let k = .55 + .45 * smooth(0, .12, e) * smooth(1, .88, e); if (kind === 2) k *= step(Math.abs(e - .5), v > .55 ? .16 : .46) * .8 + .2; if (kind === 3) k *= .75 + .35 * fract(v * 6); b = b.map(x => x * k) as never; if (kind === 0) b = over(b, [.8, .8, .8], step(Math.abs(v - .45), .1) * .6); const on = step(v, top); return [b[0] * on + .02, b[1] * on + .02, b[2] * on + .02, b[3] * on] } },
  art: { size: [1, 1], grid: [2, 2], n: 32, by: [1, 0], paint: art }, view: { size: [1, 1], grid: [2, 2], n: 32, by: [1, 0], paint: art },
  screen: { size: [1, 1], grid: [2, 2], n: 4, by: [0, 99], paint: (u, v, _, i) => { const h = hash3(Math.floor(v * 7), i * 9 + 4), k = step(.86, v), c = [.1 * k, .1 * k, .1 * k, .35 + .85 * k]; return over(c, [.75, .8, .85], step(.07, u) * step(u, .15 + h[0] * .7) * step(.3, fract(v * 7)) * step(v, .8) * .7) } },
}
const entries = Object.entries(SHEETS) as [keyof typeof MAT, Sheet][], first = new Map<Paint, number>(); let layers = 0
for (const [, s] of entries) if (!first.has(s.paint)) { first.set(s.paint, layers); const [x, y] = s.grid ?? [1, 1]; layers += Math.ceil((s.n ?? 1) / x / y) }
/** For a material: pictures a metre across and up, first sheet (-1: none), how many | side by side, above each other, which (by) */
export const picture = (m: keyof typeof MAT) => { const s = SHEETS[m], [x, y] = s?.grid ?? [1, 1]; return s ? [1 / s.size[0], 1 / s.size[1], first.get(s.paint)!, s.n ?? 1, x, y, ...(s.by ?? [0, 0])] : [1, 1, -1, 1, 1, 1, 0, 0] }
const data = new Uint8Array(N * N * 4 * layers).fill(127)
export const pictures = new DataArrayTexture(data, N, N, layers); pictures.wrapS = pictures.wrapT = RepeatWrapping; pictures.minFilter = LinearMipmapLinearFilter; pictures.magFilter = LinearFilter; pictures.generateMipmaps = true; pictures.anisotropy = 4; pictures.needsUpdate = true
let begun = false
/** Paints them all, a few ms at a time. */
export async function paintPictures() {
  if (begun) return; begun = true; let t = performance.now()
  for (const [paint, at] of first) { const s = entries.find(e => e[1].paint === paint)![1], [gx, gy] = s.grid ?? [1, 1], w = N / gx, h = N / gy
    for (let i = 0; i < (s.n ?? 1); i++) { const o = ((at + Math.floor(i / gx / gy)) * N * N + (Math.floor(i / gx) % gy) * h * N + i % gx * w) * 4
      for (let y = 0; y < h; y++) { for (let x = 0; x < w; x++) { const c = paint((x + .5) / w, (y + .5) / h, 1 / h, i), k = o + (y * N + x) * 4; for (let j = 0; j < 3; j++) data[k + j] = Math.min(255, Math.sqrt(Math.max(c[j], 0)) * 255); data[k + 3] = Math.min(255, c[3] * 127.5) }
        if (performance.now() - t > 5) { await new Promise(ok => setTimeout(ok)); t = performance.now() } } } }
  pictures.needsUpdate = true
}
