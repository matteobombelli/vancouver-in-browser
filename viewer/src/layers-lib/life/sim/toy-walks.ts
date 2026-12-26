import { ACT } from '../people/kinds'
import { table } from '../table'
import { LANE, pack } from './toy'
/** The made-up town of toy.ts for those on foot, in the format of tiles/walks (docs/LIFE.md): sidewalks with poles and doors, crossings of every kind, kerbs, bus stops, a park with benches, stairs, a gap one has to walk through in single file, a pier, a seawall. A test: everything is where one would expect it, so whatever goes wrong here is the simulation's fault. */
type P = [number, number]
interface Way { pts: P[]; band: P[]; y: (p: P, i: number) => number; kind: number; crowd: number; rhythm: number; guard: number; sig: number[]; link: [number[], number[]]; ends: [string, string] }
const AT = [-150, 0, 150], EDGE = 300, KERB = .15, OFF = 2.2, num = (axis: number, i: number) => i === 1 ? 2 : 1, half = (axis: number, i: number) => num(axis, i) * 3.3 + .4, act = (n: string) => Math.max((ACT as readonly string[]).indexOf(n), 0)
const ground = (p: P) => 8 + 8 * Math.sin(p[0] / 90), dist = (a: P, b: P) => Math.hypot(a[0] - b[0], a[1] - b[1]), mix = (a: P, b: P, f: number): P => [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]
export function toyWalks(roads: ArrayBuffer): { data: ArrayBuffer; note: any } {
  const ways: Way[] = [], doors: { w: number; at: number; p: P }[] = [], spots: { w: number; at: number; p: P; yaw: number; act: number; seat: number; group: number; use: number }[] = []
  /** a stretch between two named places; `band` left and right of it, `more` changes points of it */
  const add = (ends: [string, string], a: P, b: P, l: number, r: number, more: Partial<Way> = {}) => {
    const n = Math.max(Math.ceil(dist(a, b) / 12), 1), pts = Array.from({ length: n + 1 }, (_, i) => mix(a, b, i / n))
    return ways.push({ ends, pts, band: pts.map(() => [l, r] as P), y: p => ground(p) + KERB, kind: 0, crowd: 15, rhythm: 0, guard: 0, sig: [0, 0, 1], link: [[], []], ...more }) - 1
  }
  const corner = (ix: number, iz: number, sx: number, sz: number): P => [AT[ix] + sx * (half(1, ix) + OFF), AT[iz] + sz * (half(0, iz) + OFF)], S = [-1, 1]
  /** doors every 11 m on the side away from the street, now and then a pole at the kerb */
  const front = (w: number, side: number, corners = [true, true]) => { const { pts, band } = ways[w], L = dist(pts[0], pts.at(-1)!), dx = (pts.at(-1)![0] - pts[0][0]) / L, dz = (pts.at(-1)![1] - pts[0][1]) / L; for (let s = 9; s < L - 9; s += 11) { const p = mix(pts[0], pts.at(-1)!, s / L); doors.push({ w, at: s, p: [p[0] - dz * side * 2.6, p[1] + dx * side * 2.6] }) } band.forEach((b, i) => { if (i % 3 === 1) b[side > 0 ? 0 : 1] = -side * .7; if (!i && corners[0] || i === band.length - 1 && corners[1]) b[side > 0 ? 0 : 1] = 0 /* not on the very corner, which those who turn cut */ }) }; let mouth = -1
  for (let i = 0; i < 3; i++) for (const s of S) for (let k = -1; k < 3; k++) { // along the i-th street of each direction, side s, from crossing street k to the next
    const busy = (axis: number) => ({ crowd: i === 1 ? 100 : axis ? 10 : 40 })
    { const a: P = k < 0 ? [-EDGE, corner(0, i, 1, s)[1]] : corner(k, i, 1, s), b: P = k === 2 ? [EDGE, a[1]] : corner(k + 1, i, -1, s), ends = [k < 0 ? `x${i}${s}-` : `${k}${i}1${s}`, k === 2 ? `x${i}${s}+` : `${k + 1}${i}-1${s}`] as [string, string]
      if (i === 1 && s < 0 && k === 1) { const c: P = [LANE - 3.3, a[1]], e: P = [LANE + 3.3, a[1]]; front(add([ends[0], 'lane-'], a, c, -1.7, 1.7, busy(0)), s, [true, false]); front(add(['lane+', ends[1]], e, b, -1.7, 1.7, busy(0)), s, [false, true]); mouth = add(['lane-', 'lane+'], c, e, -1.7, 1.7, { kind: 3, guard: 2, ...busy(0) }) } // over the back lane
      else front(add(ends, a, b, -1.7, 1.7, busy(0)), s) }
    { const a: P = k < 0 ? [corner(i, 0, s, 1)[0], -EDGE] : corner(i, k, s, 1), b: P = k === 2 ? [a[0], EDGE] : corner(i, k + 1, s, -1); front(add([k < 0 ? `z${i}${s}-` : `${i}${k}${s}1`, k === 2 ? `z${i}${s}+` : `${i}${k + 1}${s}-1`], a, b, -1.7, 1.7, busy(1)), -s) }
  }
  const crossing = [mouth]
  for (let ix = 0; ix < 3; ix++) for (let iz = 0; iz < 3; iz++) {
    const big = [num(0, iz), num(1, ix)], signal = big[0] + big[1] >= 3 && ix < 2, sig = [(ix * 13 + iz * 21) % 60, 0, 2], crowd = 60
    for (const s of S) for (const over of [0, 1]) { // over the street along x (0) or z (1), on side s of the junction
      const c = (t: number) => over ? corner(ix, iz, t, s) : corner(ix, iz, s, t), kerb = (t: number): P => over ? [AT[ix] + t * half(1, ix), c(t)[1]] : [c(t)[0], AT[iz] + t * half(0, iz)], name = (t: number) => over ? `${ix}${iz}${t}${s}` : `${ix}${iz}${s}${t}`, id = `${ix}${iz}${s}${over}`
      for (const t of S) add([name(t), id + t], c(t), kerb(t), -1.2, 1.2, { crowd, y: (p, i) => ground(p) + (i ? 0 : KERB) })
      crossing.push(add([id + -1, id + 1], kerb(-1), kerb(1), -1.2, 1.2, { kind: 3, crowd, y: ground, guard: signal ? 1 : big[0] === big[1] || big[over] < big[1 - over] ? 3 : ix === 2 ? 2 : 0, sig: signal ? [sig[0], 1 - over, 2] : [0, 0, 1] }))
    }
  }
  // the park in the south-east block: a path from corner to corner with benches, stairs up to a terrace, a gap of 0.6 m
  const a = corner(1, 1, 1, 1), z = corner(2, 2, -1, -1), m = mix(a, z, .45), q: P = [m[0] + 34, m[1] - 20], t: P = [m[0] + 40, m[1] - 23.5], e = corner(2, 1, -1, 1), up = (n: number) => (p: P, i: number) => ground(p) + KERB + (n === 1 ? i * .14 * 2 : 1.4)
  const p1 = add(['1111', 'm'], a, m, -1.5, 1.5, { kind: 1, crowd: 60, rhythm: 1 }); add(['m', '22-1-1'], m, z, -1.5, 1.5, { kind: 1, crowd: 60, rhythm: 1 }); const gap = add(['m', 'q'], m, q, -1.2, 1.2, { kind: 1, crowd: 40, rhythm: 1 }); ways[gap].band[2] = [-.05, .05]
  const st = add(['q', 't'], q, t, -1, 1, { kind: 5, crowd: 40, rhythm: 1, y: up(1) }); ways[st].pts = Array.from({ length: 6 }, (_, i) => mix(q, t, i / 5)); ways[st].band = ways[st].pts.map(() => [-1, 1] as P)
  add(['t', '21-11'], t, e, -1.2, 1.2, { kind: 1, crowd: 40, rhythm: 1, y: (p, i) => ground(p) + KERB + 1.4 * Math.max(1 - i / 3, 0) }); add(['m', 'pier'], m, [m[0] - 30, m[1] + 45], -2, 2, { kind: 8, crowd: 40, rhythm: 1 }); add(['x2-1-', 'x21-'], [-EDGE, corner(0, 2, 1, -1)[1]], [-EDGE, corner(0, 2, 1, 1)[1]], -2, 2, { kind: 6, crowd: 80, rhythm: 1 })
  { const A = ways[p1].pts[0], B = ways[p1].pts.at(-1)!, L = dist(A, B), dx = (B[0] - A[0]) / L, dz = (B[1] - A[1]) / L; for (let s = 8, n = 0; s < L - 4; s += 7, n++) for (let k = 0; k < 3; k++) { const o = mix(A, B, (s + k * .6) / L); spots.push({ w: p1, at: s + k * .6, p: [o[0] - dz * 2.3, o[1] + dx * 2.3], yaw: Math.atan2(-dz, dx), act: act('sit'), seat: 45, group: n % 2 ? 0 : 100 + n, use: 0 }) } }
  // people waiting at the bus stops of toy.ts, in two rows
  const R = table(roads), rp = R.xz.data, rf = R.first.data, along = (l: number, s: number): [P, P] => { for (let i = rf[l]; ; i++) { const p: P = [rp[2 * i] * .05, rp[2 * i + 1] * .05], u: P = [rp[2 * i + 2] * .05, rp[2 * i + 3] * .05], d = dist(p, u) || 1; if (s <= d || i === rf[l + 1] - 2) return [mix(p, u, s / d), [(u[0] - p[0]) / d, (u[1] - p[1]) / d]]; s -= d } }
  for (let i = 0; i < R.stop.rows; i++) {
    const [l, dm] = R.stop.data.subarray(5 * i, 5 * i + 2), [c, h] = along(l, dm / 10); let w = -1, best = 1e9, at = 0; ways.forEach((v, j) => { if (v.kind || dist(v.pts[0], v.pts.at(-1)!) < 20) return; const A = v.pts[0], B = v.pts.at(-1)!, L = dist(A, B), s = ((c[0] - A[0]) * (B[0] - A[0]) + (c[1] - A[1]) * (B[1] - A[1])) / L; if (s < 8 || s > L - 8) return; const d = dist(mix(A, B, s / L), c); if ((mix(A, B, s / L)[0] - c[0]) * -h[1] + (mix(A, B, s / L)[1] - c[1]) * h[0] > 0 && d < best) { best = d; w = j; at = s } }); if (w < 0 || best > 9) continue
    const A = ways[w].pts[0], B = ways[w].pts.at(-1)!, L = dist(A, B), way = Math.sign((B[0] - A[0]) * h[0] + (B[1] - A[1]) * h[1]); for (let k = 0; k < 8; k++) { const s = at - way * (1 + .75 * (k >> 1)), o = mix(A, B, s / L), r = .5 - (k & 1) * .8; spots.push({ w, at: s, p: [o[0] + h[1] * r, o[1] - h[0] * r], yaw: Math.atan2(h[1], -h[0]) + Math.PI, act: act(k % 3 ? 'stand' : 'phone'), seat: 0, group: i + 1, use: 1 }) }
  }
  // what joins where
  const at = new Map<string, number[]>(); ways.forEach((w, i) => w.ends.forEach((n, k) => { const l = at.get(n); if (l) l.push(2 * i + k); else at.set(n, [2 * i + k]) })); ways.forEach((w, i) => w.ends.forEach((n, k) => { w.link[k] = at.get(n)!.filter(v => v !== 2 * i + k) }))
  // which lanes a crossing goes over
  const over: number[][] = ways.map(() => []), where: number[][] = ways.map(() => [])
  for (const c of crossing) { const [A, B] = [ways[c].pts[0], ways[c].pts.at(-1)!], bx = B[0] - A[0], bz = B[1] - A[1], L = Math.hypot(bx, bz); for (let l = 0; l < rf.length - 1; l++) for (let i = rf[l], d = 0; i < rf[l + 1] - 1; i++) { const px = rp[2 * i] * .05, pz = rp[2 * i + 1] * .05, ax = rp[2 * i + 2] * .05 - px, az = rp[2 * i + 3] * .05 - pz, k = ax * bz - az * bx, D = Math.hypot(ax, az), s = ((A[0] - px) * bz - (A[1] - pz) * bx) / k, u = ((A[0] - px) * az - (A[1] - pz) * ax) / k; if (Math.abs(k) > 1e-6 && s >= 0 && s < 1 && u >= 0 && u <= 1) { over[c].push(l); where[c].push((d + s * D) * 10, u * L * 10) } d += D } }
  const pts = ways.flatMap(w => w.pts), from = (n: number[]) => { const o = new Uint32Array(n.length + 1); n.forEach((v, i) => o[i + 1] = o[i] + v); return o }, u1 = (f: (w: Way) => number) => [Uint8Array.from(ways, f), 1] as [Uint8Array, number], place = (l: { p: P }[]) => [Int16Array.from(l.flatMap(d => d.p), v => Math.round(v * 20)), 2] as [Int16Array, number], high = (l: { p: P }[]) => [Uint16Array.from(l, d => Math.round((ground(d.p) + KERB + 50) * 40)), 1] as [Uint16Array, number], spot = (f: (s: typeof spots[0]) => number) => [Uint8Array.from(spots, f), 1] as [Uint8Array, number]
  return { note: { near: [] }, data: pack({
    first: [from(ways.map(w => w.pts.length)), 1], xz: [Int16Array.from(pts.flat(), v => Math.round(v * 20)), 2], y: [Uint16Array.from(ways.flatMap(w => w.pts.map((p, i) => Math.round((w.y(p, i) + 50) * 40)))), 1], band: [Int8Array.from(ways.flatMap(w => w.band.flat()), v => Math.round(v * 10)), 2],
    kind: u1(w => w.kind), link0: [from(ways.flatMap(w => w.link.map(l => l.length))), 1], link: [Uint32Array.from(ways.flatMap(w => w.link.flat())), 1], crowd: u1(w => w.crowd), rhythm: u1(w => w.rhythm), guard: u1(w => w.guard), sig: [Uint8Array.from(ways.flatMap(w => w.sig)), 3], road: u1(() => 0),
    over0: [from(over.map(l => l.length)), 1], over: [Uint32Array.from(over.flat()), 1], over_at: [Uint16Array.from(where.flat(), Math.round), 2], door: [Uint32Array.from(doors.flatMap(d => [d.w, Math.round(d.at * 10)])), 2], door_xz: place(doors), door_y: high(doors), door_kind: [Uint8Array.from(doors, (_, i) => i % 3), 1],
    spot: [Uint32Array.from(spots.flatMap(s => [s.w, Math.round(s.at * 10)])), 2], spot_xz: place(spots), spot_y: high(spots), spot_yaw: spot(s => Math.round(s.yaw * 128 / Math.PI) & 255), spot_act: spot(s => s.act), spot_seat: spot(s => s.seat), spot_rhythm: spot(s => s.use ? 0 : 1), spot_group: [Uint16Array.from(spots, s => s.group), 1], spot_use: spot(s => s.use),
  }) }
}
