import { BatchedMesh, Vector4, BufferAttribute, BufferGeometry, Color, DoubleSide, DynamicDrawUsage, Euler, Frustum, InstancedBufferAttribute, InstancedMesh, Matrix4, MeshBasicMaterial, MeshStandardMaterial, PerspectiveCamera, PlaneGeometry, Quaternion, ShapeUtils, Sphere, Vector2, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
import { hidden, news } from '../core/hidden'
import { parts, offsets, type Tile } from '../core/parts'
import { quality } from '../core/quality'
// Parked vehicles from pipeline/cars/pack.py, streamed per source tile. Every model stands on y = 0 with its front along -z, wheels at z = -/+ .31 length.
const HERO = 14, CLOSE = 45, NEAR = 120, FAR = 900, CELL = 100, SLOTS = 700
// most drawn at once, whatever the city holds: cells are filled nearest first, so the farthest are the ones left out
const MOST = 7000, SHADOWS = 4000
const PAINT = 0, GLASS = 1, TRIM = 2, HEAD = 3, TAIL = 4, PLATE = 5, HUB = 6   // PAINT takes the instance colour, the rest their own
const HEX = [0xffffff, 0x141c22, 0x101112, 0x6f7c86, 0x5a0907, 0xdadcd6, 0x8d9195]
const PAINTS = { white: 0xdfe1e2, silver: 0x9da1a6, grey: 0x5c6066, black: 0x16181c, blue: 0x1b3d78, red: 0x981a16, green: 0x1f4a37, beige: 0xa39474 } as Record<string, number>
type P = [number, number, number]

type V = number[]   // z (fraction of length), y; keyframes
/** Triangles gathered into one geometry, wound outward. Normals are smoothed except across folds sharper than 38 degrees. */
function builder() {
  const pos: number[] = [], col: number[] = [], part: number[] = [], c = new Color()
  const tri = (a: P, b: P, d: P, k: number, hex = HEX[k]) => { pos.push(...a, ...b, ...d); c.set(hex); for (let i = 0; i < 3; i++) { col.push(c.r, c.g, c.b); part.push(k) } }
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
  const done = () => {
    const n = pos.length / 3, face: Vector3[] = [], a = new Vector3(), b = new Vector3(), d = new Vector3(), at = new Map<string, number[]>(), keys: string[] = []
    for (let i = 0; i < n; i += 3) {
      a.fromArray(pos, i * 3); b.fromArray(pos, i * 3 + 3); d.fromArray(pos, i * 3 + 6)
      face.push(b.sub(a).cross(d.sub(a)).clone())
    }
    for (let i = 0; i < n; i++) { const key = [0, 1, 2].map(k => Math.round(pos[i * 3 + k] * 1000)).join(); keys.push(key); let l = at.get(key); if (!l) at.set(key, l = []); l.push(i / 3 | 0) }
    const nor = new Float32Array(n * 3), own = new Vector3()
    for (let i = 0; i < n; i++) {
      const f = face[i / 3 | 0]; own.copy(f).normalize(); a.set(0, 0, 0)
      for (const j of at.get(keys[i])!) if (b.copy(face[j]).normalize().dot(own) > .79) a.add(face[j])
      a.normalize().toArray(nor, i * 3)
    }
    const g = new BufferGeometry()
    g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3)); g.setAttribute('normal', new BufferAttribute(nor, 3))
    g.setAttribute('color', new BufferAttribute(new Float32Array(col), 3)); g.setAttribute('aPart', new BufferAttribute(new Float32Array(part), 1))
    g.setAttribute('aDoor', new BufferAttribute(new Float32Array(n * 3).fill(99), 3)); return g
  }
  return { tri, quad, box, wheel, done }
}
type B = ReturnType<typeof builder>

const curve = (k: V[], f: number) => {
  if (f <= k[0][0]) return k[0][1]
  for (let i = 1; i < k.length; i++) if (f <= k[i][0]) return k[i - 1][1] + (k[i][1] - k[i - 1][1]) * (f - k[i - 1][0]) / (k[i][0] - k[i - 1][0])
  return k[k.length - 1][1]
}

interface Body {
  L: number; W: number; H: number
  top: V[]                    // roof line: [z / L, height], nose to tail
  ws: number; rf: number; rr: number; rb: number   // windscreen foot and head, rear window head and foot (z / L)
  belt: [number, number]      // window sill at front and back
  r: number; sill: number
  doors: [number, number, number]   // front edge of front door, between doors, back of rear door (z / L)
  quarter?: boolean           // a third side window
  blind?: boolean             // no side glass behind the doors' first window (van)
  bed?: boolean; clad?: boolean
  taper?: number              // how much narrower the ends are
}
const BODY: Record<string, Body> = {
  hatchback: { L: 4.3, W: 1.8, H: 1.5, r: .33, sill: .2, belt: [.96, 1.08], ws: -.24, rf: -.05, rr: .37, rb: .475, doors: [-.19, .06, .29], quarter: true,
    top: [[-.5, .68], [-.485, .76], [-.44, .83], [-.35, .9], [-.24, .97], [-.15, 1.24], [-.05, 1.43], [.07, 1.5], [.21, 1.48], [.37, 1.4], [.475, 1.08], [.49, .99], [.5, .8]] },
  sedan: { L: 4.8, W: 1.84, H: 1.45, r: .33, sill: .2, belt: [.95, 1.04], ws: -.2, rf: -.03, rr: .18, rb: .355, doors: [-.16, .04, .22],
    top: [[-.5, .66], [-.485, .74], [-.44, .8], [-.33, .88], [-.2, .96], [-.11, 1.25], [-.03, 1.41], [.06, 1.45], [.18, 1.39], [.27, 1.21], [.355, 1.05], [.43, 1.06], [.485, 1.03], [.5, .84]] },
  suv: { L: 4.7, W: 1.92, H: 1.72, r: .37, sill: .28, belt: [1.11, 1.22], ws: -.23, rf: -.07, rr: .4, rb: .485, doors: [-.18, .07, .29], quarter: true, clad: true,
    top: [[-.5, .76], [-.485, .9], [-.45, .99], [-.35, 1.06], [-.23, 1.13], [-.15, 1.46], [-.07, 1.66], [.05, 1.72], [.22, 1.71], [.4, 1.63], [.485, 1.22], [.493, 1.08], [.5, .82]] },
  pickup: { L: 5.6, W: 2, H: 1.92, r: .39, sill: .34, belt: [1.24, 1.28], ws: -.25, rf: -.14, rr: .065, rb: .09, doors: [-.21, -.06, .07], bed: true, clad: true,
    top: [[-.5, .88], [-.485, 1.08], [-.45, 1.17], [-.34, 1.21], [-.25, 1.25], [-.19, 1.66], [-.14, 1.87], [-.05, 1.92], [.065, 1.89], [.09, 1.28], [.105, 1.19], [.485, 1.19], [.5, 1.02]] },
  van: { L: 5.2, W: 2, H: 2.2, r: .36, sill: .28, belt: [1.22, 1.3], ws: -.36, rf: -.23, rr: .48, rb: .497, doors: [-.32, -.13, .14], blind: true, taper: .07,
    top: [[-.5, .78], [-.485, .98], [-.44, 1.12], [-.36, 1.22], [-.3, 1.7], [-.23, 2.08], [-.12, 2.2], [.3, 2.2], [.48, 2.16], [.489, 2.1], [.497, 1.3], [.5, .9]] },
}

