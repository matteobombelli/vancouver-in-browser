import { DataArrayTexture, DataTexture, DataUtils, HalfFloatType, LinearFilter, LinearMipmapLinearFilter, NearestFilter, NearestMipmapLinearFilter, RedFormat, RepeatWrapping, RGBAFormat } from 'three'
import { SURFACES } from '../core/surfaces'
// What the walls of facade.ts are made of, worked out here once for every kind of wall and each of the 256 seeds, and read by the shader from a small table:
// as branches in the shader it took Direct3D seconds to build. Also random numbers and the furniture behind the windows, as pictures.
type RGB = [number, number, number]; /** a colour that follows the building's own: rgb + own x k */ type Ink = [number, number, number, number]
const S = (k: keyof typeof SURFACES) => Object.keys(SURFACES).indexOf(k), fract = (x: number) => x - Math.floor(x), f32 = Math.fround
/** as hash() in facade.ts, in the same steps and the same precision */
const hash = (x: number, y: number, z: number) => { let [a, b, c] = [x, y, z].map(v => { const t = f32(v * f32(.1031)); return f32(t - Math.floor(t)) }); const s = f32(31.32), d = f32(f32(f32(a * f32(c + s)) + f32(b * f32(b + s))) + f32(c * f32(a + s))); a = f32(a + d); b = f32(b + d); c = f32(c + d); return fract(f32(f32(a + b) * c)) }
const own = (k: number, add = 0): Ink => [add, add, add, k], plain = (r: number, g = r, b = r): Ink => [r, g, b, 0], times = (c: Ink, k: number, add = 0) => c.map((v, i) => v * k + (i < 3 ? add : 0)) as Ink, blend = (c: RGB, k: number): Ink => [c[0] * k, c[1] * k, c[2] * k, 1 - k]
/** Where a wall changes from one stuff to the next. two = the floor above the ground floor, eave = where a gable starts */
export const SPLIT = { none: 0, eave: 1, twoOrEave: 2, two: 3, sills: 4, twoLow: 5 }, FOOT = { none: 0, high: 1, pave: 2 }

/** The rows of the table: `style` as in pipeline/style, `is` tells what else decides */
export const ROWS = { glass: 0, flats: 1, concrete: 2 /* + 0 before 1965, 1 to 1985, 2 later */, stone: 5 /* + 1 red brick, + 2 after 1964, + 4 a church */, wood: 13 /* + age - 1, + 6 for flats */, special: 25, shed: 26 /* + 1 after 1964 */, other: 28 /* + 1 above 5.5 m */, roof: 30 /* + kind */ }, HIGH = 39
/** texels a row: 0 random numbers | 1 window: x0, x1 (share of the bay), y0, y1 | 2 bay, floor height, how far the glass sits back, panes | 3 transom, frame, reflection, height of the ground floor | 4 how strongly the picture shows, dirt (a roof: brightness), share of rooms lit, roughness | 5 pictures: wall, above split, foot; 1 = small panes + 2 = offices
 *  6 trims round a window: at the sides, above, below, 1 = only above and below, 2 = all round, 3 = as 1 with the sill all along | 7 y0, y1 on the top floor, SPLIT, FOOT | then colours: 8 wall, 9 above split, 10 foot, 11 frame, 12 trim, 13 glass, 14 a shop's frame, 15 its plinth, 16 the wall's upper edge, 17 round the glass */
