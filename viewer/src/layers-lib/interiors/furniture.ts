import { MAT, type Maker } from './maker'
import type { Lettering } from './text'
// Things that stand in rooms, each in its own frame: x to its right, y up, z to its front, on the floor at (0, 0). Sizes are those of the real things.
export type Rng = () => number
type V3 = [number, number, number]
export const pick = <T>(r: Rng, a: readonly T[]) => a[Math.floor(r() * a.length)]
export const mix = (a: number, b: number, t: number) => { const f = (s: number) => Math.round((a >> s & 255) + ((b >> s & 255) - (a >> s & 255)) * t) << s; return f(16) | f(8) | f(0) }
export const tone = (c: number, k: number) => { const f = (s: number) => Math.min(255, Math.max(0, Math.round((c >> s & 255) * k))) << s; return f(16) | f(8) | f(0) }
export const WOODS = [0x9a6b40, 0xb98a58, 0x6d4527, 0x4a2f1e, 0xc9a677, 0x7d5232], STEEL = 0xb9bdc0, BLACK = 0x1b1b1d, WHITE = 0xf0eee8, CHROME = 0xd4d7d9, BRASS = 0xb08d4c

// ---- seats and tables
export function chair(m: Maker, style: number, wood: number, seat: number) {
  const legs = (x: number, zf: number, zb: number, h: number, w: number, mat: number, splay = 0) => { for (const [a, z] of [[-1, zf], [1, zf], [-1, zb], [1, zb]]) m.bar([a * (x + splay), 0, z + Math.sign(z) * splay], [a * x, h, z], w, wood, mat) }
  if (style === 0) { // bentwood
    m.lathe(0, 0, .43, [[.19, 0], [.205, .015], [.2, .035]], 10, wood, MAT.wood); legs(.14, .14, -.13, .43, .028, MAT.wood, .035)
    const p: V3[] = [[-.17, .45, -.13], [-.17, .72, -.18], [-.1, .86, -.2], [.1, .86, -.2], [.17, .72, -.18], [.17, .45, -.13]]; for (let i = 0; i < 5; i++) m.bar(p[i], p[i + 1], .026, wood, MAT.wood)
    for (const s of [-1, 1]) m.bar([s * .08, .45, -.15], [s * .05, .84, -.195], .016, wood, MAT.wood)
  } else if (style === 1) { // slat back
    m.soft(0, .42, .01, .42, .045, .41, .015, seat, seat === wood ? MAT.wood : MAT.fabric); legs(.18, .18, -.17, .42, .035, MAT.wood)
    for (const a of [-.18, .18]) m.bar([a, .42, -.17], [a, .88, -.23], .035, wood, MAT.wood); for (const y of [.58, .7, .82]) m.box(-.17, .17, y, y + .055, -.225 + (.82 - y) * .1, -.205 + (.82 - y) * .1, wood, MAT.wood, '')
  } else if (style === 2) { // pressed steel
    m.soft(0, .43, 0, .37, .03, .36, .012, wood, MAT.metal); legs(.15, .15, -.15, .44, .03, MAT.metal, .05)
    for (const a of [-.16, .16]) m.bar([a, .45, -.17], [a, .82, -.22], .025, wood, MAT.metal); m.soft(0, .7, -.215, .35, .14, .02, .009, wood, MAT.metal); m.box(-.05, .05, .45, .72, -.215, -.2, wood, MAT.metal, 'tb')
  } else if (style === 3) { // upholstered
    m.soft(0, .37, .01, .43, .1, .43, .035, seat); m.soft(0, .46, -.19, .41, .38, .07, .03, seat); legs(.17, .16, -.17, .4, .035, MAT.wood, .015)
  } else { // moulded shell on dowels
    m.soft(0, .42, .02, .44, .05, .42, .024, seat, MAT.gloss); m.soft(0, .5, -.19, .42, .33, .04, .02, seat, MAT.gloss); m.box(-.12, .12, .45, .53, -.2, -.17, seat, MAT.gloss, 'tb'); legs(.13, .13, -.13, .43, .026, MAT.wood, .07)
  }
}
export function stool(m: Maker, h: number, metal: number, seat: number, back = false) {
  m.lathe(0, 0, h - .06, [[.16, 0], [.175, .02], [.17, .06]], 10, seat, MAT.fabric)
  for (let i = 0; i < 4; i++) {
    const a = i * Math.PI / 2 + .785, b = a + Math.PI / 2; m.bar([Math.cos(a) * .2, 0, Math.sin(a) * .2], [Math.cos(a) * .13, h - .05, Math.sin(a) * .13], .025, metal)
    m.bar([Math.cos(a) * .175, h * .35, Math.sin(a) * .175], [Math.cos(b) * .175, h * .35, Math.sin(b) * .175], .015, metal)
  }
  if (back) { for (const x of [-.13, .13]) m.bar([x, h - .03, -.13], [x, h + .28, -.18], .02, metal); m.soft(0, h + .16, -.18, .32, .16, .04, .018, seat) }
}
export function table(m: Maker, w: number, d: number, style: number, top: number, mat: number, leg = BLACK, h = .74) {
  const lm = leg === BLACK ? MAT.metal : MAT.wood
  if (style === 1) { m.soft(0, h - .035, 0, w, .035, d, .006, top, mat); for (const x of [-1, 1]) for (const z of [-1, 1]) m.cube(x * (w / 2 - .05), 0, z * (d / 2 - .05), .05, h - .035, .05, leg, lm); m.box(-w / 2 + .05, w / 2 - .05, h - .1, h - .035, -d / 2 + .04, d / 2 - .04, leg, lm, 'tb'); return }
  if (style === 0) m.soft(0, h - .03, 0, w, .03, d, .006, top, mat); else { const r = w / 2; m.lathe(0, 0, h - .03, [[r - .01, 0], [r, .008], [r, .024], [r - .006, .03]], 18, top, mat) }
  m.cyl(0, 0, .02, h - .03, .035, 8, leg, MAT.metal); m.lathe(0, 0, 0, [[.23, 0], [.22, .015], [.05, .04]], 10, leg, MAT.metal, false)
}
export const glass = (m: Maker, x: number, z: number, y: number, stem: boolean) => stem ? m.lathe(x, z, y, [[.032, 0], [.005, .008], [.005, .09], [.035, .13], [.03, .19]], 8, 0xc9d3d6, MAT.glassy, false) : m.lathe(x, z, y, [[.03, 0], [.036, .11]], 8, 0xc9d3d6, MAT.glassy, false)
/** What people leave on tables. seats: x, z of each chair from the middle. */
export function laid(m: Maker, r: Rng, what: string, w: number, seats: [number, number][], h = .74) {
  m.small(() => {
    const cup = (x: number, z: number, c = WHITE) => { m.lathe(x, z, h, [[.07, 0], [.075, .012]], 10, c); m.lathe(x, z, h + .012, [[.028, 0], [.04, .035], [.042, .065]], 9, c, MAT.gloss, false); m.lathe(x, z, h + .06, [[.038, 0], [.036, .001]], 9, 0x3b2010, MAT.gloss) }
    if (what === 'cafe') {
      for (const [x, z] of seats) if (r() < .55) cup(x + (r() - .5) * .1, z * .33, pick(r, [WHITE, 0x3f5f5a, 0xc9b79a, 0x2b2b2d]))
      if (r() < .3 && seats[0]) { const [x, z] = seats[0]; laptop(m, x, z * .28, z < 0 ? Math.PI : 0, h) } else if (r() < .4) { m.lathe(w * .2, 0, h, [[.075, 0], [.08, .01]], 10, WHITE); m.gem(w * .2, h + .035, 0, .05, .03, 0xb5793c, MAT.paint) }
      if (r() < .6) { m.lathe(0, 0, h, [[.03, 0], [.035, .05], [.02, .09]], 8, pick(r, [0x8fb0a6, WHITE, 0xc98b6a])); for (let i = 0; i < 4; i++) m.blade(0, h + .08, 0, i * 1.6 + r(), .07, .03, .06, .03, 0x55803f) }
    } else if (what === 'dine' || what === 'fine') {
      for (const [x, z] of seats) {
        const X = x, Z = z * .33, fx = 0, fz = z < 0 ? -1 : 1, put = (o: number, f: number): [number, number] => [X + fz * o - fx * f, Z - fx * o - fz * f] // o to the side, f towards the middle
        m.lathe(X, Z, h, [[.11, 0], [.125, .012]], 14, WHITE); let [a, b] = put(.17, 0); m.cube(a, h, b, Math.abs(fz) > .5 ? .09 : .16, .012, Math.abs(fz) > .5 ? .16 : .09, what === 'fine' ? WHITE : 0x7a2f2a, MAT.fabric)
        ;[a, b] = put(-.16, 0); m.cube(a, h, b, Math.abs(fz) > .5 ? .018 : .18, .006, Math.abs(fz) > .5 ? .18 : .018, STEEL, MAT.metal); [a, b] = put(-.12, .16); glass(m, a, b, h, what === 'fine')
      }
      m.lathe(0, 0, h, [[.03, 0], [.033, .06]], 8, 0xf6d9a0, MAT.lamp); if (r() < .5) for (const [x, c] of [[.07, WHITE], [.11, 0x33302c]]) m.cyl(x, .05, h, h + .07, .018, 6, c, MAT.gloss)
    } else if (what === 'noodle') {
      for (const [x, z] of seats) if (r() < .5) { m.lathe(x, z * .33, h, [[.05, 0], [.1, .05], [.105, .07]], 12, pick(r, [0x1d1d1f, WHITE, 0x7f1f1a]), MAT.gloss, false); m.lathe(x, z * .33, h + .055, [[.098, 0], [.09, .002]], 12, 0xb06a2c, MAT.gloss) }
      m.cyl(-.06, 0, h, h + .11, .03, 8, 0x33241a, MAT.gloss); for (let i = 0; i < 5; i++) m.bar([-.06 + (r() - .5) * .03, h + .08, 0], [-.06 + (r() - .5) * .07, h + .21, (r() - .5) * .04], .006, 0xb98a58, MAT.wood)
      m.cyl(.04, .02, h, h + .13, .022, 7, 0x2a0e08, MAT.gloss); m.cyl(.04, .02, h + .13, h + .16, .012, 6, 0xb3231b, MAT.gloss); m.cyl(.1, 0, h, h + .14, .025, 7, 0xb3231b, MAT.gloss, .02); m.cube(0, h, -.09, .14, .09, .08, STEEL, MAT.metal)
    } else if (what === 'fast') {
      for (const [x, z] of seats) if (r() < .45) { const X = x * .9, Z = z * .3; m.cube(X, h, Z, .34, .015, .25, pick(r, [0x7a2f2a, 0x4a3a2c]), MAT.gloss); m.cyl(X + .1, Z, h + .015, h + .14, .032, 8, pick(r, [WHITE, 0xd8322a, 0xe8b030]), MAT.gloss, .04); m.cube(X - .07, h + .015, Z, .12, .06, .12, 0xd9b98a) }
      m.cube(0, h, 0, .12, .1, .08, 0x2c2c2e, MAT.gloss)
    } else if (what === 'bar') for (const [x, z] of seats) if (r() < .6) glass(m, x + (r() - .5) * .1, z * .33, h, r() < .4)
  })
}
export function laptop(m: Maker, x: number, z: number, a: number, y: number, c = 0xb4b7ba) { // its user sits towards angle a
  const s = Math.sin(a), k = Math.cos(a), f = (u: number, v: number, w: number): V3 => [x + u * k + w * s, y + v, z - u * s + w * k]
  m.quad(f(-.16, .015, .11), f(.16, .015, .11), f(.16, .015, -.11), f(-.16, .015, -.11), c, MAT.metal); m.quad(f(-.13, .017, .02), f(.13, .017, .02), f(.13, .017, -.08), f(-.13, .017, -.08), 0x2a2b2d, MAT.gloss)
  m.quad(f(-.16, .015, -.11), f(.16, .015, -.11), f(.16, .22, -.17), f(-.16, .22, -.17), 0x9fc0dd, MAT.screen, [0, 0, 1, 0, 1, 1, 0, 1]); m.quad(f(.16, .015, -.115), f(-.16, .015, -.115), f(-.16, .22, -.175), f(.16, .22, -.175), c, MAT.metal)
}
export function sofa(m: Maker, w: number, c: number, leg: number, deep = .85) {
  const n = Math.max(1, Math.round((w - .3) / .7)), s = (w - .34) / n
  m.soft(0, .12, 0, w, .22, deep, .04, c); m.soft(0, .3, -deep / 2 + .11, w, .5, .2, .07, c); for (const x of [-1, 1]) m.soft(x * (w / 2 - .09), .3, .02, .17, .28, deep - .05, .06, c)
  for (let i = 0; i < n; i++) { const x = -w / 2 + .17 + s * (i + .5); m.soft(x, .33, .08, s - .01, .15, deep - .28, .05, tone(c, 1.06)); m.soft(x, .45, -deep / 2 + .27, s - .02, .36, .16, .07, tone(c, 1.04)) }
  for (const x of [-1, 1]) for (const z of [-1, 1]) m.cube(x * (w / 2 - .08), 0, z * (deep / 2 - .08), .045, .13, .045, leg, MAT.wood)
  m.block(w, deep, .8)
}
export function armchair(m: Maker, c: number, leg: number, style = 0) {
  if (style) { m.soft(0, .28, .04, .56, .14, .56, .05, c); m.soft(0, .4, -.24, .56, .42, .14, .06, c); for (const x of [-.32, .32]) { m.bar([x, 0, .28], [x, .56, .26], .035, leg, MAT.wood); m.bar([x, 0, -.3], [x, .56, -.26], .035, leg, MAT.wood); m.box(x - .03, x + .03, .55, .58, -.3, .32, leg, MAT.wood, ''); m.bar([x, .27, .27], [x, .27, -.27], .035, leg, MAT.wood) } }
  else { m.soft(0, .16, .02, .8, .18, .74, .05, c); m.soft(0, .3, -.27, .8, .5, .18, .08, c); for (const x of [-.32, .32]) m.soft(x, .3, .04, .16, .27, .66, .06, c); m.soft(0, .32, .08, .48, .14, .54, .06, tone(c, 1.07)); for (const x of [-.33, .33]) for (const z of [-.28, .32]) m.bar([x * 1.06, 0, z * 1.06], [x, .17, z], .035, leg, MAT.wood) }
  m.block(.78, .74, .8)
}
export function booth(m: Maker, w: number, c: number, base: number) { // bench along a wall, its back at -z
  m.box(-w / 2, w / 2, 0, .3, -.3, .22, base, MAT.wood); m.box(-w / 2, w / 2, .3, 1.02, -.3, -.22, base, MAT.wood, 'k'); const n = Math.max(1, Math.round(w / .55)), s = w / n
  for (let i = 0; i < n; i++) { const x = -w / 2 + s * (i + .5); m.soft(x, .3, .02, s - .004, .16, .46, .05, c); m.soft(x, .47, -.17, s - .004, .5, .11, .045, c) }
  m.block(w, .54, 1, 0, -.04)
}
export function bench(m: Maker, w: number, c: number, mat: number = MAT.wood) { m.soft(0, .4, 0, w, .06, .36, .015, c, mat); for (const x of [-w / 2 + .15, w / 2 - .15]) m.cube(x, 0, 0, .05, .4, .3, BLACK, MAT.metal); m.block(w, .36, .46) }

