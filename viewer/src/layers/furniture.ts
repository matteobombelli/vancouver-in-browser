import { BoxGeometry, BufferAttribute, BufferGeometry, CanvasTexture, CircleGeometry, Color, CylinderGeometry, DynamicDrawUsage, InstancedBufferAttribute, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, SRGBColorSpace, TorusGeometry, Vector3 } from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
import { offsets, parts, type Tile } from '../core/parts'
// Street furniture, one file per source tile (pipeline/furniture/pack.py). Every model stands at the origin with its front (or arm) along -z.
// The common things are instanced in buffers of a fixed size, filled nearest first; the rest are merged into one mesh per 250 m square of a
// tile ("baked"), one more per tile for the big ones.
const CELL = 125, BLOCK = 250, FAR = 700, BIG = 500, NEAR = 300
const paint = (g: BufferGeometry, hex: number) => {
  const c = new Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3)
  for (let i = 0; i < n; i++) c.toArray(a, i * 3)
  g.deleteAttribute('uv'); return g.setAttribute('color', new BufferAttribute(a, 3))
}
/** A per-vertex number: which lens, how brightly it glows, whether the instance colour applies. */
const mark = (name: string, value: number, g: BufferGeometry) => g.setAttribute(name, new BufferAttribute(new Float32Array(g.attributes.position.count).fill(value), 1))
const box = (c: number, w: number, h: number, d: number, x = 0, y = 0, z = 0) => paint(new BoxGeometry(w, h, d).translate(x, y, z), c)
/** Upright tapered tube from y0 to y1. */
const tube = (c: number, r0: number, r1: number, y0: number, y1: number, sides = 6, x = 0, z = 0) =>
  paint(new CylinderGeometry(r1, r0, y1 - y0, sides).translate(x, (y0 + y1) / 2, z), c)
const join = (...g: BufferGeometry[]) => mergeGeometries(g.map(x => x.index ? x : x.setIndex([...Array(x.attributes.position.count).keys()])))!
const STEEL = 0x8b9093, DARK = 0x1f2422, RED = 0xb3201b, WOOD = 0x7a5a38, WHITE = 0xe8e8e2, CABINET = 0x77817a
const CAPS = [RED, 0x1f5fc4, 0x2c8a3a, 0xe8c21c, RED, 0xdfe6f2].map(c => new Color(c))

// ---- signal heads: lens 1 red, 2 amber, 3 green, 4 hand, 5 walking figure
/** A round lens facing -x, under a hood. */
const lens = (id: number, colour: number, y: number) => [
  mark('lens', id, paint(new CircleGeometry(.11, 8).rotateY(-Math.PI / 2).translate(-.125, y, 0), colour)),
  mark('lens', 0, box(DARK, .15, .025, .28, -.19, y + .14))]
const head = () => join(mark('lens', 0, box(0xd9a514, .18, 1.12, .48)), mark('lens', 0, box(DARK, .08, .98, .36, -.08)),
  ...lens(1, 0x4a0f0c, .32), ...lens(2, 0x4a3608, 0), ...lens(3, 0x06301c, -.32))
/** Pedestrian head facing -x: the orange hand above the white walking figure. */
const walker = () => {
  const bit = (id: number, w: number, h: number, y: number, z: number) => mark('lens', id, box(id === 4 ? 0x3a1c06 : 0x2a2c2c, .012, h, w, -.092, y, z))
  return join(mark('lens', 0, box(DARK, .17, .66, .34, 0, 0, 0)),
    bit(4, .13, .1, .11, 0), bit(4, .028, .09, .2, -.047), bit(4, .028, .11, .21, -.012), bit(4, .028, .11, .21, .023), bit(4, .028, .08, .19, .058), bit(4, .05, .028, .13, -.085),
    bit(5, .06, .06, -.07, 0), bit(5, .05, .11, -.155, 0), bit(5, .03, .1, -.245, -.035), bit(5, .03, .1, -.245, .035), bit(5, .1, .025, -.13, 0))
}
/** Both crossings that reach a signal pole, and their push buttons. Local +x is the way the pole's traffic travels. */
const ped = () => {
  const one = walker().translate(-.24, 2.65, 0)                       // for walkers going with the traffic: same phase
  const two = walker().rotateY(-Math.PI / 2).translate(0, 2.65, -.24) // for walkers coming across it: the other phase
  const axis = (v: number, g: BufferGeometry) => mark('other', v, g)
  const button = (g: BufferGeometry[]) => join(...g.map(x => mark('lens', 0, x)))
  return join(axis(0, one), axis(1, two),
    axis(0, button([box(0xd8b020, .09, .2, .14, -.2, 1.08), box(DARK, .02, .06, .06, -.25, 1.08)])),
    axis(1, button([box(0xd8b020, .14, .2, .09, 0, 1.08, -.2), box(DARK, .06, .06, .02, 0, 1.08, -.25)])))
}
// ---- the things on the kerb that people know by sight
/** `part` 0 is always drawn; 1 or 2 only for instances of that variant. */
const part = (v: number, ...g: BufferGeometry[]) => g.map(x => mark('part', v, x))
const SILVER = 0xaab0b4, HOUSING = 0x42494e, STICKER = 0x3f9e4a, BLACK = 0x17191b
/** One meter head on top of a post: dark body, rounded silver cap, pale display, green pay-by-phone stickers. */
const meterHead = (x: number) => [box(HOUSING, .2, .24, .16, x, 1.04),
  paint(new CylinderGeometry(.1, .1, .16, 6, 1, false, Math.PI / 2, Math.PI).rotateX(Math.PI / 2).translate(x, 1.16, 0), SILVER),
  box(0xcfe0dc, .13, .08, .17, x, 1.09), box(STICKER, .14, .06, .166, x, .97), box(STICKER, .205, .06, .09, x, .97)]
const meter = () => join(...part(0, tube(SILVER, .045, .04, -.15, .92, 6), tube(SILVER, .065, .065, -.02, .06, 6)),
  ...part(1, ...meterHead(0)), ...part(2, box(SILVER, .34, .06, .07, 0, .9), ...meterHead(-.14), ...meterHead(.14)))
