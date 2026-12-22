import type { Lettering } from './text'
// Writes a room's shapes straight into packed arrays, 24 bytes a corner. Units inside: metres. Room frame: x to the right as seen from the street, y up, z OUT to the street, so the room lies at z = -depth.
// An item is made in its own frame (x right, y up, z = its front) and put in place with at().
export const MAT = { paint: 0, wood: 1, planks: 2, tile: 3, subway: 4, concrete: 5, carpet: 6, brick: 7, ceiling: 8, metal: 9, gloss: 10, fabric: 11, lamp: 12, text: 13, art: 14, books: 15, goods: 16, leaf: 17, mirror: 18, screen: 19,
  rug: 20, view: 21, terrazzo: 22, marble: 23, checker: 24, slats: 25, wallpaper: 26, herringbone: 27, hex: 28, label: 29, blind: 30, cork: 31, bottle: 32, glassy: 33 } as const
export type Mat = number
export const VERTS = 4096, INDICES = 7200, UNIT = 500        // corners and indices in one chunk; steps per metre
export interface Chunk { pos: Int16Array; nor: Int8Array; col: Uint8Array; info: Uint8Array; uv: Int16Array; index: Uint16Array; fine: boolean }
type V3 = [number, number, number]
export interface Block { x: number; d: number; hx: number; hd: number; yaw: number; y0: number; y1: number }

