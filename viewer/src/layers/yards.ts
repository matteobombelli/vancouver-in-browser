// Fences, hedges, front walks, flower beds and what else stands round a house, from pipeline/yards/pack.py. Records become instances cell by cell when the
// camera comes near (layers-lib/yards/data.ts); when the view changes, what reaches the camera from the visible cells is copied into the buffers of six meshes.
import { DynamicDrawUsage, Frustum, InstancedBufferAttribute, Matrix4, Mesh, Sphere, Vector3, type PerspectiveCamera } from 'three'
import type { LayerFactory } from '../core/types'
import { day } from '../core/day'
import { offsets, parts } from '../core/parts'
import { CELL, PARTS, REACH, SIZE, reader, type Cell, type List, type Part } from '../layers-lib/yards/data'
import { empty, leaves } from '../layers-lib/yards/leaves'
import { NEAR, material, shade, shapes, type Shared } from '../layers-lib/yards/material'

const CAST = 110 // metres round the camera where hedges, fences and sheds cast shadows
const make: LayerFactory = async ctx => {
  const u: Shared = { uSpray: { value: empty.sprays() }, uWall: { value: empty.wall() }, uYardPx: { value: .001 }, uYardEye: { value: new Vector3() } }, cells = new Map<string, Cell>(); let version = 0, read!: ReturnType<typeof reader>
  let pictures: 'none' | 'coming' | 'here' = 'none'
  const fetchLeaves = () => { pictures = 'coming'; leaves().then(p => { u.uSpray.value = p.sprays; u.uWall.value = p.wall }, e => console.error('yards', e)).finally(() => { pictures = 'here'; version++ }) }
  /** One mesh and its buffers. `caster`: seen by the shadow pass alone. */
  function draw(part: Part, most: number, few = false, caster = false) {
    const g = shapes[part](most, few), w = SIZE[part], at = Array.from({ length: w / 4 }, (_, i) => g.getAttribute('a' + i) as InstancedBufferAttribute); for (const a of at) a.setUsage(DynamicDrawUsage)
    const mesh = new Mesh(g, material(part, u)); mesh.name = 'yards ' + part; mesh.frustumCulled = false; mesh.receiveShadow = !caster; let n = 0
    if (caster) { mesh.customDepthMaterial = shade(part, u); mesh.castShadow = true; mesh.onBeforeShadow = () => { g.instanceCount = n }; mesh.onAfterShadow = () => { g.instanceCount = 0 } }
    ctx.scene.add(mesh)
    return {
      clear() { n = 0 },
      push(l: List, k: number) {
        const m = Math.min(k, most - n)
        for (let j = 0; j < at.length; j++) { const b = at[j].array; for (let i = 0, o = j * 4, p = n * 4; i < m; i++, o += w, p += 4) { b[p] = l.data[o]; b[p + 1] = l.data[o + 1]; b[p + 2] = l.data[o + 2]; b[p + 3] = l.data[o + 3] } }
        if (m > 0) n += m
      },
      send() { for (const a of at) { a.clearUpdateRanges(); a.addUpdateRange(0, n * 4); a.needsUpdate = n > 0 } if (!caster) { g.instanceCount = n; mesh.visible = n > 0 } },
    }
  }
  const mesh = { panel: draw('panel', 9000), block: draw('block', 9000), round: draw('round', 1500), lump: draw('lump', 7000), leaf: draw('leaf', 2600), few: draw('leaf', 9000, true) }
  const cast = { panel: draw('panel', 4000, false, true), lump: draw('lump', 4000, false, true), block: draw('block', 2500, false, true) }
  const stream = await parts('yards', REACH + 300, head => {
    const at = offsets(head); read = reader(head, at)
    return {
      *add(tile, d) {
        const spot = (o: number) => { const [x, z] = read.place(tile, d, o); return [Math.floor(x / CELL), Math.floor(z / CELL)] }
        if (d.byteLength && pictures === 'none') fetchLeaves()
        const n = tile.own.n * head.stride, cell = (x: number, z: number) => { const key = `${x},${z}`; let c = cells.get(key); if (!c) cells.set(key, c = { x: x * CELL, z: z * CELL, lo: 1e9, hi: -1e9, tile, raw: [] }); c.lists = undefined; return c }
        /** records of one cell lie together: hands each run of them to `take` */
        function* runs(o: number, end: number, stride: number, spot: (o: number) => number[], height: number, take: (c: Cell, d: DataView) => void) {
          for (let from = o, i = 0; from < end; from = o) {
            const [cx, cz] = spot(from), c = cell(cx, cz)
            for (; o < end; o += stride) { const [x, z] = spot(o); if (x !== cx || z !== cz) break; const y = d.getUint16(o + height, true) / 100 - 10; c.lo = Math.min(c.lo, y); c.hi = Math.max(c.hi, y + 2.5); if (++i % 1500 === 0) yield }
            take(c, new DataView(d.buffer, d.byteOffset + from, o - from))
          }
        }
        yield* runs(0, n, head.stride, spot, at.y, (c, v) => c.raw.push(v))
        yield* runs(n, d.byteLength, head.shrub, o => [Math.floor((tile.x - head.pad + d.getUint16(o, true) * head.xz) / CELL), Math.floor((tile.z - head.pad + d.getUint16(o + 2, true) * head.xz) / CELL)], 4, (c, v) => { c.bushes = v })
        version++
      },
      drop(tile) { for (const [k, c] of cells) if (c.tile === tile) cells.delete(k); version++ },
    }
  })
  /** How many of a list are still seen from d metres. */
  const upto = (l: List, d: number) => { let a = 0, b = l.n; while (a < b) { const m = a + b >> 1; if (l.reach[m] > d) a = m + 1; else b = m } return a }
  const away = (c: Cell, p: Vector3) => Math.hypot(Math.max(c.x - p.x, p.x - c.x - CELL, 0), Math.max(c.lo - p.y, p.y - c.hi, 0), Math.max(c.z - p.z, p.z - c.z - CELL, 0))
  const frustum = new Frustum(), matrix = new Matrix4(), last = new Matrix4(), ball = new Sphere(), span = Math.ceil(REACH / CELL), from = new Vector3(1e9, 0, 0); let known = -1, waiting = 0, stale = false
  const visible = (c: Cell) => { ball.center.set(c.x + CELL / 2, (c.lo + c.hi) / 2, c.z + CELL / 2); ball.radius = CELL * .71 + 3 + (c.hi - c.lo) / 2; for (let i = 0; i < 4; i++) if (frustum.planes[i].distanceToPoint(ball.center) < -ball.radius) return false; return true }
  return {
    name: 'yards', busy: () => stream.busy() || waiting > 0 || pictures === 'coming',
    update(_dt, camera) {
      stream.update(camera); const p = camera.position, cam = camera as PerspectiveCamera; matrix.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)
      if (known === version && !waiting && matrix.equals(last)) return
      last.copy(matrix); known = version; u.uYardEye.value.copy(p); u.uYardPx.value = 2 / (cam.projectionMatrix.elements[5] * ctx.renderer.domElement.height); frustum.setFromProjectionMatrix(matrix, camera.coordinateSystem, camera.reversedDepth)
      const near: [number, Cell][] = [], ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), t0 = performance.now(); waiting = 0
      for (let i = -span; i <= span; i++) for (let j = -span; j <= span; j++) { const c = cells.get(`${ci + i},${cj + j}`), d = c ? away(c, p) : REACH; if (d < REACH) near.push([d, c!]) }
      near.sort((a, b) => a[0] - b[0]); for (const m of Object.values(mesh)) m.clear()
      for (const [d, c] of near) {
        if (!c.lists) { if (performance.now() - t0 > 2) { waiting++; continue } read.open(c); stale = true }
        if (visible(c)) for (const k of PARTS) (k === 'leaf' && d > NEAR ? mesh.few : mesh[k]).push(c.lists![k], upto(c.lists![k], d))
      }
      for (const m of Object.values(mesh)) m.send()
      if (stale && !waiting || from.distanceTo(p) > 20) {
        from.copy(p); stale = false; for (const m of Object.values(cast)) m.clear()
        for (const [d, c] of near) if (c.lists && d < CAST) { cast.panel.push(c.lists.panel, c.lists.panel.n); cast.lump.push(c.lists.lump, upto(c.lists.lump, 120)); cast.block.push(c.lists.block, upto(c.lists.block, 185)) }
        for (const m of Object.values(cast)) m.send(); day.shadows++
      }
    },
  }
}
export default make
