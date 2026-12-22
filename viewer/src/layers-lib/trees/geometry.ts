// Unit trees: height 1, crown radius 1, base at the origin. Crowns are cards cut out by the leaf atlas.
// aCrown: 0 wood, else foliage and how much light reaches it.
// aCard: xy = corner (-1..1), z = half size in radii of a card the shader turns to the camera (0 = stays put), w = atlas tile (-1 = solid).
import { BufferAttribute, IcosahedronGeometry, InstancedBufferGeometry, Vector3 } from 'three'
import { mergeVertices } from 'three/examples/jsm/utils/BufferGeometryUtils.js'

const rand = (i: number) => { const s = Math.sin(i * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s) }
const CENTRE = .64, HALF = .36 // broadleaf crown
const CORNERS = [[-1, -1], [1, -1], [1, 1], [-1, 1]]
const smooth = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }

function builder() {
  const pos: number[] = [], nor: number[] = [], crown: number[] = [], card: number[] = [], index: number[] = []
  const vert = (p: Vector3, n: Vector3, ao: number, u = 0, v = 0, size = 0, tile = -1) => {
    pos.push(p.x, p.y, p.z); nor.push(n.x, n.y, n.z); card.push(u, v, size, tile); return crown.push(ao) - 1
  }
  const quad = (a: number) => index.push(a, a + 1, a + 2, a, a + 2, a + 3)
  /** A tapering stick from a to b: the trunk, or a limb. */
  const stick = (sides: number, a: Vector3, b: Vector3, r: number, tip = .6) => {
    const base = crown.length
    for (let i = 0; i < sides; i++) {
      const t = i / sides * Math.PI * 2, n = new Vector3(Math.cos(t), 0, Math.sin(t))
      vert(n.clone().multiplyScalar(r).add(a), n, 0); vert(n.clone().multiplyScalar(r * tip).add(b), n, 0)
    }
    for (let i = 0; i < sides; i++) { const c = base + i * 2, d = base + (i + 1) % sides * 2; index.push(c, c + 1, d, d, c + 1, d + 1) }
  }
  /** A lumpy 20-triangle blob: only casts the shadow of a broadleaf crown. */
  const blob = (c: Vector3, rx: number, ry: number, jitter: number, seed: number) => {
    const ico = new IcosahedronGeometry(1, 0); ico.deleteAttribute('uv'); ico.deleteAttribute('normal')
    const g = mergeVertices(ico), p = g.getAttribute('position'), base = crown.length
    for (let i = 0; i < p.count; i++) {
      const d = new Vector3().fromBufferAttribute(p, i), k = 1 + jitter * (rand(seed * 31 + i) - .5) * 2
      vert(new Vector3(d.x * rx * k, d.y * ry * k, d.z * rx * k).add(c), d, 1)
    }
    for (const i of g.getIndex()!.array) index.push(base + i)
  }
  /** A spray of broadleaves at c; its light and darkness come from where it sits in the crown. */
  const spray = (c: Vector3, size: number, tile: number) => {
    const out = new Vector3(c.x, (c.y - CENTRE) / HALF, c.z), depth = out.length()
    const ao = (.7 + .4 * smooth(.15, .85, depth)) * (.86 + .18 * smooth(-.8, .7, out.y))
    const n = out.normalize().add(new Vector3(0, .45, 0)).normalize(), base = crown.length
    for (const [u, v] of CORNERS) vert(c, n, ao, u, v, size, tile)
    quad(base)
  }
  /** A drooping conifer bough from `root` to `tip`, `half` wide, one edge `roll` higher. */
  const bough = (root: Vector3, tip: Vector3, half: number, roll: number, ao: number) => {
    const out = new Vector3(tip.x - root.x, 0, tip.z - root.z).normalize(), side = new Vector3(-out.z, 0, out.x).multiplyScalar(half)
    side.y = roll
    const base = crown.length
    for (const [u, v] of CORNERS) {
      const p = (u < 0 ? root : tip).clone().addScaledVector(side, v)
      vert(p, out.clone().setY(.75).normalize(), ao * (u < 0 ? .72 : 1.08), u, v, 0, 2)
    }
    quad(base)
  }
  /** The solid dark heart of a conifer. */
  const cone = (apex: number, rim: number, r: number, sides: number) => {
    const top = vert(new Vector3(0, apex, 0), new Vector3(0, 1, 0), .7), base = crown.length
    for (let i = 0; i < sides; i++) {
      const a = i / sides * Math.PI * 2, c = Math.cos(a), s = Math.sin(a), k = r * (i % 2 ? .65 : 1)
      vert(new Vector3(c * k, rim, s * k), new Vector3(c, .65, s).normalize(), .5)
    }
    for (let i = 0; i < sides; i++) index.push(top, base + (i + 1) % sides, base + i)
  }
  const done = () => {
    const g = new InstancedBufferGeometry()
    g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3))
    g.setAttribute('normal', new BufferAttribute(new Float32Array(nor), 3))
    g.setAttribute('aCrown', new BufferAttribute(new Float32Array(crown), 1))
    g.setAttribute('aCard', new BufferAttribute(new Float32Array(card), 4))
    g.setIndex(index); g.instanceCount = 0
    return g
  }
  return { stick, blob, spray, bough, cone, done }
}
const V = (x: number, y: number, z: number) => new Vector3(x, y, z)