/** A white P, .2 high, on a face that looks toward -z. */
const letterP = (z: number) => [box(WHITE, .04, .2, .012, .055, 0, z), box(WHITE, .1, .038, .012, 0, .081, z), box(WHITE, .1, .038, .012, 0, -.004, z), box(WHITE, .038, .115, .012, -.04, .038, z)]
const payStation = () => {
  const sides = [0, 1, 2, 3].flatMap(k => letterP(-.165).map(g => g.rotateY(k * Math.PI / 2).translate(0, 1.55, 0)))
  const dull = (...g: BufferGeometry[]) => g.map(x => mark('glow', 0, x))
  return join(...dull(box(0x2f3b45, .38, 1.4, .28, 0, .66), box(SILVER, .3, .5, .02, 0, 1.0, -.142), box(BLACK, .16, .09, .01, 0, .9, -.155), box(0x1fae5a, .385, .07, .285, 0, 1.33)),
    mark('glow', .5, box(0xa9d4c2, .2, .15, .01, 0, 1.13, -.155)), mark('glow', .25, box(0x1565c0, .32, .32, .32, 0, 1.55)), ...sides.map(g => mark('glow', .5, g)))
}
/** The city's two street racks, along local x: an inverted U, or a ring on a post. */
const rack = () => join(...part(1, tube(BLACK, .035, .035, -.15, .6, 5, -.27), tube(BLACK, .035, .035, -.15, .6, 5, .27),
  paint(new TorusGeometry(.27, .035, 5, 8, Math.PI).translate(0, .6, 0), BLACK)),
  ...part(2, tube(SILVER, .04, .04, -.15, .9, 6), paint(new TorusGeometry(.22, .028, 5, 14).translate(0, .66, 0), SILVER)))
/** A rod from a to b in the x-y plane. */
const rod = (c: number, ax: number, ay: number, bx: number, by: number, r = .022, z = 0) =>
  paint(new CylinderGeometry(r, r, Math.hypot(bx - ax, by - ay), 4, 1, true).rotateZ(-Math.atan2(bx - ax, by - ay)).translate((ax + bx) / 2, (ay + by) / 2, z), c)
/** A bicycle along x, front toward +x. `tint` marks the frame, which takes the instance colour. */
const bicycle = () => {
  const tyre = (x: number) => [paint(new TorusGeometry(.32, .028, 4, 14).translate(x, .345, 0), BLACK), rod(SILVER, x - .29, .345, x + .29, .345, .006), rod(SILVER, x, .055, x, .635, .006)]
  const frame = [rod(0xffffff, -.53, .345, -.08, .31), rod(0xffffff, -.08, .31, -.2, .78), rod(0xffffff, -.53, .345, -.18, .72), rod(0xffffff, -.18, .72, .33, .76, .025),
    rod(0xffffff, -.08, .31, .36, .68, .028), rod(0xffffff, .53, .345, .31, .86, .024)]
  return join(...[...tyre(-.53), ...tyre(.53), box(BLACK, .24, .04, .09, -.21, .86), rod(BLACK, -.19, .76, -.21, .85, .015), box(BLACK, .06, .04, .46, .31, .9),
    paint(new TorusGeometry(.09, .012, 3, 8).translate(-.08, .31, .04), SILVER)].map(g => mark('tint', 0, g)), ...frame.map(g => mark('tint', 1, g)))
}
const BIKES = [0xc02a22, 0x2258b5, 0x1b1d20, 0xe6e6e0, 0x178f86, 0xe0a81c, 0x2f7d3a, 0x7d858c].map(c => new Color(c))

// ---- instanced: draw distance, most that are ever drawn (the nearest win)
const MODELS = {
  lamp: { r: FAR, max: 3000, g: () => join(tube(STEEL, .15, .09, 0, 8.7), box(STEEL, .09, .09, 1.9, 0, 8.72, -.92), box(STEEL, .34, .17, .7, 0, 8.76, -2.1), box(0xf3ecd2, .24, .06, .42, 0, 8.65, -2.15)) },
  signalPole: { r: FAR, max: 900, g: () => join(tube(STEEL, .2, .13, 0, 6.5), tube(STEEL, .25, .22, 0, .3)) },
  arm: { r: FAR, max: 900, g: () => box(STEEL, .14, .14, 1, 0, 0, -.5) },
  // heads hang from the arm and face the approaching traffic (-x, to the side of the arm)
  head: { r: FAR, max: 2600, g: head },
  ped: { r: 200, max: 250, g: ped },
  // flange, barrel, bonnet with its nut, two hose caps and the pumper cap; `tint` marks what takes the cap colour
  hydrant: { r: 200, max: 200, g: () => join(...[tube(RED, .22, .22, -.05, .07, 8), tube(RED, .14, .135, .07, .52, 8), tube(RED, .19, .19, .52, .58, 8),
    box(RED, .34, .1, .1, 0, .4), box(RED, .1, .1, .18, 0, .34, -.12)].map(g => mark('tint', 0, g)),
    ...[tube(0xffffff, .165, .13, .58, .66, 8), tube(0xffffff, .13, .045, .66, .76, 8), box(0xffffff, .06, .07, .06, 0, .78),
      box(0xffffff, .07, .13, .13, .2, .4), box(0xffffff, .07, .13, .13, -.2, .4), box(0xffffff, .18, .18, .08, 0, .34, -.23)].map(g => mark('tint', 1, g))) },
  meter: { r: 220, max: 900, g: meter },
  paystation: { r: 280, max: 400, g: payStation },
  rack: { r: 180, max: 600, g: rack },
  bike: { r: 180, max: 350, g: bicycle },
  sign: { r: 200, max: 700, g: () => plate() },
  glass: { r: 400, max: 150, g: () => plate() },
}
type Name = keyof typeof MODELS
// ---- the baked things: model(seed, height) and draw distance
const GLASS = 0x9fc3c8
function bike() {
  const BLUE = 0x1f62b0, wheel = (z: number) => paint(new TorusGeometry(.3, .035, 3, 10).rotateY(Math.PI / 2).translate(0, .34, z), DARK)
  return [wheel(-.52), wheel(.52), box(BLUE, .06, .1, .8, 0, .52, 0), box(BLUE, .06, .5, .07, 0, .6, -.45), box(BLUE, .06, .42, .07, 0, .58, .22),
    box(DARK, .11, .05, .24, 0, .82, .25), box(DARK, .5, .04, .04, 0, .93, -.45), box(WHITE, .1, .03, .42, 0, .7, .55), box(WHITE, .1, .2, .34, 0, .52, .5), box(WHITE, .24, .16, .2, 0, .82, -.62)]
}
const BENCH = () => [...[-.17, -.055, .06, .175].map(z => box(WOOD, 1.7, .035, .095, 0, .45, z)), ...[.6, .72, .84].map((y, i) => box(WOOD, 1.7, .09, .03, 0, y, .23 + i * .025)),
  ...[.74, -.74].flatMap(x => [box(DARK, .06, .45, .05, x, .22, -.18), box(DARK, .06, .9, .05, x, .45, .23), box(DARK, .07, .04, .45, x, .62, .01)])]
