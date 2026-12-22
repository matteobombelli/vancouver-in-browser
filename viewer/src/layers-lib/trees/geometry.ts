// The shapes of the trees, grown once at start-up (a few ms each). A shape knows no size: the shader stretches it to the height, crown radius, trunk and
// crown base of each tree.
// position: x, z in crown radii; y = -1 at the ground, 0 at the bottom of the crown, 1 at the top.
// aOff: wood: across the stick, in trunk radii; foliage: from `position` to the corner, in crown radii, so sprays keep their proportions on any tree.
// aTag: light that reaches it (0..1), a random number per bunch, 1 = foliage, then for wood the thickness of the stick / 2, for foliage a random number per spray
// (the order in which sprays come and go when a tree changes level).
import { BufferAttribute, IcosahedronGeometry, InstancedBufferGeometry, Vector3 } from 'three'
import { mergeVertices } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { Form } from './species'

const V = (x = 0, y = 0, z = 0) => new Vector3(x, y, z), UP = V(0, 1, 0)
const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mix = (a: number, b: number, t: number) => a + (b - a) * t
const smooth = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t) }
/** crown height in crown radii of the usual tree of a shape: only to turn directions into shape space */
export const ASPECT: Record<Form, number> = { round: 1.65, dome: 1.5, vase: 1.35, oval: 2.1, column: 4.2, airy: 2, tall: 2.4, fir: 5, cedar: 4.6, spire: 4.6, pine: 2.2, flame: 5.5, palm: 1.1, shrub: 1.5, grove: 2, firs: 4 }

