import { MAT, type Maker } from './maker'
import type { Lettering } from './text'
import * as F from './furniture'
import { pick, tone, mix, STEEL, BLACK, WHITE, BRASS, type Front, type Goods, type Rack, type Rng } from './furniture'
import type { Look, Shop } from './look'
// Who stands where: a floor plan that knows what is taken, and the groups of furniture most trades share. x runs from the left wall as seen from the street, d from the front inwards.
export type Words = { [k: string]: Lettering }
export type Side = 'L' | 'R' | 'B' | 'F'
export const T = .22                                              // how thick the front wall is
const Q = Math.PI / 2, HALF = .46                                 // half the width of a free way

export class Plan {
  taken: [number, number, number, number][] = []; ways: [number, number, number, number][] = []; W: number; D: number; H: number; r: Rng; door: { c: number; w: number }; goal: [number, number] | null = null; right: boolean; /** how far the second shop window of a corner shop reaches along its side wall */ glass: [Side, number] | null = null
  constructor(readonly m: Maker, readonly rec: Shop, readonly l: Look, readonly words: Words, readonly name: Lettering | undefined) {
    this.W = rec.W; this.D = rec.D; this.H = rec.H; this.r = m.r; const d = rec.door; this.door = d.kind ? { c: d.x, w: d.w } : { c: rec.W / 2, w: 0 }; this.right = this.door.c > rec.W / 2
    if (d.kind) this.keep(d.x - d.w / 2 - .05, 0, d.x + d.w / 2 + .05, Math.min(1.35, rec.D - .5))
    if (rec.side) { const { right, bays: b } = rec.side, end = right ? b.px + (b.n - 1 + b.hi) * b.pitch : rec.D - b.px - b.lo * b.pitch; this.glass = [right ? 'R' : 'L', end]; this.keep(right ? rec.W - .34 : 0, 0, right ? rec.W : .34, Math.min(end, rec.D)) } // nothing leans on that glass
  }
  keep(x0: number, d0: number, x1: number, d1: number, to = this.taken) { to.push([Math.min(x0, x1), Math.min(d0, d1), Math.max(x0, x1), Math.max(d0, d1)]) }
  /** A free way from the door to (x, d): inwards as far as `turn`, across, and on. What one comes for stands at its end. */
  way(x: number, d: number, turn = Math.min(1.35, d)) { const c = this.door.c, h = HALF, w = this.ways; this.keep(c - h, .3, c + h, turn + h, w); this.keep(Math.min(c, x) - h, turn - h, Math.max(c, x) + h, turn + h, w); this.keep(x - h, Math.min(turn, d) - h, x + h, Math.max(turn, d) + .1, w); this.goal = [x, d] }
  free(x: number, d: number, w: number, dp: number, gap = 0) {
    const a = x - w / 2, b = x + w / 2, e = d - dp / 2, f = d + dp / 2; if (a < .015 || b > this.W - .015 || e < T + .01 || f > this.D - .015) return false
    const hit = (t: number[]) => a - gap < t[2] - .001 && b + gap > t[0] + .001 && e - gap < t[3] - .001 && f + gap > t[1] + .001
    return !this.taken.some(hit) && (Math.min(w, dp) < .07 || !this.ways.some(hit)) // what hangs flat on a wall stands in nobody's way
  }
  /** Puts something down if there is room: its middle, its turn (quarter turns), its width and depth as seen from its front. */
  put(x: number, d: number, yaw: number, w: number, dp: number, make: () => void, gap = 0) {
    const turned = Math.abs(Math.sin(yaw)) > .5, a = turned ? dp : w, b = turned ? w : dp; if (!this.free(x, d, a, b, gap)) return false
    this.keep(x - a / 2, d - b / 2, x + a / 2, d + b / 2); this.m.at(x, d, yaw); make(); return true
  }
  /** Against a wall, looking into the room; s = metres along it (depth on the sides, x on the back and front), dp deep, `off` the wall. */
  spot(side: Side, s: number, dp: number, off = .02): [number, number, number] { return side === 'L' ? [dp / 2 + off, s, Q] : side === 'R' ? [this.W - dp / 2 - off, s, -Q] : side === 'B' ? [s, this.D - dp / 2 - off, 0] : [s, T + dp / 2 + off, Math.PI] }
  wall(side: Side, s: number, w: number, dp: number, make: () => void, gap = 0, off = .02) { const [x, d, a] = this.spot(side, s, dp, off); return this.put(x, d, a, w, dp, make, gap) }
  /** On a wall itself, above or behind what stands there. */
  hang(side: Side, s: number, make: () => void, w = 0) { if (this.glass?.[0] === side && s < this.glass[1] + .3) return; if (w) { const [x, d] = this.spot(side, s, .03, 0), a = side === 'L' || side === 'R'; this.keep(x - (a ? .015 : w / 2), d - (a ? w / 2 : .015), x + (a ? .015 : w / 2), d + (a ? w / 2 : .015)) }  this.m.at(...this.spot(side, s, 0, side === 'F' ? 0 : .002)); make() }
  /** Fills a wall from a to b with pieces about w wide. */
  *line(side: Side, a: number, b: number, w: number, dp: number, make: (w: number, i: number) => void) { const n = Math.floor((b - a + .01) / w); if (n < 1) return; const s = Math.min((b - a) / n, w * 1.25); for (let i = 0; i < n; i++) { this.wall(side, a + (b - a) / n * (i + .5), s - .002, dp, () => make(s - .002, i)); yield } }
  /** The longest free stretch of a wall for things dp deep. */
  stretch(side: Side, dp: number, off = .02): [number, number] {
    const flank = side === 'L' || side === 'R', end = flank ? this.D : this.W; let best: [number, number] = [0, 0], a = -1
    for (let s = .05; s <= end + .1; s += .1) { const [x, d] = this.spot(side, s, dp, off), ok = s < end - .05 && this.free(x, d, flank ? dp : .1, flank ? .1 : dp); if (ok) { if (a < 0) a = s - .05 } else if (a >= 0) { if (s - .05 - a > best[1] - best[0]) best = [a, s - .05]; a = -1 } }
    return best
  }
  /** The same for tall things: not right behind the shop window. */
  tall(side: Side, dp: number): [number, number] { const { px, pitch, lo, hi, n, y0 } = this.rec.bays, [a, b] = this.stretch(side, dp), near = side === 'L' ? px + lo * pitch : this.W - px - (n - 1 + hi) * pitch; return [n && y0 < 1.3 && near < .7 ? Math.max(a, Math.min(1.2, this.D * .25)) : a, b] }
  /** The side walls, by which is further from the door. */
  get far(): Side { return this.right ? 'L' : 'R' }
  get near(): Side { return this.right ? 'R' : 'L' }
}

