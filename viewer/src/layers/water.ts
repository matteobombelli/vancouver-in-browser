import { Color, Mesh, MeshStandardMaterial, PlaneGeometry } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { LayerFactory } from '../core/types'
const SIZE = 50000
const make: LayerFactory = async ctx => {
  const index: { level: number; tiles: string[] } = await (await fetch('/tiles/water/index.json')).json()
  const u = { uTime: { value: 0 }, uSun: { value: ctx.sun }, uSky: { value: 1 }, uHorizon: { value: new Color(0xa9bccb) }, uZenith: { value: new Color(0x5b84b5) } }
  const mat = new MeshStandardMaterial({ color: 0x122f33, roughness: .22 })
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, u)
    s.vertexShader = 'varying vec2 vSea;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvSea = (modelMatrix * vec4(position, 1.)).xz;')
    s.fragmentShader = `varying vec2 vSea; uniform float uTime, uSky; uniform vec3 uSun, uHorizon, uZenith;
float hash(ivec2 p) { uvec2 q = uvec2(p) * uvec2(1597334673u, 3812015801u); return float((q.x ^ q.y) * 1597334673u) * (1. / 4294967295.); }
// slope (d/dx, d/dz) of smooth value noise
vec2 slope(vec2 p) { ivec2 i = ivec2(floor(p)); vec2 f = fract(p), t = f * f * (3. - 2. * f), dt = 6. * f * (1. - f);
  float a = hash(i), b = hash(i + ivec2(1, 0)), c = hash(i + ivec2(0, 1)), d = hash(i + ivec2(1, 1));
  return dt * (vec2(b - a, c - a) + (a - b - c + d) * t.yx); }
` + s.fragmentShader
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
      float px = max(length(fwidth(vSea)), 1e-3), lost = 0.; vec2 g = vec2(0.);
      // wind patches: slick and ruffled areas
      float ruffle = .65 + .35 * clamp(.5 + 2. * slope(vSea / 170. + uTime * .004).x, 0., 1.);
      mat2 R = mat2(.8, .6, -.6, .8), M = mat2(1.);
      float len = 23., amp = .045;
      for (int k = 0; k < 5; k++) {
        float keep = 1. - smoothstep(.12, .45, px / len);
        if (keep > 0.) g += keep * amp * ruffle * (transpose(M) * slope(M * vSea / len + vec2(.35, .2) * uTime * (1. + float(k) * .35) + float(k) * 17.3));
        lost += (1. - keep) * amp * amp;
        M = R * M; len *= .47; amp *= .93;
      }
      vec3 wn = normalize(vec3(-g.x, 1., -g.y));
      normal = normalize((viewMatrix * vec4(wn, 0.)).xyz);`)
      // waves too small to see still blur the reflection
      .replace('#include <lights_physical_fragment>', `roughnessFactor = sqrt(roughnessFactor * roughnessFactor + 12. * lost);
      #include <lights_physical_fragment>`)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\nreflectedLight.directSpecular *= .45;')
      .replace('#include <opaque_fragment>', `vec3 V = normalize(cameraPosition - vec3(vSea.x, ${index.level.toFixed(3)}, vSea.y)), r = reflect(-V, wn); r.y = abs(r.y);
      float F = .02 + .98 * pow(1. - clamp(dot(wn, V), 0., 1.), 5.);
      vec3 sky = mix(uHorizon, uZenith, pow(r.y, .5));
      outgoingLight = mix(outgoingLight, sky, uSky * min(F, .75));
      outgoingLight += vec3(1., .9, .72) * (pow(max(dot(r, uSun), 0.), 900.) * 5.) * (1. - smoothstep(.0, .004, lost));
      #include <opaque_fragment>`)
  }
  const sea = new Mesh(new PlaneGeometry(SIZE, SIZE, 20, 20).rotateX(-Math.PI / 2), mat)
  sea.position.set(0, index.level, 0); sea.receiveShadow = true; ctx.scene.add(sea)
  const deck = new MeshStandardMaterial({ color: 0x77736a, roughness: .95 }), loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  let pending = index.tiles.length
  for (const t of index.tiles) loader.load(`/tiles/water/${t}.glb`, g => {
    g.scene.traverse((o: any) => { if (o.isMesh) { o.material = deck; o.receiveShadow = true } }); ctx.scene.add(g.scene); pending--
  }, undefined, e => { console.error('pier failed', t, e); pending-- })
  return { name: 'water', busy: () => pending > 0, update(dt) { u.uTime.value = (u.uTime.value + dt) % 3600; u.uSky.value = ctx.scene.environment ? 0 : 1 } }
}
export default make