/** A car body lofted nose to tail through cross-sections; `fine` for the close version. */
function loft(b: B, d: Body, fine: number, end = .5) {
  const { L, W, r, sill } = d, axle = .31, ra = r + .065, hw = W / 2
  const belt = (f: number) => d.belt[0] + (d.belt[1] - d.belt[0]) * Math.min(1, Math.max(0, (f - d.ws) / (d.rb - d.ws)))
  const zb = d.doors[1], quarterEnd = d.rr + (d.rb - d.rr) * .3, pillar = .045 / L
  const windows: [number, number][] = [[d.ws, zb - pillar]]
  if (!fine && !d.blind) windows[0] = [d.ws, d.bed ? d.rr - .01 : quarterEnd]
  else if (!d.blind) {
    const back = d.doors[2] - .03 / L
    windows.push([zb + pillar, Math.min(back, d.bed ? d.rr - .01 : quarterEnd)])
    if (d.quarter) windows.push([back + .11 / L, quarterEnd])
  }
  // stations: the roof line's own points, window edges, and the wheel arches
  const arch = ([[-1, 0, 1], [-1, -.7, 0, .7, 1], [-1, -.89, -.68, -.36, 0, .36, .68, .89, 1]][fine]).flatMap(u => [-axle + u * ra / L, axle + u * ra / L]).filter(f => f < end)
  const must = [...arch, ...windows.flat().filter(f => f <= end), d.ws, d.rf, d.rr, d.rb, -.5, end, ...(fine > 1 && !d.blind ? [d.ws - .1 / L] : [])]
  const fs = [...must]
  for (const [f] of d.top) if (!fs.some(g => Math.abs(g - f) * L < (fine ? .2 : .6))) fs.push(f)
  fs.sort((a, c) => a - c)
  for (let i = fs.length - 2; i > 0; i--) if ((fs[i + 1] - fs[i]) * L < .035) fs.splice(i, 1)   // slivers
  const station = (f: number): { p: P[]; arched: boolean } => {
    const z = f * L, top = curve(d.top, f), e = Math.max(0, (Math.abs(f) - .36) / .14), w = hw * (1 - (d.taper ?? .2) * e ** 2.6)
    let yb = sill, arched = false
    for (const a of [-axle, axle]) { const u = (z - a * L) / ra; if (Math.abs(u) <= 1.001) { yb = Math.max(sill, r + ra * Math.sqrt(Math.max(0, 1 - u * u))); arched = true } }
    const bl = Math.min(belt(f), top - .045), glassed = f > d.ws && f < d.rb
    const y2 = Math.max(yb + .045, sill + .14), y3 = Math.max(sill + (bl - sill) * .52, y2 + .01), y4 = Math.max(bl - .13, y3 + .01), y5 = Math.max(bl, y4 + .01)
    const gy = glassed ? Math.max(top - .085, y5 + .005) : y5 + (top - y5) * .55, h = Math.min(1, Math.max(0, (gy - y5) / (d.H - y5)))
    const gx = glassed ? w * (.91 - .17 * h) : w * .8
    const p: [number, number][] = [[0, sill], [w * .965, yb], [w * .99, y2], [w, y3], [w * .985, y4], [w * .925, y5], [gx, gy], [glassed ? gx * .87 : w * .56, Math.max(top - .025, gy + .003)], [0, Math.max(top, gy + .006)]]
    return { p: p.map(([x, y]) => [x, y, z] as P), arched }
  }
  const st = fs.map(station), ring = [[0, 1, 4, 5, 6, 8], [0, 1, 2, 4, 5, 6, 7, 8], [0, 1, 2, 3, 4, 5, 6, 7, 8]][fine]
  const mirror = (p: P): P => [-p[0], p[1], p[2]]
  for (let i = 0; i + 1 < fs.length; i++) {
    const A = st[i], C = st[i + 1], f = (fs[i] + fs[i + 1]) / 2, arched = A.arched && C.arched
    for (let k = 0; k + 1 < ring.length; k++) {
      const j = ring[k], n = ring[k + 1]
      let kind = PAINT, hex: number | undefined
      if (j === 0) kind = TRIM
      else if (j === 1 && (arched || d.clad)) kind = TRIM
      else if (j === 5 && windows.some(([u, v]) => f > u && f < v)) kind = GLASS
      else if (j === 5 && fine && f > d.ws && f < windows[windows.length - 1][1]) kind = TRIM // the posts between the doors are black
      else if (fine > 1 && j >= 6 && !d.blind && f < d.ws && f > d.ws - .1 / L) kind = TRIM // louvres at the foot of the windscreen
      else if (j >= 6) {
        if (d.bed && f > d.rb) { kind = TRIM; hex = 0x1b1d1f }
        else if (n === 8 && ((f > d.ws && f < d.rf) || (!d.blind && !d.bed && f > d.rr && f < d.rb) || (d.bed && f > d.rr && f < d.rb))) kind = GLASS
      }
      const quad = (u: P, v: P, x: P, y: P) => b.quad(u, v, x, y, kind, hex)
      quad(A.p[j], A.p[n], C.p[n], C.p[j]); quad(mirror(A.p[j]), mirror(C.p[j]), mirror(C.p[n]), mirror(A.p[n]))
      if (fine > 1 && j === 4 && f > d.ws && f < windows[windows.length - 1][1]) for (const s of [-1, 1]) { // rubber along the foot of the windows
        const e = (p: P, y: number): P => [s * (p[0] + .007), p[1] + y, p[2]], q = [e(A.p[5], -.012), e(C.p[5], -.012), e(C.p[5], .008), e(A.p[5], .008)]; b.quad(q[0], q[1], q[2], q[3], TRIM); b.quad(q[3], q[2], [q[2][0] - s * .03, q[2][1] + .004, q[2][2]], [q[3][0] - s * .03, q[3][1] + .004, q[3][2]], TRIM)
      }
    }
  }
  // close nose and tail: a fan, dark below the bumper line
  for (const [s, end] of [[st[0], -1], [st[st.length - 1], 1]] as const) {
    const half = ring.map(j => s.p[j]), loop = [...half, ...half.slice(1, -1).reverse().map(mirror)]
    const mid: P = [0, (s.p[0][1] + s.p[8][1]) / 2, s.p[0][2] + end * .035]
    for (let i = 0; i < loop.length; i++) {
      const u = loop[i], v = loop[(i + 1) % loop.length], low = Math.max(u[1], v[1]) < sill + .2
      if (end < 0) b.tri(mid, u, v, low ? TRIM : PAINT); else b.tri(mid, v, u, low ? TRIM : PAINT)
    }
  }
  return st
}