class Builder {
  pos: number[] = []; off: number[] = []; nor: number[] = []; uv: number[] = []; tag: number[] = []; index: number[] = []; n = 0
  s: number
  constructor(seed: number) { this.s = seed * 7919 + 17 }
  rand = (a = 0, b = 1) => { this.s = Math.imul(this.s ^ this.s >>> 15, 0x2c1b3c6d) + 0x9e3779b9 | 0; return a + (b - a) * ((this.s ^ this.s >>> 12) >>> 0) / 4294967296 }
  vert(p: Vector3, o: Vector3, n: Vector3, u: number, v: number, ao: number, id: number, leaf: number, thick = 0) {
    this.pos.push(p.x, p.y, p.z); this.off.push(o.x, o.y, o.z); this.nor.push(n.x, n.y, n.z); this.uv.push(u, v); this.tag.push(ao, id, leaf, thick); return this.n++
  }
  /** A bent, tapering stick through `pts`; its thickness at each in trunk radii. `flare`: the roots spread at its foot. */
  stick(pts: Vector3[], thick: number[], sides: number, ao: number | ((y: number) => number) = 1, flare = 0) {
    const first = this.n, side = V(), over = V(), dir = V()
    pts.forEach((p, i) => {
      dir.subVectors(pts[Math.min(i + 1, pts.length - 1)], pts[Math.max(i - 1, 0)]); dir.y *= 1.6; dir.normalize()
      side.set(1, 0, 0); if (Math.abs(dir.x) > .9) side.set(0, 0, 1)
      over.crossVectors(dir, side).normalize(); side.crossVectors(over, dir).normalize()
      for (let k = 0; k <= sides; k++) {
        const a = k / sides * Math.PI * 2, n = side.clone().multiplyScalar(Math.cos(a)).addScaledVector(over, Math.sin(a))
        // buttresses: a few lobes at the foot of the trunk
        const r = thick[i] * (flare && i === 0 ? 1 + flare * (.75 + .5 * Math.sin(a * 3 + 1) * Math.cos(a * 2)) : flare && i < 3 && pts.length > 5 ? 1 + flare * (i === 1 ? .42 + .2 * Math.sin(a * 3 + 1) * Math.cos(a * 2) : .12) : 1)
        this.vert(p, n.clone().multiplyScalar(r), n, k / sides, i, typeof ao === 'number' ? ao : ao(p.y), .5, 0, thick[0] / 2)
      }
    })
    const w = sides + 1
    for (let i = 0; i < pts.length - 1; i++) for (let k = 0; k < sides; k++) { const a = first + i * w + k; this.index.push(a, a + w, a + 1, a + 1, a + w, a + w + 1) }
  }
  /** A flat spray from its stalk at p, growing along `out` (unit), `face` roughly the way it looks. long, wide in crown radii. */
  spray(p: Vector3, out: Vector3, face: Vector3, long: number, wide: number, n: Vector3, ao: number, id: number) {
    const side = V().crossVectors(out, face).normalize().multiplyScalar(wide / 2), tip = out.clone().multiplyScalar(long), a = this.n, o = this.rand()
    this.vert(p, side.clone().negate(), n, 0, 0, ao * .78, id, 1, o); this.vert(p, side, n, 1, 0, ao * .78, id, 1, o)
    this.vert(p, side.clone().add(tip), n, 1, 1, ao, id, 1, o); this.vert(p, tip.clone().sub(side), n, 0, 1, ao, id, 1, o)
    this.index.push(a, a + 1, a + 2, a, a + 2, a + 3)
  }
  /** A bough: a strip that bends through `line` (offsets in crown radii from the trunk at height y), its two halves hanging a little like a roof. */
  bough(y: number, line: Vector3[], half: number, sag: number, ao: number, id: number, roof: boolean) {
    const node = V(0, y, 0), out = V(line[line.length - 1].x, 0, line[line.length - 1].z).normalize(), side = V(-out.z, 0, out.x), first = this.n, w = roof ? 3 : 2, order = this.rand()
    line.forEach((p, i) => {
      const v = i / (line.length - 1), n = V(out.x * .55, .8, out.z * .55), light = ao * mix(.42, 1.05, v)
      for (const u of roof ? [0, .5, 1] : [0, 1]) {
        const o = p.clone().addScaledVector(side, (u - .5) * 2 * half); o.y -= Math.abs(u - .5) * 2 * sag * half
        this.vert(node, o, n.clone().addScaledVector(side, (u - .5) * .7).normalize(), u, v, light, id, 1, order)
      }
    })
    for (let i = 0; i < line.length - 1; i++) for (let k = 0; k < w - 1; k++) { const a = first + i * w + k; this.index.push(a, a + 1, a + w, a + 1, a + w + 1, a + w) }
  }
  /** A lumpy cone that only casts a shadow. */
  solid(rows: [number, number][], sides: number) {
    const first = this.n, id = this.rand()
    for (const [y, r] of rows) for (let k = 0; k < sides; k++) { const a = k / sides * Math.PI * 2, j = r * this.rand(.8, 1.1); this.vert(V(Math.cos(a) * j, y, Math.sin(a) * j), V(), UP, .5, .5, 1, id, 1) }
    for (let i = 0; i < rows.length - 1; i++) for (let k = 0; k < sides; k++) { const a = first + i * sides + k, b = first + i * sides + (k + 1) % sides; this.index.push(a, a + sides, b, b, a + sides, b + sides) }
  }
  blob() {
    const ico = new IcosahedronGeometry(1, 0); ico.deleteAttribute('uv'); ico.deleteAttribute('normal')
    const g = mergeVertices(ico), p = g.getAttribute('position'), first = this.n
    for (let i = 0; i < p.count; i++) { const k = this.rand(.84, 1.08); this.vert(V(p.getX(i) * k, .5 + p.getY(i) * .5 * k, p.getZ(i) * k), V(), UP, .5, .5, 1, .5, 1) }
    for (const i of g.getIndex()!.array) this.index.push(first + i)
  }
  done() {
    const g = new InstancedBufferGeometry(), f = (a: number[], n: number) => new BufferAttribute(new Float32Array(a), n)
    g.setAttribute('position', f(this.pos, 3)); g.setAttribute('aOff', f(this.off, 3)); g.setAttribute('normal', new BufferAttribute(Int8Array.from(this.nor, x => Math.round(x * 127)), 3, true))
    g.setAttribute('aUv', f(this.uv, 2)); g.setAttribute('aTag', new BufferAttribute(Uint8Array.from(this.tag, x => Math.round(clamp(x) * 255)), 4, true))
    g.setIndex(this.index); g.instanceCount = 0
    return g
  }
}

