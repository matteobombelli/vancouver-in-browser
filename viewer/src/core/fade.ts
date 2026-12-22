import { BufferAttribute, BufferGeometry, Mesh, type Material } from 'three'
import type { Ctx } from './types'
import { build } from './warm'
/** Cross-fades for core/tileset.ts: while a tile changes level, old and new are both drawn, each on its own share of the pixels.
 *  `discard` makes a material dearer, so it lives in copies that are used only during a fade. All copies of one kind share one shader. */
/** Materials with the same key share a shader. */
export const kind = (m: Material) => [m.type, m.customProgramCacheKey(), JSON.stringify((m as { defines?: object }).defines ?? {})].join('|')
const built = new Set<string>(), key = (m: Material) => kind(m) + '|fade'
function copy(base: Material): Material {
  const data = base.userData; base.userData = {}; const m = base.clone(); base.userData = data // it may hold textures, which clone() would write out as text
  const uFade = { value: 1 }; m.userData = { shared: true, uFade }; (m as any).defines = { ...(base as any).defines }
  m.onBeforeCompile = (s, r) => {
    base.onBeforeCompile(s, r); s.uniforms.uFade = uFade
    s.fragmentShader = 'uniform float uFade;\n' + s.fragmentShader.replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
{ float at = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))); if (uFade > 0. ? at > uFade : at < -uFade) discard; }`)
  }
  const own = key(base); m.customProgramCacheKey = () => own; return m
}
/** `base`, coming (or `out`: going) and `at` of the way there, 0..1. Fades that run at the same time need a `slot` each. */
export function fading(base: Material, slot: number, out: boolean, at: number): Material {
  if (!built.has(key(base))) return base
  const all = (base.userData.fades ??= []) as Material[], m = all[slot * 2 + +out] ??= copy(base)
  m.userData.uFade.value = out ? -at : Math.max(at, .001); return m
}
/** One triangle with the attributes of `like`. */
function sample(like: Mesh, m: Material) {
  const g = new BufferGeometry().setIndex([0, 1, 2]), from = like.geometry.attributes
  for (const k in from) { const a = from[k]; g.setAttribute(k, new BufferAttribute(new (a.array.constructor as any)(3 * a.itemSize), a.itemSize, a.normalized)) }
  const o = new Mesh(g, m); o.receiveShadow = true; o.visible = false; o.userData.prime = true; return o
}
/** For a material whose first tile may come in mid-flight: gets it and its fading copy ready now. `like`: a mesh with the same kind of attributes. */
export function ready(ctx: Ctx, like: Mesh, base: Material) { const o = sample(like, base); return build(ctx, o).then(() => { ctx.scene.add(o); prime(ctx, like, base) }) }
/** Builds the fading shader of a new kind of material in the background; core/warm.ts then draws it once, on one triangle. */
export function prime(ctx: Ctx, like: Mesh, base: Material) {
  if (!(base as any).isMeshStandardMaterial || built.has(key(base))) return
  const o = sample(like, copy(base)); build(ctx, o).then(() => { built.add(key(base)); ctx.scene.add(o) })
}
