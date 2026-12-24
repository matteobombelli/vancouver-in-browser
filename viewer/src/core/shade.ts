import { type DirectionalLight, type Material, type Mesh, PerspectiveCamera, Scene, DepthTexture, UnsignedIntType, WebGLRenderTarget } from 'three'
import type { Ctx } from './types'
/** Shadows of what moves. The sun's near map holds the standing city and is drawn only now and then (layers/sky.ts); a copy of it is kept, and every frame the copy is put back and the movers are drawn on top.
 *  Hand a mesh over with moving(mesh). It needs `customDepthMaterial`: a MeshDepthMaterial that moves its vertices as the mesh's own material does. It must have castShadow = false, and lie in world space (no parent that moves it). */
const all = new Set<Mesh>(), LAMP = 31, OWN = 30 // layers: 31 is seen by the lights only (core/warm.ts uses it too)
/** layers/sky.ts puts the light here whose shadow map is the near one. */
export const sun: { light?: DirectionalLight } = {}
export const moving = (m: Mesh) => { m.castShadow = false; (m.customDepthMaterial as Material).colorWrite = false; all.add(m); return () => all.delete(m) }
export function shader({ renderer, scene }: Ctx) {
  const stage = new Scene(), nobody = new PerspectiveCamera(), dot = new WebGLRenderTarget(1, 1); stage.matrixWorldAutoUpdate = false; nobody.layers.set(LAMP)
  let kept: WebGLRenderTarget | undefined, dirty = false; const built = new Set<Mesh>()
  const copy = (a: WebGLRenderTarget, b: WebGLRenderTarget) => renderer.copyTextureToTexture(a.depthTexture!, b.depthTexture!)
  /** Call once a frame, when every layer has its things in place and before the scene is drawn. */
  return () => {
    const light = sun.light, shadow = light?.shadow; if (!light || !shadow || !all.size) return
    const was = renderer.getRenderTarget(), clear = renderer.autoClear, some: Mesh[] = []
    if (light.intensity > 0) for (const m of all) if (m.visible && m.parent && (m.count ?? (m.geometry as { instanceCount?: number }).instanceCount ?? 1) > 0) some.push(m)
    if (shadow.needsUpdate) { // the standing city first: a picture of nothing makes three draw the map now, not in the middle of the frame
      light.layers.enable(LAMP); shadow.camera.layers.enable(OWN); renderer.setRenderTarget(dot); renderer.render(scene, nobody); renderer.setRenderTarget(was)
      const map = shadow.map as WebGLRenderTarget; if (!kept || kept.width !== map.width) { kept?.dispose(); kept = new WebGLRenderTarget(map.width, map.height); const d = kept.depthTexture = new DepthTexture(map.width, map.height, UnsignedIntType), o = map.depthTexture!; d.format = o.format; d.compareFunction = o.compareFunction; d.minFilter = o.minFilter; d.magFilter = o.magFilter; renderer.initRenderTarget(kept) }
      copy(map, kept); dirty = false
    }
    if (!kept || !shadow.map || !some.length && !dirty) return
    const map = shadow.map as WebGLRenderTarget; if (dirty) copy(kept, map)
    dirty = false
    const ready = some.filter(m => built.has(m)), fresh = some.filter(m => !built.has(m)), own = some.map(m => m.material); some.forEach(m => { m.material = m.customDepthMaterial! })
    renderer.setRenderTarget(map)
    if (fresh.length) { stage.children = fresh; renderer.compileAsync(stage, shadow.camera).catch(() => {}).finally(() => fresh.forEach(m => built.add(m))) } // built in the background: nothing waits for it
    if (ready.length) { stage.children = ready; renderer.autoClear = false; const auto = renderer.shadowMap.needsUpdate; renderer.shadowMap.needsUpdate = false; renderer.render(stage, shadow.camera); renderer.shadowMap.needsUpdate = auto; renderer.autoClear = clear; dirty = true }
    stage.children = []; some.forEach((m, i) => { m.material = own[i] }); renderer.setRenderTarget(was)
  }
}