/** How a broadleaf crown is made. wide(y): its half width at height y. */
interface Crown {
  wide: (y: number) => number
  bunches: number; size: number // bunches of foliage, and their radius
  sprays: number; long: number // sprays a bunch, and how long
  limbs: number; from: [number, number]; leader: number // main limbs, the heights on the trunk they leave at, how far up the trunk itself goes
  hang?: number; hollow?: number; bend?: number; stems?: number
}
const egg = (low: number, k = 1) => (y: number) => k * Math.sqrt(clamp(1 - ((y - low) / (y < low ? low + .08 : 1.02 - low)) ** 2))
const CROWNS: Partial<Record<Form, Crown>> = {
  round: { wide: egg(.42), bunches: 30, size: .34, sprays: 17, long: .36, limbs: 5, from: [-.16, .2], leader: .55 },
  dome: { wide: y => egg(.3)(y) * mix(1, .94, y), bunches: 34, size: .32, sprays: 17, long: .35, limbs: 6, from: [-.22, .12], leader: .4, bend: 1.3 },
  vase: { wide: y => clamp(mix(.42, 1.02, smooth(0, .62, y)) * Math.sqrt(clamp(1.02 - ((y - .55) / .5) ** 2 * (y > .55 ? 1 : 0)))), bunches: 26, size: .34, sprays: 16, long: .38, limbs: 5, from: [-.35, -.1], leader: .05, bend: .6 },
  oval: { wide: y => egg(.3)(y) * mix(1.04, .85, y), bunches: 32, size: .32, sprays: 17, long: .34, limbs: 6, from: [-.1, .45], leader: .85 },
  column: { wide: y => egg(.38)(y), bunches: 30, size: .46, sprays: 17, long: .52, limbs: 6, from: [-.05, .4], leader: .9, bend: .3 },
  airy: { wide: egg(.38), bunches: 27, size: .29, sprays: 15, long: .42, limbs: 5, from: [-.1, .5], leader: .88, hang: .75 },
  tall: { wide: y => egg(.5)(y) * (1 - .12 * Math.sin(y * 9)), bunches: 26, size: .36, sprays: 16, long: .4, limbs: 5, from: [-.12, .4], leader: .75 },
  pine: { wide: y => mix(1, .55, y) * smooth(-.12, .12, y), bunches: 21, size: .3, sprays: 15, long: .36, limbs: 9, from: [-.05, .85], leader: .97, hollow: .7 },
  flame: { wide: y => Math.sqrt(clamp(y * 7 + .3)) * (1 - y ** 2.2) ** .8, bunches: 34, size: .5, sprays: 15, long: .62, limbs: 0, from: [0, 0], leader: .9, hang: -1.2 },
  shrub: { wide: y => egg(.35)(y), bunches: 20, size: .42, sprays: 17, long: .42, limbs: 5, from: [-1, -.9], leader: .1, stems: 1 },
}
/** Shapes that have a closest level, with every twig in its true size; and how many twigs that is. */
export const TWIGGY: Form[] = ['round', 'dome', 'vase', 'oval', 'column', 'airy', 'tall'], TWIGS = 4200
function broadleaf(form: Form, near: boolean, close = false) {
  const c = CROWNS[form]!, b = new Builder(form.length * 31 + form.charCodeAt(0)), tall = ASPECT[form], hang = c.hang ?? 0
  // bunches: spread out over the crown's outside, the best of a dozen tries each
  const at: Vector3[] = []
  for (let i = 0; i < c.bunches; i++) {
    let best = V(), far = -1
    for (let t = 0; t < 14; t++) {
      const y = b.rand(.02, .98), a = b.rand(0, Math.PI * 2), r = Math.max(c.wide(y) - c.size * .55, 0) * Math.sqrt(b.rand(c.hollow ?? .45, 1)), p = V(Math.cos(a) * r, clamp(y, c.size * .5 / tall, 1 - c.size * .62 / tall), Math.sin(a) * r)
      let d = 9; for (const q of at) d = Math.min(d, Math.hypot(p.x - q.x, (p.y - q.y) * tall, p.z - q.z))
      if (d > far) { far = d; best = p }
    }
    at.push(best)
  }
  if (close) return twigs(c, b, at, tall)
  // trunk: it leans and winds a little
  const w1 = b.rand(0, 6), lean = b.rand(.02, .06), trunk = (y: number) => { const t = (y + 1) / 2; return V(Math.cos(w1) * lean * t * 2 + Math.sin(t * 7 + w1) * .03 * t, y, Math.sin(w1) * lean * t * 2 + Math.cos(t * 6 + w1) * .03 * t) }
  const thick = (y: number) => y < 0 ? mix(1.06, .86, y + 1) : .86 * (1 - .92 * clamp(y / Math.max(c.leader, .1))) ** .8
  if (!c.stems) {
    const ys = near ? [-1, -.965, -.9, -.7, -.45, -.2, 0, ...[.2, .45, .7, 1].map(t => t * c.leader)] : [-1, -.8, 0, c.leader * .55, c.leader]
    b.stick(ys.map(trunk), ys.map(thick), near ? 11 : 5, y => mix(1, .62, smooth(-.12, .15, y)), near ? .75 : .5)
  }
  // limbs share the bunches out by direction; each runs to the middle of its own
  const limbs: { pts: Vector3[]; thick: number[] }[] = [], turn = b.rand(0, 6)
  const limbOf = at.map(p => c.limbs ? Math.floor(((Math.atan2(p.z, p.x) - turn) / (Math.PI * 2) + 2) % 1 * c.limbs) : -1)
  for (let i = 0; i < c.limbs; i++) {
    const mine = at.filter((_, k) => limbOf[k] === i); if (!mine.length) continue
    const m = mine.reduce((s, p) => s.add(p), V()).multiplyScalar(1 / mine.length), y0 = mix(c.from[0], c.from[1], (i * .618 + .3) % 1), a = trunk(y0), r0 = c.stems ? .7 : clamp(thick(y0) * .72, .22, .7)
    if (c.stems) a.set(b.rand(-.15, .15), -1, b.rand(-.15, .15))
    m.y = Math.max(m.y + .12, y0 + .15); m.x *= 1.1; m.z *= 1.1
    const lift = (c.bend ?? 1) * .16, pts = [0, .22, .48, .76, 1].map(t => a.clone().lerp(m, t).add(V(b.rand(-.03, .03), -lift * Math.sin(t * Math.PI) * (c.stems ? 0 : 1) * .6, b.rand(-.03, .03)).multiplyScalar(t ? 1 : 0)))
    limbs[i] = { pts, thick: [1, .82, .62, .42, .2].map(t => t * r0) }
    b.stick(near ? pts : [pts[0], pts[2], pts[4]], near ? limbs[i].thick : [r0, r0 * .6, r0 * .2], near ? 6 : 3, .85)
  }
  at.forEach((p, i) => {
    // the branch that carries this bunch, from the nearest stretch of its limb or of the trunk
    const away = (q: Vector3) => Math.hypot(q.x - p.x, (q.y - p.y) * tall, q.z - p.z), limb = limbs[limbOf[i]], along = limb ? limb.pts : [trunk(clamp(p.y - .25, 0, c.leader))]
    const k = along.reduce((s, q, j) => away(q) < away(along[s]) ? j : s, 0), j = Math.max(k - 1, 0), root = along[j], r = limb ? limb.thick[j] * .5 : .12
    if (near) b.stick([root, root.clone().lerp(p, .5).add(V(b.rand(-.04, .04), .02, b.rand(-.04, .04))), p], [Math.max(r, .07), Math.max(r * .6, .045), .025], 4, .75)
    // its foliage: sprays laid like shingles over a ball
    const depth = Math.hypot(p.x, p.z) / Math.max(c.wide(p.y), .2), high = p.y, id = b.rand(), crown = V(p.x, (p.y - .42) * 1.5, p.z).normalize()
    const big = .72 + .6 * ((i * .618) % 1), n = near ? Math.round(c.sprays * 1.7) : 5, long = c.long * (near ? .77 : 1.62), phase = b.rand(0, 6)
    for (let s = 0; s < n; s++) {
      const y = 1 - 1.72 * (s + .5) / n, q = Math.sqrt(1 - y * y), a = s * 2.39996 + phase, d = V(Math.cos(a) * q, y, Math.sin(a) * q)
      const base = p.clone().add(V(d.x, d.y / tall, d.z).multiplyScalar(c.size * big * (near ? b.rand(.34, .8) : b.rand(.32, .62)))), tangent = V().crossVectors(d, V(b.rand(-1, 1), b.rand(-1, 1), b.rand(-1, 1))).normalize()
      const out = d.clone().multiplyScalar(.62).addScaledVector(tangent, .62).addScaledVector(crown, .4); out.y -= hang * .8; out.normalize()
      const face = d.clone().multiplyScalar(.9).addScaledVector(crown, .35).add(V(0, .25, 0))
      const light = clamp((.5 + .5 * smooth(.25, .95, Math.max(depth, high * 1.05))) * mix(.62, 1.04, .5 + .5 * (d.y * .7 + d.dot(crown) * .5)) * mix(.8, 1.02, high))
      const nn = d.clone().multiplyScalar(.6).addScaledVector(crown, .55).add(V(0, .22, 0)).normalize(), size = long * (.4 + .6 * big) * b.rand(.8, 1.18)
      if (hang > 0) base.y += size * .3 / tall
      b.spray(base.addScaledVector(V(out.x, out.y / tall, out.z), -size * .3), out, face, size, size * (hang > 0 ? .8 : 1), nn, light, id)
    }
  })
  return b.done()
}