export const TEXELS = 18
function wall(row: number, r1: number, r2: number, r3: number, r4: number): number[][] {
  let bay = 2.6, fh = 3.8, ground = 4.6, D = .15 + .25 * r3, panes = 1, transom = 0, fr = .05, casing = 0, bars = 0, win = [.23, .77, .9, 2.9] // win = x0, x1 (share of bay), y0, y1 (m); D = how far the glass sits back; panes = lights side by side
  let mat = S('cast'), up = S('cast'), foot = S('concrete'), split = SPLIT.none, footTop = FOOT.none, con = 1, office = 1, share = .2, refl = .16, dirt = .55 + .9 * r1 // mat = the wall, up = above split, foot = below footTop; con = how strong its picture shows
  let wall = own(1), wall2 = own(1), footCol = plain(.3, .29, .265), frame = plain(.09), trim = own(1), glass = plain(.03, .045, .06)
  // the building's own colour is the wall's, or the glass tint for the first two
  if (row === ROWS.glass) { // glass curtain wall
    bay = 1.25 + .5 * r3; win = [.025 + .015 * r4, .975 - .015 * r4, r1 < .3 ? .28 : .75 + .4 * r4, 3.74]
    glass = own(.55 + .15 * r2); wall = own(r2 < .6 ? .95 : 1.4, .012); trim = frame = r1 < .7 ? plain(.22, .25, .27) : plain(.05)
    D = .02 + .03 * r4; fr = .015; refl = .34; mat = S('plaster'); con = .5; dirt *= .3; transom = r3 < .3 ? .72 : 0
  } else if (row === ROWS.flats) { // residential glass tower
    bay = 2.8 + 1.1 * r3; fh = 3; win = [.02, .98, r4 < .5 ? .24 : .45, 2.96]
    wall = plain(.5 + .1 * r1, .48 + .12 * r1, .44 + .14 * r1) // pale slab edges
    glass = own(.65); trim = frame = r2 < .5 ? plain(.3, .32, .33) : plain(.07); con = .8; dirt *= .7
    D = .05 + .1 * r2; panes = r3 < .5 ? 2 : 3; office = 0; share = .35; refl = .24
  } else if (row < ROWS.stone) { // concrete and stucco
    if (r4 < .22) win = [0, 1, .9, 2.9]                                     // ribbon windows
    else if (r4 < .5) { bay = 3.2; win = [.14, .86, .9, 2.9]; panes = 3 }
    else if (r4 < .75) win = [.28, .72, .55, 3]
    else { win = [.18, .82, .9, 2.9]; panes = 2 }
    mat = S(row === ROWS.concrete ? r2 < .55 ? 'stucco' : r2 < .75 ? 'brick_painted' : 'cast' : row === ROWS.concrete + 1 ? r2 < .4 ? 'weathered' : r2 < .6 ? 'dash' : 'cast' : r2 < .4 ? 'stucco' : r2 < .6 ? 'stone' : 'cast')
    frame = r1 < .5 ? plain(.045) : plain(.35, .37, .38); trim = own(1.1); foot = S(r3 < .5 ? 'granite' : 'concrete'); footCol = r3 < .5 ? plain(.09, .088, .085) : own(.7)
  } else if (row < ROWS.wood) { // brick or stone
    const red = !!(row - ROWS.stone & 1), late = !!(row - ROWS.stone & 2), church = !!(row - ROWS.stone & 4)
    fh = 3.4; D = .12 + .18 * r3; office = 0; share = .3
    if (r4 < .45) { bay = 1.8 + .5 * r1; win = [.28, .72, .8, 2.45 + .35 * r2]; transom = .5 }
    else if (r4 < .75) { bay = 2.9 + .5 * r1; win = [.17, .83, .8, 2.6]; panes = 2; transom = r2 < .5 ? .5 : .72 }
    else { bay = 3.7; win = [.14, .86, .75, 2.6]; panes = 3; transom = .72 }
    if (red) wall = [.022, .02, .016, 1.1]
    mat = S(red ? late || r2 > .7 ? 'brick_brown' : r1 < .12 ? 'brick_dark' : 'brick' : church ? r2 < .5 ? 'rockface' : 'stone' : r2 < .3 ? 'brick_brown' : r2 < .55 ? 'brick_painted' : 'stone')
    trim = r1 < .5 ? plain(.5, .46, .385) : red ? plain(.36, .33, .28) : times(wall, 1.15, .04); frame = r2 < .45 ? plain(.55, .53, .47) : r2 < .8 ? plain(.045, .05, .045) : plain(.05, .1, .075)
    foot = S(r3 < .6 ? 'rockface' : 'granite'); footCol = r3 < .6 ? plain(.28, .265, .24) : plain(.1)
  } else if (row < ROWS.shed) { // wood frame house / walk-up
    const special = row === ROWS.special, home = special || row < ROWS.wood + 6, age = special ? 4 : (row - ROWS.wood) % 6 + 1
    bay = 2.8 + 1.2 * r3; fh = 2.9; ground = 0; win = [.33, .67, 1, 2.25]
    if (r4 < .35) { win = [.2, .8, 1, 2.25]; panes = 2 } else if (r4 < .5) { win = [.22, .78, .75, 2.3]; panes = 3 } else transom = r1 < .5 ? .5 : 0
    D = .05 + .05 * r1; office = 0; share = .35; trim = r2 < .7 ? plain(.7, .69, .65) : own(.35); frame = plain(.6, .6, .57) // (dark houses have pale trim: facade.ts)
    if (age === 1) { // character house, Craftsman: lap siding, shingles upstairs or in the gable, wide painted trim
      mat = S(r2 < .72 ? 'siding' : r2 < .86 ? 'shingle_wall' : 'stucco'); casing = .115; bars = r3 < .55 ? 1 : 0; frame = r1 < .6 ? plain(.62, .61, .57) : r1 < .8 ? plain(.05, .08, .06) : plain(.12, .025, .02)
      up = S(r3 < .8 ? 'shingle_wall' : 'siding'); wall2 = r1 < .35 ? own(1) : r1 < .7 ? own(.72) : blend([.42, .36, .26], .6); split = r4 < .4 ? SPLIT.twoOrEave : SPLIT.eave
      foot = S(r4 > .75 ? 'rubble' : 'concrete'); footTop = FOOT.high
    } else if (age === 2) { // stucco box, siding in the gable
      mat = S(r2 < .75 ? 'dash' : 'siding'); casing = .07; up = S('siding'); wall2 = r1 < .5 ? own(1) : plain(.6, .59, .55); split = SPLIT.eave; footTop = FOOT.high; bars = r3 < .3 ? 1 : 0
    } else if (age === 3) {
      mat = S(r2 < .45 ? 'dash' : r2 < .7 ? 'stucco' : 'siding'); casing = .05; footTop = FOOT.high
      if (r1 < .4) { up = mat; split = SPLIT.sills; mat = S(r3 < .5 ? 'brick_brown' : 'siding'); wall = r3 < .5 ? plain(.2, .1, .07) : own(.5) } // a band of brick or dark boards below the windows
    } else if (age === 4) { // Vancouver Special: brick or stone round the ground floor at the front, stucco above, aluminium windows
      mat = S(r2 < .5 ? 'dash' : 'stucco'); frame = r1 < .6 ? plain(.42, .43, .43) : plain(.07, .055, .045); trim = plain(.13, .08, .05)
      if (special) { up = mat; split = SPLIT.twoLow; mat = S(r3 < .55 ? 'brick_brown' : r3 < .8 ? 'rubble' : 'rockface'); wall = r3 < .3 ? plain(.22, .095, .06) : r3 < .55 ? plain(.33, .23, .16) : plain(.33, .3, .26) }
    } else if (age === 5) { // big stucco houses and walk-ups with moulded surrounds
      mat = S('stucco'); casing = .13; trim = own(1.12, .02); frame = plain(.68); if (!home && r1 < .6) { up = S('siding'); wall2 = own(1.1); split = SPLIT.two; mat = S('brick_brown'); wall = plain(.24, .12, .085) }
    } else { // new: fibre-cement boards or panels, black windows, some cedar
      mat = S(r2 < .55 ? 'siding' : r2 < .75 ? 'stucco' : 'board'); con = r2 < .75 ? 1 : .35; frame = r1 < .75 ? plain(.025) : plain(.68); trim = r1 < .5 ? own(1) : frame; casing = r3 < .5 ? 0 : .08; footTop = FOOT.high
      if (r4 < .45) { up = mat; split = SPLIT.two; mat = S('cedar'); wall = plain(.3, .15, .07); con = 1 }
    }
    if (!home && age > 1 && age < 5) { mat = S(r2 < .6 ? 'stucco' : 'dash'); split = SPLIT.none; wall = own(1); casing = 0 }
  } else if (row < ROWS.other) { // industrial
    bay = 6 + 2 * r3; fh = 5; ground = 0; win = [.36 - .2 * r4, .64 + .2 * r4, 3.3, 4.1]; panes = 3; D = .1
    mat = S(row === ROWS.shed ? r1 < .45 ? 'brick_painted' : r1 < .7 ? 'metal' : 'stucco' : r1 < .6 ? 'metal' : 'cast'); share = .12; footTop = FOOT.pave
  } else { con = .7; mat = S(row === ROWS.other ? r1 < .45 ? 'siding' : r1 < .85 ? 'stucco' : 'cast' : r1 < .5 ? 'weathered' : 'cast') } // garages and sheds; parkades
  const shop = r4 < .5 ? plain(.035) : r4 < .75 ? plain(.3, .31, .32) : plain(.04, .1, .08), plinth = r3 < .3 ? plain(.12, .11, .1) : r3 < .55 ? times(shop, 1.3) : r3 < .75 ? times(wall, .5) : plain(.2, .19, .175) // tile, painted panels or granite
  const age = row >= ROWS.wood && row < ROWS.special ? (row - ROWS.wood) % 6 + 1 : row === ROWS.special ? 4 : 0, stone = row >= ROWS.stone && row < ROWS.wood, old = stone && !(row - ROWS.stone & 2), concrete = row >= ROWS.concrete && row < ROWS.stone
  const trims = casing ? [casing, casing * (age === 1 ? 1.5 : 1), .055, 2] : stone ? [r1 < .5 ? .1 : 0, r1 < .5 ? .22 : 0, r3 < .4 && old ? .13 : .1, r3 < .4 && old ? 3 : 1] : concrete ? [r1 < .5 ? .1 : 0, 0, .06, 1] : [0, 0, 0, 0]
  const top = [concrete && r1 < .5 ? Math.min(win[2], .3) : win[2], win[3] - (stone && r1 < .6 ? .3 : 0)]
  // a cornice of painted tin, brick, stone; else a coping
  const cap = stone && r2 < .72 && old ? r1 < .35 ? plain(.12, .2, .16) : r1 < .5 ? times(wall, .8) : trim : row === ROWS.glass ? times(frame, 1.6) : row >= ROWS.shed ? times(wall, .7) : times(wall, 1.2, .02), reveal = row <= ROWS.flats ? frame : row >= ROWS.wood && row < ROWS.shed ? trim : times(wall, .9)
  if (row === ROWS.glass) con = dirt = 0 // nothing sticks to it
  return [[r1, r2, r3, r4], win, [bay, fh, D, panes], [transom, fr, refl, ground], [con, dirt, share, .88], [mat, up, foot, bars + 2 * office], trims, [...top, split, footTop], wall, wall2, footCol, frame, trim, glass, shop, plinth, cap, reveal]
}
const data = new Uint16Array(256 * HIGH * TEXELS * 4), put = (row: number, seed: number, texels: number[][]) => texels.forEach((t, i) => t.forEach((v, j) => { data[((row * TEXELS + i) * 256 + seed) * 4 + j] = DataUtils.toHalfFloat(v) }))
for (let seed = 0; seed < 256; seed++) { const r = [hash(seed, 3, 7), hash(seed, 11, 5), hash(seed, 19, 2), hash(seed, 23, 13)] as const
  for (let row = 0; row < ROWS.roof; row++) put(row, seed, wall(row, ...r)) }