const BASKET = () => [tube(0x2e3b34, .27, .31, 0, .82, 8), tube(DARK, .32, .32, .82, .86, 8), tube(DARK, .08, .08, .86, .93, 4), tube(0x2e3b34, .33, .18, .93, 1.04, 8), box(STEEL, .24, .1, .02, 0, .66, -.3)]
const BOLLARD = () => [tube(DARK, .08, .08, -.1, .85), tube(0xd8d8d0, .09, .06, .85, .95)]
const BAKED: Record<string, { r: number, g: (seed: number, height: number) => BufferGeometry[] }> = {
  post: { r: NEAR, g: () => [tube(DARK, .2, .14, 0, .7), tube(DARK, .08, .06, .7, 3.9), mark('glow', 1, tube(0xf6e7b6, .14, .28, 3.9, 4.35)), tube(DARK, .34, .03, 4.35, 4.6)] },
  beacon: { r: NEAR, g: () => [tube(STEEL, .08, .07, 0, 3), box(0xd8e021, .75, .75, .06, 0, 2.6, -.1), box(0xe59a12, .5, .16, .12, 0, 2.05, -.1)] },
  bench: { r: 200, g: BENCH },
  bus_stop: { r: NEAR, g: () => [tube(STEEL, .045, .045, 0, 2.7), box(0x0a4f9e, .42, .55, .05, 0, 2.4), box(0xf2f2f2, .36, .14, .07, 0, 2.55), box(WHITE, .22, .32, .04, 0, 1.5, -.05)] },
  waste_basket: { r: 200, g: BASKET },
  bollard: { r: 200, g: BOLLARD },
  post_box: { r: 200, g: () => [box(RED, .55, .95, .5, 0, .7), box(DARK, .5, .22, .45, 0, .11), box(DARK, .34, .05, .02, 0, 1.02, -.26)] },
  signpost: { r: 200, g: () => [tube(STEEL, .032, .032, -.3, 2.55, 5)] },
  mapstand: { r: 300, g: () => [box(0x26333d, .76, 2.0, .1, 0, .98), box(0xd9d6c8, .64, 1.0, .12, 0, 1.25), box(0x1f7a58, .64, .22, .122, 0, 1.87), box(0x7fa8c4, .3, .3, .124, -.08, 1.2), box(0x9bb98a, .2, .4, .126, .17, 1.35)] },
  drinking: { r: 150, g: () => [tube(0x2d4a40, .2, .12, -.1, .15, 8), tube(0x2d4a40, .09, .09, .15, .85, 8), tube(0x2d4a40, .12, .24, .85, .98, 8), tube(STEEL, .025, .02, .98, 1.08, 4, .1)] },
  washroom: { r: BIG, g: () => [box(0x565c60, 2.4, .5, 1.9, 0, -.05), box(0x8d9396, 2.3, 2.4, 1.8, 0, 1.4), box(0x3a4246, 2.5, .12, 2.0, 0, 2.66), box(0x2f3a3e, .95, 2.1, .03, -.35, 1.25, -.91), box(STEEL, .05, .25, .05, 0, 1.2, -.94),
    mark('glow', 1, box(0xdfe8ee, 1.6, .14, .03, 0, 2.45, -.91)), box(0x1d5fa8, .35, .35, .02, .65, 1.8, -.91)] },
  panel: { r: 150, g: () => [box(0x555a57, .8, .25, .5, 0, -.03), box(CABINET, .72, 1.1, .4, 0, .65), box(0x626c66, .72, .05, .44, 0, 1.22), box(DARK, .012, .98, .01, 0, .65, -.205), box(DARK, .03, .1, .02, .07, .75, -.21)] },
  cart: { r: 300, g: s => [box([0xc9372c, 0x2766a8, 0xd9a514, 0x2f7d4a, 0xe8e8e2, 0x7a3b8f][s % 6], 1.9, .75, .9, 0, .72), box(0xc8ccce, 2.0, .06, 1.05, 0, 1.12), box(DARK, 1.2, .3, .02, -.2, .85, -.46),
    ...[-.65, .65].flatMap(x => [-.47, .47].map(z => paint(new CircleGeometry(.24, 8).rotateY(z > 0 ? 0 : Math.PI).translate(x, .24, z), DARK))), box(STEEL, .45, .3, .5, .5, 1.3), box(STEEL, .04, 1.25, .04, -.55, 1.75),
    tube([0xc9372c, 0x2766a8, 0xd9a514, 0x2f7d4a, 0xe8e8e2, 0x7a3b8f][(s >> 3) % 6], 1.05, .04, 2.3, 2.72, 8, -.4), mark('glow', .5, box(0xfff0cc, .8, .2, .02, .35, .88, -.46))] },
  art: { r: BIG, g: s => {
    const plinth = [box(0x8f8a80, 1.2, .2, 1.2, 0, -.02), box(0xa49f94, .9, 1.1, .9, 0, .6)], bronze = 0x4a3f2e
    if (s === 0) return [...plinth, tube(bronze, .22, .14, 1.15, 2.05, 7, -.02), tube(bronze, .2, .24, 2.05, 2.55, 7), tube(bronze, .11, .13, 2.6, 2.88, 7),
      paint(new BoxGeometry(.11, .75, .11).rotateZ(-.5).translate(.38, 2.4, 0), bronze), paint(new BoxGeometry(.11, .75, .11).rotateZ(2.6).translate(-.42, 2.7, 0), bronze)]
    if (s === 1) return [box(0x8f8a80, 1.3, .25, 1.3, 0, 0), box(0x3c3c3e, .8, .9, .7, -.1, .55), paint(new BoxGeometry(.65, .75, .65).rotateY(.6).translate(.05, 1.35, 0), 0x444446), paint(new BoxGeometry(.45, .55, .45).rotateY(-.3).translate(-.05, 2.0, .03), 0x4c4c4e)]
    if (s === 2) return [box(0x77726a, 1.2, .3, 1.2, 0, 0), paint(new BoxGeometry(.16, 3.0, .5).rotateZ(.28).translate(-.25, 1.5, 0), 0xb9bfc4), paint(new BoxGeometry(.14, 2.3, .42).rotateZ(-.45).translate(.3, 1.15, .1), 0x9aa2a8),
      paint(new TorusGeometry(.6, .07, 5, 16).rotateY(.5).translate(0, 2.2, 0), 0xc4c9cc)]
    return [...plinth, tube(0x9b968a, .24, .16, 1.15, 3.6, 8), box(0x8f8a80, .5, .15, .5, 0, 3.65)]
  } },
  // open to the road (-z): four posts, a flat roof with a rim, a lit advertising panel at one end and a slatted bench; panes are in `glass`
  shelter: { r: BIG, g: s => [...[-1.55, 1.55].flatMap(x => [-.55, .62].map(z => tube(0x3c4246, .045, .045, -.3, 2.42, 6, x, z))), box(0x3c4246, 3.4, .1, 1.55, 0, 2.47, -.02), box(0xb9c2c6, 3.2, .05, 1.35, 0, 2.54, -.02),
    ...[.12, .95, 2.35].map(y => box(0x3c4246, 3.1, .05, .05, 0, y, .62)), box(0x3c4246, .1, 1.82, 1.14, -1.55, 1.27, .03),
    mark('glow', 1, box(0xcfe0ea, .12, 1.64, .98, -1.55, 1.27, .03)), mark('glow', .7, box(0xd8683a, .13, .6, .8, -1.55, 1.5, .03)), mark('glow', .7, box(0x2c6e9e, .13, .28, .8, -1.55, .72, .03)),
    ...(s & 1 ? [...[.18, .31, .44].map(z => box(WOOD, 1.9, .035, .11, .35, .47, z)), box(WOOD, 1.9, .2, .03, .35, .72, .52), box(DARK, .06, .46, .36, -.5, .23, .33), box(DARK, .06, .46, .36, 1.2, .23, .33)] : []),
    box(0x0a4f9e, .5, .18, .02, 1.1, 2.3, -.57)] },
  bench_stop: { r: 200, g: BENCH },
  bin_stop: { r: 200, g: BASKET },
  // one dock of a sharing station, the bike nose-in; seed bit 0 = a bike is there
  dock: { r: 250, g: s => [box(0x7d848a, .66, .07, .9, 0, .01, -.45), box(0xe4e8ea, .18, .78, .24, 0, .42, -.72), box(0x1f62b0, .19, .16, .25, 0, .86, -.72), ...(s & 1 ? bike() : [])] },
  dock_post: { r: NEAR, g: () => [box(0x7d848a, .45, .1, .45, 0, .02), box(0xe4e8ea, .4, 2.1, .15, 0, 1.05), box(0x1f62b0, .46, .55, .17, 0, 2.0), mark('glow', .4, box(0xf4f6f7, .3, .1, .18, 0, 2.05)), box(0x14181c, .28, .4, .16, 0, 1.3), box(0x1f62b0, .41, .12, .16, 0, .55)] },
  billboard: { r: BIG, g: () => [tube(STEEL, .1, .1, -.3, 2.7, 6, -1.4), tube(STEEL, .1, .1, -.3, 2.7, 6, 1.4), box(0x3c4246, 4.2, 2.3, .16, 0, 3.7), mark('glow', .5, box(0xdfd8c4, 4.0, 2.1, .2, 0, 3.7)), mark('glow', .5, box(0xc4553a, 2.2, .8, .22, -.6, 3.9)), mark('glow', .5, box(0x2c5f8a, 1.2, 1.5, .23, 1.2, 3.6))] },
  vending: { r: 150, g: () => [box(0x2d4f7c, .9, 1.85, .75, 0, .9), mark('glow', .8, box(0xbfe0ee, .55, .9, .02, -.1, 1.15, -.38)), box(DARK, .6, .15, .02, -.1, .45, -.38)] },
  atm: { r: 150, g: () => [box(0x51606a, .6, 1.5, .5, 0, .72), mark('glow', .8, box(0xa8d8e8, .36, .26, .02, 0, 1.15, -.26)), box(0x1d6fb8, .62, .18, .52, 0, 1.56)] },
  planter: { r: 200, g: () => [box(0x9a968c, .9, .8, .9, 0, .2), box(0x4a3b2c, .76, .04, .76, 0, .61), tube(0x3f6b32, .36, .24, .6, .9, 7), tube(0x52803c, .2, .05, .86, 1.08, 6, .1, .05)] },
  fence: { r: 200, g: (_s, l) => [-1, 1].map(k => box(DARK, .06, 1.4, .06, k * (l / 2 - .03), .4)).concat([.2, 1.0].map(y => box(DARK, l, .04, .03, 0, y)),
    Array.from({ length: Math.max(1, Math.round(l / .24) - 1) }, (_, i) => box(DARK, .022, 1.0, .022, ((i + 1) / Math.max(2, Math.round(l / .24)) - .5) * l, .6))) },
  handrail: { r: 200, g: (_s, l) => [-1, 1].map(k => tube(STEEL, .025, .025, -.3, .95, 5, k * (l / 2 - .03))).concat([box(STEEL, l, .05, .05, 0, .95)]) },
  gate: { r: 150, g: () => [-.62, .62].map(x => box(DARK, .09, 1.6, .09, x, .5)).concat([.2, 1.1].map(y => box(DARK, 1.2, .05, .04, 0, y)), [-.4, -.2, 0, .2, .4].map(x => box(DARK, .025, 1.0, .025, x, .65))) },
  line_bollard: { r: 150, g: BOLLARD },
  infoboard: { r: 200, g: () => [tube(DARK, .04, .04, -.2, 1.0, 5, -.45), tube(DARK, .04, .04, -.2, 1.0, 5, .45), box(0x2f4a3a, 1.1, .85, .08, 0, 1.38), box(0xdcd8c8, .96, .66, .1, 0, 1.36)] },
  basin: { r: BIG, g: (_s, r) => [tube(0x9b968a, r, r, -.3, .38, 16), tube(0x3e7f94, r * .88, r * .88, .38, .4, 16), tube(0x9b968a, .25, .16, .4, 1.0, 8), tube(0xbfe4ee, .06, .01, 1.0, 1.7, 6)] },
  newsbox: { r: 150, g: s => [box(DARK, .08, .3, .08, 0, .14), box([0xc9372c, 0x2766a8, 0xd9a514, 0x2f7d4a, 0x8a8f94, 0xd8622a][s % 6], .45, .78, .4, 0, .68), box(0x2a3036, .34, .3, .01, 0, .82, -.205), box(WHITE, .34, .12, .012, 0, .48, -.205), box(DARK, .47, .05, .43, 0, 1.09)] },
  // a cast-iron square with slots around the trunk
  grate: { r: 120, g: () => {
    const flat = (c: number, w: number, d: number, x: number, z: number, y = .012) => paint(new BoxGeometry(w, .002, d).translate(x, y, z), c)
    return [flat(0x3b3936, 1, 1, 0, 0), ...[-.36, -.24, .24, .36].flatMap(k => [flat(0x151413, .62, .035, 0, k, .015), flat(0x151413, .035, .36, k, 0, .015)])]
  } },
  cctv: { r: 150, g: () => [box(STEEL, .06, .06, .45, 0, 0, -.25), box(WHITE, .14, .14, .3, 0, -.06, -.5), box(DARK, .1, .1, .02, 0, -.06, -.66)] },
}
const BIGS = ['washroom', 'art', 'shelter', 'billboard', 'basin']

