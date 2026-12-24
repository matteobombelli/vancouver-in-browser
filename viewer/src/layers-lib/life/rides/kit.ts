import { BufferAttribute, BufferGeometry, Color } from 'three'
/** What a face is made of (alpha of its colour): draw.ts paints it. */
export const PART = { own: 0, paint: 1, trim: 2, cloth: 3, glass: 4, lamp: 5, shell: 6, ends: 7, main: 8, jib: 9, oar: 10, paddle: 11, rotor: 12, crew: 13, box: 14, spin: 15 } as const
export type P = [number, number, number]
const cross = (a: P, b: P): P => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], sub = (a: P, b: P): P => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], unit = (a: P): P => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l] }
const HAIR = [0x1c1512, 0x3a2618, 0x6b4a2c, 0x141214, 0x9a8a70], LEGS = [0x2b3140, 0x3a4658, 0x5d564a, 0x23262b, 0x8a7f6a, 0x4a5462], VESTS = [0xc23a24, 0x1f4d86, 0xd9a326, 0x2b2f35, 0x2f7a5c]
/** Builds one body: nose along -z, y up from the rail, the water or the ground. */
export class Kit {
  private at: number[] = []; private nor: number[] = []; private col: number[] = []; private tri: number[] = []; private c = [1, 1, 1, 0]
  constructor(readonly fine: boolean) {}
  /** What the next faces are made of. */
  as(part: number, hex = 0xffffff) { const c = new Color(hex); this.c = [c.r, c.g, c.b, part / 255]; return this }
  private put(p: P, n: P) { this.at.push(...p); this.nor.push(...n); this.col.push(...this.c); return this.at.length / 3 - 1 }
  /** Four corners, counterclockwise as seen from outside; with their own normals or flat. */
  quad(a: P, b: P, c: P, d: P, n?: P[]) { const f = unit(cross(sub(c, a), sub(d, b))), i = [a, b, c, d].map((p, k) => this.put(p, n ? n[k] : f)); this.tri.push(i[0], i[1], i[2], i[0], i[2], i[3]); return this }
  tri3(a: P, b: P, c: P) { const f = unit(cross(sub(b, a), sub(c, a))); this.tri.push(this.put(a, f), this.put(b, f), this.put(c, f)); return this }
  /** A box from x0..x1, y0..y1, z0..z1; its top drawn in by `lean` (x, z at the nose, z at the tail) metres. */
  box(x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, lean: P = [0, 0, 0], under = false) {
    const [u, f, r] = lean, a: P[] = [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]], b: P[] = [[x0 + u, y1, z0 + f], [x1 - u, y1, z0 + f], [x1 - u, y1, z1 - r], [x0 + u, y1, z1 - r]]
    for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; this.quad(a[j], a[i], b[i], b[j]) } this.quad(b[3], b[2], b[1], b[0]); if (under) this.quad(a[0], a[1], a[2], a[3]); return this
  }
  /** A skin over rings with the same number of points each, listed from nose to tail, every ring clockwise as seen from the nose. Soft where faces meet at less than about 40 degrees. `as` may change what a face (ring, point) is made of. */
  loft(rings: P[][], o: { closed?: boolean; caps?: boolean; as?: (ring: number, point: number) => void } = {}) {
    const n = rings[0].length; if (o.closed !== false) { // rings that run the other way round are turned: a face must look outwards, draw.ts asks where it looks
      let out = 0; for (let i = 1; i < rings.length; i++) { const both = [...rings[i - 1], ...rings[i]], mid = [0, 1, 2].map(q => both.reduce((s, p) => s + p[q], 0) / both.length) as P; for (let k = 0; k < n; k++) { const a = rings[i - 1][k], b = rings[i - 1][(k + 1) % n], c = rings[i][(k + 1) % n], f = cross(sub(c, a), sub(rings[i][k], b)), v = sub(a, mid); out += f[0] * v[0] + f[1] * v[1] + f[2] * v[2] } }
      if (out < 0) { const as = o.as; rings = rings.map(r => r.slice().reverse()); if (as) o = { ...o, as: (r, k) => as(r, (2 * n - 2 - k) % n) } }
    }
    const m = o.closed === false ? n - 1 : n, face = rings.slice(1).map((r, i) => Array.from({ length: m }, (_, k) => { const a = rings[i][k], b = rings[i][(k + 1) % n], c = r[(k + 1) % n], d = r[k]; return unit(cross(sub(c, a), sub(d, b))) }))
    for (let i = 0; i < face.length; i++) for (let k = 0; k < m; k++) {
      const f = face[i][k]; if (!f[0] && !f[1] && !f[2]) continue; o.as?.(i, k)
      const soft = (di: number, dk: number): P => { const s: P = [...f]; for (const [a, b] of [[di, 0], [0, dk], [di, dk]]) { const kk = o.closed === false ? k + b : (k + b + m) % m, g = face[i + a]?.[kk]; if (g && g[0] * f[0] + g[1] * f[1] + g[2] * f[2] > .76) for (let q = 0; q < 3; q++) s[q] += g[q] } return unit(s) }
      const a = rings[i][k], b = rings[i][(k + 1) % n], c = rings[i + 1][(k + 1) % n], d = rings[i + 1][k]; this.quad(a, b, c, d, [soft(-1, -1), soft(-1, 1), soft(1, 1), soft(1, -1)])
    }
    if (o.caps !== false) for (const [r, way] of [[rings[0], 1], [rings[rings.length - 1], -1]] as const) for (let k = 1; k < n - 1; k++) { o.as?.(way > 0 ? -1 : -2, k); way > 0 ? this.tri3(r[0], r[k + 1], r[k]) : this.tri3(r[0], r[k], r[k + 1]) }
    return this
  }
  /** A round bar from a to b, thinner at its end if r2 is given. */
  tube(a: P, b: P, r: number, sides = 6, r2 = r, caps = true) {
    const w = unit(sub(b, a)), u = unit(cross(Math.abs(w[1]) > .9 ? [1, 0, 0] : [0, 1, 0], w)), v = cross(w, u), ring = (c: P, q: number) => Array.from({ length: sides }, (_, k): P => { const t = -k / sides * 2 * Math.PI, x = Math.cos(t) * q, y = Math.sin(t) * q; return [c[0] + u[0] * x + v[0] * y, c[1] + u[1] * x + v[1] * y, c[2] + u[2] * x + v[2] * y] })
    return this.loft([ring(a, r), ring(b, r2)], { caps })
  }
  /** Somebody: y = the seat, or the ground if they stand; faces the nose. hands: where both hands are [x, height over the seat, z], or on the lap. */
  man(x: number, y: number, z: number, cloth: number, skin: number, stands = false, part: number = PART.cloth, hands?: P) {
    const h = Math.abs(Math.round(x * 31 + z * 17 + y * 5 + cloth)), hair = HAIR[h % 5], legs = LEGS[h % 6], n = this.fine ? 8 : 4, b = stands ? .84 : 0, ring = (up: number, w: number, d: number, dz: number) => Array.from({ length: n }, (_, k): P => { const t = -(k + .5) / n * 2 * Math.PI; return [x + Math.cos(t) * w, y + b + up, z + dz + Math.sin(t) * d] }), skinned = (hex: number, rings: P[][], caps = false) => this.as(part, hex).loft(rings, { caps })
    if (!this.fine) {
      if (stands) skinned(legs, [ring(-.84, .1, .1, 0), ring(.02, .17, .12, 0)]); skinned(cloth, [ring(0, .17, .12, 0), ring(.42, .23, .14, -.03), ring(.56, .1, .08, -.03)])
      return this.as(part, skin).loft([ring(.55, .05, .05, -.03), ring(.66, .1, .11, -.04), ring(.78, .085, .1, -.03), ring(.83, .02, .03, -.03)], { caps: false, as: r => this.as(part, r === 2 ? hair : skin) })
    }
    const at = (u: number, v: number, w: number): P => [x + u, y + b + v, z + w], limb = (hex: number, a: P, c: P, r: number, r2: number, caps = false) => this.as(part, hex).tube(a, c, r, 6, r2, caps), vest = h % 9 < 4 ? VESTS[h % 5] : 0
    for (const s of [-1, 1]) { // legs, arms
      if (stands) { limb(legs, at(s * .09, .02, 0), at(s * .11, -.8, 0), .088, .06); this.as(part, 0x24211f).box(x + s * .11 - .05, x + s * .11 + .05, y, y + .09, z - .17, z + .09, [.01, .06, 0]) } else { limb(legs, at(s * .09, .09, .02), at(s * .11, .1, -.42), .088, .07); limb(legs, at(s * .11, .12, -.4), at(s * .11, -.28, -.42), .066, .05, true) }
      const e = hands ? at(s * .25, .27, -.13) : at(s * .27, .25, .02), f = hands ? at(s * hands[0], hands[1], hands[2]) : stands ? at(s * .26, .02, -.05) : at(s * .09, .16, -.27); limb(cloth, at(s * .185, .5, -.02), e, .056, .046); limb(cloth, e, f, .045, .034); this.as(part, skin).box(f[0] - .035, f[0] + .035, f[1] - .03, f[1] + .035, f[2] - .07, f[2] + .02, [.01, .01, 0], true)
    }
    skinned(cloth, [ring(0, .165, .12, 0), ring(.2, .155, .11, -.01), ring(.38, .19, .125, -.02), ring(.5, .185, .1, -.02), ring(.57, .075, .07, -.02)]); if (vest) skinned(vest, [ring(.1, .18, .145, -.01), ring(.26, .185, .155, -.02), ring(.45, .17, .15, -.02), ring(.5, .15, .1, -.02)])
    skinned(skin, [ring(.55, .05, .05, -.015), ring(.625, .042, .056, -.045), ring(.665, .064, .078, -.045), ring(.72, .076, .095, -.04), ring(.77, .078, .098, -.04), ring(.82, .07, .09, -.04), ring(.86, .03, .04, -.04)])
    const cap = h % 7 === 0, long = h % 3 === 0, top = cap ? VESTS[(h >> 2) % 5] : hair; if (long) skinned(hair, [ring(.52, .085, .03, .055), ring(.7, .09, .06, .035)]); skinned(hair, [ring(.665, .066, .07, .012), ring(.75, .086, .085, .008)]); skinned(top, [ring(.75, .086, .085, .008), ring(.815, .086, .106, -.026), ring(.865, .06, .078, -.032), ring(.888, .008, .01, -.032)]); if (cap) this.as(part, top).box(x - .07, x + .07, y + b + .8, y + b + .815, z - .24, z - .1, [.02, .02, 0], true)
    const spot = (hex: number, u: number, v: number, w: number, w2: number, h2: number) => this.as(part, hex).quad(at(u + w2, v - h2, w), at(u - w2, v - h2, w), at(u - w2, v + h2, w), at(u + w2, v + h2, w)); for (const s of [-1, 1]) { spot(0x1d1512, s * .029, .762, -.135, .011, .007); spot(hair, s * .031, .784, -.133, .016, .004) } spot(0x7d4038, 0, .69, -.12, .02, .004)
    return this.as(part, skin).tri3(at(0, .762, -.13), at(.013, .718, -.13), at(0, .722, -.156)).tri3(at(0, .762, -.13), at(0, .722, -.156), at(-.013, .718, -.13)).tri3(at(.013, .718, -.13), at(-.013, .718, -.13), at(0, .722, -.156))
  }
  get triangles() { return this.tri.length / 3 }
  done() { const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(new Float32Array(this.at), 3)); g.setAttribute('normal', new BufferAttribute(new Float32Array(this.nor), 3)); g.setAttribute('color', new BufferAttribute(new Uint8Array(this.col.map(v => Math.round(Math.min(Math.max(v, 0), 1) * 255))), 4, true)); g.setIndex(this.tri); return g }
}
