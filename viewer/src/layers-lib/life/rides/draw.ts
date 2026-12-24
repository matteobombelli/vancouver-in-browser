import { AdditiveBlending, CanvasTexture, DoubleSide, MeshDepthMaterial, MeshStandardMaterial, ShaderMaterial, type Material } from 'three'
import { day, share } from '../../../core/day'
import { PART as A } from './kit'
/** The materials of all that runs on fixed courses. A body's look (4 numbers in the batch's colour texture): paint and trim as 24-bit colours, a moving part (doors: 0..1 open, minus = left; a yacht: angle of its boom, and 4 x 0..20 = how far its sails are down; aircraft: 1 = the propeller turns), and ID + 32 * lights (1 ahead, 2 behind) + 128 * a number of its own (0-255) + 32768 * the row of the sign on its front. */
export const IDS = ['narrow', 'wide', 'prop', 'float', 'v_end', 'v_mid', 'iii_end', 'iii_mid', 'i_end', 'can_end', 'wce_car', 'yacht', 'eight', 'dragon', 'kayak', 'board', 'heli', 'seabus', 'bowen', 'taxi', 'aqua', 'quay', 'other']
/** Aircraft (layers/planes.ts): height of the body's axis, its radius, half its length. */
const AXIS = [[3.75, 1.98, 18.8], [5.35, 2.95, 31.4], [2.42, 1.35, 16.4], [2.35, .78, 6.4]]
/** Rail cars: bottom and top of the windows, metres between pillars (0 = none), half length free for windows; doors a side, metres between them, width of a leaf, their top. */
const CARS = [[[1.5, 2.5, 0, 6.2], [3, 5.1, .72, 2.72]], [[1.5, 2.5, 0, 8.1], [3, 5.1, .72, 2.72]], [[1.5, 2.45, 2.55, 6.6], [3, 5., .7, 2.68]], [[1.5, 2.45, 2.55, 8.0], [3, 5., .7, 2.68]], [[1.45, 2.4, 1.5, 5.3], [2, 5.4, .66, 2.6]], [[1.5, 2.5, 2.7, 8.9], [2, 8.4, .72, 2.75]], [[1.55, 2.35, 1.6, 6.2], [2, 13.4, .68, 2.5]]]
/** Metres from the middle of a rail car to each of its doors. */
export const doorsOf = (id: number) => { const d = CARS[id - 4]?.[1]; return d ? Array.from({ length: d[0] }, (_, i) => (i - (d[0] - 1) / 2) * d[1]) : [] }
const table = (n: string, t: number[][]) => `const vec4 ${n}[${t.length}] = vec4[${t.length}](${t.map(v => `vec4(${v.map(x => x.toFixed(3)).join()})`).join()});`
/** 0..1: how much rain, fog or low sight calls for lamps by day. 0 in fair weather. */
export const gloom = { value: 0 }
/** Destinations as light spots on black, one row each. */
const ROWS = 16
export function board(signs: string[]) {
  const c = document.createElement('canvas'); c.width = 512; c.height = ROWS * 64; const g = c.getContext('2d')!; g.fillStyle = '#000'; g.fillRect(0, 0, 512, c.height); g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = '600 46px "Arial Narrow", Arial, sans-serif'; signs.forEach((s, i) => g.fillText(s, 256, i * 64 + 34, 496))
  const t = new CanvasTexture(c); t.flipY = false; t.anisotropy = 4; return t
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
  const words = board(signs), m = new MeshStandardMaterial({ vertexColors: true, roughness: .6, side: DoubleSide })
  m.onBeforeCompile = s => {
    s.uniforms.uGloom = gloom; s.uniforms.uSigns = { value: words }; s.vertexShader = s.vertexShader.replace('#include <common>', VERTEX)
      .replace('#include <color_vertex>', 'vColor = vec4(color.rgb, 1.); vPart = floor(color.a * 255. + .5); vLook = getBatchingColor(getIndirectIndex(gl_DrawID)); vInk = inkOf(vLook.x); vTrim = inkOf(vLook.y); vSign = floor(vLook.w / 32768.); vLook.w = mod(vLook.w, 32768.); vLook.x = mod(vLook.w, 32.); vLook.y = mod(floor(vLook.w / 32.), 4.);')
      .replace('#include <begin_vertex>', `vec3 transformed = alive(position, vPart, getBatchingColor(getIndirectIndex(gl_DrawID)), int(vLook.x + .5)); vAt = transformed; vNo = normal;
{ mat3 r = mat3(batchingMatrix); vEye = (transpose(r) * (cameraPosition - batchingMatrix[3].xyz)) / max(dot(r[0], r[0]), 1e-6); }
transformed = (batchingMatrix * vec4(transformed, 1.)).xyz;`)
      .replace('#include <project_vertex>', '#undef USE_BATCHING\n#include <project_vertex>') // from here on the place is the world's
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vAt, vEye, vNo; flat varying vec3 vInk, vTrim; flat varying vec4 vLook; flat varying float vPart, vSign; uniform float uGloom; uniform sampler2D uSigns; float aGloss = 0.; vec3 aGlow = vec3(0.);
const vec3 AXIS[4] = vec3[4](${AXIS.map(a => `vec3(${a.map(x => x.toFixed(2)).join()})`).join()});
${table('PANE', CARS.map(c => c[0]))}${table('DOOR', CARS.map(c => c[1]))}`).replace('void main() {', INSIDE + 'void main() {')
      .replace('#include <color_fragment>', PAINT)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = aGloss > 1.5 ? .1 : aGloss > .5 ? .36 : roughness;')
      .replace('#include <emissivemap_fragment>', /* glsl */`#include <emissivemap_fragment>
  if (aGloss > .5) { vec3 out_ = normalize(vDay - cameraPosition), up = inverseTransformDirection(normal, viewMatrix); float f = pow(1. - clamp(abs(dot(out_, up)), 0., 1.), 4.); totalEmissiveRadiance += mirror(reflect(out_, up), aGloss > 1.5 ? .08 : .4) * (aGloss > 1.5 ? .07 + .75 * f : .03 + .3 * f) * (1. - .7 * uDayNight); aGlow *= aGloss > 1.5 ? 1. - .7 * f : 1.; }
  totalEmissiveRadiance += aGlow;`)
  }
  m.customProgramCacheKey = () => 'rides'; return share(m)
}
const INSIDE = /* glsl */`
float lot(float n) { return fract(sin(n * 12.9898 + floor(vLook.w / 128.) * .317) * 43758.5453); }
float band(float x, float a, float b, float e) { return smoothstep(a - e, a + e, x) * (1. - smoothstep(b - e, b + e, x)); }
/** What is seen inside a rail car whose floor is at \`lo\`: no geometry, the line of sight is followed to walls, floor and figures standing in three rows. */
vec3 saloon(vec3 o, vec3 d, float lo, float hi, float end, vec3 world, float away) {
  float lit = max(uDayNight, uGloom * .3); vec3 lamp = mix(uDayLow * .62, vec3(.86, .93, .9), lit), plain = lamp * mix(.09, .42, lit); float near = 1. - smoothstep(55., 90., away); if (near <= 0.) return plain;
  d += vec3(equal(d, vec3(0.))) * 1e-5; o = clamp(o, vec3(-1.16, lo + .01, -end), vec3(1.16, hi - .01, end)); vec3 k = (mix(vec3(-1.17, lo, -end), vec3(1.17, hi, end), step(0., d)) - o) / d; float t = min(k.x, min(k.y, k.z)); vec3 p = o + d * t, c;
  if (t == k.y) c = d.y > 0. ? vec3(.5) + step(abs(abs(p.x) - .55), .1) * mix(.6, 1.6, uDayNight) : vec3(.09, .1, .115); else if (t == k.z) c = vec3(.2, .21, .22); else c = p.y > lo + .75 && p.y < hi - .5 && abs(fract(p.z / 1.7) - .5) < .44 ? mirror(world, .25) * (1. - .8 * uDayNight) * .8 / max(lamp, .05) + .02 : vec3(.34, .35, .36);
  for (int i = 0; i < 3; i++) { // the wall seats, those who stand between them, the seats on this side
    float x = float(i - 1) * .74 * (d.x < 0. ? -1. : 1.), q = (x - o.x) / d.x; if (q <= 0. || q > t) continue; vec3 a = o + d * q; bool up = i == 1; float wide = up ? 1.15 : .56, n = floor(a.z / wide), who = lot(n + float(i) * 37.); if (who > (up ? .42 : .55)) { if (!up && a.y < lo + .98 && a.y > lo + .3 && abs(fract(a.z / wide) - .5) < .46) { t = q; c = vec3(.035, .07, .17); } continue; }
    float u = (fract(a.z / wide) - .5) * wide - (up ? (who - .2) * .8 : 0.), top = lo + (up ? 1.52 : 1.12) + .16 * lot(n + 5.), y = a.y - top, turn_ = lot(n + 11.) * 2. - 1., close = 1. - smoothstep(12., 24., away); vec2 h = vec2(u / .08, (y - .115) / .13), f = vec2(h.x - turn_ * .4, h.y);
    vec3 skin = mix(vec3(.62, .41, .3), vec3(.13, .065, .04), pow(lot(n + 2.), 1.6)), hair = mix(vec3(.014, .011, .009), vec3(.27, .18, .1), pow(lot(n + 3.), 2.5)); bool long_ = lot(n + 9.) > .55;
    if (dot(h, h) < 1.) { t = q; if (turn_ < -.6 || h.y > .5 - .2 * abs(f.x) || abs(f.x) > .92 && h.y > -.1) c = hair * (1. + .5 * h.y); else { // from behind, or a face: eyes, brows, nose, mouth
      c = skin * (1.05 - .3 * abs(f.x)); vec2 e = vec2(abs(f.x) - .36, f.y - .06); c = mix(c, vec3(.03, .02, .018), close * max(1. - smoothstep(.6, 1., length(e / vec2(.15, .08))), .7 * step(abs(e.x), .2) * step(abs(e.y - .2), .035))); c *= 1. - close * (.22 * step(abs(f.x - .08), .07) * step(abs(f.y + .16), .16) + .4 * step(abs(f.x), .26) * step(abs(f.y + .5), .035)); } }
    else if (long_ && (y > .02 || abs(u) > .05 || turn_ < -.6) && dot(vec2(u / .105, (y - .06) / .2), vec2(u / .105, (y - .06) / .2)) < 1.) { t = q; c = hair; }
    else if (y < 0. && abs(u) < .062 + .155 * sqrt(clamp(-y / .13, 0., 1.))) { t = q; float v = abs(u), k = floor(lot(n + 7.) * 10.); // coat or shirt, sleeves, hands, trousers
      vec3 wear = k < 1. ? vec3(.03, .05, .13) : k < 2. ? vec3(.04) : k < 3. ? vec3(.24, .25, .27) : k < 4. ? vec3(.13, .15, .08) : k < 5. ? vec3(.24, .035, .05) : k < 6. ? vec3(.5, .31, .07) : k < 7. ? vec3(.28, .41, .55) : k < 8. ? vec3(.56, .5, .41) : k < 9. ? vec3(.05, .23, .23) : vec3(.66, .66, .64);
      c = wear * (.75 + .5 * lot(n + 6.)); if (lot(n + 8.) > .5 && v < .04 + .02 * -y && y > -.5) c = vec3(.5, .5, .47) * (.4 + .6 * lot(n + 4.)); if (y > -.05 && v < .05) c = skin * .75; if (y < (up ? -.62 : -.54)) c = mix(vec3(.025, .03, .05), vec3(.2, .17, .12), step(.7, lot(n + 12.))); if (!up && abs(y + .53) < .035 && v < .1) c = skin;
      c *= (1.1 - 2.2 * v) * (1. - .45 * close * step(y, -.15) * (1. - smoothstep(.0, .016, abs(v - .14)))); }
  }
  return mix(plain, c * lamp, near);
}
`
const PAINT = /* glsl */`
{ int id = int(vLook.x + .5); float lights = vLook.y, own = floor(vLook.w / 128.), e; vec3 p = vAt, N = normalize(vNo), base = vColor.rgb; float away = distance(vDay, cameraPosition);
  if (id < 4 && vPart > .5 && vPart < 3.5) { // aircraft: stripe along the windows, coloured fin and engines, a tail swept over
    vec3 a = AXIS[id]; float up = (p.y - a.x) / a.y, z = p.z / a.z, on = 0.; e = fwidth(up) + .001;
    if (vPart < 1.5) { float code = mod(own, 3.); if (code < .5) { float t = z + up * .1 - .42 - .1 * up * up; on = smoothstep(-fwidth(t), fwidth(t), t); } else if (code < 1.5) on = 1. - smoothstep(-.42 - e, -.42 + e, up); else on = band(up, 0., .17, e) * smoothstep(-.96, -.9, z); } else on = 1.;
    base = mix(base, vInk, on); aGloss = 1.;
  } else if (vPart == ${A.paint}. || vPart == ${A.trim}.) { base = vPart == 1. ? vInk : vTrim; aGloss = 1.; }
  else if (vPart == ${A.glass}.) { aGloss = 2.; base = vec3(.012, .016, .02); float room = floor(p.z / 2.1) + floor(p.y / 2.6) * 31. + sign(p.x) * 7., on = id > 16 && id < 22 ? 1. : step(id < 4 ? .45 : .35, lot(room)); // ferries are lit from end to end, big ships' cabins here and there
    float lit = max(uDayNight, uGloom * .3); if (id > 16 && id < 22) { float q = abs(N.z) > abs(N.x) ? p.x : p.z, f = fwidth(q) + .002; on *= mix(smoothstep(.05, .05 + f, abs(fract(q / 1.55) - .5) * 1.55), .93, smoothstep(.3, 1., f)) * (.62 + .38 * smoothstep(.0, .9, fract(p.y / 2.95))); }
    if (lit > .01) aGlow = vec3(1., .84, .6) * lit * .6 * mix(on, .6, smoothstep(.3, 1.2, fwidth(p.z) + fwidth(p.y))); }
  else if (vPart == ${A.lamp}.) aGlow = base * uDayNight * 4.;
  else if (vPart == ${A.main}. || vPart == ${A.jib}.) { float seam = abs(fract(p.y * .8) - .5), f = fwidth(p.y * .8); base *= 1. - .1 * (1. - smoothstep(.02, .02 + f, seam)) * min(1., .04 / f); aGlow = base * uDayLow * .3 * (1. - uDayNight); } // the light comes through
  else if (vPart == ${A.box}.) { float n = p.y > 3.22 ? 1. : 0., half_ = lot(n + 2.) > .6 ? sign(p.z) : 0.; int c = int(lot(n * 3. + half_ + 1.) * 8.);
    base = c == 0 ? vec3(.28, .05, .035) : c == 1 ? vec3(.03, .08, .2) : c == 2 ? vec3(.5, .5, .48) : c == 3 ? vec3(.06, .16, .1) : c == 4 ? vec3(.55, .2, .04) : c == 5 ? vec3(.12, .13, .14) : c == 6 ? vec3(.2, .035, .04) : vec3(.05, .22, .3);
    float along = abs(N.x) > .5 ? p.z : p.x, r = fract(along * 3.6), f = fwidth(along * 3.6); if (abs(N.y) < .5) base *= mix(1. - .28 * smoothstep(.35, .5, abs(r - .5)) , .92, smoothstep(.3, .8, f)); if (half_ != 0.) base *= 1. - .8 * band(p.z, -.06, .06, fwidth(p.z)); }
  else if (vPart == ${A.shell}. || vPart == ${A.ends}.) { // a rail car: roof, windows, doors, stripe
    int c = id - 4; vec4 w = PANE[c], q = DOOR[c]; float y = p.y, z = p.z, fy = fwidth(y) + .003, fz = fwidth(z) + .003, side = smoothstep(.55, .7, abs(N.x)), top = c == 6 ? 4.2 : w.y + .42, floor_ = c == 6 ? .62 : .82;
    base = vInk; aGloss = 1.; bool nose = (c == 0 || c == 2 || c == 4 || c == 5) && z < 0.; float pane = 0.;
    float stripe = c == 6 ? band(y, 2.62, 2.98, fy) : band(y, .3, 1.12, fy); base = mix(base, vTrim, stripe); base = mix(base, vec3(.34, .355, .36), smoothstep(.5, .8, N.y)); base *= mix(.45, 1., smoothstep(.42, .8, y));
    if (vPart == ${A.ends}.) base *= .5;
    float face = nose ? smoothstep(.3, .5, -N.z) : 0.; if (face > 0.) { float g = band(y, 1.42, w.y + .3, fy) * face; pane = g; base = mix(base, vec3(.012, .014, .018), g); vec2 l = vec2(abs(p.x) - .82, (y - .98) * 1.6); float r = 1. - smoothstep(.13, .15 + fy, length(l)); // the lamps
      if (lights > .5 && lights < 1.5) { base = mix(base, vec3(1.), r); aGlow = vec3(1., .96, .88) * r * mix(1.6, 4., uDayNight); } else if (lights > 1.5) { base = mix(base, vec3(.3, .01, .01), r); aGlow = vec3(1., .03, .02) * r * mix(1., 2.6, uDayNight); }
      vec2 q = vec2(.5 - p.x / 1.5, (2.71 - y) / .25); if (vSign > .5 && c != 6) aGlow += vec3(1., .5, .1) * texture(uSigns, vec2(q.x, (vSign - 1. + clamp(q.y, .03, .97)) / 16.)).r * step(abs(q.x - .5), .5) * step(abs(q.y - .5), .5) * face * 1.3; }
    if (side > 0. && face < 1. && vPart == ${A.shell}.) {
      float n = clamp(floor(z / q.y + q.x * .5), 0., q.x - 1.), a = abs(z - (n - (q.x - 1.) * .5) * q.y), open = max(sign(p.x) * vLook.z, 0.) * q.z * .94, hole = (1. - smoothstep(open - fz, open + fz, a)) * step(.01, open) * band(y, floor_, q.w, fy), u = a - open, leaf = (1. - smoothstep(q.z - fz, q.z + fz, u)) * band(y, floor_, q.w, fy) * (1. - hole);
      float strip = band(y, w.x - .1, w.y + .08, fy) * (1. - smoothstep(w.w - fz, w.w + fz, abs(z))) * (1. - leaf) * (1. - hole); if (c != 6) base = mix(base, vec3(.022, .025, .03), strip);
      float glass = band(y, w.x, w.y, fy) * (1. - smoothstep(w.w - .12 - fz, w.w - .12 + fz, abs(z))); if (w.z > 0.) { float b = abs(fract(z / w.z) - .5) * w.z; glass *= mix(1. - smoothstep(w.z * .5 - .07 - fz, w.z * .5 - .07 + fz, b), 1. - .14 / w.z, smoothstep(.2, .8, fz)); }
      if (c == 6) glass = max(glass * step(abs(z), 6.1), band(y, 3.3, 4.02, fy) * band(abs(z), 0., 11.9, fz) * (1. - smoothstep(.42 * 1.6, .47 * 1.6, abs(fract(z / 1.6) - .5) * 1.6)));
      float light = band(u, .1, q.z - .1, fz) * band(y, 1.28, q.w - .14, fy) * leaf; glass = glass * (1. - leaf) * (1. - hole);
      if (c != 6) base = mix(base, vTrim, leaf); base *= 1. - .6 * min(1., .012 / fz) * (1. - smoothstep(.012, .012 + fz, min(abs(u), abs(u - q.z)))) * band(y, floor_, q.w, fy);
      pane = max(pane, side * max(glass, light)); base = mix(base, vec3(.012, .015, .018), pane); float seen = max(pane, hole * side);
      if (seen > .01) { vec3 d = normalize(p - vEye), in_ = saloon(p, d, c == 6 ? (y > 2.8 ? 2.75 : .6) : .82, c == 6 ? (y > 2.8 ? 4.6 : 2.65) : 2.95, c == 6 ? 12.3 : 40., normalize(vDay - cameraPosition), away); aGlow += in_ * seen * mix(.8, 1., hole); base = mix(base, vec3(0.), hole * side); }
      if (hole > .5) aGloss = 0.;
    }
    if (pane > .5 && aGloss > .5) aGloss = 2.; }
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
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
attribute vec4 aP, aQ, aW; varying vec2 vS; varying vec4 vW; vec2 bend(float t) { float u = 1. - t; return aP.xy * u * u * u + aP.zw * 3. * u * u * t + aQ.xy * 3. * u * t * t + aQ.zw * t * t * t; }`)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = vec3(0., 1., 0.);').replace('#include <begin_vertex>', `float t = position.z; vec2 c = bend(t), g = bend(min(t + .02, 1.)) - bend(max(t - .02, 0.)); g /= max(length(g), 1e-4); vec3 transformed = vec3(c.x - g.y * position.x * mix(aW.y, aW.z, t), aW.x, c.y + g.x * position.x * mix(aW.y, aW.z, t)); vS = vec2(position.x, t); vW = vec4(aW.w, aW.y, aW.z, distance(aP.xy, aQ.zw));`)
      .replace('#include <logdepthbuf_vertex>', 'mvPosition.xyz *= .9985; gl_Position = projectionMatrix * mvPosition;\n#include <logdepthbuf_vertex>')
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec2 vS; varying vec4 vW; float dot_(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); } float soft_(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(dot_(i), dot_(i + vec2(1., 0.)), f.x), mix(dot_(i + vec2(0., 1.)), dot_(i + vec2(1.)), f.x), f.y); }`)
      .replace('#include <color_fragment>', /* glsl */`{ float a;
  if (vW.x < 0.) { diffuseColor.rgb = vec3(0.); vec2 q = vec2(max(abs(vS.x) - .5, 0.) / .5, max(abs(vS.y * 2. - 1.) - .86, 0.) / .14); a = -vW.x * (1. - smoothstep(0., 1., length(q))); }
  else { // churned water in the middle, and the two arms of the V; foam comes and goes in patches that stay where they are
    float wide = mix(vW.y, vW.z, vS.y), x = abs(vS.x) * wide, t = vS.y, px = fwidth(vDay.x) + fwidth(vDay.z); vec2 g = vDay.xz * 1.5; float n = mix(soft_(g) * .6 + soft_(g * 2.7 + 9.) * .4, .5, smoothstep(.4, 1.6, px)), core = vW.y * (.62 + .9 * t);
    float mid = (1. - smoothstep(core * .45, core, x)) * (1. - t) * (1. - t) * smoothstep(.0, .03, t), arm = band_(x - wide * .82, wide * .1 + .05 + px * .5) * pow(1. - t, 1.6) * .75; a = vW.x * clamp(mid * smoothstep(.62 - .5 * (1. - t), .75, n + .22) + arm * smoothstep(.35, .7, n), 0., 1.); diffuseColor.rgb = vec3(.78, .84, .86); }
  diffuseColor.a = a; if (a < .004) discard; }`).replace('float soft_(', 'float band_(float x, float w) { return 1. - smoothstep(0., 1., abs(x) / w); } float soft_(')
  }
  m.customProgramCacheKey = () => 'rides flats'; return share(m)
}
/** Lamps: never smaller than about 2 pixels, dimmer instead. aGlow: colour x power, and how wide the light looks, metres. */
export const glows = (pixel: { value: number }, /** metres over which a lamp fades in the air */ clear: { value: number }) => new ShaderMaterial({ transparent: true, depthWrite: false, blending: AdditiveBlending, uniforms: { uPixel: pixel, uClear: clear }, vertexShader: /* glsl */`
attribute vec4 aGlow; uniform float uPixel, uClear; varying vec3 vC;
void main() { vec4 mv = modelViewMatrix * vec4(position, 1.); float d = length(mv.xyz), px = aGlow.w * 4. / (d * uPixel), least = 2.2; vC = aGlow.rgb * min(1., px * px / (least * least) + .4 * exp(-d / 6000.)) * exp(-d / uClear); gl_PointSize = clamp(px, least, 48.); mv.xyz *= .998; gl_Position = projectionMatrix * mv; }`,
fragmentShader: 'varying vec3 vC; void main() { vec2 p = gl_PointCoord * 2. - 1.; float r = dot(p, p); if (r > 1.) discard; gl_FragColor = vec4(vC * (exp(-r * 5.) * (1. - r) + .8 * smoothstep(.12, .02, r)), 1.); }' }) as Material
