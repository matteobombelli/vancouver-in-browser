import { Color, DataTexture, MeshStandardMaterial, Raycaster, SRGBColorSpace, Vector3, type Mesh, type Texture } from 'three'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
import { ORIGIN, type LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
const make: LayerFactory = ctx => {
  const loader = new KTX2Loader().setTranscoderPath('/basis/').detectSupport(ctx.renderer)
  const blank = new DataTexture(new Uint8Array([128, 126, 121, 255])); blank.colorSpace = SRGBColorSpace; blank.needsUpdate = true
  let waiting = 0
  // one material per tile: its picture covers the tile exactly, north up (image row 0 = north = smallest z)
  const ground = (_: Mesh, uri: string) => {
    const [, lod, e, n] = uri.match(/([01])\/(\d+)_(\d+)\.glb/)!, size = lod === '0' ? 500 : 1500
    const map = { value: blank as Texture }, box = { value: new Vector3(+e - ORIGIN.e, ORIGIN.n - +n - size, size) }
    const m = new MeshStandardMaterial({ color: new Color(0xffffff), roughness: 1 })
    m.onBeforeCompile = s => {
      s.uniforms.uGround = map; s.uniforms.uBox = box
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vGround;')
        .replace('#include <project_vertex>', '#include <project_vertex>\nvGround = (modelMatrix * vec4(transformed, 1.)).xyz;')
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D uGround; uniform vec3 uBox; varying vec3 vGround;
float gHash(vec2 p) { vec3 q = fract(p.xyx * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float gNoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(gHash(i), gHash(i + vec2(1, 0)), f.x), mix(gHash(i + vec2(0, 1)), gHash(i + 1.), f.x), f.y) - .5; }`)
        .replace('#include <map_fragment>', `{
  vec3 c = texture2D(uGround, (vGround.xz - uBox.xy) / uBox.z).rgb;
  // close-up detail: grain and small patches, stronger on grass (greener than it is red), gone by 60 m
  float d = length(vViewPosition), near = 1. - smoothstep(20., 60., d);
  if (near > 0.) {
    float px = length(fwidth(vGround.xz)), green = smoothstep(1.02, 1.25, c.g / max(c.r, .001));
    float grain = gNoise(vGround.xz * 14.) * (1. - smoothstep(.025, .07, px));
    float patch_ = gNoise(vGround.xz * 2.3) * (1. - smoothstep(.15, .4, px)) + gNoise(vGround.xz * .7);
    c *= 1. + near * (grain * mix(.32, .7, green) + patch_ * mix(.12, .3, green));
  }
  diffuseColor.rgb *= c;
}`)
    }
    m.customProgramCacheKey = () => 'ground'
    waiting++
    loader.load(`/tiles/ground/${lod}/${e}_${n}.ktx2`, t => {
      waiting--
      if (m.userData.gone) return t.dispose()
      t.colorSpace = SRGBColorSpace; t.anisotropy = 8; t.needsUpdate = true; map.value = t; m.userData.map = t
    }, undefined, err => { waiting--; console.error('ground texture failed', lod, e, n, err) })
    return m
  }
  const s = streamTiles(ctx, 'terrain', ground)
  s.tiles.addEventListener('dispose-model', (ev: any) => ev.scene.traverse((o: any) => { if (o.isMesh) { o.material.userData.gone = true; o.material.userData.map?.dispose(); o.material.dispose() } }))
  const ray = new Raycaster(), from = new Vector3(), down = new Vector3(0, -1, 0)
  ctx.groundAt = (x, z) => { ray.set(from.set(x, 3000, z), down); return ray.intersectObject(s.tiles.group, true)[0]?.point.y ?? null }
  return { name: 'terrain', update: s.update, busy: () => s.busy() || waiting > 0 }
}
export default make