// ---- goods. Equal things side by side are one box; the shader parts it into items and prints their labels.
const PACKS = [0xc8102e, 0xe8b030, 0x1f5aa6, 0x2f7d46, 0xf1efe8, 0xe86a10, 0x5b3a83, 0x8fc0d8, 0xd66a8a, 0x3a2418, 0xf4e07a, 0x17805f], CLOTHS = [0x23262b, 0xd9d2c4, 0x53647a, 0x7a3a34, 0x8a8f7a, 0xe9e4da, 0xb58a5a, 0x2f4a4a, 0x9aa5ad, 0xc7a9a0]
const SETS = {
  packs: PACKS, cans: PACKS, toys: PACKS, bags: PACKS, folded: CLOTHS, books: [0x7a2f2a, 0x23405a, 0x2f4a35, 0xd8cfb8, 0x8a6a3a, 0x3a3038, 0xb9a27a, 0x4d6a78, 0xa8452e, 0x1f2326, 0xe4ddc9, 0x6b5a7a], bottles: [0x3a6a3a, 0xc98a3a, 0xd8e4e6, 0x7a2a1a, 0x2a4a6a, 0xe8d9a0], wine: [0x16241a, 0x1a1418, 0x24301c, 0xc9b878, 0x2a1216],
  pills: [0xf4f5f3, 0xcfe3ee, 0x2f77b5, 0xf1efe8, 0x4a9a7a, 0xe8b030, 0xd8574a, 0xf4f5f3], shoes: [0xf1efe8, 0x1b1b1d, 0x9a6b40, 0xc8102e, 0x53647a, 0xd9d2c4], bread: [0xb5793c, 0xc98f4e, 0x8a5426, 0xd9a866], tins: [0xf1efe8, 0xc8102e, 0x1f5aa6, 0x2b2d30, 0xe8b030], jars: [0xc98a3a, 0x7a2a1a, 0xd9c27a, 0x4a5a2a], linen: [0xf0eee8, 0xd9d2c4, 0xa9b4b8, 0xc7a9a0, 0x5f7a7a],
}
export type Goods = keyof typeof SETS
const PATTERN: Partial<Record<Goods, number>> = { books: 1, bottles: 2, wine: 2, jars: 2, cans: 2, folded: 3, linen: 3, bread: 4, shoes: 4 }
/** One shelf's worth from x0 to x1, standing at y with its front at z. From afar it is a painted panel, close by the things themselves stand before it. */
export function stock(m: Maker, r: Rng, x0: number, x1: number, y: number, z: number, deep: number, high: number, what: Goods, full = .92) {
  const set = SETS[what]
  m.param = (PATTERN[what] ?? 0) * 16 + Math.floor(r() * 16); m.panel((x0 + x1) / 2, y, z - Math.min(deep - .012, what === 'folded' || what === 'linen' ? .3 : .21), x1 - x0, high * .82, pick(r, set), MAT.goods, [x0, 0, x1, 0, x1, 1, x0, 1]); m.param = 128
  m.small(() => {
    for (let x = x0 + .01; x < x1 - .05;) {
      const c = pick(r, set), gap = r() > full, left = x1 - x, n = 1 + Math.floor(r() * 4)
      if (what === 'books') {
        if (r() < .05 && left > .22) { for (let k = 0; k < 3; k++) m.cube(x + .1, y + k * .035, z - .09, .2, .033, .15, pick(r, set), MAT.gloss); x += .21; continue }
        const w = Math.min(n * (.022 + r() * .02), left), h = Math.min(high * .95, .17 + r() * .11); m.param = Math.floor(r() * 255); if (!gap) m.box(x, x + w - .001, y, y + h, z - .16, z - .01 - r() * .015, c, MAT.books, 'bk'); x += w
      } else if (what === 'bottles' || what === 'wine' || what === 'jars' || what === 'cans') {
        const tall = what === 'bottles' || what === 'wine', R = what === 'cans' ? .033 : what === 'jars' ? .04 : .036, h = tall ? Math.min(high * .92, .24 + r() * .07) : .118; if (left < R * 2) break
        for (let k = 0; k < n && x + R * 2 <= x1; k++, x += R * 2 + .006) if (!gap) m.lathe(x + R, z - R - .01, y, tall ? [[R, 0], [R, h * .62], [.013, h * .78], [.013, h]] : [[R, 0], [R, h]], tall ? 5 : 6, c, MAT.bottle)
      } else if (what === 'folded' || what === 'linen') {
        const w = Math.min(.26 + r() * .05, left), t = Math.min(.035, high * .9 / (n + 1)); if (!gap && w > .15) for (let k = 0; k <= n; k++) { const q = r() < .6 ? c : pick(r, set), o = r() * .01; if (k === n) m.soft(x + w / 2, y + k * t, z - .15 - o, w - .015, t, .27, .014, q); else m.box(x + .008, x + w - .008, y + k * t, y + k * t + t * .93, z - .285, z - .016 - o, q, MAT.fabric, 'kb') } x += w + .02
      } else if (what === 'shoes') { if (left < .22) break; const boot = r() < .3; if (!gap) for (const k of [0, 1]) shoe(m, x + .06 + k * .1, y, z - .15, c, boot); x += .27 }
      else if (what === 'bread') { const w = .1 + r() * .06; if (left < w) break; for (let k = 0; k < n && x + w <= x1; k++, x += w) if (!gap) m.soft(x + w / 2, y, z - .12, w * .92, .07 + r() * .04, .2, .035, tone(c, .85 + r() * .3), MAT.paint); x += .03 }
      else {
        const w1 = what === 'pills' ? .05 + r() * .04 : what === 'bags' ? .15 + r() * .06 : .07 + r() * .12, h = Math.min(high * .93, what === 'pills' ? .08 + r() * .08 : .12 + r() * .18), k = Math.max(1, Math.min(n, Math.floor(left / w1))), w = Math.min(w1 * k, left), Z = z - .01 - r() * .02
        if (!gap) { m.param = Math.floor(r() * 255); m.quad([x, y, Z], [x + w, y, Z], [x + w, y + h, Z], [x, y + h, Z], c, MAT.label, [0, 0, k, 0, k, 1, 0, 1]); m.box(x, x + w, y, y + h, Z - Math.min(deep - .03, .2), Z, tone(c, .9), MAT.paint, 'fkb') }
        x += w + .012
      }
    }
    m.param = 128
  })
}
/** A shoe pointing at you: its outline from the side, drawn out sideways. 26 triangles. */
export function shoe(m: Maker, x: number, y: number, z: number, c: number, boot = false) {
  const t = boot ? .2 : .1, P: [number, number][] = [[.135, .022], [.128, .055], [.085, .075], [.03, t - .012], [-.03, t], [-.118, t + .004], [-.13, .022]], w = [.026, .034, .038, .034, .03, .03, .034]
  m.box(x - .038, x + .038, y, y + .022, z - .132, z + .138, 0x3a332e, MAT.gloss, 'bt')
  for (let i = 0; i < 6; i++) { const [z0, y0] = P[i], [z1, y1] = P[i + 1], a = w[i], b = w[i + 1]; m.quad([x - a, y + y0, z + z0], [x + a, y + y0, z + z0], [x + b, y + y1, z + z1], [x - b, y + y1, z + z1], i === 4 ? 0x2a2624 : c, MAT.fabric) }
  for (const q of [-1, 1]) for (const [i, j, k, l] of [[0, 1, 2, 6], [2, 3, 4, 6], [4, 5, 5, 6]]) { const v = (n: number): [number, number, number] => [x + q * w[n], y + P[n][1], z + P[n][0]]; q > 0 ? m.quad(v(i), v(l), v(k), v(j), c, MAT.fabric) : m.quad(v(l), v(i), v(j), v(k), c, MAT.fabric) }
}
export interface Rack { frame: number; mat: number; back: number; board: number; boardMat: number }
/** A run of shelves w wide, its front at z = deep / 2. */
export function shelves(m: Maker, r: Rng, w: number, h: number, deep: number, levels: number, k: Rack, what: Goods | Goods[], foot = .12) {
  const bays = Math.max(1, Math.round(w)), s = w / bays, zf = deep / 2, zb = -zf, step = (h - foot) / levels
  m.panel(0, foot, zb + .005, w, h - foot, k.back, k.mat, [0, 0, w, 0, w, h, 0, h])
  for (let i = 0; i <= bays; i++) { const inner = i % bays > 0, t = inner ? .012 : .02, X = Math.min(Math.max(-w / 2 + s * i, -w / 2 + t), w / 2 - t); m.box(X - t, X + t, 0, h - .005, zb, zf - (inner ? .02 : 0), k.frame, k.mat, 'kb') }
  m.box(-w / 2, w / 2, 0, foot, zb, zf - .03, tone(k.frame, .6), k.mat, 'bk')
  for (let l = 0; l <= levels; l++) { const y = foot + step * l; m.box(-w / 2, w / 2, y - (l === levels ? .025 : 0), y + (l === levels ? 0 : .022), zb, zf - (l ? .015 : 0), k.board, k.boardMat, 'klr') }
  for (let l = 0; l < levels; l++) for (let i = 0; i < bays; i++) { const x = -w / 2 + s * i + .025; stock(m, r, x, x + s - .05, foot + step * l + .022, zf - .02, deep - .02, step - .05, Array.isArray(what) ? pick(r, what) : what) }
  m.block(w, deep, h)
}
/** Two-sided shop shelving about (x, d), w long. */
export function gondola(m: Maker, r: Rng, x: number, d: number, yaw: number, w: number, k: Rack, what: Goods | Goods[], h = 1.45, sign?: Lettering, signColour = 0x1f5aa6) {
  const a = Math.sin(yaw) * .22, b = Math.cos(yaw) * .22
  m.at(x + a, d - b, yaw); shelves(m, r, w, h, .42, 4, k, what); m.at(x - a, d + b, yaw + Math.PI); shelves(m, r, w, h, .42, 4, k, what); m.at(x, d, yaw); for (const e of [-1, 1]) m.box(e < 0 ? -w / 2 - .02 : w / 2, e < 0 ? -w / 2 : w / 2 + .02, 0, h + .02, -.43, .43, k.frame, k.mat === MAT.wood ? MAT.wood : MAT.paint, 'b') // the ends are closed
  if (sign) for (const t of [0, Math.PI]) { m.at(x, d, yaw + Math.PI / 2 + t); m.cube(0, h + .05, w / 2 + .01, .5, .24, .02, signColour, MAT.gloss); m.text(sign, 0, h + .1, w / 2 + .022, .14, signColour, .46) }
}
export function fridge(m: Maker, r: Rng, w: number, what: Goods[], c = 0x2a2c2f, head?: Lettering, h = 2.1) {
  const n = Math.max(1, Math.round(w / .72)), s = w / n, zf = .38, l2 = tone(c, 1.5)
  m.box(-w / 2, w / 2, 0, .2, -.4, zf, c, MAT.metal); m.box(-w / 2, w / 2, h - .26, h, -.4, zf, c, MAT.metal); for (const x of [-1, 1]) m.box(x > 0 ? w / 2 - .04 : -w / 2, x > 0 ? w / 2 : -w / 2 + .04, .2, h - .26, -.4, zf, c, MAT.metal, 'tbk')
  m.param = 70; m.panel(0, .2, -.34, w - .08, h - .46, 0xe9f2f6, MAT.lamp); m.param = 128
  for (let l = 0; l < 5; l++) { const y = .22 + l * .32; m.box(-w / 2 + .04, w / 2 - .04, y - .012, y, -.34, .24, 0xd9dde0, MAT.metal, 'lrkb'); for (let i = 0; i < n; i++) stock(m, r, -w / 2 + s * i + .05, -w / 2 + s * (i + 1) - .05, y, .22, .3, .3, pick(r, what), .97) }
  for (let i = 0; i < n; i++) { // the doors: thin frames, the glass itself is left to the mind
    const a = -w / 2 + s * i + .012, b = a + s - .024; for (const [p, q] of [[a, a + .035], [b - .035, b]]) m.box(p, q, .2, h - .26, zf - .02, zf + .02, l2, MAT.metal, 'tbk')
    m.box(a, b, .2, .235, zf - .02, zf + .02, l2, MAT.metal, 'klr'); m.box(a, b, h - .3, h - .26, zf - .02, zf + .02, l2, MAT.metal, 'klr'); m.box(b - .06, b - .035, .8, 1.4, zf + .02, zf + .05, CHROME, MAT.metal, 'k')
  }
  if (head) m.text(head, 0, h - .22, zf + .004, .17, c, w - .2); m.block(w, .8, h)
}
export function produce(m: Maker, r: Rng, w: number, wood: number) { // sloping crates of fruit
  const F = [[0xc8322a, .038], [0x6aa03a, .038], [0xe88a1f, .04], [0xe8c838, .045], [0x7a2a4a, .035], [0x4a7a2a, .05], [0xd8b48a, .045], [0xf0e0a0, .04]], n = Math.max(1, Math.round(w / .5)), s = w / n, d = .34
  m.box(-w / 2, w / 2, 0, .55, -.35, .3, wood, MAT.wood)
  for (let row = 0; row < 2; row++) for (let i = 0; i < n; i++) {
    const [c, q] = pick(r, F), x = -w / 2 + s * (i + .5), y = .55 + row * .22, z = .14 - row * .34
    m.box(x - s / 2 + .01, x + s / 2 - .01, y, y + .14, z + d / 2 - .02, z + d / 2, wood, MAT.wood, 'b'); m.box(x - s / 2 + .01, x - s / 2 + .025, y, y + .16, z - d / 2, z + d / 2, wood, MAT.wood, 'bk'); m.quad([x - s / 2, y + .08, z + d / 2 - .02], [x + s / 2, y + .08, z + d / 2 - .02], [x + s / 2, y + .16, z - d / 2], [x - s / 2, y + .16, z - d / 2], tone(c, .55), MAT.paint)
    m.small(() => { for (let a = -s / 2 + q; a < s / 2 - q; a += q * 1.9) for (let b = d / 2 - .02 - q; b > -d / 2 + q * .5; b -= q * 1.8) m.gem(x + a + (r() - .5) * .01, y + .1 + (d / 2 - b) * .22 + r() * .012, z + b, q, q * .95, tone(c, .85 + r() * .3), MAT.gloss); m.cube(x, y + .02, z + d / 2 + .003, .12, .08, .004, WHITE) })
  }
  m.block(w, .7, .9)
}
export function crates(m: Maker, r: Rng, n: number, c = 0xb98a58) { for (let i = 0; i < n; i++) m.box(-.25, .25, i * .3, i * .3 + .28, -.18, .18, tone(c, .85 + r() * .25), MAT.wood, 'b'); m.block(.5, .36, n * .3) }
export function cartons(m: Maker, r: Rng) { m.cube(0, 0, 0, .48, .36, .38, 0xb08a5c); m.box(-.02, .02, .36, .362, -.19, .19, 0xd9c49a, 0, 'b'); if (r() < .6) m.cube(.05, .36, .02, .36, .28, .3, 0xa87f52); m.block(.5, .4, .6) }

