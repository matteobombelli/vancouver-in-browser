import { type BatchedMesh, type BufferGeometry, DirectionalLight, type InstancedBufferGeometry, type InstancedMesh, type Material, type Mesh, type Object3D, PerspectiveCamera, Vector4 } from 'three'
import type { Ctx } from './types'
/** Builds the shaders of an object in the background, for what the scene is drawn into: a shader for the canvas is another one than for ctx.target. */
export function build({ renderer, scene, camera, target = null }: Ctx, o: Object3D) {
  const was = renderer.getRenderTarget(); renderer.setRenderTarget(target); const p = renderer.compileAsync(o, camera, scene).catch(() => {}); renderer.setRenderTarget(was); return p
}
const CORNER = 31 // a render layer of our own
/** The first draw of each kind of object makes the graphics driver build its program, which holds one frame up for 30-60 ms.
 *  So draw one of every kind, hidden ones too, into a single corner pixel while the page is still loading; the real frame then paints over it.
 *  Returns step(ms): call before each frame until it says there is nothing left; it stops after ms, but always does one. */
export function warmer(ctx: Ctx) {
  const done = new Set<string>(), eye = new PerspectiveCamera(), port = new Vector4(); eye.layers.set(CORNER)
  const sun = new DirectionalLight(); sun.castShadow = true; sun.shadow.autoUpdate = false; sun.shadow.mapSize.setScalar(4) // for the programs that draw shadows: a light of our own, so that the real shadow map stays as it is
  const kind = (m: Mesh) => [...[m.material].flat().map(x => (x as Material).uuid), m.type, m.receiveShadow, m.castShadow, ...Object.keys((m.geometry as BufferGeometry).attributes)].join()
  return (ms: number) => {
    const { scene, renderer } = ctx, start = performance.now(), next: Mesh[] = []; let did = 0
    scene.traverse(o => { if ((o as { isLight?: boolean }).isLight) o.layers.enable(CORNER); else if ((o as Mesh).geometry && (o as Mesh).material && !done.has(kind(o as Mesh))) next.push(o as Mesh) })
    const shadows = renderer.shadowMap.needsUpdate; renderer.shadowMap.needsUpdate = false // the shadow map must not be redrawn with one object in it
    const into = renderer.getRenderTarget(); renderer.setRenderTarget(ctx.target ?? null)
    const end = (more: boolean) => { renderer.setRenderTarget(into); renderer.setViewport(port); renderer.shadowMap.needsUpdate = shadows; return more }
    renderer.getViewport(port)
    for (const m of next) {
      const k = kind(m); if (done.has(k)) continue
      if (did++ && performance.now() - start > ms) return end(true)
      done.add(k)
      const shown: Object3D[] = [], many = m as unknown as InstancedMesh, geo = m.geometry as InstancedBufferGeometry, was = { layers: m.layers.mask, cull: m.frustumCulled, count: many.count, inst: geo.instanceCount }
      for (let o: Object3D | null = m; o; o = o.parent) if (!o.visible) { o.visible = true; shown.push(o) }
      m.layers.set(CORNER); m.frustumCulled = false
      if (many.isInstancedMesh && !many.count) many.count = 1
      if (geo.isInstancedBufferGeometry && !geo.instanceCount) geo.instanceCount = 1
      const batch = m as unknown as BatchedMesh, all = batch.isBatchedMesh && batch.instanceCount > 0, culls = batch.perObjectFrustumCulled, seen = all && batch.getVisibleAt(0) // with every part hidden or out of sight three.js draws nothing at all
      if (all) { batch.perObjectFrustumCulled = false; batch.setVisibleAt(0, true) }
      if (m.castShadow) {
        const own = Object.hasOwn(m, 'onBeforeRender') ? m.onBeforeRender : null
        m.onBeforeRender = (...x) => { if (own) m.onBeforeRender = own; else delete (m as Partial<Mesh>).onBeforeRender; sun.shadow.needsUpdate = renderer.shadowMap.needsUpdate = true; renderer.shadowMap.render([sun], scene, eye); m.onBeforeRender(...x) }
      }
      renderer.setViewport(0, 0, 1, 1); renderer.render(scene, eye)
      if (all) { batch.perObjectFrustumCulled = culls; batch.setVisibleAt(0, seen) }
      m.layers.mask = was.layers; m.frustumCulled = was.cull; if (many.isInstancedMesh) many.count = was.count; if (geo.isInstancedBufferGeometry) geo.instanceCount = was.inst
      for (const o of shown) o.visible = false
      if (m.userData.prime) { m.removeFromParent(); m.geometry.dispose() } // fetched only for this (core/tileset.ts)
    }
    return end(false)
  }
}
