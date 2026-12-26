import { type BatchedMesh, type BufferGeometry, DirectionalLight, type InstancedBufferGeometry, type InstancedMesh, type Material, type Mesh, type Object3D, PerspectiveCamera, Vector4 } from 'three'
import type { Ctx } from './types'
import type { gate } from './gate'
/** Builds the shaders of an object in the background, for what the scene is drawn into: a shader for the canvas is another one than for ctx.target. */
export function build({ renderer, scene, camera, target = null }: Ctx, o: Object3D) {
  const was = renderer.getRenderTarget(); renderer.setRenderTarget(target); const p = renderer.compileAsync(o, camera, scene).catch(() => {}); renderer.setRenderTarget(was); return p
}
const known = new WeakMap<Mesh, { mat: unknown, geo: unknown, take: boolean, cast: boolean, kind: string }>() // asked for every mesh there is, again and again
const kind = (m: Mesh) => {
  const was = known.get(m); if (was && was.mat === m.material && was.geo === m.geometry && was.take === m.receiveShadow && was.cast === m.castShadow) return was.kind
  const now = { mat: m.material, geo: m.geometry, take: m.receiveShadow, cast: m.castShadow, kind: tell(m) }; known.set(m, now); return now.kind
}
const tell = (m: Mesh) => [...[m.material].flat().map(x => (x as Material).uuid), m.type, m.receiveShadow, m.castShadow, ...Object.keys((m.geometry as BufferGeometry).attributes)].join()
const sent = new Set<string>()
/** The same for all there is, hidden things too, one after the other behind the cover (core/cover.ts): the page has to go on, or its bar stands still. Call it whenever a layer has come, so that the graphics process has work while the rest is still loading; done when all of it is built. */
export async function buildAll(ctx: Ctx, built: ReturnType<typeof gate>) {
  const { renderer, scene, camera } = ctx, all: Mesh[] = []; scene.traverse(o => { const m = o as Mesh; if (m.geometry && m.material && !sent.has(kind(m))) { sent.add(kind(m)); all.push(m) } })
  for (const m of all) await built.turn(() => { const was = renderer.getRenderTarget(); renderer.setRenderTarget(ctx.target ?? null); renderer.compile(m, camera, scene); renderer.setRenderTarget(was) })
  while (built.open()) await new Promise(r => setTimeout(r, 20))
}
const CORNER = 31 // a render layer of our own
/** The first draw of each kind of object makes the graphics driver build its program, which holds one frame up for 30-60 ms.
 *  So draw one of every kind, hidden ones too, into a single corner pixel while the page is still loading; the real frame then paints over it.
 *  What the gate leaves out, because its program is still being built, is tried again a quarter of a second later.
 *  Returns step(ms): call before each frame until it says there is nothing left; it stops after ms, but always does one. */
export function warmer(ctx: Ctx, built: ReturnType<typeof gate>) {
  const done = new Set<string>(), again = new Map<string, number>(), eye = new PerspectiveCamera(), port = new Vector4(); let rest = 0; eye.layers.set(CORNER)
  const sun = new DirectionalLight(); sun.castShadow = true; sun.shadow.autoUpdate = false; sun.shadow.mapSize.setScalar(4) // for the programs that draw shadows: a light of our own, so that the real shadow map stays as it is
  return (ms: number) => {
    if (!ms && rest-- > 0) return false // in flight, while things still come but nothing was new at the last look: that walk over the whole scene need not be made in every frame
    const { scene, renderer } = ctx, start = performance.now(), next: Mesh[] = []; let did = 0, waiting = false
    scene.traverse(o => { if ((o as { isLight?: boolean }).isLight) o.layers.enable(CORNER); else if ((o as Mesh).geometry && (o as Mesh).material && !done.has(kind(o as Mesh))) next.push(o as Mesh) }); if (!next.length) { rest = 8; return false }
    const shadows = renderer.shadowMap.needsUpdate; renderer.shadowMap.needsUpdate = false // the shadow map must not be redrawn with one object in it
    const into = renderer.getRenderTarget(); renderer.setRenderTarget(ctx.target ?? null)
    const end = (more: boolean) => { renderer.setRenderTarget(into); renderer.setViewport(port); renderer.shadowMap.needsUpdate = shadows; return more }
    renderer.getViewport(port)
    for (const m of next) {
      const k = kind(m); if (done.has(k)) continue
      if (again.get(k)! > start) { waiting = true; continue }
      if (did++ && performance.now() - start > ms || !built.room()) return end(true)
      const missed = built.missed; done.add(k)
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
      if (built.missed > missed) { done.delete(k); again.set(k, performance.now() + 250); waiting = true; continue }
      if (m.userData.prime) { m.removeFromParent(); m.geometry.dispose() } // fetched only for this (core/tileset.ts)
    }
    return end(waiting)
  }
}
