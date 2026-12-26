import { CustomBlending, InstancedBufferAttribute, InstancedMesh, OneFactor, ZeroFactor, Matrix4, PlaneGeometry, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { offsets, parts, type Tile } from '../core/parts'
import { COVERS as FAR } from '../layers-lib/covers'
import { fittingMaterial, WHAT } from '../layers-lib/fittings'
// Manholes, drains, valve lids, junction boxes, vaults and asphalt patches from pipeline/covers/pack.py.
// Every piece is one flat quad; its whole look comes from the metres across (x) and along (y) it.
const CELL = 50, SPAN = Math.ceil(FAR / CELL), MOST = [800, 4000]   // patches, iron

const make: LayerFactory = async ctx => {
  interface Put { flat: number; m: ArrayLike<number>; info: number[]; size: number[] }
  const cells = new Map<string, { tile: string; puts: Put[] }>(), n = new Vector3(), ax = new Vector3(), az = new Vector3()
  let version = 0, off: Record<string, number> = {}, stride = 0, scale = 0, kinds: string[] = []

  function* add(tile: Tile, d: DataView) {
    const patch = kinds.indexOf('patch')
    for (let i = 0; i < d.byteLength / stride; i++) {
      const o = i * stride, at = (k: 'x' | 'y' | 'z') => scale * d.getInt32(o + off[k], true)
      const x = tile.x + at('x'), y = -10 + at('y'), z = tile.z + at('z'), kind = d.getUint8(o + off.kind)
      const turn = d.getUint16(o + off.heading, true) / 65536 * Math.PI * 2, w = d.getUint8(o + off.w) * .02, l = d.getUint8(o + off.l) * .02
      n.set(-d.getInt8(o + off.sx) / 200, 1, d.getInt8(o + off.sn) / 200)     // normal of the fitted plane (not yet unit: y = 1)
      az.set(-Math.sin(turn), 0, Math.cos(turn)); az.y = -az.dot(n)           // local z lies in the plane, along the long side
      n.normalize(); az.normalize(); ax.crossVectors(n, az)
      const m = new Matrix4().makeBasis(ax.multiplyScalar(w), n, az.multiplyScalar(l)).setPosition(x, y + (kind === patch ? .003 : .006), z).elements
      const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`   // a 50 m cell lies in one tile
      let cell = cells.get(key); if (!cell) cells.set(key, cell = { tile: tile.name, puts: [] })
      cell.puts.push({ flat: kind === patch ? 0 : 1, m, info: [kind, d.getUint8(o + off.type), d.getUint8(o + off.seed), 0], size: [w, l] })
      if (i % 300 === 299) { version++; yield }
    }
    version++
  }
  const stream = await parts('covers', FAR + 300, head => {
    off = offsets(head); stride = head.stride; scale = head.scale; kinds = head.units.kind
    return { add, drop: tile => { for (const [key, c] of cells) if (c.tile === tile.name) cells.delete(key); version++ } }
  })

  // two draw calls: patches under, iron over; fixed sizes, the farthest cells are left out when full
  const meshes = [0, 1].map(flat => {
    const most = MOST[flat], g = new PlaneGeometry(1, 1).rotateX(-Math.PI / 2)
    g.setAttribute('iRect', new InstancedBufferAttribute(new Float32Array(most * 4), 4))
    g.setAttribute('iNum', new InstancedBufferAttribute(new Float32Array(most * 2), 2))
    // streets draws at -1, -4: patches must beat the ground and the fill, iron must beat the patches
    const mat = fittingMaterial(WHAT.cover, FAR); Object.assign(mat, { polygonOffset: true, polygonOffsetFactor: -2 - flat, polygonOffsetUnits: -8 - 6 * flat,
      depthWrite: flat > 0,   // patches leave no depth, so the iron in them always shows, whatever their fitted planes do
      // keep the canvas's own alpha, or the page shines through the soft edges as a pale rim
      blending: CustomBlending, blendSrc: OneFactor, blendDst: ZeroFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneFactor })
    const m = new InstancedMesh(g, mat, most)
    m.name = flat ? 'covers' : 'patches'; m.count = 0; m.visible = false; m.frustumCulled = false; m.receiveShadow = true; m.renderOrder = flat + 1; ctx.scene.add(m)   // after the ground: patches, then iron
    return m
  })
  // cells of the window, nearest first
  const ring: [number, number][] = []
  for (let a = -SPAN; a <= SPAN; a++) for (let b = -SPAN; b <= SPAN; b++) ring.push([a, b])
  ring.sort((p, q) => p[0] * p[0] + p[1] * p[1] - q[0] * q[0] - q[1] * q[1])
  let last = ''
  return {
    name: 'covers',
    busy: stream.busy,
    update(_dt, camera) {
      stream.update(camera)
      const p = camera.position, ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), high = p.y > 250
      const key = high ? 'high' : `${ci},${cj},${version}`
      if (key === last) return          // refill only when the camera changes cell or a tile arrives
      last = key
      for (const m of meshes) m.count = 0
      if (!high) for (const [a, b] of ring) for (const put of cells.get(`${ci + a},${cj + b}`)?.puts ?? []) {
        const m = meshes[put.flat]
        if (m.count >= MOST[put.flat]) continue
        m.instanceMatrix.array.set(put.m, m.count * 16)
        m.geometry.getAttribute('iRect').array.set(put.info, m.count * 4); m.geometry.getAttribute('iNum').array.set(put.size, m.count * 2); m.count++
      }
      for (const m of meshes) {
        m.visible = m.count > 0
        for (const a of [m.instanceMatrix, m.geometry.getAttribute('iRect') as InstancedBufferAttribute, m.geometry.getAttribute('iNum') as InstancedBufferAttribute]) {
          a.clearUpdateRanges(); a.addUpdateRange(0, m.count * a.itemSize); a.needsUpdate = true
        }
      }
    },
  }
}
export default make