/** `n` sprays spread evenly in direction, at `k0`..`k1` of the way out. */
function crownOf(b: ReturnType<typeof builder>, n: number, k0: number, k1: number, size: number, seed: number) {
  for (let i = 0; i < n; i++) {
    const y = 1 - 2 * (i + .5) / n, q = Math.sqrt(1 - y * y), a = i * 2.39996 + seed, k = k0 + (k1 - k0) * rand(i + seed)
    b.spray(V(Math.cos(a) * q * k, CENTRE + y * HALF * k, Math.sin(a) * q * k), size * (.85 + .3 * rand(i + seed + 70)), [0, 1, 3][i % 3])
  }
}
export function broadleafNear() {
  const b = builder()
  b.stick(5, V(0, 0, 0), V(0, .6, 0), .085, .45)
  for (let i = 0; i < 3; i++) {
    const a = i * 2.1 + .4
    b.stick(3, V(0, .3 + .05 * i, 0), V(Math.cos(a) * .55, .6 + .06 * i, Math.sin(a) * .55), .045, .3)
  }
  crownOf(b, 42, .6, .86, .36, 3) // the shell first: it hides most of what follows
  crownOf(b, 12, .2, .48, .42, 17)
  return b.done()
}
export function broadleafMid() {
  const b = builder()
  b.stick(3, V(0, 0, 0), V(0, .45, 0), .1)
  crownOf(b, 13, .55, .75, .58, 3)
  crownOf(b, 2, .05, .2, .72, 17)
  return b.done()
}
function conifer(tiers: number, boughs: number, width: number, sides: number) {
  const b = builder()
  b.stick(sides, V(0, 0, 0), V(0, .7, 0), .11, .4)
  b.cone(.93, .14, .42, 8)
  for (let i = 0; i < tiers; i++) {
    const t = i / tiers, y = .11 + .8 * t, r = 1.14 * (1 - t * .84), n = Math.max(4, Math.round(boughs * (1 - t * .35)))
    for (let k = 0; k < n; k++) {
      const seed = i * 17 + k, a = (k + .35 * rand(seed)) / n * Math.PI * 2 + i * 1.7, long = r * (.85 + .3 * rand(seed + 5))
      b.bough(V(0, y + .14 * (1 - t * .5), 0), V(Math.cos(a) * long, y - .02 + .04 * rand(seed + 9), Math.sin(a) * long), long * width,
        (rand(seed + 3) < .5 ? -1 : 1) * .035 * (1 - t * .5), .72 + .36 * t)
    }
  }
  // the leading shoot: two crossed boughs pointing up
  for (const [x, z] of [[1, 0], [0, 1]]) {
    const base = V(0, .8, 0), tip = V(0, 1.02, 0)
    b.bough(base.clone().add(V(-x * .001, 0, -z * .001)), tip.clone().add(V(x * .001, 0, z * .001)), .2, 0, 1)
  }
  return b.done()
}
export const coniferNear = () => conifer(11, 7, .5, 5)
export const coniferMid = () => conifer(6, 5, .68, 3)

/** Shadow casters: simple solid shapes. */
export function broadleafShade() {
  const b = builder()
  b.stick(3, V(0, 0, 0), V(0, .4, 0), .1)
  b.blob(V(0, CENTRE, 0), .98, HALF * 1.02, .2, 5)
  return b.done()
}
export function coniferShade() {
  const b = builder()
  b.stick(3, V(0, 0, 0), V(0, .3, 0), .12)
  b.cone(.58, .12, 1, 8); b.cone(.8, .38, .74, 8); b.cone(1, .64, .46, 8)
  return b.done()
}
/** One triangle, turned to the camera in the shader. position.xy is the card coordinate. */
export function card() {
  const g = new InstancedBufferGeometry()
  g.setAttribute('position', new BufferAttribute(new Float32Array([-1.75, -1, 0, 1.75, -1, 0, 0, 2.03, 0]), 3))
  g.setAttribute('normal', new BufferAttribute(new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1]), 3))
  g.instanceCount = 0
  return g
}
