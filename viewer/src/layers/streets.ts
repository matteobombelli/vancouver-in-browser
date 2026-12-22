import { MeshStandardMaterial } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { GROUND, streetUniforms } from '../layers-lib/ground/detail'
import { CLASSES, classUniforms } from '../layers-lib/ground/classes'
/** Raised sidewalks and grass strips, kerbs, park drives, paths, steps and road paint near the camera. Leaves load within RANGE and dither in from 400 m to 250 m. */
const RANGE = 500, ERROR = 4 // ERROR: geometricError of each leaf's parent in the tileset
/** The alpha of the vertex colour says what it is (pipeline/streets/pack.py): the same kinds as the ground picture. */
const MATERIALS = /* glsl */`
vec3 gStreetDetail(vec3 c, int k, vec3 dx, vec3 dy) {
  if (abs(vStreetN.y) < .5) {                                        // upright: kerb face, riser, cheek; cast in 3 m lengths, grimy at the foot
    vec2 along = normalize(vec2(-vStreetN.z, vStreetN.x)), m = vec2(dot(vStreet.xz, along), vStreet.y), mx = vec2(dot(dx.xz, along), dx.y), my = vec2(dot(dy.xz, along), dy.y); float px = max(abs(mx.x) + abs(my.x), 1e-4);
    vec3 tint; vec4 t = surfGrad(SURF_CONCRETE, m, mx, my, tint); gRough = mix(1., t.w, gNear);
    return c * mix(vec3(1), tint * (1. - (k == K_KERB ? .4 : 0.) * gLine(mod(m.x, 3.) - 1.5, .015, px)) * (1. + .25 * gNoise(vec2(m.x * 2.3, m.y * 9.))), gNear);
  }
  if (k > 254) k = gGuess(c);                                        // a tile packed before the kinds were in it
  vec3 m = gMaterial(k);
  if (k == K_WHITE || k == K_YELLOW || k == K_GREEN) return mix(c, mix(vec3(.17) * m, c * .93, gWear()), gNear * (k == K_GREEN ? .5 : 1.));
  return c * mix(vec3(1), m, gNear);
}
`
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: 1, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 })
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, streetUniforms, classUniforms)
    s.vertexShader = 'varying vec3 vStreet, vStreetN;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvStreet = (modelMatrix * vec4(transformed, 1.)).xyz; vStreetN = objectNormal;')
    s.fragmentShader = `varying vec3 vStreet, vStreetN;
` + s.fragmentShader
      .replace('#include <common>', `#include <common>
${GROUND}
${CLASSES}
${MATERIALS}`)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
      gStart(vStreet.xz); vec3 streetDx = dFdx(vStreet), streetDy = dFdy(vStreet);
      float streetFar = smoothstep(250., 400., distance(vStreet, cameraPosition));
      if (streetFar > fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))))) discard;`)
      .replace('#include <color_fragment>', `#include <color_fragment>
      diffuseColor.a = 1.; diffuseColor.rgb *= gTone(gP);
      gNear = 1. - smoothstep(35., 80., length(vViewPosition));
      int kind = int(vColor.a * 255. + .5); gRough = gGloss(kind); if (gNear > 0.) diffuseColor.rgb = gStreetDetail(diffuseColor.rgb, kind, streetDx, streetDy);`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor *= gRough;')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal - mat3(viewMatrix) * vec3(gSlope.x, 0., gSlope.y));')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      if (gSky > 0.) { vec3 V = normalize(vStreet - cameraPosition); totalEmissiveRadiance += mirror(reflect(V, vec3(0, 1, 0)), .8) * (.04 + .96 * pow(1. + min(V.y, 0.), 5.)) * .09 * gSky; }`)
  }
  // drawn before the terrain, which then skips the pixels under a sidewalk instead of working out their detail for nothing
  const s = streamTiles(ctx, 'streets', mesh => { mesh.renderOrder = -1; return mat }, ERROR * 900 / (2 * Math.tan(ctx.camera.fov * Math.PI / 360)) / RANGE, true) // this target means "refine within RANGE metres"
  s.tiles.group.name = 'streets'
  return { name: 'streets', busy: s.busy, update: s.update }
}
export default make
