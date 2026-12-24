import { along, across, AMBER, BEACON, belly, bigWheels, BOARD, BONE, GLASS, GLOSS, HEAD, HUB, LETTERS, PAINT, PLATE, SECOND, slab, TAIL, TRIM, type B, type P } from './build'
import { BODY, dress, loft, wheels, type Body } from './cars'
import { WORDS } from './signs'
/** Vehicles that work: taxi, police, ambulance, fire engine, delivery van, trucks. Nobody's in particular: no firm's colours, no logos. Metres; front along -z; sizes and axles as in kinds.ts. */
const BLUE = 0x173f86, WHITE = 0xe4e6e7, STEEL = 0x9fa4a8, FRAME = 0x17181a
/** A stripe that follows the side of a car body. */
function stripe(b: B, d: Body, y0: number, y1: number, z0: number, z1: number, k: number, hex: number) {
  const n = 6, x = (z: number) => d.W / 2 * (1 - (d.taper ?? .2) * Math.max(0, (Math.abs(z / d.L) - .36) / .14) ** 2.6) + .006
  for (const s of [-1, 1]) for (let i = 0; i < n; i++) { const u = z0 + (z1 - z0) * i / n, v = z0 + (z1 - z0) * (i + 1) / n, q: P[] = [[s * x(u), y0, u], [s * x(v), y0, v], [s * x(v), y1, v], [s * x(u), y1, u]]; if (s < 0) b.quad(q[0], q[1], q[2], q[3], k, hex); else b.quad(q[1], q[0], q[3], q[2], k, hex) }
}
/** A bar of blue and red lights across the roof. */
function beacons(b: B, y: number, z: number, hw: number, fine: number) {
  b.box(TRIM, -hw, hw, y, y + .035, z - .13, z + .13); for (const s of [-1, 1]) b.box(BEACON, Math.min(s * .16, s * hw), Math.max(s * .16, s * hw), y + .035, y + .125, z - .125, z + .125, s < 0 ? 0xa01018 : 0x1030b0)
  if (fine) b.box(HUB, -.15, .15, y + .035, y + .1, z - .11, z + .11, 0xc4c9cc)
}
const TALL: Body = { L: 6.2, W: 2.05, H: 2.75, r: .36, sill: .3, belt: [1.3, 1.36], ws: -.385, rf: -.275, rr: .48, rb: .497, doors: [-.35, -.18, .1], blind: true, taper: .07, axles: [-2.1 / 6.2, 1.9 / 6.2],
  top: [[-.5, .82], [-.487, 1.02], [-.45, 1.18], [-.385, 1.3], [-.33, 1.95], [-.275, 2.48], [-.17, 2.71], [.3, 2.75], [.48, 2.7], [.489, 2.62], [.497, 1.4], [.5, .9]] }
/** The front of a van, to carry a box or a cabin: ends at `end` (z / L). */
export const van = (L: number, W: number, axles: [number, number]): Body => { const f = (m: number) => -.5 + m / L; return { L, W, H: 2.35, r: .38, sill: .34, belt: [1.28, 1.34], ws: f(.95), rf: f(1.55), rr: f(2.7), rb: f(2.8), doors: [f(1.15), f(2.2), 9], blind: true, taper: .1, axles: [axles[0] / L, axles[1] / L],
  top: [[-.5, .86], [f(.08), 1.05], [f(.35), 1.17], [f(.95), 1.3], [f(1.25), 1.86], [f(1.55), 2.22], [f(1.9), 2.35], [f(3.2), 2.35]] } }
