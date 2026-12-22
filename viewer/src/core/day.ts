import { DataTexture, HalfFloatType, LinearMipmapLinearFilter, ShaderChunk, Vector3, Vector4, WebGLCubeRenderTarget, type Material, type Texture } from 'three'
import { SURF, surfaceUniforms } from './surfaces'
/** Time of day and its light, shared by every layer. The HUD sets `hour` and `speed`; layers/sky.ts reads them and writes the uniforms;
 *  layers/lamps.ts fills the lamp maps. Everyone else only reads. Exposure stays 1: night is made by dimming the lights. */
// What a face looking down sees is light off the streets: grey, barely warm. The warm ground colour stays for walls (half ground), so shade on them is no colder.
const mixed = 'vec3 irradiance = mix( hemiLight.groundColor, hemiLight.skyColor, hemiDiffuseWeight );'
if (!ShaderChunk.lights_pars_begin.includes(mixed)) console.error('day.ts: hemisphere light chunk has changed')
ShaderChunk.lights_pars_begin = ShaderChunk.lights_pars_begin.replace(mixed,
  'vec3 street = mix( hemiLight.groundColor, dot( hemiLight.groundColor, vec3( .2126, .7152, .0722 ) ) * vec3( 1.02, .995, .97 ), smoothstep( 0., .7, -dotNL ) );\n\t\tvec3 irradiance = mix( street, hemiLight.skyColor, hemiDiffuseWeight );')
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
    uDaySky: { value: cityCube.texture as Texture },      // the sky alone, for far water: the towers next to the camera are not what it mirrors
    uDayCityOld: { value: cityCube.texture as Texture }, // the cube before this one, while they cross over
    uDayCityMix: { value: 1 },                       // 0 = old, 1 = uDayCity alone
    uDayLamp: { value: black as Texture },           // round the camera, repeating, north up: r = lamp light, g = warmth, b = ground height / 200 m
    uDayLampBox: { value: new Vector4(0, 0, -1e6, 0) }, // world x, z of the middle of what it holds, half its width in metres, 1 / metres per repeat
    uDayLampFar: { value: black as Texture },        // the same for the whole city, coarse
    uDayLampFarBox: { value: new Vector4() },        // world x of its west edge, world z of its north edge, 1 / width, 1 / depth
  },
  tick(dt: number) { day.u.uDayTime.value = (day.u.uDayTime.value + dt) % 3600; day.hour = (day.hour + day.speed * dt + 24) % 24 },
}
/** GLSL for a shader of your own; also assign `day.u` to its uniforms. Standard materials get all this from share(). */
export const DAY = /* glsl */`
uniform float uDayTime, uDayNight; uniform vec3 uDaySun, uDayTop, uDayLow; uniform vec4 uDayLampBox, uDayLampFarBox; uniform samplerCube uDayCity, uDayCityOld, uDaySky; uniform float uDayCityMix; uniform sampler2D uDayLamp, uDayLampFar;
/** Street-lamp light arriving at a world position (multiply by the surface colour). Black by day. */
vec3 lampLight(vec3 p) {
  if (uDayNight < .01) return vec3(0.);
  vec2 d = abs(p.xz - uDayLampBox.xy); float coarse = clamp((max(d.x, d.y) - uDayLampBox.z) * .01 + 1., 0., 1.); // over the near map's last 100 m
  vec3 t = vec3(0.);
  if (coarse < 1.) t = textureLod(uDayLamp, p.xz * uDayLampBox.w, 0.).rgb;
  if (coarse > 0.) t = mix(t, texture(uDayLampFar, (p.xz - uDayLampFarBox.xy) * uDayLampFarBox.zw).rgb, coarse); // its rim is black
  return mix(vec3(1., .93, .82), vec3(1., .6, .26), t.g) * t.r * uDayNight * (1. - smoothstep(4., 14., p.y - t.b * 200.));
}
/** The sky alone in a world direction. */
vec3 skyMirror(vec3 dir) { return texture(uDaySky, dir).rgb; }
/** What a mirror sees in a world direction; blur 0 = sharp. */
vec3 mirror(vec3 dir, float blur) {
  vec3 c = textureLod(uDayCity, dir, blur * 6.).rgb;
  return uDayCityMix < 1. ? mix(textureLod(uDayCityOld, dir, blur * 6.).rgb, c, uDayCityMix) : c;
}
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
    s.fragmentShader = 'varying vec3 vDay;\n' + DAY + SURF + s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n// pale paving under a lamp glared next to the road: take a quarter off pale things\ntotalEmissiveRadiance += diffuseColor.rgb * lampLight(vDay) * (1. - .25 * smoothstep(.15, .35, dot(diffuseColor.rgb, vec3(.3, .6, .1))));')
  }
  return m
}
