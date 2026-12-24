import { BufferAttribute, BufferGeometry, Color, ShapeUtils, Vector2, Vector3 } from 'three'
/** What vehicles are built of. A model stands on y = 0 with its front along -z. */
export const PAINT = 0, GLASS = 1, TRIM = 2, HEAD = 3, TAIL = 4, PLATE = 5, HUB = 6,   // PAINT takes the instance colour, the rest their own
  /** moving vehicles only. Its own colour, but painted; matt; the lit route sign; lettering on paint; indicator lens; blue or red light */ GLOSS = 7, CLOTH = 8, SIGN = 9, LETTERS = 10, AMBER = 11, BEACON = 12,
  /** bus window, and the doorway behind the doors: both show the inside; a lit sign on a taxi's roof */ SALOON = 13, OPEN = 14, BOARD = 15,
  /** matt, and coloured by who it is (looks.ts); CLOTH and these can depend on what someone wears: `more` = WEAR.x */ TOP = 20, LEGS = 21, SKIN = 22, HAIR = 23, HELMET = 24, BAG = 25, SECOND = 26
/** `more` of parts that only some have */
export const WEAR = { always: 0, helmet: 1, bare: 2, bag: 3, pack: 4, long: 5 }
/** Moving parts, `now.bone`: 0 leans with the body; wheels in axles 1 to 6 (1 left front and 2 right front steer); see place.ts */
export const BONE = { left: 1, right: 2, rear: 3, rear2: 4, front2: 5, fork: 7, forkWheel: 8, crank: 10, pedal: 11, thigh: 13, shin: 15, foot: 17, fore: 19, aft: 20, bellows: 21, drum: 24, frame: 25, wiper: 26, wiper2: 27 }
const HEX = [0xffffff, 0x141c22, 0x101112, 0x6f7c86, 0x5a0907, 0xdadcd6, 0x8d9195, 0xffffff, 0x808080, 0x060606, 0x202020, 0x9a5a10, 0x1030b0, 0x141c22, 0x0c0e10, 0xf2ead2, ...Array(11).fill(0xffffff)]
export type P = [number, number, number]

