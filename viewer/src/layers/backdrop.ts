import { Mesh, MeshStandardMaterial } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { LayerFactory } from '../core/types'
/** The far mountains and suburbs: one static mesh, loaded whole. Built by pipeline/backdrop. */
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ roughness: 1, vertexColors: true })
  // COLOR_0 holds sRGB bytes. Low flat land is one "built-up" colour there (redder than it is green): break it
  // into streets-and-gardens here, and deepen the forest. Noise fades to its average before it gets smaller than a pixel.
  mat.onBeforeCompile = s => {
    s.vertexShader = 'varying vec3 vAt;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvAt = (modelMatrix * vec4(transformed, 1.)).xyz;')
    s.fragmentShader = `varying vec3 vAt;
float hash(vec2 p) { uvec2 q = uvec2(ivec2(p)) * uvec2(1597334673u, 3812015801u); return float((q.x ^ q.y) * 1597334673u) * (1. / 4294967295.); }
float noise(float size, float px) { vec2 p = mat2(.8, .6, -.6, .8) * vAt.xz / size, i = floor(p), f = fract(p); f *= f * (3. - 2. * f);
  float n = mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + 1.), f.x), f.y);
  return mix(n - .5, 0., smoothstep(.3, .9, px / size)); }
` + s.fragmentShader.replace('#include <color_fragment>', `
      float px = length(fwidth(vAt.xz)), fine = noise(34., px), mid = noise(140., px), wide = noise(620., px);
      vec3 raw = pow(vColor.rgb, vec3(2.2));
      float town = smoothstep(-.045, .012, vColor.r - vColor.g) * (1. - smoothstep(250., 450., vAt.y));
      // Stanley Park has the built-up colour in the data (low and flat), but it is forest
      float park = 1. - smoothstep(.9, 1.1, length((vAt.xz - vec2(-1150., -4650.)) / vec2(850., 1250.)));
      town *= 1. - park; raw = mix(raw, vec3(.040, .065, .040), park);
      // a street grid of blocks, each a little different: mostly trees and grey roofs, a few pale flat ones
      vec2 cell = vAt.xz / vec2(190., 95.) + vec2(.35 * wide, 0.);
      float one = mix(hash(floor(cell)) - .5, 0., smoothstep(.25, .8, px / 95.));
      vec2 street = smoothstep(.0, .09, .5 - abs(fract(cell) - .5));
      float road = (1. - street.x * street.y) * (1. - smoothstep(6., 30., px));
      vec3 built = mix(vec3(.038, .082, .046), vec3(.098, .132, .112), clamp(.5 + .7 * one + .5 * mid + .5 * fine + .4 * wide, 0., 1.));
      // roofs: rectangles of about one large lot, more of them in the busier blocks
      vec2 lot = vAt.xz / vec2(38., 24.);
      float roof = mix(step(.80 - .3 * mid, hash(floor(lot))), .2 + .3 * mid, smoothstep(.25, .8, px / 24.));
      built = mix(built, vec3(.22, .235, .225), .75 * roof);
      built = mix(built, vec3(.12, .135, .13), .45 * road);
      vec3 wood = raw * vec3(.62, .80, .74) * (1. + .5 * fine + .45 * mid + .3 * wide);
      // high rock and snow keep their own colour
      wood = mix(wood, raw, smoothstep(.09, .15, raw.g));
      diffuseColor.rgb *= mix(wood, built, town);`)
  }
  let busy = true
  new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync('/tiles/backdrop/backdrop.glb').then(g => {
    g.scene.traverse(o => { if (o instanceof Mesh) { o.material = mat; o.matrixAutoUpdate = true } })
    ctx.scene.add(g.scene); busy = false
  }, err => { busy = false; console.error('backdrop failed', err) })
  return { name: 'backdrop', busy: () => busy }
}
export default make
