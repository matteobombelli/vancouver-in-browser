import { BufferGeometry, Color, Float32BufferAttribute } from 'three'
// The shapes of pipeline/shops/pack.py's parts, as boxes in a frame that stretches: a corner is frac * (W, H, D) + offset metres,
// so frames and handles keep their thickness at any size. x along the wall, y up, z out of the wall.
// Door models stand on y = 0 (their threshold) and z = 0 (the wall).

/** [fraction of W|H|D, plus metres] */
type C = [number, number]
interface Look { tint?: number; glow?: number; rough?: number; part?: number }
class Kit {
  off: number[] = []; frac: number[] = []; nor: number[] = []; col: number[] = []; info: number[] = []
  private push(p: C[], n: number[], c: Color, o: Look) {
    this.off.push(p[0][1], p[1][1], p[2][1]); this.frac.push(p[0][0], p[1][0], p[2][0]); this.nor.push(...n); this.col.push(c.r, c.g, c.b)
    this.info.push(o.tint ?? 0, o.glow ?? 0, o.part ?? -1, o.rough ?? .65)
  }
  quad(q: C[][], n: number[], colour: number, o: Look = {}) { const c = new Color(colour); for (const i of [0, 1, 2, 0, 2, 3]) this.push(q[i], n, c, o) }
  /** A thin sheet, seen from both sides: its back is made of triangles too, so that it shares the program of the other shapes. */
  sheet(q: C[][], n: number[], colour: number, o: Look = {}) { this.quad(q, n, colour, o); this.quad([...q].reverse(), n.map(v => -v), colour, o) }
  /** A box; the face against the wall is left out. */
  box(x0: C, x1: C, y0: C, y1: C, z0: C, z1: C, colour: number, o: Look = {}) {
    this.quad([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], [0, 0, 1], colour, o)
    this.quad([[x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1]], [1, 0, 0], colour, o)
    this.quad([[x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]], [-1, 0, 0], colour, o)
    this.quad([[x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0]], [0, 1, 0], colour, o)
    this.quad([[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]], [0, -1, 0], colour, o)
  }
  geometry() {
    const g = new BufferGeometry()
    g.setAttribute('position', new Float32BufferAttribute(this.off, 3)); g.setAttribute('aFrac', new Float32BufferAttribute(this.frac, 3))
    g.setAttribute('normal', new Float32BufferAttribute(this.nor, 3)); g.setAttribute('color', new Float32BufferAttribute(this.col, 3)); g.setAttribute('aInfo', new Float32BufferAttribute(this.info, 4))
    return g
  }
}
const L = (m = 0): C => [-.5, m], R = (m = 0): C => [.5, m], M = (f = 0, m = 0): C => [f, m]   // across: from the left edge, the right edge, the middle
const T = (m = 0): C => [1, m], Z = (m: number): C => [0, m], D = (m = 0): C => [1, m]              // from the top; metres off the wall; from the depth
const WHITE = 0xffffff, GLASS = 0x1c2a33, STEEL = 0xb6babd, STONE = 0x9a968d, BLACKISH = 0x17181a
const tinted: Look = { tint: 1 }, glass = (glow: number): Look => ({ glow, rough: .08 })

/** A box centred on the instance: boards, lamps, arms, paper. */
function box() { const k = new Kit(); k.box(L(), R(), M(-.5), M(.5), M(0, 0), M(0, 0), WHITE); const g = new Kit()
  g.box(L(), R(), M(-.5), M(.5), M(-.5), M(.5), WHITE, tinted); g.quad([[R(), M(-.5), M(-.5)], [L(), M(-.5), M(-.5)], [L(), M(.5), M(-.5)], [R(), M(.5), M(-.5)]], [0, 0, -1], WHITE, tinted); return g.geometry() }