/** Slim lamps wrapping the corners, plates, grille, bumper insert, mirrors. */
function dress(b: B, d: Body, fine: number) {
  const { L } = d, hw = d.W / 2, h = L / 2
  const w = (z: number) => hw * (1 - (d.taper ?? .2) * Math.max(0, (Math.abs(z / L) - .36) / .14) ** 2.6)
  const strip = (k: number, pts: [number, number][], y: number, t: number, s: number) => {
    for (let i = 0; i + 1 < pts.length; i++) {
      const [x0, z0] = pts[i], [x1, z1] = pts[i + 1]
      b.quad([s * x0, y - t, z0], [s * x1, y - t, z1], [s * x1, y + t, z1], [s * x0, y + t, z0], k)
    }
  }
  const face = (k: number, z: number, x: number, y0: number, y1: number, hex?: number) => b.quad([-x, y0, z], [x, y0, z], [x, y1, z], [-x, y1, z], k, hex)
  const nose = curve(d.top, -.5), tail = curve(d.top, .5)
  const hy = nose - .06, ty = tail + (d.bed ? -.13 : .02)
  for (const s of [-1, 1]) {
    const e = w(h)
    if (fine) strip(TRIM, [[e * .43, -h - .037], [e * .87, -h - .027], [e + .003, -h - .002], [w(h - .27) * .993, -h + .27]], hy, .062, s)
    strip(HEAD, [[e * .46, -h - .04], [e * .86, -h - .03], [e + .006, -h - .004], [w(h - .24) * .995, -h + .24]], hy, .042, s)
    strip(TAIL, [[e * .5, h + .04], [e * .88, h + .03], [e + .006, h + .004], [w(h - .2) * .995, h - .2]], ty, d.quarter ? .08 : .055, s)
  }
  // grille: a trapezoid between the lamps
  const gw = w(h)
  b.quad([-gw * .3, hy - .22, -h - .043], [gw * .3, hy - .22, -h - .043], [gw * .42, hy + .02, -h - .042], [-gw * .42, hy + .02, -h - .042], TRIM)
  face(PLATE, -h - .048, .16, hy - .25, hy - .14); face(PLATE, h + .045, .16, ty - .24, ty - .11)
  if (fine) face(TRIM, -h - .043, w(h) * .8, d.sill + .14, d.sill + .25, 0x1b1d1f); if (fine) face(TRIM, h + .042, w(h) * .85, d.sill + .14, d.sill + .3)
  if (d.blind) { // the van's rear doors
    const at = (x: number, y: number): P => [x, y, (y > 1.3 ? .497 - (y - 1.3) * .01 : .5 - (y - .9) * .0075) * L + .012]
    for (const s of [-1, 1]) { const q = [at(s * .07, 1.36), at(s * .74, 1.36), at(s * .7, 1.96), at(s * .07, 1.96)]; if (s > 0) b.quad(q[0], q[1], q[2], q[3], GLASS); else b.quad(q[1], q[0], q[3], q[2], GLASS) }
    if (fine) for (const [y0, y1] of [[.62, .9], [.9, 1.3], [1.3, 2.08]]) b.quad(at(-.006, y0), at(.006, y0), at(.006, y1), at(-.006, y1), TRIM)
  }
  if (fine > 1) {
    const disc = (k: number, x: number, y: number, z: number, r: number, hex?: number) => { const f = Math.sign(z); for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5, c = a + Math.PI / 5; b.tri([x, y, z], [x - f * Math.cos(a) * r, y + Math.sin(a) * r, z], [x - f * Math.cos(c) * r, y + Math.sin(c) * r, z], k, hex) } }
    for (let i = 0; i < 4; i++) face(TRIM, -h - .046, gw * (.31 + i * .025), hy - .19 + i * .052, hy - .178 + i * .052, 0x3b3f43)
    disc(HUB, 0, hy - .09, -h - .05, .05); if (!d.blind) disc(HUB, 0, ty + (d.bed ? -.02 : .08), h + .048, .04)
    for (const s of [-1, 1]) {
      for (const x of [.58, .74]) { disc(TRIM, s * gw * x, hy + .004, -h - .0425, .034, 0x23282c); disc(HEAD, s * gw * x, hy + .004, -h - .044, .026, 0xd8e2e8) }
      strip(HEAD, [[gw * .47, -h - .043], [gw * .86, -h - .033]], hy - .035, .006, s); strip(TAIL, [[gw * .52, h + .043], [gw * .86, h + .034]], ty + .012, .012, s); strip(HEAD, [[gw * .52, h + .043], [gw * .66, h + .039]], ty - .03, .014, s)
      disc(HEAD, s * gw * .72, d.sill + .2, -h - .0445, .035, 0xb8c0c4)
    }
    for (const z of [-h - .05, h + .047]) { face(PLATE, z, .13, z < 0 ? hy - .215 : ty - .2, z < 0 ? hy - .175 : ty - .155, 0x23407c); face(PLATE, z, .1, z < 0 ? hy - .162 : ty - .137, z < 0 ? hy - .152 : ty - .126, 0x8a3b3b) }
    const sillAt = (z: number) => d.belt[0] + (d.belt[1] - d.belt[0]) * Math.min(1, Math.max(0, (z / L - d.ws) / (d.rb - d.ws)))
    for (const door of d.blind ? [d.doors[1]] : [d.doors[1], d.doors[2]]) for (const s of [-1, 1]) { // handles
      const z = door * L - .2, y = sillAt(z) - .13, x = w(z) * .985; b.box(PAINT, Math.min(s * x, s * (x + .02)), Math.max(s * x, s * (x + .02)), y, y + .022, z - .07, z + .09); b.box(TRIM, Math.min(s * x, s * (x + .006)), Math.max(s * x, s * (x + .006)), y - .016, y + .036, z - .04, z + .06)
    }
    const on = (x: number, f: number): P => [x, curve(d.top, f) + .012 - Math.abs(x) * .012, f * L], f0 = d.ws + .012, f1 = d.ws + .034 // wipers
    for (const x of [-.62, .04]) b.quad(on(x, f0), on(x + .56, f0 + .012), on(x + .56, f0 + .012 + .02 / L), on(x, f0 + .02 / L), TRIM); b.quad(on(-.3, f0), on(-.27, f0), on(-.22, f1 - .01), on(-.25, f1 - .01), TRIM)
    if (!d.bed) { const y = curve(d.top, d.rr - .03) - .01; b.box(PAINT, -.022, .022, y, y + .06, (d.rr - .06) * L, (d.rr - .025) * L) } // aerial
    if (d.clad && !d.bed) for (const s of [-1, 1]) { const x = s * d.W * .335; b.box(TRIM, x - .017, x + .017, d.H - .035, d.H + .035, -.02 * L, .3 * L) } // roof rails
  }
  const mz = (d.ws + .035) * L, my = d.belt[0] + .02
  for (const s of [-1, 1]) {
    const x0 = w(mz) * .9, x1 = w(mz) + .06, x2 = w(mz) + .21
    if (!fine) { b.quad([s * x0, my, mz], [s * x2, my, mz], [s * x2, my + .13, mz], [s * x0, my + .13, mz], PAINT); continue }
    b.box(TRIM, Math.min(s * x0, s * x1), Math.max(s * x0, s * x1), my, my + .05, mz - .02, mz + .05)
    const ring = (x: number, k: number): P[] => [[-.04, .0], [.035, -.005], [.09, .035], [.085, .11], [.02, .145], [-.05, .12]].map(([z, y]) => [s * x, my + .07 + (y - .07) * k, mz + z * k] as P)
    const a = ring(x1, .8), c = ring((x1 + x2) / 2, 1), e = ring(x2, .75)
    for (let i = 0; i < 6; i++) { const j = (i + 1) % 6
      for (const [p, q] of [[a, c], [c, e]]) if (s > 0) b.quad(p[i], p[j], q[j], q[i], PAINT); else b.quad(p[i], q[i], q[j], p[j], PAINT)
    }
    for (let i = 1; i < 5; i++) { if (s > 0) b.tri(e[0], e[i], e[i + 1], PAINT); else b.tri(e[0], e[i + 1], e[i], PAINT) }
  }
}

