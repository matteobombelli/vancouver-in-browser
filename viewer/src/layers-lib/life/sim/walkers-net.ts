import type { Net, Tile } from './world'
import { ROWS } from './world'
/** The walkways as the people use them: one tile's points in world metres (Ways), and what lies round the camera with the shortest ways to a few dozen places that people are on their way to (Around). */
export const SIDEWALK = 0, PATH = 1, TRAIL = 2, CROSSING = 3, SQUARE = 4, STAIRS = 5, SEAWALL = 6, BEACH = 7, PIER = 8, PLATFORM = 9
/** What where() found: a point of a stretch, the way it runs there (unit), the band to the left (minus) and right of it, how steeply it climbs. */
export const P = { x: 0, y: 0, z: 0, hx: 0, hz: 0, l: 0, r: 0, up: 0, seg: 0 }
export class Ways {
  n: number; first: Uint32Array; x: Float32Array; y: Float32Array; z: Float32Array; l: Float32Array; r: Float32Array; /** metres from the start */ at: Float32Array
  /** to the right, longer at a bend, so that a line beside the way stays parallel to it */ nx: Float32Array; nz: Float32Array
  len: Float32Array; kind: Uint8Array; link0: Uint32Array; link: Uint32Array; crowd: Uint8Array; rhythm: Uint8Array; guard: Uint8Array; sig: Uint8Array; /** 1 = no pavement: one walks at the edge of the roadway */ road: Uint8Array
  /** the usual band of a stretch */ left: Float32Array; right: Float32Array; /** number in Around, -1 = far off */ local: Int32Array
  /** 0 shop, 1 main door of a building, 2 home */ doorKind: Uint8Array; door0: Uint32Array; doors: Uint32Array; doorX: Float32Array; doorY: Float32Array; doorZ: Float32Array; doorAt: Float32Array; /** 1 = nothing lies between it and the walkway, 2 = a lane does (shared streets), 0 = not looked yet */ doorFree: Uint8Array; spotFree: Uint8Array; /** which side the doors are on: 1 right, -1 left, 0 none */ side: Int8Array
  /** places to stand, sit, wait, play, by stretch as the doors; `taken` = slot of who is there or on the way there, -1 = free */
  spot0: Uint32Array; spots: Uint32Array; spotX: Float32Array; spotY: Float32Array; spotZ: Float32Array; spotAt: Float32Array; spotWay: Uint32Array; spotYaw: Float32Array; spotAct: Uint8Array; spotSeat: Uint8Array; spotRhythm: Uint8Array; spotGroup: Uint16Array; spotUse: Uint8Array; taken: Int32Array; /** 1 = whoever stands there leaves no room to pass */ spotBars: Uint8Array
  constructor(public tile: Tile) {
    const t = tile.t, n = this.n = t.first.rows - 1, q = t.xz.data, h = t.y.data, b = t.band.data, keep = tidy(t.first.data, q), m = keep.pts.length, f = () => new Float32Array(m), first = this.first = keep.first
    const x = this.x = f(), y = this.y = f(), z = this.z = f(), l = this.l = f(), r = this.r = f(), at = this.at = f(), nx = this.nx = f(), nz = this.nz = f()
    this.len = new Float32Array(n); this.left = new Float32Array(n); this.right = new Float32Array(n); this.local = new Int32Array(n).fill(-1)
    this.kind = t.kind.data as Uint8Array; this.link0 = t.link0.data as Uint32Array; this.link = t.link.data as Uint32Array; this.crowd = t.crowd.data as Uint8Array; this.rhythm = t.rhythm.data as Uint8Array; this.guard = t.guard.data as Uint8Array; this.sig = t.sig.data as Uint8Array; this.road = (t.road?.data as Uint8Array) ?? new Uint8Array(n)
    for (let i = 0; i < m; i++) { const k = keep.pts[i]; x[i] = tile.x + q[2 * k] * .05; z[i] = tile.z + q[2 * k + 1] * .05; y[i] = h[k] * .025 - 50; l[i] = b[2 * k] * .1; r[i] = b[2 * k + 1] * .1; if (l[i] > r[i]) l[i] = r[i] = (l[i] + r[i]) / 2; const thin = Math.min(Math.max(.8 - r[i] + l[i], 0) / 2, .1); l[i] -= thin; r[i] += thin } // where it is narrow one turns sideways, but never sets a foot over the kerb: that is 0.35 m from the band
    // a few points that lie a storey lower or higher than those before and after them (under the edge of a bridge): straight over
    for (let w = 0; w < n; w++) for (let i = first[w], e = first[w + 1] - 1; i < e - 1; i++) if (Math.abs(y[i + 1] - y[i]) > 1.5 && Math.abs(y[i + 1] - y[i]) > 1.5 * Math.hypot(x[i + 1] - x[i], z[i + 1] - z[i])) {
      let L = Math.hypot(x[i + 1] - x[i], z[i + 1] - z[i]), j = i + 2; for (; j <= e; j++) { L += Math.hypot(x[j] - x[j - 1], z[j] - z[j - 1]); if (L > 8 || Math.abs(y[j] - y[i]) < 1) break }
      if (j <= e && L <= 8) for (let k = i + 1; k < j; k++) y[k] = y[i] + (y[j] - y[i]) * (k - i) / (j - i)
    }
    // a short piece without a signal between two crossings that never have green together is an island: one waits there
    this.kind = this.kind.slice(); const axes = (e: number) => { let had = 0; for (let j = this.link0[e]; j < this.link0[e + 1]; j++) { const v = this.link[j], c = v >> 1; if (v < 1 << 24 && c < n && this.guard[c] === 1 && t.kind.data[c] === CROSSING) had |= 1 << this.sig[3 * c + 1] } return had }
    for (let w = 0; w < n; w++) if (t.kind.data[w] === CROSSING && this.guard[w] !== 1) { const p = first[w], e = first[w + 1] - 1, A = axes(2 * w), B = axes(2 * w + 1); if (A && B && !(A & B) && Math.hypot(x[e] - x[p], z[e] - z[p]) < 6) this.kind[w] = 0 }
    // where a walkway meets a crossing there is always room for two, if hardly more: the band there ends at the kerb already
    for (let w = 0; w < n; w++) if (this.kind[w] !== CROSSING) { const a = first[w], e = first[w + 1] - 1; let L = 0; for (let i = a; i < e; i++) L += Math.hypot(x[i + 1] - x[i], z[i + 1] - z[i])
      for (let k = 0; k < 2; k++) { let meets = false; for (let j = this.link0[2 * w + k]; j < this.link0[2 * w + k + 1]; j++) { const v = this.link[j]; if (v < 1 << 24 && v >> 1 < n && this.kind[v >> 1] === CROSSING) meets = true } if (!meets) continue
        for (let i = k ? e : a, D = k ? -1 : 1, d = 0; i >= a && i <= e && (d < 1.3 || L < 3); i += D) { l[i] = Math.min(l[i], -.35); r[i] = Math.max(r[i], .35); if (i + D >= a && i + D <= e) d += Math.hypot(x[i + D] - x[i], z[i + D] - z[i]) } } }
    for (let w = 0; w < n; w++) {
      const a = first[w], e = first[w + 1] - 1; let ax = 0, az = 1, sl = 0, sr = 0, s = 0
      for (let i = a; i <= e; i++) {
        let bx = ax, bz = az; if (i < e) { const dx = x[i + 1] - x[i], dz = z[i + 1] - z[i], d = Math.hypot(dx, dz); if (d > 1e-3) { bx = -dz / d; bz = dx / d } at[i + 1] = at[i] + Math.max(d, 1e-3) }
        if (i === a) { ax = bx; az = bz; at[a] = 0 }
        const mx = ax + bx, mz = az + bz, mm = mx * mx + mz * mz, k = mm > 1e-6 ? Math.min(2 / mm, 1.6 / Math.sqrt(mm)) : 0
        nx[i] = k ? mx * k : bx; nz[i] = k ? mz * k : bz; ax = bx; az = bz
        const g = i < e ? at[i + 1] - at[i] : 0, g0 = i > a ? at[i] - at[i - 1] : 0, v = (g + g0) / 2 + 1e-6; sl += l[i] * v; sr += r[i] * v; s += v
      }
      this.len[w] = at[e]; this.left[w] = sl / s; this.right[w] = sr / s
    }
    // doors, by stretch
    const D = t.door?.rows ?? 0, d = t.door?.data, dq = t.door_xz?.data, dy = t.door_y?.data; this.door0 = new Uint32Array(n + 1); this.doors = new Uint32Array(D); this.side = new Int8Array(n)
    this.doorKind = (t.door_kind?.data as Uint8Array) ?? new Uint8Array(D); this.doorFree = new Uint8Array(D); this.doorX = new Float32Array(D); this.doorY = new Float32Array(D); this.doorZ = new Float32Array(D); this.doorAt = new Float32Array(D)
    for (let i = 0; i < D; i++) { this.door0[d[2 * i] + 1]++; this.doorAt[i] = d[2 * i + 1] * .1; this.doorX[i] = tile.x + dq[2 * i] * .05; this.doorZ[i] = tile.z + dq[2 * i + 1] * .05; this.doorY[i] = dy[i] * .025 - 50 }
    for (let w = 0; w < n; w++) this.door0[w + 1] += this.door0[w]
    const next = this.door0.slice(); for (let i = 0; i < D; i++) { const w = d[2 * i]; this.doors[next[w]++] = i; this.where(w, this.doorAt[i]); this.side[w] = (this.doorX[i] - P.x) * -P.hz + (this.doorZ[i] - P.z) * P.hx > 0 ? 1 : -1 }
    const S = t.spot?.rows ?? 0, e = t.spot?.data, eq = t.spot_xz?.data, ey = t.spot_y?.data, u1 = (k: string) => (t[k]?.data as Uint8Array) ?? new Uint8Array(S); this.spot0 = new Uint32Array(n + 1); this.spots = new Uint32Array(S); this.spotWay = new Uint32Array(S)
    this.spotX = new Float32Array(S); this.spotY = new Float32Array(S); this.spotZ = new Float32Array(S); this.spotAt = new Float32Array(S); this.spotYaw = new Float32Array(S); this.taken = new Int32Array(S).fill(-1)
    this.spotAct = u1('spot_act'); this.spotSeat = u1('spot_seat'); this.spotRhythm = u1('spot_rhythm'); this.spotUse = u1('spot_use'); this.spotGroup = (t.spot_group?.data as Uint16Array) ?? new Uint16Array(S)
    for (let i = 0; i < S; i++) { const w = this.spotWay[i] = e[2 * i]; this.spot0[w + 1]++; this.spotAt[i] = Math.min(e[2 * i + 1] * .1, this.len[w]); this.spotX[i] = tile.x + eq[2 * i] * .05; this.spotZ[i] = tile.z + eq[2 * i + 1] * .05; this.spotY[i] = ey[i] * .025 - 50; this.spotYaw[i] = (t.spot_yaw?.data[i] ?? 0) * Math.PI / 128 }
    for (let w = 0; w < n; w++) this.spot0[w + 1] += this.spot0[w]
    this.spotFree = new Uint8Array(S); this.spotBars = new Uint8Array(S); for (let i = 0; i < S; i++) { const w = this.spotWay[i]; this.where(w, this.spotAt[i]); const o = (this.spotX[i] - P.x) * -P.hz + (this.spotZ[i] - P.z) * P.hx; if (Math.max(o - P.l, P.r - o) < .75) this.spotBars[i] = 1 }
    const at0 = this.spot0.slice(); for (let i = 0; i < S; i++) this.spots[at0[this.spotWay[i]]++] = i
  }
  /** The point s metres from the start of stretch w (into P). `hint` = a point number near it, to search from. */
  where(w: number, s: number, hint = -1) {
    const at = this.at, a = this.first[w], e = this.first[w + 1] - 2; let i = hint < a || hint > e ? a : hint
    while (i < e && s > at[i + 1]) i++; while (i > a && s < at[i]) i--
    const d = at[i + 1] - at[i], f = Math.min(Math.max((s - at[i]) / d, 0), 1), g = 1 - f, x = this.x, y = this.y, z = this.z
    P.seg = i; P.hx = (x[i + 1] - x[i]) / d; P.hz = (z[i + 1] - z[i]) / d; P.x = x[i] * g + x[i + 1] * f; P.y = y[i] * g + y[i + 1] * f; P.z = z[i] * g + z[i + 1] * f; P.l = this.l[i] * g + this.l[i + 1] * f; P.r = this.r[i] * g + this.r[i + 1] * f; P.up = (y[i + 1] - y[i]) / d
    return i
  }
  /** The place o metres to the right of where() (into P.x, P.z). */
  beside(w: number, s: number, o: number, hint = -1) {
    const i = this.where(w, s, hint), d = this.at[i + 1] - this.at[i], f = Math.min(Math.max((s - this.at[i]) / d, 0), 1); P.x += o * (this.nx[i] * (1 - f) + this.nx[i + 1] * f); P.z += o * (this.nz[i] * (1 - f) + this.nz[i + 1] * f); return i
  }
  /** Narrowest free room from s to t (either way round), into P.l and P.r. */
  room(w: number, s: number, t: number, hint = -1) {
    if (s > t) { const v = s; s = t; t = v } let i = this.where(w, s, hint), l = P.l, r = P.r; const e = this.first[w + 1] - 1
    for (i++; i <= e && this.at[i] < t; i++) { if (this.l[i] > l) l = this.l[i]; if (this.r[i] < r) r = this.r[i] }
    if (l > r) l = r = (l + r) / 2; P.l = l; P.r = r
  }
}
const turn = (q: ArrayLike<number>, a: number, b: number, c: number) => (q[2 * b] - q[2 * a]) * (q[2 * c + 1] - q[2 * a + 1]) - (q[2 * b + 1] - q[2 * a + 1]) * (q[2 * c] - q[2 * a])
/** Can one walk straight from the walkway to this door or spot without crossing a lane? Looked up once each, when somebody wants to use it. */
export function unbarred(W: Ways, r: number, e: number, spot: boolean, roads: Net) {
  const known = spot ? W.spotFree : W.doorFree; if (known[e]) return known[e] === 1; const T = roads.byName.get(W.tile.name); if (!T) return true
  const X = spot ? W.spotX[e] : W.doorX[e], Z = spot ? W.spotZ[e] : W.doorZ[e], y = spot ? W.spotY[e] : W.doorY[e]; W.where(r, spot ? W.spotAt[e] : W.doorAt[e]); known[e] = 1; const off = (X - P.x) * -P.hz + (Z - P.z) * P.hx; if (off > P.l - 2.5 && off < P.r + 2.5) return true
  const ax = (P.x - T.x) * 20, az = (P.z - T.z) * 20, bx = (X - T.x) * 20, bz = (Z - T.z) * 20, q = T.t.xz.data, h = T.t.y.data, F = T.t.first.data, K = T.t.kind.data
  const x0 = Math.min(ax, bx), x1 = Math.max(ax, bx), z0 = Math.min(az, bz), z1 = Math.max(az, bz)
  for (let w = 0; w < F.length - 1; w++) if (K[w] <= 2) for (let i = F[w]; i < F[w + 1] - 1; i++) {
    const cx = q[2 * i], cz = q[2 * i + 1], dx = q[2 * i + 2], dz = q[2 * i + 3]; if (cx < x0 && dx < x0 || cx > x1 && dx > x1 || cz < z0 && dz < z0 || cz > z1 && dz > z1) continue
    const s = (p: number, r: number) => (bx - ax) * (r - az) - (bz - az) * (p - ax), t = (p: number, r: number) => (dx - cx) * (r - cz) - (dz - cz) * (p - cx)
    if (s(cx, cz) * s(dx, dz) < 0 && t(ax, az) * t(bx, bz) < 0 && Math.abs(h[i] * .025 - 50 - y) < 3) { known[e] = 2; return false }
  }
  return true
}
/** The lanes and bicycle paths of a tile (not the back lanes) in squares of 12 m, each in every square it passes through: first entry of a square; of an entry its point, the next entry, half the width + 0.3 m, whether it turns at a junction. */
const grids = new WeakMap<object, { head: Int32Array; of: number[]; next: number[]; half: number[]; turns: number[] }>()
const cell = (v: number) => Math.min(Math.max(Math.floor(v / 240) + 64, 0), 127)
/** Does this place lie on a lane or a bicycle path? sweep: metres more beside those that turn at a junction, where the back of a long vehicle cuts the corner. */
export function onLane(x: number, y: number, z: number, roads: Net, sweep = 0) {
  for (const T of roads.tiles) if (T && Math.abs(x - T.x) < 755 && Math.abs(z - T.z) < 755 && laneOf(T, x, y, z, sweep)) return true // at a border the lane may be the next tile's
  return false
}
function laneOf(T: Tile, x: number, y: number, z: number, sweep: number) {
  const q = T.t.xz.data, h = T.t.y.data; let G = grids.get(T)
  if (!G) {
    const F = T.t.first.data, K = T.t.kind.data, B = T.t.width.data, C = T.t.turn.data; grids.set(T, G = { head: new Int32Array(16384).fill(-1), of: [], next: [], half: [], turns: [] })
    for (let w = 0; w < F.length - 1; w++) if (K[w] !== 3 && K[w] <= 5) for (let i = F[w]; i < F[w + 1] - 1; i++) { const dx = q[2 * i + 2] - q[2 * i], dz = q[2 * i + 3] - q[2 * i + 1], n = Math.ceil(Math.hypot(dx, dz) / 100); let last = -1; for (let k = 0; k <= n; k++) { const c = cell(q[2 * i] + dx * k / (n || 1)) * 128 + cell(q[2 * i + 1] + dz * k / (n || 1)); if (c === last) continue; last = c; G.of.push(i); G.next.push(G.head[c]); G.half.push(B[w] * .05 + .3); G.turns.push(K[w] === 1 && C[w] ? 1 : 0); G.head[c] = G.of.length - 1 } }
  }
  const X = (x - T.x) * 20, Z = (z - T.z) * 20
  for (let a = cell(X - 60); a <= cell(X + 60); a++) for (let b = cell(Z - 60); b <= cell(Z + 60); b++) for (let e = G.head[a * 128 + b]; e >= 0; e = G.next[e]) {
    const i = G.of[e], u = (X - q[2 * i]) * .05, v = (Z - q[2 * i + 1]) * .05, c = (q[2 * i + 2] - q[2 * i]) * .05, d = (q[2 * i + 3] - q[2 * i + 1]) * .05, t = Math.min(Math.max((u * c + v * d) / (c * c + d * d || 1), 0), 1)
    if ((u - c * t) ** 2 + (v - d * t) ** 2 < (G.half[e] + G.turns[e] * sweep) ** 2 && Math.abs(h[i] * .025 - 50 - y) < 2) return true
  }
  return false
}
/** Does the line from a to b cross the one from c to d? */
const cuts = (q: ArrayLike<number>, a: number, b: number, c: number, d: number) => turn(q, a, b, c) * turn(q, a, b, d) < 0 && turn(q, c, d, a) * turn(q, c, d, b) < 0
/** Points of the lines without those that turn back on themselves (a spur of up to 0.8 m in the map) or lie on top of the last one. */
function tidy(first: ArrayLike<number>, q: ArrayLike<number>) {
  const pts: number[] = [], out = new Uint32Array(first.length)
  for (let w = 0; w < first.length - 1; w++) {
    const p: number[] = [], e = first[w + 1] - 1, from = pts.length; for (let i = first[w]; i <= e; i++) if (!p.length || i === e || Math.hypot(q[2 * i] - q[2 * p[p.length - 1]], q[2 * i + 1] - q[2 * p[p.length - 1] + 1]) > 3) p.push(i)
    for (let i = 0; i < p.length - 3; i++) for (let j = i + 2, L = 0; j < p.length - 1 && L < 200; j++) { L += Math.hypot(q[2 * p[j]] - q[2 * p[j - 1]], q[2 * p[j] + 1] - q[2 * p[j - 1] + 1]); if (cuts(q, p[i], p[i + 1], p[j], p[j + 1])) { p.splice(i + 1, j - i); j = i + 1; L = 0 } } // a knot under 10 m
    for (let k = 1; k < p.length - 1; k++) { const a = q[2 * p[k]] - q[2 * p[k - 1]], b = q[2 * p[k] + 1] - q[2 * p[k - 1] + 1], c = q[2 * p[k + 1]] - q[2 * p[k]], d = q[2 * p[k + 1] + 1] - q[2 * p[k] + 1]; const m = Math.hypot(a, b), n = Math.hypot(c, d); if (Math.min(m, n) < 16 && a * c + b * d < -.1 * m * n) { p.splice(k, 1); k = Math.max(k - 2, 0) } }
    for (const i of p) pts.push(i); out[w] = from
  }
  out[first.length - 1] = pts.length; return { pts, first: out }
}
/** Do these two ends lie at one place? A wrong ref must not carry anyone off. */
export function meets(a: Ways, i: number, e: number, b: Ways, j: number, f: number) { const p = e ? a.first[i + 1] - 1 : a.first[i], q = f ? b.first[j + 1] - 1 : b.first[j], x = a.x[p] - b.x[q], z = a.z[p] - b.z[q]; return x * x + z * z < 2.25 }
/** Two crossings that meet in the road though each has a signal of its own: never green together, so nobody goes from one to the other. */
const apart = (a: Ways, i: number, b: Ways, j: number) => b.kind[j] === CROSSING && a.guard[i] === 1 && b.guard[j] === 1 && a.len[i] > .5 && b.len[j] > .5 && (a.sig[3 * i + 1] !== b.sig[3 * j + 1] || a.sig[3 * i] !== b.sig[3 * j])
/** How gladly people take a kind of way: metres count for so much. Three sorts of walker: anyone, out for a run or a stroll, on wheels. */
const LIKE = [[1, 1.05, 1.5, 1, 1, 1.5, 1, 2.5, 1.6, 2], [2.2, 1, 1.05, 1.5, 1.2, 3, .55, 4, 2, 9], [1, 1.1, 4, 1, 1, 1e9, 1, 9, 2, 2]]
/** What a crossing costs beside its length, by its guard. */
const WAIT = [26, 10, 5, 8]
export const FIELDS = 26, sortOf = (f: number) => f < 14 ? 0 : f < 20 ? 1 : 2
/** Everything within reach of the camera, numbered from 0. Numbers change when it is built anew: people keep tile and row. */
export class Around {
  n = 0; tile = new Int32Array(0); row = new Int32Array(0); len = new Float32Array(0); x = new Float32Array(0); y = new Float32Array(0); z = new Float32Array(0); kind = new Uint8Array(0); /** people a metre in the busiest hour */ dense = new Float32Array(0)
  adj0 = new Int32Array(1); /** number * 2 + end at which one comes in */ adj = new Int32Array(0); cost: Float32Array[] = []; /** number * 2 + end: the way it points there, outwards */ hx = new Float32Array(0); hz = new Float32Array(0); /** 1 = part of a scrap of the map that leads nowhere */ lone = new Uint8Array(0)
  /** far[f][number * 2 + end]: how far it is to where field f leads, for someone who leaves by that end */ far: Float32Array[] = []; root = new Int32Array(FIELDS).fill(-1); private turn = 0
  constructor(private ways: (Ways | undefined)[], private net: Net) {}
  /** -> for each stretch its number before, -1 = new here */
  build(ex: number, ez: number, reach: number) {
    const was = new Map<number, number>(); for (let i = 0; i < this.n; i++) was.set(this.tile[i] * ROWS + this.row[i], i)
    const T: number[] = [], W: number[] = []
    for (const w of this.ways) if (w) {
      w.local.fill(-1); if (Math.abs(w.tile.x - ex) > reach + 1700 || Math.abs(w.tile.z - ez) > reach + 1700) continue
      for (let i = 0; i < w.n; i++) { const m = (w.first[i] + w.first[i + 1]) >> 1, h = w.len[i] / 2, dx = w.x[m] - ex, dz = w.z[m] - ez, R = reach + h; if (dx * dx + dz * dz < R * R) { w.local[i] = T.length; T.push(w.tile.no); W.push(i) } }
    }
    const n = this.n = T.length, old = this.far; this.tile = Int32Array.from(T); this.row = Int32Array.from(W); this.len = new Float32Array(n); this.x = new Float32Array(n); this.y = new Float32Array(n); this.z = new Float32Array(n); this.kind = new Uint8Array(n); this.dense = new Float32Array(n); this.cost = LIKE.map(() => new Float32Array(n)); this.adj0 = new Int32Array(2 * n + 1); this.hx = new Float32Array(2 * n); this.hz = new Float32Array(2 * n)
    const adj: number[] = []
    for (let i = 0; i < n; i++) {
      const w = this.ways[T[i]]!, r = W[i], k = this.kind[i] = w.kind[r], L = this.len[i] = w.len[r]; w.where(r, L / 2); this.x[i] = P.x; this.y[i] = P.y; this.z[i] = P.z; this.dense[i] = w.crowd[r] / 500
      const wide = w.right[r] - w.left[r], quiet = 1 + .5 / (1 + w.crowd[r] / 25) + (wide < .7 ? .5 : 0); for (let s = 0; s < 3; s++) this.cost[s][i] = Math.min(L * LIKE[s][k] * (s === 1 ? 1 : quiet) + (k === CROSSING ? WAIT[w.guard[r]] ?? 10 : 0), 1e8)
      const near = Math.min(1.5, L); for (let e = 0; e < 2; e++) { w.where(r, e ? L : 0); const x = P.x, z = P.z; w.where(r, e ? L - near : near); const a = x - P.x, b = z - P.z, d = Math.sqrt(a * a + b * b) || 1; this.hx[2 * i + e] = a / d; this.hz[2 * i + e] = b / d }
      for (let e = 0; e < 2; e++) { this.adj0[2 * i + e] = adj.length; for (let j = w.link0[2 * r + e]; j < w.link0[2 * r + e + 1]; j++) { const to = this.net.to(w.tile, w.link[j]); if (to < 0) continue; const o = to % ROWS, v = this.ways[Math.floor(to / ROWS)], q = v && o >> 1 < v.n ? v.local[o >> 1] : -1; if (q >= 0 && meets(w, r, e, v!, o >> 1, o & 1) && !(k === CROSSING && apart(w, r, v!, o >> 1))) adj.push(q * 2 + (o & 1)) } }
    }
    this.adj0[2 * n] = adj.length; this.adj = Int32Array.from(adj)
    // two bits of centimetres that lead to each other at both ends: nobody walks in that circle
    const links = (e: number, j: number) => { for (let k = this.adj0[e]; k < this.adj0[e + 1]; k++) if (adj[k] >> 1 === j) return true; return false }, shut = (i: number) => { for (const c of this.cost) c[i] = 1e9 }
    for (let i = 0; i < n; i++) if (this.len[i] < 1) for (let k = this.adj0[2 * i]; k < this.adj0[2 * i + 1]; k++) { const j = adj[k] >> 1; if (j > i && this.len[j] < 1 && links(2 * i + 1, j)) { shut(j); if (this.adj0[2 * i + 1] - this.adj0[2 * i] < 2 || this.adj0[2 * i + 2] - this.adj0[2 * i + 1] < 2) shut(i) } }
    // what hangs together; scraps shorter than 80 m stay empty, unless they are worth a visit by themselves
    this.lone = new Uint8Array(n); const seen = new Uint8Array(n), stack: number[] = []
    for (let i = 0; i < n; i++) if (!seen[i]) { let sum = 0, good = false; const all: number[] = []; seen[i] = 1; stack.push(i); while (stack.length) { const j = stack.pop()!, k = this.kind[j]; all.push(j); sum += this.len[j]; good ||= k === BEACH || k === PIER || k === SQUARE; for (let a = this.adj0[2 * j]; a < this.adj0[2 * j + 2]; a++) { const q = this.adj[a] >> 1; if (!seen[q]) { seen[q] = 1; stack.push(q) } } } if (sum < 80 && !good) for (const j of all) this.lone[j] = 1 }
    // the ways worked out before still hold until each has been done again
    this.far = Array.from({ length: FIELDS }, () => new Float32Array(2 * n).fill(1e9)); const root = this.root.slice(), from = new Int32Array(n).fill(-1); for (let i = 0; i < n; i++) from[i] = was.get(T[i] * ROWS + W[i]) ?? -1
    this.root.fill(-1); for (let i = 0; i < n; i++) if (from[i] >= 0) for (let f = 0; f < FIELDS; f++) if (root[f] === from[i]) this.root[f] = i
    if (old.length) for (let f = 0; f < FIELDS; f++) { const a = old[f], b = this.far[f]; for (let i = 0; i < n; i++) if (from[i] >= 0) { b[2 * i] = a[2 * from[i]]; b[2 * i + 1] = a[2 * from[i] + 1] } }
    return from
  }
  /** Works out one field; without a number the next in turn. */
  field(want: Float32Array, rand: () => number, f = this.turn = (this.turn + 1) % FIELDS) {
    const n = this.n; if (!n) return; const sort = sortOf(f), cost = this.cost[sort]
    if (this.root[f] < 0 || rand() < .02) { // a new goal, where people want to be
      let best = -1, b = -1; for (let k = 0; k < 24; k++) { const i = rand() * n | 0; if (cost[i] > 1e7 || this.kind[i] === CROSSING || this.kind[i] !== PIER && this.kind[i] !== BEACH && (this.adj0[2 * i] === this.adj0[2 * i + 1] || this.adj0[2 * i + 1] === this.adj0[2 * i + 2])) continue; const v = (sort === 1 ? (this.kind[i] === SEAWALL || this.kind[i] === PATH || this.kind[i] === TRAIL ? 1 : .05) * this.len[i] : want[i] + .1) * (.2 + rand()); if (v > b) { b = v; best = i } }
      this.root[f] = best
    }
    const g = this.root[f], D = this.far[f]; if (g < 0) return; D.fill(1e9)
    // Dijkstra from the goal outwards; D[leaving j by e] = least over what joins there of its cost + D[leaving that by its other end]
    const { adj0, adj } = this; let m = 0; if (heapD.length < 2 * n + 2) { heapD = new Float32Array(2 * n + 2); heapN = new Int32Array(2 * n + 2); place = new Int32Array(2 * n) } place.fill(-1, 0, 2 * n)
    const push = (v: number, d: number) => { let i = place[v]; if (i < 0) i = m++; while (i > 0) { const p = (i - 1) >> 1; if (heapD[p] <= d) break; heapD[i] = heapD[p]; heapN[i] = heapN[p]; place[heapN[i]] = i; i = p } heapD[i] = d; heapN[i] = v; place[v] = i }
    for (let e = 0; e < 2; e++) for (let k = adj0[2 * g + e]; k < adj0[2 * g + e + 1]; k++) if (adj[k] >> 1 !== g && D[adj[k]] > 0) { D[adj[k]] = 0; push(adj[k], 0) }
    while (m) {
      const v = heapN[0], d = heapD[0]; m--; place[v] = -1
      if (m) { const u = heapN[m], q = heapD[m]; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= m) break; if (c + 1 < m && heapD[c + 1] < heapD[c]) c++; if (heapD[c] >= q) break; heapD[i] = heapD[c]; heapN[i] = heapN[c]; place[heapN[i]] = i; i = c } heapD[i] = q; heapN[i] = u; place[u] = i }
      const j = v >> 1, x = d + cost[j], into = v ^ 1; if (j === g || x >= 1e7) continue
      for (let k = adj0[into]; k < adj0[into + 1]; k++) { const u = adj[k]; if (x < D[u] && u >> 1 !== j) { const q = x + sharp(this.hx[u] * this.hx[into] + this.hz[u] * this.hz[into]); if (q < D[u]) { D[u] = q; push(u, q) } } }
    }
  }
}
/** What a turn costs, by the product of the ways the two stretches point where they meet: 1 = straight back. */
export const sharp = (dot: number) => dot > .75 ? 160 : dot > .35 ? 30 : 0
let heapD = new Float32Array(0), heapN = new Int32Array(0), place = new Int32Array(0)
