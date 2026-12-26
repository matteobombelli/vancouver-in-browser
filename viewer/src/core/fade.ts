import { BufferAttribute, BufferGeometry, Mesh, type Material, type Object3D } from 'three'
import type { Ctx } from './types'
import { build } from './warm'
/** Cross-fades for core/tileset.ts and layers-lib/boxes.ts: while something changes level, old and new are both drawn, each into its own share of the 4 samples of a pixel (ctx.target).
 *  That is a switch in the graphics card (core/gate.ts sets it for the one draw), not another shader: a fading copy of each shader, as it was before, had to be built too, and on a first visit its first draw stopped the picture for up to 1.2 s. */
/** Materials with the same key share a shader. */
export const kind = (m: Material) => [m.type, m.customProgramCacheKey(), JSON.stringify((m as { defines?: object }).defines ?? {})].join('|')
/** `o` is `at` of the way there, 0..1, or `out`: of its way out. The two that change places need the same `at`: together they fill every pixel. Without `at` it is simply there. */
export function fade(o: Object3D, at?: number, out = false) { o.userData.fade = at === undefined ? 0 : (out ? -1 : 1) * Math.max(at, .01) }
/** For a material whose first tile may come in mid-flight: builds it now, and core/warm.ts then draws it once, on one triangle. `like`: a mesh with the same kind of attributes. */
export function ready(ctx: Ctx, like: Mesh, base: Material) {
  const g = new BufferGeometry().setIndex([0, 1, 2]), from = like.geometry.attributes
  for (const k in from) { const a = from[k]; g.setAttribute(k, new BufferAttribute(new (a.array.constructor as any)(3 * a.itemSize), a.itemSize, a.normalized)) }
  const o = new Mesh(g, base); o.receiveShadow = true; o.visible = false; o.userData.prime = true; return build(ctx, o).then(() => { ctx.scene.add(o) })
}
