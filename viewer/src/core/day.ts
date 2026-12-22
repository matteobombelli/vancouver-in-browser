import { DataTexture, HalfFloatType, LinearMipmapLinearFilter, Vector3, WebGLCubeRenderTarget, type Material, type Texture } from 'three'
import { SURF, surfaceUniforms } from './surfaces'
/** Time of day and its light, shared by every layer. The HUD sets `hour` and `speed`; layers/sky.ts reads them and writes the uniforms;
 *  layers/lamps.ts fills the lamp map. Everyone else only reads. Exposure stays 1: night is made by dimming the lights. */
export const cityCube = new WebGLCubeRenderTarget(128, { type: HalfFloatType, generateMipmaps: true, minFilter: LinearMipmapLinearFilter })
const black = new DataTexture(new Uint8Array(4)); black.needsUpdate = true
export const day = {
  /** Local clock time, 0..24, on 22 September. */ hour: +(new URLSearchParams(location.search).get('hour') ?? 15.2),
  /** City hours per real second; 0 = the clock stands still. */ speed: 0,
  /** Add 1 whenever something that casts a shadow appeared or left; the sky layer then redraws the shadows. */ shadows: 0,
  u: {
    uDayTime: { value: 0 },                          // seconds, for animation
    uDayNight: { value: 0 },                         // 0 = day, 1 = lamps and windows fully on
    uDaySun: { value: new Vector3(0, 1, 0) },        // towards the sun, or the moon at night: always where the shadows come from
    uDayTop: { value: new Vector3(.08, .22, .5) },   // sky colour straight up, linear
    uDayLow: { value: new Vector3(.5, .63, .75) },   // sky colour at the horizon, linear
    uDayCity: { value: cityCube.texture as Texture },// what glass mirrors, linear, blurrier in higher mips
    uDayLamp: { value: black as Texture },           // from above, north up: r = lamp light, g = warmth, b = ground height / 200 m
    uDayLampBox: { value: new Vector3(0, 0, 1) },    // world x of its west edge, world z of its north edge, size in metres
  },
  tick(dt: number) { day.u.uDayTime.value = (day.u.uDayTime.value + dt) % 3600; day.hour = (day.hour + day.speed * dt + 24) % 24 },
}
/** GLSL for a shader of your own; also assign `day.u` to its uniforms. Standard materials get all this from share(). */
export const DAY = /* glsl */`
uniform float uDayTime, uDayNight; uniform vec3 uDaySun, uDayTop, uDayLow, uDayLampBox; uniform samplerCube uDayCity; uniform sampler2D uDayLamp;
/** Street-lamp light arriving at a world position (multiply by the surface colour). Black by day. */
vec3 lampLight(vec3 p) {
  if (uDayNight < .01) return vec3(0.);
  vec2 q = (p.xz - uDayLampBox.xy) / uDayLampBox.z; if (q.x < 0. || q.y < 0. || q.x > 1. || q.y > 1.) return vec3(0.);
  vec3 t = textureLod(uDayLamp, q, 0.).rgb;
  return mix(vec3(1., .93, .82), vec3(1., .6, .26), t.g) * t.r * uDayNight * (1. - smoothstep(4., 14., p.y - t.b * 200.));
}
/** What a mirror sees in a world direction; blur 0 = sharp. */
vec3 mirror(vec3 dir, float blur) { return textureLod(uDayCity, dir, blur * 6.).rgb; }
`
/** Give a standard material the world position `vDay`, lampLight(), mirror(), surf() and light from the street lamps. Call it last, after setting onBeforeCompile. */
export function share<T extends Material>(m: T): T {
  if (m.userData.shared || !(m as any).isMeshStandardMaterial) return m
  const before = m.onBeforeCompile, key = m.customProgramCacheKey() // three's default key is the source of onBeforeCompile, which would now be the same for all
  m.userData.shared = true; m.customProgramCacheKey = () => 'share ' + key
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r); Object.assign(s.uniforms, day.u, surfaceUniforms)
    s.vertexShader = 'varying vec3 vDay;\n' + s.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
{ vec4 p = vec4(transformed, 1.);
#ifdef USE_INSTANCING
  p = instanceMatrix * p;
#endif
  vDay = (modelMatrix * p).xyz; }`)
    s.fragmentShader = 'varying vec3 vDay;\n' + DAY + SURF + s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * lampLight(vDay);')
  }
  return m
}
