// trees.bin -> one texel per tree (x, y | kind << 13, z, height | radius << 8), grouped by 250 m cell. No object per tree.
// Within a cell the trees are in the order of thinRank(), so the far level can draw a prefix of the cell as a fair sample.
export interface Header { count: number; stride: number; origin: number[]; scale: number; fields: [string, string, number][] }
export const CELL = 250, SUB = 4, BLOCK = 32, TEX = 2048
const RANGES = SUB * SUB * 2 // per cell: 4x4 sub-squares x two shapes (broadleaf, conifer)
export const isConifer = (kind: number) => kind === 1 || kind === 6
const mix = (a: number) => { a ^= a >>> 16; a = Math.imul(a, 0x7feb352d); a ^= a >>> 15; a = Math.imul(a, 0x846ca68b); return (a ^ (a >>> 16)) >>> 0 }
/** Same as the shader's: a fixed random number per tree, of which the top 8 bits order the cell. */
const thinRank = (x: number, y: number, z: number) => mix(mix(Math.imul(x, 73856093) ^ Math.imul(z, 19349663) ^ y)) >>> 24

export function bucket(h: Header, buf: ArrayBuffer) {
  const v = new DataView(buf), at = Object.fromEntries(h.fields.map(f => [f[0], f[2]])), n = h.count
  const [ox, oy, oz] = h.origin, s = h.scale, cols = Math.ceil(65536 * s / CELL), sub = CELL / SUB
  const keys = new Uint32Array(n), perKey = new Uint32Array(cols * cols * RANGES)
  for (let i = 0; i < n; i++) {
    const p = i * h.stride, x = v.getUint16(p + at.x, true) * s, z = v.getUint16(p + at.z, true) * s
    const cx = x / CELL | 0, cz = z / CELL | 0
    const k = ((cz * cols + cx) * RANGES) + ((((z / sub | 0) % SUB) * SUB + ((x / sub | 0) % SUB)) * 2) + (isConifer(v.getUint8(p + at.kind)) ? 1 : 0)
    keys[i] = k; perKey[k]++
  }
  // occupied cells: their block range in the texture, bounds, and the sub-ranges into `order`
  let cells = 0, blocks = 0
  const count = new Uint32Array(cols * cols)
  for (let k = 0; k < perKey.length; k++) count[k / RANGES | 0] += perKey[k]
  for (let c = 0; c < count.length; c++) if (count[c]) { cells++; blocks += Math.ceil(count[c] / BLOCK) }
  const ix = new Int32Array(cells), iz = new Int32Array(cells), first = new Uint32Array(cells), size = new Uint32Array(cells)
  const lo = new Float32Array(cells).fill(1e9), hi = new Float32Array(cells).fill(-1e9)
  const start = new Uint32Array(cells * RANGES + 1), cellOf = new Int32Array(cols * cols)
  for (let c = 0, j = 0, b = 0, o = 0; c < count.length; c++) {
    if (!count[c]) continue
    cellOf[c] = j; ix[j] = c % cols; iz[j] = c / cols | 0; first[j] = b; size[j] = count[c]; b += Math.ceil(count[c] / BLOCK)
    for (let r = 0; r < RANGES; r++) { start[j * RANGES + r] = o; o += perKey[c * RANGES + r] }
    start[(j + 1) * RANGES] = o; j++
  }
  const rows = Math.max(1, Math.ceil(blocks * BLOCK / TEX)), texels = new Uint16Array(rows * TEX * 4)
  const order = new Uint32Array(n), next = start.slice(), filled = new Uint32Array(cells)
  const rank = new Uint8Array(n), at_ = new Uint32Array(257), byRank = new Uint32Array(n)
  for (let i = 0; i < n; i++) {
    const p = i * h.stride
    rank[i] = thinRank(v.getUint16(p + at.x, true), v.getUint16(p + at.y, true) | (v.getUint8(p + at.kind) << 13), v.getUint16(p + at.z, true))
    at_[rank[i] + 1]++
  }
  for (let r = 0; r < 256; r++) at_[r + 1] += at_[r]
  for (let i = 0; i < n; i++) byRank[at_[rank[i]]++] = i
  for (let m = 0; m < n; m++) {
    const i = byRank[m], p = i * h.stride, k = keys[i], c = k / RANGES | 0, j = cellOf[c], t = first[j] * BLOCK + filled[j]++, y = v.getUint16(p + at.y, true)
    order[next[j * RANGES + k % RANGES]++] = t
    const height = v.getUint8(p + at.height)
    texels[t * 4] = v.getUint16(p + at.x, true); texels[t * 4 + 1] = y | (v.getUint8(p + at.kind) << 13); texels[t * 4 + 2] = v.getUint16(p + at.z, true)
    texels[t * 4 + 3] = height | (v.getUint8(p + at.radius) << 8)
    const wy = oy + y * s
    lo[j] = Math.min(lo[j], wy); hi[j] = Math.max(hi[j], wy + height * .5)
  }
  return { cells, blocks, rows, texels, order, start, ix, iz, first, size, lo, hi, origin: [ox, oy, oz], scale: s }
}
export type Trees = ReturnType<typeof bucket>
