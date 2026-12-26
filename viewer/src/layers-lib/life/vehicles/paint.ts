import { DoubleSide, MeshBasicMaterial, MeshStandardMaterial } from 'three'
import { day, share } from '../../../core/day'
import { weather } from '../../../core/weather'
/** Under names of their own, whatever others call them in the same shader. */ export const skies = { uBodyWet: weather.u.uWet, uBodySnow: weather.u.uLying }
export const uReach = { value: 900 }, FADE = `transformed *= 1. - smoothstep(uReach * .83, uReach, distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz));`
/** What paint, glass and rubber look like. `own`: something of its own for each vehicle, so that the dirt differs. `still`: it has stood there all day, and snow lies on it. Give it `skies` too. */
export const bodywork = (fragment: string, own = 'vDay.xx', still = false, /** drawn only beyond 100 m: no door gaps, no dust */ far = false) => 'uniform float uBodyWet, uBodySnow; varying float vPart, vTop; varying vec4 vModel; varying vec3 vDoor;\n' + fragment
      .replace('#include <color_fragment>', far ? '#include <color_fragment>' : `#include <color_fragment>
if (vPart < .5 && abs(vModel.w) > .6 && vDoor.x < 50. && vModel.y > .42 && vModel.y < 1.25) {   // door gaps
  float d = min(abs(vModel.z - vDoor.x), min(abs(vModel.z - vDoor.y), abs(vModel.z - vDoor.z))), px = max(fwidth(vModel.z), 1e-4);
  diffuseColor.rgb *= 1. - .75 * RAMP(.004 + px, .004, d) * min(1., .014 / px);
}
if (vPart < .5 && vDoor.x < 50. && vTop > .55 && vModel.z < vDoor.x - .12) { // and round the bonnet
  float x = abs(vModel.x), d = min(abs(x - .7), abs(vModel.z - vDoor.x + .3)), px = max(max(fwidth(x), fwidth(vModel.z)), 1e-4); if (x < .71 && vModel.z < vDoor.x - .28) diffuseColor.rgb *= 1. - .6 * RAMP(.003 + px, .003, d) * min(1., .01 / px);
}
{ float near = RAMP(25., 12., distance(vDay, cameraPosition)), low = RAMP(.75, .2, vModel.y); // road dust along the sills and wheels
  if (near > 0. && vDoor.x < 50. && low > 0.) diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.16, .15, .135), near * low * (vPart > .5 ? .35 : 1.) * (.1 + .35 * RAMP(.4, .9, wear(vModel.zy * 1.7 + ${own}).x))); }`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
float isGlass = step(.5, vPart) * step(vPart, 1.5), isPaint = step(vPart, .5);
roughnessFactor = isGlass > .5 ? .06 : isPaint > .5 ? .26 : vPart > 5.5 ? .35 : .75; roughnessFactor *= 1. - .45 * uBodyWet; float snowed = 0.;`)
      .replace('#include <normal_fragment_maps>', still ? `#include <normal_fragment_maps>
if (uBodySnow > .01) { // on whatever faces up, thinner towards the edges; it slides off glass sooner
  float rough = ${far ? '.15' : 'wear(vDay.xz * 1.3).x * .3'}; snowed = RAMP(.63 + rough, .79 + rough * .6, inverseTransformDirection(normal, viewMatrix).y + isGlass * -.06 + uBodySnow * .22) * RAMP(.03, .3, uBodySnow);
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.8, .83, .88), snowed); roughnessFactor = mix(roughnessFactor, .95, snowed); metalnessFactor *= 1. - snowed; }` : '#include <normal_fragment_maps>')
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nif (vPart > 1.5 && vPart < 2.5) material.specularColorBlended *= .3; // black rubber and plastic')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
{ vec3 wn = inverseTransformDirection(normal, viewMatrix), wv = normalize(vDay - cameraPosition), rv = reflect(wv, wn);
  float fres = 1. - clamp(dot(-wv, wn), 0., 1.); fres *= fres * fres;
  // the clear coat: a sharp reflection of the sky and street, brightest at grazing angles
  totalEmissiveRadiance += mirror(rv, isGlass > .5 ? .05 : .16 - .09 * uBodyWet) * (isGlass * (.14 + .7 * fres) + isPaint * (.07 + .6 * fres) * (.45 + .55 * RAMP(-.1, .35, rv.y))) * (1. - .85 * uDayNight) * (1. + .5 * uBodyWet) * (1. - snowed); }`)
