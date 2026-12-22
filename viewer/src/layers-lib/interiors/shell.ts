import { MAT, type Maker } from './maker'
import * as F from './furniture'
import { mix, tone, STEEL, BLACK, WHITE, CHROME, BRASS } from './furniture'
import type { Look, Shop } from './look'
import { Plan, T, type Words } from './plan'
import type { Lettering } from './text'
import { trades } from './trades'
// The room itself: floor, walls, the front with its real openings, door leaves, lamps.
export interface Opening { x0: number; x1: number; y0: number; y1: number; door?: boolean }
export function openings(rec: Shop): Opening[] {
  const { bays: b, W, H, door } = rec, out: Opening[] = []
  for (let i = 0; i < b.n; i++) { const x0 = Math.max(b.px + (i + b.lo) * b.pitch, .12), x1 = Math.min(b.px + (i + b.hi) * b.pitch, W - .12), y0 = Math.max(b.y0 + b.s0 * i, .02), y1 = Math.min(b.y1 + b.s1 * i, H - .03); if (x1 - x0 > .1 && y1 - y0 > .2) out.push({ x0, x1, y0, y1 }) }
  if (door.kind) out.push({ x0: Math.max(door.x - door.w / 2, .03), x1: Math.min(door.x + door.w / 2, W - .03), y0: 0, y1: Math.min(door.h, H - .03), door: true })
  return out
}
/** Height of the top of the door leaves: shops and lobbies have a light above them. */
export const leafTop = (rec: Shop) => { const h = Math.min(rec.door.h, rec.H - .03); return rec.door.kind !== 4 && h > 2.45 ? Math.max(h - .42, 2.02) : h - .07 }
/** Where the leaves of the door hang: from, to, which edge they turn about. Lobbies wider than 2.7 m have a pair in the middle and glass beside it. */
export function leaves(rec: Shop): { a: number; b: number; pair: boolean; slide: boolean } {
  const { door, W } = rec; let a = Math.max(door.x - door.w / 2, .03) + .07, b = Math.min(door.x + door.w / 2, W - .03) - .07; if (door.kind === 3 && b - a > 2.6) { const c = (a + b) / 2; a = c - .98; b = c + .98 }
  const pair = b - a > 1.25; return { a, b, pair, slide: pair && rec.kind === 'supermarket' }
}
export const glassAt = (rec: Shop) => Math.max(rec.back, .04)
/** The grid of lamps: how many across and inwards, their height and how soft their light is. */
export function lamps(rec: Shop, l: Look) { const n = l.lamp === 'panel' ? 2.4 : l.lamp === 'globe' ? 3.4 : 2.7, low = l.lamp === 'pendant' ? Math.min(Math.max(2.05, rec.H - 1), 2.75) : l.lamp === 'globe' ? rec.H - .45 : rec.H - .12; return { nx: Math.max(1, Math.round(rec.W / n)), nz: Math.max(1, Math.round(rec.D / (n + .3))), y: Math.min(low, rec.H - .1), soft: l.lamp === 'panel' || l.lamp === 'strip' ? .5 : .25 } }
const FRAMES = [0x353535, 0x969899, 0x1c2f2a, 0xc9c9c5]

