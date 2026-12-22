// Records of one source tile -> per 250 m cell, four floats a tree (x, y, z, packed), ready to be copied into instance buffers.
// packed = height/0.5 + 256 radius/0.1 + 65536 kind + 524288 rank: under 2^24, so exact in a float.
// A cell's trees are kept twice: by (62 m square, shape) for the near and middle shapes, and by rank, so that the far cards
// can draw a prefix of the cell as a fair sample of it.
import { offsets, type Index, type Tile } from '../../core/parts'

export const CELL = 250, SUB = 4, RANKS = 32, CLUMPS = 500
export const isConifer = (kind: number) => kind === 1 || kind === 6
const mix = (a: number) => { a ^= a >>> 16; a = Math.imul(a, 0x7feb352d); a ^= a >>> 15; a = Math.imul(a, 0x846ca68b); return (a ^ (a >>> 16)) >>> 0 }

export interface Cell {
  x: number; z: number; lo: number; hi: number
  near: Float32Array; start: Uint32Array // start[square * 2 + conifer]
  far: Float32Array; upto: Uint32Array // upto[r] = trees with rank < r
}
export function* cellsOf(h: Index, t: Tile, d: DataView, out: Map<string, Cell>) {
  const at = offsets(h), n = d.byteLength / h.stride, S = h.scale as number, KEYS = SUB * SUB * 2, sub = CELL / SUB
  const all = new Float32Array(n * 4), key = new Uint16Array(n), rank = new Uint8Array(n), of = new Map<number, number[]>()
  for (let i = 0; i < n; i++) {
    const p = i * h.stride, x = d.getUint16(p + at.x, true), z = d.getUint16(p + at.z, true), kind = d.getUint8(p + at.kind)
    const wx = t.x + x * S, wz = t.z + z * S, cx = Math.floor(x * S / CELL), cz = Math.floor(z * S / CELL)
    rank[i] = mix(Math.imul(x, 73856093) ^ Math.imul(z, 19349663)) % RANKS
    all[i * 4] = wx; all[i * 4 + 1] = d.getUint16(p + at.y, true) * S - 10; all[i * 4 + 2] = wz
    all[i * 4 + 3] = d.getUint8(p + at.height) + d.getUint8(p + at.radius) * 256 + kind * 65536 + rank[i] * 524288
    key[i] = (Math.floor(z * S / sub) % SUB * SUB + Math.floor(x * S / sub) % SUB) * 2 + +isConifer(kind)
    const c = cz * 16 + cx; let list = of.get(c)
    if (!list) of.set(c, list = [])
    list.push(i)
    if (i % 2000 === 1999) yield
  }
  for (const [c, list] of of) {
    const start = new Uint32Array(KEYS + 1), upto = new Uint32Array(RANKS + 1)
    for (const i of list) { start[key[i] + 1]++; upto[rank[i] + 1]++ }
    for (let k = 0; k < KEYS; k++) start[k + 1] += start[k]
    for (let r = 0; r < RANKS; r++) upto[r + 1] += upto[r]
    const near = new Float32Array(list.length * 4), far = new Float32Array(list.length * 4), a = start.slice(), b = upto.slice()
    let lo = 1e9, hi = -1e9
    for (const i of list) {
      const s = all.subarray(i * 4, i * 4 + 4)
      near.set(s, a[key[i]]++ * 4); far.set(s, b[rank[i]]++ * 4)
      lo = Math.min(lo, s[1]); hi = Math.max(hi, s[1] + (s[3] & 255) * .5)
    }
    const x = t.x + c % 16 * CELL, z = t.z + (c >> 4) * CELL
    out.set(x + ',' + z, { x, z, lo, hi, near, start, far, upto })
    yield
  }
}

export interface Clumps { x: number; z: number; lo: number; hi: number; data: Float32Array; upto: Uint32Array }
/** The far file (4 bytes a clump, pipeline/trees/pack.py) -> the same four floats, in 500 m cells. */
export function* clumpsOf(h: Index, t: Tile, d: DataView, out: Map<string, Clumps>) {
  const of = new Map<number, number[]>()
  for (let p = 0; p < d.byteLength; p += 4) {
    const s = mix(Math.imul(p + 1, 73856093) ^ Math.imul(t.x | 0, 19349663) ^ (t.z | 0))
    // stored in 6 m steps: shake them off the grid
    const x = Math.min(Math.max(d.getUint8(p) * h.q + (s & 255) / 255 * 5 - 2.5, 0), 1499.9), z = Math.min(Math.max(d.getUint8(p + 1) * h.q + (s >> 8 & 255) / 255 * 5 - 2.5, 0), 1499.9)
    const y = d.getUint8(p + 2) - 10, what = d.getUint8(p + 3), radius = (what >> 4 & 7) + 2, height = ((what & 15) + 1) * 3
    const c = Math.floor(z / CLUMPS) * 4 + Math.floor(x / CLUMPS); let list = of.get(c)
    if (!list) of.set(c, list = [])
    list.push(t.x + x, y, t.z + z, height * 2 + radius * 10 * 256 + (what >> 7) * 65536 + (s >>> 16 & RANKS - 1) * 524288)
    if (p % 8000 === 7996) yield
  }
  for (const [c, list] of of) {
    const x = t.x + c % 4 * CLUMPS, z = t.z + (c >> 2) * CLUMPS, n = list.length / 4, data = new Float32Array(list.length)
    // in order of rank, so that a prefix is an even sample of the wood
    const upto = new Uint32Array(RANKS + 1); for (let i = 0; i < n; i++) upto[(list[i * 4 + 3] / 524288 | 0) + 1]++
    for (let r = 0; r < RANKS; r++) upto[r + 1] += upto[r]
    const next = upto.slice(); for (let i = 0; i < n; i++) data.set(list.slice(i * 4, i * 4 + 4), next[list[i * 4 + 3] / 524288 | 0]++ * 4)
    let lo = 1e9, hi = -1e9
    for (let i = 0; i < data.length; i += 4) { lo = Math.min(lo, data[i + 1]); hi = Math.max(hi, data[i + 1] + (data[i + 3] & 255) * .5) }
    out.set(x + ',' + z, { x, z, lo, hi, data, upto })
    yield
  }
}