// ---- behind and on counters
export interface Front { top: number; topMat: number; face: number; faceMat: number; h?: number }
/** A counter w long: customers at +z, staff at -z. */
export function counter(m: Maker, w: number, k: Front, deep = .62) {
  const h = k.h ?? 1.02; m.box(-w / 2 + .02, w / 2 - .02, .1, h - .045, -deep / 2 + .02, deep / 2 - .03, k.face, k.faceMat, 'b'); m.box(-w / 2 + .04, w / 2 - .04, 0, .1, -deep / 2 + .04, deep / 2 - .08, BLACK); m.soft(0, h - .045, 0, w, .045, deep, .008, k.top, k.topMat); m.block(w, deep, h)
}
export function till(m: Maker, x: number, y: number, side = 1) { // a tablet on a stand turned to the staff, with a card reader for the customer
  m.cube(x, y, 0, .16, .02, .14, 0xe8e8e6, MAT.gloss); m.bar([x, y + .02, 0], [x, y + .16, .02], .03, 0xd8d8d6, MAT.gloss)
  m.quad([x + .13, y + .12, -.06], [x - .13, y + .12, -.06], [x - .13, y + .28, .05], [x + .13, y + .28, .05], 0x9fd0c0, MAT.screen, [0, 0, 1, 0, 1, 1, 0, 1]); m.quad([x - .13, y + .115, -.05], [x + .13, y + .115, -.05], [x + .13, y + .28, .06], [x - .13, y + .28, .06], 0xe8e8e6, MAT.gloss)
  m.small(() => { m.soft(x + side * .24, y, .16, .08, .03, .15, .01, 0x2a2b2d, MAT.gloss); m.quad([x + side * .24 - .025, y + .031, .15], [x + side * .24 + .025, y + .031, .15], [x + side * .24 + .025, y + .031, .1], [x + side * .24 - .025, y + .031, .1], 0x9fd0c0, MAT.screen, [0, 0, 1, 0, 1, 1, 0, 1]) })
}
export function espresso(m: Maker, r: Rng, x: number, y: number, c = CHROME) {
  m.soft(x, y + .06, 0, .74, .36, .5, .03, c, MAT.metal); m.box(x - .34, x + .34, y, y + .07, -.2, .2, BLACK, MAT.gloss, 'b'); m.box(x - .33, x + .33, y + .1, y + .28, -.262, -.25, 0x222326, MAT.gloss, ''); m.box(x - .35, x + .35, y + .08, y + .1, -.4, -.24, STEEL, MAT.metal, '')
  for (const k of [-.18, .18]) { m.cyl(x + k, -.32, y + .24, y + .31, .04, 8, STEEL); m.bar([x + k, y + .24, -.33], [x + k, y + .22, -.52], .025, BLACK, MAT.gloss) } for (const k of [-.33, .33]) m.bar([x + k, y + .3, -.3], [x + k * .95, y + .1, -.36], .012, CHROME)
  m.small(() => { for (let i = 0; i < 12; i++) m.lathe(x - .29 + (i % 6) * .115, -.08 + Math.floor(i / 6) * .14, y + .42, [[.026, 0], [.04, .06]], 8, r() < .8 ? WHITE : 0x3f5f5a, MAT.gloss, false) })
  m.cube(x + .55, y, -.05, .17, .32, .24, 0x2a2b2d, MAT.gloss); m.lathe(x + .55, -.05, y + .32, [[.05, 0], [.095, .16], [.095, .2]], 9, 0x5a3a22, MAT.glassy)
}
export function pastry(m: Maker, r: Rng, w: number, base: number, baseMat: number, what: 'cakes' | 'deli' | 'ice' | 'jewels' = 'cakes', h = 1.28) { // a glazed case: cabinet, shelves, thin posts, glass roof
  m.box(-w / 2, w / 2, .06, .42, -.34, .34, base, baseMat); m.box(-w / 2 + .03, w / 2 - .03, 0, .06, -.3, .28, BLACK); for (const x of [-1, 1]) for (const z of [-.33, .33]) m.cube(x * (w / 2 - .01), .42, z, .02, h - .44, .02, 0x3a3c3f, MAT.metal, 'tb')
  m.box(-w / 2, w / 2, h - .02, h, -.34, .34, 0x9fb0b4, MAT.glassy, ''); m.box(-w / 2, w / 2, .42, h - .02, -.335, -.325, 0x4a4c4f, MAT.metal, 'tblr'); m.param = 150; m.box(-w / 2 + .05, w / 2 - .05, h - .045, h - .025, .24, .27, 0xfff0d8, MAT.lamp, 'k'); m.param = 128
  for (let l = 0; l < (what === 'jewels' || what === 'ice' ? 1 : 3); l++) {
    const y = .44 + l * .27; m.box(-w / 2 + .02, w / 2 - .02, y - .012, y, -.32, .3 - l * .05, what === 'jewels' ? 0x2b2f3a : 0xe4e6e6, what === 'jewels' ? MAT.fabric : MAT.gloss, 'klr')
    m.small(() => {
      if (what === 'ice') { for (let x = -w / 2 + .12; x < w / 2 - .08; x += .2) for (const z of [-.14, .12]) { m.cube(x, y, z, .18, .14, .24, STEEL, MAT.metal); m.soft(x, y + .12, z, .165, .07, .225, .035, pick(r, [0xf4e6c8, 0x6b4a34, 0xe8a0a8, 0xa8c890, 0xf1efe8, 0xd8574a, 0xe8c070, 0x9a7ab0]), MAT.paint) } return }
      if (what === 'jewels') { for (let x = -w / 2 + .12; x < w / 2 - .08; x += .16) for (const z of [-.14, .1]) { m.soft(x, y, z, .11, .03, .13, .012, 0xe9e4da); m.lathe(x, z, y + .03, [[.025, 0], [.028, .012]], 8, pick(r, [BRASS, CHROME, 0xd8c070]), MAT.metal, false) } return }
      for (let x = -w / 2 + .14; x < w / 2 - .1;) {
        const c = pick(r, what === 'cakes' ? [0xb5793c, 0xc98f4e, 0x5a3420, 0xe8c9a0, 0xd8574a, 0xf1e6d0] : [0xc87a6a, 0xe8b0a0, 0x7aa04a, 0xe8d9a0, 0xb5793c]), k = r()
        if (k < .3 && l < 2) { m.lathe(x + .02, 0, y, [[.1, 0], [.11, .008]], 12, WHITE); m.lathe(x + .02, 0, y + .008, [[.09, 0], [.09, .07]], 12, c, MAT.paint); x += .28; continue }
        m.cube(x, y, 0, .2, .012, .46, k < .6 ? 0x2a2b2d : WHITE, MAT.gloss); for (let z = -.17; z < .2; z += .085) for (const e of [-.05, .05]) if (r() < .85) { const t = tone(c, .85 + r() * .3); k < .65 ? m.soft(x + e, y + .012, z, .085, .05, .07, .024, t, MAT.paint) : m.lathe(x + e, z, y + .012, [[.025, 0], [.036, .035], [.02, .06]], 7, t, MAT.paint) } x += .25
      }
    })
  }
  m.block(w, .68, h)
}
export function backbar(m: Maker, r: Rng, w: number, k: Front, wood: number, what: 'cups' | 'spirits', y1 = 2.1) { // low cabinets with things on them and shelves above; its back to the wall
  counter(m, w, { ...k, h: .92 }, .58); m.panel(0, .92, -.275, w, .55, k.face, k.faceMat === MAT.slats ? MAT.subway : k.faceMat, [0, 0, w, 0, w, .55, 0, .55])
  for (const y of [1.42, 1.8].filter(y => y < y1)) {
    m.box(-w / 2 + .05, w / 2 - .05, y, y + .035, -.28, -.02, wood, MAT.wood, 'k'); for (let x = -w / 2 + .3; x < w / 2; x += 1.1) m.box(x, x + .02, y - .14, y, -.27, -.06, BLACK, MAT.metal, 'tk')
    if (what === 'spirits') { stock(m, r, -w / 2 + .08, w / 2 - .08, y + .035, -.04, .22, .34, 'bottles', .97); continue }
    m.small(() => { for (let x = -w / 2 + .14; x < w / 2 - .1; x += .11 + r() * .05) { const k = r(); if (k < .5) { const n = 1 + Math.floor(r() * 4); for (let i = 0; i < n; i++) m.lathe(x, -.15, y + .035 + i * .045, [[.028, 0], [.04, .055]], 8, WHITE, MAT.gloss, false) } else if (k < .75) { m.cyl(x, -.15, y + .035, y + .2, .045, 8, pick(r, [0xc9a677, 0x5a3a22, 0xe8ddc0, 0x3f5f5a]), MAT.gloss); m.cyl(x, -.15, y + .2, y + .225, .047, 8, BLACK) } } })
  }
  if (what === 'cups') m.small(() => { m.cube(-w / 2 + .35, .92, 0, .4, .32, .36, STEEL, MAT.metal); m.cube(w / 2 - .3, .92, 0, .2, .38, .22, 0x2a2b2d, MAT.gloss); m.lathe(w / 2 - .62, 0, .92, [[.07, 0], [.075, .2], [.05, .24]], 9, CHROME, MAT.metal); for (let i = 0; i < 4; i++) m.cyl(-w / 2 + .8 + i * .1, .05, .92, 1.1, .035, 7, pick(r, [0x5a3420, 0xf1efe8, 0xc98a3a]), MAT.gloss) })
}
export function taps(m: Maker, r: Rng, x: number, y: number, n: number) { m.bar([x - n * .06, y + .38, 0], [x + n * .06, y + .38, 0], .07, BRASS); for (const k of [-1, 1]) m.cyl(x + k * n * .045, 0, y, y + .36, .025, 8, BRASS); for (let i = 0; i < n; i++) { const X = x + (i - (n - 1) / 2) * .11; m.bar([X, y + .4, 0], [X, y + .6, .02], .03, pick(r, [0x2a2b2d, 0xc8102e, 0x2f4a35, 0xe8b030]), MAT.gloss); m.bar([X, y + .36, -.03], [X, y + .28, -.1], .015, CHROME) } }
export function pass(m: Maker, r: Rng, w: number, wall: number) { // a hatch to the kitchen in the back wall: steel shelf, hood, heat lamps, plates, order slips
  const y0 = 1.02, y1 = 1.95; m.box(-w / 2 - .06, w / 2 + .06, y0 - .05, y0, .01, .2, STEEL, MAT.metal, 'k'); for (const x of [-1, 1]) m.cube(x * (w / 2 + .03), y0, .025, .06, y1 - y0, .05, wall, MAT.paint, 'kb'); m.box(-w / 2 - .06, w / 2 + .06, y1, y1 + .08, 0, .05, wall, MAT.paint, 'k')
  m.panel(0, y0, .012, w, y1 - y0, 0x8a8f90, MAT.subway, [0, 0, w, 0, w, 1, 0, 1]); m.box(-w / 2, w / 2, y1 - .28, y1, .013, .1, STEEL, MAT.metal, 'k')
  m.param = 160; for (let x = -w / 2 + .25; x < w / 2; x += .5) m.lathe(x, .1, y1 - .33, [[.07, 0], [.03, .1]], 8, 0xffb060, MAT.lamp); m.param = 128
  m.small(() => { for (let x = -w / 2 + .15; x < w / 2 - .1; x += .22 + r() * .1) { m.lathe(x, .1, y0, [[.08, 0], [.09, .014]], 12, WHITE); if (r() < .6) m.gem(x, y0 + .04, .1, .05, .03, pick(r, [0x7aa04a, 0xb5793c, 0xc8322a]), MAT.paint) } for (let x = -w / 2 + .1; x < w / 2; x += .16) m.panel(x, y1 - .12, .105, .08, .12, 0xf4f0e0, MAT.paint) })
}
export function menuBoard(m: Maker, l: (Lettering | undefined)[], y: number, z: number, h: number, frame: number, ground: number) { const w = h * .77, n = l.length; l.forEach((t, i) => { const x = (i - (n - 1) / 2) * (w + .08); m.cube(x, y - .03, z - .02, w + .06, h + .06, .04, frame, MAT.wood, 'k'); m.text(t, x, y, z + .002, h, ground, w) }) }

