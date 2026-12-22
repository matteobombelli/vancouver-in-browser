import { BoxGeometry, BufferAttribute, BufferGeometry, CanvasTexture, CircleGeometry, Color, CylinderGeometry, InstancedBufferAttribute, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, SRGBColorSpace, TorusGeometry, Vector3 } from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
// Street furniture from pipeline/furniture/pack.py. Every model stands at the origin with its front (or arm) along -z.
// The common things are instanced; the many rare ones are merged into one mesh per 250 m square ("baked"), one more for the big ones.
const CELL = 125, BLOCK = 250, FAR = 700, BIG = 500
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
// signal poles already carry the whole model set of the first wave; keep their size
const MODELS = {
  lamp: { r: FAR, g: () => join(tube(STEEL, .15, .09, 0, 8.7), box(STEEL, .09, .09, 1.9, 0, 8.72, -.92), box(STEEL, .34, .17, .7, 0, 8.76, -2.1), box(0xf3ecd2, .24, .06, .42, 0, 8.65, -2.15)) },
  post: { r: FAR, g: () => join(tube(DARK, .2, .14, 0, .7), tube(DARK, .08, .06, .7, 3.9), tube(0xf6e7b6, .14, .28, 3.9, 4.35), tube(DARK, .34, .03, 4.35, 4.6)) },
  signalPole: { r: FAR, g: () => join(tube(STEEL, .2, .13, 0, 6.5), tube(STEEL, .25, .22, 0, .3)) },
  arm: { r: FAR, g: () => box(STEEL, .14, .14, 1, 0, 0, -.5) },
  // heads hang from the arm and face the approaching traffic (-x, to the side of the arm)
  head: { r: FAR, g: head },
  ped: { r: 200, g: ped },
  beacon: { r: FAR, g: () => join(tube(STEEL, .08, .07, 0, 3), box(0xd8e021, .75, .75, .06, 0, 2.6, -.1), box(0xe59a12, .5, .16, .12, 0, 2.05, -.1)) },
  // flange, barrel, bonnet with its nut, two hose caps and the pumper cap; `tint` marks what takes the cap colour
  hydrant: { r: 200, g: () => join(...[tube(RED, .22, .22, -.05, .07, 8), tube(RED, .14, .135, .07, .52, 8), tube(RED, .19, .19, .52, .58, 8),
    box(RED, .34, .1, .1, 0, .4), box(RED, .1, .1, .18, 0, .34, -.12)].map(g => mark('tint', 0, g)),
    ...[tube(0xffffff, .165, .13, .58, .66, 8), tube(0xffffff, .13, .045, .66, .76, 8), box(0xffffff, .06, .07, .06, 0, .78),
      box(0xffffff, .07, .13, .13, .2, .4), box(0xffffff, .07, .13, .13, -.2, .4), box(0xffffff, .18, .18, .08, 0, .34, -.23)].map(g => mark('tint', 1, g))) },
  bench: { r: 200, g: () => join(...[-.17, -.055, .06, .175].map(z => box(WOOD, 1.7, .035, .095, 0, .45, z)), ...[.6, .72, .84].map((y, i) => box(WOOD, 1.7, .09, .03, 0, y, .23 + i * .025)),
    ...[.74, -.74].flatMap(x => [box(DARK, .06, .45, .05, x, .22, -.18), box(DARK, .06, .9, .05, x, .45, .23), box(DARK, .07, .04, .45, x, .62, .01)])) },
  bus_stop: { r: 400, g: () => join(tube(STEEL, .045, .045, 0, 2.7), box(0x0a4f9e, .42, .55, .05, 0, 2.4), box(0xf2f2f2, .36, .14, .07, 0, 2.55), box(WHITE, .22, .32, .04, 0, 1.5, -.05)) },
  waste_basket: { r: 200, g: () => join(tube(0x2e3b34, .27, .31, 0, .82, 8), tube(DARK, .32, .32, .82, .86, 8), tube(DARK, .08, .08, .86, .93, 4), tube(0x2e3b34, .33, .18, .93, 1.04, 8), box(STEEL, .24, .1, .02, 0, .66, -.3)) },
  bicycle_parking: { r: 200, g: () => paint(new TorusGeometry(.4, .03, 4, 8, Math.PI).translate(0, .45, 0), STEEL) },
  bollard: { r: 200, g: () => join(tube(DARK, .08, .08, 0, .85), tube(0xd8d8d0, .09, .06, .85, .95)) },
  post_box: { r: 200, g: () => join(box(RED, .55, .95, .5, 0, .7), box(DARK, .5, .22, .45, 0, .11), box(DARK, .34, .05, .02, 0, 1.02, -.26)) },
  meter: { r: 150, g: () => join(tube(STEEL, .035, .03, -.15, 1.05, 5), box(0x34393b, .2, .3, .13, 0, 1.2), box(0x9fc4b4, .13, .08, .01, 0, 1.25, -.07), tube(STEEL, .1, .02, 1.35, 1.42, 6)) },
  signpost: { r: 200, g: () => tube(STEEL, .032, .032, -.3, 2.55, 5) },
}
type Name = keyof typeof MODELS

