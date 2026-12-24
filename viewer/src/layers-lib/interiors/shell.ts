import { MAT, type Maker } from './maker'
import * as F from './furniture'
import { mix, tone, STEEL, BLACK, WHITE, CHROME, BRASS } from './furniture'
import type { Look, Pane, Shop } from './look'
import { dress, Plan, T, type Words } from './plan'
import type { Lettering } from './text'
import { trades } from './trades'
// The room itself: floor, walls, the front with its real openings, door leaves, lamps.
const BACK = .07
export interface Opening { x0: number; x1: number; y0: number; y1: number; door?: boolean }
/** The windows of a wall between a and b of it. */
function panes({ bays: b }: Pane, a: number, z: number, H: number): Opening[] {
  return Array.from({ length: b.n }, (_, i) => ({ x0: Math.max(b.px + (i + b.lo) * b.pitch, a), x1: Math.min(b.px + (i + b.hi) * b.pitch, z), y0: Math.max(b.y0 + b.s0 * i, .02), y1: Math.min(b.y1 + b.s1 * i, H - .03) })).filter(h => h.x1 - h.x0 > .1 && h.y1 - h.y0 > .2)
}
export function openings(rec: Shop): Opening[] {
  const { W, top: H, door } = rec, out = panes(rec, .12, W - .12, H)
  if (door.kind) out.push({ x0: Math.max(door.x - door.w / 2, .03), x1: Math.min(door.x + door.w / 2, W - .03), y0: 0, y1: Math.min(door.h, H - .03), door: true })
  return out
}
/** Where a painted window runs on past the room, a pier stands in front of the rest of it: up to the room's first own window, or only over the sliver of the bay before that. */
export function piers(rec: Shop): Opening[] {
  const o = openings(rec).filter(h => !h.door), a = o[0], z = o[o.length - 1], { px, pitch, lo, hi, n } = rec.bays, W = rec.W, out: Opening[] = []; if (!a) return out
  if (rec.sl) out.push({ ...a, x0: -rec.sl, x1: px + lo * pitch < 0 ? a.x0 : Math.min(a.x0, px + (hi - 1) * pitch + .02) })
  if (rec.sr) out.push({ ...z, x0: px + (n - 1 + hi) * pitch > W ? z.x1 : Math.max(z.x1, px + (n + lo) * pitch - .02), x1: W + rec.sr })
  for (let i = 0, b = rec.bays; i < n; i++) { const y = b.y0 + b.s0 * i; if (y < -.02) out.push({ x0: Math.max(px + (i + lo) * pitch, 0), x1: Math.min(px + (i + hi) * pitch, W), y0: y, y1: .02 }) } // a painted window that reaches below the floor, where the street falls away
  return out.filter(h => h.x1 > h.x0 + .01)
}
/** The second shop window of a corner shop, seen from its own street: x from the left there, 0 or the depth of the room at the front. And what of the painted one the room cannot show. */
export function sideways(rec: Shop): { open: Opening[]; shut: Opening[] } {
  const { side, D, top } = rec; if (!side) return { open: [], shut: [] }; const b = side.bays, a = side.right ? T + .02 : .05, z = side.right ? D - .05 : D - T - .02, shut: Opening[] = []
  for (let i = 0; i < b.n; i++) { const x0 = b.px + (i + b.lo) * b.pitch, x1 = b.px + (i + b.hi) * b.pitch, y0 = b.y0 + b.s0 * i, y1 = b.y1 + b.s1 * i; if (x0 < a) shut.push({ x0, x1: a, y0, y1 }); if (x1 > z) shut.push({ x0: z, x1, y0, y1 }); if (y0 < -.02) shut.push({ x0, x1, y0, y1: .02 }) }
  return { open: panes(side, a, z, top), shut }
}
/** Height of the top of the door leaves: shops and lobbies have a light above them. */
export const leafTop = (rec: Shop) => { const h = Math.min(rec.door.h, rec.top - .03); return rec.door.kind !== 4 && h > 2.45 ? Math.max(h - .42, 2.02) : h - .07 }
/** Where the leaves of the door hang: from, to, which edge they turn about. Lobbies wider than 2.7 m have a pair in the middle and glass beside it. */
export function leaves(rec: Shop): { a: number; b: number; pair: boolean; slide: boolean } {
  const { door, W } = rec; let a = Math.max(door.x - door.w / 2, .03) + .07, b = Math.min(door.x + door.w / 2, W - .03) - .07; if (door.kind === 3 && b - a > 2.6) { const c = (a + b) / 2; a = c - .98; b = c + .98 }
  const pair = b - a > 1.25; return { a, b, pair, slide: pair && rec.kind === 'supermarket' }
}
export const glassAt = (rec: Pane) => Math.max(rec.back, .04)
/** The grid of lamps: how many across and inwards, their height and how soft their light is. */
export function lamps(rec: Shop, l: Look) { const n = l.lamp === 'panel' ? 2.4 : l.lamp === 'globe' ? 3.4 : 2.7, low = l.lamp === 'pendant' ? Math.min(Math.max(2.05, rec.H - 1), 2.75) : l.lamp === 'globe' ? rec.H - .45 : rec.H - .12; return { nx: Math.max(1, Math.round(rec.W / n)), nz: Math.max(1, Math.round(rec.D / (n + .3))), y: Math.min(low, rec.H - .1), soft: l.lamp === 'panel' || l.lamp === 'strip' ? .5 : .25 } }

