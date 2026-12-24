import type { Vector3 } from 'three'
import type { Voice } from '../../../core/heard'
import { KINDS } from './kinds'
import { DO, RADII, TAKEOFF, chance, lasts, outing } from './motion'
/** What can be heard of the animals (core/heard.ts): the same clock and the same numbers as the picture, so a caw comes from the crow one sees. */
export interface Flock { id: number; kind: number; what: number; when: number; x: number; y: number; z: number; /** farthest bird from there */ r: number; loops: number[]; /** x, y, z, heading and three more for each (iDo) */ birds: Float32Array; many: number; /** rounds an hour */ turns: number; row: number; /** chance to go up by itself, each time it is looked at; changes with the weather, but only while it is down */ likely: number; /** in the air: 0 the lowest of its tile .. 1 the highest */ high: number; scared?: { at: number; rounds: number; loop: number } }
/** One that flies over, as fill() found it at `filled`, and how fast it goes. */
export interface Passing { own: number; kind: number; x: number; y: number; z: number; vx: number; vz: number; /** metres from the camera */ d: number; /** in sight: draws it in this shape */ draw?: () => void }
export interface Scene { now: number; filled: number; hour: number; eye: Vector3; flocks: Map<string, Flock[]>; passing: Passing[]; /** is this one about, in this weather, at this hour? */ there(f: Flock, own: number): boolean; /** 0 fair .. 1 a downpour */ rough: number }
/** by kind: reported as, which, seconds between two times it may call, most calls then, seconds between them, how often it does when nothing excites it. Cormorants and the four-legged keep quiet; a seal only blows. */
const SAYS: Record<string, [string, string | undefined, number, number, number, number]> = {
  crow: ['crow', undefined, 14, 5, .5, .12], gull: ['gull', undefined, 18, 6, .42, .12], pigeon: ['pigeon', undefined, 20, 2, 3.2, .15], goose: ['goose', undefined, 12, 4, .7, .06], snowgoose: ['goose', 'snow', 10, 4, .6, .2], mallard: ['duck', 'drake', 25, 2, .6, .1], hen: ['duck', 'hen', 20, 6, .36, .12],
  heron: ['heron', undefined, 60, 1, 1, .02], eagle: ['eagle', undefined, 40, 1, 1, .3], hawk: ['hawk', undefined, 45, 1, 1, .3], starling: ['songbird', 'starling', 6, 1, 1, .35], sparrow: ['songbird', 'sparrow', 4, 3, .6, .5], swallow: ['songbird', 'swallow', 5, 2, .5, .4], seal: ['seal', undefined, 40, 1, 1, .3],
}
const FAR = 300, MOST = 40, A_FLOCK = 6, CLAP = 2e6, CROWD = 3e6, says = KINDS.map(k => SAYS[k.name]), F = 7
type One = Voice & { d: number; slot: number; said: number; seen: number }
const TAU = 2 * Math.PI, o = [0, 0, 0]
/** around() in motion.ts: how far from the middle of its round it is. */
function around(f: Flock, j: number, own: number, now: number) {
  const h = (n: number) => chance(own, n), wave = (k: number, lead: number) => TAU * (now * k / 3600 + lead), q = f.birds, i = j * F, k = f.turns, tight = f.kind === 2 || f.kind === 10, swallow = f.kind === 12
  const g = wave(k, f.id / 512 + (tight ? 0 : f.kind === 0 ? -j * .9 * k / 3600 : h(5))), wide = swallow ? 1 + .3 * Math.sin(wave(k * 3, h(6))) * Math.sin(wave(Math.floor(180 + 90 * h(7)), 0)) : tight ? 1 : 1 - .16 * h(6) + .1 * Math.sin(wave(41 + Math.floor(40 * h(7)), h(8)))
  const a = Math.cos(g) * q[i + 4] * wide, b = Math.sin(g) * q[i + 5] * wide, c = Math.cos(q[i + 6]), s = Math.sin(q[i + 6]); o[0] = a * c - b * s; o[2] = a * s + b * c; o[1] = (swallow ? .5 : 1.2) * (1 + Math.sin(wave(swallow ? 700 + Math.floor(500 * h(9)) : 60 + Math.floor(90 * h(9)), h(10))))
  if (f.kind === 0) { const m = f.when > 3 ? 2.6 : 1; o[0] += 5 * m * (h(11) - .5); o[1] += 7 * m * h(12); o[2] += 5 * m * (h(13) - .5) }
  if (tight) { const r = f.kind === 2 ? 2.6 : 3.4; o[0] += (h(11) * 2 - 1) * r; o[1] += h(12) * 2 * r * .45; o[2] += (h(13) * 2 - 1) * r }
  return o
}
export function voices(s: Scene): () => readonly Voice[] {
  const out: One[] = [], all = new Map<number, One>(); let asked = 0
  /** Same thing, same object; what it does now. said = calls so far in this slot of time. */
  const put = (id: number, kind: string, which: string | undefined, d: number, x: number, y: number, z: number, speed: number, effort: number, slot: number, said: number) => {
    let v = all.get(id); if (!v) all.set(id, v = { id, kind, which, x, y, z, speed, effort, call: 0, d, slot, said, seen: asked })
    if (slot !== v.slot) { v.slot = slot; v.said = 0 }
    if (said > v.said) v.call!++; v.said = said; v.x = x; v.y = y; v.z = z; v.speed = speed; v.effort = effort; v.d = d; v.seen = asked; out.push(v)
  }
  const one = (id: number, own: number, kind: number, d: number, x: number, y: number, z: number, speed: number, effort: number, still: number) => {
    const [as, which, every, most, gap, base] = says[kind], per = Math.round(3600 / every), r = s.now * per / 3600 + chance(own, 61), slot = Math.floor(r) % per, t = (r - Math.floor(r)) * 3600 / per
    const calls = chance(own, slot + 6200) < (base + (1 - base) * .75 * effort) * still ? 1 + Math.floor(chance(own, slot + 9800) * most) : 0; put(id, as, which, d, x, y, z, speed, effort, slot, Math.min(calls, Math.floor(t / gap)))
  }
  return () => {
    asked++; out.length = 0; const { now, eye, hour } = s, light = hour > 6.2 && hour < 19.7, song = hour > 6 && hour < 8.5 ? 1.5 : 1; let crowd = 0, cx = 0, cy = 0, cz = 0, sum = 0
    const crows = (n: number, x: number, y: number, z: number, d: number) => { const w = n / (2500 + d * d); crowd += n; sum += w; cx += x * w; cy += y * w; cz += z * w }
    for (const l of s.flocks.values()) for (const f of l) {
      const say = says[f.kind], K = KINDS[f.kind], d0 = Math.hypot(f.x - eye.x, f.y - eye.y, f.z - eye.z); if (!say || f.what === DO.track) continue
      if (f.kind === 0 && f.when && d0 < 1500 && s.there(f, f.id * 64)) crows(f.many, f.x, f.y, f.z, d0)
      if (d0 - f.r - 60 > FAR) continue
      const v = K.flight?.speed ?? 0, round = f.what === DO.round, c = f.scared; let flies = round, since = -9, len = 0, whole = 0, loop = 0
      if (!round && v && f.loops.length) { // up from the ground?
        const o = outing(now, f.id, K.up[0], f.likely); loop = c?.loop ?? f.loops[f.id & 1] ?? f.loops[0]; since = c ? ((now - c.at + 1800) % 3600 + 3600) % 3600 - 1800 : o.since ?? -9
        const rounds = c?.rounds ?? 1 + Math.floor(chance(f.id, o.slot * 7 + 3) * K.up[2]); len = lasts(loop, rounds, v); whole = rounds * 2 * Math.PI * RADII[loop >> 5 & 3]; flies = since > 0 && since < len
      }
      const effort = flies && !round ? c ? Math.max(1 - since / 20, .5) : .5 : f.kind === 0 && f.when && hour > 12 && hour < 20.5 ? .8 : round ? .3 : 0
      const awake = f.kind === 2 && flies ? 0 : light || f.kind === 1 || f.kind === 14 ? (f.kind > 9 && f.kind < 13 ? song * (1 - s.rough) : 1) : f.kind === 0 && hour > 12 && hour < 20.6 ? 1 : .04
      for (let j = 0, n = 0; j < f.many && n < A_FLOCK; j++) {
        const own = f.id * 64 + j, i = j * F; if (!s.there(f, own)) continue
        n++; let x = f.birds[i], y = f.birds[i + 1], z = f.birds[i + 2]
        if (flies && !round) { // as live() in motion.ts
          const T = TAKEOFF, t = Math.min(Math.max(since - chance(own, 3) * (c ? .44 : .8), 0), len), way = t < T ? v * t * t / (2 * T) : t > len - T ? whole - v * (len - t) ** 2 / (2 * T) : v * (t - T / 2), R = RADII[loop >> 5 & 3], a = way / R, a0 = (loop & 15) * Math.PI / 8, p = R * Math.sin(a), q = R * (1 - Math.cos(a)) * (loop >> 4 & 1 ? -1 : 1), ease = (m: number) => Math.sin(Math.PI / 2 * Math.min(Math.max(m / (.6 * Math.PI * R), 0), 1))
          x += p * Math.cos(a0) - q * Math.sin(a0); z += p * Math.sin(a0) + q * Math.cos(a0); y += (loop >> 7) * .5 * ease(way) * ease(whole - way)
        }
        if (round) { const p = around(f, j, own, now); x += p[0]; y += p[1]; z += p[2] }
        const d = Math.hypot(x - eye.x, y - eye.y, z - eye.z); if (d < FAR) one(own, own, f.kind, d, x, y, z, flies ? v : 0, effort, awake)
        if (n === 1 && d < 80 && f.many > 2 && !round && v) put(CLAP + f.id, say[0], 'wings', d, x, y, z, flies ? v : 0, Math.min(f.many / 20, 1), 0, since > 0 && since < 3 ? 1 : 0) // they all go up at once
      }
    }
    for (const p of s.passing) { const t = ((now - s.filled + 1800) % 3600 + 3600) % 3600 - 1800, x = p.x + p.vx * t, z = p.z + p.vz * t, d = Math.hypot(x - eye.x, p.y - eye.y, z - eye.z); if (p.kind === 0) crows(1, x, p.y, z, d); if (d < FAR) one(1e6 + p.own, p.own, p.kind, d, x, p.y, z, Math.hypot(p.vx, p.vz), p.kind === 0 ? .35 : .7, 1) }
    out.sort((a, b) => a.d - b.d); if (out.length > MOST) out.length = MOST
    if (crowd > 20 && hour > 5.5 && (hour < 7.5 || hour > 17.5) && hour < 21) put(CROWD, 'crow', 'flock', 0, cx / sum, cy / sum, cz / sum, 0, Math.min(crowd / 400, 1), 0, 0) // the many, far off, as one
    if (all.size > 600) for (const [k, v] of all) if (v.seen < asked - 200) all.delete(k)
    return out
  }
}