/** length, width, height; belt line; cabin foot/roof/roof/foot as fractions of the length (the distant shape) */
const SHAPE: Record<string, { L: number; W: number; H: number; belt: number; cab: [number, number, number, number] }> = {
  ...Object.fromEntries(Object.entries(BODY).map(([k, d]) => [k, { L: d.L, W: d.W, H: d.H, belt: (d.belt[0] + d.belt[1]) / 2, cab: [d.ws, d.rf, d.rr, d.rb] as [number, number, number, number] }])),
  truck: { L: 7.5, W: 2.4, H: 3.2, belt: 1.55, cab: [-.5, -.48, .5, .5] },
  bus: { L: 12.2, W: 2.6, H: 3.15, belt: 1.25, cab: [-.5, -.49, .495, .5] },
  motorcycle: { L: 2.1, W: .8, H: 1.2, belt: .8, cab: [0, 0, 0, 0] },
}

/** A transit bus with rounded edges; over 15 m it bends, with a bellows and a third axle. */
function bus(b: B, L: number, fine: number) {
  const W = 2.6, hw = W / 2, H = 3.15, h = L / 2, r = .5, ra = .57, artic = L > 15
  const axles = artic ? [-h + 2.7, -h + 8.6, h - 3.2] : [-h + 2.4, h - 3.4], joint = -h + 11.2
  const windows: [number, number][] = []
  const gaps = artic ? [[-h + .35, joint - .75], [joint + .75, h - .5]] : [[-h + .35, h - .5]]
  for (const [a, c] of gaps) { const n = Math.round((c - a) / 1.45), s = (c - a) / n; for (let i = 0; i < n; i++) windows.push([a + i * s + .04, a + (i + 1) * s - .04]) }
  const zs = [-h, -h + .06, -h + .2, -h + .5, h - .5, h - .2, h - .06, h, ...windows.flat(), ...axles.flatMap(a => (fine ? [-1, -.8, -.35, .35, .8, 1] : [-1, -.55, .55, 1]).map(u => a + u * ra))]
  if (artic) for (let z = joint - .7; z <= joint + .71; z += fine ? .175 : .7) zs.push(z)
  zs.sort((a, c) => a - c)
  const list = zs.filter((z, i) => !i || z - zs[i - 1] > .02)
  const station = (z: number, i: number) => {
    const e = Math.max(0, (Math.abs(z) - h + .5) / .5)
    let w = hw * (1 - .09 * e * e), top = H - .28 * e * e * e, yb = .32
    for (const a of axles) { const u = (z - a) / ra; if (Math.abs(u) <= 1.001) yb = Math.max(.32, r + ra * Math.sqrt(Math.max(0, 1 - u * u))) }
    if (artic && Math.abs(z - joint) < .69 && fine) w *= i % 2 ? .97 : .91
    const p: [number, number][] = [[0, .32], [w * .97, yb], [w, Math.max(.6, yb + .03)], [w, 1.12], [w, 1.25], [w, 2.55], [w * .985, 2.8], [w * .9, top - .06], [0, top]]
    return p.map(([x, y]) => [x, y, z] as P)
  }
  const st = list.map(station), ring = fine ? [0, 1, 2, 3, 4, 5, 6, 7, 8] : [0, 1, 4, 5, 7, 8]
  const flip = (p: P): P => [-p[0], p[1], p[2]]
  for (let i = 0; i + 1 < st.length; i++) {
    const z = (list[i] + list[i + 1]) / 2, bellows = artic && Math.abs(z - joint) < .7
    for (let k = 0; k + 1 < ring.length; k++) {
      const j = ring[k], n = ring[k + 1]
      let kind = PAINT, hex: number | undefined
      if (bellows) { kind = TRIM; hex = i % 2 ? 0x2a2c2f : 0x17181a }
      else if (j === 0) kind = TRIM
      else if (j === 4 && windows.some(([u, v]) => z > u && z < v)) kind = GLASS
      const A = st[i], C = st[i + 1]
      b.quad(A[j], A[n], C[n], C[j], kind, hex); b.quad(flip(A[j]), flip(C[j]), flip(C[n]), flip(A[n]), kind, hex)
    }
  }
  for (const [s, end] of [[st[0], -1], [st[st.length - 1], 1]] as const) {
    const half = ring.map(j => s[j]), loop = [...half, ...half.slice(1, -1).reverse().map(flip)], mid: P = [0, 1.7, end * (h + .03)]
    for (let i = 0; i < loop.length; i++) { const u = loop[i], v = loop[(i + 1) % loop.length]; if (end < 0) b.tri(mid, u, v, PAINT); else b.tri(mid, v, u, PAINT) }
  }
  for (const z of axles) for (const s of [-1, 1]) b.wheel(s * (hw - .2), z, r, .32, fine)
  const face = (k: number, z: number, x0: number, x1: number, y0: number, y1: number, hex?: number) => b.quad([x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z], k, hex)
  face(GLASS, -h - .045, -1.1, 1.1, 1.1, 2.6); face(GLASS, h + .045, -1, 1, 1.75, 2.55)
  face(TRIM, -h - .047, -.8, .8, 2.68, 2.88); face(TRIM, -h - .047, -1.15, 1.15, .42, .62); face(TRIM, h + .047, -1.1, 1.1, .42, .8)
  for (const s of [-1, 1]) {
    face(HEAD, -h - .048, s * .72, s * 1.08, .74, .84); face(TAIL, h + .048, s * .98, s * 1.12, .9, 1.45)
    const x = s * (hw + .007)
    let from = -h + .5
    for (const a of [...axles, h - .5 + ra + .03]) {   // livery bands, broken at the wheels and the bellows
      const to = a - ra - .03
      for (const [u, v] of artic && from < joint && to > joint ? [[from, joint - .72], [joint + .72, to]] : [[from, to]]) if (v > u) b.quad([x, .66, u], [x, .66, v], [x, .97, v], [x, .97, u], PLATE, 0x123f8f)
      from = a + ra + .03
    }
    for (const [u, v] of gaps) b.quad([x, 1.05, u], [x, 1.05, v], [x, 1.17, v], [x, 1.17, u], PLATE, 0xe3b21a)
    b.box(TRIM, Math.min(s * hw, s * (hw + .28)), Math.max(s * hw, s * (hw + .28)), 2.05, 2.45, -h + .05, -h + .2)
  }
  // kerb-side doors: two glazed leaves in a dark frame
  for (const z of artic ? [-h + .55, -h + 6.1, h - 6] : [-h + .55, .2]) {
    b.quad([hw + .012, .4, z], [hw + .012, .4, z + 1.2], [hw + .012, 2.62, z + 1.2], [hw + .012, 2.62, z], TRIM)
    for (const u of [.07, .63]) b.quad([hw + .016, .5, z + u], [hw + .016, .5, z + u + .5], [hw + .016, 2.52, z + u + .5], [hw + .016, 2.52, z + u], GLASS)
  }
  b.box(PAINT, -.9, .9, H - .03, H + .17, -h + 2.4, -h + 6.2)
}