/** `far`: the one instanced distant shape; otherwise the batch of near models. Parked: no lamp is lit. */
export function material(far: boolean) {
  const m = new MeshStandardMaterial({ vertexColors: true, roughness: .35, metalness: .15, side: DoubleSide })
  m.onBeforeCompile = s => {
    s.uniforms.uReach = uReach; Object.assign(s.uniforms, skies)
    s.vertexShader = `uniform float uReach; attribute float aPart; varying float vPart; varying vec4 vModel; varying float vTop; varying vec3 vDoor;
${far ? 'attribute vec4 aDim, aCab;' : 'attribute vec3 aDoor;'}\n` + s.vertexShader
      .replace('#include <color_vertex>', far ? '#include <color_vertex>\nif (aPart > .5) vColor.rgb = color; vPart = aPart; vTop = 0.; vModel = vec4(0.); vDoor = vec3(99.);' : `#include <color_vertex>
{ vec4 c = getBatchingColor(getIndirectIndex(gl_DrawID)); vColor = vec4(aPart > .5 ? color : c.rgb, 1.); }
vPart = aPart; vTop = normal.y; vModel = vec4(position, normal.x); vDoor = aDoor;`)
      .replace('#include <begin_vertex>', far ? `#include <begin_vertex>
{ float belt = abs(aDim.z), zi = position.z, L = aDim.w;
  float z = zi < 1. ? mix(-.5, aCab.x, zi) : zi < 2. ? mix(aCab.x, aCab.y, zi - 1.) : zi < 3. ? mix(aCab.y, aCab.z, zi - 2.) : zi < 4. ? mix(aCab.z, aCab.w, zi - 3.) : mix(aCab.w, .5, zi - 4.);
  if (aPart > 1.5 && aPart < 2.5) z = (zi < 2. ? -.31 : .31) + (fract(zi) - .5) * .17;
  if (zi > 4.99) z = .5 + (zi - 5.) * .002; if (zi < 0.) z = -.502;
  float y = position.y < 0. ? 0. : position.y < 1. ? mix(.28, belt, position.y) : mix(belt, aDim.y, position.y - 1.);
  transformed = vec3(position.x * aDim.x * .5, y, z * L);
  if (aDim.z < 0. && aPart > .5 && aPart < 1.5) vColor.rgb = instanceColor.rgb; }
${FADE}` : '#include <begin_vertex>')
    // share() only knows instances; the batch has to say where its vertices are
    if (!far) s.vertexShader = s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvDay = (modelMatrix * (batchingMatrix * vec4(transformed, 1.))).xyz;')
    s.fragmentShader = bodywork(s.fragmentShader, undefined, true, far)
  }
  m.customProgramCacheKey = () => 'cars' + far
  return share(m)
}

/** Soft dark patch under each vehicle, drawn out away from the sun as far as its height throws it. */
export function shadowMaterial() {
  const m = new MeshBasicMaterial({ color: 0x000000, transparent: true, depthWrite: false })
  m.onBeforeCompile = s => {
    s.uniforms.uDaySun = day.u.uDaySun; s.uniforms.uDayNight = day.u.uDayNight
    s.vertexShader = 'uniform vec3 uDaySun; uniform float uDayNight; varying vec2 vQ; varying float vFade;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
{ vec3 a = instanceMatrix[0].xyz, c = instanceMatrix[2].xyz;
  vec2 cast_ = -uDaySun.xz / max(uDaySun.y, .35) * length(instanceMatrix[1].xyz) * .5 * (1. - uDayNight);
  vec2 local = vec2(dot(a.xz, cast_) / dot(a, a), dot(c.xz, cast_) / dot(c, c));
  vQ = position.xz * 2.;
  if (dot(position.xz, local) > 0.) transformed.xz += local * min(1., 2.5 * dot(position.xz, local) / length(local));
  vFade = 1. - smoothstep(350., 500., distance(cameraPosition, instanceMatrix[3].xyz)); }`)
    s.fragmentShader = 'varying vec2 vQ; varying float vFade;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `#include <opaque_fragment>
{ vec2 q = max(abs(vQ) - vec2(.45, .62), 0.) / vec2(.55, .38); gl_FragColor.a = .62 * vFade * (1. - smoothstep(0., 1., length(q))); }`)
  }
  return m
}