/** Builds a room in small steps; the caller decides how many to take a frame. The maker's `fine` half leaves the shell out. */
export function* furnish(m: Maker, rec: Shop, l: Look, words: Words, name: Lettering | undefined): Generator<unknown, Plan> {
  const p = new Plan(m, rec, l, words, name), { W, D, H } = p; yield* trades(p); m.at(0, 0); if (m.fine) return p
  const holes = openings(rec), zg = glassAt(rec), ext = rec.wall, uv = (a: number, b: number, c: number, d: number) => [a, b, c, b, c, d, a, d], paint = MAT.paint
  m.quad([0, 0, 0], [W, 0, 0], [W, 0, -D], [0, 0, -D], l.floor, l.floorMat, [0, 0, W, 0, W, D, 0, D]); m.quad([0, H, -D], [W, H, -D], [W, H, 0], [0, H, 0], l.ceiling, l.ceilingMat, [0, D, W, D, W, 0, 0, 0])
  m.quad([0, 0, -D], [W, 0, -D], [W, H, -D], [0, H, -D], l.accent, l.accentMat, uv(0, 0, W, H)); m.quad([0, 0, 0], [0, 0, -D], [0, H, -D], [0, H, 0], l.wall, l.wallMat, uv(0, 0, D, H)); m.quad([W, 0, -D], [W, 0, 0], [W, H, 0], [W, H, -D], l.wall, l.wallMat, uv(D, 0, 0, H))
  if (l.dado) { const [y, c, k] = l.dado, z = -T; for (const [a, b, u, v] of [[0, .012, z, -D], [W - .012, W, z, -D]]) m.box(a, b, 0, y, v, u, c, k, 'bkf'); m.box(0, W, 0, y, -D, -D + .012, c, k, 'lrbk'); for (const [a, b, u, v] of [[0, .035, z, -D], [W - .035, W, z, -D], [0, W, -D + .035, -D]]) m.box(a, b, y, y + .04, v, u, tone(c, .85), k === MAT.subway ? MAT.gloss : k, 'k') }
  const home = rec.kind === 'house', sk = home ? .14 : .09, sc = home ? l.trim : mix(l.trim, l.wall, .3); m.box(0, .014, 0, sk, -D, -T, sc, paint, 'lbkf'); m.box(W - .014, W, 0, sk, -D, -T, sc, paint, 'rbkf'); m.box(0, W, 0, sk, -D, -D + .014, sc, paint, 'lrbk'); yield
  // the front wall: a grid over the edges of all openings. What is not open is wall, inside and out; between open and wall lies a reveal
  const xs = [...new Set([0, W, ...holes.flatMap(h => [h.x0, h.x1])])].sort((a, b) => a - b), ys = [...new Set([0, H, ...holes.flatMap(h => [h.y0, h.y1])])].sort((a, b) => a - b)
  const open = (i: number, j: number) => { if (i < 0 || j < 0 || i >= xs.length - 1 || j >= ys.length - 1) return false; const x = (xs[i] + xs[i + 1]) / 2, y = (ys[j] + ys[j + 1]) / 2; return holes.some(h => x > h.x0 && x < h.x1 && y > h.y0 && y < h.y1) }
  for (let j = 0; j < ys.length - 1; j++) for (let i = 0; i < xs.length - 1; i++) {
    const a = xs[i], b = xs[i + 1], c = ys[j], d = ys[j + 1]
    if (!open(i, j)) { m.quad([b, c, -T], [a, c, -T], [a, d, -T], [b, d, -T], l.wall, l.wallMat, uv(b, c, a, d)); m.quad([a, c, 0], [b, c, 0], [b, d, 0], [a, d, 0], ext, paint); continue }
    if (!open(i - 1, j)) m.quad([a, c, 0], [a, c, -T], [a, d, -T], [a, d, 0], l.trim, paint)
    if (!open(i + 1, j)) m.quad([b, c, -T], [b, c, 0], [b, d, 0], [b, d, -T], l.trim, paint)
    if (!open(i, j + 1)) m.quad([a, d, -T], [b, d, -T], [b, d, 0], [a, d, 0], l.trim, paint)
    if (j > 0 && !open(i, j - 1)) m.quad([a, c, 0], [b, c, 0], [b, c, -T], [a, c, -T], l.trim, paint)
  }
  // a rim round the front, so that nothing behind the city's wall is painted for nothing
  const X = .3; for (const [a, b, c, d] of [[-X, 0, -X, H + X], [W, W + X, -X, H + X], [0, W, H, H + X], [0, W, -X, 0]]) m.quad([a, c, 0], [b, c, 0], [b, d, 0], [a, d, 0], ext, paint); yield
  // window frames as the painted ones: outer frame, uprights, a transom
  const fc = FRAMES[rec.frame] ?? BLACK, fw = rec.house ? .065 : .05, dr = holes.find(h => h.door), gloss = MAT.gloss
  for (const h of holes) if (!h.door) {
    const z0 = -zg - .025, z1 = -zg + .025, wide = h.x1 - h.x0, clear = (x: number) => !dr || x < dr.x0 - .001 || x > dr.x1 + .001
    const across = (y: number, t: number) => { for (const [a, b] of dr && dr.y1 > y && dr.x0 < h.x1 && dr.x1 > h.x0 ? [[h.x0, dr.x0], [dr.x1, h.x1]] : [[h.x0, h.x1]]) if (b - a > .02) m.box(a, b, y, y + t, z0, z1, fc, gloss, '') }
    across(h.y0, fw); across(h.y1 - fw, fw); if (rec.transom) across(h.y0 + (h.y1 - h.y0) * [0, .5, .72, .78][rec.transom] - .02, .04)
    for (let k = 0; k <= rec.panes; k++) { const x = Math.min(Math.max(h.x0 + wide * k / rec.panes, h.x0 + fw / 2), h.x1 - fw / 2); if (clear(x)) m.box(x - fw / 2, x + fw / 2, h.y0, h.y1, z0, z1, fc, gloss, 'tb') }
    if (h.y0 > .45 && h.y0 < 1.3 && clear((h.x0 + h.x1) / 2)) m.soft((h.x0 + h.x1) / 2, h.y0 - .03, -T - .02, wide + .1, .03, .14, .008, l.trim, gloss)
  }
  if (dr) doorway(m, rec, l, dr, zg, words); yield
  // lamps
  const g = lamps(rec, l), dark = l.metal === CHROME ? WHITE : BLACK, glow = (x: number, z: number, y: number) => m.quad([-x, y, -z], [x, y, -z], [x, y, z], [-x, y, z], l.light, MAT.lamp)
  for (let i = 0; i < g.nx; i++) for (let k = 0; k < g.nz; k++) {
    const x = (i + .5) * W / g.nx, d = (k + .5) * D / g.nz; m.at(x, d); m.param = 170
    if (l.lamp === 'panel') { m.param = 100; glow(.28, .58, H - .012); m.param = 128; for (const [a, b, c, e] of [[-.3, .3, -.6, -.58], [-.3, .3, .58, .6], [-.3, -.28, -.58, .58], [.28, .3, -.58, .58]]) m.box(a, b, H - .02, H, c, e, WHITE, paint, 't') }
    else if (l.lamp === 'pot') { m.lathe(0, 0, H - .02, [[.06, 0], [.075, 0], [.075, .02]], 10, WHITE, paint, false); glow(.045, .045, H - .008) }
    else if (l.lamp === 'pendant') F.pendant(m, g.y, H, l.style % 4, l.shade); else if (l.lamp === 'strip') F.pendant(m, g.y - .05, H, 4, WHITE)
    else if (l.lamp === 'globe') { m.param = 130; m.param = 140; m.lathe(0, 0, g.y, [[.04, 0], [.14, .05], [.17, .13], [.12, .2]], 12, l.light, MAT.lamp); m.cyl(0, 0, g.y + .2, H, .02, 6, l.metal) }
    else for (const s of [-.35, .35]) { m.at(x + s, d); m.bar([0, H - .06, 0], [0, H - .14, 0], .02, dark); m.lathe(0, 0, H - .28, [[.05, 0], [.05, .14]], 10, dark, gloss); m.param = 170; glow(.035, .035, H - .281) }
  }
  m.param = 128; m.at(0, 0); if (l.lamp === 'track') for (let k = 0; k < g.nz; k++) { const z = -(k + .5) * D / g.nz; m.box(.4, W - .4, H - .06, H - .03, z - .015, z + .015, dark, MAT.metal, '') }
  if (l.ceilingMat !== MAT.ceiling && l.ceiling < 0x909090 && H > 2.9) { // a bare ceiling has its air duct on show
    m.at(W * .78, 0); const q = (i: number): [number, number] => [Math.cos(i / 10 * 6.283) * .16, H - .22 + Math.sin(i / 10 * 6.283) * .16]; for (let k = 0; k < 10; k++) { const [a, b] = q(k), [c, d] = q(k + 1); m.quad([a, b, -D], [a, b, -T], [c, d, -T], [c, d, -D], 0xb9bdc0, MAT.metal, [0, 0, D, 0, D, .1, 0, .1]) } m.at(0, 0)
  }
  yield; return p
}
function doorway(m: Maker, rec: Shop, l: Look, dr: Opening, zg: number, words: Words) { // frame, light above, leaves, exit sign, mat
  const { door } = rec, home = door.kind === 4, main = door.kind === 3, c = door.colour, z0 = -zg - .05, z1 = -zg + .05, a = dr.x0 + .07, b = dr.x1 - .07, top = leafTop(rec), g = MAT.gloss, { a: A, b: B, pair, slide } = leaves(rec)
  m.box(dr.x0, a, 0, dr.y1, z0, z1, c, g, 'b'); m.box(b, dr.x1, 0, dr.y1, z0, z1, c, g, 'b'); m.box(a, b, dr.y1 - .07, dr.y1, z0, z1, c, g, 't'); if (top < dr.y1 - .1) m.box(a, b, top, top + .06, z0, z1, c, g, ''); m.box(dr.x0, dr.x1, 0, .015, -T, 0, 0x6a6864, MAT.metal, 'bk')
  if (A > a + .1) for (const x of [A, B]) { m.box(x - .03, x + .03, 0, top, z0, z1, c, g, 'b') }
  for (const [x0, x1, which] of pair ? [[A, (A + B) / 2 - .004, 1], [(A + B) / 2 + .004, B, 2]] : [[A, B, 1]]) {
    m.leaf = slide ? which + 2 : which; const hx = which === 1 ? x1 - .13 : x0 + .13, w = x1 - x0, box = (a: number, b: number, c: number, d: number, k: number, colour: number) => m.box(a, b, c, d, -zg - k, -zg + k, colour, g, '')
    if (home) { box(x0, x1, .02, top, .022, c); for (const [u, v0, v1] of [[.16, .1, .38], [.54, .1, .38], [.16, .46, .72], [.54, .46, .72]]) box(x0 + w * u, x0 + w * (u + .3), top * v0, top * v1, .028, tone(c, .92)); m.box(x0 + w * .2, x1 - w * .2, top * .78, top * .92, -zg - .03, -zg + .03, 0xaebfc4, MAT.glassy, ''); m.cube(hx, 1, -zg, .05, .05, .16, BRASS, MAT.metal, '') }
    else {
      const t = main ? .055 : .08, dc = main ? 0x4a4c4f : c; box(x0, x0 + t, .02, top, .02, dc); box(x1 - t, x1, .02, top, .02, dc); box(x0 + t, x1 - t, .02, .26, .02, dc); box(x0 + t, x1 - t, top - .09, top, .02, dc)
      for (const s of [-.06, .06]) { m.bar([hx, .85, -zg + s], [hx, 1.4, -zg + s], .025, STEEL); for (const y of [.87, 1.38]) m.bar([hx, y, -zg], [hx, y, -zg + s], .02, STEEL) }
    }
    m.leaf = 0
  }
  if (home) return; const x = (dr.x0 + dr.x1) / 2; if (rec.H > dr.y1 + .3) { m.at(x, T, Math.PI); m.param = 130; m.cube(0, dr.y1 + .06, .03, .36, .17, .05, 0x2a2b2d, MAT.gloss); m.panel(0, dr.y1 + .075, .06, .33, .14, 0xf4f1e8, MAT.lamp); m.param = 128; m.text(words.EXIT, 0, dr.y1 + .085, .068, .12, 0xc8322a, .3) }
  m.at(x, T + .6, 0, .004); const w = (dr.x1 - dr.x0) / 2 - .05; m.quad([-w, 0, .5], [w, 0, .5], [w, 0, -.5], [-w, 0, -.5], 0x3a3a3c, MAT.carpet); m.at(0, 0); void l
}