/** roofs: how strongly the picture shows, roughness, brightness, picture */
const ROOFS = [[.8, .9, 1, S('dash')], [1, .9, 1.04, S('membrane')], [.5, .68, 1.03, S('plaster')], [1, .9, 1, S('grass')], [1, .9, 1.04, S('paver')], [.5, .5, 1.015, S('stucco')], [1, .9, 1, S('shingle')], [1, .9, 1.01, S('tar')], [1, .9, 1, S('shingle_wall')]]
for (let seed = 0; seed < 256; seed++) { const r = [hash(seed, 37, 1), hash(seed, 53, 9), 0, 0]; ROOFS.forEach(([con, rough, bright, mat], i) => { const m = i === 1 && r[1] > .7 ? S('tar') : mat, no = [0, 0, 0, 0]; put(ROWS.roof + i, seed, [r, no, no, no, [con, bright, 0, rough], [m, m, m, 0], no, no, own(1), own(1), own(1)]) }) }
const table = new DataTexture(data, 256, HIGH * TEXELS, RGBAFormat, HalfFloatType); table.minFilter = table.magFilter = NearestFilter; table.needsUpdate = true

/** 256 x 256 random texels: one read instead of a dozen steps of arithmetic for each random number; between the texels it is a soft noise. */
const some = (seed: number) => () => { let t = seed = seed + 0x6d2b79f5 | 0; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296 }
const dice = (() => { const r = some(7), d = new Uint8Array(65536 * 4); for (let i = 0; i < d.length; i++) d[i] = r() * 256; const t = new DataTexture(d, 256, 256); t.wrapS = t.wrapT = RepeatWrapping; t.minFilter = t.magFilter = LinearFilter; t.needsUpdate = true; return t })()

