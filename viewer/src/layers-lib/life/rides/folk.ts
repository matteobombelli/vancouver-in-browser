import { type Camera, type Frustum, Sphere } from 'three'
import { day } from '../../../core/day'
import { quality } from '../../../core/quality'
import { life } from '../host'
import { type Act, type Gear } from '../people/kinds'
import { type Guest, seatGuest } from '../people/crowd'
import { now, place, share_, when, type Course, type Note, type Run, type Spot } from './course'
/** Who waits on platforms and at the SeaBus: places from pipeline/life/rides_folk.py, drawn with everybody else by the people's own code. As many as fit the trains of the hour, nobody when none runs. When a train stands at a platform near by, some walk to its doors and get in, and as many get out and take their places; otherwise they change only while nobody looks. */
const ACTS: Act[] = ['stand', 'phone', 'talk', 'listen', 'read', 'drink'], WITH: Gear[] = ['nothing', 'backpack', 'nothing', 'shoulder bag', 'backpack', 'nothing', 'shopping bags', 'headphones', 'nothing', 'backpack', 'suitcase'], NEAR = 430, STAY = 170, WALK = 1.25 // metres; seconds until somebody else stands there; m/s
/** Whether the people's code can draw a guest who walks (Guest: v, px, pz). */
const WALKS = false
type Goer = Guest & { /** m/s */ v?: number; /** where they were a state ago */ px?: number; pz?: number }
interface One { at: number; turn: number; g: Goer; go: () => void }
/** A walk: corners x, y, z; metres to each; when it began. seat: the place it ends at, -1 = in the train. */
interface Way { who: One; p: number[]; d: number[]; from: number; seat: number }
interface Stop { run: Run; t0: number; t1: number; course: Course; s: number; right: number }
const rand = (a: number, b: number) => ((Math.sin(a * 12.9898 + b * 78.233) * 43758.5453) % 1 + 1) % 1
/** doors: metres from the middle of a train to each of its doors. runs: whether a run is out now. */
export function folk(edge: ArrayLike<number>, spot: ArrayLike<number>, note: Note, runs: Run[], doors: (r: Run) => number[], out: (r: Run, t: number) => boolean) {
  const all = Array.from({ length: edge.length / 5 }, (_, i) => ({ x: edge[i * 5] / 100, y: edge[i * 5 + 1] / 100, z: edge[i * 5 + 2] / 100, from: edge[i * 5 + 3], to: i * 5 + 8 < edge.length ? edge[i * 5 + 8] : spot.length / 5, rhythm: note.busy[edge[i * 5 + 4]], stops: [] as Stop[], open: undefined as Stop | undefined })), q: Spot = { x: 0, y: 0, z: 0, pitch: 0, bank: 0 }, r: Spot = { ...q }
  const here = new Map<number, One>(), walks: Way[] = [], ball = new Sphere(), people = life().people; let next = 0, hour = -1, version = -1, last = -1
  /** Place and way of a course at s: x, y, z in q; the way to the right in (nx, nz). */
  let nx = 0, nz = 0; const at = (c: Course, s: number) => { place(c, s - .5, 0, r); place(c, s + .5, 0, q); const dx = q.x - r.x, dz = q.z - r.z, l = Math.hypot(dx, dz) || 1; nx = -dz / l; nz = dx / l; q.x = (q.x + r.x) / 2; q.y = (q.y + r.y) / 2; q.z = (q.z + r.z) / 2 }
  if (WALKS) for (const run of runs) for (const [t0, t1, side] of run.trip.doors) { const { leg, s } = when(run.trip, (t0 + t1) / 2), right = side * leg.face; at(leg.course, s); const e = all.find(e => Math.abs(e.y - q.y - .8) < 1.5 && Math.hypot(q.x + nx * right * 2 - e.x, q.z + nz * right * 2 - e.z) < 9 && (e.x - q.x) * nx * right + (e.z - q.z) * nz * right > 0); e?.stops.push({ run, t0, t1, course: leg.course, s, right }) }
  const seat = (i: number, e: typeof all[number], turn: number): One => { const o = i * 5, seed = Math.floor(rand(i, turn) * 65535), act = ACTS[spot[o + 4] & 7], g: Goer = { x: e.x + spot[o] / 100, y: e.y + spot[o + 2] / 100, z: e.z + spot[o + 1] / 100, yaw: spot[o + 3] / 100, seed, act, gear: act === 'drink' || act === 'read' ? 'nothing' : WITH[seed % WITH.length], body: seed % 23 === 0 ? 2 : seed % 11 === 0 ? 3 : seed % 2 }; return { at: i, turn, g, go: seatGuest(g) } }
  /** The way between a place and a door: straight to the edge, along it, through the door into the car. */
  const route = (st: Stop, i: number, e: typeof all[number], door: number, lane: number) => {
    const x = e.x + spot[i * 5] / 100, y = e.y + spot[i * 5 + 2] / 100, z = e.z + spot[i * 5 + 1] / 100; at(st.course, st.s); const u = (x - q.x) * nz - (z - q.z) * nx, p = [x, y, z], add = (s: number, off: number, h: number) => { at(st.course, st.s + s); p.push(q.x + nx * st.right * off, h, q.z + nz * st.right * off) }
    add(u, lane, y); add(door + Math.sign(u - door) * .35, lane, y); add(door, 1.5, y); at(st.course, st.s + door); add(door, .35, q.y + .82); return p
  }
  const lengths = (p: number[]) => { const d = [0]; for (let i = 3; i < p.length; i += 3) d.push(d[d.length - 1] + Math.hypot(p[i] - p[i - 3], p[i + 2] - p[i - 1])); return d }
  /** The doors open: who gets in, who gets out. One after the other through each door, first those who leave. */
  const stop = (e: typeof all[number], st: Stop, t: number) => {
    const D = doors(st.run), free = D.map(() => t + .6), n = here.size; if (!D.length || !n) return; at(st.course, st.s); const near = (i: number) => { const u = (e.x + spot[i * 5] / 100 - q.x) * nz - (e.z + spot[i * 5 + 1] / 100 - q.z) * nx; let k = 0; D.forEach((d, j) => { if (Math.abs(d - u) < Math.abs(D[k] - u)) k = j }); return k }
    const goers: [One, number][] = []; for (let i = e.from; i < e.to; i++) { const w = here.get(i); if (w && spot[i * 5 + 4] < 8 && rand(i, st.t0 + st.run.start) < .75 && !walks.some(v => v.who === w)) goers.push([w, near(i)]) }
    const news: Way[] = []; goers.forEach(([w], k) => { const door = (goers[(k + 1) % goers.length][1] + (k & 1)) % D.length, p = route(st, w.at, e, D[door], 2.45), d = lengths(p), back: number[] = []; for (let i = p.length - 3; i >= 0; i -= 3) back.push(p[i], p[i + 1], p[i + 2]); if (d[4] > 14) return; const one = seat(w.at, e, 1e6 + st.t0 * 7 + k); one.g.x = back[0]; one.g.y = back[1]; one.g.z = back[2]; news.push({ who: one, p: back, d: lengths(back), from: free[door], seat: w.at }); free[door] += 1.1 })
    for (const [w, door] of goers) { const p = route(st, w.at, e, D[door], 1.95), d = lengths(p), end = d[4], arrive = Math.max(free[door] + .8, t + .8 + end / WALK); if (arrive > t + (st.t1 - st.t0) - 3.6) { const k = news.findIndex(v => v.seat === w.at); if (k >= 0) { news[k].who.go(); news.splice(k, 1) } continue } free[door] = arrive + .9; here.delete(w.at); walks.push({ who: w, p, d, from: arrive - end / WALK, seat: -1 }) }
    for (const v of news) { here.set(v.seat, v.who); walks.push(v) }
  }
  const step = (t: number) => { // once for every state of the people's simulation: they go evenly from the place before to this one
    for (let k = walks.length - 1; k >= 0; k--) {
      const { who, p, d, from, seat } = walks[k], g = who.g, end = d[d.length - 1], way = (t - from) * WALK, s = Math.min(Math.max(way, 0), end); g.px = g.x; g.pz = g.z
      if (way > end + .3 || seat < 0 && way >= end) { g.v = 0; if (seat < 0) who.go(); else { g.yaw = spot[seat * 5 + 3] / 100; g.act = ACTS[spot[seat * 5 + 4] & 7]; g.x = p[p.length - 3]; g.y = p[p.length - 2]; g.z = p[p.length - 1]; g.px = g.x; g.pz = g.z } walks.splice(k, 1); continue }
      if (s <= 0) continue; let i = 0; while (i < d.length - 2 && d[i + 1] <= s) i++; const u = (s - d[i]) / Math.max(d[i + 1] - d[i], 1e-3), o = i * 3; g.x = p[o] + (p[o + 3] - p[o]) * u; g.y = p[o + 1] + (p[o + 4] - p[o + 1]) * u; g.z = p[o + 2] + (p[o + 5] - p[o + 2]) * u; g.v = WALK; g.act = 'walk'
      const yaw = Math.atan2(-(p[o + 3] - p[o]), -(p[o + 5] - p[o + 2])); let b = (yaw - g.yaw) % (2 * Math.PI); if (Math.abs(b) > Math.PI) b -= Math.sign(b) * 2 * Math.PI; g.yaw += b * .35 // turns within three steps
    }
  }
  /** A few times a second; those who walk with every state. */
  return (time: number, clock: number, camera: Camera, view: Frustum) => {
    const leapt = Math.abs((day.hour - hour + 36) % 24 - 12) > .2 || time < last - 1 && time > 5 || time > last + 2, p = camera.position; last = time
    if (WALKS) { if (leapt) { for (const w of walks) { w.who.go(); here.delete(w.seat) } walks.length = 0; for (const e of all) e.open = undefined } if (people.version !== version) { version = people.version; step(clock) } }
    if (clock < next && !leapt) return; next = clock + .3; hour = day.hour; const reach = NEAR * Math.max(quality.range, .5)
    for (const e of all) {
      const d = Math.hypot(e.x - p.x, e.y - p.y, e.z - p.z), share = share_(e.rhythm, day.hour), n = d > reach + 90 ? 0 : share < .02 ? 0 : Math.max(Math.round((e.to - e.from) * Math.min(1, .2 + share * .85)), 2)
      if (WALKS && d < 90) { let open: Stop | undefined; for (const st of e.stops) { const { start, trip } = st.run, t = ((time - start - st.t0) % trip.every + trip.every) % trip.every; if (t < st.t1 - st.t0 && out(st.run, st.t0 + t)) { open = st; if (t > 1.4 && e.open !== st) { if (t < 3) stop(e, st, clock); e.open = st } break } } if (!open) e.open = undefined }
      for (let i = e.from; i < e.to; i++) {
        const was = here.get(i), turn = Math.floor(time / STAY + i * .618 % 1), wanted = i - e.from < n; if (!was && !wanted || !was && d > reach + 60) continue
        if (was && wanted && was.turn === turn || walks.some(w => w.seat === i)) continue
        ball.center.set(e.x + spot[i * 5] / 100, e.y + 1, e.z + spot[i * 5 + 1] / 100); ball.radius = 1.6; if (!leapt && d < 200 && clock > 3 && (ball.center.distanceTo(p) < 5 || view.intersectsSphere(ball))) continue // in plain view nobody comes or goes
        was?.go(); if (wanted) here.set(i, seat(i, e, turn)); else here.delete(i)
      }
    }
  }
}
