// The city's trees. Each frame the camera moves, the trees within 165 m are sorted by shape into full and simple models, tree by tree; beyond that ready-made
// records are copied into one buffer of cards from 250 m cells (a thinned prefix), and past 2 km groves of the far file from 500 m cells.
// Full models turn into simple ones spray by spray, those into cards by dots, so nothing jumps. Shapes: layers-lib/trees/geometry.ts, kinds: species.ts.
import { DoubleSide, DynamicDrawUsage, Frustum, InstancedBufferAttribute, Matrix4, Mesh, MeshBasicMaterial, Sphere, Vector3, type InstancedBufferGeometry, type PerspectiveCamera } from 'three'
import { day } from '../core/day'
import { parts, type Tile } from '../core/parts'
import type { LayerFactory } from '../core/types'
import { art } from '../layers-lib/trees/art'
import { photograph } from '../layers-lib/trees/bake'
import { CELL, GROVES, RANKS, SUB, UNIT, cellsOf, groves, type Cell, type Grove } from '../layers-lib/trees/data'
import { card, grow, shade } from '../layers-lib/trees/geometry'
import { BAND, CARD_END, CASTER, CLUMP_END, CLUMP_KEEP, CLUMP_THIN, FAR, KEEP, MID, NEAR, SOLID, THIN, treeMaterial, type Uniforms } from '../layers-lib/trees/material'
import { FORMS, FORM_OF, kindTexture } from '../layers-lib/trees/species'

const LEAFY = 90, SHADOW = 500 // metres: shadows with leaves in them, shadows at all

