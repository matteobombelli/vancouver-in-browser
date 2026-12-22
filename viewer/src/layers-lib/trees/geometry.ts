// Unit trees: height 1, crown radius 1, base at the origin. aCrown: 0 trunk, 1 foliage.
import { BufferAttribute, IcosahedronGeometry, InstancedBufferGeometry, Vector3 } from 'three'
import { mergeVertices } from 'three/examples/jsm/utils/BufferGeometryUtils.js'

const rand = (i: number) => { const s = Math.sin(i * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s) }
const CENTRE = .64, HALF = .36 // broadleaf crown

function builder() {
  const pos: number[] = [], nor: number[] = [], crown: number[] = [], index: number[] = []
  const vert = (p: Vector3, n: Vector3, c: number) => { pos.push(p.x, p.y, p.z); nor.push(n.x, n.y, n.z); crown.push(c); return crown.length - 1 }
  const trunk = (sides: number, r: number, top: number) => {
    const base = crown.length
    for (let i = 0; i < sides; i++) {
      const a = i / sides * Math.PI * 2, n = new Vector3(Math.cos(a), 0, Math.sin(a))
      vert(new Vector3(n.x * r, 0, n.z * r), n, 0); vert(new Vector3(n.x * r * .6, top, n.z * r * .6), n, 0)
    }
    for (let i = 0; i < sides; i++) { const a = base + i * 2, b = base + (i + 1) % sides * 2; index.push(a, a + 1, b, b, a + 1, b + 1) }
  }
  // a lumpy 20-triangle blob; its normals lean outward from the whole crown's centre, not the blob's
  const lobe = (c: Vector3, rx: number, ry: number, jitter: number, seed: number) => {
    const ico = new IcosahedronGeometry(1, 0); ico.deleteAttribute('uv'); ico.deleteAttribute('normal')
    const g = mergeVertices(ico), p = g.getAttribute('position'), base = crown.length
    const turn = new Vector3(rand(seed) - .5, rand(seed + 1) - .5, rand(seed + 2) - .5).normalize()
    for (let i = 0; i < p.count; i++) {
      const d = new Vector3().fromBufferAttribute(p, i).applyAxisAngle(turn, rand(seed + 3) * 6), k = 1 + jitter * (rand(seed * 31 + i) - .5) * 2
      const v = new Vector3(d.x * rx * k, d.y * ry * k, d.z * rx * k).add(c)
      const out = new Vector3(v.x, (v.y - CENTRE) / HALF, v.z).normalize()
      vert(v, d.multiplyScalar(.45).addScaledVector(out, .75).normalize(), 1)
    }
    for (const i of g.getIndex()!.array) index.push(base + i)
  }
  // a skirt of boughs: an apex and a jagged, drooping rim
  const tier = (apex: number, rim: number, r: number, sides: number, spin: number, jag: number) => {
    const top = vert(new Vector3(0, apex, 0), new Vector3(0, 1, 0), 1), base = crown.length
    for (let i = 0; i < sides; i++) {
      const a = (i / sides) * Math.PI * 2 + spin, long = i % 2 ? 1 - jag : 1, k = r * long * (1 + jag * (rand(i + spin * 13) - .5))
      const n = new Vector3(Math.cos(a), .65, Math.sin(a)).normalize()
      vert(new Vector3(Math.cos(a) * k, rim + (i % 2 ? (apex - rim) * jag : 0), Math.sin(a) * k), n, 1)
    }
    for (let i = 0; i < sides; i++) index.push(top, base + (i + 1) % sides, base + i)
  }
  const done = () => {
    const g = new InstancedBufferGeometry()
    g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3))
    g.setAttribute('normal', new BufferAttribute(new Float32Array(nor), 3))
    g.setAttribute('aCrown', new BufferAttribute(new Float32Array(crown), 1))
    g.setIndex(index); g.instanceCount = 0
    return g
  }
  return { trunk, lobe, tier, done }
}

export function broadleafNear() {
  const b = builder(), N = 11
  b.trunk(5, .09, .5)
  b.lobe(new Vector3(0, CENTRE, 0), .66, HALF * .7, .12, 1)
  for (let i = 0; i < N; i++) {
    const y = 1 - 2 * (i + .5) / N, q = Math.sqrt(1 - y * y), a = i * 2.39996, k = .6 + .12 * rand(i + 40)
    b.lobe(new Vector3(Math.cos(a) * q * k, CENTRE + y * HALF * .66, Math.sin(a) * q * k), .38 + .12 * rand(i), HALF * (.32 + .12 * rand(i + 9)), .42, i + 2)
  }
  return b.done()
}
export function broadleafMid() {
  const b = builder()
  b.trunk(3, .1, .4)
  b.lobe(new Vector3(0, CENTRE, 0), .98, HALF * 1.02, .2, 5)
  return b.done()
}
export function coniferNear() {
  const b = builder(), N = 9
  b.trunk(5, .11, .55)
  for (let i = 0; i < N; i++) {
    const t = i / N, rim = .1 + .8 * t
    b.tier(i === N - 1 ? 1 : rim + .2, rim, 1.08 * (1 - t * .86), 16, i * 1.7, .34)
  }
  return b.done()
}
export function coniferMid() {
  const b = builder()
  b.trunk(3, .12, .3)
  b.tier(.58, .12, 1, 8, 0, .2); b.tier(.8, .38, .74, 8, .4, .2); b.tier(1, .64, .46, 8, .8, .2)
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
