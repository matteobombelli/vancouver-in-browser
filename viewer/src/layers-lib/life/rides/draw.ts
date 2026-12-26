import { AdditiveBlending, CanvasTexture, Color, DoubleSide, MeshDepthMaterial, MeshStandardMaterial, ShaderMaterial, SRGBColorSpace, type Material } from 'three'
import { AIR, airUniforms, day, share } from '../../../core/day'
import { wetUniforms } from '../../weather/wet'
import { BOAT, CARS, IDS } from './course'
import { PART as A } from './kit'
/** The materials of all that runs on fixed courses. A body's look (4 numbers in the batch's colour texture): paint and trim as 24-bit colours, a moving part (doors of trains and the SeaBus: 0..1 open, minus = left; a yacht: angle of its boom, and 4 x 0..20 = how far its sails are down; aircraft: 1 = the propeller turns), and ID + 32 * lights (1 ahead, 2 behind) + 128 * a number of its own (0-255) + 32768 * the row of the sign on its front. */
/** Aircraft (layers/planes.ts): height of the body's axis, its radius, half its length. */
const AXIS = [[3.75, 1.98, 18.8], [5.35, 2.95, 31.4], [2.42, 1.35, 16.4], [2.35, .78, 6.4]]
const vec = (v: number[]) => `float[${v.length}](${v.map(x => x.toFixed(2)).join()})`, table = (n: string, t: number[][]) => `const vec4 ${n}[${t.length}] = vec4[${t.length}](${t.map(v => `vec4(${v.map(x => x.toFixed(3)).join()})`).join()});`
/** 0..1: how much rain, fog or low sight calls for lamps by day. 0 in fair weather. */
export const gloom = { value: 0 }
/** Destinations as light spots on black, one row each. */
const ROWS = 16
export function board(signs: string[]) {
  const c = document.createElement('canvas'); c.width = 512; c.height = ROWS * 64; const g = c.getContext('2d')!; g.fillStyle = '#000'; g.fillRect(0, 0, 512, c.height); g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '600 46px "Arial Narrow", Arial, sans-serif'; signs.forEach((s, i) => g.fillText(s, 256, i * 64 + 34, 496))
  const t = new CanvasTexture(c); t.flipY = false; t.anisotropy = 4; return t
}
/** Passengers from in front, side by side, FOLK - 1 of them and at last the back of a seat, each .62 m wide, from .26 m above the shoulders to 1.6 m below. Painted here, once: the shader that worked them out for every pixel took a second to build. */
const FOLK = 16
function passengers() {
  const W = 96, K = W / .62, c = document.createElement('canvas'); c.width = FOLK * W; c.height = Math.round(1.86 * K); const g = c.getContext('2d')!, ink = new Color(), paint = (v: number[], k = 1) => ink.setRGB(v[0] * k, v[1] * k, v[2] * k).getStyle(), mix = (a: number[], b: number[], t: number) => a.map((x, i) => x + (b[i] - x) * t)
  for (let i = 0; i < FOLK; i++) {
    const r = (n: number) => { const x = Math.sin(i * 12.9898 + n * 78.233) * 43758.5453; return x - Math.floor(x) }, egg = (x: number, y: number, a: number, b: number) => { g.beginPath(); g.ellipse(x, y, a, b, 0, 0, 7); g.fill() }
    g.setTransform(K, 0, 0, -K, (i + .5) * W, .26 * K); g.globalAlpha = 1 // metres, up is up
    if (i === FOLK - 1) { g.fillStyle = paint([.035, .07, .17]); g.beginPath(); g.roundRect(-.258, -.82, .516, .68, .05); g.fill(); continue }
    const skin = mix([.62, .41, .3], [.13, .065, .04], r(2) ** 1.6), hair = mix([.014, .011, .009], [.27, .18, .1], r(3) ** 2.5), turn = r(11) * 2 - 1, wear = [[.03, .05, .13], [.04, .04, .04], [.24, .25, .27], [.13, .15, .08], [.24, .035, .05], [.5, .31, .07], [.28, .41, .55], [.56, .5, .41], [.05, .23, .23], [.66, .66, .64]][i % 10], own = .75 + .5 * r(6)
    const round = (v: number[], k: number) => { const f = g.createLinearGradient(-.22, 0, .22, 0); f.addColorStop(0, paint(v, k * .62)); f.addColorStop(.5, paint(v, k * 1.1)); f.addColorStop(1, paint(v, k * .62)); return f } // lighter in the middle
    if (r(9) > .55) { g.fillStyle = paint(hair); egg(0, .06, .105, .2) }
    g.fillStyle = round(wear, own); g.beginPath(); g.moveTo(0, 0); for (let k = 0; k <= 8; k++) g.lineTo(.062 + .155 * Math.sqrt(k / 8), -.13 * k / 8); g.lineTo(.217, -.62); g.lineTo(-.217, -.62); for (let k = 8; k >= 0; k--) g.lineTo(-.062 - .155 * Math.sqrt(k / 8), -.13 * k / 8); g.fill()
    if (r(8) > .5) { g.fillStyle = paint([.5, .5, .47], .4 + .6 * r(4)); g.beginPath(); g.moveTo(-.04, 0); g.lineTo(.04, 0); g.lineTo(.05, -.5); g.lineTo(-.05, -.5); g.fill() } // an open coat
    g.fillStyle = round(r(12) > .7 ? [.2, .17, .12] : [.025, .03, .05], 1); g.fillRect(-.2, -1.6, .4, 1); g.fillStyle = '#000'; g.globalAlpha = .4; for (const x of [-.14, .14]) g.fillRect(x - .007, -.62, .014, .47); g.fillRect(-.007, -1.6, .014, .85); g.globalAlpha = 1 // sleeves, legs
    g.fillStyle = paint(skin, .75); g.fillRect(-.05, -.05, .1, .1); if (r(5) > .5) for (const x of [-.06, .06]) egg(x, -.53, .045, .035)
    g.fillStyle = paint(hair); egg(0, .115, .08, .13); if (turn < -.6) continue // from behind
    const x = turn * .032; g.save(); g.beginPath(); g.ellipse(0, .115, .08, .13, 0, 0, 7); g.clip(); g.fillStyle = paint(skin, .95); g.beginPath(); g.moveTo(x - .073, .1); g.lineTo(x - .073, .156); g.lineTo(x, .18); g.lineTo(x + .073, .156); g.lineTo(x + .073, .1); g.lineTo(x + .08, 0); g.lineTo(x, -.02); g.lineTo(x - .08, 0); g.fill()
    g.fillStyle = paint([.03, .02, .018]); for (const e of [-1, 1]) { egg(x + e * .029, .123, .011, .009); g.globalAlpha = .7; g.fillRect(x + e * .029 - .016, .137, .032, .009); g.globalAlpha = 1 } g.fillStyle = '#000'; g.globalAlpha = .2; g.fillRect(x, .073, .011, .042); g.globalAlpha = .36; g.fillRect(x - .021, .046, .042, .009); g.restore()
  }
  const t = new CanvasTexture(c); t.flipY = false; t.colorSpace = SRGBColorSpace; t.anisotropy = 4; return t
}
const LOOK = /* glsl */`
vec3 inkOf(float v) { return vec3(mod(floor(v / 65536.), 256.), mod(floor(v / 256.), 256.), mod(v, 256.)) / 255.; }
/** Sails swing and fill, oars and paddles pull, rotors turn. */
vec3 alive(vec3 p, float part, vec4 look, int id) {
  float own = mod(floor(look.w / 128.), 256.), t = uDayTime + own * .37;
  if (part == ${A.main}. || part == ${A.jib}.) {
    float k = floor((look.z + 2.) / 4.), boom = look.z - 4. * k, s = sign(boom), a = abs(boom) * (part == ${A.jib}. ? .8 : 1.), v = clamp((p.y - 1.6) / 11., 0., 1.), lead = part == ${A.jib}. ? mix(-5.5, -1.09, v) : -1.09, d = p.z - lead, u = clamp(d / 4.5, 0., 1.);
    float full = part == ${A.main}. && p.y < 2.36 ? 0. : .42 * sin(3.1416 * pow(u, .75)) * (1. - .5 * v); a *= 1. + .25 * v; p.x += s * (d * sin(a) + full * cos(a)); p.z = lead + d * cos(a) - full * sin(a); if (p.y > 2.36 || part == ${A.jib}.) { float f = k / 20.; p.y = mix(p.y, part == ${A.jib}. ? 1.5 : 2.4 + .2 * v, f); if (part == ${A.jib}.) { p.x *= 1. - f; p.z = mix(p.z, -5.3, f); } }
  } else if (part == ${A.oar}. && id == 12) { float f = t * 3.1; float r = (abs(p.x) - .45) / 2.3; p.z += sin(f) * r * .85; p.y += (cos(f) > 0. ? -.07 : .16 * -cos(f)) * r; }
  else if (part == ${A.oar}.) { float f = t * (id == 13 ? 6. : 3.4), low = clamp(1.2 - p.y, 0., 1.3); p.z += sin(f) * low * .4; p.y += max(-cos(f), 0.) * .3; }
  else if (part == ${A.paddle}.) { float f = t * 3.3; p.z += cos(f) * p.x * .42; p.y += sin(f) * p.x * .42; }
  else if (part == ${A.crew}.) { float f = t * (id == 12 ? 3.1 : 6.); p.z += sin(f) * (id == 12 ? -.16 - .22 * clamp(p.y - .4, 0., 1.) : .3 * clamp(p.y - .5, 0., 1.)); }
  else if (part == ${A.rotor}.) { float f = t * 17., c = cos(f), s = sin(f); p.xz = vec2(0., -.4) + mat2(c, s, -s, c) * p.xz; }
  else if (part == ${A.spin}. && look.z > .5) { vec2 at = id == 3 ? vec2(0., 2.3) : vec2(sign(p.x) * 4.4, 3.42); float f = t * 46., c = cos(f), s = sin(f); p.xy = at + mat2(c, s, -s, c) * (p.xy - at); }
  return p;
}
`
const VERTEX = /* glsl */`
#include <common>
uniform float uDayTime; varying vec3 vAt, vEye, vNo; flat varying vec3 vInk, vTrim; flat varying vec4 vLook; flat varying float vPart, vSign; ${LOOK}`
export function bodies(signs: string[]) {
  const words = board(signs), folk = passengers(), m = new MeshStandardMaterial({ vertexColors: true, roughness: .6, side: DoubleSide })
  m.onBeforeCompile = s => {
    s.uniforms.uGloom = gloom; s.uniforms.uSigns = { value: words }; s.uniforms.uFolk = { value: folk }; s.vertexShader = s.vertexShader.replace('#include <common>', VERTEX)
      .replace('#include <color_vertex>', 'vColor = vec4(color.rgb, 1.); vPart = floor(color.a * 255. + .5); vLook = getBatchingColor(getIndirectIndex(gl_DrawID)); vInk = inkOf(vLook.x); vTrim = inkOf(vLook.y); vSign = floor(vLook.w / 32768.); vLook.w = mod(vLook.w, 32768.); vLook.x = mod(vLook.w, 32.); vLook.y = mod(floor(vLook.w / 32.), 4.);')
      .replace('#include <begin_vertex>', `vec3 transformed = alive(position, vPart, getBatchingColor(getIndirectIndex(gl_DrawID)), int(vLook.x + .5)); vAt = transformed; vNo = normal;
{ mat3 r = mat3(batchingMatrix); vEye = (transpose(r) * (cameraPosition - batchingMatrix[3].xyz)) / max(dot(r[0], r[0]), 1e-6); }
transformed = (batchingMatrix * vec4(transformed, 1.)).xyz;`)
      .replace('#include <project_vertex>', '#undef USE_BATCHING\n#include <project_vertex>') // from here on the place is the world's
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vAt, vEye, vNo; flat varying vec3 vInk, vTrim; flat varying vec4 vLook; flat varying float vPart, vSign; uniform mat4 projectionMatrix; uniform float uGloom; uniform sampler2D uSigns, uFolk; float aGloss = 0.; vec3 aGlow = vec3(0.);
const vec3 AXIS[4] = vec3[4](${AXIS.map(a => `vec3(${a.map(x => x.toFixed(2)).join()})`).join()});
const vec3 BOXES[8] = vec3[8](vec3(.28, .05, .035), vec3(.03, .08, .2), vec3(.5, .5, .48), vec3(.06, .16, .1), vec3(.55, .2, .04), vec3(.12, .13, .14), vec3(.2, .035, .04), vec3(.05, .22, .3)); // containers
${table('PANE', CARS.map(c => c[0]))}${table('DOOR', CARS.map(c => c[1]))}`).replace('void main() {', INSIDE + 'void main() {')
      .replace('#include <color_fragment>', PAINT)
      .replace('#include <logdepthbuf_fragment>', /* glsl */`#include <logdepthbuf_fragment>
  gl_FragDepth = gl_FragCoord.z;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = aGloss > 1.5 ? .1 : aGloss > .5 ? .36 : roughness;')
      .replace('#include <emissivemap_fragment>', /* glsl */`#include <emissivemap_fragment>
  if (aGloss > .5) { vec3 out_ = normalize(vDay - cameraPosition), up = inverseTransformDirection(normal, viewMatrix); float f = pow(1. - clamp(abs(dot(out_, up)), 0., 1.), 4.); totalEmissiveRadiance += mirror(reflect(out_, up), aGloss > 1.5 ? .08 : .4) * (aGloss > 1.5 ? .07 + .75 * f : .03 + .3 * f) * (1. - .7 * uDayNight); aGlow *= aGloss > 1.5 ? 1. - .7 * f : 1.; }
  totalEmissiveRadiance += aGlow;
  if (aDeep > 0.) { float z = -vViewPosition.z, to = projectionMatrix[3][2] * (1. / z - 1. / (z * (1. + aDeep / length(vViewPosition)))); // people behind an open door are seen through it: it is as deep as the room
#ifndef USE_REVERSED_DEPTH_BUFFER
    to *= .5;
#endif
    gl_FragDepth += to; }`)
  }
  m.customProgramCacheKey = () => 'rides'; return share(m)
}
const INSIDE = /* glsl */`
float lot(float n) { return fract(sin(n * 12.9898 + floor(vLook.w / 128.) * .317) * 43758.5453); }
float over(float x, float a, float e) { return clamp((x - a) / e * .5 + .5, 0., 1.); } // 0 below a, 1 above it, e = half a soft edge
float band(float x, float a, float b, float e) { return clamp(min(x - a, b - x) / e * .5 + .5, 0., 1.); }
/** What is seen inside a rail car (or the SeaBus). room: height of its floor and its ceiling, from the middle to its ends and to its walls; aDeep: how far behind the opening that lies. No geometry, the line of sight is followed to walls, floor and figures standing in three rows. */
float aDeep = 0.; vec4 aGate = vec4(0., 0., -1., 0.); // aGate: the doors as in DOOR, no seats stand before them
vec3 saloon(vec3 o, vec3 d, vec4 room, vec3 world, float away) {
  float lit = max(uDayNight, uGloom * .3), near = 1. - smoothstep(55., 90., away); vec3 lamp = mix(uDayLow * .62, vec3(.86, .93, .9), lit), c = vec3(0.);
  if (near > 0.) {
    vec3 lo = vec3(-room.w, room.x, -room.z), hi = vec3(room.w, room.y, room.z); d += vec3(equal(d, vec3(0.))) * 1e-5; o = clamp(o, lo + .01, hi - .01); vec3 k = (mix(lo, hi, step(0., d)) - o) / d; float t = min(k.x, min(k.y, k.z)); vec3 p = o + d * t;
    if (t == k.y) c = d.y > 0. ? vec3(.5) + step(abs(abs(p.x) - .55), .1) * mix(.6, 1.6, uDayNight) : vec3(.09, .1, .115); else if (t == k.z) c = vec3(.2, .21, .22);
    else c = p.y > lo.y + .75 && p.y < hi.y - .5 && abs(fract(p.z / 1.7) - .5) < .44 ? mix(textureLod(uDayCity, world, 1.75).rgb, uDayLow, uDayVeil) * (1. - .8 * uDayNight) * .8 / max(lamp, .05) + .02 : vec3(.34, .35, .36);
    for (int i = 0; i < 3; i++) { // the wall seats, those who stand between them, the seats on this side
      bool up = i == 1; float x = float(i - 1) * (room.w < 2. ? .74 : 2.4) * (d.x < 0. ? -1. : 1.), q = (x - o.x) / d.x, wide = up ? 1.15 : .56; vec2 a = o.zy + d.zy * q; float n = floor(a.x / wide), who = lot(n + float(i) * 37.), some = up ? .42 : .55;
      if (q > 0. && q < t && (up ? who < some : abs(a.x - (clamp(floor(a.x / max(aGate.y, 1.) + aGate.x * .5), 0., max(aGate.x - 1., 0.)) - (aGate.x - 1.) * .5) * aGate.y) > aGate.z + .12)) {
        bool here = who < some; float u = a.x - (n + .5) * wide - (up ? (who - .2) * .8 : 0.), y = a.y - lo.y - (up ? 1.52 : 1.12) - (here ? .16 * lot(n + 5.) : 0.), one = here ? floor(who / some * ${FOLK - 1}.) : ${FOLK - 1}.; if (fract(who * 97.) > .5) u = -u;
        vec4 g = abs(u) < .3 && y < .25 ? textureLod(uFolk, vec2((one + .5 + u / .62) / ${FOLK}., (.26 - y) / 1.86), log2(max(away * .16, 1.))) : vec4(0.); if (g.a > .5) { t = q; c = g.rgb / g.a; }
      }
    }
    aDeep = t;
  }
  return mix(lamp * mix(.09, .42, lit), c * lamp, near);
}
`
const HALF = BOAT.half.toFixed(2)
const PAINT = /* glsl */`
{ int id = int(vLook.x + .5), part = int(vPart + .5); float lights = vLook.y, own = floor(vLook.w / 128.), fz = fwidth(vAt.z) + .003, fy = fwidth(vAt.y) + .003, away = distance(vDay, cameraPosition), hole = 0., seen = 0.; vec3 p = vAt, N = normalize(vNo), base = vColor.rgb; vec4 room = vec4(0.); // seen: how much of the room behind a pane or an open door shows here
  // one after the other, not a chain of else: that took the compiler a tenth longer
  float gate = 9.; if (id == 17 && abs(N.x) > .7) { vec4 g = abs(p.z - vec4(${BOAT.doors.map(x => x.toFixed(2)).join()})); gate = min(min(g.x, g.y), min(g.z, g.w)); }
  if (gate < ${(BOAT.half + .1).toFixed(2)} && p.y > ${(BOAT.foot - .02).toFixed(2)} && p.y < ${(BOAT.top + .1).toFixed(2)}) { // a door of the SeaBus: two leaves with a window each, in a frame
    float open = max(sign(p.x) * vLook.z, 0.) * ${(BOAT.half * .94).toFixed(3)}, in_ = over(${HALF}, gate, fz) * over(${BOAT.top.toFixed(2)}, p.y, fy), u = gate - open; hole = in_ * over(0., u, fz) * step(.01, open); float light = in_ * (1. - hole) * band(u, .12, ${(BOAT.half - .12).toFixed(2)}, fz) * band(p.y, 3.25, 4.5, fy);
    seen = max(light, hole); room = vec4(${BOAT.foot.toFixed(2)}, 4.85, 15., 6.05); base = mix(mix(vec3(.34, .35, .36), vec3(.78, .79, .78), in_) * (1. - .6 * in_ * over(.015, u, fz)), vec3(.012, .015, .018), seen); aGloss = light > .5 ? 2. : 1.;
    part = -1;
  }
  if (id < 4 && part > 0 && part < 4) { // aircraft: stripe along the windows, coloured fin and engines, a tail swept over
    vec3 a = AXIS[id]; float up = (p.y - a.x) / a.y, z = p.z / a.z, e = fy / a.y, code = mod(own, 3.), on = part > 1 ? 1. : code < .5 ? over(z + up * .1 - .42 - .1 * up * up, 0., e * .3 + fz / a.z) : code < 1.5 ? over(-.42, up, e) : band(up, 0., .17, e) * smoothstep(-.96, -.9, z);
    base = mix(base, vInk, on); aGloss = 1.; part = -1;
  }
  if (part == ${A.paint} || part == ${A.trim}) { base = part == 1 ? vInk : vTrim; aGloss = 1.; }
  if (part == ${A.glass}) { aGloss = 2.; base = vec3(.012, .016, .02); bool ferry = id > 16 && id < 22; float lit = max(uDayNight, uGloom * .3), on = ferry ? 1. : step(id < 4 ? .45 : .35, lot(floor(p.z / 2.1) + floor(p.y / 2.6) * 31. + sign(p.x) * 7.)); // ferries are lit from end to end, big ships' cabins here and there
    if (ferry) { float q = abs(N.z) > abs(N.x) ? p.x : p.z; on = mix(over(abs(fract(q / 1.55) - .5) * 1.55, .05, fz), .93, smoothstep(.3, 1., fz)) * (.62 + .38 * smoothstep(.0, .9, fract(p.y / 2.95))); }
    aGlow = vec3(1., .84, .6) * lit * .6 * mix(on, .6, smoothstep(.3, 1.2, fz + fy)); }
  if (part == ${A.lamp}) aGlow = base * uDayNight * 4.;
  if (part == ${A.main} || part == ${A.jib}) { base *= 1. - .1 * over(.02, abs(fract(p.y * .8) - .5), fy) * min(1., .05 / fy); aGlow = base * uDayLow * .3 * (1. - uDayNight); } // the light comes through
  if (part == ${A.box}) { float n = p.y > 3.22 ? 1. : 0., half_ = lot(n + 2.) > .6 ? sign(p.z) : 0.; base = BOXES[int(lot(n * 3. + half_ + 1.) * 8.)];
    float along = abs(N.x) > .5 ? p.z : p.x, f = max(fz, fwidth(p.x)) * 3.6; if (abs(N.y) < .5) base *= mix(1. - .28 * smoothstep(.35, .5, abs(fract(along * 3.6) - .5)), .92, smoothstep(.3, .8, f)); if (half_ != 0.) base *= 1. - .8 * band(p.z, -.06, .06, fz); }
  if (part == ${A.shell} || part == ${A.ends}) { // a rail car: roof, windows, doors, stripe
    int c = id - 4; vec4 w = PANE[c], q = DOOR[c]; bool wce = c == 6; float y = p.y, z = p.z, foot = wce ? .62 : .82, side = smoothstep(.55, .7, abs(N.x)), pane = 0.;
    float face = (c == 0 || c == 2 || c == 4 || c == 5) && z < 0. ? smoothstep(.3, .5, -N.z) : 0.; aGloss = 1.;
    base = mix(mix(vInk, vTrim, band(y, wce ? 2.62 : .3, wce ? 2.98 : 1.12, fy)), vec3(.34, .355, .36), smoothstep(.5, .8, N.y)) * mix(.45, 1., smoothstep(.42, .8, y)); if (part == ${A.ends}) base *= .5;
    if (face > 0.) { pane = band(y, 1.42, w.y + .3, fy) * face; base = mix(base, vec3(.012, .014, .018), pane); float r = over(.14, length(vec2(abs(p.x) - .82, (y - .98) * 1.6)), .01 + fy); // the lamps
      if (lights > .5) { bool ahead = lights < 1.5; base = mix(base, ahead ? vec3(1.) : vec3(.3, .01, .01), r); aGlow = (ahead ? vec3(1., .96, .88) * mix(1.6, 4., uDayNight) : vec3(1., .03, .02) * mix(1., 2.6, uDayNight)) * r; }
      vec2 q = vec2(.5 - p.x / 1.5, (2.71 - y) / .25), m = abs(q - .5); if (vSign > .5 && !wce && max(m.x, m.y) < .5) aGlow += vec3(1., .5, .1) * texture(uSigns, vec2(q.x, (vSign - 1. + clamp(q.y, .03, .97)) / 16.), 0.).r * face * 1.3; }
    if (side > 0. && face < 1. && part == ${A.shell}) {
      float n = clamp(floor(z / q.y + q.x * .5), 0., q.x - 1.), open = max(sign(p.x) * vLook.z, 0.) * q.z * .94, u = abs(z - (n - (q.x - 1.) * .5) * q.y) - open, tall = band(y, foot, q.w, fy); hole = over(0., u, fz) * step(.01, open) * tall; float leaf = over(q.z, u, fz) * tall * (1. - hole), wall = (1. - leaf) * (1. - hole);
      float glass = band(y, w.x, w.y, fy) * over(w.w - .12, abs(z), fz); if (w.z > 0.) glass *= mix(over(w.z * .5 - .07, abs(fract(z / w.z) - .5) * w.z, fz), 1. - .14 / w.z, smoothstep(.2, .8, fz));
      if (wce) glass = max(glass * step(abs(z), 6.1), band(y, 3.3, 4.02, fy) * over(11.9, abs(z), fz) * over(.71, abs(fract(z / 1.6) - .5) * 1.6, .04));
      else base = mix(mix(base, vec3(.022, .025, .03), band(y, w.x - .1, w.y + .08, fy) * over(w.w, abs(z), fz) * wall), vTrim, leaf);
      base *= 1. - .6 * min(1., .012 / fz) * over(.012, min(abs(u), abs(u - q.z)), fz) * tall; hole *= side;
      pane = max(pane, side * max(glass * wall, band(u, .1, q.z - .1, fz) * band(y, 1.28, q.w - .14, fy) * leaf)); base = mix(mix(base, vec3(.012, .015, .018), pane), vec3(0.), hole); seen = max(pane, hole);
      bool upper = wce && y > 2.8; if (!upper) aGate = q; room = vec4(upper ? 2.75 : wce ? .6 : .82, upper ? 4.6 : wce ? 2.65 : 2.95, wce ? 12.3 : 40., 1.17);
    }
    if (pane > .5) aGloss = 2.; }
  if (hole > .5) aGloss = 0.;
  if (seen > .01) { aGlow += saloon(p, normalize(p - vEye), room, normalize(vDay - cameraPosition), away) * seen * mix(.8, 1., hole); if (hole < .5) aDeep = 0.; }
  diffuseColor.rgb *= base; }`