export type V = number[]   // z (fraction of length), y; keyframes
/** Triangles gathered into one geometry, wound outward. Normals are smoothed except across folds sharper than 38 degrees. */
export function builder() {
  const pos: number[] = [], col: number[] = [], part: number[] = [], bone: number[] = [], more: number[] = [], own = new Map<number, P>(), c = new Color()
  /** `bone`: which moving part the next triangles belong to (pack.ts), 0 = the body; `more`: a number of their own */ const now = { bone: 0, more: 0, /** moves what follows sideways */ dx: 0, name: '' }
  const tri = (a: P, b: P, d: P, k: number, hex = HEX[k]) => { pos.push(a[0] + now.dx, a[1], a[2], b[0] + now.dx, b[1], b[2], d[0] + now.dx, d[1], d[2]); c.set(hex); for (let i = 0; i < 3; i++) { col.push(c.r, c.g, c.b); part.push(k); bone.push(now.bone); more.push(now.more) } }
  const quad = (a: P, b: P, d: P, e: P, k: number, hex?: number) => { tri(a, b, d, k, hex); tri(a, d, e, k, hex) }
  const box = (k: number, x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, hex?: number) => {
    const p = (x: number, y: number, z: number): P => [x ? x1 : x0, y ? y1 : y0, z ? z1 : z0]
    quad(p(0, 0, 0), p(0, 1, 0), p(1, 1, 0), p(1, 0, 0), k, hex); quad(p(0, 0, 1), p(1, 0, 1), p(1, 1, 1), p(0, 1, 1), k, hex)
    quad(p(0, 0, 0), p(0, 0, 1), p(0, 1, 1), p(0, 1, 0), k, hex); quad(p(1, 0, 0), p(1, 1, 0), p(1, 1, 1), p(1, 0, 1), k, hex)
    quad(p(0, 1, 0), p(0, 1, 1), p(1, 1, 1), p(1, 1, 0), k, hex); quad(p(0, 0, 0), p(1, 0, 0), p(1, 0, 1), p(0, 0, 1), k, hex)
  }
  /** A road wheel at side x: rounded tyre, rim, five spokes (near) or a plain disc (far). */
  const wheel = (x: number, z: number, r: number, w: number, fine: number) => {
    const s = Math.sign(x) || 1, sides = [8, 16, 28][fine], o = x + s * w / 2
    const at = (i: number, px: number, rr: number): P => { const t = i / sides * 2 * Math.PI * s; return [px, r + Math.sin(t) * rr, z + Math.cos(t) * rr] }
    for (let i = 0; i < sides; i++) {
      const a = (px: number, rr: number) => at(i, px, rr), b = (px: number, rr: number) => at(i + 1, px, rr)
      quad(a(x - s * w / 2, r), a(o - s * .025, r), b(o - s * .025, r), b(x - s * w / 2, r), TRIM)
      if (fine) {
        quad(a(o - s * .025, r), a(o, r * .67), b(o, r * .67), b(o - s * .025, r), TRIM)
        quad(a(o, r * .67), a(o + s * .008, r * .58), b(o + s * .008, r * .58), b(o, r * .67), HUB)
        tri([o - s * .02, r, z], b(o - s * .02, r * .6), a(o - s * .02, r * .6), TRIM)
      } else tri([o, r, z], b(o - s * .025, r), a(o - s * .025, r), TRIM)
    }
    if (!fine) { for (let i = 0; i < sides; i++) tri([o + s * .006, r, z], at(i + 1, o + s * .006, r * .55), at(i, o + s * .006, r * .55), HUB); return }
    const X = o + s * .006
    if (fine > 1) { // brake disc deep behind five forked spokes, a cap over the nuts, a ridge round the tyre
      const ring = (x: number, r0: number, r1: number, k: number, hex?: number) => { for (let i = 0; i < sides; i++) quad(at(i, x, r1), at(i, x, r0), at(i + 1, x, r0), at(i + 1, x, r1), k, hex) }
      ring(o - s * .018, .05, r * .44, HUB, 0x5a5d60); ring(o - s * .004, r * .8, r * .82, TRIM, 0x1c1d1f); ring(X + s * .012, 0, r * .15, HUB); ring(X + s * .013, 0, r * .07, TRIM)
      for (let k = 0; k < 5; k++) for (const e of [-1, 1]) {
        const t = k / 5 * 2 * Math.PI, p = (rr: number, da: number, out: number): P => [X + s * out, r + Math.sin(t + da * s) * rr, z + Math.cos(t + da * s) * rr], c = e * .2, d = .062
        const q = [p(r * .13, c * 1.5 - .3, .01), p(r * .61, c - d, 0), p(r * .61, c + d, 0), p(r * .13, c * 1.5 + .3, .01)]; quad(q[0], q[1], q[2], q[3], HUB)
        for (const [a, b] of [[0, 1], [3, 2]]) quad(q[a], q[b], [q[b][0] - s * .022, q[b][1], q[b][2]], [q[a][0] - s * .022, q[a][1], q[a][2]], HUB, 0x4a4d50)
      }
      return
    }
    for (let k = 0; k < 5; k++) {
      const t = k / 5 * 2 * Math.PI, p = (rr: number, da: number): P => [X, r + Math.sin(t + da * s) * rr, z + Math.cos(t + da * s) * rr]
      quad(p(r * .12, -.9), p(r * .6, -.16), p(r * .6, .16), p(r * .12, .9), HUB)
    }
  }
  /** Triangles or quads whose normals are known: each point comes with its own. */
  const smooth = (p: P[], n: P[], k: number, hex?: number) => { for (const t of p.length > 3 ? [[0, 1, 2], [0, 2, 3]] : [[0, 1, 2]]) { const at = pos.length / 3; t.forEach((i, j) => own.set(at + j, n[i])); tri(p[t[0]], p[t[1]], p[t[2]], k, hex) } }
  /** A round bar from a to b, r0 thick at a and r1 at b; `flat` squeezes it sideways (x). */
  const tube = (a: P, d: P, r0: number, r1: number, sides: number, k: number, hex?: number, caps = false, flat = 1) => {
    const u = new Vector3(d[0] - a[0], d[1] - a[1], d[2] - a[2]).normalize(), s = new Vector3(1, 0, 0); if (Math.abs(u.x) > .9) s.set(0, 0, 1); s.addScaledVector(u, -s.dot(u)).normalize(); const t = new Vector3().crossVectors(u, s)
    const n = (i: number): P => { const f = i / sides * 2 * Math.PI, x = Math.cos(f), y = Math.sin(f); return [s.x * x + t.x * y, s.y * x + t.y * y, s.z * x + t.z * y] }, at = (o: P, r: number, m: P): P => [o[0] + m[0] * r * flat, o[1] + m[1] * r, o[2] + m[2] * r]
    for (let i = 0; i < sides; i++) { const m = n(i), q = n(i + 1); smooth([at(a, r0, m), at(a, r0, q), at(d, r1, q), at(d, r1, m)], [m, q, q, m], k, hex); if (caps) { tri(a, at(a, r0, q), at(a, r0, m), k, hex); tri(d, at(d, r1, m), at(d, r1, q), k, hex) } }
  }
  /** An egg; `from` and `to` cut it off below and above (heights from -1 to 1), `tip` leans it forward by so many radians. */
  const ball = (o: P, r: P, sides: number, rings: number, k: number, hex?: number, from = -1, to = 1, tip = 0) => {
    const f0 = Math.asin(from), f1 = Math.asin(to), ct = Math.cos(tip), st = Math.sin(tip), lean = ([x, y, z]: P): P => [x, y * ct + z * st, z * ct - y * st]
    const at = (i: number, j: number) => { const a = i / sides * 2 * Math.PI, f = f0 + (f1 - f0) * j / rings, x = Math.cos(a) * Math.cos(f), y = Math.sin(f), z = Math.sin(a) * Math.cos(f), p = lean([x * r[0], y * r[1], z * r[2]]), l = Math.hypot(x / r[0], y / r[1], z / r[2]); return [[o[0] + p[0], o[1] + p[1], o[2] + p[2]] as P, lean([x / r[0] / l, y / r[1] / l, z / r[2] / l])] }
    for (let j = 0; j < rings; j++) for (let i = 0; i < sides; i++) { const q = [at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)]; smooth(q.map(e => e[0]), q.map(e => e[1]), k, hex) }
  }
  /** A flat picture: `now.more` tells which; its corners, bottom left first, go into the lowest two bits. */
  const label = (a: P, d: P, e: P, f: P, k: number, which: number, hex?: number) => { const i = more.length; quad(a, d, e, f, k, hex); [0, 1, 3, 0, 3, 2].forEach((c, j) => { more[i + j] = which * 4 + c }) }
  const done = () => {
    const n = pos.length / 3, face: Vector3[] = [], a = new Vector3(), b = new Vector3(), d = new Vector3(), at = new Map<number, number[]>(), keys: number[] = []
    for (let i = 0; i < n; i += 3) {
      a.fromArray(pos, i * 3); b.fromArray(pos, i * 3 + 3); d.fromArray(pos, i * 3 + 6)
      face.push(b.sub(a).cross(d.sub(a)).clone())
    }
    for (let i = 0; i < n; i++) { const r = (k: number) => Math.round(pos[i * 3 + k] * 1000) + 65536, key = (r(0) * 131072 + r(1)) * 131072 + r(2); keys.push(key); let l = at.get(key); if (!l) at.set(key, l = []); l.push(i / 3 | 0) }
    const nor = new Float32Array(n * 3), mine = new Vector3()
    for (let i = 0; i < n; i++) {
      const known = own.get(i); if (known) { nor.set(known, i * 3); continue }
      const f = face[i / 3 | 0]; mine.copy(f).normalize(); a.set(0, 0, 0)
      for (const j of at.get(keys[i])!) if (b.copy(face[j]).normalize().dot(mine) > .79) a.add(face[j])
      a.normalize().toArray(nor, i * 3)
    }
    const g = new BufferGeometry()
    g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3)); g.setAttribute('normal', new BufferAttribute(nor, 3))
    g.setAttribute('color', new BufferAttribute(new Float32Array(col), 3)); g.setAttribute('aPart', new BufferAttribute(new Float32Array(part), 1))
    g.setAttribute('aDoor', new BufferAttribute(new Float32Array(n * 3).fill(99), 3)); g.userData = { bone, more }; return g
  }
  return { now, tri, quad, box, wheel, smooth, tube, ball, label, done }
}

