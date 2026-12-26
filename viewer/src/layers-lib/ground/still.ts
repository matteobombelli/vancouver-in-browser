import { Vector3 } from 'three'
/** What the light does to water: set by layers/water.ts, used by the ground too, where it stands in a pond. */
export const still = {
  uLit: { value: new Vector3() }, // daylight on the water, 1 = mid-afternoon
  uEvening: { value: 0 },         // 0 = the plain daytime sky, 1 = mirror the sky as it is now
  uMoon: { value: 0 }, uGrey: { value: 0 },
}
/** The ground's triangles are metres wide, so between the bed of a pond and its bank they come up through the water in teeth. Within the pond's outline they are drawn as the water would be: what one sees is the outline.
 *  Goes after CLASSES; run gGround first, which looks the four squares round the place up. gPondAt(picture colour) -> how much of a pond the ground is here; no other kind is as blue-green as a pond. */
export const STILL = /* glsl */`
uniform vec3 uLit; uniform float uEvening, uMoon, uGrey; float gPond = 0.;
float gPondAt(vec3 c) {
  float far = gRamp(.75, .67, c.r / max(c.g, .001)) * gRamp(.87, .95, c.b / max(c.g, .001)), px = max(length(gDx), length(gDy)); if (px > .7 || gFour.x < 0) return far;
  vec2 f = gPart; vec4 k = vec4(equal(gFour, ivec4(K_POND)));
  return mix(clamp((mix(mix(k.x, k.y, f.x), mix(k.z, k.w, f.x), f.y) - .5) / min(1., .1 + px * 4.) + .5, 0., 1.), far, gRamp(.4, .7, px));
}`
/** Goes into main(), where the light of the sky is known: the same water as in layers/water.ts, without waves. And the faint shine of a dry road (gSky), as both ask the same picture of the city. */
export const STILL_LIGHT = /* glsl */`
if (gPond > 0. || gSky > 0.) {
  vec3 V = normalize(cameraPosition - vGround), r = vec3(-V.x, V.y, -V.z), city = vec3(0); bool wet = gPond > 0.;
  float shore = wet ? gRamp(550., 200., length(vViewPosition)) * gRamp(80., 40., cameraPosition.y - vGround.y) * .8 : 1.;
  if (shore > 0.) city = mirror(wet ? normalize(vec3(r.x, abs(r.y) * .8 + .02, r.z)) : r, wet ? .22 : .8);
  if (!wet) totalEmissiveRadiance += city * (.04 + .96 * pow(1. - max(V.y, 0.), 5.)) * .09 * gSky;
  else {
  diffuseColor.rgb *= 1. - gPond; // the snow that has just been laid on it as well
  float F = .03 + .97 * pow(1. - clamp(V.y, .13, 1.), 5.);
  vec3 m = textureLod(uDaySky, vec3(r.x, abs(r.y) * .9 + .05, r.z), 0.).rgb, grey = vec3(dot(m, vec3(.3, .6, .1))); m = max(mix(grey, m, 1.65), 0.);
  vec3 sky = mix(m * vec3(.62, .72, .84), m * mix(vec3(.68, .78, .92), vec3(.92), smoothstep(.6, 1., uEvening)) + vec3(.0022, .0058, .015) * uMoon, uEvening); if (uGrey > 0.) sky = mix(sky, mix(grey, m, .15) * vec3(.72, .765, .775), uGrey);
  if (shore > 0.) sky = mix(sky, city * mix(mix(vec3(.62, .77, .91), vec3(.77, .85, .86), uGrey), vec3(.82, .88, .94) * (1. - .3 * uDayNight), smoothstep(.6, 1., uEvening)), shore);
  totalEmissiveRadiance += gPond * mix(vec3(.0188, .0464, .0414) * uLit, sky, F);
  }
}`
