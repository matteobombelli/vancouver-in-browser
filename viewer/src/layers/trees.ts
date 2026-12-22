// The city's trees in 8 draw calls at most. Each frame the camera moves, runs of ready-made records are copied into the
// instance buffers: near and middle shapes from 62 m squares, far cards from 250 m cells (a thinned prefix), and beyond
// about 2 km the clumps of the far file from 500 m cells. Tiles come and go with core/parts.ts.
import { DynamicDrawUsage, Frustum, InstancedBufferAttribute, InstancedBufferGeometry, Matrix4, Mesh, Sphere, Vector3, type PerspectiveCamera } from 'three'
import type { LayerFactory } from '../core/types'
import { parts, type Tile } from '../core/parts'
import { CELL, CLUMPS, RANKS, SUB, cellsOf, clumpsOf, type Cell, type Clumps } from '../layers-lib/trees/data'
import { leafAtlas } from '../layers-lib/trees/atlas'
import { broadleafMid, broadleafNear, broadleafShade, card, coniferMid, coniferNear, coniferShade } from '../layers-lib/trees/geometry'
import { BAND, CARD_END, CASTER, CLUMP_END, CLUMP_KEEP, CLUMP_THIN, FAR, KEEP, MID, NEAR, THIN, treeMaterial, type Uniforms } from '../layers-lib/trees/material'

const SHADOW = 500 // trees this close to the camera cast

