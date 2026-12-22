// Real blades round the camera: 5 m patches of tufts (layers-lib/grass/field.ts) built a few at a time, and each time the view changes
// their nearest-first prefixes are copied into two instanced meshes. Nothing is drawn where there is no grass. In a wood: ferns, salal and logs (floor.ts).
import { DynamicDrawUsage, Frustum, InstancedBufferAttribute, Matrix4, Mesh, Sphere, Vector3, type PerspectiveCamera } from 'three'
import { quality } from '../core/quality'
import type { LayerFactory } from '../core/types'
import { ORIGIN } from '../core/types'
import { empty, grow, newPatch, nodes, prefix, PATCH, PLANTS, TUFTS, type Mask, type Patch } from '../layers-lib/grass/field'
import { D0, FALL, FAR, leafMaterial, P0, plantGeometry, range, tuftGeometry } from '../layers-lib/grass/material'
import { loadRoof, type Roof } from '../layers-lib/grass/roof'
import { floor } from '../layers-lib/grass/floor'
import { art } from '../layers-lib/trees/art'

const ROOF = { x: 569, z: -3598, slug: 'convention-centre-west' }
const BUDGET = 6000 // tuft slots built in one frame (about 2 ms)
const make: LayerFactory = async ctx => {
  const json = (url: string) => fetch(url).then(r => r.ok && r.headers.get('content-type')?.includes('json') ? r.json() : null)
  const have = new Set<string>(await json('/tiles/grass/index.json') ?? [])
  const worker = new Worker(new URL('../layers-lib/grass/mask.worker.ts', import.meta.url), { type: 'module' })
  const masks = new Map<string, Mask | null>(), meta = new Map<string, any>()
  worker.onmessage = ({ data }) => { const key = data.url.match(/(\d+_\d+)\.webp/)[1], m = meta.get(key), [e0, n0] = key.split('_').map(Number); masks.set(key, { levels: 5, ...m, e0, n0, data: data.out }); dirty = true }
  function want(x: number, z: number) {
    for (const [key, m] of masks) if (m && Math.hypot(m.e0 + 750 - ORIGIN.e - x, ORIGIN.n - m.n0 - 750 - z) > 2500) { masks.delete(key); meta.delete(key) } // 9 MB each
    for (const dx of [-FAR, FAR]) for (const dz of [-FAR, FAR]) {
      const key = `${Math.floor((x + dx + ORIGIN.e) / 1500) * 1500}_${Math.floor((ORIGIN.n - z - dz) / 1500) * 1500}`
      if (!have.has(key) || masks.has(key)) continue
      masks.set(key, null); json(`/tiles/grass/${key}.json`).then(m => { meta.set(key, m); worker.postMessage(new URL(`/tiles/grass/${key}.webp`, location.href).href) })
    }
  }
  let roof: Roof | null = null, roofAsked = false

  function draw(plants: boolean, capacity: number) {
    const geometry = plants ? plantGeometry() : tuftGeometry()
    const pos = new InstancedBufferAttribute(new Float32Array(capacity * 4), 4).setUsage(DynamicDrawUsage), col = new InstancedBufferAttribute(new Uint8Array(capacity * 4), 4, true).setUsage(DynamicDrawUsage)
    geometry.setAttribute('aPos', pos); geometry.setAttribute('aCol', col)
    const mesh = new Mesh(geometry, leafMaterial(plants)); mesh.name = 'grass'; mesh.frustumCulled = false; mesh.receiveShadow = true; mesh.visible = false
    ctx.scene.add(mesh)
    let n = 0
    return {
      mesh, pos, col, capacity,
      clear() { n = 0 },
      add(l: Patch['tufts'], count: number) { const c = Math.min(count, capacity - n); if (c <= 0) return; (pos.array as Float32Array).set(l.pos.subarray(0, c * 4), n * 4); (col.array as Uint8Array).set(l.col.subarray(0, c * 4), n * 4); n += c },
      send() { geometry.instanceCount = n; mesh.visible = n > 0; if (!n) return; for (const a of [pos, col]) { a.clearUpdateRanges(); a.addUpdateRange(0, n * 4); a.needsUpdate = true } },
    }
  }
  const tufts = draw(false, 24000), plants = draw(true, 3000)

  const woods = floor(ctx.scene, await art())
  const patches = new Map<string, Patch | null>() // null: nothing grows there
  const frustum = new Frustum(), matrix = new Matrix4(), last = new Matrix4(), ball = new Sphere(), at = new Vector3(1e9, 0, 0), scratch = new Float32Array(9)
  let dirty = true, pending = 1, check = 0, wait = 0

  function refill(p: Vector3) {
    tufts.clear(); plants.clear()
    let budget = BUDGET; pending = 0
    const seen: [number, Patch][] = [], R = Math.ceil(FAR / PATCH), cx = Math.floor(p.x / PATCH), cz = Math.floor(p.z / PATCH)
    const list: [number, number, number][] = []
    for (let dz = -R; dz <= R; dz++) for (let dx = -R; dx <= R; dx++) {
      const x = (cx + dx) * PATCH, z = (cz + dz) * PATCH, d = Math.hypot(Math.max(x - p.x, p.x - x - PATCH, 0), Math.max(z - p.z, p.z - z - PATCH, 0))
      if (d < FAR * range.value) list.push([d, cx + dx, cz + dz])
    }
    list.sort((a, b) => a[0] - b[0])
    for (const [flat, px, pz] of list) {
      const key = px + ',' + pz; let patch = patches.get(key)
      if (patch === undefined) {
        if (budget <= 0) { pending++; continue }
        const x = px * PATCH, z = pz * PATCH, onRoof = !!roof && x + PATCH > roof.box.min.x && x < roof.box.max.x && z + PATCH > roof.box.min.z && z < roof.box.max.z
        if (empty(px, pz, [...masks.values()], roof)) { budget -= 40; if (![...masks.values()].includes(null)) patches.set(key, null); continue }
        const h = nodes(ctx.groundAt, px, pz); if (!h) { pending++; continue }
        let top = 0, k = 0
        if (onRoof) for (let i = .5; i < PATCH; i++) for (let j = .5; j < PATCH; j++) { const t = roof!.at(x + i, z + j); if (t) top += t.y, k++ }
        patches.set(key, patch = newPatch(px, pz, h, onRoof, k ? top / k : h[4]))
      }
      if (!patch) continue
      const d = Math.hypot(flat, Math.max(Math.abs(p.y - patch.y) - (patch.roof ? 3 : 1.5), 0)) // slopes: never farther than its nearest tuft
      ball.center.set((px + .5) * PATCH, patch.y, (pz + .5) * PATCH); ball.radius = patch.roof ? 7 : 4.5
      // built a little ahead of need (3 m nearer than now), and kept whether in view or not
      for (const [isPlants, n, D] of [[false, TUFTS, D0], [true, PLANTS, P0]] as const) {
        const l = isPlants ? patch.plants : patch.tufts, to = Math.ceil(n * n * Math.min(1, (D / Math.max(d - 3, .1)) ** FALL))
        if (to <= l.built) continue
        if (budget <= 0) { pending++; continue }
        budget -= grow(patch, isPlants, to, [...masks.values()], roof)
      }
      if (frustum.intersectsSphere(ball)) seen.push([d, patch])
    }
    for (const [d, patch] of seen) { // nearest first, so what is behind is not shaded
      tufts.add(patch.tufts, prefix(patch.tufts, Math.min(1, (D0 / Math.max(d, .1)) ** FALL)))
      plants.add(patch.plants, prefix(patch.plants, Math.min(1, (P0 / Math.max(d, .1)) ** FALL)))
    }
    tufts.send(); plants.send()
    if (woods.fill(p, [...masks.values()], ctx.groundAt, (x, y, z, r) => { ball.center.set(x, y, z); ball.radius = r; return frustum.intersectsSphere(ball) })) pending++
    if (patches.size > 1500) for (const key of patches.keys()) { const [px, pz] = key.split(',').map(Number); if (Math.hypot((px + .5) * PATCH - p.x, (pz + .5) * PATCH - p.z) > 2 * FAR) patches.delete(key) }
  }

  return {
    name: 'grass',
    busy: () => pending > 0 || [...masks.values()].includes(null),
    update(dt, camera) {
      const p = camera.position
      if (!roofAsked && Math.hypot(p.x - ROOF.x, p.z - ROOF.z) < 300) {
        roofAsked = true; loadRoof(`/tiles/landmarks/${ROOF.slug}.glb`).then(r => { roof = r; patches.clear(); dirty = true }, e => console.error('grass roof failed', e))
      }
      // more than 60 m above what is below: none of it
      const ground = roof?.at(p.x, p.z)?.y ?? ctx.groundAt(p.x, p.z) ?? 0
      if (p.y - ground > 60) { tufts.mesh.visible = plants.mesh.visible = false; woods.hide(); dirty = true; pending = 0; return }
      want(p.x, p.z)
      // the terrain may arrive finer, or change: look at a few patches' heights again each frame
      if ((wait -= 1) <= 0 && patches.size) {
        wait = 2
        const keys = [...patches.keys()]
        for (let i = 0; i < 6; i++) {
          const key = keys[check++ % keys.length], patch = patches.get(key); if (!patch) continue
          const h = nodes(ctx.groundAt, patch.px, patch.pz, scratch)
          if (h && h.some((y, k) => Math.abs(y - patch.heights[k]) > .01)) { patches.delete(key); dirty = true }
        }
      }
      matrix.multiplyMatrices((camera as PerspectiveCamera).projectionMatrix, camera.matrixWorldInverse)
      if (range.value !== quality.range) { range.value = quality.range; dirty = true }
      if (!dirty && !pending && matrix.equals(last) && at.equals(p)) return
      dirty = false; last.copy(matrix); at.copy(p); frustum.setFromProjectionMatrix(matrix, camera.coordinateSystem, camera.reversedDepth)
      refill(p)
    },
  }
}
export default make