/** The foliage of the closest level. `aOff` of a twig is in twig lengths, so a big crown has more twigs, not longer ones: the shader takes as many as it needs, by their random number. */
function twigs(c: Crown, b: Builder, at: Vector3[], tall: number) {
  const big = at.map((_, i) => .72 + .6 * ((i * .618) % 1)), all = big.reduce((s, x) => s + x * x, 0), hang = c.hang ?? 0
  at.forEach((p, i) => {
    const n = Math.round(TWIGS * big[i] ** 2 / all), phase = b.rand(0, 6), crown = V(p.x, (p.y - .42) * 1.5, p.z).normalize(), depth = Math.hypot(p.x, p.z) / Math.max(c.wide(p.y), .2), id = b.rand()
    for (let s = 0; s < n; s++) {
      const y = 1 - 1.8 * (s + .5) / n, q = Math.sqrt(1 - y * y), a = s * 2.39996 + phase, d = V(Math.cos(a) * q, y, Math.sin(a) * q), far = b.rand(.2, .88) * c.size * big[i]
      const base = p.clone().add(V(d.x, d.y / tall, d.z).multiplyScalar(far)), any = V(b.rand(-1, 1), b.rand(-1, 1), b.rand(-1, 1))
      const out = d.clone().multiplyScalar(.6).addScaledVector(crown, .35).addScaledVector(any, .75); out.y -= .15 + hang; out.normalize()
      const face = V(0, .7, 0).addScaledVector(d, .55).addScaledVector(crown, .3).addScaledVector(V(b.rand(-1, 1), b.rand(-1, 1), b.rand(-1, 1)), .5).normalize()
      const light = clamp((.5 + .5 * smooth(.25, .95, Math.max(depth, p.y * 1.05))) * mix(.62, 1.04, .5 + .5 * (d.y * .7 + d.dot(crown) * .5)) * mix(.72, 1.04, far / (.88 * c.size * big[i])))
      const nn = d.clone().multiplyScalar(.45).addScaledVector(crown, .4).addScaledVector(face, .55).normalize(), long = b.rand(.8, 1.2)
      b.spray(base, out, face, long, long, nn, light, mix(id, b.rand(), .35))
    }
    // the thin branches they sit on
    for (let s = 0; s < 6; s++) {
      const y = b.rand(-.5, .95), q = Math.sqrt(1 - y * y), a = b.rand(0, 7), l = c.size * big[i] * b.rand(.7, 1), e = p.clone().add(V(Math.cos(a) * q * l, y * l / tall, Math.sin(a) * q * l))
      b.stick([p, p.clone().lerp(e, .5).add(V(b.rand(-.03, .03), b.rand(0, .02), b.rand(-.03, .03))), e], [.05, .03, .012], 3, .7)
    }
  })
  return b.done()
}