export const curve = (k: V[], f: number) => {
  if (f <= k[0][0]) return k[0][1]
  for (let i = 1; i < k.length; i++) if (f <= k[i][0]) return k[i - 1][1] + (k[i][1] - k[i - 1][1]) * (f - k[i - 1][0]) / (k[i][0] - k[i - 1][0])
  return k[k.length - 1][1]
}

export type B = ReturnType<typeof builder>

type Rim = (z: number, y: number) => [part: number, hex?: number]
/** A solid with straight sides, given by its outline seen from the side ([z, y], any way round, hollows allowed): `hw` half its width, `e` how much its edges are taken off. `rim` paints the faces that run across. */
export function slab(b: B, line: [number, number][], hw: number, e: number, k: number, hex?: number, rim: Rim = () => [k, hex]) {
  const n = line.length, v = line.map(p => new Vector2(...p)), turn = ShapeUtils.area(v) > 0 ? 1 : -1, inner = v.map((p, i) => {
    const a = v[(i + n - 1) % n], c = v[(i + 1) % n], u = p.clone().sub(a).normalize(), w = c.clone().sub(p).normalize(), m = new Vector2(-u.y - w.y, u.x + w.x).multiplyScalar(turn), l = m.lengthSq() || 1; return p.clone().addScaledVector(m, Math.min(2 / l, 1.4) * e)
  })
  for (const t of ShapeUtils.triangulateShape(inner, [])) for (const s of [-1, 1]) { const q = t.map(i => [s * hw, inner[i].y, inner[i].x] as P); if (s * turn > 0) b.tri(q[0], q[2], q[1], k, hex); else b.tri(q[0], q[1], q[2], k, hex) }
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n, [K, H] = rim((v[i].x + v[j].x) / 2, (v[i].y + v[j].y) / 2), at = (x: number, p: Vector2): P => [x, p.y, p.x], put = (p: P[], kk = K, hh = H) => { if (turn > 0) b.quad(p[0], p[1], p[2], p[3], kk, hh); else b.quad(p[3], p[2], p[1], p[0], kk, hh) }
    put([at(-hw + e, v[i]), at(-hw + e, v[j]), at(hw - e, v[j]), at(hw - e, v[i])])
    if (e) { put([at(hw - e, v[i]), at(hw - e, v[j]), at(hw, inner[j]), at(hw, inner[i])], K === TRIM ? K : k, K === TRIM ? H : hex); put([at(-hw, inner[i]), at(-hw, inner[j]), at(-hw + e, v[j]), at(-hw + e, v[i])], K === TRIM ? K : k, K === TRIM ? H : hex) }
  }
}
/** The lower edge of a side between z0 and z1 at height y, with a hollow for each axle: points for slab(), front to back. */
export function belly(z0: number, z1: number, y: number, axles: number[], r: number, gap: number, fine: number): [number, number][] {
  const out: [number, number][] = [[z0, y]], n = [3, 5, 8][fine]
  for (const a of axles) { const R = r + gap, half = Math.sqrt(Math.max(R * R - (y - r) ** 2, 0)), f0 = Math.atan2(y - r, -half); for (let i = 0; i <= n; i++) { const f = f0 + (Math.atan2(y - r, half) - f0) * i / n + (f0 < 0 ? -2 * Math.PI * i / n : 0); out.push([a + Math.cos(f) * R, r + Math.sin(f) * R]) } }
  out.push([z1, y]); return out
}
/** A truck's or bus's wheel: deep steel disc with holes, a hub that stands out, flat black tyre. */
export function bigWheel(b: B, x: number, z: number, r: number, w: number, fine: number, hex = 0xb4b8bb) {
  const s = Math.sign(x), sides = [10, 18, 28][fine], o = x + s * w / 2, at = (i: number, px: number, rr: number): P => { const t = i / sides * 2 * Math.PI * s; return [px, r + Math.sin(t) * rr, z + Math.cos(t) * rr] }
  const ring = (x0: number, r0: number, x1: number, r1: number, k: number, h?: number) => { for (let i = 0; i < sides; i++) if (r1) b.quad(at(i, x0, r0), at(i, x1, r1), at(i + 1, x1, r1), at(i + 1, x0, r0), k, h); else b.tri(at(i, x0, r0), at(i, x1, 0), at(i + 1, x0, r0), k, h) }
  ring(o - s * .03, r, x - s * w / 2, r, TRIM); ring(o, r * .93, o - s * .03, r, TRIM); ring(o - s * .01, r * .66, o, r * .93, TRIM); ring(o - s * .02, r * .6, o - s * .01, r * .66, HUB, hex)
  if (!fine) { ring(o - s * .09, 0, o - s * .02, r * .6, HUB, hex); ring(o - s * .09, 0, o - s * .02, r * .6, HUB, hex); return }
  ring(o - s * .1, r * .5, o - s * .02, r * .6, HUB, 0x85898c); ring(o - s * .07, r * .27, o - s * .1, r * .5, HUB, hex); ring(o + s * .02, r * .2, o - s * .07, r * .24, HUB, hex); ring(o + s * .03, 0, o + s * .02, r * .2, HUB, 0x8a8e90)
  for (let i = 0; i < 8; i++) { const t = (i + .5) / 8 * 2 * Math.PI, c: P = [o - s * .083, r + Math.sin(t) * r * .39, z + Math.cos(t) * r * .39], q = (f: number): P => [c[0], c[1] + Math.sin(f) * r * .062, c[2] + Math.cos(f) * r * .062]; b.quad(q(0), q(1.57), q(3.14), q(4.71), TRIM) }
}
/** Wheels of a big vehicle, each on its axle: bones 1, 2, then 3 and on. */
export function bigWheels(b: B, front: number[], rear: number[], hw: number, r: number, fine: number, hex?: number, w = .3) {
  for (const s of [-1, 1]) { front.forEach((z, i) => { b.now.bone = i ? BONE.front2 : s < 0 ? BONE.left : BONE.right; bigWheel(b, s * (hw - w / 2 - .02), z, r, w, fine, hex) }); rear.forEach((z, i) => { b.now.bone = BONE.rear + i; bigWheel(b, s * (hw - w / 2 - .02), z, r, w, fine, hex) }) }
  b.now.bone = 0
}
/** A flat picture or panel: across the vehicle (facing z) or along its side (facing x), corners given by two opposite points; read from outside, left to right. */
export const across = (b: B, k: number, x0: number, x1: number, y0: number, y1: number, z: number, faces: -1 | 1, which = 0, hex?: number) => faces < 0 ? b.label([x1, y0, z], [x0, y0, z], [x0, y1, z], [x1, y1, z], k, which, hex) : b.label([x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z], k, which, hex)
export const along = (b: B, k: number, x: number, z0: number, z1: number, y0: number, y1: number, which = 0, hex?: number) => x < 0 ? b.label([x, y0, z0], [x, y0, z1], [x, y1, z1], [x, y1, z0], k, which, hex) : b.label([x, y0, z1], [x, y0, z0], [x, y1, z0], [x, y1, z1], k, which, hex)
