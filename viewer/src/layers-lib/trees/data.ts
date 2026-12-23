// Records of one source tile -> per 250 m cell, four integers a tree, ready to be copied into instance buffers:
// x and z in 0.05 m of the world, y << 16 | height << 8 | radius, kind << 24 | stem << 16 | rank << 11. Kinds are places in species.ts.
// A cell's trees are kept twice: by 62 m square, for the trees with a shape of their own, and by rank, so that the cards
// can draw a prefix of the cell as a fair sample of it.
import { offsets, type Index, type Tile } from '../../core/parts'
import { ORIGIN } from '../../core/types'
import { FIRST, KINDS, kindOf } from './species'

export const CELL = 250, SUB = 4, RANKS = 32, GROVES = 500, UNIT = .05
const mix = (a: number) => { a ^= a >>> 16; a = Math.imul(a, 0x7feb352d); a ^= a >>> 15; a = Math.imul(a, 0x846ca68b); return (a ^ (a >>> 16)) >>> 0 }
/** the stem byte of a file that has none: a trunk of 2.6 % of the height, a crown from a quarter up */
const usualStem = (h: number, conifer: boolean) => Math.min(15, Math.max(0, Math.round(Math.log(Math.max(h * .026, .05) / .05) / Math.log(1.3)))) << 4 | (conifer ? 3 : 5)

export interface Cell { x: number; z: number; lo: number; hi: number; near: Int32Array; start: Uint32Array; far: Int32Array; upto: Uint32Array } // start[square], upto[r] = trees with rank < r
export function* cellsOf(h: Index, t: Tile, d: DataView, out: Map<string, Cell>) {
  const at = offsets(h), n = d.byteLength / h.stride, S = h.scale as number, KEYS = SUB * SUB, sub = CELL / SUB, stemAt = at.stem ?? at.seed
  const all = new Int32Array(n * 4), key = new Uint8Array(n), rank = new Uint8Array(n), top = new Float32Array(n), of = new Map<number, number[]>()
  for (let i = 0; i < n; i++) {
    const p = i * h.stride, x = d.getUint16(p + at.x, true), z = d.getUint16(p + at.z, true), y = d.getUint16(p + at.y, true), byte = d.getUint8(p + at.kind), kind = kindOf(byte), high = d.getUint8(p + at.height)
    rank[i] = mix(Math.imul(x, 73856093) ^ Math.imul(z, 19349663)) % RANKS; top[i] = y * S - 10
    all[i * 4] = Math.round(t.x / UNIT) + x; all[i * 4 + 1] = Math.round(t.z / UNIT) + z; all[i * 4 + 2] = y << 16 | high << 8 | d.getUint8(p + at.radius)
    all[i * 4 + 3] = kind << 24 | (byte < FIRST ? usualStem(high * .5, byte === 1 || byte === 6) : d.getUint8(p + stemAt)) << 16 | rank[i] << 11
    key[i] = Math.floor(z * S / sub) % SUB * SUB + Math.floor(x * S / sub) % SUB
    const c = Math.floor(z * S / CELL) * 16 + Math.floor(x * S / CELL); let list = of.get(c)
    if (!list) of.set(c, list = [])
    list.push(i)
    if (i % 2000 === 1999) yield
  }
  for (const [c, list] of of) {
    const start = new Uint32Array(KEYS + 1), upto = new Uint32Array(RANKS + 1)
    for (const i of list) { start[key[i] + 1]++; upto[rank[i] + 1]++ }
    for (let k = 0; k < KEYS; k++) start[k + 1] += start[k]
    for (let r = 0; r < RANKS; r++) upto[r + 1] += upto[r]
    const near = new Int32Array(list.length * 4), far = new Int32Array(list.length * 4), a = start.slice(), b = upto.slice()
    let lo = 1e9, hi = -1e9
    for (const i of list) {
      const s = all.subarray(i * 4, i * 4 + 4)
      near.set(s, a[key[i]]++ * 4); far.set(s, b[rank[i]]++ * 4)
      lo = Math.min(lo, top[i]); hi = Math.max(hi, top[i] + (s[2] >> 8 & 255) * .5)
    }
    const x = t.x + c % 16 * CELL, z = t.z + (c >> 4) * CELL
    out.set(x + ',' + z, { x, z, lo, hi, near, start, far, upto })
    yield
  }
}