/** Furniture as flat pictures, 1 cm a pixel, 5.12 m wide (they repeat) and 2.56 m high; alpha 0 = nothing there. The colours are linear. 0-7 shelves of shops: food, a chemist's, clothes, books and things for the house, two of each; 8-11 the back wall of other rooms, stretched to the room's width.
 *  Part way into the room: 12-13 tables and chairs, 14-15 a desk and a plant in a pot (stretched), 16-19 counters and sofas. */
const PW = 512, PH = 256, LAYERS = 20
function furniture() {
  const d = new Uint8Array(PW * PH * 4 * LAYERS), r = some(3); let layer = 0
  const box = (x0: number, x1: number, y0: number, y1: number, c: readonly number[], k = 1) => { for (let y = Math.max(0, Math.round(y0 * 100)); y < Math.min(PH - 4, Math.round(y1 * 100)); y++) for (let x = Math.round(x0 * 100); x < Math.round(x1 * 100); x++) { const i = ((layer * PH + y) * PW + (x + PW) % PW) * 4; for (let j = 0; j < 3; j++) d[i + j] = Math.min(255, Math.sqrt(c[j] * k) * 255); d[i + 3] = 255 } }
  const GOODS: RGB[][] = [[[.42, .4, .3], [.2, .28, .15], [.48, .37, .17]], [[.68, .68, .66], [.34, .45, .5], [.58, .54, .48]], [[.15, .19, .27], [.4, .37, .33], [.11, .11, .12]], [[.33, .26, .18], [.18, .28, .28], [.54, .5, .42]]]
  for (; layer < 8; layer++) { box(0, 5.12, .08, 2.1, [.12, .1, .085]) // goods on shelves, a stretch of each kind, all cartons of a kind alike
    for (let row = 0; row < 5; row++) { const y = row / 2.4, jars = r() < .34; box(0, 5.12, y, y + .0375, [.42, .38, .32]) // a third of the rows: bottles and jars; else boxes, books, folded things
      for (let at = 0, kind = 0; kind < 6; kind++) { const g = r(), g2 = r(), wide = jars ? .1 + .05 * g2 : .07 + .17 * g2, c = g < .95 ? GOODS[layer >> 1][g < .4 ? 0 : g < .7 ? 1 : 2] : [.4, .15, .11]
        for (const end = (kind + 1) * .8533; at < end; at += wide) { const it = r(), tall = (jars ? .5 + .34 * g2 + .08 * it : .3 + .3 * g2 + .22 * it) / 2.4, k = (.72 + .35 * g2) * (.85 + .3 * it); if (it < .14 || at + wide > 5.12) continue
          if (jars) { for (let s = -4; s < 4; s++) box(at + wide * (.5 + s * .105), at + wide * (.5 + (s + 1) * .105), y + .04, y + tall * .66, c, k * (1.15 - .64 * ((s + .5) / 4) ** 2)); box(at + wide * .35, at + wide * .65, y + tall * .66, y + tall, c, k) } else box(at + wide * .03, at + wide * .97, y + .04, y + tall, c, k) } } } }
  for (; layer < 12; layer++) { const h1 = r(), h2 = r(), h3 = r(), W = 5.12; box(W * (.08 + .3 * h1), W * (.4 + .4 * h1), 0, .7 + .5 * h2, [.16 + .25 * h3 * h3, .11 + .25 * h3 * h3, .09 + .25 * h3 * h3]); box(W * (.62 + .2 * h3), W * (.8 + .2 * h3), 0, 1.3 + .9 * h1, [.1, .09, .09]); box(W * (.2 + .4 * h2), W * (.36 + .4 * h2), 1.4, 2, [.2, .35, .4], .5 + h1) }
  for (; layer < 14; layer++) for (let i = 0; i < 3; i++) { const x = i * 1.7067, c = layer === 12 ? [.3, .18, .09] : [.07, .07, .07]; box(x + .2, x + .95, .7, .75, c); box(x + .55, x + .6, 0, .7, c); box(x + 1.1, x + 1.52, .42, .47, c); box(x + 1.47, x + 1.52, 0, .88, c); box(x + 1.1, x + 1.14, 0, .44, c) } // thin tops, legs, backs
  for (; layer < 16; layer++) { const c = layer === 14 ? [.34, .21, .11] : [.6, .58, .54], at = layer === 14 ? 2 : 2.7, p = layer === 14 ? 4.3 : .7, h1 = r(); box(at - 1.1, at + 1.1, 0, 1.1, c, .97); box(at - 1.1, at + 1.1, 1.04, 1.1, c, 1.4); box(p - .17, p + .17, 0, .45, [.45, .4, .34])
    for (let y = .5; y < 1.6; y += .01) for (let x = -.45; x < .45; x += .01) { const u = x, v = y - 1.05, l = Math.hypot(u, v * .75), turn = Math.atan2(v, u); if (l < .27 + .07 * Math.sin(turn * 5 + h1 * 20) + .06 * Math.sin(turn * 13 + l * 9) + .04 * Math.sin(turn * 23)) box(p + x, p + x + .01, y, y + .01, [.05, .1, .035], 1 + .9 * Math.sin(u * 31) * Math.sin(v * 27)) } }
  for (; layer < 20; layer++) for (let i = 0; i < 3; i++) { if (r() < .42) continue; const x = i * 1.7067 + .15, high = .6 + .55 * r(), k = r(), c = [.12 + .24 * k, .09 + .23 * k, .07 + .21 * k]; box(x, x + 1.26, 0, high, c); box(x, x + 1.26, high - .07, high, c, 1.8) }
  const t = new DataArrayTexture(d, PW, PH, LAYERS); t.wrapS = RepeatWrapping; t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.generateMipmaps = true; t.needsUpdate = true; return t
}
/** Pictures of what does not follow from the wall itself, 512 x 512 each. The shader reads two of them for a pixel, whatever it is; mipmaps do the filtering.
 *  0-8 roofs by kind (names below): red = regular lines and strips, a tile is 20 m; green = areas laid at different times, patches, walkways, a tile is 44 m (both: brightness / 2); blue = something else lies here (plants on terraces, gravel strips between sedum).
 *  9 walls: patches of newer plaster, paint or pointing; 10, 11 blank side walls from the pavement up: paint over old writing, 11 with the lines of the pours. A tile is 20 m.
 *  12 eaves, 13 a cornice with dentils, 14 a coping: 1.44 m along, from .6 m above the top of the wall to 1.7 m below it. Red = shadow on the wall, green = the thing itself, blue = its brightness / 2 */
