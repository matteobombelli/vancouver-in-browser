// Which tufts grow where. The ground is cut into 5 m patches; a patch keeps its tufts in thinning order (a tuft's `rank`, 0..1), so
// drawing fewer of a far patch is drawing a prefix. Everything comes from a hash of the world position: nothing swims.
import { ORIGIN } from '../../core/types'
import type { Roof } from './roof'

export const PATCH = 5, TERRAIN = 2.5
/** slots along one side of a patch: tufts 12.5 cm apart, plants 31 cm */
export const TUFTS = 40, PLANTS = 16
export type Mask = { e0: number; n0: number; n: number; res: number; colours: number[][]; levels: number; data: Uint8Array }
export type List = { pos: Float32Array; col: Uint8Array; count: number; built: number }
export type Patch = { px: number; pz: number; y: number; heights: Float32Array; roof: boolean; tufts: List; plants: List }

export const hash = (a: number, b: number, s = 0) => { let h = Math.imul(a, 0x27d4eb2d) ^ Math.imul(b, 0x165667b1) ^ Math.imul(s + 1, 0x9e3779b9); h = Math.imul(h ^ h >>> 15, 0x85ebca6b); h = Math.imul(h ^ h >>> 13, 0xc2b2ae35); return ((h ^ h >>> 16) >>> 0) / 4294967296 }
/** slots of an n x n patch in an order whose every prefix is spread evenly */
const order = (n: number) => {
  const bayer = (i: number, j: number) => { let v = 0; for (let b = 0; b < 3; b++) v = v * 4 + [0, 2, 3, 1][((i >> b & 1) << 1) | (j >> b & 1)]; return v }
  return Array.from({ length: n * n }, (_, k) => k).map(k => [bayer(k % n % 8, (k / n | 0) % 8) + 40 * hash(k, n), k]).sort((a, b) => a[0] - b[0]).map(a => a[1])
}
const ORDER = { [TUFTS]: order(TUFTS), [PLANTS]: order(PLANTS) }
const list = (n: number): List => ({ pos: new Float32Array(n * n * 4), col: new Uint8Array(n * n * 4), count: 0, built: 0 })

/** The mask's byte at a world position (0 = bare). */
export function maskAt(masks: Iterable<Mask | null>, x: number, z: number): [number, Mask] | null {
  const e = x + ORIGIN.e, n = ORIGIN.n - z
  for (const m of masks) {
    if (!m) continue
    const size = m.n * m.res, c = Math.floor((e - m.e0) / m.res), r = Math.floor((m.n0 + size - n) / m.res)
    if (c >= 0 && r >= 0 && c < m.n && r < m.n) return [m.data[r * m.n + c], m]
  }
  return null
}
export function empty(px: number, pz: number, masks: (Mask | null)[], roof: Roof | null): boolean {
  const x = px * PATCH, z = pz * PATCH
  if (roof && x + PATCH > roof.box.min.x && x < roof.box.max.x && z + PATCH > roof.box.min.z && z < roof.box.max.z)
    for (let i = .25; i < PATCH; i += .75) for (let j = .25; j < PATCH; j += .75) if (roof.at(x + i, z + j)) return false
  for (let i = .25; i < PATCH; i += .5) for (let j = .25; j < PATCH; j += .5) if (maskAt(masks, x + i, z + j)?.[0]) return false
  return true
}
/** Terrain heights at the patch's 3 x 3 grid nodes, or null while the tile is not loaded. */
export function nodes(groundAt: (x: number, z: number) => number | null, px: number, pz: number, out = new Float32Array(9)) {
  for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++) { const y = groundAt(px * PATCH + i * TERRAIN, pz * PATCH + j * TERRAIN); if (y === null) return null; out[j * 3 + i] = y }
  return out
}
/** Between the nodes, the terrain mesh's own two triangles a cell (split south-west to north-east; +z is south). NaN on a wall: no grass there. */
function height(h: Float32Array, dx: number, dz: number) {
  const i = Math.min(dx / TERRAIN | 0, 1), j = Math.min(dz / TERRAIN | 0, 1), u = dx / TERRAIN - i, w = 1 - (dz / TERRAIN - j)
  const sw = h[(j + 1) * 3 + i], se = h[(j + 1) * 3 + i + 1], nw = h[j * 3 + i], ne = h[j * 3 + i + 1]
  if (Math.max(sw, se, nw, ne) - Math.min(sw, se, nw, ne) > 1.3 * TERRAIN) return NaN
  return u >= w ? sw + (se - sw) * u + (ne - se) * w : sw + (ne - nw) * u + (nw - sw) * w
}
export const newPatch = (px: number, pz: number, heights: Float32Array, roof: boolean, y: number): Patch => ({ px, pz, y: roof ? y : heights[4], heights, roof, tufts: list(TUFTS), plants: list(PLANTS) })

/** Fill a patch's tufts (plants = false) or plants and fallen leaves up to slot `to`. Returns the number of slots it did. */
export function grow(p: Patch, plants: boolean, to: number, masks: (Mask | null)[], roof: Roof | null) {
  const n = plants ? PLANTS : TUFTS, l = plants ? p.plants : p.tufts, from = l.built, step = PATCH / n, flip = hash(p.px, p.pz, 9) * 8 | 0
  for (let k = from; k < to; k++) {
    const s = ORDER[n][k]; let i = s % n, j = s / n | 0; if (flip & 1) i = n - 1 - i; if (flip & 2) j = n - 1 - j; if (flip & 4) [i, j] = [j, i]
    const gx = p.px * n + i, gz = p.pz * n + j, salt = plants ? 40 : 0
    const dx = (i + .5 + (hash(gx, gz, salt) - .5) * .9) * step, dz = (j + .5 + (hash(gx, gz, salt + 1) - .5) * .9) * step, x = p.px * PATCH + dx, z = p.pz * PATCH + dz
    let level = 0, y = 0, r = 0, g = 0, b = 0
    const top = p.roof ? roof!.at(x, z) : null
    if (top) ({ y, r, g, b } = top), level = 2
    else {
      const m = maskAt(masks, x, z); if (!m || !m[0]) continue
      const v = m[0] - 1, L = m[1].levels; level = v % L + 1; if (level === 6) continue // forest floor: floor.ts
      [r, g, b] = m[1].colours[v / L | 0]; y = height(p.heights, dx, dz); if (y !== y) continue; if (level === 7) y += .15, level = 1 // a boulevard lies as high as its sidewalk
    }
    if (!plants && level === 2 && hash(gx, gz, 7) > .85) continue // long blades cover more ground: fewer tufts
    if (plants) {
      // beds: leafy cover and shrubs. Under crowns: here and there a scatter of fallen leaves
      if (!(level === 3 || (level === 5 && hash(gx, gz, 44) < .08))) continue
    }
    const a = l.count++ * 4
    l.pos[a] = x; l.pos[a + 1] = y; l.pos[a + 2] = z; l.pos[a + 3] = (k + .5) / (n * n)
    l.col[a] = r; l.col[a + 1] = g; l.col[a + 2] = b; l.col[a + 3] = level
  }
  l.built = Math.max(from, to)
  return to - from
}
/** how many of a list's tufts have rank below `keep` */
export function prefix(l: List, keep: number) {
  let lo = 0, hi = l.count
  while (lo < hi) { const m = lo + hi >> 1; if (l.pos[m * 4 + 3] < keep) lo = m + 1; else hi = m }
  return lo
}
