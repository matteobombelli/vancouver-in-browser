import { MeshStandardMaterial } from 'three'
import { ORIGIN, type LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { GROUND, loadBearings, streetUniforms } from '../layers-lib/ground/detail'
/** Raised sidewalks, kerbs and road paint near the camera. Leaves load within RANGE and dither in from 400 m to 250 m. */
const RANGE = 500, ERROR = 4 // ERROR: geometricError of each leaf's parent in the tileset
/** What is it? The vertex colour says (pipeline/streets/pack.py): sidewalk, kerb, asphalt fill, white or yellow paint, green bike lane. */
const MATERIALS = /* glsl */`
vec3 gStreetDetail(vec3 c, vec3 fw) {
  if (abs(vStreetN.y) < .5) {                                        // kerb face: cast in 3 m lengths, grimy at the foot
    vec2 along = normalize(vec2(-vStreetN.z, vStreetN.x)); float u = dot(vStreet.xz, along), px = max(fw.x + fw.z, 1e-4);
    float s = 1. / SURF_SIZE[SURF_CONCRETE]; vec4 t = texture2DGradEXT(uSurf, vec3(vec2(u, vStreet.y) * s, float(SURF_CONCRETE)), vec2(dFdx(u), dFdx(vStreet.y)) * s, vec2(dFdy(u), dFdy(vStreet.y)) * s);
    float j = gLine(mod(u, 3.) - 1.5, .015, px);
    gRough = mix(1., t.a, gNear);
    return c * mix(1., (1. + (t.r * 2. - 1.) * 1.4) * (1. - .4 * j) * (1. + .22 * gNoise(vec2(u * 2.3, vStreet.y * 9.))), gNear);
  }
  if (c.g > c.r * 2. || c.r > .6) {                                  // paint: rolled onto rough asphalt, worn through on the high stones
    float k = gAsphalt(), px = length(fw.xz);
    float wear = smoothstep(.04, .42, gNoise(gP * 1.9) + .45 * gNoise(gP * 7.) + (gNoise(gP * 38.) * .6 + (k - 1.) * .9) * (1. - smoothstep(.01, .05, px)));
    gSlope *= .7; gRough = mix(1., .7, gNear); gSky *= .5;
    return mix(c, mix(c * (1.07 + (k - 1.) * .35), vec3(.19) * k, wear * .75), gNear);
  }
  float k = c.r > .3 ? gConcrete() : gAsphalt();
  return c * mix(1., k, gNear);
}
`
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: 1, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 })
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, streetUniforms)
    s.vertexShader = 'varying vec3 vStreet, vStreetN;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvStreet = (modelMatrix * vec4(transformed, 1.)).xyz; vStreetN = objectNormal;')
    s.fragmentShader = `varying vec3 vStreet, vStreetN;
` + s.fragmentShader
      .replace('#include <common>', `#include <common>
${GROUND}
${MATERIALS}`)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
      float streetFar = smoothstep(250., 400., distance(vStreet, cameraPosition));
      if (streetFar > fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))))) discard;`)
      .replace('#include <color_fragment>', `#include <color_fragment>
      gP = vStreet.xz; gDx = dFdx(gP); gDy = dFdy(gP);
      vec3 streetD = fwidth(vStreet);
      gNear = 1. - smoothstep(35., 80., length(vViewPosition));
      if (gNear > 0.) diffuseColor.rgb = gStreetDetail(diffuseColor.rgb, streetD);`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor *= gRough;')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal - mat3(viewMatrix) * vec3(gSlope.x, 0., gSlope.y));')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      if (gSky > 0.) { vec3 V = normalize(vStreet - cameraPosition); totalEmissiveRadiance += mirror(reflect(V, vec3(0, 1, 0)), .8) * (.04 + .96 * pow(1. + min(V.y, 0.), 5.)) * .09 * gSky; }`)
  }
  // drawn before the terrain, which then skips the pixels under a sidewalk instead of working out their detail for nothing
  const s = streamTiles(ctx, 'streets', mesh => { mesh.renderOrder = -1; return mat }, 6, true)
  s.tiles.group.name = 'streets'
  return {
    name: 'streets', busy: s.busy,
    update() {
      // screen error = geometricError * pixels-per-radian / distance, so this target means "refine within RANGE metres" at any window size
      s.tiles.errorTarget = ERROR * ctx.renderer.domElement.height / (2 * Math.tan(ctx.camera.fov * Math.PI / 360)) / RANGE
      s.update()
    },
  }
}
export default make