/** Builds a room in small steps; the caller decides how many to take a frame. The maker's `fine` half leaves the shell out. */
export function* furnish(m: Maker, rec: Shop, l: Look, words: Words, name: Lettering | undefined): Generator<unknown, Plan> {
  m.bound = [rec.W, rec.D]; const p = new Plan(m, rec, l, words, name), { W, D, H } = p, top = rec.top; yield* trades(p); if (!'house vacant garage worship gallery'.includes(rec.kind)) dress(p); m.at(0, 0); if (m.fine) return p; const step = D / lamps(rec, l).nz, S = top > H ? Math.max(.35, Math.min(.9, step / 2 - .62)) : 0 // so far from the glass the ceiling comes down
  const holes = openings(rec), side = sideways(rec), zg = glassAt(rec), ext = rec.wall, from = (right: boolean) => p.glass && (p.glass[0] === 'R') === right ? p.glass[1] + .08 : T, L = from(false), R = from(true), uv = (a: number, b: number, c: number, d: number) => [a, b, c, b, c, d, a, d], paint = MAT.paint
  m.quad([0, 0, -BACK], [W, 0, -BACK], [W, 0, -D], [0, 0, -D], l.floor, l.floorMat, [0, BACK, W, BACK, W, D, 0, D]); m.quad([0, H, -D], [W, H, -D], [W, H, -(S || BACK)], [0, H, -(S || BACK)], l.ceiling, l.ceilingMat, [0, D, W, D, W, S || BACK, 0, S || BACK])
  if (S) { m.quad([0, top, -S], [W, top, -S], [W, top, -BACK], [0, top, -BACK], l.ceiling, paint); m.quad([0, H, -S], [W, H, -S], [W, top, -S], [0, top, -S], l.ceilingMat === paint ? l.ceiling : l.trim, paint) }
  m.quad([0, 0, -D], [W, 0, -D], [W, H, -D], [0, H, -D], l.accent, l.accentMat, uv(0, 0, W, H)); if (!rec.side || rec.side.right) m.quad([0, 0, -BACK], [0, 0, -D], [0, top, -D], [0, top, -BACK], l.wall, l.wallMat, uv(BACK, 0, D, top)); if (!rec.side?.right) m.quad([W, 0, -D], [W, 0, -BACK], [W, top, -BACK], [W, top, -D], l.wall, l.wallMat, uv(D, 0, BACK, top))
  if (rec.kind !== 'house' && D > 5) trims(m, l, W, D, H, step, L, R)
  if (l.dado) { const [y, c, k] = l.dado; for (const [a, b, u, v] of [[0, .012, -L, -D], [W - .012, W, -R, -D]]) if (v < u) m.box(a, b, 0, y, v, u, c, k, 'bkf'); m.box(0, W, 0, y, -D, -D + .012, c, k, 'lrbk'); for (const [a, b, u, v] of [[0, .035, -L, -D], [W - .035, W, -R, -D], [0, W, -D + .035, -D]]) if (v < u) m.box(a, b, y, y + .04, v, u, tone(c, .85), k === MAT.subway ? MAT.gloss : k, 'k') }
  const home = rec.kind === 'house', sk = home ? .14 : .09, sc = home ? l.trim : mix(l.trim, l.wall, .3); if (L < D) m.box(0, .014, 0, sk, -D, -L, sc, paint, 'lbkf'); if (R < D) m.box(W - .014, W, 0, sk, -D, -R, sc, paint, 'rbkf'); m.box(0, W, 0, sk, -D, -D + .014, sc, paint, 'lrbk'); yield
  const dr = holes.find(h => h.door), corner = () => { m.at(rec.side!.right ? W + T : -T, rec.side!.right ? 0 : D, rec.side!.right ? Math.PI / 2 : -Math.PI / 2) }
  wall(m, l, ext, holes, W, top, zg, !!rec.side); if (rec.side) { corner(); wall(m, l, ext, side.open, D, top, glassAt(rec.side), true); for (const h of side.shut) m.quad([h.x0, h.y0, 0], [h.x1, h.y0, 0], [h.x1, h.y1, 0], [h.x0, h.y1, 0], ext, paint); m.at(0, 0) }
  // the piers: only here does the room's own face show in the street, because a cover takes the painted window away
  for (const h of piers(rec)) m.quad([h.x0, h.y0, 0], [h.x1, h.y0, 0], [h.x1, h.y1, 0], [h.x0, h.y1, 0], ext, paint); yield
  frames(m, l, rec, holes, zg, dr); if (rec.side) { corner(); frames(m, l, rec.side, side.open, glassAt(rec.side)); m.at(0, 0) } if (dr) doorway(m, rec, l, dr, zg, words); yield
  // lamps
  const gloss = MAT.gloss, g = lamps(rec, l), dark = l.metal === CHROME ? WHITE : BLACK, glow = (x: number, z: number, y: number) => m.quad([-x, y, -z], [x, y, -z], [x, y, z], [-x, y, z], l.light, MAT.lamp)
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
    m.at(W * .78, 0); const q = (i: number): [number, number] => [Math.cos(i / 10 * 6.283) * .16, H - .22 + Math.sin(i / 10 * 6.283) * .16]; for (let k = 0; k < 10; k++) { const [a, b] = q(k), [c, d] = q(k + 1); m.quad([a, b, -D], [a, b, -T - S], [c, d, -T - S], [c, d, -D], 0xb9bdc0, MAT.metal, [0, 0, D, 0, D, .1, 0, .1]) } m.at(0, 0)
  }
  yield; return p
}
/** A wall with windows: a grid over the edges of all openings. What is not open is wall, inside and out (the outer face well behind the city's wall, whose plane is only true to 3 cm); between open and wall lies a reveal. */
function wall(m: Maker, l: Look, ext: number, holes: Opening[], W: number, top: number, zg: number, seen: boolean) {
  const xs = [...new Set([0, W, ...holes.flatMap(h => [h.x0, h.x1])])].sort((a, b) => a - b), ys = [...new Set([0, top, ...holes.flatMap(h => [h.y0, h.y1])])].sort((a, b) => a - b), paint = MAT.paint
  const open = (i: number, j: number) => { if (i < 0 || j < 0 || i >= xs.length - 1 || j >= ys.length - 1) return false; const x = (xs[i] + xs[i + 1]) / 2, y = (ys[j] + ys[j + 1]) / 2; return holes.some(h => x > h.x0 && x < h.x1 && y > h.y0 && y < h.y1) }
  for (let j = 0; j < ys.length - 1; j++) for (let i = 0; i < xs.length - 1; i++) {
    const a = xs[i], b = xs[i + 1], c = ys[j], d = ys[j + 1]
    if (!open(i, j)) { m.quad([b, c, -T], [a, c, -T], [a, d, -T], [b, d, -T], l.wall, l.wallMat, [b, c, a, c, a, d, b, d]); m.quad([a, c, -BACK], [b, c, -BACK], [b, d, -BACK], [a, d, -BACK], ext, paint); continue }
    for (const [u, v, k] of [[0, -zg, ext], [-zg, -T, l.trim]]) { // the reveal: as the wall outside the glass, painted inside it
      if (!open(i - 1, j)) m.quad([a, c, u], [a, c, v], [a, d, v], [a, d, u], k, paint)
      if (!open(i + 1, j)) m.quad([b, c, v], [b, c, u], [b, d, u], [b, d, v], k, paint)
      if (!open(i, j + 1)) m.quad([a, d, v], [b, d, v], [b, d, u], [a, d, u], k, paint)
      if (j > 0 && !open(i, j - 1)) m.quad([a, c, u], [b, c, u], [b, c, v], [a, c, v], k, paint)
    }
    if (seen) { m.param = 255; m.quad([b, c, -zg], [a, c, -zg], [a, d, -zg], [b, d, -zg], 0, MAT.view); m.param = 128 } // who looks through one window and out of the other sees the street's light there: the covers keep the city itself away
  }
}
const FRAMES = [0x3f3f3f, 0x959799, 0x38594f, 0xcbcbc8]
/** Window frames as the painted ones: outer frame, uprights, a transom. */
function frames(m: Maker, l: Look, rec: Pane, holes: Opening[], zg: number, dr?: Opening) {
  const fc = FRAMES[rec.frame] ?? BLACK, fw = rec.house ? .065 : .05, gloss = MAT.gloss, z0 = -zg - .025, z1 = -zg + .025
  for (const h of holes) if (!h.door) {
    const wide = h.x1 - h.x0, clear = (x: number) => !dr || x < dr.x0 - .001 || x > dr.x1 + .001
    const across = (y: number, t: number) => { for (const [a, b] of dr && dr.y1 > y && dr.x0 < h.x1 && dr.x1 > h.x0 ? [[h.x0, dr.x0], [dr.x1, h.x1]] : [[h.x0, h.x1]]) if (b - a > .02) m.box(a, b, y, y + t, z0, z1, fc, gloss, '') }
    across(h.y0, fw); across(h.y1 - fw, fw); if (rec.transom) across(h.y0 + (h.y1 - h.y0) * [0, .5, .72, .78][rec.transom] - .02, .04)
    for (let k = 0; k <= rec.panes; k++) { const x = Math.min(Math.max(h.x0 + wide * k / rec.panes, h.x0 + fw / 2), h.x1 - fw / 2); if (clear(x)) m.box(x - fw / 2, x + fw / 2, h.y0, h.y1, z0, z1, fc, gloss, 'tb') }
    if (h.y0 > .45 && h.y0 < 1.3 && clear((h.x0 + h.x1) / 2)) m.soft((h.x0 + h.x1) / 2, h.y0 - .03, -T - .02, wide + .1, .03, .14, .008, l.trim, gloss)
  }
}
/** What breaks up the long side walls: a painted band, flat pilasters with beams between the lamps, or rails and a cornice. */
function trims(m: Maker, l: Look, W: number, D: number, H: number, step: number, L: number, R: number) { // L, R: where on each side the wall begins, behind a second shop window
  const k = l.style % 3, P = MAT.paint, both = (y0: number, y1: number, t: number, d0: number, d1: number, c: number, mat = P) => { if (d1 > L) m.box(0, t, y0, y1, -d1, -Math.max(d0, L), c, mat, 'l'); if (d1 > R) m.box(W - t, W, y0, y1, -d1, -Math.max(d0, R), c, mat, 'r') }
  if (k === 0) { both(2.32, H, .004, T, D, mix(l.wall, l.accent, .28)); both(2.29, 2.33, .02, T, D, mix(l.trim, l.wall, .3)) }
  else if (k === 1) for (let d = step; d < D - .5; d += step) { both(l.dado?.[0] ?? 0, H, .016, d - .16, d + .16, tone(l.wall, .93)); if (l.lamp !== 'track' || H > 2.9) m.box(0, W, H - .16, H, -d - .11, -d + .11, l.ceilingMat === MAT.wood ? l.ceiling : mix(l.ceiling, l.wall, .4), l.ceilingMat === MAT.wood ? MAT.wood : P, 'tlr') }
  else { both(H - .09, H, .07, T, D, l.trim); both(2.15, 2.2, .022, T, D, l.trim); m.box(0, W, H - .09, H, -D, -D + .07, l.trim, P, 'lrbk') }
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
  if (home) return; const x = (dr.x0 + dr.x1) / 2, high = dr.y1 - .07 - top - .06; if (rec.num && !main && high > .12) { const t = String(rec.num), h = Math.min(.2, high * .75), w = h * .56; m.param = 255; for (let i = 0; i < t.length; i++) m.text(words[t[i]], x + (i - (t.length - 1) / 2) * w, top + .06 + (high - h) / 2, z1 + .004, h, BLACK, w * 1.3); m.param = 128 } if (rec.top > dr.y1 + .3) { m.at(x, T, Math.PI); m.param = 130; m.cube(0, dr.y1 + .06, .03, .36, .17, .05, 0x2a2b2d, MAT.gloss); m.panel(0, dr.y1 + .075, .06, .33, .14, 0xf4f1e8, MAT.lamp); m.param = 128; m.text(words.EXIT, 0, dr.y1 + .085, .068, .12, 0xc8322a, .3) }
  m.at(x, T + .6, 0, .004); const w = (dr.x1 - dr.x0) / 2 - .05; m.quad([-w, 0, .5], [w, 0, .5], [w, 0, -.5], [-w, 0, -.5], 0x3a3a3c, MAT.carpet); m.at(0, 0); void l
}