/** A sloped sheet, high at the wall (y = H), low at depth D (y = 0), closed sides. */
function awning() {
  const k = new Kit(), o = tinted, a: C[] = [L(), T(), Z(0)], b: C[] = [R(), T(), Z(0)], c: C[] = [R(), Z(0), D()], d: C[] = [L(), Z(0), D()]
  k.sheet([a, d, c, b], [0, .707, .707], WHITE, o)
  k.sheet([[L(), Z(0), Z(0)], d, a, a], [-1, 0, 0], WHITE, o); k.sheet([c, [R(), Z(0), Z(0)], b, b], [1, 0, 0], WHITE, o)
  return k.geometry()
}
/** Frame, recessed-looking glass leaf (two if part 0), handle, transom light, kick rail, doormat (part 1). */
function shopDoor() {
  const k = new Kit()
  k.box(L(), R(), Z(-.25), T(), Z(-.03), Z(.045), WHITE, tinted)                       // surround and backing (also hides the window behind)
  k.box(L(.08), R(-.08), Z(.07), T(-.42), Z(.03), Z(.052), GLASS, glass(.5))             // the leaf's glass
  k.box(L(.08), R(-.08), T(-.33), T(-.06), Z(.03), Z(.052), GLASS, glass(.8))           // transom
  k.box(L(.08), R(-.08), Z(.07), Z(.34), Z(.05), Z(.065), WHITE, tinted)               // kick rail
  k.box(M(0, -.035), M(0, .035), Z(.07), T(-.42), Z(.05), Z(.068), WHITE, { tint: 1, part: 0 })
  k.box(M(.5, -.22), M(.5, -.18), Z(.85), Z(1.4), Z(.07), Z(.11), STEEL, { rough: .3 })  // pull handle
  k.box(M(0, -.16), M(0, -.12), Z(.85), Z(1.4), Z(.07), Z(.11), STEEL, { rough: .3, part: 0 })
  k.box(L(.02), R(-.02), Z(-.1), Z(.035), Z(.02), Z(.42), 0x2b2a28, { part: 1 })       // mat on the threshold
  return k.geometry()
}
/** Lobby: stone surround, double glass doors, side lights (part 0), canopy lamps (part 1; the canopy slab is a box of its own). */
function lobby() {
  const k = new Kit()
  k.box(L(), R(), Z(-.3), T(), Z(-.03), Z(.04), WHITE, tinted)
  // the doors: two leaves in the middle, 2 m together
  for (const s of [-1, 1]) {
    const a = s < 0 ? M(0, -.98) : M(0, .04), b = s < 0 ? M(0, -.04) : M(0, .98)
    k.box(a, b, Z(.06), T(-.55), Z(.02), Z(.055), GLASS, glass(.9))
    k.box(a, b, Z(.06), Z(.22), Z(.05), Z(.065), STEEL, { rough: .35 })
    k.box(M(0, s * .2 - .022), M(0, s * .2 + .022), Z(.8), Z(1.6), Z(.08), Z(.12), STEEL, { rough: .3 })
  }
  k.box(M(0, -.98), M(0, .98), T(-.47), T(-.09), Z(.02), Z(.055), GLASS, glass(1.2))
  k.box(L(.09), M(0, -1.08), Z(.3), T(-.09), Z(.02), Z(.055), GLASS, { glow: 1.1, rough: .08, part: 0 })
  k.box(M(0, 1.08), R(-.09), Z(.3), T(-.09), Z(.02), Z(.055), GLASS, { glow: 1.1, rough: .08, part: 0 })
  for (const x of [-1.25, 1.25]) k.box(M(0, x - .06), M(0, x + .06), Z(1.9), Z(2.2), Z(.05), Z(.14), 0xffe3b0, { glow: 4, part: 2 })
  k.box(L(.05), R(-.05), Z(-.1), Z(.03), Z(.02), Z(.9), STONE, {})                     // landing stone
  return k.geometry()
}
/** Panel door with frame. Parts 1-3: three door styles; 4: porch light; 5: handle (and lamp); 6: flat porch roof; 7: gable porch. */
function door() {
  const k = new Kit(), trim = 0xdedbd2
  k.box(L(), R(), Z(-.3), T(), Z(-.03), Z(.04), trim)
  k.box(L(.1), R(-.1), Z(0), T(-.1), Z(.03), Z(.055), WHITE, tinted)
  const panel = (x0: C, x1: C, y0: C, y1: C, part: number) => k.box(x0, x1, y0, y1, Z(.05), Z(.068), 0xc4c4c4, { tint: 1, part })
  const lite = (x0: C, x1: C, y0: C, y1: C, part: number) => k.box(x0, x1, y0, y1, Z(.05), Z(.07), 0x2a3942, { glow: .55, rough: .08, part })
  // 1: six panels with a fanlight
  for (const [a, b] of [[L(.2), M(0, -.05)], [M(0, .05), R(-.2)]] as C[][]) { panel(a, b, Z(.22), Z(.82), 1); panel(a, b, Z(.98), T(-.72), 1) }
  lite(L(.22), R(-.22), T(-.52), T(-.24), 1)
  // 2: craftsman: a band of lights above two tall panels
  lite(L(.2), R(-.2), T(-.62), T(-.22), 2); panel(L(.2), M(0, -.05), Z(.2), T(-.8), 2); panel(M(0, .05), R(-.2), Z(.2), T(-.8), 2)
  // 3: modern: one narrow tall light
  lite(M(0, -.3), M(0, -.14), Z(.3), T(-.25), 3); for (const y of [.55, 1.05, 1.55]) panel(M(0, -.05), R(-.16), Z(y), Z(y + .04), 3)
  k.box(R(-.24), R(-.17), Z(.95), Z(1.08), Z(.06), Z(.1), 0xc9b27a, { rough: .3, part: 5 })
  k.box(L(-.2), L(-.08), Z(1.72), Z(1.98), Z(0), Z(.13), 0xffd9a0, { glow: 4, part: 4 })
  // porch roofs, on two brackets
  for (const [part, gable] of [[6, false], [7, true]] as [number, boolean][]) {
    const o = { part }, roof = 0x3d3b39
    for (const x of [L(-.1), R(.04)]) k.box(x, [x[0], x[1] + .06], T(-.25), T(.1), Z(0), Z(.09), trim, o)
    if (!gable) k.box(L(-.28), R(.28), T(.1), T(.2), Z(0), Z(.85), trim, o)
    else {
      const a: C[] = [L(-.28), T(.08), Z(0)], b: C[] = [R(.28), T(.08), Z(0)], c: C[] = [R(.28), T(.08), Z(.8)], d: C[] = [L(-.28), T(.08), Z(.8)], e: C[] = [M(), T(.55), Z(0)], f: C[] = [M(), T(.55), Z(.8)]
      k.quad([a, d, f, e], [-.6, .8, 0], roof, o); k.quad([c, b, e, f], [.6, .8, 0], roof, o); k.quad([d, c, f, f], [0, 0, 1], trim, o)
      k.quad([b, c, d, a], [0, -1, 0], trim, o)
    }
  }
  return k.geometry()
}
/** Flights of 1..6 steps (part n-1) rising H over depth D from the ground at z = D up to the door at z = 0, with a rail on each side. */
function steps() {
  const k = new Kit()
  for (let n = 1; n <= 6; n++) {
    const o = { tint: 1, part: n - 1 }, run = 1 / (n + 1.6)          // the top landing is deeper than a tread
    for (let i = 0; i < n; i++) {
      const z1 = i === n - 1 ? 1 - (n - 1) * run : (n - i) * run
const y0 = i ? M(i / n) : Z(-.6), y1 = M((i + 1) / n, -.04), top = M((i + 1) / n), z0 = i === n - 1 ? Z(0) : M(1 - (n - 1) * run + (n - 2 - i) * run), z = i === n - 1 ? z1 : 1 - i * run, f = M(z, -.028), RISER = 0xb8b8b8
      k.quad([[L(), y0, f], [R(), y0, f], [R(), y1, f], [L(), y1, f]], [0, 0, 1], RISER, o); k.quad([[R(), y0, f], [R(), y0, z0], [R(), y1, z0], [R(), y1, f]], [1, 0, 0], RISER, o); k.quad([[L(), y0, z0], [L(), y0, f], [L(), y1, f], [L(), y1, z0]], [-1, 0, 0], RISER, o)
      const s0 = M(z, -.026), under = M((i + 1) / n, -.065); k.quad([[L(), under, s0], [R(), under, s0], [R(), y1, s0], [L(), y1, s0]], [0, 0, 1], 0x4c4c4c, o) // the shadow under the tread
      k.box(L(-.02), R(.02), y1, top, z0, M(z), WHITE, o)
    }
    if (n < 3) continue
    for (const x of [L(.04), R(-.08)]) {
      const x1: C = [x[0], x[1] + .04], y = .9
      k.box(x, x1, M(1, 0), M(1, y), Z(.05), Z(.09), BLACKISH, { part: n - 1 })
      k.box(x, x1, M(1 / n, 0), M(1 / n, y), M(1, -.09), M(1, -.05), BLACKISH, { part: n - 1 })
      const top: C[] = [x, M(1, y), Z(.05)], low: C[] = [x, M(1 / n, y), M(1, -.05)], top1: C[] = [x1, M(1, y), Z(.05)], low1: C[] = [x1, M(1 / n, y), M(1, -.05)]
      k.quad([low, low1, top1, top], [0, .85, .5], BLACKISH, { part: n - 1 })
      for (const q of [[low, top, top, low], [low1, top1, top1, low1]]) k.quad([q[0], [q[0][0], [q[0][1][0], q[0][1][1] - .06], q[0][2]], [q[1][0], [q[1][1][0], q[1][1][1] - .06], q[1][2]], q[1]], [x[0] < 0 ? -1 : 1, 0, 0], BLACKISH, { part: n - 1 })
    }
  }
  return k.geometry()
}
/** Sectional / roll-up garage door with ribs; part 1: a row of small windows. */
function garage() {
  const k = new Kit()
  k.box(L(), R(), Z(-.3), T(), Z(-.03), Z(.035), 0x55524d)
  k.box(L(.1), R(-.1), Z(0), T(-.1), Z(.02), Z(.05), WHITE, tinted)
  for (let i = 1; i < 6; i++) k.box(L(.1), R(-.1), M(i / 6, -.055), M(i / 6, -.02), Z(.045), Z(.062), 0x9a9a9a, tinted)
  for (let i = 0; i < 4; i++) k.box(M(-.45 + i * .25, .03), M(-.2 + i * .25, -.13), M(5 / 6, -.01), M(1, -.2), Z(.05), Z(.066), GLASS, { rough: .1, glow: .1, part: 1 })
  k.box(M(0, -.07), M(0, .07), Z(.75), Z(.82), Z(.05), Z(.09), BLACKISH)
  return k.geometry()
}
/** A round table and two chairs. */
function cafe() {
  const k = new Kit(), b = (x: number, w: number, y: number, h: number, z: number, d: number, o: Look = tinted) => k.box(Z(x - w / 2), Z(x + w / 2), Z(y), Z(y + h), Z(z - d / 2), Z(z + d / 2), WHITE, o)
  b(0, .62, .72, .03, 0, .62); b(0, .06, 0, .72, 0, .06); b(0, .34, 0, .03, 0, .34)
  for (const s of [-1, 1]) {
    b(s * .55, .4, .43, .04, 0, .4); b(s * .73, .04, .47, .42, 0, .4)
    for (const i of [-.16, .16]) for (const z of [-.16, .16]) b(s * .55 + i, .03, 0, .43, z, .03)
  }
  return k.geometry()
}
export const models = { box, awning, shopDoor, lobby, door, steps, garage, cafe }
