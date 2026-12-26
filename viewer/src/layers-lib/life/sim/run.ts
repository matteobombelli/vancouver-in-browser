import { LOOK, MOVE, SLOTS, STEP, WHAT, X, Z, Y, type Now } from '../state'
import { World, type Net, type Part } from './world'
import { traffic } from './traffic'
import { SPARE, walkers } from './walkers'
import { CheckTraffic } from './check-traffic'
import { CheckPeople } from './check-people'
/** Drives the simulation without a page, as life.worker.ts and host.ts do together: tiles come and go with the camera, one state every STEP. Bundled and run by viewer/tools/life.mjs. */
export interface Frame { w: World; /** s since the start */ t: number; /** this state and the one before, MOVE numbers a slot: vehicles, people */ is: Float32Array[]; was: Float32Array[]; look: Float32Array[]; /** route signs by the number in MORE */ signs: string[]; /** the simulations themselves, for hunting faults */ parts: Part[] }
/** One half's checks. They go by what is handed to the page, never by the simulation's own books. */
export interface Check { step(f: Frame): void; /** name -> number, or a few words */ report(): Record<string, number | string> }
/** Counts what must not happen and keeps the first few places, to go and look. */
export class Faults {
  /** places kept of each kind (life.mjs --list) */ static most = 4
  n: Record<string, number> = {}; where: string[] = []
  constructor(...names: string[]) { for (const k of names) this.n[k] = 0 }
  add(what: string, f: Frame, x: number, z: number, more = '') { if (this.n[what]++ < Faults.most) this.where.push(`${what} at ${(x + 491000).toFixed(1)},${(5456000 - z).toFixed(1)} after ${f.t.toFixed(1)} s ${more}`) }
}
/** A grid of 16 m squares over 4 km that wraps round: who is near whom. */
export class Near {
  head = new Int32Array(65536).fill(-1); next = new Int32Array(SLOTS); used: number[] = []
  static cell(x: number, z: number) { return (Math.floor(x / 16) & 255) + (Math.floor(z / 16) & 255) * 256 }
  fill(m: Float32Array, look: Float32Array) { for (const c of this.used) this.head[c] = -1; this.used.length = 0; for (let i = 0; i < SLOTS; i++) if (look[i * LOOK + WHAT] >= 0) { const c = Near.cell(m[i * MOVE + X], m[i * MOVE + Z]); if (this.head[c] < 0) this.used.push(c); this.next[i] = this.head[c]; this.head[c] = i } }
  /** everyone in the nine squares round x, z */
  each(x: number, z: number, f: (i: number) => void) { for (let a = -16; a <= 16; a += 16) for (let b = -16; b <= 16; b += 16) for (let i = this.head[Near.cell(x + a, z + b)]; i >= 0; i = this.next[i]) f(i) }
}
export interface Setup { index: Record<'roads' | 'walks', { name: string; x: number; z: number; note: any }[]>; read(layer: 'roads' | 'walks', name: string): ArrayBuffer
  /** where the camera is and looks at a time, world metres */ eye(t: number): { eye: [number, number, number]; gaze: [number, number, number]; foot?: boolean }
  hour: number; minutes: number; only?: 'traffic' | 'people'; /** city time at the start */ start?: number; range?: number; /** 0..1, as in core/weather.ts */ rain?: number; snow?: number; /** the railways' level crossings, as they come from the page */ rails?: World['rails']; /** called with every state: pictures */ see?(f: Frame): void }
const REACH = { roads: 1600, walks: 700 }
/** ms of work this thread has done: other programs on the machine don't count. Windows counts it in lumps of 16 ms, so there it is the time by the clock. */
const cpu = () => { const p = (globalThis as any).process; if (!p?.threadCpuUsage || p.platform === 'win32') return performance.now(); const u = p.threadCpuUsage(); return (u.user + u.system) / 1000 }
export function drive(s: Setup) {
  SPARE.fill = SPARE.warm = Infinity // the same run twice gives the same result, however busy the computer is
  const w = new World(), parts: Part[] = [traffic(w), walkers(w)], idle = new Float32Array(SLOTS * LOOK).fill(-1), here = new Set<string>()
  const f: Frame = { w, t: 0, is: [0, 1].map(() => new Float32Array(SLOTS * MOVE)), was: [0, 1].map(() => new Float32Array(SLOTS * MOVE)), look: [idle, idle], signs: [], parts }
  const on = [s.only !== 'people', s.only !== 'traffic'], checks: (Check | undefined)[] = [on[0] ? new CheckTraffic() : undefined, on[1] ? new CheckPeople() : undefined], ms = [[], []] as number[][], count = [0, 0]
  for (let n = 0; n < s.minutes * 60 / STEP; n++) {
    f.t = n * STEP; if (n === 20) w.rails = s.rails; const { eye, gaze, foot = false } = s.eye(f.t); let news = false
    if (n % 10 === 0) for (const layer of ['roads', 'walks'] as const) { let one = 0; for (const t of s.index[layer]) {
      const d = Math.hypot(Math.max(Math.abs(t.x - eye[0]) - 750, 0), Math.max(Math.abs(t.z - eye[2]) - 750, 0)), k = layer + t.name
      if (!here.has(k) && d < REACH[layer] && (n === 0 || !one++)) { here.add(k); (w[layer] as Net).add(t.name, t.x, t.z, t.note, s.read(layer, t.name)); news = true } else if (here.has(k) && d > REACH[layer] + 600) { here.delete(k); w[layer].drop(t.name); news = true }
    } }
    w.now = { time: ((s.start ?? 0) + f.t) % 3600, hour: s.hour, night: s.hour > 6.5 && s.hour < 19.5 ? 0 : 1, eye, gaze, range: s.range ?? 1, foot, rain: s.rain ?? 0, snow: s.snow ?? 0, wet: Math.min(1, (s.rain ?? 0) * 12), warm: s.snow ? -1 : s.rain ? 10 : 17 } satisfies Now
    ;[f.is, f.was] = [f.was, f.is]
    parts.forEach((p, i) => { if (!on[i]) return; if (news) p.changed(); const t = cpu(); p.step(STEP); p.write(f.is[i]); ms[i].push(cpu() - t); f.look[i] = p.look; p.news = false; count[i] += p.count })
    const t = parts[0] as Part & { signs?: string[] }; if (t.signs) { f.signs = t.signs; t.signs = undefined }
    for (const c of checks) c?.step(f)
    s.see?.(f)
  }
  const out: Record<string, unknown> = {}
  ;['traffic', 'people'].forEach((k, i) => { if (!on[i]) return; const m = ms[i].slice(10).sort((a, b) => a - b), q = (p: number) => +m[Math.floor(p * (m.length - 1))].toFixed(2); out[k] = { count: Math.round(count[i] / ms[i].length), 'ms a step': `${q(.5)} (95 %: ${q(.95)}, 99 %: ${q(.99)}, worst: ${q(1)}; in the first 10 s: ${Math.max(...ms[i].slice(0, 100)).toFixed(0)})`, ...checks[i]!.report() } })
  return out
}
export { toy } from './toy'
export { toyWalks } from './toy-walks'
export { hit } from './check-traffic'
export { KINDS } from '../vehicles/kinds'
export { signal } from '../../../core/pace'
export { table } from '../table'
export { LOOK, MOVE, SLOTS, STEP, WHAT, X, Y, Z }
