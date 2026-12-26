import { busy } from '../../../core/pace'
import type { Column, Table } from '../table'
/** The timetable of pipeline/life/rides.py: where everything on a fixed course is, from the time alone. How the file is laid out stands there. */
export interface Note { kinds: [name: string, long: number, wide: number][]; busy: string[]; /** share of a line's trains or sailings in each hour, from TransLink's timetable */ hours?: Record<string, number[]>; /** what stands on the fronts */ signs?: string[]; level: number; runs: string[] }
export interface Course { x: Float64Array; y: Float64Array; z: Float64Array; /** metres along it */ d: Float64Array; end: number; /** a ring: its end is its beginning */ ring: boolean; tilt?: Int8Array; dark: number[] }
interface Leg { course: Course; face: 1 | -1; /** row of note.signs + 1, 0 = none */ sign: number; t: Float64Array; s: Float64Array; v: Float64Array; /** it comes from, or goes, beyond the ends of the course */ open: [boolean, boolean] }
export interface Trip { T: number; every: number; legs: Leg[]; /** opens at, shuts at, side */ doors: [number, number, number][] }
export interface Body { kind: number; long: number; wide: number; /** metres before the middle */ off: number }
export interface Run { name: string; trip: Trip; start: number; gang: Body[]; /** half the length of it all */ half: number; paint: number; rank: number; rhythm: string }
export interface Spot { x: number; y: number; z: number; pitch: number; bank: number }
/** Share of the busiest hour: by TransLink's timetable for its lines; aircraft follow the light. */
let HOURS: Record<string, number[]> = {}; const FLIGHTS = [.3, .15, .08, .08, .15, .4, .85, 1, 1, 1, .95, .95, 1, 1, 1, 1, 1, 1, .95, .8, .7, .6, .5, .4]
export const share_ = (what: string, hour: number) => {
  const h = Math.floor(hour) % 24; return what === 'always' ? 2 : what === 'flights' ? FLIGHTS[h] : HOURS[what]?.[h] ?? (what === 'bus' || what === 'leisure' ? busy(what, hour) : 1)
}
export function timetable(f: Table, note: Note) {
  HOURS = note.hours ?? {}; const sign = f.sign?.data // both may be missing in an older file
  if (!f.up) return [] // an older file: nothing runs until the new one is there
  const a = (k: string) => f[k].data as Column, rise = a('rise'), high = a('up'), far = a('from'), c0 = a('course0'), at = a('at'), to = a('to'), fly = a('fly'), tilt = a('tilt') as Int8Array, k0 = a('knot0'), kt = a('kt'), ks = a('ks'), kv = a('kv'), dark0 = a('dark0'), dark = a('dark'), courses: Course[] = []
  for (let c = 0, up = 0, u = 0; c < fly.length; c++) {
    const air = fly[c] === 1, rail = fly[c] === 2 // a boat stays at its height
    const from = c0[c], n = c0[c + 1] - from, x = new Float64Array(n), y = new Float64Array(n), z = new Float64Array(n), d = new Float64Array(n); let X = at[c * 3], Y = at[c * 3 + 1], Z = at[c * 3 + 2], s = 0
    for (let i = 0; i < n; i++) { const o = (from + i) * 2, p = to[o], q = air ? rise[up + i] : rail ? high[u++] : 0, r = to[o + 1]; X += p; Y += q; Z += r; s += air ? Math.sqrt(p * p + q * q + r * r) : Math.hypot(p, r); x[i] = X / 100; y[i] = Y / 100; z[i] = Z / 100; d[i] = s / 100 }
    const one: Course = { x, y, z, d, end: d[n - 1], ring: !air && Math.hypot(x[0] - x[n - 1], z[0] - z[n - 1]) < .5, dark: Array.from(dark.subarray(dark0[c] * 2, dark0[c + 1] * 2), v => v / 10) }
    if (air) { one.tilt = tilt.subarray(up * 2, (up + n) * 2); up += n } courses.push(one)
  }
  const l0 = a('leg0'), leg = a('leg'), legs: Leg[] = []; for (let l = 0; l < leg.length / 2; l++) {
    const i = k0[l], j = k0[l + 1], cut = (q: Column, u: number) => Float64Array.from(q.subarray(i, j), v => v / u), course = courses[leg[l * 2]], s = cut(ks, 10); for (let k = 0, S = far[l] / 10; k < s.length; k++) s[k] = S += s[k]
    legs.push({ course, face: leg[l * 2 + 1] as 1 | -1, sign: sign?.[l] ?? 0, t: cut(kt, 10), s, v: cut(kv, 100), open: [Math.min(s[0], s[s.length - 1]) < -1, Math.max(s[0], s[s.length - 1]) > course.end + 1] })
  }
  const time = a('trip'), d0 = a('door0'), door = a('door'), trips: Trip[] = []; for (let t = 0; t < time.length / 2; t++) { const doors: Trip['doors'] = []; for (let i = d0[t]; i < d0[t + 1]; i++) doors.push([door[i * 3] / 100, door[i * 3 + 1] / 100, door[i * 3 + 2]]); trips.push({ T: time[t * 2] / 100, every: time[t * 2 + 1], legs: legs.slice(l0[t], l0[t + 1]), doors }) }
  const g0 = a('gang0'), gang = a('gang'), gangs: Body[][] = []; for (let g = 0; g < g0.length - 1; g++) { const l: Body[] = []; for (let i = g0[g]; i < g0[g + 1]; i++) { const [, long, wide] = note.kinds[gang[i * 2]]; l.push({ kind: gang[i * 2], long, wide, off: gang[i * 2 + 1] / 10 }) } gangs.push(l) }
  const r = a('run'), runs: Run[] = []; for (let i = 0; i < r.length / 6; i++) { const o = i * 6, l = gangs[r[o + 2]]; runs.push({ name: note.runs[i], trip: trips[r[o]], start: r[o + 1], gang: l, half: Math.max(...l.map(b => Math.abs(b.off) + b.long / 2)), paint: r[o + 3], rank: r[o + 4] / 255, rhythm: note.busy[r[o + 5]] }) }
  return runs
}
/** Where a run is `t` seconds after it set off: leg, metres along its course, speed (m/s along the course, may be negative). */
export const now = { leg: undefined as unknown as Leg, s: 0, v: 0 }
export function when(trip: Trip, t: number) {
  let l = 0; while (l < trip.legs.length - 1 && t >= trip.legs[l + 1].t[0]) l++
  const leg = trip.legs[l], T = leg.t; let i = 0, j = T.length - 1; while (j - i > 1) { const m = i + j >> 1; if (T[m] <= t) i = m; else j = m }
  const h = T[j] - T[i], u = h > 0 ? Math.min(Math.max((t - T[i]) / h, 0), 1) : 1, u2 = u * u, u3 = u2 * u, a = leg.s[i], b = leg.s[j], p = leg.v[i], q = leg.v[j]
  now.leg = leg; now.s = a * (2 * u3 - 3 * u2 + 1) + p * h * (u3 - 2 * u2 + u) + b * (3 * u2 - 2 * u3) + q * h * (u3 - u2); now.v = h > 0 ? (a - b) * 6 * (u2 - u) / h + p * (3 * u2 - 4 * u + 1) + q * (3 * u2 - 2 * u) : 0; return now
}
/** The place `s` metres along a course; straight on beyond its ends. `hint`: the stretch looked at last time -> the one it is on. */
export function place(c: Course, s: number, hint: number, o: Spot) {
  const d = c.d, n = d.length; if (c.ring) s -= Math.floor(s / c.end) * c.end
  let i = Math.min(hint, n - 2); if (s < d[i] || s > d[i + 1]) { if (s >= d[i] && i < n - 2 && s <= d[i + 2]) i++; else { let a = 0, b = n - 1; while (b - a > 1) { const m = a + b >> 1; if (d[m] <= s) a = m; else b = m } i = a } }
  const u = (s - d[i]) / Math.max(d[i + 1] - d[i], 1e-6), w = Math.min(Math.max(u, 0), 1), T = c.tilt; o.x = c.x[i] + (c.x[i + 1] - c.x[i]) * u; o.y = c.y[i] + (c.y[i + 1] - c.y[i]) * w; o.z = c.z[i] + (c.z[i + 1] - c.z[i]) * u
  if (T) { o.pitch = T[i * 2] + (T[i * 2 + 2] - T[i * 2]) * w; o.bank = T[i * 2 + 1] + (T[i * 2 + 3] - T[i * 2 + 1]) * w } return i
}
/** Is a body with its middle at s under ground? */
export const under = (c: Course, s: number) => { const d = c.dark; for (let i = 0; i < d.length; i += 2) if (s > d[i] + 14 && s < d[i + 1] - 14) return true; return false }
/** The kinds that draw.ts paints in a way of their own, by the number it knows them by. */
export const IDS = ['narrow', 'wide', 'prop', 'float', 'v_end', 'v_mid', 'iii_end', 'iii_mid', 'i_end', 'can_end', 'wce_car', 'yacht', 'eight', 'dragon', 'kayak', 'board', 'heli', 'seabus', 'bowen', 'taxi', 'aqua', 'quay', 'other']
/** Rail cars: bottom and top of the windows, metres between pillars (0 = none), half length free for windows; doors a side, metres between them, width of a leaf, their top. */
export const CARS = [[[1.5, 2.5, 0, 6.2], [3, 5.1, .72, 2.72]], [[1.5, 2.5, 0, 8.1], [3, 5.1, .72, 2.72]], [[1.5, 2.45, 2.55, 6.6], [3, 5., .7, 2.68]], [[1.5, 2.45, 2.55, 8.0], [3, 5., .7, 2.68]], [[1.45, 2.4, 1.5, 5.3], [2, 5.4, .66, 2.6]], [[1.5, 2.5, 2.7, 8.9], [2, 8.4, .72, 2.75]], [[1.55, 2.35, 1.6, 6.2], [2, 13.4, .68, 2.5]]]
/** Metres from the middle of a rail car to each of its doors. */
/** The SeaBus: its doors, half the width of one, their foot and top above the water. How many it has is invented (as in landmarks/seabus-terminal/berths.py). */
export const BOAT = { doors: [-8.5, -3, 3, 8.5], half: 1.05, foot: 2.64, top: 4.7 }
export const doorsOf = (id: number) => { const d = CARS[id - 4]?.[1]; return IDS[id] === 'seabus' ? BOAT.doors : d ? Array.from({ length: d[0] }, (_, i) => (i - (d[0] - 1) / 2) * d[1]) : [] }
