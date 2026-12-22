import { Color, DataTexture, MeshStandardMaterial, SRGBColorSpace, Vector3, type Mesh, type Texture } from 'three'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
import { ORIGIN, type LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
const make: LayerFactory = ctx => {
  const loader = new KTX2Loader().setTranscoderPath('/basis/').detectSupport(ctx.renderer)
  const blank = new DataTexture(new Uint8Array([128, 126, 121, 255])); blank.colorSpace = SRGBColorSpace; blank.needsUpdate = true
  let waiting = 0
  // one material per tile: its picture covers the tile exactly, north up (image row 0 = north = smallest z)
  const loaded = new Map<string, { mesh: Mesh; h?: Float32Array }>()
  const ground = (mesh: Mesh, uri: string) => {
    const [, lod, e, n] = uri.match(/([01])\/(\d+)_(\d+)\.glb/)!, size = lod === '0' ? 500 : 1500, key = `${lod}/${e}_${n}`; loaded.set(key, { mesh })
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
    m.customProgramCacheKey = () => 'ground'; m.userData.key = key
    waiting++
    loader.load(`/tiles/ground/${lod}/${e}_${n}.ktx2`, t => {
      waiting--
      if (m.userData.gone) return t.dispose()
      t.colorSpace = SRGBColorSpace; t.anisotropy = 8; t.needsUpdate = true; map.value = t; m.userData.map = t
    }, undefined, err => { waiting--; console.error('ground texture failed', lod, e, n, err) })
    return m
  }
  const s = streamTiles(ctx, 'terrain', ground)
  s.tiles.addEventListener('dispose-model', (ev: any) => ev.scene.traverse((o: any) => { if (o.isMesh) { o.material.userData.gone = true; loaded.delete(o.material.userData.key); o.material.userData.map?.dispose(); o.material.dispose() } }))
  // ground height without searching triangles (that took 7 ms): each tile is a regular grid, so its vertices go into a table once, on first use.
  // Vertices near the coast are slid by less than half a step, so rounding still finds their cell; skirts lie lower at the same place, so the highest wins.
  const v = new Vector3()
  const table = (t: { mesh: Mesh; h?: Float32Array }, x0: number, z1: number, step: number, N: number) => {
    if (t.h) return t.h
    const h = t.h = new Float32Array(N * N).fill(-Infinity), p = t.mesh.geometry.getAttribute('position'); t.mesh.updateWorldMatrix(true, false)
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(t.mesh.matrixWorld); const c = Math.round((v.x - x0) / step), r = Math.round((z1 - v.z) / step), k = r * N + c; if (c >= 0 && r >= 0 && c < N && r < N && v.y > h[k]) h[k] = v.y }
    return h
  }
  const look = (lod: 0 | 1, x: number, z: number) => {
    const size = lod ? 1500 : 500, step = lod ? 12.5 : 2.5, N = size / step + 1, e = Math.floor((x + ORIGIN.e) / size) * size, n = Math.floor((ORIGIN.n - z) / size) * size, t = loaded.get(`${lod}/${e}_${n}`); if (!t) return null
    const x0 = e - ORIGIN.e, z1 = ORIGIN.n - n, h = table(t, x0, z1, step, N), gx = (x - x0) / step, gy = (z1 - z) / step, c = Math.min(gx | 0, N - 2), r = Math.min(gy | 0, N - 2), u = gx - c, w = gy - r, a = r * N + c
    const y = u >= w ? h[a] + (h[a + 1] - h[a]) * u + (h[a + N + 1] - h[a + 1]) * w : h[a] + (h[a + N + 1] - h[a + N]) * u + (h[a + N] - h[a]) * w // the mesh's own two triangles
    return Number.isFinite(y) ? y : null
  }
  ctx.groundAt = (x, z) => look(0, x, z) ?? look(1, x, z)
  return { name: 'terrain', update: s.update, busy: () => s.busy() || waiting > 0 }
}
export default make