/** A conifer with boughs in a spiral. long(y): how far they reach. arch: up near the trunk, then down; lift: the tips turn up again. */
interface Fir { boughs: number; long: (y: number) => number; half: number; arch: number; drop: number; lift: number; ragged: number; sag: number; curtain?: boolean; nod?: number; stubs?: number; flare: number; foot: number }
const FIRS: Partial<Record<Form, Fir>> = {
  fir: { boughs: 170, long: y => mix(1.04, .1, clamp(y) ** 1.35) * smooth(-.1, .22, y + .06), half: .36, arch: .12, drop: .12, lift: .16, ragged: .5, sag: .95, stubs: 9, flare: .55, foot: 0 },
  cedar: { boughs: 150, long: y => mix(1.05, .07, clamp(y) ** 1.15), half: .36, arch: .02, drop: .5, lift: .22, ragged: .3, sag: 1.15, curtain: true, flare: 1.15, foot: -.12 },
  spire: { boughs: 160, long: y => mix(1.06, .05, clamp(y) ** 1.12), half: .35, arch: .1, drop: .3, lift: .06, ragged: .32, sag: 1, nod: .1, flare: .6, foot: -.05 },
}
function conifer(form: Form, near: boolean) {
  const c = FIRS[form]!, b = new Builder(form.length * 53 + form.charCodeAt(1)), w = b.rand(0, 6), n = near ? c.boughs : Math.round(c.boughs * .7), wider = near ? 1 : 1.3, tall = ASPECT[form]
  const trunk = (y: number) => V(Math.sin((y + 1) * 2 + w) * .03 * (y + 1), y, Math.cos((y + 1) * 1.7 + w) * .03 * (y + 1)), ys = near ? [-1, -.97, -.91, -.75, -.4, 0, .3, .6, .98] : [-1, -.85, 0, .95]
  b.stick(ys.map(trunk), ys.map(y => clamp(1.05 - .16 * (y + 1) - (y > 0 ? .84 * y : 0), .03, 2)), near ? 12 : 5, y => mix(1, .42, smooth(-.12, .1, y)), near ? c.flare : c.flare * .6)
  if (near) for (let i = 0; i < (c.stubs ?? 0); i++) { const y = b.rand(-.55, -.05), a = b.rand(0, 7), l = b.rand(.15, .5), p = trunk(y); b.stick([p, p.clone().add(V(Math.cos(a) * l, b.rand(-.02, .01), Math.sin(a) * l))], [.09, .02], 3, .8) }
  for (let i = 0; i < n; i++) {
    // closer together towards the top, where they are short
    const t = (i + b.rand(-.4, .4)) / n, y = mix(c.foot, .97, clamp(t) ** .82), a = i * 2.39996 + b.rand(-.4, .4), cut = b.rand() < c.ragged * .3 ? .55 : 1, l = Math.max(c.long(y) * (1 - c.ragged * .5 * b.rand()) * cut, .11)
    const dx = Math.cos(a), dz = Math.sin(a), young = smooth(.6, 1, y), P = (u: number, h: number) => V(dx * l * u, h * l, dz * l * u)
    const end = mix(c.lift - c.drop, .55, young), mid = mix(c.arch - c.drop * .35, .4, young)
    const line = near ? [P(.02, 0), P(.36, mid * .8), P(.7, mid * .55 + end * .45 - c.lift * .4 * (1 - young)), P(1, end)] : y < .5 ? [P(.02, 0), P(.55, mid * .8), P(1, end)] : [P(.02, 0), P(1, end)]
    const half = (c.half * mix(.8, 1, Math.min(l, 1)) * l + .025 + .05 * young) * wider, ao = mix(.62, 1.05, y) * b.rand(.86, 1.06), id = b.rand()
    b.bough(y, line, half, c.sag * mix(1, near ? .5 : .75, young), ao, id, true)
    if (c.curtain && near && i % 3 === 1 && y < .8) { // sprays that hang from the bough
      const o = P(.52, mid * .6), first = b.n, side = V(dx, 0, dz), order = b.rand()
      for (const [u, v] of [[0, 0], [1, 0], [1, 1], [0, 1]]) b.vert(V(0, y, 0), o.clone().addScaledVector(side, (u - .5) * l * .8).add(V(0, -v * l * .5, 0)), V(dx * .5, .5, dz * .5).normalize(), u, v, ao * mix(.7, .9, v), id, 1, order)
      b.index.push(first, first + 1, first + 2, first, first + 2, first + 3)
    }
  }
  // the leading shoot: two crossed sprays, upright; a hemlock's hangs over
  const nod = c.nod ?? 0, l = .075 * tall
  for (let i = 0; i < 2; i++) b.spray(V(0, .93, 0), V(nod * (i ? 1 : .6), 1, 0).normalize(), V(i, .05, 1 - i).normalize(), l, l * .42, V(0, 1, 0), 1.05, .5)
  return b.done()
}
function palm(near: boolean) {
  const b = new Builder(5); b.stick([V(0, -1), V(.02, -.5), V(0, 0), V(0, .5)], [1.25, 1, 1.15, .8], near ? 8 : 4, 1, .2)
  const n = near ? 26 : 12
  for (let i = 0; i < n; i++) {
    const t = i / n, a = i * 2.39996, up = mix(1.1, -.75, t), o = V(Math.cos(a), up, Math.sin(a)).normalize(), p = V(0, .42, 0), l = 1.05
    b.spray(p, o, V(-Math.cos(a) * up, 1, -Math.sin(a) * up), l, l * (near ? .95 : 1.2), V(o.x * .5, .75, o.z * .5).normalize(), mix(1.05, .6, t), b.rand())
  }
  return b.done()
}
/** Leaves and twigs only: the near shape goes on drawing the trunk and the limbs. */
export const foliage = (form: Form) => broadleaf(form, true, true)
export const grow = (form: Form, near: boolean) => form in FIRS ? conifer(form, near) : form === 'palm' ? palm(near) : broadleaf(form, near)

/** What casts the shadow of a tree that is not close: a solid of few sides, holed by the shader. */
export function shade(form: Form) {
  const b = new Builder(3); b.stick([V(0, -1), V(0, .2)], [1.1, .8], 3)
  if (form in FIRS || form === 'flame') b.solid(form === 'flame' ? [[0, .7], [.4, 1], [1, .05]] : [[0, .95], [.45, .6], [1, .03]], 6)
  else b.blob()
  return b.done()
}
/** The far picture of a tree: a square the shader turns to the camera. */
export function card() {
  const g = new InstancedBufferGeometry()
  g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3))
  g.setAttribute('normal', new BufferAttribute(new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1]), 3))
  g.setIndex([0, 1, 2, 0, 2, 3]); g.instanceCount = 0
  return g
}