// ---- signs: one atlas, one plate per instance with a face on each side
// Street names are drawn into SLOTS places as their blades come near, the least lately needed making way; the rest of the atlas never changes.
const SW = 1024, SH = 1024, SLOTS = 40
function atlas() {
  const c = Object.assign(document.createElement('canvas'), { width: SW, height: SH }), g = c.getContext('2d')!
  const rects: Record<string, number[]> = {}
  const rect = (x: number, y: number, w: number, h: number) => [(x + 1) / SW, 1 - (y + h - 1) / SH, (w - 2) / SW, (h - 2) / SH]
  const at = (key: string, x: number, y: number, w: number, h: number, draw: () => void) => {
    g.save(); g.translate(x, y); g.beginPath(); g.rect(0, 0, w, h); g.clip(); draw(); g.restore()
    rects[key] = rect(x, y, w, h)
  }
  const fill = (c: string, x: number, y: number, w: number, h: number) => { g.fillStyle = c; g.fillRect(x, y, w, h) }
  const text = (s: string, x: number, y: number, size: number, colour: string, max: number) => {
    g.fillStyle = colour; g.font = `600 ${size}px "Helvetica Neue", Arial, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(s, x, y, max)
  }
  const y0 = 512
  at('stop', 0, y0, 256, 256, () => {
    const oct = (r: number, c: string) => { g.beginPath(); for (let i = 0; i < 8; i++) { const a = (i + .5) * Math.PI / 4; g.lineTo(128 + r * Math.cos(a), 128 + r * Math.sin(a)) } g.fillStyle = c; g.fill() }
    oct(136, '#fff'); oct(122, '#b81f1a'); text('STOP', 128, 132, 84, '#fff', 210)
  })
  at('back', 256, y0, 256, 256, () => { g.beginPath(); for (let i = 0; i < 8; i++) { const a = (i + .5) * Math.PI / 4; g.lineTo(128 + 136 * Math.cos(a), 128 + 136 * Math.sin(a)) } g.fillStyle = '#8d9295'; g.fill() })
  for (const [key, x, dir] of [['left', 0, -1], ['right', 512, 1]] as const) at(key, x, y0 + 256, 512, 170, () => {
    fill('#111', 0, 0, 512, 170); g.fillStyle = '#fff'; g.translate(256, 85); g.scale(dir, 1)
    g.beginPath(); for (const [px, py] of [[-230, -34], [110, -34], [110, -72], [236, 0], [110, 72], [110, 34], [-230, 34]]) g.lineTo(px, py); g.fill()
    g.scale(dir, 1); text('ONE WAY', -28 * dir, 3, 46, '#111', 300)
  })
  at('noparking', 512, y0, 180, 256, () => {
    fill('#f2f2ee', 0, 0, 180, 256); g.strokeStyle = '#c0261f'; g.lineWidth = 14; g.beginPath(); g.arc(90, 90, 62, 0, 7); g.stroke(); text('P', 90, 94, 90, '#111', 100)
    g.beginPath(); g.moveTo(46, 46); g.lineTo(134, 134); g.stroke(); text('ANYTIME', 90, 200, 36, '#c0261f', 160)
  })
  at('disabled', 704, y0, 180, 256, () => {
    fill('#1d5fa8', 0, 0, 180, 256); g.strokeStyle = g.fillStyle = '#fff'; g.lineWidth = 16; g.beginPath(); g.arc(86, 134, 46, .3, 4.6); g.stroke()
    g.beginPath(); g.arc(82, 46, 19, 0, 7); g.fill(); g.beginPath(); g.moveTo(82, 68); g.lineTo(86, 124); g.lineTo(130, 124); g.lineTo(146, 168); g.stroke(); text('PERMIT', 90, 222, 34, '#fff', 160)
  })
  at('zone', 896, y0 + 256, 120, 170, () => { fill('#f2f2ee', 0, 0, 120, 170); fill('#1d5fa8', 6, 6, 108, 92); text('P', 60, 54, 76, '#fff', 90); text('PAY BY', 60, 120, 26, '#111', 108); text('PHONE', 60, 148, 26, '#111', 108) })
  at('grey', 896, y0, 120, 256, () => fill('#8d9295', 0, 0, 120, 256))
  const map = new CanvasTexture(c); map.colorSpace = SRGBColorSpace; map.anisotropy = 8
  const slot = new Map<string, number>(), used = Array<number>(SLOTS).fill(0), held = Array<string>(SLOTS).fill('')
  /** The rectangle of this name, drawing it if need be; `stamp` is the current refill. Null if every place is in use. */
  const named = (name: string, stamp: number) => {
    let i = slot.get(name)
    if (i === undefined) {
      i = used.indexOf(Math.min(...used)); if (used[i] === stamp) return null
      slot.delete(held[i]); held[i] = name; slot.set(name, i)
      g.save(); g.translate(i % 4 * 256, Math.floor(i / 4) * 51); g.scale(.5, 51 / 64)
      fill('#0b6b45', 0, 0, 512, 64); g.strokeStyle = '#fff'; g.lineWidth = 3; g.strokeRect(4, 4, 504, 56); text(name, 256, 34, 44, '#fff', 480); g.restore()
      map.needsUpdate = true
    }
    used[i] = stamp
    return rect(i % 4 * 256, Math.floor(i / 4) * 51, 256, 51)
  }
  return { map, rects, named }
}
const plate = () => {
  const p = [-.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, .5, 0], uv = [0, 0, 1, 0, 1, 1, 0, 1]
  // front faces -z (so its left is at +x), back faces +z
  const pos: number[] = [], t: number[] = [], nor: number[] = [], side: number[] = []
  for (const s of [0, 1]) for (const i of [0, 1, 2, 0, 2, 3]) {
    pos.push((s ? 1 : -1) * p[i * 3], p[i * 3 + 1], s ? .008 : -.008); t.push(uv[i * 2], uv[i * 2 + 1]); nor.push(0, 0, s ? 1 : -1); side.push(s)
  }
  const g = new BufferGeometry(), a = (n: string, v: number[], k: number) => g.setAttribute(n, new BufferAttribute(new Float32Array(v), k))
  a('position', pos, 3); a('uv', t, 2); a('normal', nor, 3); a('side', side, 1); return g
}


/** Shrink away to nothing toward the draw distance, about each instance's origin. */
const fade = (vertex: string, R: number) => vertex.replace('#include <begin_vertex>',
  `#include <begin_vertex>\ntransformed *= 1. - smoothstep(${R.toFixed(1)} * .75, ${R.toFixed(1)}, distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz));`)

/** Lenses lit by the clock: `phase` = offset s, which axis, how many axes. Cycle as in pipeline/furniture/extras.py. */
const SIGNAL = /* glsl */`
attribute float lens, other; attribute vec3 phase; uniform float uDayTime; varying vec3 vLit;
vec3 signalLight() {
  if (lens < .5) return vec3(0.);
  float slot = 60. / phase.z, k = other > .5 ? mod(phase.y + 1., phase.z) : phase.y;
  float t = mod(uDayTime + phase.x - k * slot, 60.);
  if (lens < 3.5) {
    float on = t < slot - 5. ? 3. : t < slot - 2. ? 2. : 1.;
    if (abs(lens - on) > .5) return vec3(0.);
    return lens < 1.5 ? vec3(3.6, .12, .05) : lens < 2.5 ? vec3(3.4, 1.5, .02) : vec3(.05, 3., 1.3);
  }
  // walk with the traffic alongside; then the hand flashes, then stays
  bool walk = t < slot - 12.;
  if (lens > 4.5) return walk ? vec3(2.6, 2.7, 2.8) : vec3(0.);
  return !walk && (t > slot - 2. || t < slot - 12. || fract(t) < .5) ? vec3(3.2, .9, .03) : vec3(0.);
}`

interface Put { name: Name; m: Matrix4; colour?: Color; data?: number[]; blade?: string }
interface Baked { kind: string; x: number; y: number; z: number; yaw: number; seed: number; height: number; sy: number }
interface Loaded { cells: Map<string, Put[]>; blocks: Map<string, Baked[]>; meshes: Map<string, Mesh>; far?: Mesh }

const make: LayerFactory = async ctx => {
  const signs = atlas()
  const list = <T,>(map: Map<string, T[]>, key: string) => { let l = map.get(key); if (!l) map.set(key, l = []); return l }
  const loaded = new Map<string, Loaded>()

  // ---- instanced
  const meshes = {} as Record<Name, InstancedMesh>, span = (r: number) => Math.ceil(r / CELL)
  for (const name of Object.keys(MODELS) as Name[]) {
    const { r: R, max, g } = MODELS[name]
    const signal = name === 'head' || name === 'ped', isSign = name === 'sign', tinted = name === 'hydrant' || name === 'bike', varies = name === 'meter' || name === 'rack', glass = name === 'glass'
    const mat = new MeshStandardMaterial(glass ? { color: GLASS, roughness: .08, metalness: .3, transparent: true, opacity: .28, depthWrite: false }
      : { vertexColors: !isSign, roughness: .65, map: isSign ? signs.map : null, alphaTest: isSign ? .5 : 0 })
    const geo = g(), lit = !!geo.attributes.glow
    const extra = (attr: string, size: number) => { const a = new InstancedBufferAttribute(new Float32Array(max * size), size); a.setUsage(DynamicDrawUsage); geo.setAttribute(attr, a) }
    if (signal) { extra('phase', 3); if (!geo.attributes.other) mark('other', 0, geo) }
    if (isSign) { extra('rectF', 4); extra('rectB', 4); extra('plateSize', 2) }
    if (varies) extra('variant', 1)
    mat.onBeforeCompile = s => {
      s.vertexShader = fade(s.vertexShader, R)
      if (signal) {
        s.uniforms.uDayTime = day.u.uDayTime
        s.vertexShader = SIGNAL + "\n" + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvLit = signalLight();')
        s.fragmentShader = 'varying vec3 vLit;\n' + s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += vLit;')
      }
      if (tinted) s.vertexShader = 'attribute float tint;\n' + s.vertexShader.replace('#include <color_vertex>', '#include <color_vertex>\nif (tint < .5) vColor.rgb = color.rgb;')
      if (varies) s.vertexShader = 'attribute float part, variant;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nif (part > .5 && abs(part - variant) > .5) transformed *= 0.;')
      if (lit) {
        s.vertexShader = 'attribute float glow; varying float vGlow;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvGlow = glow;')
        s.fragmentShader = 'varying float vGlow;\n' + s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * vGlow * (.08 + .9 * uDayNight);')
      }
      if (isSign) {
        s.vertexShader = 'attribute float side; attribute vec4 rectF, rectB; attribute vec2 plateSize;\n' + s.vertexShader
          .replace('#include <uv_vertex>', '#include <uv_vertex>\n{ vec4 r = side < .5 ? rectF : rectB; vMapUv = r.xy + uv * r.zw; }')
          .replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed.xy *= plateSize;')
      }
    }
    mat.customProgramCacheKey = () => 'furniture' + R + (signal ? 'lit' : isSign ? 'sign' : tinted ? 'tint' : varies ? 'var' : '') + (lit ? 'glow' : '')
    const m = meshes[name] = new InstancedMesh(geo, share(mat), max)
    m.instanceMatrix.setUsage(DynamicDrawUsage)
    if (tinted) m.setColorAt(0, CAPS[0])
    m.count = 0; m.visible = false; m.frustumCulled = false; ctx.scene.add(m)
  }

  // ---- baked: written directly into arrays; `anchor` lets each thing shrink by itself
  const baked = new MeshStandardMaterial({ vertexColors: true, roughness: .65 })
  baked.onBeforeCompile = s => {
    s.vertexShader = 'attribute vec4 anchor; attribute float glow; varying float vGlow;\n' + s.vertexShader.replace('#include <begin_vertex>',
      `#include <begin_vertex>\nvGlow = glow; transformed = anchor.xyz + (transformed - anchor.xyz) * (1. - smoothstep(anchor.w * .75, anchor.w, distance(cameraPosition, anchor.xyz)));`)
    s.fragmentShader = 'varying float vGlow;\n' + s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * vGlow * (.12 + 1.1 * uDayNight);')
  }
  baked.customProgramCacheKey = () => 'furniture-baked'
  share(baked)
  const models = new Map<string, BufferGeometry[]>()
  function bake(items: Baked[]) {
    const made = items.map(b => {
      const length = b.kind === 'fence' || b.kind === 'handrail' || b.kind === 'basin' ? b.height : 0
      const key = `${b.kind},${['cart', 'art', 'shelter', 'dock', 'newsbox'].includes(b.kind) ? b.seed : 0},${length}`
      let g = models.get(key)
      if (!g) models.set(key, g = BAKED[b.kind].g(b.seed, length).map(x => x.index ? x.toNonIndexed() : x))
      return g
    })
    const n = made.reduce((s, g) => s + g.reduce((t, x) => t + x.attributes.position.count, 0), 0)
    const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), col = new Float32Array(n * 3), anchor = new Float32Array(n * 4), glow = new Float32Array(n)
    let k = 0
    items.forEach((b, i) => {
      const c = Math.cos(b.yaw), s = Math.sin(b.yaw), R = BAKED[b.kind].r
      // grates lie on the slope along their depth, fences and rails along their length
      const slope = b.kind === 'grate' || b.kind === 'fence' || b.kind === 'handrail' ? (b.seed - 128) / 200 : 0, sx = b.kind === 'grate' ? 0 : 1
      for (const g of made[i]) {
        const P = g.attributes.position.array, N = g.attributes.normal.array, G = g.attributes.glow?.array
        col.set(g.attributes.color.array, k * 3)
        for (let j = 0; j < P.length; j += 3, k++) {
          const x = P[j], z = P[j + 2], y = P[j + 1] * b.sy + slope * (sx ? x : -z)
          pos[k * 3] = b.x + c * x + s * z; pos[k * 3 + 1] = b.y + y; pos[k * 3 + 2] = b.z - s * x + c * z
          nor[k * 3] = c * N[j] + s * N[j + 2]; nor[k * 3 + 1] = N[j + 1]; nor[k * 3 + 2] = -s * N[j] + c * N[j + 2]
          anchor[k * 4] = b.x; anchor[k * 4 + 1] = b.y; anchor[k * 4 + 2] = b.z; anchor[k * 4 + 3] = R
          if (G) glow[k] = G[j / 3]
        }
      }
    })
    const g = new BufferGeometry(), set = (name: string, a: Float32Array, size: number) => g.setAttribute(name, new BufferAttribute(a, size))
    set('position', pos, 3); set('normal', nor, 3); set('color', col, 3); set('anchor', anchor, 4); set('glow', glow, 1)
    g.computeBoundingSphere()
    const m = new Mesh(g, baked); m.castShadow = m.receiveShadow = true; ctx.scene.add(m)
    return m
  }
  const discard = (m: Mesh) => { ctx.scene.remove(m); m.geometry.dispose(); day.shadows++ }

  // ---- tiles
  const tiles = await parts('furniture', FAR + 300, head => {
    const off = offsets(head), kinds: string[] = head.units.kind, [sx, sy, sz] = head.scale, pad: number = head.pad
    return {
      *add(t: Tile, d: DataView) {
        const tile: Loaded = { cells: new Map(), blocks: new Map(), meshes: new Map() }, bigs: Baked[] = []
        const names: string[] = t.own?.names ?? [], poles = new Map<string, number[]>()   // where each signal pole stands -> its height and arm
        const turn = new Matrix4(), v = new Vector3()
        for (let i = 0; i * head.stride < d.byteLength; i++) {
          if (i % 300 === 299) yield
          const o = i * head.stride, x = t.x - pad + d.getUint16(o + off.x, true) * sx, y = d.getUint16(o + off.y, true) * sy - 10, z = t.z - pad + d.getUint16(o + off.z, true) * sz
          const kind = kinds[d.getUint8(o + off.kind)], h = d.getUint8(o + off.heading), yaw = -h / 256 * Math.PI * 2
          const height = d.getUint8(o + off.height) * head.units.height, seed = d.getUint8(o + off.seed)
          const here = list(tile.cells, `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`)
          const pole = () => `${d.getUint16(o + off.x, true)},${d.getUint16(o + off.z, true)},${h}`
          turn.makeRotationY(yaw)
          /** An instance `fwd` metres in front, `up` above and `side` to the thing's right. */
          const put = (name: Name, sy = 1, sz = 1, fwd = 0, up = 0, more: Partial<Put> = {}, side = 0) => {
            v.set(side, up, -fwd).applyMatrix4(turn)
            here.push({ name, m: new Matrix4().makeRotationY(yaw).scale(new Vector3(1, sy, sz)).setPosition(x + v.x, y + v.y, z + v.z), ...more })
          }
          const bake1 = (kind: string, sy = 1) => {
            const b = { kind, x, y, z, yaw, seed, height, sy }
            if (BIGS.includes(kind)) bigs.push(b)
            else list(tile.blocks, `${Math.floor(x / BLOCK)},${Math.floor(z / BLOCK)}`).push(b)
          }
          const sign = (w: number, ht: number, up: number, front: string, back: string) =>
            here.push({ name: 'sign', data: [...signs.rects[front], ...signs.rects[back], w, ht], m: new Matrix4().makeRotationY(yaw).setPosition(x, y + up, z) })
          const plated = (sy: number) => bake1('signpost', sy)
          if (kind === 'lamp') put('lamp', height / 9)
          else if (kind === 'post') bake1('post', height / 4.5)
          else if (kind === 'signal') {
            put('signalPole', height / 6.5); put('arm', 1, seed * .1, 0, height - .25)
            poles.set(pole(), [height, seed * .1])
          } else if (kind === 'phase') {
            // one record per signal pole: its heads hang where the pole's arm puts them
            const code = Math.round(height * 10), data = [seed, code >> 4, code & 15], p = poles.get(pole())
            if (p) {
              const [ph, arm] = p
              put('head', 1, 1, arm - .3, ph - .7, { data }); if (arm > 5) put('head', 1, 1, arm * .55, ph - .7, { data })
              put('head', 1, 1, .3, 3.6, { data }); put('ped', 1, 1, 0, 0, { data })
            }
          } else if (kind === 'hydrant') put('hydrant', 1, 1, 0, 0, { colour: CAPS[seed] ?? CAPS[0] })
          else if (kind === 'meter' && (seed & 3) === 2) { plated(.85); sign(.3, .43, 2.0, 'zone', 'grey') }   // pay by phone: a plate and no meter
          else if (kind === 'meter') put('meter', 1, 1, 0, 0, { data: [(seed & 3) + 1] })
          else if (kind === 'paystation') put('paystation')
          else if (kind === 'bicycle_parking') {
            put('rack', 1, 1, 0, 0, { data: [(seed & 1) + 1] })
            const n = seed >> 1 & 3, c = seed >> 3 & 7
            // beside the rack, leaning on it; each turned whichever way its rider left it
            for (let k = 0; k < n; k++) {
              const flip = (c + k) & 1 ? Math.PI : 0
              v.set(flip ? -.05 : .05, 0, k ? .17 : -.17).applyMatrix4(turn)
              here.push({ name: 'bike', colour: BIKES[(c + k * 3) % 8], m: new Matrix4().makeRotationY(yaw + flip).setPosition(x + v.x, y + v.y, z + v.z) })
            }
          } else if (kind === 'stop_sign') { plated(.93); sign(.76, .76, 2.35, 'stop', 'back') }
          else if (kind === 'oneway_sign') {
            // the arrow runs the way the traffic does; heading is the face turned to the right of that travel
            plated(1); sign(.92, .3, 2.45, 'right', 'left')
          } else if (kind === 'noparking_sign') { plated(.9); sign(.3, .43, 2.1, 'noparking', 'grey') }
          else if (kind === 'disabled_sign') { plated(.9); sign(.3, .43, 2.1, 'disabled', 'grey') }
          else if (kind === 'blade') {
            // heading = along the street named: the plate lies in that direction, clear of the pole
            v.set(0, height, -.72).applyMatrix4(turn)
            if (names[seed]) here.push({ name: 'sign', blade: names[seed], data: [0, 0, 0, 0, 0, 0, 0, 0, 1.15, .23], m: new Matrix4().makeRotationY(yaw + Math.PI / 2).setPosition(x + v.x, y + v.y, z + v.z) })
          } else if (kind in BAKED) {
            bake1(kind)
            if (kind === 'shelter') for (const [px, pz, w, turned] of [[.0, .63, 3.05, 0], [1.55, .08, 1.05, 1]]) {
              v.set(px, 1.28, pz).applyMatrix4(turn)
              here.push({ name: 'glass', m: new Matrix4().makeRotationY(yaw + turned * Math.PI / 2).scale(new Vector3(w, 1.62, 1)).setPosition(x + v.x, y + v.y, z + v.z) })
            }
          }
        }
        yield
        if (bigs.length) tile.far = bake(bigs)
        loaded.set(t.name, tile); day.shadows++
      },
      drop(t: Tile) {
        const tile = loaded.get(t.name); if (!tile) return
        for (const m of tile.meshes.values()) discard(m)
        if (tile.far) discard(tile.far)
        loaded.delete(t.name)
      },
    }
  })

  // nearest cells first, so a full buffer drops the farthest
  const ring: [number, number][] = []
  for (let a = -span(FAR); a <= span(FAR); a++) for (let b = -span(FAR); b <= span(FAR); b++) ring.push([a, b])
  ring.sort((p, q) => Math.hypot(...p) - Math.hypot(...q))

  let last = '', stamp = 0, waiting: [Loaded, string][] = []
  function refill(ci: number, cj: number, high: boolean) {
    stamp++
    for (const m of Object.values(meshes)) m.count = 0
    if (!high) for (const [a, b] of ring) for (const tile of loaded.values()) {
      for (const put of tile.cells.get(`${ci + a},${cj + b}`) ?? []) {
        const { r, max } = MODELS[put.name]
        if (Math.max(Math.abs(a), Math.abs(b)) > span(r)) continue
        const m = meshes[put.name]; if (m.count >= max) continue
        const rect = put.blade ? signs.named(put.blade, stamp) : null
        if (put.blade && !rect) continue
        const n = m.count++, A = m.geometry.attributes
        m.setMatrixAt(n, put.m); if (put.colour) m.setColorAt(n, put.colour)
        const q = put.data
        if (put.name === 'sign') {
          A.rectF.array.set(rect ?? q!.slice(0, 4), n * 4); A.rectB.array.set(rect ?? q!.slice(4, 8), n * 4); A.plateSize.array.set(q!.slice(8), n * 2)
        } else if (A.variant) A.variant.array.set(q!, n)
        else if (q) A.phase.array.set(q, n * 3)
      }
    }
    for (const m of Object.values(meshes)) {
      m.visible = m.count > 0; m.instanceMatrix.needsUpdate = true; if (m.instanceColor) m.instanceColor.needsUpdate = true
      for (const a of ['phase', 'rectF', 'rectB', 'plateSize', 'variant']) if (m.geometry.attributes[a]) m.geometry.attributes[a].needsUpdate = true
    }
  }

  return {
    name: 'furniture',
    busy: () => tiles.busy() || waiting.length > 0,
    update(_dt, camera) {
      const changed = tiles.update(camera)
      const p = camera.position, ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), high = p.y > FAR + 250
      const key = high ? 'high' : `${ci},${cj}`
      if (key === last && !changed) {          // refill only when the camera changes cell or a tile comes or goes; else one new block a frame
        const next = waiting.shift()
        if (next) { const [tile, k] = next; if (tile.blocks.has(k) && !tile.meshes.has(k)) { tile.meshes.set(k, bake(tile.blocks.get(k)!)); day.shadows++ } }
        return
      }
      last = key
      refill(ci, cj, high)
      waiting = []
      for (const tile of loaded.values()) {
        for (const k of tile.blocks.keys()) {
          const [i, j] = k.split(',').map(Number), d = Math.hypot(Math.max(i * BLOCK - p.x, 0, p.x - (i + 1) * BLOCK), Math.max(j * BLOCK - p.z, 0, p.z - (j + 1) * BLOCK))
          const m = tile.meshes.get(k), near = !high && d < NEAR
          if (m) {
            if (d > NEAR + 400) { discard(m); tile.meshes.delete(k) }        // forgotten, so memory stays flat
            else if (m.visible !== near) { m.visible = near; day.shadows++ }
          } else if (near) waiting.push([tile, k])
        }
        if (tile.far && tile.far.visible === high) { tile.far.visible = !high; day.shadows++ }
      }
    },
  }
}
export default make
