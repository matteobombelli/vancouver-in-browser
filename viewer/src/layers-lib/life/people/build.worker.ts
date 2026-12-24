import { BUILDS, joints, M } from './frame'
import { CELL, Press } from './loft'
import { bodies, carried } from './body'
import { hounds } from './dog'
import { gear } from './gear'
import { heads } from './head'
import { fars } from './far'
/** Sculpts every part of everyone, away from the page. */
export interface Flesh { data: Float32Array; parts: Record<string, number[]>; /** first texels of the sheets nobody can see the inside of */ shut: number[]; ms: number }
/** Drawn from outside only, which saves painting the far side of every head, chest and leg. Hems, cuffs, collars, long hair, skirts and hands stay as they are: one looks into those. */
const closed = (name: string, m: number, lo: number, hi: number) => { const near = name.endsWith(':0'), long = hi - lo; return m === M.face || m === M.shank || m === M.skin && name.startsWith('arm') || (m === M.torso || m === M.vest ? !near || long > 1.5 && hi <= 8.5 : m === M.sleeve || m === M.leg ? !near || long > .3 && hi <= 1.7 && !(name.startsWith('short') && hi > .66) : m === M.hair || m === M.curls || m === M.hat || m === M.wrap ? near ? lo < .3 && hi < .55 && !/^(tail|bun|topbun|scarf|bob|long|wavy)/.test(name) : /^(crop|short|side|pulled|curly|afro|beanie|turban)/.test(name) : m === M.skirt && near && hi <= 0) }
onmessage = () => {
  const t = performance.now(), p = new Press(); p.rest = BUILDS.map(joints); bodies(p); carried(p); fars(p); p.rest = [[...Array(4).fill([0, 0, 0]), [0, -.09, .006], [0, 0, 0], ...Array(26).fill([0, 0, 0])]]; heads(p); p.rest = [Array(32).fill([0, 0, 0])]; gear(p); hounds(p)
  const shut: number[] = []; for (const [n, list] of Object.entries(p.parts)) if (!/^(far|dot)/.test(n)) for (const b of list) { let lo = 1e9, hi = -1e9; for (let i = 0; i < CELL; i++) { const v = p.data[(b + i) * 4 + 2]; lo = Math.min(lo, v); hi = Math.max(hi, v) } if (closed(n, Math.floor(p.data[b * 4 + 3]), lo, hi)) shut.push(b) }
  const data = p.data.slice(0, p.top * 4), m: Flesh = { data, parts: p.parts, shut, ms: performance.now() - t }; (postMessage as (m: Flesh, t: Transferable[]) => void)(m, [data.buffer as ArrayBuffer])
}