/** The same shapes for the sun's map (core/shade.ts). */
export function shades() {
  const m = new MeshDepthMaterial({ side: DoubleSide }); m.onBeforeCompile = s => { s.uniforms.uDayTime = day.u.uDayTime; s.uniforms.uDaySun = day.u.uDaySun
    s.vertexShader = 'attribute vec4 color; uniform float uDayTime; uniform vec3 uDaySun;\n' + s.vertexShader.replace('#include <common>', '#include <common>\n' + LOOK).replace('#include <project_vertex>', '#undef USE_BATCHING\n#include <project_vertex>') // moved a little away from the sun, or a side would shade itself in stripes
      .replace('#include <begin_vertex>', 'vec4 look_ = getBatchingColor(getIndirectIndex(gl_DrawID)); vec3 transformed = (batchingMatrix * vec4(alive(position, floor(color.a * 255. + .5), look_, int(mod(look_.w, 32.) + .5)), 1.)).xyz - uDaySun * .2;') }
  m.customProgramCacheKey = () => 'rides shades'; return m
}
/** What lies flat: the dark under a train or a hull (kind 0), and the foam behind a boat (kind 1). A strip bent along four points. */
export const STEPS = 14
export function flats() {
  const m = new MeshStandardMaterial({ transparent: true, depthWrite: false, roughness: 1 })
  m.onBeforeCompile = s => {
    s.uniforms.uDice = wetUniforms.uDice
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
attribute vec4 aP, aQ, aW; varying vec2 vS; varying vec4 vW; vec2 bend(float t) { float u = 1. - t; return aP.xy * u * u * u + aP.zw * 3. * u * u * t + aQ.xy * 3. * u * t * t + aQ.zw * t * t * t; }`)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = vec3(0., 1., 0.);').replace('#include <begin_vertex>', `float t = position.z; vec2 c = bend(t), g = bend(min(t + .02, 1.)) - bend(max(t - .02, 0.)); g /= max(length(g), 1e-4); vec3 transformed = vec3(c.x - g.y * position.x * mix(aW.y, aW.z, t), aW.x, c.y + g.x * position.x * mix(aW.y, aW.z, t)); vS = vec2(position.x, t); vW = vec4(aW.w, aW.y, aW.z, distance(aP.xy, aQ.zw));`)
      .replace('#include <logdepthbuf_vertex>', 'mvPosition.xyz *= .9985; gl_Position = projectionMatrix * mvPosition;\n#include <logdepthbuf_vertex>')
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec2 vS; varying vec4 vW; uniform sampler2D uDice; float soft_(vec2 p) { vec2 i = floor(p), f = p - i; return textureLod(uDice, (i + f * f * (3. - 2. * f) + .5) / 256., 0.).r; }`)
      .replace('#include <color_fragment>', /* glsl */`{ float a;
  if (vW.x < 0.) { diffuseColor.rgb = vec3(0.); vec2 q = vec2(max(abs(vS.x) - .5, 0.) / .5, max(abs(vS.y * 2. - 1.) - .86, 0.) / .14); a = -vW.x * (1. - RAMP(0., 1., length(q))); }
  else { // churned water in the middle, and the two arms of the V; foam comes and goes in patches that stay where they are
    float wide = mix(vW.y, vW.z, vS.y), x = abs(vS.x) * wide, t = vS.y, px = fwidth(vDay.x) + fwidth(vDay.z); vec2 g = vDay.xz * 1.5; float n = mix(soft_(g) * .6 + soft_(g * 2.7 + 9.) * .4, .5, RAMP(.4, 1.6, px)), core = vW.y * (.62 + .9 * t);
    float mid = (1. - smoothstep(core * .45, core, x)) * (1. - t) * (1. - t) * RAMP(.0, .03, t), arm = band_(x - wide * .82, wide * .1 + .05 + px * .5) * pow(1. - t, 1.6) * .75; a = vW.x * clamp(mid * RAMP(.12 + .5 * t, .75, n + .22) + arm * RAMP(.35, .7, n), 0., 1.); diffuseColor.rgb = vec3(.78, .84, .86); }
  diffuseColor.a = a; if (a < .004) discard; }`).replace('float soft_(', 'float band_(float x, float w) { return 1. - smoothstep(0., 1., abs(x) / w); } float soft_(')
  }
  m.customProgramCacheKey = () => 'rides flats'; return share(m)
}
/** Lamps: never smaller than about 2 pixels, dimmer instead. aGlow: colour x power, and how wide the light looks, metres. */
export const glows = (pixel: { value: number }, /** metres over which a lamp fades in fair weather; fog and clouds take as much as there is of them on the way */ clear: { value: number }) => new ShaderMaterial({ transparent: true, depthWrite: false, blending: AdditiveBlending, uniforms: { uPixel: pixel, uClear: clear, ...airUniforms }, vertexShader: /* glsl */`
attribute vec4 aGlow; uniform float uPixel, uClear; varying vec3 vC; ${AIR}
void main() { vec4 mv = modelViewMatrix * vec4(position, 1.); float d = length(mv.xyz), px = aGlow.w * 4. / (d * uPixel), least = 2.2; vC = aGlow.rgb * min(1., px * px / (least * least) + .4 * exp(-d / 6000.)) * exp(-(uAir.w > 0. ? mix(d / uClear, airLoss(position - cameraPosition), uAir.w) : d / uClear)); gl_PointSize = clamp(px, least, 48.); mv.xyz *= .998; gl_Position = projectionMatrix * mv; }`,
fragmentShader: 'varying vec3 vC; void main() { vec2 p = gl_PointCoord * 2. - 1.; float r = dot(p, p); if (r > 1.) discard; gl_FragColor = vec4(vC * (exp(-r * 5.) * (1. - r) + .8 * smoothstep(.12, .02, r)), 1.); }' }) as Material
