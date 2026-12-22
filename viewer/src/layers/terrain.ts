import { Color, DataTexture, MeshStandardMaterial, SRGBColorSpace, Vector3, type Mesh, type Texture } from 'three'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
import { ORIGIN, type LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { GROUND, loadBearings, streetUniforms } from '../layers-lib/ground/detail'
/** What is it? The painted colour says (pipeline/ground/paint.py has the palette; it is only lightly varied). Soft edges between materials,
 *  and each one's detail is worked out only where the pixel holds some of it. */
const MATERIALS = /* glsl */`
vec3 gGroundDetail(vec3 c, vec2 uv) {
  vec3 p = pow(c, vec3(1. / 2.2)) * 255.;                             // back to the palette's numbers
  float L = p.g, green = (2. * p.g - p.r - p.b) / max(p.r + p.g + p.b, 1.), warm = (p.r - p.b) / max(p.r, 1.);
  float wet = step(p.r + 4., p.b);                                    // sea and ponds
  float veg = smoothstep(.045, .09, green) * (1. - wet) * (1. - smoothstep(128., 148., L)), planting = veg * (1. - smoothstep(94., 110., L));
  float loose = smoothstep(.125, .165, warm) * (1. - veg), sand = loose * smoothstep(140., 152., L), gravel = loose * (1. - smoothstep(108., 116., L));
  float dirt = (loose - sand - gravel) * smoothstep(.215, .25, warm), timber = loose - sand - gravel - dirt;
  float hard = (1. - veg - loose) * (1. - wet), tar = hard * (1. - smoothstep(128., 142., L)), plaza = (hard - tar) * smoothstep(.08, .097, warm), walk = hard - tar - plaza;
  float grass = veg - planting, soil = planting + dirt;

  vec3 k = vec3(0); vec2 slope = vec2(0); float rough = 0., sky = 0., sum = 0.;
  #define ADD(w, expr) if (w > .02) { gSlope = vec2(0); gRough = 1.; gSky = 0.; vec3 v = vec3(expr); k += w * v; slope += w * gSlope; rough += w * gRough; sky += w * gSky; sum += w; }
  float road = 0.;
  if (tar > .02) {
    // gutter: dark along the kerb, found by looking half a metre each way across the grid for pale paving
    mat2 G = gGrid(); float d = length(vViewPosition);
    if (d < 45.) {
      vec2 a = vec2(G[0][0], G[1][0]) * .55 / uBox.z, b = vec2(G[0][1], G[1][1]) * .55 / uBox.z;
      vec4 g = vec4(textureLod(uGround, uv + a, 0.).g, textureLod(uGround, uv - a, 0.).g, textureLod(uGround, uv + b, 0.).g, textureLod(uGround, uv - b, 0.).g);
      road = dot(smoothstep(vec4(.245), vec4(.3), g), vec4(1)); road = min(road, 1.) * (1. - smoothstep(25., 45., d));
    }
  }
  ADD(tar, gAsphalt() * (1. - road * (.2 + .18 * gNoise(gP * 2.3))))
  ADD(walk, gConcrete())
  ADD(plaza, gPaver())
  if (grass > .02) {
    vec4 t = gTwice(SURF_GRASS, mat2(1, 0, 0, 1)); float a = gNoise(gP * .23), b = gNoise(gP * 1.3);
    ADD(grass, gUse(t, 1.15, .6) * (1. + .22 * b + .16 * a) * (1. + vec3(.3, .08, -.25) * (gNoise(gP * .55) + .5 * a)))
  }
  ADD(soil, gUse(gTwice(SURF_SOIL, mat2(1, 0, 0, 1)), 1., .8) * (1. + .25 * gNoise(gP * .9)))
  ADD(gravel, gUse(gTwice(SURF_GRAVEL, mat2(1, 0, 0, 1)), 1., .8))
  ADD(sand, gUse(gTwice(SURF_GRAVEL, mat2(4, 0, 0, 4)), .35, .25) * (1. + .14 * gNoise(gP * .8)))
  ADD(timber, gUse(gSurf(SURF_WOOD, gGrid(), vec2(0)), 1., .8))
  float rest = max(1. - sum, 0.), all = sum + rest;
  gSlope = slope / all; gRough = (rough + rest) / all; gSky = sky / all;
  return c * mix(vec3(1), (k + rest) / all, gNear);
}
`
const make: LayerFactory = ctx => {
  const loader = new KTX2Loader().setTranscoderPath('/basis/').detectSupport(ctx.renderer)
  const blank = new DataTexture(new Uint8Array([128, 126, 121, 255])); blank.colorSpace = SRGBColorSpace; blank.needsUpdate = true
  let waiting = 0
  // one material per tile: its picture covers the tile exactly, north up (image row 0 = north = smallest z)
  const loaded = new Map<string, { mesh: Mesh; h?: Float32Array }>()
  const ground = (mesh: Mesh, uri: string) => {
    const [, lod, e, n] = uri.match(/([012])\/(\d+)_(\d+)\.glb/)!, size = lod === '0' ? 500 : 1500, key = `${lod}/${e}_${n}`; loaded.set(key, { mesh }); loadBearings(+e, +n)
    const map = { value: blank as Texture }, box = { value: new Vector3(+e - ORIGIN.e, ORIGIN.n - +n - size, size) }
    const m = new MeshStandardMaterial({ color: new Color(0xffffff), roughness: 1 })
    m.onBeforeCompile = s => {
      s.uniforms.uGround = map; s.uniforms.uBox = box; Object.assign(s.uniforms, streetUniforms)
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vGround;')
        .replace('#include <project_vertex>', '#include <project_vertex>\nvGround = (modelMatrix * vec4(transformed, 1.)).xyz;')
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D uGround; uniform vec3 uBox; varying vec3 vGround;
${GROUND}
${MATERIALS}`)
        .replace('#include <map_fragment>', `{
  vec2 uv = (vGround.xz - uBox.xy) / uBox.z;
  vec3 c = texture2D(uGround, uv).rgb;
  gP = vGround.xz; gDx = dFdx(gP); gDy = dFdy(gP);
  gNear = 1. - smoothstep(35., 80., length(vViewPosition));       // past this the picture alone: what is left of the detail averages to it
  if (gNear > 0.) c = gGroundDetail(c, uv);
  diffuseColor.rgb *= c;
}`)
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor *= gRough;')
        .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal - mat3(viewMatrix) * vec3(gSlope.x, 0., gSlope.y));')
        .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
if (gSky > 0.) { vec3 V = normalize(vGround - cameraPosition); totalEmissiveRadiance += mirror(reflect(V, vec3(0, 1, 0)), .8) * (.04 + .96 * pow(1. + min(V.y, 0.), 5.)) * .09 * gSky; }`)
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
  // the shared cache must know about the pictures too, or it keeps far more tiles than fit in memory
  s.tiles.addEventListener('load-model', (e: any) => (s.tiles as any).resourceTracker.track(e.tile, { picture: e.url }, { bytes: /\/2\//.test(e.tile.content.uri) ? .35e6 : 5.6e6 }))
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
  const look = (lod: 0 | 1 | 2, x: number, z: number) => {
    const size = lod ? 1500 : 500, step = [2.5, 12.5, 25][lod], N = size / step + 1, e = Math.floor((x + ORIGIN.e) / size) * size, n = Math.floor((ORIGIN.n - z) / size) * size, t = loaded.get(`${lod}/${e}_${n}`); if (!t) return null
    const x0 = e - ORIGIN.e, z1 = ORIGIN.n - n, h = table(t, x0, z1, step, N), gx = (x - x0) / step, gy = (z1 - z) / step, c = Math.min(gx | 0, N - 2), r = Math.min(gy | 0, N - 2), u = gx - c, w = gy - r, a = r * N + c
    const y = u >= w ? h[a] + (h[a + 1] - h[a]) * u + (h[a + N + 1] - h[a + 1]) * w : h[a] + (h[a + N + 1] - h[a + N]) * u + (h[a + N] - h[a]) * w // the mesh's own two triangles
    return Number.isFinite(y) ? y : null
  }
  ctx.groundAt = (x, z) => look(0, x, z) ?? look(1, x, z) ?? look(2, x, z)
  return { name: 'terrain', update: s.update, busy: () => s.busy() || waiting > 0 }
}
export default make
