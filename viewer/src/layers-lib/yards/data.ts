// The runs and bushes of pipeline/yards/pack.py (see pack() there for the bytes) -> per 50 m cell, ready-made instance data for the five meshes, sorted so that what is
// seen from farthest comes first: a cell at distance d draws the prefix that reaches d.
import { Color } from 'three'
import type { Index, Tile } from '../../core/parts'
export const CELL = 50, REACH = 250
/** floats an instance: fence panels, blocks (walks, boxes), round things, solid foliage, leaf cards */
export const SIZE = { panel: 12, block: 16, round: 16, lump: 12, leaf: 12 } as const
export type Part = keyof typeof SIZE
export const PARTS = Object.keys(SIZE) as Part[]
export interface List { data: Float32Array; n: number; /** reach of each instance, falling */ reach: Float32Array }
export interface Cell { id: number; x: number; z: number; /** what it holds, once opened; until then its square and the ground: x0, y0, z0, x1, y1, z1 */ box: number[]; /** heights of its lowest and highest thing */ low: number; high: number; /** since when it has been out of sight behind other things */ behind: number; tile: Tile; /** its runs, its bushes */ runs: DataView; bushes: DataView; lists?: Record<Part, List> }

/** how far each sort of fence is drawn: board, lattice, slats, picket, iron, chain, rail */
export const PANEL_REACH = [REACH, REACH, REACH, 200, 150, 130, 180]
const lin = (hex: number) => { const c = new Color(hex); return [c.r, c.g, c.b] }
const FENCE: Record<string, number[][]> = Object.fromEntries(Object.entries({
  board: [0x9a7a58, 0x8a8278, 0x7c5a3c, 0x6e6a64, 0x5a4334], lattice: [0x93724f, 0x857d73, 0x74553a, 0x8f8a80, 0x4f3c30], slats: [0x8b5e3a, 0x6b4a32, 0x4a4744, 0xa5774a], picket: [0xe4e1d8, 0xe9e7e0, 0xcfc9ba, 0x8c8a82],
  iron: [0x17181a, 0x1d211f], chain: [0x9a9ea0, 0x23282a], rail: [0x857a6b, 0xdedbd2, 0x6b5541],
}).map(([k, v]) => [k, v.map(lin)]))
const PAVE = [0xb4afa4, 0xa39a8c, 0xa79f94, 0x8a5342, 0x8f8b84, 0x9d968a, 0x55555a, 0x41362c, 0x4d3b2e].map(lin) // PAVING of pack.py
const rnd = (a: number, b = 0) => { const s = Math.sin(a * 127.1 + b * 311.7 + 7.3) * 43758.5453; return s - Math.floor(s) }
/** Surfaces the block shader knows. The first nine are PAVING. */
const WOOD = 9, METAL = 10, PLASTIC = 11, STONE = 12, CLAY = 13, ROOF = 14, PLAIN = 15
const reachOf = (size: number) => Math.min(REACH, Math.max(35, size * 190))