function model(name: string, fine: number): BufferGeometry {
  const b = builder()
  if (name === 'motorcycle') {
    for (const z of [-.72, .72]) b.wheel(0.001, z, .31, .11, 0)
    b.box(PAINT, -.16, .16, .62, .86, -.35, .08); b.box(TRIM, -.14, .14, .7, .82, .08, .62); b.box(PAINT, -.13, .13, .66, .76, .62, .9)
    b.box(TRIM, -.17, .17, .26, .6, -.3, .3); b.box(HUB, .17, .25, .28, .38, .1, .85); b.box(HUB, -.05, .05, .3, .95, -.62, -.52)
    b.box(TRIM, -.38, .38, .96, 1.02, -.52, -.46); b.box(PAINT, -.15, .15, .72, .98, -.66, -.44)
    b.box(HEAD, -.07, .07, .8, .91, -.69, -.66); b.box(TAIL, -.06, .06, .7, .75, .9, .93)
    return b.done()
  }
  if (name === 'bus' || name === 'artic') { bus(b, name === 'artic' ? 18 : 12.2, fine); return b.done() }
  if (name === 'truck') {
    const L = 7.5, W = 2.4, h = L / 2, end = -.22
    // the cab is a short lofted body; its front axle is where the whole truck's is
    const cab: Body = { L, W: W * .95, H: 2.6, r: .48, sill: .5, belt: [1.55, 1.55], ws: -.47, rf: -.43, rr: -.25, rb: -.23, doors: [-.45, -.27, -.23], blind: true,
      top: [[-.5, 1.35], [-.488, 1.55], [-.47, 1.68], [-.43, 2.48], [-.38, 2.6], [-.25, 2.58], [-.23, 2.4], [end, 2.3]] }
    loft(b, cab, fine, end)
    b.box(PAINT, -W / 2, W / 2, 1.05, 3.2, (end + .012) * L, h)
    b.box(TRIM, -W * .36, W * .36, .55, 1.04, end * L, h - .3)
    for (const z of [-.31 * L, .31 * L]) for (const s of [-1, 1]) b.wheel(s * (W / 2 - .2), z, .48, .3, fine)
    for (const s of [-1, 1]) {
      b.box(HEAD, s * .55 - .18, s * .55 + .18, .82, .94, -h - .05, -h - .02); b.box(TAIL, s * .95 - .08, s * .95 + .08, .8, .98, h, h + .02)
      b.box(TRIM, Math.min(s * 1.2, s * 1.45), Math.max(s * 1.2, s * 1.45), 1.55, 2.05, -h + .5, -h + .62)
    }
    b.box(PLATE, -.16, .16, .65, .77, -h - .06, -h - .04)
    return b.done()
  }
  const d = BODY[name]
  loft(b, d, fine); dress(b, d, fine)
  for (const z of [-.31 * d.L, .31 * d.L]) for (const s of [-1, 1]) b.wheel(s * (d.W / 2 - .14), z, d.r, .23, fine)
  const g = b.done(), a = g.getAttribute('aDoor')
  for (let i = 0; i < a.count; i++) a.setXYZ(i, d.doors[0] * d.L, d.doors[1] * d.L, d.doors[2] * d.L)
  return g
}