export interface Grove { x: number; z: number; lo: number; hi: number; data: Int32Array; upto: Uint32Array; alone: boolean } // alone: no single trees stand there, so it shows from close by too
/** What a grove's colours are taken from: leafy ones, conifers. */
const LEAFY = [0, 1, 10, 11, 12, 16], FIRS = [19, 19, 20, 21]
/** Far trees (pipeline/trees/far.py): one file a 6 km block, loaded when the camera comes near and read a little every frame -> the same integers in 500 m cells. */
export async function groves(reach: number, out: Map<string, Grove>) {
  const h: { q: number; block: number; blocks: string[] } = await fetch('/tiles/trees_far/index.json').then(r => r.json())
  const all = (h.blocks ?? []).map(name => { const [e, n] = name.split('_').map(Number); return { name, x: e - ORIGIN.e, z: ORIGIN.n - n - h.block, state: 'away' } }), queue: { b: typeof all[0]; work: Iterator<unknown> }[] = []
  function* read(b: typeof all[0], d: DataView) {
    let p = 64
    for (let k = 0; k < 16; k++) {
      const head = d.getUint32(k * 4, true), n = head & 32767, alone = head >> 15 & 1, base = (head >> 16 & 255) * 10, step = (head >>> 24) + 1, x0 = b.x + k % 4 * 1500, z0 = b.z + (3 - (k >> 2)) * 1500, of = new Map<number, number[]>()
      for (let i = 0; i < n; i++, p += 4) {
        const s = mix(Math.imul(i + 1, 73856093) ^ Math.imul(x0 | 0, 19349663) ^ (z0 | 0)), what = d.getUint8(p + 3)
        // stored in 6 m steps: shake them off the grid
        const x = Math.min(Math.max(d.getUint8(p) * h.q + (s & 255) / 255 * 5 - 2.5, 0), 1499.9), z = Math.min(Math.max(d.getUint8(p + 1) * h.q + (s >> 8 & 255) / 255 * 5 - 2.5, 0), 1499.9)
        const high = ((what & 15) + 1) * 8, r = Math.round(((what >> 4 & 7) * 1.5 + 2) * 10), kinds = what >> 7 ? FIRS : LEAFY, c = Math.floor(z / GROVES) * 4 + Math.floor(x / GROVES); let list = of.get(c)
        if (!list) of.set(c, list = [])
        list.push(Math.round((x0 + x) / UNIT), Math.round((z0 + z) / UNIT), (base + d.getUint8(p + 2) * step) * 20 << 16 | high << 8 | r, kinds[(s >>> 21) % kinds.length] << 24 | alone << 16 | (s >>> 16 & RANKS - 1) << 11)
        if (i % 2000 === 1999) yield
      }
      for (const [c, list] of of) {
        const n = list.length / 4, data = new Int32Array(list.length), upto = new Uint32Array(RANKS + 1), rank = (i: number) => list[i * 4 + 3] >> 11 & RANKS - 1; let lo = 1e9, hi = -1e9
        for (let i = 0; i < n; i++) { upto[rank(i) + 1]++; const y = (list[i * 4 + 2] >>> 16) * UNIT - 10; lo = Math.min(lo, y); hi = Math.max(hi, y + (list[i * 4 + 2] >> 8 & 255) * .5) }
        for (let r = 0; r < RANKS; r++) upto[r + 1] += upto[r]
        const next = upto.slice(); for (let i = 0; i < n; i++) data.set(list.slice(i * 4, i * 4 + 4), next[rank(i)]++ * 4)
        const x = x0 + c % 4 * GROVES, z = z0 + (c >> 2) * GROVES; out.set(x + ',' + z, { x, z, lo, hi, data, upto, alone: alone > 0 })
      }
      yield
    }
  }
  let pending = 0
  return {
    busy: () => pending > 0,
    update(p: { x: number; z: number }) {
      let changed = false
      for (const b of all) {
        const d = Math.hypot(Math.max(b.x - p.x, 0, p.x - b.x - h.block), Math.max(b.z - p.z, 0, p.z - b.z - h.block))
        if (b.state === 'away' && d < reach) { b.state = 'coming'; pending++; fetch(`/tiles/trees_far/${b.name}.bin`).then(r => r.arrayBuffer()).then(a => { queue.push({ b, work: read(b, new DataView(a)) }) }, e => { console.error('far trees failed', b.name, e); pending-- }) }
        else if (b.state === 'here' && d > reach + 1500) { b.state = 'away'; changed = true; for (const [k, c] of out) if (c.x >= b.x && c.x < b.x + h.block && c.z >= b.z && c.z < b.z + h.block) out.delete(k) }
      }
      const t0 = performance.now()
      while (queue.length && performance.now() - t0 < 2) if (queue[0].work.next().done) { queue.shift()!.b.state = 'here'; pending--; changed = true }
      return changed
    },
  }
}
export const KIND_COUNT = KINDS.length