// ---- light, plants, pictures, doors
export function pendant(m: Maker, y: number, top: number, style: number, c: number) {
  m.bar([0, y + .05, 0], [0, top, 0], .008, BLACK); m.param = 200
  if (style === 0) { m.lathe(0, 0, y, [[.17, 0], [.16, .04], [.06, .16], [.03, .2]], 12, c, MAT.metal, false); m.lathe(0, 0, y + .01, [[.045, 0], [.05, .05], [.02, .09]], 8, 0xffd9a0, MAT.lamp) }
  else if (style === 1) m.lathe(0, 0, y, [[.03, 0], [.1, .04], [.13, .12], [.1, .2], [.03, .25]], 12, 0xffe6c0, MAT.lamp)
  else if (style === 2) { m.lathe(0, 0, y, [[.022, 0], [.045, .05], [.04, .09], [.015, .13]], 8, 0xffc070, MAT.lamp); m.cyl(0, 0, y + .13, y + .19, .018, 6, BRASS) }
  else if (style === 3) { m.lathe(0, 0, y, [[.24, 0], [.25, .02], [.2, .22]], 14, c, MAT.fabric, false); m.lathe(0, 0, y + .02, [[.19, 0], [.18, .001]], 12, 0xffe0b0, MAT.lamp) }
  else { m.soft(0, y, 0, 1.1, .05, .07, .015, c, MAT.metal); m.quad([-.53, y - .002, -.025], [.53, y - .002, -.025], [.53, y - .002, .025], [-.53, y - .002, .025], 0xfff0d8, MAT.lamp) }
  m.param = 128
}
export function plant(m: Maker, r: Rng, h: number, pot: number, style = Math.floor(r() * 3)) {
  const p = h > .8 ? .2 : .11, ph = h > .8 ? .38 : .18, G = [0x3f6a34, 0x55803f, 0x2f5a3a, 0x6a8f4a]; m.lathe(0, 0, 0, [[p * .75, 0], [p, ph], [p * .9, ph], [p * .88, ph - .04]], 12, pot, MAT.gloss)
  if (style === 0) for (let i = 0; i < 16; i++) m.blade(0, ph - .02, 0, i * 2.4 + r() * .4, h * (.35 + r() * .25), h * .1, h * (.35 + r() * .4), h * .2, pick(r, G)) // broad leaves from the middle
  else if (style === 1) for (let i = 0; i < 9; i++) { const a = i * 2.4; m.blade(Math.cos(a) * p * .3, ph - .03, Math.sin(a) * p * .3, a, h * .1, .075, h * (.6 + r() * .4) - ph, -h * .12, pick(r, [0x4a6a3a, 0x6a8a4a])) } // upright swords
  else { m.bar([0, ph - .05, 0], [.02, h * .72, .01], .03, 0x6b4f35, MAT.wood); for (let i = 0; i < 26; i++) { const t = r(); m.blade(.015, h * (.42 + t * .42), 0, i * 2.4, h * (.16 + r() * .14) * (1.2 - t * .5), .085, h * .08 * r(), h * .1, pick(r, G)) } } // a small tree
  m.block(p * 2, p * 2, h * .6)
}
export function picture(m: Maker, r: Rng, w: number, h: number, y: number, frame = pick(r, [BLACK, 0x9a6b40, WHITE])) { m.cube(0, y - .025, .015, w + .05, h + .05, .03, frame, MAT.wood, 'k'); m.panel(0, y, .032, w, h, 0xf1efe8, MAT.paint); m.param = Math.floor(r() * 255); m.panel(0, y + h * .1, .034, w * .8, h * .8, pick(r, [0xb0685a, 0x3a5a66, 0xc0a468, 0x7a8a68, 0x464a5c, 0xb89078, 0xd8cfbe]), MAT.art); m.param = 128 }
export function screen(m: Maker, w: number, y: number, c = 0x3a6a9a, z = 0) { m.cube(0, y - .015, z - .02, w + .03, w * .5625 + .03, .04, 0x17181a, MAT.gloss, 'k'); m.panel(0, y, z + .002, w, w * .5625, c, MAT.screen) }
export function mirror(m: Maker, w: number, h: number, y: number, frame: number) { m.cube(0, y - .03, .01, w + .06, h + .06, .03, frame, MAT.wood, 'k'); m.panel(0, y, .027, w, h, 0xd8dee0, MAT.mirror) }
export function door(m: Maker, w: number, h: number, c: number, trim: number, sign?: Lettering, lit = false) { // a closed door in a wall, its face at z = 0
  m.box(-w / 2 - .07, w / 2 + .07, 0, h + .07, 0, .03, trim, MAT.paint, 'kb'); m.box(-w / 2, w / 2, 0, h, .02, .045, c, WOODS.includes(c) ? MAT.wood : MAT.paint, 'kb'); m.box(w / 2 - .12, w / 2 - .04, .98, 1.0, .045, .09, STEEL, MAT.metal, 'k')
  if (sign && lit) { m.param = 130; m.cube(0, h + .1, .04, .36, .17, .06, 0xb3231b, MAT.lamp, 'k'); m.param = 128; m.text(sign, 0, h + .11, .071, .15, 0xc8322a, .33) } else if (sign) m.text(sign, 0, h * .72, .047, .07, 0xe8e6e0, w * .8)
}
export function lift(m: Maker, w: number, h: number, metal: number, num?: Lettering) {
  m.box(-w / 2 - .12, w / 2 + .12, 0, h + .12, 0, .05, tone(metal, .75), MAT.metal, 'kb'); m.box(-w / 2, -.004, 0, h, .02, .055, metal, MAT.metal, 'kb'); m.box(.004, w / 2, 0, h, .02, .055, metal, MAT.metal, 'kb'); m.cube(w / 2 + .3, 1.0, .015, .1, .2, .03, tone(metal, 1.1), MAT.metal, 'k')
  m.param = 170; m.cube(w / 2 + .3, 1.1, .032, .025, .025, .006, 0xffd9a0, MAT.lamp, 'k'); m.param = 128; m.cube(0, h + .16, .02, .3, .12, .04, BLACK, MAT.gloss, 'k'); m.text(num, 0, h + .17, .041, .1, BLACK)
}
export function stairs(m: Maker, w: number, n: number, rise: number, c: number, mat: number, rail: number, run = .27) { // goes up towards -z from z = 0 between x = 0 and w, closed below, with a rail on its right
  for (let i = 0; i < n; i++) { m.box(0, w, i * rise, (i + 1) * rise, -(i + 1) * run - (i === n - 1 ? .02 : 0), -i * run, c, mat, 'bk'); if (i) m.box(0, w, 0, i * rise, -(i + 1) * run, -i * run, tone(c, 1.1), MAT.paint, 'btkf') }
  const X = w - .04; for (let i = 0; i < n; i++) m.bar([X, (i + 1) * rise, -(i + .5) * run], [X, (i + 1) * rise + .85, -(i + .5) * run], .03, rail, MAT.wood); m.bar([X, rise + .88, -.5 * run], [X, n * rise + .88, -(n - .5) * run], .055, rail, MAT.wood); m.cube(X, 0, .02, .09, 1.15, .09, rail, MAT.wood); m.block(w, n * run, 1.2, w / 2, -n * run / 2)
}
export function mannequin(m: Maker, r: Rng, skin: number) {
  const a = pick(r, CLOTHS), b = pick(r, CLOTHS); m.lathe(0, 0, 0, [[.17, 0], [.17, .015]], 12, CHROME, MAT.metal); for (const x of [-.075, .075]) m.lathe(x, 0, .05, [[.045, 0], [.05, .1], [.065, .42], [.085, .78]], 8, b, MAT.fabric)
  m.lathe(0, 0, .8, [[.155, 0], [.165, .1], [.13, .25], [.17, .45], [.18, .55], [.07, .63]], 10, a, MAT.fabric); for (const s of [-1, 1]) { m.bar([s * .17, 1.36, 0], [s * .24, .95, .03], .075, a, MAT.fabric); m.bar([s * .24, .95, .03], [s * .22, .74, .08], .045, skin, MAT.gloss) }
  m.lathe(0, 0, 1.42, [[.045, 0], [.045, .08], [.075, .13], [.09, .21], [.075, .29], [.02, .33]], 10, skin, MAT.gloss); m.block(.4, .35, 1.7)
}
export function rail(m: Maker, r: Rng, w: number, metal: number, h = 1.45, wallside = false) { // clothes on hangers
  if (!wallside) for (const x of [-w / 2, w / 2]) { m.bar([x, 0, 0], [x, h, 0], .028, metal); m.bar([x, .02, -.24], [x, .02, .24], .03, metal) } m.bar([-w / 2, h, 0], [w / 2, h, 0], .028, metal)
  let c = pick(r, CLOTHS); const long = r() < .3 ? 1.05 : .72
  for (let x = -w / 2 + .06; x < w / 2 - .04; x += .05 + r() * .02) {
    if (r() < .22) c = pick(r, CLOTHS); if (r() < .06) { x += .12; continue }
    const t = .013 + r() * .01, y = h - .09, b = h - long * (.94 + r() * .08), k = tone(c, .92 + r() * .16) // a flat shape with sloping shoulders
    m.quad([x + t, b, .2], [x + t, b, -.2], [x + t, y - .06, -.21], [x + t, y - .06, .21], k, MAT.fabric); m.quad([x - t, b, -.2], [x - t, b, .2], [x - t, y - .06, .21], [x - t, y - .06, -.21], k, MAT.fabric); m.quad([x - t, b, .2], [x + t, b, .2], [x + t, y - .06, .21], [x - t, y - .06, .21], k, MAT.fabric)
    m.quad([x - t, y - .06, .21], [x + t, y - .06, .21], [x + t * .5, y, .05], [x - t * .5, y, .05], k, MAT.fabric); m.quad([x + t, y - .06, -.21], [x - t, y - .06, -.21], [x - t * .5, y, -.05], [x + t * .5, y, -.05], k, MAT.fabric); m.small(() => m.bar([x, y, 0], [x, h + .01, 0], .006, CHROME))
  }
  m.block(w, .5, h)
}