export function vanFront(b: B, d: Body, end: number, fine: number) {
  loft(b, d, fine, end / d.L); const h = d.L / 2, hw = d.W / 2 * .92
  for (const s of [-1, 1]) {
    b.box(HEAD, s * hw * .72 - .17, s * hw * .72 + .17, .76, .92, -h - .03, -h + .06); b.box(AMBER, s * hw * .98 - .035, s * hw * .98 + .035, .76, .92, -h - .02, -h + .12)
    const x = s * (hw + .2), z = -h + 1.15; if (fine) b.box(TRIM, Math.min(s * hw * .93, x), Math.max(s * hw * .93, x), 1.42, 1.47, z, z + .05); b.box(TRIM, x - .09, x + .09, 1.36, 1.72, z - .05, z + .07)
  }
  b.box(TRIM, -hw * .52, hw * .52, .62, .9, -h - .035, -h, FRAME); b.box(TRIM, -hw * .9, hw * .9, .4, .58, -h - .05, -h + .1, FRAME); across(b, PLATE, -.15, .15, .44, .56, -h - .055, -1)
}
/** Lamps, plate and bumper at the back of anything square. */
function stern(b: B, hw: number, z: number, y: number, fine: number) {
  for (const s of [-1, 1]) { b.box(TAIL, s * (hw - .2) - .13, s * (hw - .2) + .13, y, y + .12, z, z + .03); b.box(AMBER, s * (hw - .42) - .07, s * (hw - .42) + .07, y, y + .12, z, z + .03) }
  b.box(TRIM, -hw * .94, hw * .94, y - .2, y - .06, z - .1, z + .02, FRAME); if (fine) across(b, PLATE, -.16, .16, y - .02, y + .1, z + .035, 1)
}
/** A flat-fronted truck cab from the nose at z0 to its back at z1; `foot` = where its underside is. Wheels come from bigWheels(). */
function cab(b: B, z0: number, z1: number, hw: number, foot: number, H: number, axle: number, fine: number, k = PAINT, hex?: number, crew = false) {
  const r = .48, line: [number, number][] = [...belly(z0 + .04, z1, foot, axle < z1 ? [axle] : [], r, .09, fine), [z1, H - .06], [z1 - .08, H], [z0 + .55, H], [z0 + .36, H - .09], [z0 + .06, 1.62], [z0, 1.4], [z0, foot + .12]]
  slab(b, line, hw, .07, k, hex, (_, y) => y < 1.05 ? [TRIM, FRAME] : [k, hex])
  const y0 = 1.62, y1 = H - .3, zw = (y: number) => z0 + .06 + .3 * (y - 1.62) / (H - 1.71) - .012, w = hw - .13 // windscreen, side windows, grille, lamps, mirrors, steps
  b.quad([w, y0 + .06, zw(y0 + .06)], [-w, y0 + .06, zw(y0 + .06)], [-w + .05, y1 + .08, zw(y1 + .08)], [w - .05, y1 + .08, zw(y1 + .08)], GLASS)
  for (const [a, c] of crew ? [[z0 + .42, z0 + 1.2], [z0 + 1.35, z1 - .25]] : [[z0 + .42, Math.min(z1 - .25, z0 + 1.45)]]) for (const s of [-1, 1]) {
    const x = s * (hw + .006), q: P[] = [[x, y0 - .06, a], [x, y0 - .06, c], [x, y1, c], [x, y1, a + .16]]; if (s < 0) b.quad(q[0], q[1], q[2], q[3], GLASS); else b.quad(q[1], q[0], q[3], q[2], GLASS)
    if (fine > 1) for (const z of [a - .06, c + .07]) along(b, TRIM, s * (hw + .004), z - .006, z + .006, foot + .3, y1 + .06); if (fine) b.box(TRIM, Math.min(x, x + s * .02), Math.max(x, x + s * .02), 1.35, 1.39, c - .2, c - .02)
  }
  b.box(TRIM, -hw * .66, hw * .66, 1.02, 1.4, z0 - .02, z0 + .02, FRAME); if (fine) for (let i = 0; i < 4; i++) b.box(HUB, -hw * .62, hw * .62, 1.07 + i * .085, 1.095 + i * .085, z0 - .03, z0 - .02, 0x7d8286)
  b.box(TRIM, -hw * .98, hw * .98, foot - .08, foot + .24, z0 - .08, z0 + .1, 0x25272a); across(b, PLATE, -.16, .16, foot, foot + .13, z0 - .085, -1)
  for (const s of [-1, 1]) {
    b.box(HEAD, s * (hw - .33) - .17, s * (hw - .33) + .17, foot + .3, foot + .46, z0 - .03, z0 + .02); b.box(AMBER, s * (hw - .08) - .06, s * (hw - .08) + .06, foot + .3, foot + .46, z0 - .02, z0 + .08)
    const x = s * (hw + .2); if (fine) { b.box(TRIM, Math.min(s * hw, x), Math.max(s * hw, x), y1 - .02, y1 + .02, z0 + .16, z0 + .2); b.box(TRIM, Math.min(s * hw, x), Math.max(s * hw, x), y0 + .06, y0 + .09, z0 + .16, z0 + .2) } b.box(TRIM, x - .11, x + .11, y0 + .02, y1 + .03, z0 + .08, z0 + .18)
  }
}
const chassis = (b: B, z0: number, z1: number, y0 = .62, y1 = .95) => { for (const s of [-1, 1]) b.box(TRIM, s * .42 - .05, s * .42 + .05, y0, y1, z0, z1, FRAME) }
/** A plain box body with aluminium edges and a roll-up door behind. */
function cargo(b: B, z0: number, z1: number, hw: number, y0: number, H: number, fine: number, k: number, hex?: number) {
  slab(b, [[z0, y0], [z1, y0], [z1, H], [z0, H]], hw, .04, k, hex)
  for (const s of [-1, 1]) { const x = s * (hw + .004); along(b, HUB, x, z0, z1, y0, y0 + .09, 0, STEEL); along(b, HUB, x, z0, z1, H - .08, H, 0, STEEL); if (fine > 1) for (let z = z0 + .6; z < z1; z += .6) along(b, HUB, x, z - .008, z + .008, y0 + .1, H - .09, 0, 0xb9bdc0) }
  across(b, HUB, -hw + .02, hw - .02, H - .16, H - .02, z1 + .004, 1, 0, STEEL); across(b, GLOSS, -hw + .12, hw - .12, y0 + .1, H - .2, z1 + .006, 1, 0, 0xc6cacc)
  if (fine) for (let y = y0 + .3; y < H - .3; y += .3) across(b, HUB, -hw + .12, hw - .12, y, y + .012, z1 + .009, 1, 0, 0x7d8286)
}
const MAKE: Record<string, (b: B, fine: number) => void> = {
  taxi(b, fine) {
    const d = BODY.sedan; loft(b, d, fine); dress(b, d, fine); wheels(b, d, fine)
    b.box(TRIM, -.3, .3, 1.42, 1.47, -.1, .12); slab(b, [[-.07, 1.46], [.09, 1.46], [.05, 1.6], [-.03, 1.6]], .27, .012, BOARD, 0xf2ead2); if (fine) { across(b, LETTERS, -.17, .17, 1.485, 1.575, -.085, -1, WORDS.TAXI, 0x202020); across(b, LETTERS, -.17, .17, 1.485, 1.575, .105, 1, WORDS.TAXI, 0x202020) }
    if (fine) stripe(b, d, .66, .74, -1.0, 1.0, GLOSS, 0x22252a)
  },
  police(b, fine) {
    const d = BODY.suv; loft(b, d, fine); dress(b, d, fine); wheels(b, d, fine); beacons(b, 1.74, -.05, .56, fine)
    stripe(b, d, .6, .86, -.96, .96, GLOSS, BLUE); stripe(b, d, .9, .93, -2.0, 1.95, GLOSS, BLUE)
    if (fine) for (const s of [-1, 1]) along(b, LETTERS, s * (d.W / 2 + .013), -.72, .72, .62, .84, WORDS.POLICE, WHITE); across(b, LETTERS, -.42, .42, .74, .88, d.L / 2 + .05, 1, WORDS.POLICE, BLUE)
  },
  delivery(b, fine) { loft(b, TALL, fine); dress(b, TALL, fine); wheels(b, TALL, fine) },
  ambulance(b, fine) {
    const L = 6.6, h = L / 2, d = van(L, 2.05, [-2.1, 1.9]), z = -h + 2.3; vanFront(b, d, z + .1, fine); wheels(b, d, fine)
    slab(b, [...belly(z, h, .5, [1.9], .38, .09, fine), [h, 2.82], [h - .06, 2.86], [z + .25, 2.86], [z, 2.62]], 1.1, .06, PAINT, undefined, (_, y) => y < .8 ? [TRIM, FRAME] : [PAINT])
    for (const s of [-1, 1]) {
      const x = s * 1.106; along(b, GLOSS, x, z + .08, h - .08, 1.06, 1.24, 0, BLUE); along(b, GLOSS, x, z + .08, h - .08, 1.27, 1.33, 0, 0xe0a51e); along(b, GLASS, x, .9, 1.5, 1.75, 2.15); if (fine) { along(b, LETTERS, x, -.75, .75, 1.75, 2.02, WORDS.AMBULANCE, BLUE); for (const e of [.5, 1.62]) along(b, TRIM, s * 1.105, e, e + .012, .7, 2.6) }
      b.box(BEACON, s * .85 - .16, s * .85 + .16, 2.62, 2.74, h, h + .04, s < 0 ? 0xa01018 : 0x1030b0); b.box(BEACON, s * 1.1 - .02, s * 1.1 + .02, 2.62, 2.74, z + .3, z + .6, 0xa01018)
      across(b, GLASS, s * .5 - .28, s * .5 + .28, 1.6, 2.15, h + .006, 1)
    }
    if (fine) across(b, LETTERS, -.6, .6, 2.3, 2.5, h + .008, 1, WORDS.AMBULANCE, BLUE); across(b, GLOSS, -1.02, 1.02, 1.06, 1.24, h + .005, 1, 0, BLUE); if (fine) across(b, TRIM, -.006, .006, .7, 2.25, h + .009, 1)
    beacons(b, 2.36, -h + 1.95, .72, fine); stern(b, 1.1, h, .82, fine)
  },
  truck(b, fine) {
    const h = 4.25; cab(b, -h, -2.35, 1.16, .56, 2.62, -3, fine); chassis(b, -2.4, h - .15); cargo(b, -2.2, h, 1.225, 1.02, 3.4, fine, SECOND); stern(b, 1.2, h - .02, .74, fine)
    if (fine) { b.box(HUB, .55, 1.12, .5, .92, -1.7, -.6, 0x8e9396); b.box(TRIM, -1.1, -.6, .5, .92, -1.7, -1.0, FRAME); for (const s of [-1, 1]) for (const z of [-.3, .1]) b.box(HUB, s * 1.17 - .015, s * 1.17 + .015, .55 + (z > 0 ? .25 : 0), .6 + (z > 0 ? .25 : 0), -.4, 1.4, STEEL) }
    slab(b, [[-2.95, 2.62], [-2.4, 2.62], [-2.4, 3.2]], .95, .05, PAINT) // the wind deflector
    bigWheels(b, [-3], [2.2], 1.225, .48, fine)
  },
  garbage(b, fine) {
    const h = 4.6; cab(b, -h, -2.7, 1.2, .52, 2.75, -3.3, fine); chassis(b, -2.8, h - .8)
    slab(b, [[-2.45, 1], [h - 1.25, 1], [h - 1.25, 3.38], [h - 1.45, 3.5], [-2.3, 3.5], [-2.45, 3.35]], 1.25, .07, SECOND)
    slab(b, [[h - 1.23, .75], [h - .1, .75], [h, .95], [h, 1.5], [h - .35, 1.65], [h - .2, 2.7], [h - .75, 3.45], [h - 1.23, 3.45]], 1.2, .05, SECOND, undefined, (z, y) => z > h - .4 && y > 1 && y < 2.2 ? [TRIM, FRAME] : [SECOND])
    for (const s of [-1, 1]) { if (fine) for (let z = -1.7; z < h - 1.5; z += .85) b.box(SECOND, Math.min(s * 1.24, s * 1.29), Math.max(s * 1.24, s * 1.29), 1.05, 3.4, z - .04, z + .04); b.box(HUB, s * 1.23 - .03, s * 1.23 + .03, 1.7, 3.0, h - .95, h - .87, 0xb8bcbf); b.box(TRIM, s * .9 - .3, s * .9 + .3, .5, .56, h - .1, h + .02); b.box(TRIM, s * .9 - .04, s * .9 + .04, .5, .85, h - .1, h - .04) }
    b.box(BEACON, -.1, .1, 3.45, 3.57, h - .9, h - .7, 0xe08a10); stern(b, 1.2, h - .02, 1.02, fine); bigWheels(b, [-3.3], [1.65, 2.95], 1.25, .5, fine)
  },
  concrete(b, fine) {
    const h = 4.5; cab(b, -h, -2.65, 1.18, .54, 2.68, -3.2, fine); chassis(b, -2.7, h - .5, .7, 1.05)
    // the drum turns about an axis that rises towards the back: modelled lying along z, tilted by its bone
    const n = [10, 16, 26][fine], ring: [number, number][] = [[-2.3, .35], [-2.2, .78], [-1.2, 1.1], [.2, 1.13], [1.6, .85], [2.55, .52], [2.6, .42]]; b.now.bone = BONE.drum
    for (let i = 0; i + 1 < ring.length; i++) for (let j = 0; j < n; j++) {
      const at = (r: [number, number], a: number): P => [Math.cos(a) * r[1], Math.sin(a) * r[1], r[0]], u = j / n * 2 * Math.PI, v = (j + 1) / n * 2 * Math.PI, band = (Math.floor((j / n + i * .17) * 4) & 1) > 0 && i > 0 && i < 5
      b.quad(at(ring[i], u), at(ring[i], v), at(ring[i + 1], v), at(ring[i + 1], u), band ? SECOND : GLOSS, band ? undefined : WHITE)
    }
    b.now.bone = 0
    slab(b, [[-2.45, 1.05], [-1.9, 1.05], [-1.9, 2.0], [-2.45, 2.0]], .7, .04, HUB, STEEL); for (const s of [-1, 1]) { b.tube([s * .55, 1.05, 2.4], [s * .3, 2.35, 2.35], .06, .06, 6, TRIM, FRAME); b.box(TRIM, s * 1.0 - .22, s * 1.0 + .22, 1.12, 1.17, 1.2, 3.6, FRAME) }
    slab(b, [[2.75, 2.9], [3.25, 3.65], [3.4, 3.62], [3.1, 2.8]], .42, .02, GLOSS, WHITE); b.tube([0, 2.75, 3.1], [0, 1.3, 4.3], .2, .17, 7, HUB, STEEL); b.box(HUB, -1.05, -.75, 1.2, 2.0, -1.6, -.9, STEEL)
    stern(b, 1.2, h - .25, .86, fine); bigWheels(b, [-3.2], [1.75, 3.05], 1.25, .5, fine)
  },
  'fire engine'(b, fine) {
    const h = 4.75, body = h; cab(b, -h, -1.35, 1.22, .5, 2.95, -3.2, fine, PAINT, undefined, true); beacons(b, 2.96, -h + .75, .95, fine)
    slab(b, [...belly(-1.25, body, .55, [2.4], .52, .1, fine), [body, 2.75], [-1.25, 2.75]], 1.24, .05, PAINT, undefined, (_, y) => y < .9 ? [TRIM, FRAME] : [PAINT])
    for (const s of [-1, 1]) { // roller shutters, the white stripe, ladders on top
      const x = s * 1.246; for (const [a, c, y] of [[-1.1, .1, .75], [.25, 1.65, .75], [1.8, 3.0, 1.35], [3.15, 4.6, .75]]) { along(b, HUB, x, a, c, y, 2.35, 0, STEEL); if (fine) for (let e = y + .2; e < 2.3; e += .2) along(b, HUB, s * 1.249, a, c, e, e + .012, 0, 0x6d7276) }
      along(b, GLOSS, s * 1.227, -h + .15, -1.45, 1.18, 1.32, 0, WHITE); along(b, GLOSS, s * 1.25, -1.2, body - .05, 2.45, 2.59, 0, WHITE); if (fine) along(b, LETTERS, s * 1.229, -h + 1.95, -h + 2.95, .78, 1.05, WORDS.FIRE, WHITE)
      b.tube([s * .62, 3.0, -.9], [s * .62, 3.0, body - .2], .035, .035, fine ? 6 : 4, HUB, 0xc3c7ca); b.box(BEACON, s * 1.05 - .1, s * 1.05 + .1, 2.6, 2.72, body, body + .04, 0xa01018)
    }
    if (fine) for (let z = -.8; z < body - .3; z += .4) b.tube([-.62, 3.0, z], [.62, 3.0, z], .018, .018, 4, HUB, 0xc3c7ca); b.box(TRIM, -.9, .9, 2.7, 2.95, -1.1, .9, 0x2a2d30); across(b, HUB, -.9, .9, .9, 2.4, body + .005, 1, 0, STEEL)
    for (const s of [-1, 1]) for (let i = 0; i < 5; i++) across(b, GLOSS, s * 1.05 - .14, s * 1.05 + .14, .8 + i * .3, .95 + i * .3, body + .007, 1, 0, 0xe0c21e)
    stern(b, 1.2, body, .72, fine); bigWheels(b, [-3.2], [2.4], 1.24, .52, fine)
  },
  tractor(b, fine) {
    const h = 3.1, r = .5 // a bonnet, a cab, a sleeper with a fairing
    slab(b, [...belly(-h + .05, -1.35, .62, [-2.1], r, .1, fine), [-1.35, 1.75], [-h + .5, 1.62], [-h + .08, 1.45], [-h, 1.2]], 1.02, .1, PAINT, undefined, (_, y) => y < .75 ? [TRIM, FRAME] : [PAINT])
    slab(b, [[-1.45, .7], [1.0, .7], [1.0, 3.1], [.9, 3.55], [.55, 3.6], [-.35, 3.2], [-.75, 2.72], [-1.1, 2.62], [-1.42, 1.72]], 1.2, .08, PAINT)
    b.quad([1.02, 1.86, -1.41], [-1.02, 1.86, -1.41], [-.95, 2.56, -1.14], [.95, 2.56, -1.14], GLASS)
    for (const s of [-1, 1]) {
      const x = s * 1.206; along(b, GLASS, x, -1.08, -.25, 1.72, 2.5); along(b, GLASS, x, .25, .7, 2.0, 2.4); if (fine) for (const z of [-1.18, -.14]) along(b, TRIM, s * 1.203, z, z + .012, .85, 2.6)
      b.box(HEAD, s * .78 - .16, s * .78 + .16, .98, 1.16, -h - .02, -h + .1); b.box(AMBER, s * 1.0 - .04, s * 1.0 + .04, .98, 1.16, -h + .02, -h + .2); b.tube([s * 1.0, .95, .95], [s * 1.0, 3.5, 1.05], .075, .075, fine ? 9 : 5, HUB, 0xbfc4c7)
      b.tube([s * .98, .72, -.75], [s * .98, .72, .75], .3, .3, [7, 12, 18][fine], HUB, 0xb9bec1, true); if (fine) b.box(TRIM, Math.min(s * 1.2, s * 1.42), Math.max(s * 1.2, s * 1.42), 2.46, 2.49, -1.2, -1.16); b.box(TRIM, s * 1.42 - .1, s * 1.42 + .1, 1.85, 2.5, -1.26, -1.16)
      b.box(TRIM, s * .98 - .24, s * .98 + .24, 1.08, 1.12, 1.25, 2.95, FRAME); b.box(TAIL, s * .7 - .12, s * .7 + .12, .82, .94, h - .02, h + .02)
    }
    b.box(HUB, -.62, .62, .85, 1.42, -h - .03, -h + .03, 0xc3c7ca); if (fine) for (let i = 0; i < 9; i++) b.box(TRIM, -.56 + i * .13, -.5 + i * .13, .9, 1.38, -h - .04, -h - .03, FRAME); b.box(HUB, -1.18, 1.18, .42, .74, -h - .1, -h + .12, 0xa9aeb1)
    across(b, PLATE, -.16, .16, .5, .62, -h - .105, -1); chassis(b, .9, h, .7, .98); b.box(TRIM, -.45, .45, .98, 1.1, 1.4, 2.3, FRAME); bigWheels(b, [-2.1], [1.25, 2.55], 1.22, r, fine, 0xc4c8ca)
  },
  trailer(b, fine) {
    const h = 6.8; cargo(b, -h, h, 1.275, 1.12, 4, fine, SECOND); for (const s of [-1, 1]) { b.box(TRIM, s * .6 - .06, s * .6 + .06, .25, 1.1, -3.9, -3.78, FRAME); b.box(TRIM, s * .45 - .05, s * .45 + .05, .8, 1.12, 2.6, 5.9, FRAME); along(b, TRIM, s * 1.15, -2.4, 2.6, .5, .95, 0, 0x2b2e31); if (fine) for (let z = -h + .5; z < h; z += 1.2) b.box(AMBER, s * 1.28 - .01, s * 1.28 + .01, 1.14, 1.19, z, z + .1) }
    b.box(TRIM, -1.15, 1.15, .52, .62, h - .1, h, 0xb02020); for (const s of [-1, 1]) b.box(TRIM, s * .7 - .04, s * .7 + .04, .55, .8, h - .1, h - .04); stern(b, 1.25, h - .02, .92, fine); if (fine) for (const s of [-1, 1]) across(b, HUB, s * .5 - .02, s * .5 + .02, 1.2, 3.8, h + .02, 1, 0, 0x8a8f92)
    bigWheels(b, [], [3.55, 4.85], 1.27, .5, fine)
  },
}
export const works = (b: B, name: string, fine: number) => MAKE[name](b, fine)
export const isWork = (name: string) => name in MAKE