/** The distant vehicle: one shape for all kinds, stretched in the vertex shader. y codes: 0 bottom, 1 belt, 2 roof; z codes: 0 nose .. 5 tail. */
function farModel(): BufferGeometry {
  const b = builder()
  const p = (x: number, y: number, z: number): P => [x, y, z]
  for (const s of [-1, 1]) {
    b.quad(p(s, 0, 0), p(s, 0, 5), p(s, 1, 5), p(s, 1, 0), PAINT)
    b.quad(p(s * .96, 1, 1), p(s * .96, 1, 4), p(s * .8, 2, 3), p(s * .8, 2, 2), GLASS)
    for (const z of [0, 4]) b.quad(p(s * 1.02, -1, z + .15), p(s * 1.02, -1, z + .85), p(s * 1.02, .4, z + .85), p(s * 1.02, .4, z + .15), TRIM)
    b.quad(p(s * .5, .6, -.01), p(s * .85, .6, -.01), p(s * .85, .85, -.01), p(s * .5, .85, -.01), HEAD)
    b.quad(p(s * .55, .65, 5.01), p(s * .9, .65, 5.01), p(s * .9, .9, 5.01), p(s * .55, .9, 5.01), TAIL)
  }
  for (const z of [0, 5]) b.quad(p(-1, 0, z), p(1, 0, z), p(1, 1, z), p(-1, 1, z), PAINT)
  b.quad(p(-1, 1, 0), p(1, 1, 0), p(1, 1, 5), p(-1, 1, 5), PAINT)
  b.quad(p(-.96, 1, 1), p(.96, 1, 1), p(.8, 2, 2), p(-.8, 2, 2), GLASS); b.quad(p(-.96, 1, 4), p(.96, 1, 4), p(.8, 2, 3), p(-.8, 2, 3), GLASS)
  b.quad(p(-.8, 2, 2), p(.8, 2, 2), p(.8, 2, 3), p(-.8, 2, 3), PAINT)
  return b.done()
}

const uReach = { value: FAR }, FADE = `transformed *= 1. - smoothstep(uReach * .83, uReach, distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz));`
/** `far`: the one instanced distant shape; otherwise the batch of near models. Parked: no lamp is lit. */
function material(far: boolean) {
  const m = new MeshStandardMaterial({ vertexColors: true, roughness: .35, metalness: .15, side: DoubleSide })
  m.onBeforeCompile = s => {
    s.uniforms.uReach = uReach
    s.vertexShader = `uniform float uReach; attribute float aPart; varying float vPart; varying vec4 vModel; varying float vTop; varying vec3 vDoor;
${far ? 'attribute vec4 aDim, aCab;' : 'attribute vec3 aDoor;'}\n` + s.vertexShader
      .replace('#include <color_vertex>', far ? '#include <color_vertex>\nif (aPart > .5) vColor.rgb = color; vPart = aPart; vTop = 0.; vModel = vec4(0.); vDoor = vec3(99.);' : `#include <color_vertex>
{ vec4 c = getBatchingColor(getIndirectIndex(gl_DrawID)); vColor = vec4(aPart > .5 ? color : c.rgb, 1.); }
vPart = aPart; vTop = normal.y; vModel = vec4(position, normal.x); vDoor = aDoor;`)
      .replace('#include <begin_vertex>', far ? `#include <begin_vertex>
{ float belt = abs(aDim.z), zi = position.z, L = aDim.w;
  float z = zi < 1. ? mix(-.5, aCab.x, zi) : zi < 2. ? mix(aCab.x, aCab.y, zi - 1.) : zi < 3. ? mix(aCab.y, aCab.z, zi - 2.) : zi < 4. ? mix(aCab.z, aCab.w, zi - 3.) : mix(aCab.w, .5, zi - 4.);
  if (aPart > 1.5 && aPart < 2.5) z = (zi < 2. ? -.31 : .31) + (fract(zi) - .5) * .17;
  if (zi > 4.99) z = .5 + (zi - 5.) * .002; if (zi < 0.) z = -.502;
  float y = position.y < 0. ? 0. : position.y < 1. ? mix(.28, belt, position.y) : mix(belt, aDim.y, position.y - 1.);
  transformed = vec3(position.x * aDim.x * .5, y, z * L);
  if (aDim.z < 0. && aPart > .5 && aPart < 1.5) vColor.rgb = instanceColor.rgb; }
${FADE}` : '#include <begin_vertex>')
    // share() only knows instances; the batch has to say where its vertices are
    if (!far) s.vertexShader = s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvDay = (modelMatrix * (batchingMatrix * vec4(transformed, 1.))).xyz;')
    s.fragmentShader = 'varying float vPart, vTop; varying vec4 vModel; varying vec3 vDoor;\n' + s.fragmentShader
      .replace('#include <color_fragment>', `#include <color_fragment>
if (vPart < .5 && abs(vModel.w) > .6 && vDoor.x < 50. && vModel.y > .42 && vModel.y < 1.25) {   // door gaps
  float d = min(abs(vModel.z - vDoor.x), min(abs(vModel.z - vDoor.y), abs(vModel.z - vDoor.z))), px = max(fwidth(vModel.z), 1e-4);
  diffuseColor.rgb *= 1. - .75 * (1. - smoothstep(.004, .004 + px, d)) * min(1., .014 / px);
}
if (vPart < .5 && vDoor.x < 50. && vTop > .55 && vModel.z < vDoor.x - .12) { // and round the bonnet
  float x = abs(vModel.x), d = min(abs(x - .7), abs(vModel.z - vDoor.x + .3)), px = max(max(fwidth(x), fwidth(vModel.z)), 1e-4); if (x < .71 && vModel.z < vDoor.x - .28) diffuseColor.rgb *= 1. - .6 * (1. - smoothstep(.003, .003 + px, d)) * min(1., .01 / px);
}
{ float near = 1. - smoothstep(12., 25., distance(vDay, cameraPosition)), low = 1. - smoothstep(.2, .75, vModel.y); // road dust along the sills and wheels
  if (near > 0. && vDoor.x < 50. && low > 0.) diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.16, .15, .135), near * low * (vPart > .5 ? .35 : 1.) * (.1 + .35 * smoothstep(.4, .9, wear(vModel.zy * 1.7 + vDay.xx).x))); }`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
float isGlass = step(.5, vPart) * step(vPart, 1.5), isPaint = step(vPart, .5);
roughnessFactor = isGlass > .5 ? .06 : isPaint > .5 ? .26 : vPart > 5.5 ? .35 : .75;`)
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nif (vPart > 1.5 && vPart < 2.5) material.specularColorBlended *= .3; // black rubber and plastic')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
{ vec3 wn = inverseTransformDirection(normal, viewMatrix), wv = normalize(vDay - cameraPosition), rv = reflect(wv, wn);
  float fres = pow(1. - clamp(dot(-wv, wn), 0., 1.), 3.);
  // the clear coat: a sharp reflection of the sky and street, brightest at grazing angles
  totalEmissiveRadiance += mirror(rv, isGlass > .5 ? .05 : .16) * (isGlass * (.14 + .7 * fres) + isPaint * (.07 + .6 * fres) * (.45 + .55 * smoothstep(-.1, .35, rv.y))) * (1. - .85 * uDayNight); }`)
  }
  m.customProgramCacheKey = () => 'cars' + far
  return share(m)
}