// ---- things of one trade
export function barberChair(m: Maker, c: number) {
  m.lathe(0, 0, 0, [[.3, 0], [.29, .03], [.06, .07], [.06, .34]], 14, CHROME, MAT.metal); m.soft(0, .36, .02, .52, .14, .52, .05, c, MAT.gloss); m.soft(0, .5, -.24, .5, .52, .12, .05, c, MAT.gloss); m.soft(0, 1.04, -.25, .24, .16, .09, .04, c, MAT.gloss)
  for (const s of [-.29, .29]) { m.soft(s, .62, .02, .07, .05, .42, .02, c, MAT.gloss); m.bar([s, .42, .1], [s, .63, .12], .03, CHROME) } m.bar([0, .36, .25], [0, .16, .5], .05, CHROME); m.soft(0, .12, .54, .36, .04, .14, .015, CHROME, MAT.metal); m.block(.62, .8, 1.1)
}
export function station(m: Maker, r: Rng, w: number, wood: number, glow: boolean) { // mirror, shelf and bottles on a wall
  mirror(m, w * .62, 1.05, .95, wood); if (glow) { m.param = 190; for (const s of [-1, 1]) m.cube(s * w * .36, 1.0, .022, .03, .95, .025, 0xfff2e0, MAT.lamp, 'k'); m.param = 128 } m.soft(0, .8, .14, w * .8, .05, .28, .01, wood, MAT.wood)
  m.small(() => { for (let i = 0; i < 6; i++) m.cyl(-w * .33 + i * .07 + r() * .02, .1 + r() * .08, .85, .97 + r() * .12, .02 + r() * .012, 7, pick(r, [0x2a2b2d, WHITE, 0xc7a9a0, 0x6aa0b0, BRASS]), MAT.gloss); m.bar([w * .2, .87, .12], [w * .32, .9, .2], .05, BLACK, MAT.gloss) }); m.block(w * .8, .3, .85, 0, .14)
}
export function basin(m: Maker) { m.soft(0, .3, .2, .52, .14, .62, .05, 0x1f1f21, MAT.gloss); m.soft(0, .44, .47, .5, .42, .1, .04, 0x1f1f21, MAT.gloss); m.box(-.24, .24, 0, .62, -.42, -.12, WHITE, MAT.gloss); m.soft(0, .6, -.2, .5, .2, .5, .07, WHITE, MAT.gloss); m.lathe(0, -.16, .8, [[.17, 0], [.15, .004]], 12, 0x55595c, MAT.gloss); m.block(.55, 1.1, .9) }
export function desk(m: Maker, r: Rng, w: number, wood: number, monitors = 1) { // the user sits at -z... the screen faces +z, so turn the desk to its chair
  table(m, w, .72, 1, wood, MAT.wood); for (let i = 0; i < monitors; i++) { const x = (i - (monitors - 1) / 2) * .58; m.cube(x, .74, -.12, .2, .015, .16, BLACK, MAT.gloss); m.bar([x, .75, -.14], [x, .95, -.14], .03, BLACK, MAT.gloss); m.box(x - .27, x + .27, .88, 1.2, -.15, -.121, BLACK, MAT.gloss, 'f'); m.panel(x, .88, -.12, .54, .32, 0x8fb0cc, MAT.screen) }
  m.small(() => { m.cube(0, .74, .12, .42, .02, .14, 0x2f3033, MAT.gloss); m.soft(.3, .74, .13, .06, .025, .1, .012, 0x2f3033, MAT.gloss); m.cyl(w / 2 - .15, .1, .74, .84, .038, 8, pick(r, [WHITE, 0xc8102e, 0x2f5d6b]), MAT.gloss); for (let i = 0; i < 3; i++) m.cube(-w / 2 + .2, .74 + i * .025, .02, .22, .022, .3, pick(r, [WHITE, 0xe8e0d0, 0x53647a])) }); m.block(w, .72, .76)
}
export function officeChair(m: Maker, c: number) { for (let i = 0; i < 5; i++) { const a = i * 1.257; m.bar([0, .09, 0], [Math.cos(a) * .28, .06, Math.sin(a) * .28], .04, BLACK, MAT.gloss) } m.cyl(0, 0, .09, .42, .03, 7, CHROME); m.soft(0, .42, 0, .5, .09, .48, .04, c); m.soft(0, .58, -.23, .46, .5, .07, .03, c); m.bar([0, .45, -.2], [0, .65, -.25], .05, BLACK, MAT.gloss); for (const s of [-.27, .27]) { m.bar([s, .45, 0], [s, .64, 0], .03, BLACK, MAT.gloss); m.soft(s, .64, .01, .06, .03, .25, .012, BLACK, MAT.gloss) } }
export function reception(m: Maker, w: number, k: Front, sign?: Lettering, deep = .75) {
  const h = 1.08, b = -deep / 2, f = deep / 2, x = w * .15; m.box(-w / 2, w / 2, .08, h, f - .1, f, k.face, k.faceMat, 'b'); for (const s of [-1, 1]) m.box(s > 0 ? w / 2 - .06 : -w / 2, s > 0 ? w / 2 : -w / 2 + .06, 0, h, b, f - .1, k.face, k.faceMat, 'bf'); m.box(-w / 2 + .02, w / 2 - .02, 0, .08, f - .1, f - .04, BLACK)
  m.soft(0, h, f - .1, w + .06, .045, .34, .008, k.top, k.topMat); m.box(-w / 2 + .06, w / 2 - .06, .7, .74, b, f - .1, k.top, k.topMat, 'f'); if (sign) m.text(sign, 0, .5, f + .004, .2, k.face, w * .7)
  m.quad([.27 + x, .85, .02], [-.27 + x, .85, .02], [-.27 + x, 1.17, .05], [.27 + x, 1.17, .05], 0x8fb0cc, MAT.screen, [0, 0, 1, 0, 1, 1, 0, 1]); m.quad([-.27 + x, .85, .06], [.27 + x, .85, .06], [.27 + x, 1.17, .09], [-.27 + x, 1.17, .09], 0x2a2b2d, MAT.gloss); m.block(w, deep, 1.1)
}
export function treadmill(m: Maker) { // the runner looks along +z
  m.soft(0, .05, -.1, .78, .13, 1.6, .03, 0x2a2b2d, MAT.gloss); m.box(-.24, .24, .18, .185, -.85, .55, 0x111214, MAT.fabric, 'b'); for (const s of [-.36, .36]) { m.bar([s, .15, .55], [s, 1.25, .72], .06, 0x55595c); m.bar([s, 1.0, .68], [s, .95, .2], .045, BLACK, MAT.gloss) }
  m.soft(0, 1.2, .7, .78, .28, .08, .03, 0x2a2b2d, MAT.gloss); m.quad([.2, 1.27, .655], [-.2, 1.27, .655], [-.2, 1.44, .655], [.2, 1.44, .655], 0x6fb0d0, MAT.screen, [0, 0, 1, 0, 1, 1, 0, 1]); m.block(.8, 1.7, 1.3)
}
export function dumbbells(m: Maker, w: number) {
  for (const y of [.35, .75]) { m.box(-w / 2, w / 2, y, y + .04, -.2, .2, 0x3a3c3f, MAT.metal, ''); m.small(() => { for (let x = -w / 2 + .12; x < w / 2 - .05; x += .22) { const k = .05 + (x + w / 2) / w * .035; for (const z of [-.1, .1]) m.cyl(x, z, y + .04, y + .04 + k * 2, k, 6, 0x222326, MAT.gloss); m.bar([x, y + .04 + k, -.1], [x, y + .04 + k, .1], .03, CHROME) } }) }
  for (const x of [-w / 2, w / 2]) m.bar([x, 0, 0], [x, .95, -.1], .07, 0x3a3c3f); m.block(w, .5, .95)
}
export function powerRack(m: Maker, c: number) {
  for (const x of [-.6, .6]) for (const z of [-.6, .6]) m.cube(x, 0, z, .08, 2.25, .08, c, MAT.metal); for (const z of [-.6, .6]) m.box(-.6, .6, 2.17, 2.25, z - .04, z + .04, c, MAT.metal, 'lr'); for (const x of [-.6, .6]) m.box(x - .04, x + .04, 2.17, 2.25, -.6, .6, c, MAT.metal, 'kf'); m.bar([-1.1, 1.2, .68], [1.1, 1.2, .68], .03, CHROME)
  for (const s of [-1, 1]) for (const [o, R] of [[.78, .225], [.84, .225], [.9, .16]]) for (let i = 0; i < 12; i++) { // plates
    const x = s * o, p = (k: number, dx: number): V3 => [x + dx, 1.2 + Math.sin(k / 12 * 6.283) * R, .68 + Math.cos(k / 12 * 6.283) * R], q: V3 = [x + .02 * s, 1.2, .68]
    m.quad(p(i, -.02), p(i, .02), p(i + 1, .02), p(i + 1, -.02), 0x222326, MAT.gloss); s > 0 ? m.quad(q, p(i + 1, .02), p(i + .5, .02), p(i, .02), 0x2a2b2d, MAT.gloss) : m.quad(q, p(i, -.02), p(i + .5, -.02), p(i + 1, -.02), 0x2a2b2d, MAT.gloss)
  }
  m.soft(0, .4, 0, .3, .1, 1.1, .04, BLACK, MAT.gloss); for (const z of [-.4, .4]) m.cube(0, 0, z, .3, .4, .06, c, MAT.metal); m.block(1.3, 1.4, 2.2)
}
export function ring(m: Maker, x: number, y: number, z: number, R: number, r: number, c: number, mat: number) { r = Math.max(r, .001); for (let i = 0, n = 14; i < n; i++) { const p = (k: number, q: number): V3 => [x + Math.cos(k / n * 6.283) * q, y + Math.sin(k / n * 6.283) * q, z]; m.quad(p(i, r), p(i, R), p(i + 1, R), p(i + 1, r), c, mat) } }
export function washer(m: Maker, c: number, y = 0) {
  m.soft(0, y, 0, .68, .95, .68, .02, c, MAT.gloss); m.box(-.32, .32, y + .8, y + .92, .335, .35, 0x2a2b2d, MAT.gloss, 'k'); ring(m, 0, y + .42, .345, .24, .17, CHROME, MAT.metal); ring(m, 0, y + .42, .35, .17, .001, 0x24343c, MAT.gloss)
  m.small(() => { m.panel(.18, y + .83, .352, .12, .06, 0x9fd0c0, MAT.screen); m.cube(-.2, y + .84, .355, .05, .04, .02, CHROME, MAT.metal) }); if (!y) m.block(.68, .7, .95)
}
export function bouquet(m: Maker, r: Rng, c: number) {
  m.lathe(0, 0, 0, [[.1, 0], [.14, .32]], 10, pick(r, [0x55595c, 0x2a2b2d, 0xb9bdc0, 0x8fb0a6]), MAT.metal, false); const k = pick(r, [.03, .04, .05]); for (let i = 0; i < 5; i++) m.blade(0, .28, 0, i * 1.3, .2, .05, .12, .05, 0x3f6a34)
  m.small(() => { for (let i = 0; i < 16; i++) { const a = i * 2.4, d = .165 * Math.sqrt(i / 16), x = Math.cos(a) * d, z = Math.sin(a) * d, y = .5 + r() * .12 - d * .4; m.bar([x * .4, .25, z * .4], [x, y, z], .006, 0x4a7a3a, MAT.leaf); m.gem(x, y, z, k, k * .7, tone(c, .85 + r() * .3), MAT.fabric) } }); m.block(.3, .3, .6)
}
export function pegboard(m: Maker, r: Rng, w: number, h: number, y: number) {
  m.panel(0, y, .012, w, h, 0xc9b48a, MAT.cork, [0, 0, w, 0, w, h, 0, h])
  m.small(() => { for (let x = -w / 2 + .1; x < w / 2 - .06; x += .12 + r() * .05) for (let v = y + .1; v < y + h - .25; v += .34) {
    const k = r(), c = pick(r, [0xc8102e, 0xe8b030, 0x1f5aa6, 0x2a2b2d])
    if (k < .3) { m.cube(x, v, .035, .03, .13, .03, c, MAT.gloss); m.cube(x, v + .13, .035, .012, .12, .012, STEEL, MAT.metal) } else if (k < .5) { m.cube(x, v, .035, .025, .22, .025, 0x9a6b40, MAT.wood); m.cube(x, v + .2, .04, .1, .035, .03, STEEL, MAT.metal) } else if (k < .85) { m.param = Math.floor(r() * 255); m.panel(x, v, .04, .09, .17, c, MAT.label); m.param = 128 }
  } })
}
export function bed(m: Maker, w: number, c: number, wood: number) { // its head at -z
  m.soft(0, .12, 0, w, .2, 2.05, .02, wood, MAT.wood); m.soft(0, .3, .02, w - .06, .24, 1.96, .08, WHITE); m.soft(0, .36, .32, w + .02, .22, 1.4, .07, c); m.soft(0, .1, -1.03, w + .08, .95, .08, .03, wood, MAT.wood); for (const x of w > 1.2 ? [-w / 4, w / 4] : [0]) m.soft(x, .52, -.72, Math.min(.62, w / 2 - .06), .15, .4, .07, WHITE); m.block(w, 2.1, .6)
}
/** A wheel that stands on y, its axle across x. */
export function wheel(m: Maker, x: number, y: number, z: number, R: number, w: number, rim: number) { for (let i = 0, n = 12; i < n; i++) { const p = (k: number, dx: number, q = R): V3 => [x + dx, y + R + Math.sin(k / n * 6.283) * q, z + Math.cos(k / n * 6.283) * q]; m.quad(p(i, -w / 2), p(i, w / 2), p(i + 1, w / 2), p(i + 1, -w / 2), 0x1f2022, MAT.fabric); for (const s of [-1, 1]) for (const [a, b, c] of [[.66, 1, 0x1f2022], [.001, .66, rim]]) { const t = [p(i, s * w / 2, R * a), p(i, s * w / 2, R * b), p(i + 1, s * w / 2, R * b), p(i + 1, s * w / 2, R * a)] as const; s < 0 ? m.quad(...t, c, MAT.gloss) : m.quad(t[3], t[2], t[1], t[0], c, MAT.gloss) } } }
/** A plain car, 4.4 m long, its nose towards z; y = how high it hangs on a hoist. */
export function car(m: Maker, c: number, y = 0) {
  // its outline from the front bumper over the roof to the back, half as wide as the first number; then the sides, pillars, lights
  const P: V3[] = [[.8, .26, 2.12], [.84, .5, 2.2], [.8, .76, 2.1], [.8, .96, 1.02], [.6, 1.42, .28], [.6, 1.44, -.95], [.76, 1.06, -1.72], [.8, 1, -2.08], [.84, .62, -2.18], [.8, .28, -2.1]], at = (i: number, s: number): V3 => [P[i][0] * s, y + P[i][1], P[i][2]], dark = 0x1c2429, G = MAT.gloss, glass = (i: number) => i === 3 || i === 5
  for (let i = 0; i < 9; i++) m.quad(at(i, -1), at(i, 1), at(i + 1, 1), at(i + 1, -1), glass(i) ? dark : i === 0 || i === 8 ? tone(c, .5) : c, glass(i) ? MAT.glassy : G)
  m.quad(at(9, -1), at(9, 1), at(0, 1), at(0, -1), 0x2a2b2d, MAT.paint)
  for (const s of [-1, 1]) { const side = (a: V3, b: V3, d: V3, e: V3, k: number, mat: number) => s > 0 ? m.quad(a, b, d, e, k, mat) : m.quad(e, d, b, a, k, mat), belly = (z: number, h: number): V3 => [s * .87, y + h, z]
    side(at(0, s), at(9, s), belly(-2, .6), belly(2, .6), tone(c, .8), G); side(belly(2, .6), belly(-2, .6), at(7, s), at(3, s), c, G); side(belly(2, .6), at(3, s), at(2, s), at(1, s), c, G); side(at(0, s), belly(2, .6), at(1, s), at(1, s), c, G); side(at(9, s), at(8, s), at(8, s), belly(-2, .6), c, G); side(belly(-2, .6), at(8, s), at(7, s), at(7, s), c, G)
    side(at(3, s), at(7, s), at(6, s), at(6, s), c, G); side(at(3, s), at(6, s), at(5, s), at(4, s), dark, MAT.glassy); for (const [i, j, w] of [[3, 4, .06], [6, 5, .12], [4, 5, .05]]) m.bar(at(i, s), at(j, s), w, c, G); m.bar([s * .8, y + .98, -.4], [s * .61, y + 1.42, -.4], .07, dark, G); m.soft(s * .95, y + .94, .72, .16, .13, .1, .03, c, G)
    for (const z of [-1.32, 1.34]) { const k = 9; for (let i = 0; i < k; i++) { const q = (t: number): V3 => [s * .876, y + .33 + Math.sin(t / k * Math.PI) * .39, z - s * Math.cos(t / k * Math.PI) * .39]; m.quad([s * .876, y + .27, z], q(i), q(i + 1), q(i + 1), 0x111214, MAT.paint) } wheel(m, s * .79, y, z, .33, .2, 0x9a9fa3) }
    m.soft(s * .6, y + .62, 2.1, .36, .13, .16, .04, 0xe8eaec, G); m.soft(s * .62, y + .72, -2.08, .3, .14, .14, .04, 0x9a1f1a, G) }
  m.cube(0, y + .4, 2.2, .9, .16, .02, 0x17181a, G); m.cube(0, y + .5, -2.19, .4, .11, .02, WHITE, G); m.block(1.75, 4.4, y + 1.44, 0, 0, y ? y + .2 : 0)
}
export function bike(m: Maker, c: number) { // seen from the side along x, its front wheel towards z
  for (const z of [-.52, .52]) for (let i = 0; i < 12; i++) { const p = (k: number): V3 => [0, .34 + Math.sin(k / 12 * 6.283) * .32, z + Math.cos(k / 12 * 6.283) * .32]; m.bar(p(i), p(i + 1), .035, 0x232426, MAT.gloss) }
  const B: V3 = [0, .3, -.06], S: V3 = [0, .82, -.2], H: V3 = [0, .84, .36], R: V3 = [0, .34, -.52]; for (const [a, b] of [[R, B], [B, S], [S, H], [B, [0, .72, .39] as V3], [R, S]]) m.bar(a, b, .032, c, MAT.gloss); m.bar(H, [0, .34, .52], .03, c, MAT.gloss); m.bar(S, [0, .93, -.23], .025, STEEL); m.soft(0, .93, -.25, .13, .05, .26, .02, BLACK, MAT.gloss); m.bar(H, [0, .98, .34], .025, STEEL); m.bar([-.26, .98, .36], [.26, .98, .36], .028, BLACK, MAT.gloss); m.block(.5, 1.7, 1)
}
/** A television or a poster in a light box: a lit picture, no words. */
export function tv(m: Maker, w: number, y: number, seed: number, z = 0) { m.cube(0, y - .015, z - .02, w + .03, w * .5625 + .03, .04, 0x17181a, MAT.gloss, 'k'); m.param = Math.floor(seed * 100); m.panel(0, y, z + .002, w, w * .5625, 0x3a6a9a, MAT.view); m.param = 128 }
export function lampOn(m: Maker, r: Rng) { m.lathe(0, 0, 0, [[.07, 0], [.08, .1], [.03, .24], [.015, .3]], 12, pick(r, [0xe4ddc9, 0x2f5d6b, 0xb08d4c, 0x3a3c3f]), MAT.gloss); m.param = 140; m.lathe(0, 0, .28, [[.16, 0], [.11, .2]], 14, 0xffe6c0, MAT.lamp); m.param = 128 }
