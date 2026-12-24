/** Everything here is sheets of 8 x 4 squares, so that one instanced draw can show any mix of parts. A part is a function (a round it, b along it) -> a point; it is sampled more or less finely. */
export const ACROSS = 8, ALONG = 4, CELL = (ACROSS + 1) * (ALONG + 1), TILE = 1024 // texels in a row of the texture
export interface Point { x: number; y: number; z: number; /** joint, and how far it follows that rather than its parent */ j: number; w: number; /** where the paint goes */ u: number; v: number; m: number; /** 1 = open to the sky */ ao: number }
/** Must be round and smooth in `a` beyond 0..1 where it closes on itself. `layer` = which build or head. Everything but x, y, z must be the same for every layer. */
export type Sheet = (a: number, b: number, layer: number, o: Point) => void
export const mix = (a: number, b: number, t: number) => a + (b - a) * t, clamp = (x: number, a = 0, b = 1) => x < a ? a : x > b ? b : x
export const step = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t) }
export const bell = (x: number) => Math.exp(-x * x), sgn = (x: number, p: number) => Math.sign(x) * Math.abs(x) ** p
/** Smooth line through [x, y] pairs that never overshoots. */
export function curve(k: readonly (readonly number[])[], x: number, c = 1): number {
  const n = k.length; if (x <= k[0][0]) return k[0][c]; if (x >= k[n - 1][0]) return k[n - 1][c]
  let i = 0; while (x > k[i + 1][0]) i++
  const d = (i: number) => (k[i + 1][c] - k[i][c]) / (k[i + 1][0] - k[i][0]), h = k[i + 1][0] - k[i][0], s = d(i), l = i ? d(i - 1) : s, r = i < n - 2 ? d(i + 1) : s
  const m0 = l * s <= 0 ? 0 : 2 * l * s / (l + s), m1 = r * s <= 0 ? 0 : 2 * r * s / (r + s), t = (x - k[i][0]) / h, t2 = t * t, t3 = t2 * t
  return k[i][c] * (2 * t3 - 3 * t2 + 1) + m0 * h * (t3 - 2 * t2 + t) + k[i + 1][c] * (3 * t2 - 2 * t3) + m1 * h * (t3 - t2)
}
const hash = (x: number, y: number, z: number) => { let h = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263) + Math.imul(z | 0, 1274126177) | 0; h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296 }
/** -1..1 */
export function noise(x: number, y: number, z: number) {
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), e = (t: number) => t * t * (3 - 2 * t), u = e(x - i), v = e(y - j), w = e(z - k)
  const l = (a: number, b: number) => mix(hash(i, j + a, k + b), hash(i + 1, j + a, k + b), u); return mix(mix(l(0, 0), l(1, 0), v), mix(l(0, 1), l(1, 1), v), w) * 2 - 1
}
export const even = (n: number, a = 0, b = 1) => Array.from({ length: n + 1 }, (_, i) => mix(a, b, i / n))
type P3 = [number, number, number]
export class Press {
  data = new Float32Array(4 << 18); top = 0; /** name -> first texel of each of its sheets */ parts: Record<string, number[]> = {}
  /** joints of each layer */ rest: P3[][] = []
  private room(n: number) { if ((this.top + n) * 4 > this.data.length) { const d = new Float32Array(this.data.length * 2); d.set(this.data); this.data = d } const at = this.top; this.top += n; return at }
  /** Where a vertex is and which way it faces, written into two texels: what is shared, and this layer's own. */
  private o: Point = { x: 0, y: 0, z: 0, j: 0, w: 1, u: 0, v: 0, m: 0, ao: 1 }
  private at(f: Sheet, a: number, b: number, l: number): P3 { f(a, b, l, this.o); return [this.o.x, this.o.y, this.o.z] }
  private normal(f: Sheet, a: number, b: number, l: number, lo: number, hi: number, ea: number): P3 {
    const eb = Math.min(.004, (hi - lo) * .3); let n: P3 = [0, 1, 0]
    for (let k = 0; k < 6; k++) { // at a pole there is no way round: look a little further in
      const bb = clamp(b + (b < (lo + hi) / 2 ? 1 : -1) * k * k * .004, lo, hi), b0 = Math.max(bb - eb, lo), b1 = Math.min(bb + eb, hi), p = this.at(f, a - ea, bb, l), q = this.at(f, a + ea, bb, l), r = this.at(f, a, b0, l), s = this.at(f, a, b1, l)
      const e = [q[0] - p[0], q[1] - p[1], q[2] - p[2]], g = [s[0] - r[0], s[1] - r[1], s[2] - r[2]], c: P3 = [e[1] * g[2] - e[2] * g[1], e[2] * g[0] - e[0] * g[2], e[0] * g[1] - e[1] * g[0]], m = Math.hypot(...c)
      if (m > 1e-3 * Math.hypot(...g) ** 2 && m > 1e-9) { n = [c[0] / m, c[1] / m, c[2] / m]; break }
    }
    return n
  }
  private outward(f: Sheet, as: number[], bs: number[], soft: number, breaks: number[] = [], out?: (p: Point) => P3) {
    let sum = 0; const nu = as.length - 1
    for (const b of bs) { const ring = as.slice(0, -1).map(a => this.at(f, a, b, 0)), c = [0, 1, 2].map(k => ring.reduce((s, p) => s + p[k], 0) / nu), [lo, hi] = this.edge(b, breaks); for (let i = 0; i < nu; i++) { const n = this.normal(f, as[i], b, 0, lo, hi, soft); this.at(f, as[i], b, 0); const d = out ? out(this.o) : ring[i].map((x, k) => x - c[k]); sum += n[0] * d[0] + n[1] * d[1] + n[2] * d[2] } }
    return sum
  }
  private edge(b: number, breaks: number[]): [number, number] { let lo = 0, hi = 1; for (const x of breaks) { if (x <= b) lo = Math.max(lo, x); else hi = Math.min(hi, x - 2e-7) } return [lo, hi] }
  private vertex(f: Sheet, a: number, b: number, base: number, N: number, k: number, layers: number, flip: boolean, lo: number, hi: number, soft: number) {
    const p = this.o, rests = this.rest
    for (let l = 0; l < layers; l++) {
      let n = this.normal(f, a, b, l, lo, hi, soft); if (flip) n = [-n[0], -n[1], -n[2]]
      f(a, b, l, p); const r = rests[Math.min(l, rests.length - 1)][p.j], t = (base + N * (1 + l) + k) * 4, s = Math.abs(n[0]) + Math.abs(n[1]) + Math.abs(n[2]); let ox = n[0] / s, oy = n[1] / s
      if (n[2] < 0) [ox, oy] = [(1 - Math.abs(oy)) * (ox < 0 ? -1 : 1), (1 - Math.abs(ox)) * (oy < 0 ? -1 : 1)]
      this.data[t] = p.x - r[0]; this.data[t + 1] = p.y - r[1]; this.data[t + 2] = p.z - r[2]; this.data[t + 3] = Math.round((ox * .5 + .5) * 4095) * 4096 + Math.round((oy * .5 + .5) * 4095)
    }
    const t = (base + k) * 4; this.data[t] = p.j + clamp(p.w, 0, .999); this.data[t + 1] = p.u; this.data[t + 2] = p.v; this.data[t + 3] = p.m + clamp(p.ao, 0, .999)
  }
  /** `as`, `bs`: where to sample (8 k + 1 and 4 k + 1 numbers, going up). `breaks`: values of b across which the surface jumps; sample one at b - 1e-6 and at b + 1e-6. `out`: which way is outside, if the middle of a ring cannot tell; `flip`: or say it. */
  loft(name: string, as: number[], bs: number[], f: Sheet, { layers = 6, breaks = [] as number[], out, soft = .004, flip }: { layers?: number; breaks?: number[]; out?: (p: Point) => P3; soft?: number; flip?: boolean } = {}) {
    const nu = as.length - 1, nv = bs.length - 1, list = this.parts[name] ??= []; if (nu % ACROSS || nv % ALONG) throw new Error(`${name}: ${nu} x ${nv}`)
    flip ??= this.outward(f, as, bs, soft, breaks, out) < 0; if (flip) as = [...as].reverse()
    for (let v0 = 0; v0 < nv; v0 += ALONG) for (let u0 = 0; u0 < nu; u0 += ACROSS) {
      const base = this.room(CELL * (1 + layers)); list.push(base)
      for (let j = 0; j <= ALONG; j++) for (let i = 0; i <= ACROSS; i++) { const b = bs[v0 + j], [lo, hi] = this.edge(b, breaks); this.vertex(f, as[u0 + i], b, base, CELL, j * (ACROSS + 1) + i, layers, flip, lo, hi, soft) }
    }
  }
}