function marked() {
  const N = 512, d = new Uint8Array(N * N * 4 * 15), r = some(11); let layer = 0, tile = 20, high = 20, ch = 0; const near = (n: number, by = 1) => 1 + (r() - .5) * by * n
  for (let i = 0; i < d.length; i += 4) d[i] = d[i + 1] = 127
  /** a rectangle in metres, times k (or set to v); it may run over the edge */
  const rect = (x0: number, x1: number, y0: number, y1: number, k: number, v = -1) => { const a = Math.round(x0 / tile * N), b = Math.max(a + 1, Math.round(x1 / tile * N)), c = Math.round(y0 / high * N), e = Math.max(c + 1, Math.round(y1 / high * N)); for (let y = c; y < e; y++) for (let x = a; x < b; x++) { const i = ((layer * N + (y & 511)) * N + (x & 511)) * 4 + ch; d[i] = v < 0 ? Math.min(255, d[i] * k + .5) : v * 255 } }
  const T = 20, across = (every: number, from: number, to: number, k: number) => { for (let x = 0; x < T - .01; x += every) rect(x + from, x + to, 0, T, k) }, along = (every: number, from: number, to: number, k: number) => { for (let y = 0; y < T - .01; y += every) rect(0, T, y + from, y + to, k) }
  // 1 torch-on: strips 1 m wide with lapped joints; every fifth joint is tarred
  layer = 1; for (let y = 0; y < T; y++) { rect(0, T, y, y + 1, near(.12)); const at = r() * 10; for (const x of [at, at + 10]) rect(x, x + .08, y, y + 1, .8) } along(1, 0, .06, .78); along(5, 0, .13, .7)
  layer = 2; along(2.5, 0, .08, .72); across(10, 0, .1, .78) // single-ply: welded seams
  layer = 4; for (let y = 0; y < 22; y++) for (let x = 0; x < 22; x++) rect(x * T / 22, (x + 1) * T / 22, y * T / 22, (y + 1) * T / 22, near(.15)); across(5, 0, .18, .75); along(4, 0, .18, .75) // pavers: large slabs, dark joints between bays
  layer = 5; for (let x = 0; x < 25; x++) { rect(x * .8, x * .8 + .8, 0, T, near(.16)); const at = r() * 2.5; for (let y = 0; y < 8; y++) rect(x * .8, x * .8 + .8, at + y * 2.5, at + y * 2.5 + .05, .85) } across(2.5, 0, .16, .78); along(T / 6, 0, .12, .86); across(.8, .18, .23, 1.35); across(.8, .23, .28, .65) // standing seam: pans running down the slope, raised seams, staggered cross joints
  layer = 7; for (let y = 0; y < 22; y++) { rect(0, T, y * T / 22, (y + 1) * T / 22, near(.1)); rect(0, T, y * T / 22, y * T / 22 + .05, .7) } // tar and felt
  tile = high = 44; ch = 1
  for (layer = 0; layer < 9; layer++) {
    if (layer < 3) for (let y = 0; y < 6; y++) for (let x = 0; x < 4; x++) { rect(x * 11, x * 11 + 11, y * 44 / 6, (y + 1) * 44 / 6, near(layer ? .13 : .08)); if (r() < .38) rect(y * 44 / 6 + 3, y * 44 / 6 + 3.9, x * 11, x * 11 + 11, y & 1 ? 1.16 : 1) } // a lighter walkway to the plant, in straight runs
    if (layer === 5) for (let x = 0; x < 14; x++) rect(x * 44 / 14, (x + 1) * 44 / 14, 0, 44, near(.18)) // sheet metal from different years still shows from far off
    for (let y = 0; y < 9; y++) for (let x = 0; x < 9; x++) { const h = r(), a = r(), b = r(), X = x * 44 / 9, Y = y * 44 / 9; if (layer === 3 || layer === 5) continue
      if (layer === 4) { if (h < .2) { ch = 2; rect(X + .5, X + 3.4, Y + .5, Y + 1.9, 1, 1); ch = 1 } } // a bed of plants
      else if (layer > 5) { if (h < .07) rect(X + .6 + a, X + 1.8 + 2 * a, Y + .7, Y + 1.26 + .84 * a, a < .7 ? .8 : 1.16) } // newer shingles
      else if (h < .22) { const x0 = X + .2 + 2 * a, y0 = Y + .2 + 2.5 * b; if (h < .14) rect(x0, x0 + .8 + 1.8 * b, y0, y0 + .7 + 1.5 * a, b < .55 ? .84 : 1.14); else if (a < .5) rect(x0, x0 + .14, y0, y0 + 2.3, .7); else rect(x0, x0 + 2.8, y0, y0 + .14, .7) } } // a patch, a strip of tar
  }
  layer = 3; ch = 2; for (let i = 0; i < 5; i++) rect(i * 8.8, i * 8.8 + .6, 0, 44, 1, 1); for (let i = 0; i < 3; i++) rect(0, 44, i * 44 / 3, i * 44 / 3 + .6, 1, 1)
  tile = high = 20; ch = 0; layer = 9; for (let y = 0; y < 6; y++) for (let x = 0; x < 5; x++) if (r() < .13) { const a = r(), x0 = x * 4 + .3 + 1.2 * a, y0 = y * 3.33 + .3 + a; rect(x0, x0 + .7 + 1.6 * r(), y0, y0 + .5 + 1.2 * r(), a < .5 ? 1.13 : .9) }
  for (layer = 10; layer < 12; layer++) {
    if (layer === 11) { for (let y = 0; y < 8; y++) for (let x = 0; x < 3; x++) rect(x * T / 3, (x + 1) * T / 3, y * 2.5, y * 2.5 + 2.5, near(.14)); along(2.5, 0, .04, .8); across(T / 3, 0, .04, .88) }
    rect(1.5, 7.2, 0, 2.6, .74); rect(11, 15.2, 0, 1.9, 1.33); rect(4, 10.5, 5, 7.8, 1.12); rect(15.6, 19, 0, 3.1, .82)
  }
  tile = 1.44; high = 2.3; const shade = (from: number, to: number, start: number) => { ch = 0; rect(0, 1.44, 0, 2.3, 1, 0); for (let y = start; y < 1.65; y += .005) { const t = Math.min(1, Math.max(0, (y - from) / (to - from))); rect(0, 1.44, y + .6, y + .605, 1, 1 - t * t * (3 - 2 * t)) } }
  const thing = (down: number, k: number) => { ch = 1; rect(0, 1.44, 0, 2.3, 1, 0); rect(0, 1.44, 0, .6 + down, 1, 1); ch = 2; rect(0, 1.44, 0, 2.3, 1, k / 2) }
  layer = 12; shade(.2, .75, .17); thing(.2, 1); rect(0, 1.44, .73, .79, .75)
  layer = 13; shade(.78, 1.55, .72); thing(.76, 1.15); rect(0, 1.44, .8, .87, .55); rect(0, 1.44, .87, 1, .75); for (let i = 0; i < 4; i++) rect(i * .36 + .19, i * .36 + .36, 1, 1.18, .48); rect(0, 1.44, 1.18, 1.23, .85)
  layer = 14; shade(.28, .56, .28); thing(.28, 1)
  const t = new DataArrayTexture(d, N, N, 15); t.wrapS = t.wrapT = RepeatWrapping; t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.anisotropy = 4; t.generateMipmaps = true; t.needsUpdate = true; return t
}
/** How brightly a group of rooms is lit against the mean, / 3: a texel is a room, or on the smaller pictures 2 x 2, 4 x 4 ... of them, each with groups of its own. So towers stay uneven from far away without sparkle. */
const groups = (() => { const r = some(5), t = new DataTexture(new Uint8Array(65536), 256, 256, RedFormat); t.mipmaps = []; for (let n = 256; n >= 1; n >>= 1) { const d = new Uint8Array(n * n), all = n < 8; for (let i = 0; i < d.length; i++) d[i] = all ? 85 : r() < .3 ? 255 : 17; t.mipmaps.push({ data: d, width: n, height: n } as never) }
  t.wrapS = t.wrapT = RepeatWrapping; t.minFilter = NearestMipmapLinearFilter; t.magFilter = NearestFilter; t.unpackAlignment = 1; t.needsUpdate = true; return t })()
let marks: DataArrayTexture | undefined
let rooms: DataArrayTexture | undefined
export const wallUniforms = () => ({ uWalls: { value: table }, uDice: { value: dice }, uRooms: { value: rooms ??= furniture() }, uMarks: { value: marks ??= marked() }, uGroups: { value: groups } })