// ---- the baked things: model(seed, height) and draw distance
const GLASS = 0x9fc3c8
function bike(colour: number) {
  const wheel = (z: number) => paint(new TorusGeometry(.3, .028, 3, 8).rotateY(Math.PI / 2).translate(0, .34, z), DARK)
  return [wheel(-.52), wheel(.52), box(colour, .05, .08, .8, 0, .52, 0), box(colour, .05, .5, .06, 0, .6, -.45), box(colour, .05, .42, .06, 0, .58, .22),
    box(DARK, .1, .05, .24, 0, .82, .25), box(DARK, .5, .04, .04, 0, .93, -.45), box(colour, .12, .22, .3, 0, .48, .48)]
}
const BAKED: Record<string, { r: number, g: (seed: number, height: number) => BufferGeometry[] }> = {
  paystation: { r: 200, g: () => [box(0x2f3a42, .42, 1.45, .3, 0, .68), box(0xa9d4c2, .26, .2, .01, 0, 1.12, -.155), box(0x1d6fb8, .42, .16, .31, 0, 1.33), box(0x14181c, .5, .04, .4, 0, 1.55), box(STEEL, .05, .1, .05, 0, 1.47)] },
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
  bench_stop: { r: 200, g: () => [MODELS.bench.g()] },
  bin_stop: { r: 200, g: () => [MODELS.waste_basket.g()] },
  // one dock of a sharing station, the bike nose-in; seed bit 0 = a bike is there
  dock: { r: 250, g: s => [box(0x3b4045, .62, .09, .5, 0, .02, -.55), box(0x4a5055, .16, .72, .22, 0, .42, -.72), box(0x7fc241, .165, .09, .225, 0, .7, -.72), ...(s & 1 ? bike([0x2a6ebb, 0x3a3f45, 0x2a9d8f][s >> 1] ?? 0x2a6ebb) : [])] },
  dock_post: { r: 250, g: () => [box(0x3b4045, .42, .1, .42, 0, .02), box(0x2a6ebb, .34, 1.9, .14, 0, 1.0), box(0xd9d6c8, .28, .6, .15, 0, 1.45), box(0x14181c, .42, .05, .34, 0, 2.02)] },
  billboard: { r: BIG, g: () => [tube(STEEL, .1, .1, -.3, 2.7, 6, -1.4), tube(STEEL, .1, .1, -.3, 2.7, 6, 1.4), box(0x3c4246, 4.2, 2.3, .16, 0, 3.7), mark('glow', .5, box(0xdfd8c4, 4.0, 2.1, .2, 0, 3.7)), mark('glow', .5, box(0xc4553a, 2.2, .8, .22, -.6, 3.9)), mark('glow', .5, box(0x2c5f8a, 1.2, 1.5, .23, 1.2, 3.6))] },
  vending: { r: 150, g: () => [box(0x2d4f7c, .9, 1.85, .75, 0, .9), mark('glow', .8, box(0xbfe0ee, .55, .9, .02, -.1, 1.15, -.38)), box(DARK, .6, .15, .02, -.1, .45, -.38)] },
  atm: { r: 150, g: () => [box(0x51606a, .6, 1.5, .5, 0, .72), mark('glow', .8, box(0xa8d8e8, .36, .26, .02, 0, 1.15, -.26)), box(0x1d6fb8, .62, .18, .52, 0, 1.56)] },
  planter: { r: 200, g: () => [box(0x9a968c, .9, .8, .9, 0, .2), box(0x4a3b2c, .76, .04, .76, 0, .61), tube(0x3f6b32, .36, .24, .6, .9, 7), tube(0x52803c, .2, .05, .86, 1.08, 6, .1, .05)] },
  fence: { r: 200, g: (_s, l) => [-1, 1].map(k => box(DARK, .06, 1.4, .06, k * (l / 2 - .03), .4)).concat([.2, 1.0].map(y => box(DARK, l, .04, .03, 0, y)),
    Array.from({ length: Math.max(1, Math.round(l / .24) - 1) }, (_, i) => box(DARK, .022, 1.0, .022, ((i + 1) / Math.max(2, Math.round(l / .24)) - .5) * l, .6))) },
  handrail: { r: 200, g: (_s, l) => [-1, 1].map(k => tube(STEEL, .025, .025, -.3, .95, 5, k * (l / 2 - .03))).concat([box(STEEL, l, .05, .05, 0, .95)]) },
  gate: { r: 150, g: () => [-.62, .62].map(x => box(DARK, .09, 1.6, .09, x, .5)).concat([.2, 1.1].map(y => box(DARK, 1.2, .05, .04, 0, y)), [-.4, -.2, 0, .2, .4].map(x => box(DARK, .025, 1.0, .025, x, .65))) },
  line_bollard: { r: 150, g: () => [MODELS.bollard.g()] },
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
const ROWS = 32, SW = 1024, SH = 2048
function atlas(names: string[]) {
  const c = Object.assign(document.createElement('canvas'), { width: SW, height: SH }), g = c.getContext('2d')!
  const rects: Record<string, number[]> = {}
  const at = (key: string, x: number, y: number, w: number, h: number, draw: () => void) => {
    g.save(); g.translate(x, y); g.beginPath(); g.rect(0, 0, w, h); g.clip(); draw(); g.restore()
    rects[key] = [(x + 1) / SW, 1 - (y + h - 1) / SH, (w - 2) / SW, (h - 2) / SH]
  }
  const fill = (c: string, x: number, y: number, w: number, h: number) => { g.fillStyle = c; g.fillRect(x, y, w, h) }
  const text = (s: string, x: number, y: number, size: number, colour: string, max: number) => {
    g.fillStyle = colour; g.font = `600 ${size}px "Helvetica Neue", Arial, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(s, x, y, max)
  }
  names.forEach((n, i) => at('name' + i, (i % 2) * 512, Math.floor(i / 2) * 1024 / ROWS * 2, 512, 1024 / ROWS * 2, () => {
    fill('#0b6b45', 0, 0, 512, 64); g.strokeStyle = '#fff'; g.lineWidth = 3; g.strokeRect(4, 4, 504, 56); text(n, 256, 34, 44, '#fff', 480)
  }))
  const y0 = 1536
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
  const t = new CanvasTexture(c); t.colorSpace = SRGBColorSpace; t.anisotropy = 8
  return { map: t, rects }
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

interface Put { name: string; m: Matrix4; colour?: Color; data?: number[] }
interface Baked { kind: string; x: number; y: number; z: number; yaw: number; seed: number; height: number }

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

const make: LayerFactory = async ctx => {
  const h = await (await fetch('/tiles/furniture/furniture.json')).json()
  const d = new DataView(await (await fetch('/tiles/furniture/' + h.file)).arrayBuffer())
  const off: Record<string, number> = Object.fromEntries(h.fields.map((f: [string, string, number]) => [f[0], f[2]]))
  const kinds: string[] = h.units.kind
  const signs = atlas(h.names ?? [])
  // cell key -> the instances in it; block key -> the baked things in it
  const poles = new Map<string, number[]>()   // where each signal pole stands -> its height and arm
  const cells = new Map<string, Put[]>(), blocks = new Map<string, Baked[]>(), turn = new Matrix4(), v = new Vector3()
  const bigs: Baked[] = [], panes: Matrix4[] = []
  const list = <T,>(map: Map<string, T[]>, key: string) => { let l = map.get(key); if (!l) map.set(key, l = []); return l }
  for (let i = 0; i < h.count; i++) {
    const o = i * h.stride, at = (k: 'x' | 'y' | 'z', a: number) => h.origin[a] + h.scale * d.getInt32(o + off[k], true)
    const x = at('x', 0), y = at('y', 1), z = at('z', 2), kind = kinds[d.getUint8(o + off.kind)]
    const yaw = -d.getUint8(o + off.heading) / 256 * Math.PI * 2, height = d.getUint8(o + off.height) * h.units.height, seed = d.getUint8(o + off.seed)
    const here = list(cells, `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`)
    turn.makeRotationY(yaw)
    const put = (name: string, sy = 1, sz = 1, fwd = 0, up = 0, colour?: Color, sx = 1, data?: number[]) => {
      v.set(0, up, -fwd).applyMatrix4(turn)
      here.push({ name, colour, data, m: new Matrix4().makeRotationY(yaw).scale(new Vector3(sx, sy, sz)).setPosition(x + v.x, y + v.y, z + v.z) })
    }
    const sign = (w: number, ht: number, up: number, front: string, back: string, along = 0) => {
      // along: metres from the pole in the plate's own direction (its local x)
      v.set(along, up, 0).applyMatrix4(turn)
      here.push({ name: 'sign', data: [...signs.rects[front], ...signs.rects[back], w, ht], m: new Matrix4().makeRotationY(yaw).setPosition(x + v.x, y + v.y, z + v.z) })
    }
    if (kind === 'lamp') put('lamp', height / 9)
    else if (kind === 'post') put('post', height / 4.5)
    else if (kind === 'signal') {
      put('signalPole', height / 6.5); put('arm', 1, seed * .1, 0, height - .25)
      poles.set(`${d.getInt32(o + off.x, true)},${d.getInt32(o + off.z, true)},${d.getUint8(o + off.heading)}`, [height, seed * .1])
    }
    else if (kind === 'phase') {
      // one record per signal pole: its heads hang where the pole's arm puts them
      const code = Math.round(height * 10), data = [seed, code >> 4, code & 15]
      const pole = poles.get(`${d.getInt32(o + off.x, true)},${d.getInt32(o + off.z, true)},${d.getUint8(o + off.heading)}`)
      if (pole) {
        const [ph, arm] = pole
        put('head', 1, 1, arm - .3, ph - .7, undefined, 1, data); if (arm > 5) put('head', 1, 1, arm * .55, ph - .7, undefined, 1, data)
        put('head', 1, 1, .3, 3.6, undefined, 1, data); put('ped', 1, 1, 0, 0, undefined, 1, data)
      }
    } else if (kind === 'hydrant') put('hydrant', 1, 1, 0, 0, CAPS[seed] ?? CAPS[0])
    else if (kind === 'meter' && seed === 2) { put('signpost', .85); sign(.24, .34, 2.0, 'zone', 'grey') }   // 'Zone Only': pay by phone, a plate and no meter
    else if (kind === 'meter') put('meter', 1, 1, 0, 0, undefined, seed === 1 ? 1.7 : 1)
    else if (kind === 'stop_sign') { put('signpost', .93); sign(.76, .76, 2.35, 'stop', 'back') }
    else if (kind === 'oneway_sign') {
      // the arrow runs the way the traffic does; heading is the face turned to the right of that travel
      put('signpost'); sign(.92, .3, 2.45, 'right', 'left')
    } else if (kind === 'noparking_sign') { put('signpost', .9); sign(.3, .43, 2.1, 'noparking', 'grey') }
    else if (kind === 'disabled_sign') { put('signpost', .9); sign(.3, .43, 2.1, 'disabled', 'grey') }
    else if (kind === 'blade') {
      // heading = along the street named: the plate lies in that direction, clear of the pole
      v.set(0, height, -.72).applyMatrix4(turn)
      here.push({ name: 'sign', data: [...signs.rects['name' + seed], ...signs.rects['name' + seed], 1.15, .23], m: new Matrix4().makeRotationY(yaw + Math.PI / 2).setPosition(x + v.x, y + v.y, z + v.z) })
    } else if (kind in BAKED) {
      const b = { kind, x, y, z, yaw, seed, height }
      if (BIGS.includes(kind)) bigs.push(b)
      else list(blocks, `${Math.floor(x / BLOCK)},${Math.floor(z / BLOCK)}`).push(b)
      if (kind === 'shelter') for (const [px, pz, w, turned] of [[.0, .63, 3.05, 0], [1.55, .08, 1.05, 1]]) {
        v.set(px, 1.28, pz).applyMatrix4(turn)
        panes.push(new Matrix4().makeRotationY(yaw + turned * Math.PI / 2).scale(new Vector3(w, 1.62, 1)).setPosition(x + v.x, y + v.y, z + v.z))
      }
    } else put(kind)
  }

  const meshes = {} as Record<string, InstancedMesh>, span = (r: number) => Math.ceil(r / CELL)
  const radius = (name: string) => name === 'sign' ? 200 : MODELS[name as Name].r
  const count = new Map<string, Map<string, number>>()   // name -> cell -> instances
  for (const [key, l] of cells) for (const p of l) {
    let m = count.get(p.name); if (!m) count.set(p.name, m = new Map()); m.set(key, (m.get(key) ?? 0) + 1)
  }
  for (const [name, per] of count) {
    // capacity: the busiest window of cells the camera could ever draw
    const R = radius(name), n = span(R), sum = new Map<string, number>()
    for (const [key, c] of per) {
      const [i, j] = key.split(',').map(Number)
      for (let a = i - n; a <= i + n; a++) for (let b = j - n; b <= j + n; b++) sum.set(`${a},${b}`, (sum.get(`${a},${b}`) ?? 0) + c)
    }
    const most = Math.max(...sum.values())
    const signal = name === 'head' || name === 'ped', isSign = name === 'sign'
    const mat = new MeshStandardMaterial({ vertexColors: !isSign, roughness: .7, map: isSign ? signs.map : null, alphaTest: isSign ? .5 : 0 })
    const geo = isSign ? plate() : MODELS[name as Name].g()
    const extra = (attr: string, size: number) => { const a = new InstancedBufferAttribute(new Float32Array(most * size), size); geo.setAttribute(attr, a) }
    if (signal) { extra('phase', 3); if (!geo.attributes.other) mark('other', 0, geo) }
    if (isSign) { extra('rectF', 4); extra('rectB', 4); extra('plateSize', 2) }
    mat.onBeforeCompile = s => {
      s.vertexShader = fade(s.vertexShader, R)
      if (signal) {
        s.uniforms.uDayTime = day.u.uDayTime
        s.vertexShader = SIGNAL + "\n" + s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvLit = signalLight();')
        s.fragmentShader = 'varying vec3 vLit;\n' + s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += vLit;')
      }
      if (name === 'hydrant') s.vertexShader = 'attribute float tint;\n' + s.vertexShader.replace('#include <color_vertex>', '#include <color_vertex>\nif (tint < .5) vColor.rgb = color.rgb;')
      if (isSign) {
        s.vertexShader = 'attribute float side; attribute vec4 rectF, rectB; attribute vec2 plateSize;\n' + s.vertexShader
          .replace('#include <uv_vertex>', '#include <uv_vertex>\n{ vec4 r = side < .5 ? rectF : rectB; vMapUv = r.xy + uv * r.zw; }')
          .replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed.xy *= plateSize;')
      }
    }
    mat.customProgramCacheKey = () => 'furniture' + R + (signal ? 'lit' : isSign ? 'sign' : name === 'hydrant' ? 'tint' : '')
    const m = meshes[name] = new InstancedMesh(geo, share(mat), most)
    if (name === 'hydrant') m.setColorAt(0, CAPS[0])
    m.count = 0; m.visible = false; m.frustumCulled = false; ctx.scene.add(m)
  }

  // ---- baked: one mesh per block, written directly into its arrays; `anchor` lets each thing shrink by itself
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
    const parts = items.map(b => {
      const length = b.kind === 'fence' || b.kind === 'handrail' || b.kind === 'basin' ? b.height : 0
      const key = `${b.kind},${['cart', 'art', 'shelter', 'dock', 'newsbox'].includes(b.kind) ? b.seed : 0},${length}`
      let g = models.get(key)
      if (!g) models.set(key, g = BAKED[b.kind].g(b.seed, length).map(x => x.index ? x.toNonIndexed() : x))
      return g
    })
    const n = parts.reduce((s, g) => s + g.reduce((t, x) => t + x.attributes.position.count, 0), 0)
    const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), col = new Float32Array(n * 3), anchor = new Float32Array(n * 4), glow = new Float32Array(n)
    let k = 0
    items.forEach((b, i) => {
      const c = Math.cos(b.yaw), s = Math.sin(b.yaw), R = BAKED[b.kind].r
      // grates lie on the slope along their depth, fences and rails along their length
      const slope = b.kind === 'grate' || b.kind === 'fence' || b.kind === 'handrail' ? (b.seed - 128) / 200 : 0, sx = b.kind === 'grate' ? 0 : 1
      for (const g of parts[i]) {
        const P = g.attributes.position.array, N = g.attributes.normal.array, G = g.attributes.glow?.array
        col.set(g.attributes.color.array, k * 3)
        for (let j = 0; j < P.length; j += 3, k++) {
          const x = P[j], z = P[j + 2], y = P[j + 1] + slope * (sx ? x : -z)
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
    const m = new Mesh(g, baked); m.castShadow = m.receiveShadow = true; m.visible = false; ctx.scene.add(m)
    return m
  }
  const made = new Map<string, Mesh>(), far = bigs.length ? bake(bigs) : null
  const glass = new InstancedMesh(plate(), share(new MeshStandardMaterial({ color: GLASS, roughness: .08, metalness: .3, transparent: true, opacity: .28, depthWrite: false })), Math.max(1, panes.length))
  panes.forEach((m, i) => glass.setMatrixAt(i, m)); glass.count = panes.length; glass.frustumCulled = false; glass.visible = false; ctx.scene.add(glass)

  let last = '', waiting: string[] = []
  return {
    name: 'furniture',
    busy: () => waiting.length > 0,
    update(_dt, camera) {
      const p = camera.position, ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), high = p.y > FAR + 250
      // one new block a frame
      const next = waiting.shift(); if (next) { const m = bake(blocks.get(next)!); made.set(next, m); m.visible = true; day.shadows++ }
      const key = high ? 'high' : `${ci},${cj}`
      if (key === last) return          // refill only when the camera changes cell
      last = key
      for (const m of Object.values(meshes)) m.count = 0
      if (!high) for (let a = -span(FAR); a <= span(FAR); a++) for (let b = -span(FAR); b <= span(FAR); b++) {
        for (const put of cells.get(`${ci + a},${cj + b}`) ?? []) {
          if (Math.max(Math.abs(a), Math.abs(b)) > span(radius(put.name))) continue
          const m = meshes[put.name], n = m.count++
          m.setMatrixAt(n, put.m); if (put.colour) m.setColorAt(n, put.colour)
          if (put.name === 'sign') {
            const g = m.geometry, q = put.data!
            g.attributes.rectF.array.set(q.slice(0, 4), n * 4); g.attributes.rectB.array.set(q.slice(4, 8), n * 4); g.attributes.plateSize.array.set(q.slice(8), n * 2)
          } else if (put.data) m.geometry.attributes.phase.array.set(put.data, n * 3)
        }
      }
      for (const m of Object.values(meshes)) {
        m.visible = m.count > 0; m.instanceMatrix.needsUpdate = true; if (m.instanceColor) m.instanceColor.needsUpdate = true
        for (const a of ['phase', 'rectF', 'rectB', 'plateSize']) if (m.geometry.attributes[a]) m.geometry.attributes[a].needsUpdate = true
      }
      // baked blocks within reach of their longest draw distance (300 m)
      waiting = []; let changed = false
      for (const k of blocks.keys()) {
        const [i, j] = k.split(',').map(Number), near = !high && Math.hypot(Math.max(i * BLOCK - p.x, 0, p.x - (i + 1) * BLOCK), Math.max(j * BLOCK - p.z, 0, p.z - (j + 1) * BLOCK)) < 300
        const m = made.get(k)
        if (m) { if (m.visible !== near) changed = true; m.visible = near }
        else if (near) waiting.push(k)
      }
      if (far) { if (far.visible === high) changed = true; far.visible = !high }
      glass.visible = !high && panes.length > 0
      if (changed) day.shadows++
    },
  }
}
export default make
