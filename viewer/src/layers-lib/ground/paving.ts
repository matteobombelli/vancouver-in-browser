import type { MeshStandardMaterial } from 'three'
import { GROUND, streetUniforms } from './detail'
import { CLASSES, classUniforms } from './classes'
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
/** Asphalt, concrete and paint up close, on what lies flat and what stands upright. `street`: fades out from 250 to 400 m, wears like the ground picture below it, and carries its kinds; otherwise (bridge decks) the colour tells paving and paint, and the rest stays plain. */
export function paving(mat: MeshStandardMaterial, street: boolean) {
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
      gStart(vStreet.xz); vec3 streetDx = dFdx(vStreet), streetDy = dFdy(vStreet);${street ? `
      float streetFar = smoothstep(250., 400., distance(vStreet, cameraPosition));
      if (streetFar > fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))))) discard;` : ''}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
      diffuseColor.a = 1.;${street ? ' diffuseColor.rgb *= gTone(gP);' : ''}
      gNear = 1. - smoothstep(35., 80., length(vViewPosition));
      int kind = ${street ? 'int(vColor.a * 255. + .5)' : 'gGuess(diffuseColor.rgb); if (vStreetN.y < -.5 || kind != K_ASPHALT && kind != K_SIDEWALK && kind != K_WHITE && kind != K_YELLOW) gNear = 0.'}; gRough = gGloss(kind);${street ? ' if (kind == K_WHITE || kind == K_YELLOW || kind == K_GREEN) { vec3 n = cross(streetDx, streetDy); if (n.y * n.y < .5 * dot(n, n)) discard; }' : ''} // no paint on a wall (gCut of terrain.ts)
      if (gNear > 0.) diffuseColor.rgb = gStreetDetail(diffuseColor.rgb, kind, streetDx, streetDy);`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor *= gRough;')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal - mat3(viewMatrix) * vec3(gSlope.x, 0., gSlope.y));')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      if (gSky > 0.) { vec3 V = normalize(vStreet - cameraPosition); totalEmissiveRadiance += mirror(reflect(V, vec3(0, 1, 0)), .8) * (.04 + .96 * pow(1. + min(V.y, 0.), 5.)) * .09 * gSky; }`)
  }
  mat.customProgramCacheKey = () => 'paving' + street
}