class Bag {
  a: number[][] = []
  add(reach: number, ...v: number[]) { v.push(reach); this.a.push(v) }
  list(size: number): List {
    this.a.sort((p, q) => q[size] - p[size]); const n = this.a.length, data = new Float32Array(n * size), reach = new Float32Array(n)
    this.a.forEach((v, i) => { for (let k = 0; k < size; k++) data[i * size + k] = v[k]; reach[i] = v[size] }); return { data, n, reach }
  }
}
export function reader(h: Index) {
  const kinds: string[] = h.kinds, plants: string[] = h.plants, slabs = new Set(['walk', 'step', 'drive', 'patio', 'bed']), solid = new Set(['hydrangea', 'rhododendron', 'boxball', 'juniper', 'rose', 'column', 'heather'])
  /** The cells of a tile, unopened. */
  function* cells(t: Tile, d: DataView): Generator<Omit<Cell, 'id'>> {
    for (let i = 0, o = t.own.n * h.cell; i < t.own.n; i++) {
      const c = i * h.cell, x = t.x + d.getUint8(c) * CELL, z = t.z + d.getUint8(c + 1) * CELL, [y0, y1, a, n] = [2, 4, 6, 8].map(k => d.getUint16(c + k, true)), view = (size: number) => { o += size; return new DataView(d.buffer, d.byteOffset + o - size, size) }
      yield { x, z, box: [x, y0 / 100 - 10 + t.up, z, x + CELL, y1 / 100 - 7.5 + t.up, z + CELL], low: y0 / 100 - 10 + t.up, high: y1 / 100 - 10 + t.up, behind: 0, tile: t, runs: view(a), bushes: view(n * 5) }
    }
  }
  /** What a plant of each kind measures in a bed: width, height / width. */
  const usual: Record<string, [number, number]> = { hydrangea: [1.05, .8], boxball: [.62, .95], lavender: [.5, .95], hosta: [.55, .6], fern: [.7, .75], rose: [.75, 1], grass: [.65, 1.3], heather: [.48, .6], juniper: [.95, .45], flowers: [.45, .8], groundcover: [.4, .4] }
  function open(c: Cell) {
    const B = Object.fromEntries(PARTS.map(p => [p, new Bag()])) as Record<Part, Bag>, box = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]
    const holds = (x: number, y: number, z: number, r: number, high: number) => { box[0] = Math.min(box[0], x - r); box[1] = Math.min(box[1], y - .3); box[2] = Math.min(box[2], z - r); box[3] = Math.max(box[3], x + r); box[4] = Math.max(box[4], y + high + .3); box[5] = Math.max(box[5], z + r) }
    /** one bush: cards of leaves, and a solid heart in the denser kinds, or one could see through */
    const plant = (name: string, x: number, y: number, z: number, w: number, high: number, s: number) => {
      const reach = reachOf(Math.max(high, w) * 1.05), v = plants.indexOf(name); B.leaf.add(reach, x, y, z, high, 0, 0, 0, w, v, s, reach, 0)
      if (solid.has(name) && Math.max(w, high) > .4) B.lump.add(reach, x, y, z, high * (name === 'column' ? .93 : .8), w * .001, 0, 0, w * (name === 'column' ? .8 : .72), 8 + v, s, 3, reach)
      if (name === 'maple') for (let m = 0; m < 3; m++) B.round.add(Math.min(reach, 120), x, y - .05, z, m * 2.1 + s * 6, .055, high * .62, .055, high * .22, .09, .062, .045, WOOD + .3, 0, .4, 0, Math.min(reach, 120))
    }
    /** fills a bed from a to b, its back on the left: groups of the same plant, as people buy them */
    function grow(look: number, seed: number, x: number, y: number, z: number, dx: number, dy: number, dz: number, w: number) {
      const L = Math.hypot(dx, dz), mix = h.beds[look >> 1 & 7] as string[]; if (!mix.length || L < .3) return
      const row = look & 16, k0 = Math.floor(rnd(seed, 1) * mix.length), some = 2 + seed % 3, ux = dx / L, uz = dz / L; let q = 0
      for (let at = .12; at < L - .15;) {
        const name = mix[(k0 + (row ? 0 : Math.floor(rnd(seed, at * 31) * some))) % mix.length], [w0, tall] = usual[name], n = row ? 99 : 1 + Math.floor(rnd(seed, at * 17 + 5) * 4)
        for (let i = 0; i < n; i++) {
          const s = rnd(seed, ++q), size = Math.min(w0 * (.82 + .36 * s), w * 1.15); if (at + size * .6 > L) { at = L; break }
          const o = row ? 0 : w * .5 - size * .5 + .05 - Math.max(0, w - size) * (size > .6 ? .15 : rnd(seed, q + 50) * .8), f = at + size / 2; plant(name, x + ux * f + uz * o, y + dy * f / L, z + uz * f - ux * o, size, size * tall * (.85 + .3 * rnd(seed, q + 90)), s); at += size * .92
        }
        if (!row) at += .05 + .4 * rnd(seed, q + 200)
      }
      if (look & 32) for (let at = .2, i = 0; at < L - .1; at += .33, i++) plant(seed & 1 ? 'groundcover' : 'flowers', x + ux * at - uz * (w / 2 - .15), y + dy * at / L, z + uz * at + ux * (w / 2 - .15), .34, .2, rnd(seed, i + 300))
    }
    const byte = (d: DataView, o: number) => d.getUint8(o), pair = (d: DataView, o: number) => [byte(d, o) | (byte(d, o + 1) & 15) << 8, byte(d, o + 1) >> 4 | byte(d, o + 2) << 4] // two numbers of 12 bits
    for (let o = 0, d = c.bushes; o < d.byteLength; o += 5) {
      const b = byte(d, o + 1), a = byte(d, o + 2), s = byte(d, o + 4), x = c.x + (byte(d, o) | (b & 3) << 8) * .05, z = c.z + (b >> 2 | (a & 15) << 6) * .05, y = c.low + byte(d, o + 3) / 255 * (c.high - c.low), w = h.sw[0] + (s & 15) * h.sw[1], high = h.sh[0] + (s >> 4) * h.sh[1]; plant(plants[a >> 4], x, y, z, w, high, rnd(x - c.x, z - c.z)); holds(x, y, z, w / 2 + .3, high)
    }
    for (let o = 0, d = c.runs; o < d.byteLength;) {
      const [px, pz] = pair(d, o), [dx, dz] = pair(d, o + 5).map(v => (v << 20 >> 20) * h.grid), x = c.x - h.frame + px * h.grid, z = c.z - h.frame + pz * h.grid, k = byte(d, o + 8), kind = kinds[k & 31], more = k >> 5, look = byte(d, o + 9), w = byte(d, o + 10) * .05, h8 = byte(d, o + 11), seed = byte(d, o + 12)
      let y = d.getUint16(o + 3, true) / 100 - 10 + c.tile.up, t0 = 0
      for (let i = 0; i <= more; i++) { // the pieces of the run: each climbs dy, but a step jumps by dy and lies flat
        const dy = d.getInt8(o + 13 + 2 * i) / 50, t1 = i < more ? byte(d, o + 14 + 2 * i) / 255 : 1, step = kind === 'step'
        piece(kind, x + dx * t0, step ? y + dy : y, z + dz * t0, dx * (t1 - t0), step ? 0 : dy, dz * (t1 - t0), look & ~((i ? 64 : 0) | (i < more ? 128 : 0)), w, h8, slabs.has(kind) ? seed : (seed + 17 * i) % 256); y += dy; t0 = t1
      }
      o += 14 + 2 * more
    }
    function piece(kind: string, x: number, y: number, z: number, dx: number, dy: number, dz: number, look: number, w: number, hb: number, seed: number) {
      const high = hb * .02
      const L = Math.hypot(dx, dz), v = look & 31, yaw = Math.atan2(dx, dz); for (const e of [0, 1]) holds(x + dx * e, y + dy * e, z + dz * e, slabs.has(kind) || kind === 'hedge' ? w / 2 + .3 : FENCE[kind] ? .2 : 1.8, slabs.has(kind) ? 1.4 : FENCE[kind] || kind === 'hedge' || kind === 'wall' ? high + .2 : 2.6)
      /** a block in the frame of a thing at x, y, z that looks along yaw: right, up, forward; its size; colour, surface */
      const block = (part: 'block' | 'round', r: number, u: number, f: number, sx: number, sy: number, sz: number, c3: number[], mat: number, taper = 0, reach = reachOf(Math.max(sx, sy, sz))) =>
        B[part].add(reach, x + Math.sin(yaw) * f + Math.cos(yaw) * r, y + u, z + Math.cos(yaw) * f - Math.sin(yaw) * r, yaw, sx, sy, sz, 0, c3[0], c3[1], c3[2], mat + seed / 256, 0, taper, 0, reach)
      if (FENCE[kind]) {
        const n = Math.max(1, Math.round(L / h.panel)), col = FENCE[kind][v % FENCE[kind].length], k = kinds.indexOf(kind), age = .82 + .36 * rnd(seed, 3), warm = 1 + .12 * (rnd(seed, 4) - .5)
        for (let i = 0; i < n; i++) B.panel.add(PANEL_REACH[k], x + dx * i / n, y + dy * i / n, z + dz * i / n, high, dx / n, dy / n, dz / n, k + 16 * ((look & 32 ? 1 : 0) + (i === 0 && look & 64 ? 2 : 0) + (i === n - 1 && look & 128 ? 4 : 0)), col[0] * age * warm, col[1] * age, col[2] * age / warm, seed / 256)
      } else if (kind === 'hedge') {
        const n = Math.max(1, Math.round(L / 1.15)), m = Math.max(1, Math.round(L / 2.3)), reach = reachOf(Math.max(high, w) * 1.4 + .3) // the solid middle in longer pieces than the cards
        for (let i = 0; i < m; i++) B.lump.add(reach, x + dx * i / m, y + dy * i / m, z + dz * i / m, high, dx / m, dy / m, dz / m, w, v, seed / 256, (i === 0 && look & 64 ? 1 : 0) + (i === m - 1 && look & 128 ? 2 : 0), reach)
        for (let i = 0; i < n; i++) B.leaf.add(Math.min(reach, 110), x + dx * (i + .5) / n, y + dy * (i + .5) / n, z + dz * (i + .5) / n, high, dx / n, dy / n, dz / n, w, 32 + v, rnd(seed, i), Math.min(reach, 110), 0)
      } else if (slabs.has(kind)) { // h: 128 = level, more = higher on the right of its run; the block's own x points to the left
        const bed = kind === 'bed', deep = kind === 'step' ? (hb === 128 ? .42 : hb / 50) : bed ? .14 : .3, mat = bed ? 7 + (look & 1) : v, c3 = PAVE[mat], f = .88 + .2 * rnd(seed, 5), reach = kind === 'step' ? 200 : Math.max(130, reachOf(Math.max(L, w) * .55))
        B.block.add(reach, x + dx / 2, y - deep + dy / 2, z + dz / 2, yaw, w, deep, L + (kind === 'step' ? .03 : .004), dy, c3[0] * f, c3[1] * f, c3[2] * f, mat + seed / 256, kind === 'step' ? 0 : (128 - hb) / 200, bed ? -.1 : 0, 1, reach); if (bed) grow(look, seed, x, y, z, dx, dy, dz, w)
      } else if (kind === 'apron') { // where a driveway comes down over the kerb; the 2 below: on the ground, with flares
        const c3 = PAVE[0], f = .86 + .14 * rnd(seed, 5), reach = 110
        B.block.add(reach, x + dx / 2, y - .3 + dy / 2, z + dz / 2, yaw, w, .3, L, dy, c3[0] * f, c3[1] * f, c3[2] * f, seed / 256, (128 - hb) / 200, 0, 2, reach)
      } else if (kind === 'wall') { // a low garden wall with a coping
        const c3 = [[.33, .3, .27], [.24, .1, .07], [.42, .4, .37]][v % 3], mat = [STONE, 3, 0][v % 3] + seed / 256, reach = REACH, f = .85 + .3 * rnd(seed, 6)
        B.block.add(reach, x + dx / 2, y - .3 + dy / 2, z + dz / 2, yaw, w, high + .3, L + .004, dy, c3[0] * f, c3[1] * f, c3[2] * f, mat, 0, 0, 0, reach); B.block.add(150, x + dx / 2, y + high + dy / 2, z + dz / 2, yaw, w + .07, .06, L + .03, dy, .44, .42, .385, seed / 256, 0, 0, 0, 150)
      } else if (kind === 'pot') {
        const c3 = [[.36, .13, .06], [.05, .055, .06], [.3, .29, .27], [.12, .115, .11]][v % 4], clay = v % 4 === 0
        block(clay ? 'round' : 'block', 0, 0, 0, w, w * (clay ? .95 : 1.15), w, c3, clay ? CLAY : PLAIN, clay ? .28 : .12); B.leaf.add(60, x, y + w * (clay ? .9 : 1.1), z, high * .75, 0, 0, 0, w * 1.35, plants.indexOf(['flowers', 'grass', 'boxball', 'hosta'][seed % 4]), rnd(seed), 60, 0)
      } else if (kind === 'mailbox') {
        block('block', 0, 0, 0, .09, .95, .09, [.09, .06, .04], WOOD); block('block', 0, .95, .06, .2, .22, .42, [[.03, .032, .035], [.5, .5, .48], [.16, .02, .02]][v % 3], METAL); block('block', .115, 1.02, -.05, .015, .12, .04, [.5, .02, .02], METAL)
      } else if (kind === 'number') {
        const c3 = [[.62, .6, .56], [.1, .065, .04], [.03, .03, .032]][v % 3]; block('block', 0, 0, 0, .12, 1.05, .12, c3, WOOD); block('block', 0, 1.05, 0, .17, .035, .17, c3, WOOD); block('block', 0, .68, .062, .085, .26, .012, [.55, .53, .45], METAL)
      } else if (kind === 'bench') {
        const c3 = [[.22, .13, .07], [.55, .54, .5]][v % 2]; for (const s of [-1, 1]) { block('block', s * .62, 0, .2, .07, .42, .07, c3, WOOD); block('block', s * .62, 0, -.22, .07, .88, .07, c3, WOOD); block('block', s * .62, .6, 0, .06, .05, .5, c3, WOOD) }
        for (let i = 0; i < 4; i++) block('block', 0, .41, -.15 + i * .115, 1.4, .03, .095, c3, WOOD); for (let i = 0; i < 3; i++) block('block', 0, .53 + i * .12, -.235, 1.24, .085, .025, c3, WOOD)
      } else if (kind === 'cart') {
        const c3 = [[.018, .055, .03], [.022, .03, .045], [.035, .036, .038]][v % 3]; block('block', 0, .1, 0, .56, .88, .62, c3, PLASTIC, -.13); block('block', 0, .98, .01, .6, .06, .7, c3.map(q => q * 1.25), PLASTIC, .1)
        block('block', 0, .9, -.38, .46, .03, .03, [.015, .015, .015], PLASTIC); for (const s of [-1, 1]) block('round', s * .26, 0, -.27, .05, .22, .22, [.012, .012, .012], PLASTIC)
      } else if (kind === 'shed') {
        const c3 = [[.3, .2, .12], [.42, .4, .36], [.1, .16, .13], [.2, .08, .06]][v % 4], W = 2.3, D = 1.9, H = 1.85; block('block', 0, -.2, 0, W, H + .2, D, c3, WOOD); block('block', 0, 0, D / 2, .85, 1.72, .05, c3.map(q => q * 1.5 + .05), WOOD); block('block', 0, H - .02, 0, W - .04, .44, D * .55, c3, WOOD, -.1)
        for (const s of [-1, 1]) B.block.add(REACH, x + Math.sin(yaw) * s * .52, y + H - .06 + .25, z + Math.cos(yaw) * s * .52, yaw, W + .3, .07, 1.12, -s * .5, .09, .085, .08, ROOF + seed / 256, 0, 0, 0, REACH)
      } else if (kind === 'vegbox') {
        block('block', 0, 0, 0, 1.2, .36, 1.2, [.24, .15, .085], WOOD); block('block', 0, .3, 0, 1.1, .075, 1.1, PAVE[7], 7, 0, 80)
        for (let i = 0; i < 9; i++) B.leaf.add(80, x + (i % 3 - 1) * .34, y + .36, z + ((i / 3 | 0) - 1) * .34, .25 + .3 * rnd(seed, i / 3 | 0), 0, 0, 0, .4, plants.indexOf('vegetables'), rnd(seed, i), 80, 0)
      } else if (kind === 'rack') {
        for (let i = -1; i < 2; i++) { for (const s of [-1, 1]) block('round', i * .75, 0, s * .32, .05, .82, .05, [.3, .31, .32], METAL); block('block', i * .75, .8, 0, .05, .05, .69, [.3, .31, .32], METAL) }
      } else if (kind === 'pillar') {
        block('block', 0, -.2, 0, w, high + .2, w, [[.33, .3, .27], [.24, .1, .07], [.46, .44, .4]][v % 3], [STONE, 3, PLAIN][v % 3], 0, REACH); block('block', 0, high, 0, w + .1, .08, w + .1, [.5, .48, .44], 0, 0, 200); block('block', 0, high + .08, 0, .17, .2, .17, [.05, .05, .05], METAL, 0, 90)
      } else if (kind === 'arbour') {
        const c3 = v % 2 ? [.6, .59, .56] : [.2, .13, .08]; for (const f of [-1, 1]) { for (const r of [-1, 1]) block('block', r * w / 2, -.1, f * .3, .09, 2.2, .09, c3, WOOD); block('block', 0, 2.1, f * .3, w + .6, .14, .05, c3, WOOD) }
        for (let i = 0; i < 6; i++) block('block', (i / 5 - .5) * (w + .3), 2.24, 0, .045, .07, .95, c3, WOOD); for (const r of [-1, 1]) B.leaf.add(130, x + Math.cos(yaw) * r * w / 2, y, z - Math.sin(yaw) * r * w / 2, 2.2, 0, 0, 0, .55, plants.indexOf('rose'), rnd(seed, r), 130, 0)
      }
    }
    c.box = box; c.lists = Object.fromEntries(PARTS.map(p => [p, B[p].list(SIZE[p])])) as Record<Part, List>
  }
  return { cells, open }
}