const MOST = 52000 // triangles of small things in one room; what comes later shows as painted shelves only
export class Maker {
  chunks: Chunk[] = []; blocks: Block[] = []; tris = 0
  /** Which half is wanted now: the room and its furniture, or the small things that only show from close by. */
  private inFine = false; private on: boolean
  private pos = new Int16Array(VERTS * 4); private nor = new Int8Array(VERTS * 4); private col = new Uint8Array(VERTS * 4); private info = new Uint8Array(VERTS * 4); private uv = new Int16Array(VERTS * 2); private ix = new Uint16Array(INDICES)
  private n = 0; private k = 0
  private tx = 0; private ty = 0; private tz = 0; private c = 1; private s = 0
  bound: [number, number] = [99, 99]                             // width and depth of the room: leaves of plants bend at its walls
  leaf = 0; param = 128                                         // which door leaf the next shapes hang on; the material's own number (0..255)
  constructor(readonly slot: number, readonly fine: boolean, private seed: number) { this.on = !fine }
  /** This room's own dice: the same throws on every visit. */
  r = () => { let t = this.seed = this.seed + 0x6d2b79f5 | 0; t = Math.imul(t ^ t >>> 15, 1 | t); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 }
  /** Work that only the second half does. It throws dice of its own, so that both halves lay the room out alike. */
  small(work: () => void) {
    if (this.inFine) return work()
    const own = this.r() * 4294967296 | 0; if (!this.fine || this.tris > MOST) return
    const was = this.seed; this.seed = own; this.inFine = this.on = true; work(); this.inFine = this.on = false; this.seed = was
  }
  get active() { return this.on }
  at(x: number, d: number, yaw = 0, y = 0) { this.tx = x; this.ty = y; this.tz = -d; this.c = Math.cos(yaw); this.s = Math.sin(yaw); return this }
  /** A place in the current item's frame, as room x and depth. */
  spot(x: number, z: number): [number, number] { return [this.tx + x * this.c + z * this.s, -(this.tz - x * this.s + z * this.c)] }
  get yaw() { return Math.atan2(this.s, this.c) }
  /** Something you cannot walk through: w wide, d deep about (x, z) in the item's frame. */
  block(w: number, d: number, y1: number, x = 0, z = 0, y0 = 0) { if (!this.fine) { const [a, b] = this.spot(x, z); this.blocks.push({ x: a, d: b, hx: w / 2, hd: d / 2, yaw: this.yaw, y0: this.ty + y0, y1: this.ty + y1 }) } }
  private room(v: number, i: number) { if (this.n + v > VERTS || this.k + i > INDICES) this.flush() }
  flush() {
    const n = this.n, k = this.k; if (!k) return
    this.chunks.push({ pos: this.pos.slice(0, n * 4), nor: this.nor.slice(0, n * 4), col: this.col.slice(0, n * 4), info: this.info.slice(0, n * 4), uv: this.uv.slice(0, n * 2), index: this.ix.slice(0, k), fine: this.fine })
    this.tris += k / 3; this.n = this.k = 0
  }
  private vert(x: number, y: number, z: number, nx: number, ny: number, nz: number, u: number, v: number, colour: number, mat: Mat) {
    const { c, s } = this, i = this.n++, p = i * 4, P = this.pos, N = this.nor, C = this.col, I = this.info
    let X = this.tx + x * c + z * s, Z = this.tz - x * s + z * c; if (mat === MAT.leaf) { X = Math.min(Math.max(X, .02), this.bound[0] - .02); Z = Math.max(Math.min(Z, -.24), .02 - this.bound[1]) }
    P[p] = Math.round(X * UNIT); P[p + 1] = Math.round((this.ty + y) * UNIT); P[p + 2] = Math.round(Z * UNIT)
    N[p] = Math.round((nx * c + nz * s) * 127); N[p + 1] = Math.round(ny * 127); N[p + 2] = Math.round((nz * c - nx * s) * 127)
    C[p] = colour >> 16; C[p + 1] = colour >> 8 & 255; C[p + 2] = colour & 255; C[p + 3] = this.param
    I[p] = this.slot; I[p + 1] = this.leaf; I[p + 2] = mat
    this.uv[i * 2] = Math.round(u * UNIT); this.uv[i * 2 + 1] = Math.round(v * UNIT)
    return i
  }
  private tri(a: number, b: number, c: number) { const X = this.ix; X[this.k++] = a; X[this.k++] = b; X[this.k++] = c }
  /** Four corners, anticlockwise seen from the front. uv: one pair a corner. */
  quad(a: V3, b: V3, c: V3, d: V3, colour: number, mat: Mat, uv: number[] | null = null) {
    if (!this.on) return; this.room(4, 6)
    const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = d[0] - a[0], vy = d[1] - a[1], vz = d[2] - a[2]
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = Math.hypot(nx, ny, nz) || 1; nx /= l; ny /= l; nz /= l
    const W = Math.hypot(ux, uy, uz), H = Math.hypot(vx, vy, vz), t = uv ?? [0, 0, W, 0, W, H, 0, H]
    const i = this.vert(...a, nx, ny, nz, t[0], t[1], colour, mat); this.vert(...b, nx, ny, nz, t[2], t[3], colour, mat); this.vert(...c, nx, ny, nz, t[4], t[5], colour, mat); this.vert(...d, nx, ny, nz, t[6], t[7], colour, mat)
    this.tri(i, i + 1, i + 2); this.tri(i, i + 2, i + 3)
  }
  /** x0..x1, y0..y1, z0..z1. skip: letters of the sides left out: l r b(ottom) t(op) k(back) f(ront). `u` turns the grain. */
  box(x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, colour: number, mat: Mat = 0, skip = y0 + this.ty < .002 ? 'b' : '', u = 0) {
    if (!this.on) return
    const has = (k: string) => !skip.includes(k), g = u + x0 * .37 + z0 * .61
    if (has('f')) this.quad([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], colour, mat, [g + x0, y0, g + x1, y0, g + x1, y1, g + x0, y1])
    if (has('k')) this.quad([x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0], colour, mat, [g + x1, y0, g + x0, y0, g + x0, y1, g + x1, y1])
    if (has('r')) this.quad([x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1], colour, mat, [g + z1, y0, g + z0, y0, g + z0, y1, g + z1, y1])
    if (has('l')) this.quad([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0], colour, mat, [g + z0, y0, g + z1, y0, g + z1, y1, g + z0, y1])
    if (has('t')) this.quad([x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0], colour, mat, [g + x0, z1, g + x1, z1, g + x1, z0, g + x0, z0])
    if (has('b')) this.quad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], colour, mat, [g + x0, z0, g + x1, z0, g + x1, z1, g + x0, z1])
  }
  /** A box by its middle, foot height and size. */
  cube(x: number, y: number, z: number, w: number, h: number, d: number, colour: number, mat: Mat = 0, skip?: string) { this.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, colour, mat, skip ?? (y + this.ty < .002 ? 'b' : '')) }
  /** A cushion or a casing: a box with rounded edges of radius r, shaded smooth. 44 triangles. */
  soft(x: number, y: number, z: number, w: number, h: number, d: number, r: number, colour: number, mat: Mat = 11) {
    if (!this.on) return; this.room(24, 132)
    r = Math.min(r, w / 2 - .001, h / 2 - .001, d / 2 - .001)
    const X = w / 2, Y = h / 2, Z = d / 2, i0 = this.n, id = (sx: number, sy: number, sz: number, axis: number) => i0 + ((sx > 0 ? 1 : 0) | (sy > 0 ? 2 : 0) | (sz > 0 ? 4 : 0)) * 3 + axis
    for (let k = 0; k < 8; k++) {
      const sx = k & 1 ? 1 : -1, sy = k & 2 ? 1 : -1, sz = k & 4 ? 1 : -1
      for (let a = 0; a < 3; a++) {
        const px = sx * (a === 0 ? X : X - r), py = sy * (a === 1 ? Y : Y - r), pz = sz * (a === 2 ? Z : Z - r)
        const nx = sx * (a === 0 ? .94 : .24), ny = sy * (a === 1 ? .94 : .24), nz = sz * (a === 2 ? .94 : .24)
        this.vert(x + px, y + Y + py, z + pz, nx, ny, nz, a === 0 ? pz : px, a === 1 ? pz : py, colour, mat)
      }
    }
    const face = (a: number, b: number, c: number, d: number) => { this.tri(a, b, c); this.tri(a, c, d) }
    for (const s of [1, -1]) { // six sides
      const f = (p: number[][], axis: number) => { const q = p.map(v => id(v[0], v[1], v[2], axis)); s > 0 ? face(q[0], q[1], q[2], q[3]) : face(q[3], q[2], q[1], q[0]) }
      f([[s, -1, 1], [s, -1, -1], [s, 1, -1], [s, 1, 1]], 0); f([[-1, s, 1], [1, s, 1], [1, s, -1], [-1, s, -1]], 1); f([[-1, -1, s], [1, -1, s], [1, 1, s], [-1, 1, s]], 2)
    }
    for (const a of [1, -1]) for (const b of [1, -1]) { // twelve edges
      const e = (p: number, q: number, r1: number, t: number) => a * b > 0 ? face(p, q, r1, t) : face(t, r1, q, p)
      e(id(a, b, 1, 0), id(a, b, -1, 0), id(a, b, -1, 1), id(a, b, 1, 1)); e(id(1, a, b, 1), id(-1, a, b, 1), id(-1, a, b, 2), id(1, a, b, 2)); e(id(b, 1, a, 2), id(b, -1, a, 2), id(b, -1, a, 0), id(b, 1, a, 0))
    }
    for (let k = 0; k < 8; k++) { const s = (k & 1 ? 1 : -1) * (k & 2 ? 1 : -1) * (k & 4 ? 1 : -1), i = i0 + k * 3; s > 0 ? this.tri(i, i + 1, i + 2) : this.tri(i, i + 2, i + 1) }
  }
  /** Upright round thing: a list of [radius, height] from the foot up, n sides. */
  lathe(x: number, z: number, y: number, profile: [number, number][], n: number, colour: number, mat: Mat = 10, cap = true) {
    if (!this.on) return; const m = profile.length; this.room((n + 1) * m + n + 1, n * 6 * (m - 1) + n * 3)
    const i0 = this.n
    for (let j = 0; j < m; j++) {
      const [r, h] = profile[j], a = profile[Math.max(j - 1, 0)], b = profile[Math.min(j + 1, m - 1)], dr = b[0] - a[0], dh = b[1] - a[1], l = Math.hypot(dr, dh) || 1
      for (let i = 0; i <= n; i++) { const t = i / n * Math.PI * 2, c = Math.cos(t), s = Math.sin(t); this.vert(x + c * r, y + h, z + s * r, c * dh / l, -dr / l, s * dh / l, i / n * 6.283 * Math.max(r, .02), h, colour, mat) }
    }
    for (let j = 0; j < m - 1; j++) for (let i = 0; i < n; i++) { const p = i0 + j * (n + 1) + i, q = p + n + 1; this.tri(p, q, q + 1); this.tri(p, q + 1, p + 1) }
    if (cap) { const [r, h] = profile[m - 1]; if (r > .004) { const c0 = this.n; for (let i = 0; i < n; i++) { const t = i / n * Math.PI * 2; this.vert(x + Math.cos(t) * r, y + h, z + Math.sin(t) * r, 0, 1, 0, Math.cos(t) * r, Math.sin(t) * r, colour, mat) } for (let i = 1; i < n - 1; i++) this.tri(c0, c0 + i + 1, c0 + i) } }
  }
  cyl(x: number, z: number, y0: number, y1: number, r: number, n: number, colour: number, mat: Mat = 9, r1 = r) { this.lathe(x, z, y0, [[r, 0], [r1, y1 - y0]], n, colour, mat) }
  /** A straight bar between two points, w by h thick (4 sides, no ends). */
  bar(a: V3, b: V3, w: number, colour: number, mat: Mat = 9, h = w) {
    if (!this.on) return
    const dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2], l = Math.hypot(dx, dy, dz) || 1, up: V3 = Math.abs(dy / l) > .95 ? [0, 0, 1] : [0, 1, 0]
    let sx = dy * up[2] - dz * up[1], sy = dz * up[0] - dx * up[2], sz = dx * up[1] - dy * up[0]; const m = Math.hypot(sx, sy, sz); sx *= w / 2 / m; sy *= w / 2 / m; sz *= w / 2 / m
    let tx = sy * dz - sz * dy, ty = sz * dx - sx * dz, tz = sx * dy - sy * dx; const q = Math.hypot(tx, ty, tz); tx *= h / 2 / q; ty *= h / 2 / q; tz *= h / 2 / q
    const P = (p: V3, i: number, j: number): V3 => [p[0] + sx * i + tx * j, p[1] + sy * i + ty * j, p[2] + sz * i + tz * j]
    for (const [i, j, k, o] of [[1, -1, 1, 1], [1, 1, -1, 1], [-1, 1, -1, -1], [-1, -1, 1, -1]]) this.quad(P(a, i, j), P(b, i, j), P(b, k, o), P(a, k, o), colour, mat)
  }
  /** A picture, sign or screen standing upright, its front towards z. */
  panel(x: number, y: number, z: number, w: number, h: number, colour: number, mat: Mat, uv = [0, 0, 1, 0, 1, 1, 0, 1]) { this.quad([x - w / 2, y, z], [x + w / 2, y, z], [x + w / 2, y + h, z], [x - w / 2, y + h, z], colour, mat, uv) }
  /** Lettering h high, centred on x with its foot at y. It brings its own ground, in `colour`; the ink picks itself. Returns its width. */
  text(l: Lettering | undefined, x: number, y: number, z: number, h: number, colour: number, most = 99) {
    if (!l) return 0; let w = h * l.w / l.h; if (w > most) { h *= most / w; w = most }
    const k = 1 / UNIT, a = l.x * k, b = (l.x + l.w) * k, t = l.y * k, f = (l.y + l.h) * k
    this.panel(x, y, z, w, h, colour, MAT.text, [a, f, b, f, b, t, a, t]); return w
  }
  /** A round blob of leaves or fruit: 8 triangles a piece. */
  gem(x: number, y: number, z: number, r: number, h: number, colour: number, mat: Mat = 17) {
    if (!this.on) return; this.room(6, 24); const i = this.n
    this.vert(x, y + h, z, 0, 1, 0, 0, 0, colour, mat); this.vert(x, y - h, z, 0, -1, 0, 0, 0, colour, mat)
    this.vert(x + r, y, z, 1, .2, 0, 0, 0, colour, mat); this.vert(x, y, z + r, 0, .2, 1, 0, 0, colour, mat); this.vert(x - r, y, z, -1, .2, 0, 0, 0, colour, mat); this.vert(x, y, z - r, 0, .2, -1, 0, 0, colour, mat)
    for (let k = 0; k < 4; k++) { const a = i + 2 + k, b = i + 2 + (k + 1) % 4; this.tri(i, b, a); this.tri(i + 1, a, b) }
  }
  /** A bent leaf from (x, y, z) outward at angle a: two quads, seen from both sides. */
  blade(x: number, y: number, z: number, a: number, long: number, wide: number, rise: number, droop: number, colour: number) {
    if (!this.on) return; this.room(10, 24); const c = Math.cos(a), s = Math.sin(a), i = this.n
    for (const up of [1, -1]) {
      const put = (t: number, h: number, w: number) => { for (const k of w ? [-1, 1] : [0]) this.vert(x + c * long * t - s * w * k, y + h, z + s * long * t + c * w * k, c * -.3 * up, .95 * up, s * -.3 * up, t, k * .5 + .5, colour, 17) }
      put(0, 0, wide * .25); put(.5, rise, wide / 2); put(1, rise - droop, 0)
    }
    for (const [o, f] of [[i, 0], [i + 5, 1]]) for (const t of [[0, 1, 3], [0, 3, 2], [2, 3, 4]]) f ? this.tri(o + t[0], o + t[2], o + t[1]) : this.tri(o + t[0], o + t[1], o + t[2])
  }
}
