import { BufferAttribute, BufferGeometry, Mesh, type Material } from 'three'
import type { Ctx } from './types'
import { build } from './warm'
/** Cross-fades for core/tileset.ts: while a tile changes level, old and new are both drawn, each on its own share of the pixels.
 *  `discard` makes a material dearer, so it lives in copies that are used only during a fade. All copies of one kind share one shader. */
const built = new Set<string>(), key = (m: Material) => m.customProgramCacheKey() + '|fade'
function copy(base: Material): Material {
  const data = base.userData; base.userData = {}; const m = base.clone(); base.userData = data // it may hold textures, which clone() would write out as text
  const uFade = { value: 1 }; m.userData = { shared: true, uFade }; (m as any).defines = { ...(base as any).defines }
  m.onBeforeCompile = (s, r) => {
    base.onBeforeCompile(s, r); s.uniforms.uFade = uFade
    s.fragmentShader = 'uniform float uFade;\n' + s.fragmentShader.replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
{ float at = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))); if (uFade > 0. ? at > uFade : at < -uFade) discard; }`)
  }
  m.customProgramCacheKey = () => key(base); return m
}
/** `base`, coming (or `out`: going) and `at` of the way there, 0..1. Fades that run at the same time need a `slot` each. */
export function fading(base: Material, slot: number, out: boolean, at: number): Material {
  if (!built.has(key(base))) return base
  const all = (base.userData.fades ??= []) as Material[], m = all[slot * 2 + +out] ??= copy(base)
  m.userData.uFade.value = out ? -at : Math.max(at, .001); return m
}
/** Builds the fading shader of a new kind of material in the background; core/warm.ts then draws it once, on one triangle. */
export function prime(ctx: Ctx, like: Mesh, base: Material) {
  if (!(base as any).isMeshStandardMaterial || built.has(key(base))) return
  const g = new BufferGeometry().setIndex([0, 1, 2]), from = like.geometry.attributes
  for (const k in from) { const a = from[k]; g.setAttribute(k, new BufferAttribute(new (a.array.constructor as any)(3 * a.itemSize), a.itemSize, a.normalized)) }
  const o = new Mesh(g, copy(base)); o.receiveShadow = true; o.visible = false; o.userData.prime = true
  build(ctx, o).then(() => { built.add(key(base)); ctx.scene.add(o) })
}
