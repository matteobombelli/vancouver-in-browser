import { MathUtils, Mesh, MeshBasicMaterial, PlaneGeometry, Vector3, Vector4 } from 'three'
import type { LayerFactory } from '../core/types'
import { air, DAY, day } from '../core/day'
import { weather } from '../core/weather'
import { streamTiles } from '../core/tileset'
import { look, sunAt } from '../layers-lib/sky/light'
import { still as shared } from '../layers-lib/ground/still'
const SEA = [-25000, -25000, 45000, 35000], CELL = 2500 // west, north, east, south edge in the world: out to Surrey and the strait south of it
// uDayTop + uDayLow under the high sun of 15.2 h (linear): daylight is measured against it
const NOON = new Vector3(.588, .854, 1.253)
const smooth = MathUtils.smoothstep
// The ways the two sets of ripples run in a west wind (world x, z), 28 degrees to either side of it: fair weather and rain blow along nearly the same line here, so only the sign changes. Their speeds are those of real waves as long (1 m and .42 m), m/s
const RUN = ['.990, -.139', '.669, .743'], WAY = RUN.map(s => s.split(',').map(Number)), PACE = [1.25, .81]
const make: LayerFactory = async ctx => {
  const index: { level: number } = await (await fetch('/tiles/water/index.json')).json()
  const u = {
    ...day.u, ...shared, uRain: weather.u.uRain, uTime: day.u.uDayTime,
    uRipple: { value: new Vector4(0, 0, 0, 1) }, // how far the ripples of 50 and of 21 cm have run (m), how steep they are, and how much rougher than in fair weather all larger waves are
    uSun: { value: new Vector3() },   // towards the true sun, never quite below the horizon
    uGlint: { value: new Vector3() }, // colour of its sparkle; black once set
  }
  // Unlit: the sea is mostly reflection, and real water barely shows the shadows of buildings.
  const water = (pond: boolean) => { const mat = new MeshBasicMaterial({ vertexColors: pond }); if (pond) mat.defines = { POND: '' }; mat.customProgramCacheKey = () => pond ? 'pond' : 'sea'; mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, u)
    s.vertexShader = 'varying vec2 vSea; varying float vLevel;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n{ vec3 p = (modelMatrix * vec4(position, 1.)).xyz; vSea = p.xz; vLevel = p.y; }')
    s.fragmentShader = `varying vec2 vSea; varying float vLevel; uniform float uTime, uEvening, uMoon, uRain, uGrey; uniform vec3 uSun, uGlint, uLit; uniform vec4 uRipple;
#define DAY_AT vec3(vSea.x, vLevel, vSea.y)
#define DAY_AFLOAT
${DAY}
float hash(ivec2 p) { uvec2 q = uvec2(p) * uvec2(1597334673u, 3812015801u); return float((q.x ^ q.y) * 1597334673u) * (1. / 4294967295.); }
// slope (d/dx, d/dz) of smooth value noise
vec2 slope(vec2 p) { ivec2 i = ivec2(floor(p)); vec2 f = fract(p), t = f * f * (3. - 2. * f), dt = 6. * f * (1. - f);
  float a = hash(i), b = hash(i + ivec2(1, 0)), c = hash(i + ivec2(0, 1)), d = hash(i + ivec2(1, 1));
  return dt * (vec2(b - a, c - a) + (a - b - c + d) * t.yx); }
// the same for ripples of one size, with long crests: how they run, how far they have come, all in metres
vec2 ripple(vec2 way, float size, float gone) { mat2 A = mat2(way.x, -way.y * .55, way.y, way.x * .55); return slope(A * vSea / size - vec2(gone / size, 0.)) * A; }
// one twinkling point per cell, in a fraction of the cells
float glint(vec2 q, float chance) { ivec2 i = ivec2(floor(q)); float t = uTime * 1.3 + hash(i), n = floor(t);
  ivec2 j = i + ivec2(int(n) * 37, int(n) * 91);
  vec2 o = vec2(hash(j + 11), hash(j + 23)) * .4 + .3;
  float b = hash(j + 41); return step(hash(j), chance) * (1. - smoothstep(.1, .5, length(fract(q) - o))) * sin(3.14159 * (t - n)) * (.25 + .75 * b * b); }
` + s.fragmentShader.replace('#include <opaque_fragment>', `
      vec2 dx = dFdx(vSea), dz = dFdy(vSea);
      float px = max(length(abs(dx) + abs(dz)), 1e-3), lost = 0.; vec2 g = vec2(0.);
      mat2 R = mat2(.8, .6, -.6, .8), M = mat2(1.), M0 = mat2(.6, -.8, .8, .6);
      // wind patches: slicks (0) and ruffled water (1), on two scales
      float ruffle = clamp(.5 + 1.3 * slope(R * vSea / 190. + uTime * .004).x + 1.1 * slope(vSea / 670.).y, 0., 1.);
      float len = 23., amp = .045 * uRipple.w, steep = uRipple.z * (.45 + .8 * ruffle);
#ifdef POND
      float rapid = vColor.a > .75 ? clamp((1. - vColor.a) * 4.25, 0., 1.) : 0.; // a river, the steeper the wilder
      len = 7.; amp = vColor.a > .75 ? .016 + .05 * rapid : .009; steep *= vColor.a > .75 ? .35 + .65 * rapid : .3; // sheltered
#endif
      for (int k = 0; k < 5; k++) {
        float keep = 1. - smoothstep(.12, .45, px / len);
        if (keep > 0.) g += keep * amp * (.55 + .45 * ruffle) * (transpose(M) * slope(M * vSea / len + vec2(.35, .2) * uTime * (1. + float(k) * .35) + float(k) * 17.3));
        lost += (1. - keep) * amp * amp;
        M = R * M; len *= .47; amp *= .93;
      }
      // near the eye small ripples as well, or it looks like oil: two sizes that cross and pass each other, gone before they get finer than the pixels
      if (px < .18) g += steep * ((1. - smoothstep(.1, .36, px / .5)) * ripple(vec2(${RUN[0]}), .5, uRipple.x) + (1. - smoothstep(.1, .36, px / .21)) * ripple(vec2(${RUN[1]}), .21, uRipple.y));
      if (uRain > .002 && px < .04) for (int k = 0; k < 3; k++) { // rings where drops fall
        float size = .42 - .1 * float(k); vec2 q = vSea / size + float(k) * 13.7; ivec2 i = ivec2(floor(q)); float t = uTime * (1.2 + .3 * float(k)) + hash(i + k * 7) * 9., n = floor(t); ivec2 j = i + ivec2(int(n) * 37, int(n) * 91); if (hash(j) > .15 + 1.4 * sqrt(uRain)) continue;
        t -= n; vec2 o = fract(q) - .5 - .36 * (vec2(hash(j + 11), hash(j + 23)) - .5); float r = length(o), a = clamp((r - .33 * t) * size / .015, -3.14, 3.14);
        g += o / max(r, .01) * sin(a) * (1. - t) * (1. - t) * smoothstep(.5, .4, r) * .3 * smoothstep(.04, .008, px);
      }
      vec3 wn = normalize(vec3(-g.x, 1., -g.y));
      vec3 V = normalize(cameraPosition - vec3(vSea.x, vLevel, vSea.y)), r = reflect(-V, wn);
      // waves hidden behind one another keep the far sea from turning into a mirror
      float F = .03 + .97 * pow(1. - clamp(dot(wn, V), .13, 1.), 5.);
      // the sky as it is, clouds and sunset too; waves lift what they mirror off the horizon. By day a little deeper blue than the sky's own picture
      vec3 m = skyMirror(vec3(r.x, abs(r.y) * .9 + .025 + .05 * ruffle, r.z));
      float dull = sqrt(uRain) * .7; if (dull > 0.) m = mix(m, skyMirror(normalize(vec3(r.x, .45, r.z))), dull); // drops roughen it: no clear picture any more
      vec3 grey = vec3(dot(m, vec3(.3, .6, .1))); m = max(mix(grey, m, 1.65), 0.);
      vec3 sky = mix(m * vec3(.62, .72, .84), m * mix(vec3(.68, .78, .92), vec3(.92), smoothstep(.6, 1., uEvening)) + vec3(.0022, .0058, .015) * uMoon, uEvening);
      if (uGrey > 0.) sky = mix(sky, mix(grey, m, .15) * vec3(.72, .765, .775), uGrey); // under cloud the sea is as grey as the sky
      // near the eye: the shore and its buildings as well, drawn out downwards by the waves. By day as blue as the open water: the sky behind them is paler than the real one. Close by no wave mirrors the foot of the shore: it would be there twice, as a bright rim
      float d = distance(cameraPosition, vec3(vSea.x, vLevel, vSea.y)), shore = clamp((550. - d) / 350., 0., 1.) * clamp((80. - cameraPosition.y + vLevel) / 40., 0., 1.) * exp(-(uAir.x + uAir.y) * uAir.w * 220.); // what fog hides is not mirrored either
      if (shore > 0.) sky = mix(sky, mirror(normalize(vec3(r.x, sqrt(r.y * r.y + .4 * V.y * V.y) * .7 + .02, r.z)), .22 + .4 * dull) * mix(mix(vec3(.62, .77, .91), vec3(.77, .85, .86), uGrey), vec3(.82, .88, .94) * (1. - .3 * uDayNight), smoothstep(.6, 1., uEvening)), shore * (1. - .35 * ruffle));
      vec3 body = vec3(.009, .026, .034) * uLit * (1. + .25 * ruffle);
#ifdef POND
      body = vColor.rgb * (vColor.a > .75 ? .16 : .75) * uLit;
#endif
      vec3 col = mix(body, sky, F) * (1.07 - .14 * ruffle);
#ifdef POND
      if (rapid > .02) { // white water: torn patches that churn in place, finer ones only near by
        vec2 q = vSea + .5 * slope(vSea / 3. + uTime * .3); float f = .5 + .28 * slope(q / 2.3 + vec2(uTime * .5, 0.)).x + .22 * slope(R * q / .9 - vec2(0., uTime * .8)).y * (1. - smoothstep(.2, .6, px)) + .14 * slope(M0 * q / .35 + uTime).x * (1. - smoothstep(.08, .25, px));
        col = mix(col, vec3(.5, .54, .54) * uLit, smoothstep(1.02 - .8 * rapid, 1.5 - .8 * rapid, f + .25) * .85);
      }
#endif
#ifdef POND
      if (vColor.a < .25) { outgoingLight = vColor.rgb * .8 * uLit + vColor.rgb * lampLight(vec3(vSea.x, vLevel, vSea.y)); } else {
#endif
      float area = sqrt(length(dx) * length(dz)), l = log2(max(area * 2., .1)), s0 = exp2(floor(l));
      // sun or moon (one is gone long before the other comes): the slope a facet needs to mirror it into the eye, less the slope of the waves we can see. The moon's path is narrower and broken
      bool moon = uMoon > 0.;
      if (moon || uGlint.r > 0.) {
        vec3 to = moon ? uDaySun : uSun, h = normalize(V + to); vec2 need = -h.xz / h.y - g, a = normalize(to.xz);
        float low = moon ? 0. : 1. - smoothstep(.05, .4, uSun.y); vec4 wide = moon ? vec4(.012, .5, .0008, .08) : vec4(.022 + .06 * low, 1., .0035, .5);
        vec2 e = vec2(dot(need, a) / sqrt(wide.x + wide.y * lost), dot(need, vec2(-a.y, a.x)) / sqrt(wide.z + wide.w * lost));
        float D = exp(-.5 * dot(e, e)); if (!moon) D *= .45 + .55 * ruffle;
        if (D > .002) {
          // glints sized to about two pixels, cross-faded between powers of two so they never swim or repeat
          float chance = (moon ? .6 : .75) * D, spark = mix(glint(vSea / s0, chance), glint(R * vSea / (2. * s0), chance), fract(l));
          col += moon ? vec3(.3, .45, .75) * uMoon * (.7 * spark + .045 * D * (.4 + .6 * ruffle)) : uGlint * (2.8 * spark + .22 * D * D + .35 * low * D);
        }
      }
      outgoingLight = col;
#ifdef POND
      diffuseColor.a = 1.; }
#endif
      #include <opaque_fragment>`)
  }; return mat }
  const sea = new Mesh(new PlaneGeometry(SEA[2] - SEA[0], SEA[3] - SEA[1], (SEA[2] - SEA[0]) / CELL, (SEA[3] - SEA[1]) / CELL).rotateX(-Math.PI / 2), water(false))
  sea.position.set((SEA[0] + SEA[2]) / 2, index.level, (SEA[1] + SEA[3]) / 2); ctx.scene.add(sea)
  const ponds = streamTiles(ctx, 'ponds', () => still), still = water(true)
  const sun = new Vector3()
  let hour = NaN, lost = 0
  function relight() {
    hour = day.hour; lost = look.lost // what cloud and fog take of the sun
    const el = sunAt(hour, sun)
    u.uSun.value.copy(sun).setY(Math.max(sun.y, .03)).normalize()
    u.uGlint.value.set(1, .34, .07).lerp(sun.set(1, .82, .54), smooth(el, 1, 25)).multiplyScalar(smooth(el, -.8, 2.5) * (1 - lost) ** 2)
    u.uEvening.value = 1 - smooth(el, 9, 28)
    u.uMoon.value = smooth(-el, 3.5, 10) * (1 - lost)
  }
  return {
    name: 'water', busy: ponds.busy,
    update(dt) {
      ponds.update()
      const w = weather.u.uWind.value, blows = w.length(), r = u.uRipple.value, on = (i: number) => dt * PACE[i] * (w.x * WAY[i][0] + w.y * WAY[i][1]) / (blows + .3)
      r.set(r.x + on(0), r.y + on(1), .045 + .036 * Math.min(blows, 8), .6 + .4 * Math.min(blows / 3, 2.5))
      if (day.hour !== hour || look.lost !== lost) relight(); u.uGrey.value = Math.max(look.over, Math.min(air.low.y * 60, 1)) /* in fog too */
      u.uLit.value.addVectors(day.u.uDayTop.value, day.u.uDayLow.value).divide(NOON) // the sky layer has set these by now
    },
  }
}
export default make
