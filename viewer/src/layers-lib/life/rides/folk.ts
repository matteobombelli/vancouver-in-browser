import { Sphere, Vector3, type Camera, type Frustum } from 'three'
import { day } from '../../../core/day'
import { quality } from '../../../core/quality'
import { life } from '../host'
import { type Act, type Gear } from '../people/kinds'
import { type Guest, seatGuest } from '../people/crowd'
import { at, Board, busy, edges, tailOf, whereabouts, whole, type Edge, type Event, type One, type Plan } from './board'
import type { Note, Run } from './course'
import type { Table } from '../table'
/** Who waits, gets on and gets off, drawn with everybody else by the people's own code: board.ts says where each is at a second, here they are given a body while the camera is near.
 *  Nobody comes into being or goes away before the camera: that happens inside a train or behind a door, or else (where a way out ends in the open, or a plan was made late) only out of the picture or farther off than HIDE. */
const ACTS: Act[] = ['stand', 'phone', 'talk', 'listen', 'read', 'drink'], WITH: Gear[] = ['nothing', 'backpack', 'nothing', 'shoulder bag', 'backpack', 'nothing', 'shopping bags', 'headphones', 'nothing', 'backpack', 'suitcase'], NEAR = 250, HIDE = 60, STATE = .1, FAST = 1.5, WORK = 1.2 // metres to the nearest end of a platform; m within which nobody may appear or vanish in the picture; s between two states of the people; m the camera goes in one state when it flies; ms a frame for plans, more only when the clock was set
interface Body { g: Guest; go: () => void; hint: number; seen: number; /** his whole way, with the tail */ k: number[]; /** from how many metres he may go away where he is */ hide: number; /** until this second of his plan he stands still */ rest: number }
const turnTo = (a: number, b: number, part: number) => { let d = (b - a) % (2 * Math.PI); if (Math.abs(d) > Math.PI) d -= Math.sign(d) * 2 * Math.PI; return a + d * part }
/** doors: metres from the middle of a train to each of its doors. goes: whether a run goes in this hour; out: whether it is there, t seconds after it set off. */
export function folk(f: Table, note: Note, runs: Run[], doors: (r: Run) => number[], goes: (r: Run) => boolean, out: (r: Run, t: number) => boolean) {
  const all = edges(f.edge.data, f.line.data, f.spot.data, f.exit.data, f.way.data, f.tail?.data, f.go?.data, note, runs, doors), people = life().people, bodies = new Map<One, Body>(), partner = new Map<One, One | undefined>()
  const ball = new Sphere(undefined, 45), one = new Sphere(undefined, 1.3), eye = new Vector3(), was = new Vector3(), board = new Board(e => goes(e.run), (r, out) => busy(r, out, day.hour)); let near: Edge[] = [], next = 0, version = -1, round = 0, hour = -1, last = -1, eager = 0, view: Frustum, /** the clock was set or the camera flies: anybody may appear anywhere */ loose = true, job: { g: Edge; go: Generator<undefined, Plan> } | undefined
  const far = (g: Edge, p: { x: number; y: number; z: number }) => { const l = g.line, x = (g.x * 3 + l[0]) / 4, z = (g.z * 3 + l[2]) / 4, X = (g.x * 3 + l[l.length - 3]) / 4, Z = (g.z * 3 + l[l.length - 1]) / 4; return Math.min(Math.hypot(x - p.x, g.y - p.y, z - p.z), Math.hypot(X - p.x, g.y - p.y, Z - p.z), Math.hypot(g.x - p.x, g.y - p.y, g.z - p.z)) }
  const clear = () => { for (const b of bodies.values()) b.go(); bodies.clear(); partner.clear() }
  /** Can nobody see what happens at this place? */
  const unseen = (x: number, y: number, z: number, far: number) => { one.center.set(x, y + .9, z); return one.center.distanceToSquared(eye) > far * far || !view.intersectsSphere(one) }
  /** One person at second t of his plan: a state for the people's code. comes: to get on. */
  function show(o: One, p: Plan, t: number, comes: boolean) {
    const T = tailOf(o), first = o.k[0] - (comes && T ? T.long : 0), end = o.k[o.k.length - 4] + (comes || !T ? 0 : T.long); if (t < first || t > end) return; let b = bodies.get(o); if (b && t < b.rest) { b.seen = round; return }
    const k = b?.k ?? whole(o, comes), last = T ? T.door ? 0 : HIDE : Math.min(o.exit?.far ?? 0, HIDE), hide = (comes ? t > o.pass : t < o.pass) ? 0 : (comes ? t < first + .5 : t > end - .5) ? last : HIDE
    if (!b && !loose && hide) { whereabouts(k, t); if (!unseen(at.x, at.y, at.z, hide)) return }
    const i = whereabouts(k, t - STATE, b?.hint ?? 0), px = at.x, pz = at.z, hint = whereabouts(k, t, i), x = at.x, y = at.y, z = at.z, v = Math.hypot(x - px, z - pz) / STATE; whereabouts(k, t + .35, hint); let dx = at.x, dz = at.z; whereabouts(k, t - .25, i); dx -= at.x; dz -= at.z
    const walks = v > .15, inside = !walks && comes && t > o.pass; let act: Act = ACTS[o.act] ?? 'stand', yaw = o.yaw
    if (walks) { act = 'walk'; yaw = Math.atan2(-dx, -dz) } else if (inside || o.spot < 0) { act = 'stand'; yaw = b?.g.yaw ?? Math.atan2(-dx, -dz) }
    else if (act === 'talk' || act === 'listen') { let w = partner.get(o); if (!w && !partner.has(o)) partner.set(o, w = p.on.find(q => q.spot === o.pair)); const w_ = w && bodies.get(w); if (!w_ || w_.g.act === 'walk') act = 'stand' }
    if (!b) { const s = o.seed, a = ACTS[o.act], g: Guest = { x, y, z, yaw, seed: s, act, gear: a === 'drink' || a === 'read' ? 'nothing' : WITH[s % WITH.length], body: s % 23 === 0 ? 2 : s % 11 === 0 ? 3 : s % 2, v, px, pz }; bodies.set(o, b = { g, go: seatGuest(g), hint, seen: round, k, hide, rest: -1e9 }) }
    const g = b.g; g.yaw = turnTo(g.yaw, yaw, .4); g.x = x; g.y = y; g.z = z; g.px = px; g.pz = pz; g.v = walks ? v : 0; g.act = act; b.hint = hint; b.seen = round; b.hide = hide
    if (!walks && !v && act === ACTS[o.act] && act !== 'talk' && act !== 'listen' && Math.abs(Math.sin((g.yaw - yaw) / 2)) < .01 && k[hint + 4] > t + .5) b.rest = k[hint + 4] - .4 // most people wait: nothing to work out until he goes
  }
  let now = 0, first: { g: Edge; i: number; t: number } | undefined, g_: Edge
  /** A plan with somebody about. A train that should have come but did not (the hour was changed meanwhile): nobody gets off, and nobody walks through a door that is not there. */
  const seen = (p: Plan, t: number) => { const e = p.event, r = e.run, there = t < -1 || t > e.long || out(r, e.t0 + t); if (there || t < 0) for (const o of p.off) show(o, p, t, false); for (const o of p.on) show(o, p, there ? t : Math.min(t, 0), true) }
  const todo = (i: number) => { const e = board.list(g_)[i], t = Math.abs(((now - e.open) % 3600 + 5400) % 3600 - 1800); if (!first || t < first.t) first = { g: g_, i, t } }
  return (time: number, clock: number, camera: Camera, sees: Frustum) => {
    const leapt = Math.abs((day.hour - hour + 36) % 24 - 12) > .2 || time < last - 1 && last < 3595 || time > last + 2, p = camera.position; last = time; hour = day.hour; now = time; view = sees; eye.copy(p); if (people.version !== version) { const d = was.distanceTo(eye); if (d > FAST) loose = true; if (d > HIDE) next = 0; was.copy(eye) }
    if (leapt) { clear(); job = undefined; board.forget(); next = 0; eager = 70; loose = true }
    if (clock >= next) { next = clock + .4; const reach = NEAR * Math.max(quality.range, .5); near = all.filter(g => g.events.length && far(g, p) < (near.includes(g) ? reach + 25 : reach)); for (const g of all) if (near.includes(g)) { ball.center.set(g.x, g.y, g.z); const d = far(g, p); if (d > 60 && (d > 140 || !view.intersectsSphere(ball)) && board.renew(g) && job?.g === g) job = undefined; board.drop(g, time) } /* another hour has other trains: new plans when nobody looks closely */ else if (!near.some(n => n.mates.includes(g))) board.drop(g) }
    if (!near.length) { if (bodies.size) clear(); job = undefined; return }
    if (people.version !== version) { version = people.version; round++; first = undefined; for (g_ of near) board.now(g_, time, seen, todo); if (!first && !job) loose = false
      for (const [o, b] of bodies) if (b.seen !== round) { const g = b.g; if (!b.hide || unseen(g.x, g.y, g.z, b.hide)) { b.go(); bodies.delete(o); partner.delete(o) } else if (g.v || g.act === 'walk') { g.v = 0; g.px = g.x; g.pz = g.z; g.act = 'phone' } } /* somebody looks at the end of his way: he waits there until nobody does */ }
    if (!job && first) { job = { g: first.g, go: board.make(first.g, first.i) }; first = undefined }
    if (job) { const from = performance.now(), most = eager > 0 ? 3.5 : WORK; do if (job.go.next().done) { job = undefined; break } while (performance.now() - from < most) } if (eager > 0) eager--
  }
}