/** Soft dark patch under each vehicle, drawn out away from the sun as far as its height throws it. */
function shadowMaterial() {
  const m = new MeshBasicMaterial({ color: 0x000000, transparent: true, depthWrite: false })
  m.onBeforeCompile = s => {
    s.uniforms.uDaySun = day.u.uDaySun; s.uniforms.uDayNight = day.u.uDayNight
    s.vertexShader = 'uniform vec3 uDaySun; uniform float uDayNight; varying vec2 vQ; varying float vFade;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
{ vec3 a = instanceMatrix[0].xyz, c = instanceMatrix[2].xyz;
  vec2 cast_ = -uDaySun.xz / max(uDaySun.y, .35) * length(instanceMatrix[1].xyz) * .5 * (1. - uDayNight);
  vec2 local = vec2(dot(a.xz, cast_) / dot(a, a), dot(c.xz, cast_) / dot(c, c));
  vQ = position.xz * 2.;
  if (dot(position.xz, local) > 0.) transformed.xz += local * min(1., 2.5 * dot(position.xz, local) / length(local));
  vFade = 1. - smoothstep(350., 500., distance(cameraPosition, instanceMatrix[3].xyz)); }`)
    s.fragmentShader = 'varying vec2 vQ; varying float vFade;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `#include <opaque_fragment>
{ vec2 q = max(abs(vQ) - vec2(.45, .62), 0.) / vec2(.55, .38); gl_FragColor.a = .62 * vFade * (1. - smoothstep(0., 1., length(q))); }`)
  }
  return m
}
interface Car { tile: string; kind: number; model: number; x: number; y: number; z: number; colour: Color; near: Float32Array; far: Float32Array; shadow: Float32Array; dim: number[]; cab: number[] }

const make: LayerFactory = async ctx => {
  type Block = { list: Car[]; box: number[] }
  const cells = new Map<string, Block>(), mine = new Map<string, string[]>()   // cell -> cars, tile -> its cells
  const m = new Matrix4(), e = new Euler(0, 0, 0, 'YXZ'), q = new Quaternion(), v = new Vector3(), s = new Vector3(), size = new Vector3()
  const source = await parts('cars', FAR + 300, head => {
    const off = offsets(head), u = head.units as any, kinds: string[] = u.kind, scale = head.scale as number, yscale = head.yscale as number, pad = head.off as number
    return {
      *add(t: Tile, d: DataView) {
        const keys = new Set<string>()
        for (let i = 0; i < d.byteLength / head.stride; i++) {
          const o = i * head.stride
          const x = t.x + d.getUint16(o + off.x, true) * scale - pad, z = t.z + d.getUint16(o + off.z, true) * scale - pad, y = -10 + t.up + d.getUint16(o + off.y, true) * yscale
          const kc = d.getUint8(o + off.kc), rh = d.getUint8(o + off.rh), kind = kc & 7, name = kinds[kind], shape = SHAPE[name]
          const L = d.getUint8(o + off.length) * u.length, H = SHAPE[name].H * (u.height[0] + (rh & 15) * u.height[1])
          e.set(d.getInt8(o + off.pitch) * u.tilt, -(d.getUint16(o + off.hp, true) & 8191) / 8192 * 2 * Math.PI, -((rh << 24) >> 28) * u.roll); q.setFromEuler(e)
          const mat = (sx: number, sy: number, sz: number, up = 0) => new Float32Array(m.compose(v.set(0, up, 0).applyQuaternion(q).add(s.set(x, y, z)), q, size.set(sx, sy, sz)).elements)
          const artic = name === 'bus' && L > 15, moto = name === 'motorcycle'
          const car: Car = {
            tile: t.name, kind, x, y, z, colour: new Color(PAINTS[u.colour[(kc >> 3) & 7]]),
            model: artic ? kinds.length : kind, near: mat(1, H / shape.H, L / (artic ? 18 : shape.L)), far: mat(1, 1, 1), shadow: mat(shape.W * (moto ? .8 : 1.3), H, L * 1.2, .045),
            dim: [shape.W, H, name === 'truck' ? -shape.belt : shape.belt, L], cab: name === 'bus' ? [-.49, -.485, .49, .495] : name === 'truck' ? [-.49, -.47, .49, .5] : shape.cab,
          }
          const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`; let b = cells.get(key); if (!b) cells.set(key, b = { list: [], box: [1e9, 1e9, 1e9, -1e9, -1e9, -1e9] })
          const r = L * .55; [x - r, y - .5, z - r].forEach((v, k) => { b.box[k] = Math.min(b.box[k], v) }); [x + r, y + H + .3, z + r].forEach((v, k) => { b.box[k + 3] = Math.max(b.box[k + 3], v) }) // it is not made smaller when a tile goes
          b.list.push(car); keys.add(key)
          if (i % 300 === 299) yield
        }
        mine.set(t.name, [...keys])
      },
      drop(t: Tile) {
        for (const key of mine.get(t.name) ?? []) {
          const b = cells.get(key); if (b && (b.list = b.list.filter(c => c.tile !== t.name)).length) continue
          cells.delete(key)
        }
        mine.delete(t.name)
      },
    }
  })
  const kinds: string[] = (source.head.units as any).kind, names = [...kinds, 'artic'], rgba = new Vector4()
  const inst = (g: BufferGeometry, mat: MeshStandardMaterial | MeshBasicMaterial, n: number) => {
    const mesh = new InstancedMesh(g, mat, n); mesh.instanceMatrix.setUsage(DynamicDrawUsage)
    mesh.count = 0; mesh.visible = false; mesh.frustumCulled = false; ctx.scene.add(mesh); return mesh
  }
  const attr = (g: BufferGeometry, name: string, n: number, k: number) => { const a = new InstancedBufferAttribute(new Float32Array(n * k), k); a.setUsage(DynamicDrawUsage); g.setAttribute(name, a); return a }
  // every near model, at arm's length, close and in the middle distance, in one batch: one draw call
  const models = names.map(n => [model(n, 2), model(n, 1), model(n, 0)])
  const batch = new BatchedMesh(SLOTS, models.flat().reduce((n, g) => n + g.attributes.position.count, 0), 0, material(false))
  const ids = models.map(pair => pair.map(g => batch.addGeometry(g)))
  for (let i = 0; i < SLOTS; i++) { batch.addInstance(ids[0][0]); batch.setColorAt(i, rgba); batch.setVisibleAt(i, false) }
  batch.perObjectFrustumCulled = false; batch.sortObjects = false; batch.frustumCulled = false; ctx.scene.add(batch)
  let used = 0
  const fg = farModel(), far = { dim: attr(fg, 'aDim', MOST, 4), cab: attr(fg, 'aCab', MOST, 4), mesh: inst(fg, material(true), MOST) }
  far.mesh.setColorAt(0, new Color())
  const shadows = inst(new PlaneGeometry(1, 1).rotateX(-Math.PI / 2), shadowMaterial(), SHADOWS)
  shadows.renderOrder = 1

  // cell offsets within reach, nearest first
  const span = Math.ceil(FAR / CELL), around: [number, number][] = []
  for (let a = -span; a <= span; a++) for (let b = -span; b <= span; b++) around.push([a, b])
  around.sort((a, b) => a[0] * a[0] + a[1] * a[1] - b[0] * b[0] - b[1] * b[1])
  const frustum = new Frustum(), sphere = new Sphere(), vp = new Matrix4(), lastP = new Vector3(1e9, 0, 0), lastQ = new Quaternion()
  let lastFov = 0, lastKey = '', heard = -1
  return {
    name: 'cars',
    busy: source.busy,
    update(_dt, camera) {
      const cam = camera as PerspectiveCamera, p = cam.position, lens = cam.fov * cam.aspect, changed = source.update(camera), k = quality.range, reach = uReach.value = FAR * k
      frustum.setFromProjectionMatrix(vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse), cam.coordinateSystem, cam.reversedDepth)
      const ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), list: Block[] = []; let key = ''
      // 25 m of slack, so turning a little before the next refill shows nothing missing. Asked every frame: hidden() forgets what nobody asks for
      for (const [a, b] of around) {
        const c = cells.get(`${ci + a},${cj + b}`); if (!c) continue; const [x0, y0, z0, x1, y1, z1] = c.box
        sphere.center.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); sphere.radius = Math.hypot(x1 - x0, y1 - y0, z1 - z0) / 2 + 25
        const d = Math.hypot(Math.max(x0 - p.x, 0, p.x - x1), Math.max(y0 - p.y, 0, p.y - y1), Math.max(z0 - p.z, 0, p.z - z1)); if (d > reach || !frustum.intersectsSphere(sphere) || d > 30 && hidden(ctx, `cars ${ci + a},${cj + b}`, c.box)) continue
        list.push(c); key += `${ci + a},${cj + b} `
      }
      if (!changed && key === lastKey && heard === news() && p.distanceTo(lastP) < 3 && Math.abs(cam.quaternion.dot(lastQ)) > .9995 && lens === lastFov) return   // refill only when something else is seen
      lastP.copy(p); lastQ.copy(cam.quaternion); lastFov = lens; lastKey = key; heard = news()
      const before = used; used = 0
      far.mesh.count = shadows.count = 0
      for (const { list: some } of list) {
        for (const c of some) {
          sphere.center.set(c.x, c.y + 1, c.z); sphere.radius = 25
          const dist = p.distanceTo(sphere.center); if (dist > reach || !frustum.intersectsSphere(sphere)) continue
          if (dist < NEAR * k && used < SLOTS) {
            const i = used++
            batch.setGeometryIdAt(i, ids[c.model][dist < HERO ? 0 : dist < CLOSE * k ? 1 : 2]); batch.setMatrixAt(i, m.fromArray(c.near)); batch.setVisibleAt(i, true)
            batch.setColorAt(i, rgba.set(c.colour.r, c.colour.g, c.colour.b, 1))
          } else if (kinds[c.kind] !== 'motorcycle' && far.mesh.count < MOST) {
            const i = far.mesh.count++
            far.mesh.instanceMatrix.array.set(c.far, i * 16); c.colour.toArray(far.mesh.instanceColor!.array, i * 3)
            far.dim.array.set(c.dim, i * 4); far.cab.array.set(c.cab, i * 4)
          }
          if (dist < 500 && shadows.count < SHADOWS) shadows.instanceMatrix.array.set(c.shadow, shadows.count++ * 16)
        }
      }
      const send = (mesh: InstancedMesh, ...more: InstancedBufferAttribute[]) => {
        mesh.visible = mesh.count > 0
        for (const a of [mesh.instanceMatrix, mesh.instanceColor, ...more]) if (a) { a.clearUpdateRanges(); a.addUpdateRange(0, Math.max(1, mesh.count) * a.itemSize); a.needsUpdate = true }
      }
      for (let i = used; i < before; i++) batch.setVisibleAt(i, false)
      batch.visible = used > 0
      send(far.mesh, far.dim, far.cab); send(shadows)
    },
  }
}
export default make
