import { signal } from '../../../core/pace'
import { BITS, DOORS, FRESH, LEFT, LOOK, MORE, MOVE, PARKED, PITCH, RIGHT, SLOTS, SPEED, STEP, WHAT, X, Y, YAW, Z } from '../state'
import { KINDS } from '../vehicles/kinds'
import { Faults, Near, type Check, type Frame } from './run'
interface Bar { x: number; y: number; z: number; dx: number; dz: number; half: number; sig: number[]; end: number; /** crossings in this green: time of the last, how many in a row without a gap */ last: number; row: number }
interface Stop { x: number; z: number; dx: number; dz: number; routes: string[] }
const CELL = 8, cell = (x: number, z: number) => Math.floor(x / CELL) * 65536 + Math.floor(z / CELL)
/** Vehicles, judged only by what the page is given and by the tiles' own lanes, signals and stops. */
export class CheckTraffic implements Check {
  f = new Faults('overlaps', 'red lights run', 'wrong way', 'off lane', 'jumps', 'sideways slides', 'over 6 m/s2', 'people hit', 'user hit', 'jams over 3 min', 'bus stops skipped', 'buses off their route', 'buses gave up their line', 'wrong kind of bus', 'on a closed crossing', 'came up in view', 'vanished in view', 'steps in height')
  private near = new Near(); private n = 0; private version = -1; private segs = new Map<number, number[]>(); private S: number[] = []; /** signs of the buses that run along each piece of lane, and what each sign should be driven by */ private runs: (Set<string> | undefined)[] = []; private fleet = new Map<string, string>(); private strayed = new Set<number>(); private bars = new Map<number, Bar[]>(); private stops: Stop[] = []
  private pairs = new Set<number>(); private still = new Float64Array(SLOTS); private at = new Float64Array(SLOTS * 2); private halted = new Float64Array(SLOTS).fill(-99); private quiet = new Float64Array(SLOTS).fill(-99); private alive = new Uint8Array(SLOTS)
  private turning: { slot: number; t: number; yaw: number; halted: number; x: number; z: number; kind: number }[] = []; private waits = new Map<string, { slow: number; from: number; t: number; x: number; z: number }>()
  private gaps: number[] = []; private sum = { v: 0, n: 0, far: 0, fast: 0, bike: 0, bikes: 0, bus: 0, buses: 0, stopped: 0 }; private hard = [0, 0, 0, 0]; private stopsMade = 0; private crossed = 0; private kinds = new Map<string, number>(); private longest = 0
  /** For whom a standing vehicle waits and why, that one in turn, and so on. The only place that asks the simulation itself: it explains a jam, it does not find it. */
  private chain(f: Frame, i: number) {
    const S = (f.parts[0] as unknown as { sim?: { by: Int32Array; why: Uint8Array; halt: Float32Array; still: Float32Array; full: boolean[]; fx: Float32Array; fz: Float32Array } }).sim; let out = ''; const seen = new Set<number>()
    for (let o = i; S && o >= 0 && seen.size < 9; o = S.by[o]) { out += `${seen.size ? ' <- ' + o : ':'} ${['free', 'light', 'sign', 'yields', 'box', 'people', 'narrow', 'halt'][S.why[o]]}${S.full[o] ? ' full' : ''} ${S.halt[o] < 999 ? S.halt[o].toFixed(1) + ' m' : ''} ${S.still[o].toFixed(0)} s @${S.fx[o].toFixed(0)},${S.fz[o].toFixed(0)}`; if (seen.has(o)) break; seen.add(o) }
    return out
  }
  /** Lanes, bars and stops as the tiles have them now. */
  /** with blue lights on: over a red light; seconds out */ private called = 0; private alarm = 0; private tracks: number[] = []; private trackAt = ''
  /** Who is on the tracks although they have been closed for 12 s? The street's direction is that of the nearest lane. */
  private rails(f: Frame) {
    const q = f.w.rails, m = f.is[0], T = this.tracks; if (!q) return; if (this.trackAt !== '' + this.version) { this.trackAt = '' + this.version; T.length = 0; for (let i = 0; i < q.gate.length; i += 2) { const x = q.gate[i] / 100, z = q.gate[i + 1] / 100; let best = 5, dx = 0, dz = 0; for (const s of this.segs.get(Math.floor(x / CELL) * 65536 + Math.floor(z / CELL)) ?? []) { const S = this.S, ax = S[s], az = S[s + 1], L = Math.hypot(S[s + 2] - ax, S[s + 3] - az) || 1, ux = (S[s + 2] - ax) / L, uz = (S[s + 3] - az) / L, t = Math.max(0, Math.min(L, (x - ax) * ux + (z - az) * uz)), d = Math.hypot(ax + ux * t - x, az + uz * t - z); if (d < best) { best = d; dx = ux; dz = uz } } if (dx || dz) T.push(i / 2, x, z, dx, dz) } }
    const t = f.w.now.time % 3600; for (let i = 0; i < T.length; i += 5) { const [g, x, z, dx, dz] = T.slice(i, i + 5); for (let k = q.shut0[g]; k < q.shut0[g + 1]; k++) if (t > q.shut[k * 2] + 12 && t < q.shut[k * 2 + 1]) { this.shutFor++; this.near.each(x, z, j => { const K = KINDS[f.look[0][j * LOOK + WHAT]], a = j * MOVE, ex = m[a + X] - x, ez = m[a + Z] - z, c = Math.abs(dx * Math.sin(m[a + YAW]) + dz * Math.cos(m[a + YAW])), id = g * 1e8 + k * 1e4 + j; if (c > .7 && Math.abs(ex * dx + ez * dz) < K.L / 2 + 1 && Math.abs(ex * dz - ez * dx) < 8 && !this.pairs.has(id + 1e9)) { this.pairs.add(id + 1e9); this.f.add('on a closed crossing', f, m[a + X], m[a + Z], `${K.name} ${j} at ${m[a + SPEED].toFixed(1)} m/s`) } }) } }
  }
  private shutFor = 0; /** one place on each bus line, the nearest to the camera at the start: how many have passed, how many should have */ private marks = new Map<string, { x: number; z: number; dx: number; dz: number; n: number; due: number; d: number; hour?: number[] }>()
  private read(f: Frame) {
    this.version = f.w.roads.version; this.segs.clear(); this.S.length = this.runs.length = this.sorts.length = 0; this.tips.clear(); const old = this.bars; this.bars = new Map(); this.stops.length = 0
    for (const t of f.w.roads.tiles) if (t) {
      const g = (k: string) => t.t[k]?.data ?? [], first = g('first'), xz = g('xz'), kind = g('kind'), end = g('end'), sig = g('sig'), width = g('width'), px = (i: number) => t.x + xz[i * 2] / 20, pz = (i: number) => t.z + xz[i * 2 + 1] / 20
      const routes = (t.note?.routes ?? []) as { ref: string; to: string; trolley: boolean; long: boolean; hour?: number[] }[], rows = g('bus'), runs: Set<string>[] = []; for (const r of routes) this.fleet.set(`${r.ref} ${r.to}`, `${r.long ? 'long ' : ''}${r.trolley ? 'trolley' : 'bus'}`); for (let q = 0; q + 2 < rows.length; q += 3) { const r = routes[rows[q + 1]]; if (r) (runs[rows[q]] ??= new Set()).add(`${r.ref} ${r.to}`) }
      const tips = new Map<string, number[]>() /* where the lines begin and end in this tile: a mark there would count nothing */, fed = new Set<string>(); for (let q = 0; q + 2 < rows.length; q += 3) fed.add(rows[q + 2] + ' ' + rows[q + 1])
      for (let q = 0; q + 2 < rows.length; q += 3) { const r = routes[rows[q + 1]], l = rows[q]; if (!r) continue; const k = `${r.ref} ${r.to}`, at = (i: number) => { let a = tips.get(k); if (!a) tips.set(k, a = []); a.push(px(i), pz(i)) }; if (rows[q + 2] < 0 || rows[q + 2] >= kind.length) at(first[l + 1] - 1); if (!fed.has(l + ' ' + rows[q + 1])) at(first[l]) }
      for (const [k, a] of tips) this.tips.set(k, [...this.tips.get(k) ?? [], ...a])
      const tip = (k: string, x: number, z: number) => { const a = tips.get(k); if (a) for (let i = 0; i < a.length; i += 2) if (Math.hypot(a[i] - x, a[i + 1] - z) < 100) return 1000; return 0 }
      for (let l = 0; l < kind.length; l++) {
        if (kind[l] !== 1 && runs[l] && this.n < 5) for (let i = first[l]; i < first[l + 1] - 1; i++) { const e = f.w.now.eye, x = (px(i) + px(i + 1)) / 2, z = (pz(i) + pz(i + 1)) / 2, d = Math.hypot(x - e[0], z - e[2]), u = Math.hypot(px(i + 1) - px(i), pz(i + 1) - pz(i)); if (d < 500 && u > .5) for (const k of runs[l]) if (d + tip(k, x, z) < (this.marks.get(k)?.d ?? 1e9)) this.marks.set(k, { hour: routes.find(r => `${r.ref} ${r.to}` === k)?.hour, x, z, dx: (px(i + 1) - px(i)) / u, dz: (pz(i + 1) - pz(i)) / u, n: 0, due: 0, d: d + tip(k, x, z) }) }
        for (let i = first[l]; i < first[l + 1] - 1; i++) { const ax = px(i), az = pz(i), bx = px(i + 1), bz = pz(i + 1), id = this.S.length; this.S.push(ax, az, bx, bz); this.runs.push(runs[l]); this.sorts.push(kind[l]); for (let cx = Math.floor((Math.min(ax, bx) - 5) / CELL); cx <= Math.floor((Math.max(ax, bx) + 5) / CELL); cx++) for (let cz = Math.floor((Math.min(az, bz) - 5) / CELL); cz <= Math.floor((Math.max(az, bz) + 5) / CELL); cz++) { const k = cx * 65536 + cz; let s = this.segs.get(k); if (!s) this.segs.set(k, s = []); s.push(id) } }
        if (end[l] === 1 || end[l] === 7 && sig[l * 3 + 2] > 1) { const i = first[l + 1] - 1, x = px(i), z = pz(i), u = Math.hypot(x - px(i - 1), z - pz(i - 1)) || 1, k = cell(x, z), was = old.get(k)?.find(b => b.x === x && b.z === z), b: Bar = was ?? { x, y: g('y')[i] / 40 - 50, z, dx: (x - px(i - 1)) / u, dz: (z - pz(i - 1)) / u, half: Math.min(width[l] / 20, 1.8), sig: [sig[l * 3], sig[l * 3 + 1], sig[l * 3 + 2]], end: end[l], last: -99, row: 0 }; let s = this.bars.get(k); if (!s) this.bars.set(k, s = []); s.push(b) }
      }
      const stop = g('stop'), wide = t.t.stop?.wide ?? 5, for0 = g('stop_for0'), who = g('stop_for'), names = (t.note?.routes ?? []) as { ref: string; to: string }[]
      for (let s = 0; s * wide < stop.length; s++) { let left = stop[s * wide + 1] / 10, i = first[stop[s * wide]]; const e = first[stop[s * wide] + 1] - 1; for (; i < e - 1; i++) { const d = Math.hypot(px(i + 1) - px(i), pz(i + 1) - pz(i)); if (left <= d) break; left -= d }
        const u = Math.hypot(px(i + 1) - px(i), pz(i + 1) - pz(i)) || 1, dx = (px(i + 1) - px(i)) / u, dz = (pz(i + 1) - pz(i)) / u; this.stops.push({ x: px(i) + dx * left, z: pz(i) + dz * left, dx, dz, routes: for0.length ? [...who.slice(for0[s], for0[s + 1])].map(r => `${names[r]?.ref} ${names[r]?.to}`) : [] }) }
    }
  }
  private inView(f: Frame, x: number, z: number) { const { eye, gaze } = f.w.now, dx = x - eye[0], dz = z - eye[2], d = Math.hypot(dx, dz, eye[1] - 30); return d < 250 && (dx * gaze[0] + dz * gaze[2]) > .6 * Math.hypot(dx, dz) * Math.hypot(gaze[0], gaze[2]) }
  step(f: Frame) {
    if (this.version !== f.w.roads.version) this.read(f)
    const m = f.is[0], o = f.was[0], look = f.look[0], F = this.f, first = this.n++ === 0, tail = (k: number) => KINDS[k].name.endsWith('tail') || KINDS[k].name === 'trailer'
    for (let i = 0; i < SLOTS; i++) {
      const what = look[i * LOOK + WHAT], a = i * MOVE, x = m[a + X], z = m[a + Z]; if (what < 0) { if (this.alive[i] && f.t > 5 && this.inView(f, o[a + X], o[a + Z])) F.add('vanished in view', f, o[a + X], o[a + Z], `slot ${i}`); this.alive[i] = 0; continue }
      const K = KINDS[what], yaw = m[a + YAW], dx = -Math.sin(yaw), dz = -Math.cos(yaw), v = m[a + SPEED], bits = m[a + BITS], fresh = bits & FRESH || !this.alive[i], bike = K.on === 8, bus = K.on === 4
      if (first || !this.alive[i]) this.kinds.set(K.name, (this.kinds.get(K.name) ?? 0) + 1)
      if (fresh) { if (this.alive[i] && f.t > 5 && this.inView(f, o[a + X], o[a + Z])) F.add('vanished in view', f, o[a + X], o[a + Z], `slot ${i}`); if (f.t > 5 && this.inView(f, x, z)) F.add('came up in view', f, x, z, `${K.name} slot ${i}`); this.alive[i] = 1; this.still[i] = f.t; this.at[i * 2] = x; this.at[i * 2 + 1] = z; this.halted[i] = -99; continue }
      const px = o[a + X], pz = o[a + Z], ds = Math.hypot(x - px, z - pz), was = o[a + SPEED]
      if (ds > Math.max(v, was) * STEP + .6) F.add('jumps', f, x, z, `${K.name} slot ${i} ${ds.toFixed(2)} m at ${v.toFixed(1)} m/s`)
      if (Math.abs(m[a + Y] - o[a + Y]) > .12 + ds * .2 || Math.abs(m[a + PITCH] - o[a + PITCH]) > .06) F.add('steps in height', f, x, z, `${K.name} slot ${i} ${(m[a + Y] - o[a + Y]).toFixed(2)} m, pitch ${(m[a + PITCH] - o[a + PITCH]).toFixed(3)}`)
      const odx = -Math.sin(o[a + YAW]), odz = -Math.cos(o[a + YAW]), rx = x - dx * K.rear - px + odx * K.rear, rz = z - dz * K.rear - pz + odz * K.rear, along = rx * dx + rz * dz, side = Math.abs(rx * dz - rz * dx)
      if (side > .03 + .12 * Math.abs(along)) F.add('sideways slides', f, x, z, `${K.name} slot ${i} ${side.toFixed(2)} m aside, ${along.toFixed(2)} on`)
      const acc = (v - was) / STEP; if (Math.abs(acc) > 6 && f.t - this.quiet[i] > 2) { this.quiet[i] = f.t; F.add('over 6 m/s2', f, x, z, `${K.name} slot ${i} ${acc.toFixed(1)}`) }
      const ab = Math.abs(acc); this.hard[ab < 1.5 ? 0 : ab < 3 ? 1 : ab < 4.5 ? 2 : 3]++
      if (v < .3) this.halted[i] = f.t
      if (Math.hypot(x - this.at[i * 2], z - this.at[i * 2 + 1]) > 1.5) { this.still[i] = f.t; this.at[i * 2] = x; this.at[i * 2 + 1] = z } else { const parked = (bits & (LEFT | RIGHT)) === (LEFT | RIGHT) || bits & (DOORS | PARKED); const s = f.t - this.still[i]; if (!parked) this.longest = Math.max(this.longest, s); if (!parked && s > 180) { F.add('jams over 3 min', f, x, z, `${K.name} slot ${i}${this.chain(f, i)}`); this.still[i] = f.t } }
      if (bus && !tail(what)) { const g = this.marks.get(f.signs[look[i * LOOK + MORE]] ?? ''); if (g) { const h = K.L / 2, a1 = (x + dx * h - g.x) * g.dx + (z + dz * h - g.z) * g.dz, a0 = (px + odx * h - g.x) * g.dx + (pz + odz * h - g.z) * g.dz; if (a0 <= 0 && a1 > 0 && Math.abs((x - g.x) * g.dz - (z - g.z) * g.dx) < 5) g.n++ } }
      if (tail(what)) continue; if (bits & DOORS && !bus) this.alarm++
      if (bike) { this.sum.bike += v; this.sum.bikes++ } else if (bus) { this.sum.bus += v; this.sum.buses++ } else { this.sum.v += v; this.sum.n++; if (v < .3) this.sum.stopped++; else { this.sum.far++; this.sum.fast += v } }
      // over a stop bar?
      const fx = x + dx * K.L / 2, fz = z + dz * K.L / 2, ox = px + odx * K.L / 2, oz = pz + odz * K.L / 2
      for (let cx = -CELL; cx <= CELL; cx += CELL) for (let cz = -CELL; cz <= CELL; cz += CELL) { const l = this.bars.get(cell(fx + cx, fz + cz)); if (l) for (const b of l) {
        const s1 = (fx - b.x) * b.dx + (fz - b.z) * b.dz, s0 = (ox - b.x) * b.dx + (oz - b.z) * b.dz; if (s0 > 0 || s1 <= 0 || Math.abs(m[a + Y] - b.y) > 2.5 || dx * b.dx + dz * b.dz < .8) continue
        const off = Math.abs((fx - b.x) * b.dz - (fz - b.z) * b.dx); if (off > b.half) continue
        const s = signal(f.w.now.time, b.sig[0], b.sig[1], b.sig[2]); this.crossed++
        if (s.light === 'red' && bits & DOORS && !bus) this.called++ // blue lights
        else if (s.light === 'red') this.turning.push({ slot: i, t: f.t, yaw, halted: f.t - this.halted[i], x, z, kind: what })
        else if (!bike) { const gap = f.t - b.last; b.row = gap < 4 ? b.row + 1 : 1; b.last = f.t; if (b.row >= 4) this.gaps.push(gap) }
      } }
    }
    if (this.turning.length) this.turning = this.turning.filter(q => { const turn = Math.atan2(Math.sin(m[q.slot * MOVE + YAW] - q.yaw), Math.cos(m[q.slot * MOVE + YAW] - q.yaw)), right = turn < -.35; if (!this.alive[q.slot]) return false; if (!right && (Math.hypot(m[q.slot * MOVE + X] - q.x, m[q.slot * MOVE + Z] - q.z) < 9 || this.within(m, q.slot, KINDS[q.kind].front))) return true; if (KINDS[q.kind].on === 8 && this.halted[q.slot] > q.t && right) return false /* waits ahead of the cars */; if (!right || q.halted > 6 && q.t > 10) F.add('red lights run', f, q.x, q.z, `${KINDS[q.kind].name} slot ${q.slot}, ${right ? 'no stop before turning right' : 'not a right turn'}`); return false })
    if (this.n % 5 === 0) this.lanes(f); if (this.n % 10 === 0) this.buses(f)
    if (this.n % 2 === 0) this.boxes(f)
    this.busStops(f)
  }
  /** Is it still in the junction: is the nearest lane in its direction one of the ways across? */
  private within(m: Float32Array, i: number, front: number) {
    const a = i * MOVE, S = this.S, dx = -Math.sin(m[a + YAW]), dz = -Math.cos(m[a + YAW]), x = m[a + X] + dx * front, z = m[a + Z] + dz * front; let near = 4, way = false
    for (const s of this.segs.get(cell(x, z)) ?? []) { const ax = S[s], az = S[s + 1], ux = S[s + 2] - ax, uz = S[s + 3] - az, uu = ux * ux + uz * uz || 1, t = Math.max(0, Math.min(1, ((x - ax) * ux + (z - az) * uz) / uu)), d = Math.hypot(ax + ux * t - x, az + uz * t - z); if (d < near && (ux * dx + uz * dz) / Math.sqrt(uu) > .5) { near = d; way = this.sorts[s / 4] === 1 } }
    return way
  }
  /** Is there a lane where it drives, in its direction? */
  private lanes(f: Frame) {
    const m = f.is[0], look = f.look[0], S = this.S
    for (let i = 0; i < SLOTS; i++) {
      const what = look[i * LOOK + WHAT]; if (what < 0 || KINDS[what].name.endsWith('tail') || KINDS[what].name === 'trailer') continue
      const a = i * MOVE, K = KINDS[what], dx = -Math.sin(m[a + YAW]), dz = -Math.cos(m[a + YAW]), x = m[a + X] + dx * K.front, z = m[a + Z] + dz * K.front; let same = 99, other = 99, across = 99
      for (const s of this.segs.get(cell(x, z)) ?? []) { const ax = S[s], az = S[s + 1], ux = S[s + 2] - ax, uz = S[s + 3] - az, u = ux * ux + uz * uz, t = Math.max(0, Math.min(1, ((x - ax) * ux + (z - az) * uz) / (u || 1))), d = Math.hypot(ax + ux * t - x, az + uz * t - z), c = (ux * dx + uz * dz) / Math.sqrt(u || 1); if (c > .5) same = Math.min(same, d); else if (c < -.5) other = Math.min(other, d); else across = Math.min(across, d) }
      if (same > (K.on === 4 ? 4.4 : 2.4) && across > 1.5 /* in a tight turn */) this.f.add(other < 1.5 ? 'wrong way' : 'off lane', f, x, z, `${K.name} slot ${i} ${same.toFixed(1)} m`)
    }
  }
  /** people hit, by where and how */ private hits = new Map<string, number>()
  private how(f: Frame, x: number, z: number, j: number) {
    let best = 9, row = -1, T: Record<string, ArrayLike<number>> = {}; for (const t of f.w.walks.tiles) if (t && Math.abs(x - t.x) < 1600 && Math.abs(z - t.z) < 1600) { const g = (k: string) => t.t[k]?.data ?? [], first = g('first'), xz = g('xz'), K = g('kind'), px = x - t.x, pz = z - t.z; for (let r = 0; r < K.length; r++) for (let i = first[r]; i < first[r + 1] - 1; i++) { const ax = xz[i * 2] / 20, az = xz[i * 2 + 1] / 20; if (Math.abs(ax - px) > 200 || Math.abs(az - pz) > 200) continue; const ux = xz[i * 2 + 2] / 20 - ax, uz = xz[i * 2 + 3] / 20 - az, s = Math.max(0, Math.min(1, ((px - ax) * ux + (pz - az) * uz) / (ux * ux + uz * uz || 1))), d = Math.hypot(ax + ux * s - px, az + uz * s - pz) - (K[r] === 3 ? 1.2 : 0); if (d < best) { best = d; row = r; T = { kind: K, road: g('road') } } } }
    if (row >= 0 && T.kind[row] !== 3) { if (T.road[row]) return 'back lane or shared street'; for (const s of this.segs.get(cell(x, z)) ?? []) if (this.sorts[s / 4] !== 5) { const S = this.S, ux = S[s + 2] - S[s], uz = S[s + 3] - S[s + 1], t = Math.max(0, Math.min(1, ((x - S[s]) * ux + (z - S[s + 1]) * uz) / (ux * ux + uz * uz || 1))); if (Math.hypot(S[s] + ux * t - x, S[s + 1] + uz * t - z) < 1.3) return 'walkway on the carriageway' } }
    const m = f.is[0], o = f.was[0], a = j * MOVE, K = KINDS[f.look[0][j * LOOK + WHAT]], v = m[a + SPEED], turn = Math.abs(Math.sin(m[a + YAW] - o[a + YAW])) / Math.max(v * STEP, .02); return K.on === 8 ? 'bicycle' : v < .3 ? 'walked into a standing car' : turn > .025 ? 'turning car' : 'other'
  }
  private boxes(f: Frame) {
    const m = f.is[0], look = f.look[0]; this.near.fill(m, look)
    for (let i = 0; i < SLOTS; i++) { const wi = look[i * LOOK + WHAT]; if (wi < 0) continue; this.near.each(m[i * MOVE + X], m[i * MOVE + Z], j => {
      if (j <= i || Math.abs(m[i * MOVE + Y] - m[j * MOVE + Y]) > 2.5 || this.pairs.has(i * SLOTS + j)) return
      const wj = look[j * LOOK + WHAT], A = KINDS[wi], B = KINDS[wj]; if (A.tail === wj && look[j * LOOK + MORE] === i || B.tail === wi && look[i * LOOK + MORE] === j) return
      if (hit(m, i * MOVE, A.L / 2 - .05, A.W / 2 - .05, m, j * MOVE, B.L / 2 - .05, B.W / 2 - .05)) { this.pairs.add(i * SLOTS + j); this.f.add('overlaps', f, m[i * MOVE + X], m[i * MOVE + Z], `${A.name} ${i}, ${B.name} ${j}`) }
    }) }
    const q = f.is[1], who = f.look[1]; for (let i = 0; i < SLOTS; i++) if (who[i * LOOK + WHAT] >= 0) this.near.each(q[i * MOVE + X], q[i * MOVE + Z], j => { const K = KINDS[look[j * LOOK + WHAT]]; if (Math.abs(q[i * MOVE + Y] - m[j * MOVE + Y]) < 2 && hit(q, i * MOVE, .1, .1, m, j * MOVE, K.L / 2, K.W / 2) && !this.pairs.has(-i * SLOTS - j) && !(m[j * MOVE + BITS] & DOORS && K.on === 4 /* getting on or off */) && ![...f.w.bus.values()].some(b => Math.hypot(b.x - q[i * MOVE + X], b.z - q[i * MOVE + Z]) < 2)) { this.pairs.add(-i * SLOTS - j); const how = this.how(f, q[i * MOVE + X], q[i * MOVE + Z], j); this.hits.set(how, (this.hits.get(how) ?? 0) + 1); this.f.add('people hit', f, q[i * MOVE + X], q[i * MOVE + Z], `person ${i} by ${K.name} ${j} at ${m[j * MOVE + SPEED].toFixed(1)} m/s: ${how}`) } })
    this.rails(f); for (const [, g] of this.marks) g.due += 2 * STEP / 3600 * (g.hour?.[Math.floor(f.w.now.hour) % 24] ?? 0)
    if (f.w.now.foot) { const e = f.w.now.eye, u = new Float32Array(MOVE); u[0] = e[0]; u[2] = e[2]; this.near.each(e[0], e[2], j => { const K = KINDS[look[j * LOOK + WHAT]]; if (Math.abs(e[1] - 1.7 - m[j * MOVE + Y]) < 2 && m[j * MOVE + SPEED] > .3 && hit(u, 0, .2, .2, m, j * MOVE, K.L / 2, K.W / 2)) this.f.add('user hit', f, e[0], e[2], `by ${K.name} ${j}`) }) }
  }
  /** where each line begins and ends in the loaded tiles */ private tips = new Map<string, number[]>(); /** kind of the lane of each segment */ private sorts: number[] = []; /** what each bus had on its sign */ private had = new Map<number, [string, number]>()
  /** Does every bus drive where its sign says it goes, and is it the right kind? */
  private buses(f: Frame) {
    const m = f.is[0], look = f.look[0]; for (let i = 0; i < SLOTS; i++) {
      const what = look[i * LOOK + WHAT]; if (what < 0 || KINDS[what].on !== 4 || KINDS[what].name.endsWith('tail')) { this.strayed.delete(i); continue } if (this.strayed.has(i)) continue
      const a = i * MOVE, x = m[a + X], z = m[a + Z], dx = -Math.sin(m[a + YAW]), dz = -Math.cos(m[a + YAW]), sign = f.signs[look[i * LOOK + MORE]], want = this.fleet.get(sign); if (want && want !== KINDS[what].name) { this.f.add('wrong kind of bus', f, x, z, `${sign}: ${KINDS[what].name}, should be ${want}`); this.strayed.add(i) }
      const seed = look[i * LOOK + 1], had = this.had.get(i); if (sign && sign !== 'Not in service') this.had.set(i, [sign, seed]); else if (had) { this.had.delete(i); if (had[1] === seed) { const a = this.tips.get(had[0]) ?? []; let end = false; for (let q = 0; q < a.length && !end; q += 2) end = Math.hypot(a[q] - x, a[q + 1] - z) < 120; if (!end) this.f.add('buses gave up their line', f, x, z, `${had[0]} slot ${i}`) } }
      let on = false; for (let p = -8; p <= 8 && !on; p += 8) for (let q = -8; q <= 8 && !on; q += 8) for (const s of this.segs.get(cell(x + p, z + q)) ?? []) if (this.runs[s / 4]?.has(sign)) { const S = this.S, ux = S[s + 2] - S[s], uz = S[s + 3] - S[s + 1]; if ((ux * dx + uz * dz) / (Math.hypot(ux, uz) || 1) > .3) { on = true; break } }
      if (!on && sign && sign !== 'Not in service') { this.f.add('buses off their route', f, x, z, `${sign} slot ${i}`); this.strayed.add(i) }
    }
  }
  private busStops(f: Frame) {
    const m = f.is[0], look = f.look[0]
    for (let i = 0; i < SLOTS; i++) { const what = look[i * LOOK + WHAT]; if (what < 0 || KINDS[what].on !== 4 || KINDS[what].name.endsWith('tail')) continue
      const x = m[i * MOVE + X], z = m[i * MOVE + Z], v = m[i * MOVE + SPEED], sign = f.signs[look[i * LOOK + MORE]], dx = -Math.sin(m[i * MOVE + YAW]), dz = -Math.cos(m[i * MOVE + YAW])
      for (let s = 0; s < this.stops.length; s++) { const q = this.stops[s], along = (x - q.x) * q.dx + (z - q.z) * q.dz, off = Math.abs((x - q.x) * q.dz - (z - q.z) * q.dx), k = `${i} ${s}`, w = this.waits.get(k)
        if (off > 7 || Math.abs(along) > 60 || dx * q.dx + dz * q.dz < .7 || !q.routes.includes(sign)) { if (w && f.t - w.t > 2) this.waits.delete(k); continue }
        if (!w) { if (along < -15) this.waits.set(k, { slow: 99, from: along, t: f.t, x, z }); continue }
        w.t = f.t; if (along > -20 && along < 12 && m[i * MOVE + BITS] & DOORS) w.slow = Math.min(w.slow, v)
        if (along > 25) { this.waits.delete(k); if (w.slow > .1) this.f.add('bus stops skipped', f, q.x, q.z, `${sign} slot ${i}`); else this.stopsMade++ } }
    }
  }
  report() {
    const s = this.sum, all = this.hard.reduce((a, b) => a + b, 1), g = this.gaps.sort((a, b) => a - b), mean = g.reduce((a, b) => a + b, 0) / (g.length || 1), kmh = (a: number, b: number) => (a / (b || 1) * 3.6).toFixed(1)
    return { ...this.f.n, 'people hit, of these': [...this.hits].sort((a, b) => b[1] - a[1]).map(([k, n]) => `${k} ${n}`).join(', '), 'mean km/h': `${kmh(s.v, s.n)} cars (${kmh(s.fast, s.far)} while moving, ${(100 * s.stopped / (s.n || 1)).toFixed(0)} % standing), ${kmh(s.bus, s.buses)} buses, ${kmh(s.bike, s.bikes)} bicycles`, 'per lane and hour of green': g.length ? `${(3600 / mean).toFixed(0)} from ${g.length} gaps, median ${(3600 / g[g.length >> 1]).toFixed(0)}` : 'no queues', 'bars crossed': this.crossed, 'bus stops served': this.stopsMade, 'buses seen (timetable)': this.marks.size ? `${[...this.marks.values()].reduce((a, g) => a + g.n, 0)} (${[...this.marks.values()].reduce((a, g) => a + g.due, 0).toFixed(1)}): ${[...this.marks].filter(([, g]) => g.n || g.due > .5).map(([k, g]) => `${k} ${g.n} (${g.due.toFixed(1)})`).join(', ')}` : '', 'crossings closed, s': Math.round(this.shutFor * STEP), 'blue lights, s': `${Math.round(this.alarm * STEP)}, ${this.called} red lights passed`, 'longest wait, s': Math.round(this.longest),
      'm/s2 under 1.5, 3, 4.5, over': this.hard.map(h => (100 * h / all).toFixed(2) + ' %').join(', '), kinds: [...this.kinds].sort((a, b) => b[1] - a[1]).map(([k, n]) => `${k} ${n}`).join(', '), where: this.f.where.join('\n') }
  }
}
/** Do two boxes on the ground overlap? Half lengths and half widths. */
export function hit(m: Float32Array, a: number, al: number, aw: number, q: Float32Array, b: number, bl: number, bw: number) {
  const x = q[b + X] - m[a + X], z = q[b + Z] - m[a + Z], ux = -Math.sin(m[a + YAW]), uz = -Math.cos(m[a + YAW]), vx = -Math.sin(q[b + YAW]), vz = -Math.cos(q[b + YAW]), c = Math.abs(ux * vx + uz * vz), s = Math.abs(ux * vz - uz * vx)
  return Math.abs(x * ux + z * uz) < al + bl * c + bw * s && Math.abs(x * uz - z * ux) < aw + bl * s + bw * c && Math.abs(x * vx + z * vz) < bl + al * c + aw * s && Math.abs(x * vz - z * vx) < bw + al * s + aw * c
}