const make: LayerFactory = async ctx => {
  const shared = { uLeaf: { value: leafAtlas() }, uEye: { value: new Vector3() }, uSunDir: { value: ctx.sun } }

  /** A buffer of trees and the mesh that draws one `geometry` per entry. */
  function draw(geometry: InstancedBufferGeometry, level: number, conifer: boolean, capacity: number, clump = false) {
    const data = new Float32Array(capacity * 4), attribute = new InstancedBufferAttribute(data, 4)
    attribute.setUsage(DynamicDrawUsage); geometry.setAttribute('aTree', attribute)
    const u: Uniforms = { ...shared }, caster = level === CASTER
    const mesh = new Mesh(geometry, treeMaterial(caster ? MID : level, conifer, u, clump))
    mesh.name = 'trees'; mesh.frustumCulled = false; mesh.receiveShadow = !caster
    let n = 0
    if (caster) {
      // seen only by the shadow pass: no instances for the camera
      mesh.customDepthMaterial = treeMaterial(CASTER, conifer, u); mesh.castShadow = true
      mesh.onBeforeShadow = () => { geometry.instanceCount = n }
      mesh.onAfterShadow = () => { geometry.instanceCount = 0 }
    }
    ctx.scene.add(mesh)
    return {
      get n() { return n },
      clear() { n = 0 },
      /** Copies the trees a..b of `from`; what does not fit is left out (cells come nearest first). */
      push(from: Float32Array, a: number, b: number) {
        const m = Math.min(b - a, capacity - n)
        if (m > 0) { data.set(from.subarray(a * 4, (a + m) * 4), n * 4); n += m }
      },
      send() {
        attribute.clearUpdateRanges(); attribute.addUpdateRange(0, n * 4); attribute.needsUpdate = n > 0
        if (!caster) { geometry.instanceCount = n; mesh.visible = n > 0 }
      },
    }
  }
  const kinds = [false, true]
  const near = [broadleafNear(), coniferNear()].map((g, k) => draw(g, NEAR, kinds[k], 12000))
  const mid = [broadleafMid(), coniferMid()].map((g, k) => draw(g, MID, kinds[k], 30000))
  const shade = [broadleafShade(), coniferShade()].map((g, k) => draw(g, CASTER, kinds[k], 20000))
  const far = draw(card(), FAR, false, 120000), clump = draw(card(), FAR, false, 200000, true)

  const cells = new Map<string, Cell>(), clumps = new Map<string, Clumps>()
  const inTile = (t: Tile, c: { x: number; z: number }) => c.x >= t.x && c.x < t.x + 1500 && c.z >= t.z && c.z < t.z + 1500
  const forget = (map: Map<string, { x: number; z: number }>, t: Tile) => { for (const [k, c] of map) if (inTile(t, c)) map.delete(k) }
  const trees = await parts('trees', CARD_END[1] + 300, head => ({ add: (t, d) => cellsOf(head, t, d, cells), drop: t => forget(cells, t) }))
  const distant = await parts('trees_far', CLUMP_END[1] + 300, head => ({ add: (t, d) => clumpsOf(head, t, d, clumps), drop: t => forget(clumps, t) }))

  const frustum = new Frustum(), matrix = new Matrix4(), last = new Matrix4(), ball = new Sphere(), cast = new Vector3(1e9, 0, 0)
  const sub = CELL / SUB
  const visible = (x: number, y: number, z: number, r: number) => {
    ball.center.set(x, y, z); ball.radius = r
    for (let i = 0; i < 4; i++) if (frustum.planes[i].distanceToPoint(ball.center) < -r) return false // sides only
    return true
  }
  const distance = (c: { x: number; z: number; lo: number; hi: number }, size: number, p: Vector3) =>
    Math.hypot(Math.max(c.x - p.x, p.x - c.x - size, 0), Math.max(c.lo - p.y, p.y - c.hi, 0), Math.max(c.z - p.z, p.z - c.z - size, 0))
  const farthest = (c: { x: number; z: number; lo: number; hi: number }, size: number, p: Vector3) =>
    Math.hypot(Math.abs(c.x + size / 2 - p.x) + size / 2, Math.max(Math.abs(p.y - c.lo), Math.abs(p.y - c.hi)), Math.abs(c.z + size / 2 - p.z) + size / 2)
  /** The cells within `reach` of p, nearest first. */
  const within = <T extends { x: number; z: number; lo: number; hi: number }>(map: Map<string, T>, size: number, p: Vector3, reach: number) => {
    const list: [number, T][] = []
    for (const c of map.values()) { const d = distance(c, size, p); if (d < reach) list.push([d, c]) }
    return list.sort((a, b) => a[0] - b[0])
  }
  /** Calls f(square number, its centre) for every occupied 62 m square of a cell. */
  function squares(c: Cell, f: (s: number, x: number, z: number) => void) {
    for (let s = 0; s < SUB * SUB; s++) if (c.start[s * 2 + 2] > c.start[s * 2]) f(s, c.x + (s % SUB + .5) * sub, c.z + ((s / SUB | 0) + .5) * sub)
  }

  function select(p: Vector3) {
    for (const d of [...near, ...mid, far, clump]) d.clear()
    const reach = sub * .71
    for (const [d, c] of within(cells, CELL, p, CARD_END[1])) {
      const x = c.x + CELL / 2, z = c.z + CELL / 2, y = (c.lo + c.hi) / 2, half = (c.hi - c.lo) / 2
      if (!visible(x, y, z, Math.hypot(CELL * .71, half) + 15)) continue
      if (farthest(c, CELL, p) > BAND[1][0]) {
        // the prefix by rank that the cell's nearest tree could need
        const keep = Math.max(KEEP, Math.min(1, (THIN / d) ** 1.5))
        far.push(c.far, 0, c.upto[Math.ceil(keep * RANKS)])
      }
      if (d > BAND[1][1]) continue
      squares(c, (s, sx, sz) => {
        if (!visible(sx, y, sz, reach + half + 12)) return
        const flat = Math.hypot(sx - p.x, sz - p.z), closest = Math.hypot(Math.max(flat - reach, 0), Math.max(c.lo - p.y, p.y - c.hi, 0))
        const furthest = Math.hypot(flat + reach, Math.max(Math.abs(p.y - c.lo), Math.abs(p.y - c.hi)))
        for (let k = 0; k < 2; k++) {
          const a = c.start[s * 2 + k], b = c.start[s * 2 + k + 1]
          if (closest < BAND[0][1]) near[k].push(c.near, a, b)
          if (furthest > BAND[0][0] && closest < BAND[1][1]) mid[k].push(c.near, a, b)
        }
      })
    }
    for (const [d, c] of within(clumps, CLUMPS, p, CLUMP_END[1])) {
      if (farthest(c, CLUMPS, p) < CARD_END[0] || !visible(c.x + CLUMPS / 2, (c.lo + c.hi) / 2, c.z + CLUMPS / 2, CLUMPS * .75)) continue
      clump.push(c.data, 0, c.upto[Math.ceil(Math.max(CLUMP_KEEP, Math.min(1, (CLUMP_THIN / Math.max(d, 1)) ** 1.5)) * RANKS)])
    }
    for (const d of [...near, ...mid, far, clump]) d.send()
  }
  function casters(p: Vector3) {
    for (const d of shade) d.clear()
    for (const [, c] of within(cells, CELL, p, SHADOW)) squares(c, (s, sx, sz) => {
      if (Math.hypot(sx - p.x, sz - p.z) < SHADOW) for (let k = 0; k < 2; k++) shade[k].push(c.near, c.start[s * 2 + k], c.start[s * 2 + k + 1])
    })
    for (const d of shade) d.send()
    ctx.renderer.shadowMap.needsUpdate = true
  }

  return {
    name: 'trees',
    busy: () => trees.busy() || distant.busy(),
    update(_dt, camera) {
      const p = camera.position, more = trees.update(camera), farther = distant.update(camera)
      matrix.multiplyMatrices((camera as PerspectiveCamera).projectionMatrix, camera.matrixWorldInverse)
      if (!more && !farther && matrix.equals(last)) return
      last.copy(matrix); frustum.setFromProjectionMatrix(matrix, camera.coordinateSystem, camera.reversedDepth)
      shared.uEye.value.copy(p)
      select(p)
      if (more || p.distanceTo(cast) > 40) { cast.copy(p); casters(p) }
    },
  }
}
export default make