// ---- pieces shared by many trades
export const face = (p: Plan): Front => { const { l, r } = p, k = r(), wood = { face: l.wood, faceMat: MAT.wood }; return { top: k < .35 ? 0xe6e2d8 : k < .7 ? l.wood : 0x2f3032, topMat: k < .35 ? MAT.marble : k < .7 ? MAT.wood : MAT.gloss, ...pick(r, [{ face: l.wood, faceMat: MAT.slats }, l.accentMat === MAT.brick ? wood : { face: l.accent, faceMat: l.accentMat }, wood, { face: mix(l.wall, l.accent, .7), faceMat: MAT.paint }]) } }
export const steelRack: Rack = { frame: 0xd9d8d2, mat: MAT.metal, back: 0xe4e2da, board: 0xdddcd6, boardMat: MAT.metal }
export const rack = (p: Plan): Rack => { const { l } = p, k = l.style % 3; return k === 0 ? { frame: l.wood, mat: MAT.wood, back: tone(l.wood, .8), board: l.wood, boardMat: MAT.wood } : k === 1 ? { frame: 0xe8e6e0, mat: MAT.paint, back: 0xdedcd5, board: 0xe8e6e0, boardMat: MAT.paint } : { frame: 0x2a2b2d, mat: MAT.metal, back: tone(l.wall, .9), board: l.wood, boardMat: MAT.wood } }
export interface Served { wall: Side; at: number; wide: number; side: boolean; /** depth of the counter's middle */ d: number }
/** A counter with staff behind it: across the back, facing the door, or along the wall away from the door; and the way to it. */
export function service(p: Plan, o: { front: Front; back: 'cups' | 'spirits' | 'shelf' | 'none'; goods?: Goods[]; side?: boolean; most?: number; things?: (w: number, h: number) => void }): Served {
  const { m, W, D, r, l } = p, bb = o.back === 'none' ? 0 : .58, off = bb + .85, deep = .62, whole = off + deep, h = o.front.h ?? 1.02
  const side = p.glass?.[0] !== p.far && ((o.side ?? r() < .5) && W > whole + 2.2 && D > 4.2 || D < whole + 2.1 && W > whole + 1.9), wide = Math.min(side ? D - 1.9 : W - .95, o.most ?? 6), wall: Side = side ? p.far : 'B'
  if (wide < 1.1 || !side && D < whole + 1.2) { // no room for that: a small desk in the far corner
    const w = Math.min(1.2, W - 1), x = p.right ? w / 2 + .05 : W - w / 2 - .05, d = D - 1; p.way(x, d - .85); p.keep(x - w / 2, d - .3, x + w / 2, D); m.at(x, d); F.counter(m, w, o.front, .5); F.till(m, 0, h); return { wall: 'B', at: x, wide: w, side: false, d }
  }
  const s = side ? 1.6 + wide / 2 + Math.min(.3, D - 1.9 - wide) : p.right ? .03 + wide / 2 : W - .03 - wide / 2, [x, d, yaw] = p.spot(wall, s, deep, off)
  if (side) { const lane = p.far === 'L' ? whole + .48 : W - whole - .48; p.way(lane, Math.min(D - .5, s), 1.35); p.keep(lane - HALF, 1.2, lane + HALF, s + wide / 2) } else { const e = d - deep / 2 - .48; p.way(Math.min(Math.max(p.door.c, x - wide / 2 + .5), x + wide / 2 - .5), e, Math.max(e, .5)); p.keep(x - wide / 2, e - HALF, x + wide / 2, e + HALF) }
  p.put(x, d, yaw, wide, deep, () => { F.counter(m, wide, o.front, deep); o.things?.(wide, h) }); if (side) p.keep(p.far === 'L' ? 0 : W - off, s - wide / 2, p.far === 'L' ? off : W, s + wide / 2); else p.keep(x - wide / 2, D - off, x + wide / 2, D)
  if (bb) { m.at(...p.spot(wall, s, bb, .01)); if (o.back === 'shelf') F.shelves(m, r, wide, 2.1, .4, 5, rack(p), o.goods ?? ['packs']); else F.backbar(m, r, wide, o.front, l.wood, o.back as 'cups' | 'spirits', p.H - .5) }
  return { wall, at: s, wide, side, d }
}
const LIT = 'fastfood noodle grocery supermarket pharmacy bank laundry liquor electronics travel clinic gym goods hardware cannabis'.split(' ')
/** The shop's own name (or a common word) as a real sign on a wall: a lit box, or letters on a board under small lamps. Too long to be read from the door: no sign. */
export function title(p: Plan, side: Side, s: number, y: number, h: number, most: number, word?: string) {
  const { m, l } = p, t = p.name ?? (word ? p.words[word] : undefined); if (!t) return false
  const end = side === 'L' || side === 'R' ? p.D : p.W, w = Math.min(h * t.w / t.h, most - .35, end - .5), tall = w * t.h / t.w, lit = LIT.includes(p.rec.kind); y = Math.min(y, p.H - tall - .26); if (tall < .24 || y < 1.7) return false
  s = Math.min(Math.max(s, w / 2 + .2), end - w / 2 - .2)
  p.hang(side, s, () => {
    const [c, k] = lit ? [l.accentMat === MAT.paint && side !== 'B' ? l.accent : [0x1d2023, 0xf2f0ea, l.seat][l.style % 3], MAT.gloss] : l.style % 3 === 0 ? [l.wood, MAT.wood] : [l.style % 3 === 1 ? BLACK : 0xefece4, MAT.paint], d = lit ? .11 : .035
    m.cube(0, y - .07, d / 2, w + .3, tall + .14, d, c, k, 'k'); if (lit) m.param = 235; m.text(t, 0, y, d + .004, tall, c, w); m.param = 128
    if (!lit) for (let i = 0, n = w > 1.6 ? 3 : 2; i < n; i++) { const x = (i - (n - 1) / 2) * w / n * 1.1; m.bar([x, y + tall + .12, 0], [x, y + tall + .16, .26], .015, BLACK); m.lathe(x, .28, y + tall + .06, [[.045, 0], [.035, .09]], 8, BLACK, MAT.gloss); m.param = 150; m.panel(x, y + tall + .058, .28, .05, .002, l.light, MAT.lamp); m.param = 128 }
  })
  return true
}
/** The wall behind the counter: menu boards, and the shop's sign above or beside them. */
export function behind(p: Plan, s: Served, boards: string[], h: number, frame: number, ground: number, least = 2.05) {
  const { m, H, words } = p, bw = h * .77 + .08, n = H > least + h * .8 ? Math.min(boards.length, Math.max(1, Math.floor((s.wide - (p.name && H < least + h + .9 ? 1.9 : 0)) / bw))) : 0, y = Math.min(least + .08, H - h - .15); let off = 0
  if (!n) { title(p, s.wall, s.at, Math.min(2.15, H - .8), .5, s.wide); return }
  if (!(H > least + h + .9 && title(p, s.wall, s.at, y + h + .16, .6, Math.min(s.wide, 4.5))) && s.wide > n * bw + 1.2) { const room = s.wide - n * bw, e = p.right || s.side ? 1 : -1; if (title(p, s.wall, s.at - e * (s.wide / 2 - room / 2), y + h * .3, .5, Math.min(room - .1, 3))) off = e * room / 2 }
  p.hang(s.wall, s.at + off, () => F.menuBoard(m, boards.slice(0, n).map(k => words[k]), y, .05, h, frame, ground))
}
/** A table with its chairs. `along`: the chairs face each other across the room instead of along it. */
export function set(p: Plan, x: number, d: number, seats: 2 | 4, along: boolean, what: string, style: number, top: [number, number], round = false, gap = .28) {
  const { m, r, l } = p, w = round ? .72 : seats === 2 ? .66 : 1.18, dp = round ? .72 : .68, yaw = along ? Q : 0, reach = dp / 2 + .28
  return p.put(x, d, yaw, w, dp + 1.0, () => {
    F.table(m, w, dp, round ? 2 : seats === 2 ? 0 : 1, top[0], top[1], l.metal === BRASS ? BLACK : l.metal); m.block(w, dp, .74); const at: [number, number][] = seats === 2 ? [[0, reach], [0, -reach]] : [[-.3, reach], [.3, reach], [-.3, -reach], [.3, -reach]]
    F.laid(m, r, what, w, at); const spots = at.map(([sx, sz]) => [...m.spot(sx, sz), sz])
    for (const [cx, cd, sz] of spots) { const out = Math.sign(sz) * (r() < .22 ? .05 + r() * .1 : r() * .04), t = (r() - .5) * (r() < .2 ? .95 : .42); m.at(Math.min(Math.max(cx + Math.sin(yaw) * out, .3), p.W - .3), Math.min(Math.max(cd - Math.cos(yaw) * out, T + .32), p.D - .3), yaw + (sz > 0 ? Math.PI : 0) + t); F.chair(m, style, style === 2 ? l.shade : l.wood, l.seat); m.block(.42, .42, .8) }
  }, gap)
}
/** Tables over whatever floor is left between d0 and d1: along the free wall first, then rows. */
export function dining(p: Plan, what: string, o: { d0: number; d1: number; round?: boolean; four?: number }) {
  const { m, r, l, W } = p, style = l.style % 5, top: [number, number] = pick(r, [[l.wood, MAT.wood], [0xe6e2d8, MAT.marble], [tone(l.wood, .8), MAT.wood], [0xeceae4, MAT.gloss]])
  const long = (s: Side) => { const [a, b] = p.stretch(s, 1.5); return b - a }, side = long(p.near) > 2 ? p.near : p.far, [a0, b0] = p.stretch(side, 1.5), a = Math.max(a0, o.d0), b = Math.min(b0, o.d1), inward = side === 'L' ? 1 : -1
  if (b - a > 1.9 && (what === 'fast' || r() < .35)) { // booths: benches face each other along the wall
    const n = Math.floor((b - a) / 1.75); for (let i = 0; i < n; i++) { const s = a + (b - a) / n * (i + .5), [x] = p.spot(side, s, 1.15); p.put(x, s, 0, 1.15, 1.7, () => { for (const t of [0, Math.PI]) { m.at(x, s + (t ? -.6 : .6), t); F.booth(m, 1.15, l.seat, l.wood) } m.at(x, s); F.table(m, 1.1, .56, 1, top[0], top[1]); m.block(1.1, .56, .74); F.laid(m, r, what, 1.1, [[-.25, .45], [.25, .45], [-.25, -.45], [.25, -.45]]) }) }
  } else if (b - a > 1.9) { // one long bench, small tables, a chair across
    const n = Math.floor((b - a) / 1.05), [x, , yaw] = p.spot(side, 0, .54); m.at(x, (a + b) / 2, yaw); F.booth(m, b - a, l.seat, l.wood); p.keep(x - .27, a, x + .27, b)
    for (let i = 0; i < n; i++) { const s = a + (b - a) / n * (i + .5), tx = x + inward * .62; const lay = (chair: boolean) => () => { m.at(tx, s, Q); F.table(m, .62, .62, 0, top[0], top[1], BLACK); m.block(.62, .62, .74); F.laid(m, r, what, .62, [[0, .42], [0, -.42]]); if (chair) { m.at(tx + inward * (.56 + r() * r() * .16), s, -inward * Q + (r() - .5) * .6); F.chair(m, style, style === 2 ? l.shade : l.wood, l.seat); m.block(.42, .42, .8) } }; if (!p.put(tx + inward * .28, s, Q, .62, 1.15, lay(true))) p.put(tx, s, Q, .62, .6, lay(false)) }
  }
  const roomy = W * p.D > 60 ? .5 : .15
  for (let d = o.d0 + .85; d < o.d1 - .6; d += .25) for (let x = .85; x < W - .7; x += .2) { const four = r() < (o.four ?? .35), round = !!o.round && !four, gap = .28 + r() * roomy; if (!set(p, x, d, four ? 4 : 2, r() < .3, what, style, top, round, gap)) set(p, x, d, 2, true, what, style, top, round, gap) }
}
/** Stools at a shelf along the window. */
export function windowBar(p: Plan) {
  const { m, r, l } = p, [a, b] = p.stretch('F', .95), w = b - a - .06, x = (a + b) / 2, n = Math.floor(w / .62); if (w < 1.15 || !p.rec.bays.n) return
  p.put(x, T + .5, Math.PI, w, .95, () => {
    m.at(x, T + .19, Math.PI); m.soft(0, 1.0, 0, w, .045, .34, .008, l.wood, MAT.wood); m.block(w, .34, 1.05); for (const s of [-1, 1]) m.cube(s * (w / 2 - .06), .75, 0, .04, .25, .25, BLACK, MAT.metal)
    for (let i = 0; i < n; i++) { const q = x + (i - (n - 1) / 2) * w / n; m.at(q, T + .64 + r() * .06, 0); F.stool(m, .74, l.metal, l.seat, l.style % 2 > 0); m.block(.3, .3, .74); if (r() < .4) { m.at(q, T + .19, 0, 1.045); F.laid(m, r, 'cafe', .4, [[0, 0]], 0) } }
  })
}
export function plants(p: Plan, n: number) { for (let i = 0, t = 0; i < n && t < 14; t++) { const side = pick(p.r, ['L', 'R', 'B', 'F'] as const), [a, b] = p.stretch(side, .45), end = p.r() < .5; if (b - a > .45 && p.wall(side, end ? a + .23 : b - .23, .42, .42, () => F.plant(p.m, p.r, 1.1 + p.r() * .7, pick(p.r, [0xe4e0d6, 0x2f3032, 0xb0693f, 0x55685f])))) i++ } }
const flat = (p: Plan, side: Side, s: number, w: number) => { const [x, d] = p.spot(side, s, .04), a = side === 'L' || side === 'R'; return p.free(x, d, a ? .04 : w, a ? w : .04) } // is this piece of wall still bare?
export function art(p: Plan, side: Side, a: number, b: number, y = 1.35) { const { r } = p; for (let s = a + .3; s < b - .4;) { const w = .4 + r() * .7, h = Math.min(w * (.7 + r() * .7), p.H - y - .3); if (s + w > b || h < .25) break; if (flat(p, side, s + w / 2, w)) p.hang(side, s + w / 2, () => F.picture(p.m, r, w, h, y + (r() - .5) * .1), w); s += w + .3 + r() * .8 } }
/** A closed door further in: to the washrooms, the staff or the way out. */
export function backDoor(p: Plan, word = 'WASHROOMS', exit = false) { const { m, l } = p, e = p.right ? p.W - .62 : .62; for (const [side, s] of [['B', e], ['B', p.W - e], [p.near, p.D - .65]] as [Side, number][]) if (p.wall(side, s, .95, .7, () => { }, 0, 0)) { p.hang(side, s, () => F.door(m, .86, 2.05, tone(l.trim, .92), l.trim, p.words[exit ? 'EXIT' : word], exit)); return } }
/** Rug, sofa, low table: 2.6 m along a wall, 2.3 m into the room. */
export function lounge(p: Plan, sides: Side[], w0: number) {
  const { m, r, l } = p; for (const side of sides) { const [a, b] = p.stretch(side, 2.3), w = Math.min(w0, b - a - .2), s = (a + b) / 2; if (w < 1.2) continue
    if (p.wall(side, s, Math.min(b - a, 2.6), 2.3, () => { const [x, d, y] = p.spot(side, s, .85), rug = p.spot(side, s, 2, .15); m.at(rug[0], rug[1], y, .006); mat(m, r, Math.min(2.5, b - a - .1), 2, pick(r, [0x7a3a34, 0x3f5148, 0x53647a, 0xb8a58a])); m.at(x, d, y); F.sofa(m, w, l.seat, l.wood); m.at(...m.spot(0, .95), y); coffee(m, r, l.wood) })) return true }
  return false
}
export function mat(m: Maker, r: Rng, w: number, d: number, c: number) { m.param = 60 + Math.floor(r() * 140); m.quad([-w / 2, 0, d / 2], [w / 2, 0, d / 2], [w / 2, 0, -d / 2], [-w / 2, 0, -d / 2], c, MAT.rug, [0, 0, 1, 0, 1, 1, 0, 1]); m.param = 128 }
export function coffee(m: Maker, r: Rng, wood: number) { F.table(m, .9, .5, 1, wood, MAT.wood, wood, .4); m.block(.9, .5, .4); m.small(() => { for (let i = 0; i < 3; i++) m.cube(-.2 + (r() - .5) * .1, .4 + i * .02, 0, .2, .019, .27, pick(r, [0x23405a, 0x7a2f2a, 0xe4ddc9, 0xc98b6a]), MAT.gloss); m.lathe(.28, .05, .4, [[.04, 0], [.06, .1], [.03, .18]], 10, pick(r, [0xe4ddc9, 0x2f5d6b]), MAT.gloss) }) }
export { STEEL }
/** Side walls that would stay bare get what such rooms have: pictures, a radiator, notices, coat hooks, a clock, an air grille. Flat, so that a way along the wall stays free. */
export function dress(p: Plan) {
  const { m, r, l, H, words } = p, k = p.rec.kind, food = 'cafe bakery restaurant noodle bar fastfood'.includes(k), work = 'office offices hall clinic travel bank library'.includes(k), plain = 'offices flats hotel hall bank library'.includes(k) // no coats and radiators in a lobby
  let noted = false; for (const side of ['L', 'R'] as Side[]) for (let i = 0, last = -1; i < 7; i++) {
    const [a, b] = p.stretch(side, .06), room = b - a; if (room < 1.3) break; let pickd = Math.floor(r() * 5); if (plain && pickd % 2) pickd = 0; if (pickd === last) pickd = plain ? (pickd + 2) % 6 : (pickd + 1) % 5; if (pickd === 2 && noted) pickd = last ? 0 : 4; noted ||= pickd === 2; last = pickd
    const w = [Math.min(room - .4, 1.1 + r() * .5), 1.1, .75, 1.15, .7][pickd], at = a + (i % 2 ? room - w / 2 - .25 : w / 2 + .25)
    p.hang(side, at, () => {
      if (pickd === 0 || pickd === 4) F.picture(m, r, w, pickd ? w * 1.35 : w * .66, pickd ? 1.05 : 1.25)
      else if (pickd === 1) { m.box(-.55, .55, .14, .72, 0, .06, WHITE, MAT.gloss, 'k'); for (let q = -5; q <= 5; q++) m.box(q * .1 - .012, q * .1 + .012, .17, .69, .06, .068, 0xe2e0da, MAT.gloss, 'ktb'); m.bar([.6, 0, .03], [.6, .2, .03], .02, STEEL); if (H > 2.6) F.picture(m, r, .7, .5, 1.45) }
      else if (pickd === 2) { if (work || food) F.menuBoard(m, [words[work ? '#notice' : pick(r, ['#hours', '#notice'])]], 1.3, .02, .78, l.wood, work ? 0xe9e2cf : 0x24282a); else if (plain) F.picture(m, r, .75, 1, 1.1); else F.mirror(m, .6, 1.5, .35, l.wood) }
      else { m.box(-.55, .55, 1.62, 1.72, 0, .02, l.wood, MAT.wood, 'k'); for (let q = -2; q <= 2; q++) m.bar([q * .22, 1.67, .02], [q * .22, 1.69, .06], .016, l.metal, MAT.metal); if (food || work) for (const q of [-1, 1]) if (r() < .7) m.soft(q * .22, .78, .04, .3, .88, .06, .025, pick(r, [0x2a2b2d, 0x3a4a5a, 0x5a4a3a, 0x4a5a48]), MAT.fabric) }
    }, w + .3)
  }
  if (H > 2.7) { p.hang(p.far, p.D * .45, () => { m.cube(0, H - .42, .01, .62, .26, .02, tone(l.trim, .95), MAT.paint, 'k'); for (let q = 0; q < 5; q++) m.cube(0, H - .395 + q * .046, .021, .56, .02, .006, tone(l.trim, .6), MAT.paint, 'k') })
    const [a, b] = p.stretch(p.near, .06), [c, d] = p.stretch('B', .06); if ((work || food) && Math.max(b - a, d - c) > .5) p.hang(b - a > .5 ? p.near : 'B', b - a > .5 ? (a + b) / 2 : (c + d) / 2, () => { F.ring(m, 0, 2.3 < H - .3 ? 2.28 : H - .35, .03, .15, 0, WHITE, MAT.paint); F.ring(m, 0, 2.3 < H - .3 ? 2.28 : H - .35, .035, .165, .145, BLACK, MAT.gloss); const y = 2.3 < H - .3 ? 2.28 : H - .35; m.bar([0, y, .036], [.05, y + .06, .036], .012, BLACK, MAT.paint); m.bar([0, y, .037], [-.03, y + .11, .037], .008, BLACK, MAT.paint) }) }
}
