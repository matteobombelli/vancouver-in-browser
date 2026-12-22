// About 700,000 trees in 9 draw calls at most. Trees live in a texture; each frame only writes which ones to draw:
// tree numbers for the near and middle shapes (from 62 m squares), 32-tree block numbers for the far cards (from 250 m cells).
import { DataTexture, Frustum, InstancedBufferGeometry, Matrix4, Mesh, RedIntegerFormat, RGBAIntegerFormat, Sphere, UnsignedIntType, UnsignedShortType, Vector3, type PerspectiveCamera } from 'three'
import type { LayerFactory } from '../core/types'
import { BLOCK, CELL, SUB, TEX, type Header, type Trees } from '../layers-lib/trees/data'
import { leafAtlas } from '../layers-lib/trees/atlas'
import { broadleafMid, broadleafNear, broadleafShade, card, coniferMid, coniferNear, coniferShade } from '../layers-lib/trees/geometry'
import { BAND, CASTER, FAR, KEEP, MID, NEAR, THIN, treeMaterial, type Uniforms } from '../layers-lib/trees/material'

const SHADOW = 800 // trees this close to the camera cast
const make: LayerFactory = async ctx => {
  const header: Header & { file: string } = await (await fetch('/tiles/trees/trees.json')).json()
  // sorting 700,000 trees into cells takes over 50 ms: do it off the main thread
  const worker = new Worker(new URL('../layers-lib/trees/worker.ts', import.meta.url), { type: 'module' })
  const T = await new Promise<Trees>((done, fail) => { worker.onmessage = e => done(e.data); worker.onerror = fail; worker.postMessage(header) })
  worker.terminate()

  const treeTex = new DataTexture(T.texels, TEX, T.rows, RGBAIntegerFormat, UnsignedShortType)
  treeTex.internalFormat = 'RGBA16UI'; treeTex.needsUpdate = true
  const shared = { uTree: { value: treeTex }, uLeaf: { value: leafAtlas() }, uEye: { value: new Vector3() }, uOrigin: { value: new Vector3(...T.origin) }, uScale: { value: T.scale }, uSunDir: { value: ctx.sun } }

  /** A list of numbers the GPU reads by instance, and the mesh that draws one `geometry` per entry (`per` for blocks). */
  function draw(geometry: InstancedBufferGeometry, level: number, conifer: boolean, capacity: number, per = 1) {
    const data = new Uint32Array(Math.ceil(capacity / 256 + 1) * 256), tex = new DataTexture(data, 256, data.length / 256, RedIntegerFormat, UnsignedIntType)
    tex.internalFormat = 'R32UI'
    const u: Uniforms = { ...shared, uList: { value: tex } }, caster = level === CASTER
    const mesh = new Mesh(geometry, treeMaterial(caster ? MID : level, conifer, u))
    mesh.name = 'trees'; mesh.frustumCulled = false; mesh.receiveShadow = !caster
    let n = 0
    if (caster) {
      // seen only by the shadow pass: no instances for the camera
      mesh.customDepthMaterial = treeMaterial(CASTER, conifer, u); mesh.castShadow = true
      mesh.onBeforeShadow = () => { geometry.instanceCount = n * per }
      mesh.onAfterShadow = () => { geometry.instanceCount = 0 }
    }
    ctx.scene.add(mesh)
    return {
      data, get n() { return n },
      clear() { n = 0 },
      push(v: number) { if (n < data.length) data[n++] = v },
      send() { tex.needsUpdate = true; if (!caster) { geometry.instanceCount = n * per; mesh.visible = n > 0 } },
    }
  }
  const kinds = [false, true]
  const near = [broadleafNear(), coniferNear()].map((g, k) => draw(g, NEAR, kinds[k], Math.min(header.count, 16000)))
  const mid = [broadleafMid(), coniferMid()].map((g, k) => draw(g, MID, kinds[k], Math.min(header.count, 65000)))
  const shade = [broadleafShade(), coniferShade()].map((g, k) => draw(g, CASTER, kinds[k], Math.min(header.count, 40000)))
  const far = draw(card(), FAR, false, T.blocks, BLOCK)

  const frustum = new Frustum(), matrix = new Matrix4(), last = new Matrix4(), ball = new Sphere(), cast = new Vector3(1e9, 0, 0)
  const R = SUB * SUB * 2, sub = CELL / SUB
  const visible = (x: number, y: number, z: number, r: number) => {
    ball.center.set(x, y, z); ball.radius = r
    for (let i = 0; i < 4; i++) if (frustum.planes[i].distanceToPoint(ball.center) < -r) return false // sides only
    return true
  }
  /** Calls f(range, distance to the square's centre) for every 62 m square of cell j. */
  function squares(j: number, f: (range: number, x: number, z: number) => void) {
    const x0 = T.origin[0] + T.ix[j] * CELL, z0 = T.origin[2] + T.iz[j] * CELL
    for (let s = 0; s < SUB * SUB; s++) {
      const range = j * R + s * 2
      if (T.start[range + 2] > T.start[range]) f(range, x0 + (s % SUB + .5) * sub, z0 + ((s / SUB | 0) + .5) * sub)
    }
  }
  const append = (to: ReturnType<typeof draw>, range: number) => { for (let i = T.start[range], end = T.start[range + 1]; i < end; i++) to.push(T.order[i]) }
  const cellDistance = (j: number, p: Vector3) => {
    const x = T.origin[0] + T.ix[j] * CELL, z = T.origin[2] + T.iz[j] * CELL, y = Math.max(T.lo[j] - p.y, p.y - T.hi[j], 0)
    return Math.hypot(Math.max(x - p.x, p.x - x - CELL, 0), y, Math.max(z - p.z, p.z - z - CELL, 0))
  }

  function select(p: Vector3) {
    for (const d of [...near, ...mid, far]) d.clear()
    const reach = sub * .71
    for (let j = 0; j < T.cells; j++) {
      const x = T.origin[0] + (T.ix[j] + .5) * CELL, z = T.origin[2] + (T.iz[j] + .5) * CELL, lo = T.lo[j], hi = T.hi[j], y = (lo + hi) / 2
      if (!visible(x, y, z, Math.hypot(CELL * .71, (hi - lo) / 2) + 15)) continue
      const d = cellDistance(j, p), farthest = Math.hypot(Math.abs(x - p.x) + CELL / 2, Math.max(Math.abs(p.y - lo), Math.abs(p.y - hi)), Math.abs(z - p.z) + CELL / 2)
      if (farthest > BAND[1][0]) {
        // the cell's trees are in thinning order: draw the prefix its nearest tree could need, plus some slack
        const all = T.size[j], want = all * Math.max(KEEP, Math.min(1, (THIN / d) ** 1.5))
        for (let b = 0, n = Math.ceil(Math.min(all, want + 2 * Math.sqrt(want)) / BLOCK); b < n; b++) far.push(T.first[j] + b)
      }
      if (d > BAND[1][1]) continue
      squares(j, (range, sx, sz) => {
        if (!visible(sx, y, sz, reach + (hi - lo) / 2 + 12)) return
        const flat = Math.hypot(sx - p.x, sz - p.z), closest = Math.hypot(Math.max(flat - reach, 0), Math.max(lo - p.y, p.y - hi, 0))
        const furthest = Math.hypot(flat + reach, Math.max(Math.abs(p.y - lo), Math.abs(p.y - hi)))
        for (let k = 0; k < 2; k++) {
          if (closest < BAND[0][1]) append(near[k], range + k)
          if (furthest > BAND[0][0] && closest < BAND[1][1]) append(mid[k], range + k)
        }
      })
    }
    for (const d of [...near, ...mid, far]) d.send()
  }
  function casters(p: Vector3) {
    for (const d of shade) d.clear()
    for (let j = 0; j < T.cells; j++) if (cellDistance(j, p) < SHADOW) squares(j, (range, sx, sz) => {
      if (Math.hypot(sx - p.x, sz - p.z) < SHADOW) for (let k = 0; k < 2; k++) append(shade[k], range + k)
    })
    for (const d of shade) d.send()
    ctx.renderer.shadowMap.needsUpdate = true
  }

  return {
    name: 'trees',
    update(_dt, camera) {
      const p = camera.position
      matrix.multiplyMatrices((camera as PerspectiveCamera).projectionMatrix, camera.matrixWorldInverse)
      if (matrix.equals(last)) return
      last.copy(matrix); frustum.setFromProjectionMatrix(matrix, camera.coordinateSystem, camera.reversedDepth)
      shared.uEye.value.copy(p)
      select(p)
      if (p.distanceTo(cast) > 40) { cast.copy(p); casters(p) }
    },
  }
}
export default make
