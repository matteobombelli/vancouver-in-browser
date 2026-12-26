import { place, share_, when, type Course, type Note, type Run, type Spot, type Trip } from './course'
/** Who gets on and off, worked out from the clock alone: the same people at the same second whoever asks, and nothing kept from one moment to the next but plans that could be made again. Platforms, lanes, stairs and places to wait come from pipeline/life/rides_folk.py (how they are laid out stands there). No three.js and no page in here, so that rides_board.mjs can check it.
 *  An EVENT is a train that opens its doors at an edge; it has one PLAN. First some get off, one after the other through each door, go along the lane to the nearest stairs and down. Then those who have waited get on; they came one by one since the train before. Everybody sets off as soon as he comes near nobody who was placed before him: those of his own plan, those who got off the train before, and those of the station's earlier edges. So a plan needs a few others, never a chain of them.
 *  A way out ends out of sight: behind a dark door, or it goes on by a TAIL, over the street and along the walkways to the door of a shop or a house. The tails are not part of a plan: whoever comes or goes by one is only drawn on it (whole()), all at one pace, so that nobody catches up with another.
 *  Where no stairs can be reached (an edge without exits) nobody may come or go: those who get off wait for the next train and take it. */
const WALK = 1.3, STAIRS = .85, NEAR = .47, GAP = .95, FIT = 1.3, SHUT = 2.8, CLOSE = 95 // m/s on the level and on stairs; m between two people's middles; s from one to the next through a door; s after a door begins to open until somebody fits through; s before it is shut by which all are in; s from one train to the next after which nobody of the first is left
type P3 = [number, number, number]
/** How a way out goes on: corners as One.k, from 0 s to `long`, for those who leave and for those who come; does it end behind a door? */
export interface Tail { out: number[]; in: number[]; long: number; door: boolean }
export interface Exit { /** where it leaves the lane */ u: number; p: Float64Array; long: number; room: number; /** metres from which its end can be seen */ far: number; tails: Tail[] }
export interface Edge { x: number; y: number; z: number; line: Float64Array; spots: { i: number; u: number; v: number; p: P3; yaw: number; act: number }[]; exits: Exit[]; rhythm: string; /** earlier edges of the station */ mates: Edge[]; /** 1 both, 2 only off, 3 only on */ kind: number; from: number; to: number; sill: number; off: number; on: number; events: Event[]; /** s of its longest tail */ tail: number }
/** Doors open at second `open` of the hour, `long` seconds; u: where they are along the edge; key: its own number. */
export interface Event { run: Run; /** seconds after the run set off */ t0: number; open: number; long: number; doors: number[]; key: number }
/** Somebody: corners of his way (seconds after the doors open, x, y, z); act (rides_folk.py) and yaw while he stands; the spot of the one he talks to; the door and when he is in it; the way he comes or goes. */
export interface One { exit?: Exit; seed: number; k: number[]; act: number; yaw: number; spot: number; pair: number; door: number; pass: number }
export interface Plan { event: Event; off: One[]; on: One[]; /** seconds since the train before shut its doors */ since: number }
export const rand = (a: number, b: number) => { const s = Math.sin(a * 12.9898 + b * 78.233) * 43758.5453; return s - Math.floor(s) }
/** Metres along an edge and away from the track's middle -> x, height, z; and back. */
export function spotAt(g: Edge, u: number, v: number): P3 { const l = g.line, n = l.length / 3, w = (u + 48) / 8, i = Math.min(Math.max(Math.floor(w), 0), n - 2), t = w - i, o = i * 3, dx = l[o + 3] - l[o], dz = l[o + 5] - l[o + 2], d = Math.hypot(dx, dz) || 1; return [l[o] + dx * t - dz / d * v, l[o + 1] + (l[o + 4] - l[o + 1]) * t, l[o + 2] + dz * t + dx / d * v] }
export function uv(l: Float64Array, x: number, z: number) {
  let best = 1e9, u = 0, v = 0; for (let o = 0, last = l.length - 6; o <= last; o += 3) { const dx = l[o + 3] - l[o], dz = l[o + 5] - l[o + 2], L = Math.hypot(dx, dz) || 1, a = ((x - l[o]) * dx + (z - l[o + 2]) * dz) / L, b = ((z - l[o + 2]) * dx - (x - l[o]) * dz) / L, w = Math.min(Math.max(a, o ? 0 : -99), o < last ? L : 99), d = Math.hypot(a - w, b); if (d < best) { best = d; u = o / 3 * 8 - 48 + w; v = b } } return [u, v]
}
/** doors: metres from the middle of a train to each of its doors. */
export function edges(e: ArrayLike<number>, line: ArrayLike<number>, spot: ArrayLike<number>, exit: ArrayLike<number>, way: ArrayLike<number>, tail: ArrayLike<number> | undefined, go: ArrayLike<number> | undefined, note: Note, runs: Run[], doors: (r: Run) => number[]) {
  const n = e.length / 14, out: Edge[] = [], E = tail ? 3 : 2 /* an older file has no tails */, T = tail?.length ?? 0; let next = 0
  for (let i = 0; i < n; i++) {
    const o = i * 14, x = e[o] / 100, y = e[o + 1] / 100, z = e[o + 2] / 100, to = (k: number, all: number) => i < n - 1 ? e[o + 14 + k] : all, cut = (a: ArrayLike<number>, i: number, j: number) => Float64Array.from({ length: (j - i) * 3 }, (_, k) => a[i * 3 + k] / 100 + [x, y, z][k % 3]), L = cut(line, e[o + 3], to(3, line.length / 3)), from = e[o + 9] / 100, end = e[o + 10] / 100, spots: Edge['spots'] = [], exits: Exit[] = [], mates: Edge[] = []
    for (let k = e[o + 4]; k < to(4, spot.length / 5); k++) { const p: P3 = [x + spot[k * 5] / 100, y + spot[k * 5 + 2] / 100, z + spot[k * 5 + 1] / 100], [u, v] = uv(L, p[0], p[2]); spots.push({ i: k, u, v, p, yaw: spot[k * 5 + 3] / 100, act: spot[k * 5 + 4] }) }
    for (let k = e[o + 5]; k < to(5, exit.length / E); k++) { const p = cut(way, exit[k * E], k * E + E < exit.length ? exit[k * E + E] : way.length / 3); let long = 0; for (let j = 3; j < p.length; j += 3) long += Math.hypot(p[j] - p[j - 3], p[j + 2] - p[j - 1]); exits.push({ u: Math.min(Math.max(uv(L, p[0], p[2])[0], from), end), p, long, room: exit[k * E + 1] / 100, far: tail ? exit[k * E + 2] : 0, tails: [] }); const q = exits[exits.length - 1]
      for (; next < T && tail![next] === k; next += 4) { const a = tail![next + 1], b = next + 4 < T ? tail![next + 5] : go!.length / 3, l = new Float64Array((b - a + 1) * 3); l.set(p.subarray(-3)); for (let i = 3; i < l.length; i++) l[i] = l[i - 3] + go![a * 3 + i - 3] / 100; q.tails.push(onward(q, l, tail![next + 2] / 100, !!tail![next + 3])) } }
    for (let k = e[o + 7]; k >= 0; k = e[k * 14 + 7]) mates.push(out[k])
    out.push({ x, y, z, line: L, spots, exits, rhythm: note.busy[e[o + 6]], mates, kind: e[o + 8], from, to: end, sill: e[o + 11] / 100, off: e[o + 12] / 100, on: e[o + 13] / 100, events: [], tail: Math.max(0, ...exits.flatMap(q => q.tails.map(t => t.long))) })
  }
  // which doors open at which edge
  const q: Spot = { x: 0, y: 0, z: 0, pitch: 0, bank: 0 }, r: Spot = { ...q }, seen = new Map<Trip, { t0: number; t1: number; g: Edge; c: Course; s: number; face: number }[]>()
  for (const [n, run] of runs.entries()) {
    const { trip, start } = run; let at = seen.get(trip); if (!at) {
      seen.set(trip, at = []); for (const [t0, t1, side] of trip.doors) {
        const { leg, s } = when(trip, (t0 + t1) / 2), f = side * leg.face; place(leg.course, s - .5, 0, r); place(leg.course, s + .5, 0, q); const dx = q.x - r.x, dz = q.z - r.z, l = Math.hypot(dx, dz) || 1, X = (q.x + r.x) / 2 - dz / l * f, Y = (q.y + r.y) / 2, Z = (q.z + r.z) / 2 + dx / l * f
        const g = out.find(g => { if (Math.hypot(g.x - X, g.z - Z) > 20) return false; const [u, v] = uv(g.line, X, Z); return Math.abs(g.y - Y - (g.sill > 3 ? 2.6 : .8)) < 1.5 && Math.abs(u) < 12 && Math.abs(v - 1) < 1.2 }); if (g) at.push({ t0, t1, g, c: leg.course, s, face: leg.face })
      }
    }
    for (const { t0, t1, g, c, s, face } of at) { const D = doors(run).map(d => { place(c, s + face * d, 0, q); return uv(g.line, q.x, q.z)[0] }).filter(u => u > g.from + .4 && u < g.to - .4); for (let k = 0; k < Math.round(3600 / trip.every); k++) g.events.push({ run, t0, open: (start + k * trip.every + t0) % 3600, long: t1 - t0, doors: D, key: n * 64 + k }) }
  }
  for (const g of out) g.events.sort((a, b) => a.open - b.open); return out
}
/** How busy a line is at an hour. The West Coast Express brings people to town in the morning and takes them home after noon. */
export const busy = (r: string, out: boolean, hour: number) => r === 'w' && hour < 12 !== out ? 0 : share_(r, hour)
/** A way being put together. */
class Way {
  k: number[] = []; t: number; private pace: number
  /** pace: how much faster than others he walks. */
  constructor(t: number, pace = 1) { this.t = t; this.pace = pace }
  to(p: P3) { const k = this.k, n = k.length; if (n) { const d = Math.hypot(p[0] - k[n - 3], p[2] - k[n - 1]), h = Math.abs(p[1] - k[n - 2]); if (d < .02 && h < .02) return; this.t += Math.max(d, h) / (h > .15 * d ? STAIRS : WALK) / this.pace } k.push(this.t, ...p) }
  wait(t: number) { const k = this.k, n = k.length; if (t > this.t) { this.t = t; k.push(t, k[n - 3], k[n - 2], k[n - 1]) } }
  /** Along the lane v from one u to another. */
  along(g: Edge, a: number, b: number, v: number) { const s = Math.sign(b - a); if (s) for (let u = s > 0 ? Math.floor(a / 8) * 8 + 8 : Math.ceil(a / 8) * 8 - 8; (b - u) * s > .3; u += s * 8) this.to(spotAt(g, u, v)); this.to(spotAt(g, b, v)) }
  /** Out or in by an exit, each on his right. fan: those who walk side by side go straight to its next corner, round the outside of it, and so far right or left through the door at the end. */
  exit(q: Exit, out: boolean, fan?: number) {
    const p = q.p, n = p.length / 3, f = out ? 1 : -1; for (let j = fan === undefined ? 0 : 1; j < n; j++) { const i = (out ? j : n - 1 - j) * 3; let x = 0, z = 0, X = 0, Z = 0, turn = 0; for (const [a, b] of [[Math.max(i - 3, 0), i], [i, Math.min(i + 3, n * 3 - 3)]]) { const dx = (p[b] - p[a]) * f, dz = (p[b + 2] - p[a + 2]) * f, l = Math.hypot(dx, dz); if (l > .01) { x -= dz / l; z += dx / l; turn = dz * X - dx * Z; X = dx; Z = dz } } const l = Math.hypot(x, z) || 1, r = (fan === undefined ? q.room : j > n - 3 ? fan : -Math.sign(turn) * (.4 + Math.abs(fan))) / l * Math.min(1.3, 2 / l); this.to([p[i] + x * r, p[i + 1], p[i + 2] + z * r]) }
  }
}
/** The tail p of an exit, with room to both sides, for both directions. */
function onward(q: Exit, p: Float64Array, room: number, door: boolean): Tail {
  const e: Exit = { ...q, p, room }, near = (out: boolean) => { const w = new Way(0); w.exit(q, out); return (out ? w.k.slice(-3) : w.k.slice(1, 4)) as P3 }, a = new Way(0), b = new Way(0); a.to(near(true)); a.exit(e, true); b.exit(e, false); b.to(near(false)); const long = Math.max(a.t, b.t)
  a.wait(long); for (let i = 0; i < b.k.length; i += 4) b.k[i] += long - b.t; return { out: a.k, in: b.k, long, door }
}
/** Which tail somebody takes, and his whole way with it. */
export const tailOf = (o: One) => o.exit && o.exit.tails[o.seed % o.exit.tails.length] as Tail | undefined
export function whole(o: One, comes: boolean) { const T = tailOf(o), k = o.k; if (!T) return k; const l = comes ? T.in : T.out, from = comes ? k[0] - T.long : k[k.length - 4], w = l.slice(); for (let i = 0; i < w.length; i += 4) w[i] += from; return comes ? [...w.slice(0, -4), ...k] : [...k, ...w.slice(4)] }
/** Where somebody is at a time: x, y, z in `at` -> the corner he passed last, to begin with the next time. */
export const at = { x: 0, y: 0, z: 0 }
export function whereabouts(k: number[], t: number, i = 0) { const n = k.length; if (i > n - 8 || k[i] > t) i = 0; while (i < n - 8 && k[i + 4] <= t) i += 4; const h = k[i + 4] - k[i], w = h > 1e-6 ? Math.min(Math.max((t - k[i]) / h, 0), 1) : 1; at.x = k[i + 1] + (k[i + 5] - k[i + 1]) * w; at.y = k[i + 2] + (k[i + 6] - k[i + 2]) * w; at.z = k[i + 3] + (k[i + 7] - k[i + 3]) * w; return i }
/** Everybody who has a place already. */
class Crowd {
  all: { k: number[]; shift: number; box: number[] }[] = []
  static box(k: number[]) { const b = [1e9, 1e9, -1e9, -1e9]; for (let i = 0; i < k.length; i += 4) { b[0] = Math.min(b[0], k[i + 1]); b[1] = Math.min(b[1], k[i + 3]); b[2] = Math.max(b[2], k[i + 1]); b[3] = Math.max(b[3], k[i + 3]) } return b }
  /** shift: seconds from these people's clock to this crowd's. */
  add(k: number[], shift = 0) { this.all.push({ k, shift, box: Crowd.box(k) }) }
  /** Does he keep clear of them all, all the way? Two straight stretches at a time: how near they come follows from where both are at its start and how fast they go. */
  free(a: number[]) {
    const box = Crowd.box(a), A = a.length - 4; for (const { k: b, shift, box: q } of this.all) {
      const B = b.length - 4; let t = Math.max(a[0], b[0] + shift); const end = Math.min(a[A], b[B] + shift); if (t >= end || box[0] > q[2] + NEAR || box[2] < q[0] - NEAR || box[1] > q[3] + NEAR || box[3] < q[1] - NEAR) continue
      let i = 0, j = 0; while (t < end) {
        while (i < A - 4 && a[i + 4] <= t) i += 4; while (j < B - 4 && b[j + 4] + shift <= t) j += 4; let to = Math.min(a[i + 4], b[j + 4] + shift, end); if (to <= t) to = t + 1e-6
        const h = Math.max(a[i + 4] - a[i], 1e-6), g = Math.max(b[j + 4] - b[j], 1e-6), ax = (a[i + 5] - a[i + 1]) / h, az = (a[i + 7] - a[i + 3]) / h, bx = (b[j + 5] - b[j + 1]) / g, bz = (b[j + 7] - b[j + 3]) / g, u = t - a[i], w = t - shift - b[j], x = a[i + 1] + ax * u - b[j + 1] - bx * w, z = a[i + 3] + az * u - b[j + 3] - bz * w, vx = ax - bx, vz = az - bz, vv = vx * vx + vz * vz, m = vv > 1e-9 ? Math.min(Math.max(-(x * vx + z * vz) / vv, 0), to - t) : 0, dx = x + vx * m, dz = z + vz * m
        if (dx * dx + dz * dz < NEAR * NEAR && Math.abs(a[i + 2] + (a[i + 6] - a[i + 2]) * (u + m) / h - b[j + 2] - (b[j + 6] - b[j + 2]) * (w + m) / g) < 1.5) return false; t = to
      }
    } return true
  }
}
/** Where the n-th next to a door stands inside: metres beside it, metres from the sill. A boat has room for more. */
const seat = (g: Edge, n: number): [number, number] => { const m = n % 6; return [(m & 1 ? 1 : -1) * (.52 + .62 * (m >> 1)), g.sill - .85 - .75 * Math.floor(n / 6)] }, ROOM = (g: Edge) => g.sill > 3 ? 18 : 6
const nearest = (g: Edge, u: number) => g.exits.reduce((b, q) => Math.abs(q.u - u) + q.long * .5 < Math.abs(b.u - u) + b.long * .5 ? q : b)
/** Those who get off. `stay`: the places where they wait for the next train, when there is no way out. */
function* leave(g: Edge, e: Event, many: number, crowd: Crowd, stay?: Edge['spots']): Generator<undefined, One[]> {
  const D = e.doors, out: One[] = []; if (!D.length || g.kind === 3) return out; const n = D.map(() => 0), turn = D.map(() => FIT); if (stay) many = Math.min(many, stay.length)
  for (let i = 0; i < many; i++) {
    const s = stay?.[i]
    let d = Math.floor(rand(e.key, i + 1.7) * D.length); for (let j = 0; j < D.length && n[d] >= many / D.length + 1; j++) d = (d + 1) % D.length; if (s) D.forEach((u, j) => { if (Math.abs(u - s.u) + n[j] * 3 < Math.abs(D[d] - s.u) + n[d] * 3) d = j }); const u = D[d], q = s ? undefined : nearest(g, u), to = s?.u ?? q!.u, [side, deep] = seat(g, n[d]), turnAt = u + Math.sign(to - u) * Math.min(.35, Math.abs(to - u)); if (n[d] >= ROOM(g)) continue
    const pace = .92 + .22 * rand(e.key, i + .77), rows = g.kind === 2 ? Math.round((g.on - g.off) / .8) : 0, lane = rows ? g.off + .8 * Math.floor(rand(e.key, i + 2.3) * (rows + 1)) : g.off // where there is room they walk side by side
    for (let t = turn[d]; t < Math.min(turn[d] + 12, e.long - SHUT); t += .35) { // t: in the door
      const w = new Way(-1, pace), into = new Way(0, pace); into.to(spotAt(g, u + side, deep)); into.to(spotAt(g, u, deep)); into.to(spotAt(g, u, g.sill)); w.to(spotAt(g, u + side, deep)); w.wait(t - into.t); w.to(spotAt(g, u, deep)); w.to(spotAt(g, u, g.sill)); const pass = w.t; w.to(spotAt(g, u, (g.sill + g.off) / 2)); w.to(spotAt(g, turnAt, lane)); w.along(g, turnAt, to, lane); if (q) { if (rows) w.exit(q, true, 1.6 * rand(e.key, i + 5.1) - .8); else w.exit(q, true) } else { w.to(s!.p); w.wait(e.long + 60) }
      yield; if (!crowd.free(w.k)) continue; crowd.add(w.k); out.push({ exit: q, seed: Math.floor(rand(e.key * 3.7 + 11, i + .5) * 65535), k: w.k, act: s?.act ?? 0, yaw: s?.yaw ?? 0, spot: s?.i ?? -1, pair: -1, door: d, pass }); n[d]++; turn[d] = t + GAP; break
    }
  }
  return out
}
/** Those who come, wait and get on. The places farthest from the train fill first and empty last: nobody has to pass one who stands. */
function* enter(g: Edge, e: Event, many: number, since: number, off: One[], crowd: Crowd, stayed?: { off: One[]; shift: number }): Generator<undefined, One[]> {
  const D = e.doors, out: One[] = []; if (!D.length || g.kind === 2) return out
  const n = D.map(() => 0), turn = D.map((_, d) => off.reduce((t, o) => o.door === d ? Math.max(t, o.pass + GAP + .2) : t, FIT)), S = stayed ? [] : g.spots.slice().sort((a, b) => rand(a.i, e.key) - rand(b.i, e.key)).slice(0, many).sort((a, b) => b.v - a.v || a.i - b.i), come: { s: Edge['spots'][number]; k: number[]; seed?: number; exit?: Exit }[] = [], early = new Crowd()
  for (const [j, s] of S.entries()) {
    const q = nearest(g, s.u), pace = .92 + .22 * rand(s.i, e.key + .9), arrive = (t: number) => { const w = new Way(t, pace); w.exit(q, false); w.to(spotAt(g, q.u, g.on)); w.along(g, q.u, s.u, g.on); w.to(s.p); return w }, takes = arrive(0).t, lo = takes + 1 - Math.min(since, 600), hi = -5; if (lo > hi) continue
    const wanted = lo + (hi - lo) * Math.min((j + rand(s.i, e.key + .3)) / S.length, 1); for (let m = 0; m < 48; m++) { const t = wanted + (m & 1 ? -1 : 1) * Math.ceil(m / 2) * 1.1; if (t < lo || t > hi) continue; const w = arrive(t - takes); w.wait(FIT); yield; if (!crowd.free(w.k) || !early.free(w.k)) continue; early.add(w.k); come.push({ s, k: w.k.slice(0, -4), exit: q }); break }
  }
  if (stayed) for (const o of stayed.off) { const k = o.k.slice(0, -4); for (let i = 0; i < k.length; i += 4) k[i] += stayed.shift; come.push({ s: g.spots.find(s => s.i === o.spot)!, k, seed: o.seed }) }
  for (const { s, k: came, seed, exit } of come.sort((a, b) => a.s.v - b.s.v || a.s.i - b.s.i)) {
    let d = -1, best = 1e9; D.forEach((u, j) => { const c = Math.abs(u - s.u) + n[j] * 1.8; if (n[j] < ROOM(g) && c < best) { best = c; d = j } }); if (d < 0) continue; const u = D[d], [side, deep] = seat(g, ROOM(g) - 1 - n[d]), go = (t: number) => { const w = new Way(t), a = s.u + Math.sign(u - s.u) * Math.min(.35, Math.abs(u - s.u) / 2), b = u - Math.sign(u - s.u) * Math.min(.35, Math.abs(u - s.u) / 2); w.to(s.p); w.to(spotAt(g, a, g.on)); w.along(g, a, b, g.on); w.to(spotAt(g, u, (g.sill + g.on) / 2)); w.to(spotAt(g, u, g.sill)); const pass = w.t; w.to(spotAt(g, u, deep)); w.to(spotAt(g, u + side, deep)); return { w, pass } }, takes = go(0).pass
    for (let t = Math.max(turn[d], takes - 2.5); t < e.long - SHUT - .7; t += .3) {
      const { w, pass } = go(t - takes); w.wait(e.long + .2); const k = [...came, ...w.k]; yield; if (!crowd.free(k)) continue; crowd.add(k)
      out.push({ exit, seed: seed ?? Math.floor(rand(s.i, e.key * 1.3 + .1) * 65535), k, act: s.act, yaw: s.yaw, spot: s.i, pair: s.act === 2 ? s.i + 1 : s.act === 3 ? s.i - 1 : -1, door: d, pass }); n[d]++; turn[d] = t + GAP; break
    }
  }
  return out
}
/** All plans near by. `goes`: whether a run's train is there at an event; `share`: how busy a line is for those who get off (out) and on. */
export class Board {
  private offs = new Map<Edge, Map<number, One[]>>(); private plans = new Map<Edge, Map<number, Plan>>(); private lists = new Map<Edge, Event[]>()
  private goes: (e: Event) => boolean; private share: (rhythm: string, out: boolean) => number
  constructor(goes: (e: Event) => boolean, share: (rhythm: string, out: boolean) => number) { this.goes = goes; this.share = share }
  /** The trains that stop here in this hour have changed: plans anew, but only where they have. */
  renew(g: Edge) { const l = g.events.filter(this.goes), old = this.lists.get(g), same = old && old.length === l.length && old.every((e, i) => e === l[i]); if (!same) { this.lists.set(g, l); this.offs.delete(g); this.plans.delete(g) } return !same }
  forget() { this.offs.clear(); this.plans.clear(); this.lists.clear() }
  list(g: Edge) { let l = this.lists.get(g); if (!l) this.lists.set(g, l = g.events.filter(this.goes)); return l }
  many(g: Edge, e: Event, out: boolean) { const s = this.share(g.rhythm, out), most = g.kind === 2 ? 44 : g.spots.length; return s && Math.round(most * Math.min(1, .2 + s * .8) * (out ? .45 + .55 * rand(e.key, 9.1) : 1)) }
  /** The plans of g whose people may be about between two times (s after `open` of an event e), with the seconds from their clock to e's. */
  private *about(g: Edge, open: number, from: number, to: number): Generator<undefined, [Plan, number][]> { const l = this.list(g), out: [Plan, number][] = []; for (const [i, e] of l.entries()) { const s = ((e.open - open) % 3600 + 5400) % 3600 - 1800; if (s + e.long + 100 > from && s - this.before(g, l, i) < to) out.push([yield* this.make(g, i), s]) } return out }
  private since(l: Event[], i: number) { if (l.length < 2) return 3600 - l[i].long; const p = l[(i + l.length - 1) % l.length]; return ((l[i].open - p.open) % 3600 + 3600) % 3600 - p.long }
  /** How long before its train the first of a plan come. */
  private before(g: Edge, l: Event[], i: number) { const s = this.since(l, i); return g.exits.length ? Math.min(s, 600) + 12 : s + 40 }
  /** Those who got off the trains shortly before number i and may still be on the platform, with the seconds from their clock to its own. Trains less than CLOSE s apart look back at each other, so there must be a wider gap somewhere in the hour. */
  private *offBefore(g: Edge, i: number): Generator<undefined, [One[], number][]> { const l = this.list(g), n = l.length, out: [One[], number][] = [], gap = (j: number) => this.since(l, j) + l[(j + n - 1) % n].long; if (n > 1 && l.some((_, j) => gap(j) >= CLOSE)) for (let j = i, s = -gap(i); s > -CLOSE; s -= gap(j)) { j = (j + n - 1) % n; out.push([yield* this.out(g, j), s]) } return out }
  private *out(g: Edge, i: number): Generator<undefined, One[]> {
    const l = this.list(g), e = l[i]; let m = this.offs.get(g); if (!m) this.offs.set(g, m = new Map()); let o = m.get(e.key); if (!o) { const c = new Crowd(); for (const f of g.mates) for (const [p, s] of yield* this.about(f, e.open, 0, e.long + 100)) for (const x of [...p.off, ...p.on]) c.add(x.k, s); if (g.exits.length) for (const [was, s] of yield* this.offBefore(g, i)) for (const x of was) c.add(x.k, s); o = yield* leave(g, e, this.many(g, e, true), c, this.stay(g, i)); m.set(e.key, o) } return o
  }
  /** Without a way out the places are shared by two trains in turn (by three where their number is odd): those who get off never take one where somebody still stands. */
  private stay(g: Edge, i: number) { if (g.exits.length) return; const l = this.list(g), n = l.length, half = n & 1 ? 3 : 2, mine = n & 1 && i === n - 1 ? 2 : i & 1; return n < 2 ? [] : g.spots.filter((_, k) => k % half === mine) }
  *make(g: Edge, i: number): Generator<undefined, Plan> {
    const l = this.list(g), e = l[i]; let m = this.plans.get(g); if (!m) this.plans.set(g, m = new Map()); const had = m.get(e.key); if (had) return had
    const since = this.since(l, i), off = yield* this.out(g, i), c = new Crowd(); let stayed: { off: One[]; shift: number } | undefined; for (const o of off) c.add(o.k)
    if (l.length > 1) { const j = (i + l.length - 1) % l.length, s = -(since + l[j].long), was = yield* this.out(g, j); if (g.exits.length) { for (const o of was) c.add(o.k, s); for (const [w, s_] of yield* this.offBefore(g, i)) if (w !== was) for (const o of w) c.add(o.k, s_) } else stayed = { off: was, shift: s } } else if (!g.exits.length) stayed = { off: [], shift: 0 }
    for (const f of g.mates) for (const [p, s] of yield* this.about(f, e.open, -Math.min(since, 600), e.long)) for (const x of [...p.off, ...p.on]) c.add(x.k, s)
    const p: Plan = { event: e, off: g.exits.length ? off : [], on: yield* enter(g, e, this.many(g, e, false), since, off, c, stayed), since }; m.set(e.key, p); return p
  }
  /** Forget what is over, or all of an edge. */
  drop(g: Edge, time?: number) { const m = this.plans.get(g), o = this.offs.get(g); if (time === undefined) { this.plans.delete(g); this.offs.delete(g); return } for (const e of this.list(g)) { const t = ((time - e.open) % 3600 + 5400) % 3600 - 1800; if (t > e.long + 700 || t < -1500) { m?.delete(e.key); o?.delete(e.key) } } }
  /** The plans of g with anybody about at second `time` of the hour, and what that is on their clock; `todo` gets the number of one that is not made yet. */
  now(g: Edge, time: number, seen: (p: Plan, t: number) => void, todo: (i: number) => void) {
    const l = this.list(g), m = this.plans.get(g); for (let i = 0; i < l.length; i++) { const e = l[i], t = ((time - e.open) % 3600 + 5400) % 3600 - 1800; if (t > e.long + 100 + g.tail || t < -this.before(g, l, i) - g.tail) continue; const p = m?.get(e.key); if (p) seen(p, t); else todo(i) }
  }
}