const make: LayerFactory = async ctx => {
  const leaf = await art()
  const u: Uniforms = { uLeaf: { value: leaf }, uKinds: { value: kindTexture() }, uShots: { value: null }, uEye: { value: new Vector3() }, uSunDir: { value: ctx.sun } }
  ctx.canvas.style.background = '#000' // leaf edges leave the canvas a little see-through
  const unseen = new MeshBasicMaterial({ side: DoubleSide, shadowSide: DoubleSide })

  /** A growing buffer of trees and the mesh that draws one `geometry` for each. */
  function draw(geometry: InstancedBufferGeometry, level: number, capacity: number, clump = false) {
    let data = new Int32Array(capacity * 4), attribute!: InstancedBufferAttribute, n = 0
    const caster = level === CASTER || level === SOLID, material = treeMaterial(level, u, clump), mesh = new Mesh(geometry, caster ? unseen : material)
    const attach = () => { attribute = new InstancedBufferAttribute(data, 4); attribute.setUsage(DynamicDrawUsage); geometry.setAttribute('aTree', attribute) }
    const room = (more: number) => { if (n + more <= data.length / 4) return; const was = data; data = new Int32Array(Math.max(was.length * 2, (n + more) * 4)); data.set(was.subarray(0, n * 4)); geometry.dispose(); attach() }
    attach(); mesh.name = 'trees'; mesh.frustumCulled = false; mesh.receiveShadow = !caster; mesh.visible = false
    if (caster) { // seen only by the shadow pass: no instances for the camera
      mesh.customDepthMaterial = material; mesh.castShadow = true
      mesh.onBeforeShadow = () => { geometry.instanceCount = n }; mesh.onAfterShadow = () => { geometry.instanceCount = 0 }
    }
    ctx.scene.add(mesh)
    return {
      clear() { n = 0 },
      /** Copies the trees a..b of `from`. */
      push(from: Int32Array, a: number, b: number) { if (b <= a) return; room(b - a); data.set(from.subarray(a * 4, b * 4), n * 4); n += b - a },
      one(from: Int32Array, i: number) { room(1); const o = n++ * 4; i *= 4; data[o] = from[i]; data[o + 1] = from[i + 1]; data[o + 2] = from[i + 2]; data[o + 3] = from[i + 3] },
      send() {
        mesh.visible = n > 0; if (!caster) geometry.instanceCount = n
        if (n) { attribute.clearUpdateRanges(); attribute.addUpdateRange(0, n * 4); attribute.needsUpdate = true }
      },
    }
  }
  const shapes = FORMS.slice(0, -2), fine = new Map(shapes.map(s => [s, grow(s, true)])), plain = shapes.map(s => grow(s, false))
  u.uShots.value = photograph(ctx.renderer, fine, u)
  const near = shapes.map(s => draw(fine.get(s)!, NEAR, 64)), mid = plain.map(g => draw(g, MID, 256))
  const cast = plain.map(g => { const own = g.clone() as InstancedBufferGeometry; own.deleteAttribute('aTree'); return draw(own, CASTER, 256) }), solid = shapes.map(s => draw(shade(s), SOLID, 512))
  const far = draw(card(), FAR, 40000), clump = draw(card(), FAR, 30000, true), seen = [...near, ...mid, far, clump], casts = [...cast, ...solid]

  const cells = new Map<string, Cell>(), clumps = new Map<string, Grove>()
  const inTile = (t: Tile, c: { x: number; z: number }) => c.x >= t.x && c.x < t.x + 1500 && c.z >= t.z && c.z < t.z + 1500
  const trees = await parts('trees', CARD_END[1] + 200, head => ({ add: (t, d) => cellsOf(head, t, d, cells), drop: t => { for (const [k, c] of cells) if (inTile(t, c)) cells.delete(k) } }))
  const distant = await groves(CLUMP_END[1], clumps)

  const frustum = new Frustum(), matrix = new Matrix4(), last = new Matrix4(), ball = new Sphere(), stood = new Vector3(1e9, 0, 0), sub = CELL / SUB
  const visible = (x: number, y: number, z: number, r: number) => {
    ball.center.set(x, y, z)
    for (let i = 0; i < 4; i++) if (frustum.planes[i].distanceToPoint(ball.center) < -r) return false // sides only
    return true
  }
  interface Box { x: number; z: number; lo: number; hi: number }
  const distance = (c: Box, size: number, p: Vector3) => Math.hypot(Math.max(c.x - p.x, p.x - c.x - size, 0), Math.max(c.lo - p.y, p.y - c.hi, 0), Math.max(c.z - p.z, p.z - c.z - size, 0))
  const farthest = (c: Box, size: number, p: Vector3) => Math.hypot(Math.abs(c.x + size / 2 - p.x) + size / 2, Math.max(Math.abs(p.y - c.lo), Math.abs(p.y - c.hi)), Math.abs(c.z + size / 2 - p.z) + size / 2)
  /** Calls f(record number, distance from the eye to its foot) for the trees of a cell within `reach`. */
  function each(c: Cell, p: Vector3, reach: number, f: (i: number, d: number) => void) {
    for (let s = 0; s < SUB * SUB; s++) {
      const x = c.x + s % SUB * sub, z = c.z + (s / SUB | 0) * sub; if (Math.hypot(Math.max(x - p.x, p.x - x - sub, 0), Math.max(z - p.z, p.z - z - sub, 0)) > reach) continue
      for (let i = c.start[s]; i < c.start[s + 1]; i++) { const d = Math.hypot(c.near[i * 4] * UNIT - p.x, (c.near[i * 4 + 2] >>> 16) * UNIT - 10 - p.y, c.near[i * 4 + 1] * UNIT - p.z); if (d < reach) f(i, d) }
    }
  }

  function select(p: Vector3) {
    for (const d of seen) d.clear()
    for (const c of cells.values()) {
      const d = distance(c, CELL, p); if (d > CARD_END[1] || !visible(c.x + CELL / 2, (c.lo + c.hi) / 2, c.z + CELL / 2, Math.hypot(CELL * .71, (c.hi - c.lo) / 2) + 12)) continue
      // the prefix by rank that the cell's nearest tree could need
      if (farthest(c, CELL, p) > BAND[1][0]) far.push(c.far, 0, c.upto[Math.ceil(Math.max(KEEP, Math.min(1, (THIN / d) ** 1.5)) * RANKS)])
      if (d < BAND[1][1]) each(c, p, BAND[1][1], (i, d) => {
        const a = c.near, q = a[i * 4 + 2], h = (q >> 8 & 255) * .5, r = (q & 255) * .1
        if (!visible(a[i * 4] * UNIT, (q >>> 16) * UNIT - 10 + h / 2, a[i * 4 + 1] * UNIT, Math.hypot(h / 2, r * 1.3))) return
        const form = FORM_OF[a[i * 4 + 3] >>> 24]
        if (d < BAND[0][1]) near[form].one(a, i)
        if (d > BAND[0][0]) mid[form].one(a, i)
      })
    }
    for (const c of clumps.values()) {
      const d = distance(c, GROVES, p); if (d > CLUMP_END[1] || farthest(c, GROVES, p) < CARD_END[0] || !visible(c.x + GROVES / 2, (c.lo + c.hi) / 2, c.z + GROVES / 2, GROVES * .75)) continue
      clump.push(c.data, 0, c.upto[Math.ceil(Math.max(CLUMP_KEEP, Math.min(1, (CLUMP_THIN / Math.max(d, 1)) ** 1.5)) * RANKS)])
    }
    for (const d of seen) d.send()
  }
  function shadows(p: Vector3) {
    for (const d of casts) d.clear()
    for (const c of cells.values()) if (distance(c, CELL, p) < SHADOW) each(c, p, SHADOW, (i, d) => { const form = FORM_OF[c.near[i * 4 + 3] >>> 24]; (d < LEAFY ? cast : solid)[form].one(c.near, i) })
    for (const d of casts) d.send()
    day.shadows++
  }

  return {
    name: 'trees',
    busy: () => trees.busy() || distant.busy(),
    update(_dt, camera) {
      const p = camera.position, more = trees.update(camera), farther = distant.update(p)
      matrix.multiplyMatrices((camera as PerspectiveCamera).projectionMatrix, camera.matrixWorldInverse)
      if (!more && !farther && matrix.equals(last)) return
      last.copy(matrix); frustum.setFromProjectionMatrix(matrix, camera.coordinateSystem, camera.reversedDepth); u.uEye.value.copy(p)
      select(p)
      if (more || p.distanceTo(stood) > 25) { stood.copy(p); shadows(p) }
    },
  }
}
export default make
