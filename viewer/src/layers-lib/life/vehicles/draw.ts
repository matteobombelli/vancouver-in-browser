import { AddEquation, AdditiveBlending, ConstantAlphaFactor, CustomBlending, DoubleSide, DstColorFactor, MaxEquation, MeshBasicMaterial, MeshDepthMaterial, MeshStandardMaterial, OneFactor, OneMinusDstAlphaFactor, OneMinusSrcAlphaFactor, ShaderMaterial, UniformsLib, UniformsUtils, Vector2, ZeroFactor, type IUniform, type Material } from 'three'
import { DAY, share } from '../../../core/day'
import { POSE } from '../host'
import { KIND } from './kinds'
import { AHEAD, POOL } from './looks'
import { bodywork } from './paint'
import { JOINTS, PLACE } from './place'
import { DOTS, H, ROWS, TOP, W, WORD } from './signs'
/** The materials of moving vehicles. All take their places from the simulation's textures (place.ts). */
type Uniforms = Record<string, IUniform>
const use = (m: Material, name: string, u: Uniforms, change: (s: { vertexShader: string; fragmentShader: string }) => void) => { m.onBeforeCompile = s => { Object.assign(s.uniforms, u); change(s) }; m.customProgramCacheKey = () => 'traffic ' + name }
/** Which lamps burn: in front, behind, the two indicators; whichever of them blinks is on for half of .72 s. */
const LAMPS = /* glsl */`
uniform float uLamps; // by day, in rain and fog: which share of the drivers have switched on
float isOn(float seed, float night) { return max(night, step(fract(seed * .377) + .001, uLamps)); }
float blink(float seed) { return step(fract(uDayTime * 1.39 + seed * .618), .5); }
vec4 lamps(int flags, float seed, float night, bool cycle) {
  float b = blink(seed), on = isOn(seed, night); return vec4(cycle ? on * 2.5 : max(mix(1.15, 4., night), on * 2.6), cycle ? on * (.6 + 1.8 * step(fract(uDayTime * 1.7 + seed * .37), .5)) : max(on * mix(.5, 1.3, night), (flags & 1) != 0 ? mix(1.3 + .5 * on, 2.7, night) : 0.), (flags & 2) != 0 ? b : 0., (flags & 4) != 0 ? b : 0.);
}
`
const WHAT = { none: 0, cabin: 1, saloon: 2, open: 3, sign: 4, letters: 5, amber: 6, beacon: 7, board: 8, head: 9, tail: 10 }
export function bodies(u: Uniforms) {
  const m = new MeshStandardMaterial({ vertexColors: true, roughness: .35, metalness: .15, side: DoubleSide })
  use(m, 'bodies', u, s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
${PLACE}${LAMPS} uniform float uDayNight;
varying float vPart, vTop; varying vec4 vModel; varying vec3 vDoor, vEye; varying vec2 vUv_, vWhat; varying vec4 vLit, vSeat, vRoom; varying vec3 vUnder; varying float vSelf; // the same at all corners; \`flat\` would make the driver sort the corners anew`)
      .replace('#include <color_vertex>', `vehicle();
{ vec4 kind = joint(ownKind, 0), more = looks(ownSlot, 3), last = looks(ownSlot, 4); int p = ownPart; vec3 c = ownColour, paint = paintOf(ownThings.w); int what = 0; float as = float(p), seed = lifeLook.y;
  if (p == 0) c = paint; else if (p == 7) as = 0.; else if (p == 8) as = 2.;
  else if (p == 26) { c = paintOf(more.x); as = 0.; } else if (p == 20) { c = paintOf(more.x); as = 2.; } else if (p == 21) { c = paintOf(more.y); as = 2.; } else if (p == 22) { c = paintOf(more.z); as = 2.; }
  else if (p == 23) { c = paintOf(more.w); as = 2.; } else if (p == 24) { c = paintOf(last.x); as = 0.; } else if (p == 25) { c = paintOf(last.y); as = 2.; }
  else if (p == 1) what = kind.y > .5 && !ownFar ? ${WHAT.cabin} : 0; else if (p == 13) { as = 1.; what = ${WHAT.saloon}; } else if (p == 14) { as = 2.; what = ${WHAT.open}; } else if (p == 3) what = ${WHAT.head}; else if (p == 4) what = ${WHAT.tail};
  else if (p >= 9) { as = 5.; what = p == 9 ? ${WHAT.sign} : p == 10 ? ${WHAT.letters} : p == 11 ? ${WHAT.amber} : p == 12 ? ${WHAT.beacon} : ${WHAT.board}; }
  else if (p == 6 && ownSpin > 0. && kind.x < .5) c *= paintOf(last.z);
  if (ownSpin > 0. && (p == 6 || p == 2)) c = mix(c, vec3(.17) * paintOf(last.z), smoothstep(5., 13., lifeSpeed) * (kind.x > .5 ? 0. : .85)); // too quick to see the spokes
  vColor = vec4(c, 1.); vPart = as; vTop = ownFar ? 0. : ownNormal.y; vModel = ownFar ? vec4(0.) : vec4(ownAt, dot(ownNormal, lifeTurn[0]));
  vDoor = ownFar ? vec3(99.) : joint(ownKind, 29).xyz; vEye = transpose(lifeTurn) * (cameraPosition - lifeAt); vWhat = vec2(what, ownMore >> 2); vUv_ = vec2(ownMore & 1, ownMore >> 1 & 1);
  vLit = lamps(int(ownThings.z) & 15, seed, uDayNight, kind.x > .5 && ownKind != ${KIND.motorcycle}); vSeat = joint(ownKind, 30); vRoom = joint(ownKind, 31); vSelf = seed;
  vUnder = what == ${WHAT.letters} ? c.b > .5 && ownMore >> 2 == 1 ? vec3(.0086, .0497, .2384) : ownMore >> 2 == 4 ? vec3(.88, .82, .64) : paint : vec3(ownKind == ${KIND['long bus tail']} || ownKind == ${KIND['long trolley tail']} ? texelFetch(uLifeLook, ivec2(int(lifeLook.z) & 63, int(lifeLook.z) / 64), 0).z : lifeLook.z, float(int(ownThings.z) >> 3 & 1), kind.w);
}`)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = ownNormal;').replace('#include <begin_vertex>', 'vec3 transformed = ownAll;')
    s.fragmentShader = bodywork(s.fragmentShader, 'vec2(vSelf * .37)').replace('#include <common>', `#include <common>
varying vec3 vEye; varying vec2 vUv_, vWhat; varying vec4 vLit, vSeat, vRoom; varying vec3 vUnder; varying float vSelf; uniform sampler2D uWords;
#define LIFE_NIGHT uDayNight
`).replace('void main() {', INSIDE + 'void main() {')
      .replace('#include <roughnessmap_fragment>', `
float far_ = distance(vDay, cameraPosition), letter = 0.; int what = int(vWhat.x + .5), which = int(vWhat.y + .5); if (what == ${WHAT.open}) diffuseColor.rgb = vec3(0.);
if (what == ${WHAT.letters}) { vec2 cell = vec2((which - 1) % 2, (which - 1) / 2), at = (cell + vec2(vUv_.x, 1. - vUv_.y)) * vec2(${W / 2}., ${WORD}.); diffuseColor.rgb = mix(vUnder, diffuseColor.rgb, texture(uWords, at / vec2(${W}., ${H}.)).r); }
#include <roughnessmap_fragment>`)
      .replace('#include <lights_physical_fragment>', `
if (what > 0) {
  vec3 glow = vec3(0.); vec3 look = normalize(vModel.xyz - vEye), out_ = normalize(vDay - cameraPosition); float side = vModel.x < 0. ? vLit.z : vLit.w, bend = pow(1. - clamp(abs(dot(out_, inverseTransformDirection(normal, viewMatrix))), 0., 1.), 3.); eyeFar = far_;
  vec3 amber = vec3(1., .36, .03);
  if (what == ${WHAT.cabin}) { float near = 1. - smoothstep(24., 42., far_); if (near > 0.) glow = cabin(vModel.xyz, look) * near * (1. - bend); }
  else if (what == ${WHAT.saloon} || what == ${WHAT.open}) glow = saloon(vModel.xyz, look, out_, far_) * (what == ${WHAT.open} ? 1. : (1. - bend) * .8);
  else if (what == ${WHAT.sign}) glow = routeSign(vUv_, int(vUnder.x + .5), which == 1);
  else if (what == ${WHAT.head}) { bool turns = vUnder.z > .5 && side > .5 && abs(vModel.x) > .62; glow = turns ? amber * 3. : vec3(1., .97, .9) * vLit.x * smoothstep(.0, .08, vLit.x); }
  else if (what == ${WHAT.tail}) { bool turns = vUnder.z > .5 && side > .5 && abs(vModel.x) > .68; glow = turns ? amber * 2.6 : vec3(1., .02, .008) * vLit.y; }
  else if (what == ${WHAT.amber}) glow = amber * side * 3.;
  else if (what == ${WHAT.beacon}) { float s = vModel.x < 0. ? 0. : .5; glow = vColor.rgb * 8. * vUnder.y * step(fract(uDayTime * 1.9 + s), .5) * (.4 + .6 * step(fract(uDayTime * 9.5), .6)); }
  else if (what == ${WHAT.board}) glow = vColor.rgb * mix(.12, .95, LIFE_NIGHT);
  totalEmissiveRadiance += glow;
}
#include <lights_physical_fragment>`)
  })
  return share(m)
}
/** What is seen through the glass: no geometry, the line of sight is followed through a cabin made of eggs. */
const INSIDE = /* glsl */`
float chance(float n) { return fract(sin(n * 12.9898 + floor(vSelf + .5) * .0137) * 43758.5453); }
float egg(vec3 o, vec3 d, vec3 c, vec3 r) { vec3 p = (o - c) / r, q = d / r; float a = dot(q, q), b = dot(p, q), k = b * b - a * (dot(p, p) - 1.); return k < 0. ? 1e9 : (-b - sqrt(k)) / a; }
float rod(vec3 o, vec3 d, vec3 a, vec3 b, float r) { // a bar with round ends
  vec3 q = b - a, p = o - a; float qq = dot(q, q), qd = dot(q, d), qp = dot(q, p), dd = dot(d, d), A = qq * dd - qd * qd, B = qq * dot(p, d) - qp * qd, C = qq * dot(p, p) - qp * qp - r * r * qq, h = B * B - A * C; if (h < 0.) return 1e9;
  float t = (-B - sqrt(h)) / A, y = qp + t * qd; if (y > 0. && y < qq) return t; if (y > 0.) p = o - b; B = dot(p, d); h = B * B - dd * (dot(p, p) - r * r); return h < 0. ? 1e9 : (-B - sqrt(h)) / dd; }
bool first(float a, inout float t) { if (a <= 0. || a >= t) return false; t = a; return true; }
vec3 skinOf(float who) { float k = chance(who + .3); return mix(vec3(.62, .39, .27), vec3(.11, .05, .03), k * k); }
vec3 clothOf(float who) { return mix(vec3(.02, .024, .03), .5 + .5 * cos(vec3(0., 2.1, 4.2) + chance(who + .7) * 6.28), chance(who + .3) * .22) * (.3 + .5 * chance(who + .11)); }
vec3 hairOf(float who) { float k = chance(who + .7); return mix(vec3(.012, .009, .007), vec3(.2, .13, .07), k * k * k); }
const int BUS = 0, STANDS = 1, DRIVES = 2, RIDES = 3; // how somebody sits or stands
/** Somebody as seen from the sidewalk, a dozen metres off or less: face, hair, neck, shoulders, arms, hands; at the wheel, or holding on, or with a phone. Nobody in particular. */
void person(vec3 o, vec3 d, vec3 head, float who, int how, inout float t, inout vec3 c) {
  o -= head; bool up = how == STANDS; if (egg(o, d, up ? vec3(0., -.7, -.04) : vec3(0., -.36, -.14), up ? vec3(.46, 1.12, .4) : vec3(.42, .66, .56)) >= t) return;
  vec3 skin = skinOf(who), cloth = clothOf(who) + .01, hair = hairOf(who), p; float kind = chance(who + .7), odd = chance(who + .9); bool longer = kind > .5, phone = how != DRIVES && odd < .35;
  if (odd > .86) hair = vec3(.3, .29, .28); if (odd > .6 && odd < .68) hair = clothOf(who + 3.) * 2.; // grey; a hat
  if (first(min(egg(o, d, vec3(0.), vec3(.074, .108, .094)), min(egg(o, d, vec3(0., -.06, -.024), vec3(.054, .066, .068)), egg(o, d, vec3(0., -.022, -.094), vec3(.013, .024, .022)))), t)) {
    p = o + d * t; float e = smoothstep(.02, .007, abs(p.y - .004)) * smoothstep(.022, .012, abs(abs(p.x) - .031)), m = smoothstep(.008, .003, abs(p.y + .066)) * smoothstep(.028, .018, abs(p.x)); c = skin * (.66 + 3. * p.y) * (p.z < -.03 ? 1. - .6 * e - .35 * m : 1.); }
  float a = egg(o, d, vec3(0., .02, .014), vec3(.084, .106, .099)); p = o + d * a; if (!(p.z < -.03 && p.y < .06) && !(!longer && p.y < -.025 && p.z < .045) && first(a, t)) c = hair * (.7 + 3. * p.y);
  if (longer && first(egg(o, d, vec3(0., -.11, .048), vec3(.086, .165, .058)), t)) c = hair * .7;
  if (first(rod(o, d, vec3(0., -.07, .012), vec3(0., -.2, .03), .046), t)) c = skin * .45;
  if (first(min(rod(o, d, vec3(-.145, -.262, .035), vec3(.145, -.262, .035), .068), egg(o, d, vec3(0., -.46, .035), vec3(.172, .3, .118))), t)) { p = o + d * t; c = cloth * (.62 + .38 * smoothstep(-.4, -.19, p.y)); if (p.z < 0. && abs(p.x) < (p.y + .4) * .3) c = kind > .35 ? clothOf(who + 7.) * 1.6 + .03 : skin * .6; }
  for (float s = -1.; s < 2.; s += 2.) {
    vec3 sh = vec3(s * .196, -.28, .035), el = vec3(s * .235, -.52, .01), ha = vec3(s * .07, -.57, -.22); if (how == DRIVES) { el = vec3(s * .25, -.47, -.13); ha = vec3(s * .165, -.35, -.39); } else if (up) { bool holds = s * (kind - .5) > 0.; el = holds ? vec3(s * .3, -.16, -.12) : vec3(s * .24, -.54, .05); ha = holds ? vec3(s * .22, .14, -.17) : phone ? vec3(s * .05, -.33, -.27) : vec3(s * .23, -.79, -.05); } else if (phone) ha = vec3(s * .035, -.4, -.27);
    if (first(min(rod(o, d, sh, el, .047), rod(o, d, el, ha, .036)), t)) c = cloth * (.5 + .5 * smoothstep(-.6, -.2, o.y + d.y * t)); if (first(egg(o, d, ha, vec3(.036, .042, .042)), t)) c = skin * .75;
    if (how >= DRIVES && first(rod(o, d, vec3(s * .09, -.66, 0.), vec3(s * .12, -.63, -.42), .072), t) || up && first(rod(o, d, vec3(s * .085, -.7, .03), vec3(s * .1, -1.6, .03), .072), t)) c = vec3(.016, .02, .032) * (.6 + kind);
  }
  if (phone && first(egg(o, d, vec3(0., up ? -.29 : -.36, -.29), vec3(.038, .07, .012)), t)) c = d.z < 0. ? mix(vec3(.05), vec3(.5, .7, 1.), uDayNight) : vec3(.012);
  if (how == DRIVES) { const vec3 N = vec3(0., .4, .917), M = vec3(0., -.37, -.43); a = dot(M - o, N) / dot(d, N); float r = length(o + d * a - M); if ((abs(r - .178) < .014 || r < .05) && first(a, t)) c = vec3(.012); }
}
float eyeFar = 0.; // metres from the eye to the glass
void sitter(vec3 o, vec3 d, vec3 head, float who, int how, inout float t, inout vec3 c) {
  if (eyeFar < 10. + 3. * chance(who + .2)) { person(o, d, head, who, how, t, c); return; }
  bool upright = how == STANDS; vec3 r = vec3(.08, .118, .1); float a = egg(o, d, head, r), kind = chance(who + .7);
  if (first(a, t)) { vec3 n = (o + d * a - head) / r; bool hair = n.y > .42 + n.z * -.5 || n.z > .25 && n.y > (kind > .5 ? -.9 : -.2); c = (hair ? hairOf(who) : skinOf(who)) * (.62 + .38 * n.y); }
  vec3 at = head + (upright ? vec3(0., -.41, .02) : vec3(0., -.36, .05)); r = upright ? vec3(.2, .34, .13) : vec3(.215, .3, .14); a = egg(o, d, at, r);
  if (first(a, t)) c = clothOf(who) * (.6 + .4 * (o.y + d.y * a - at.y) / r.y) + .01;
  if (upright) for (float e = -.09; e < .1; e += .18) if (first(egg(o, d, head + vec3(e, -1.14, .02), vec3(.09, .52, .11)), t)) c = vec3(.016, .02, .032) * (.6 + kind);
}
void seat(vec3 o, vec3 d, vec3 head, inout float t, inout vec3 c) { // back and headrest
  float a = min(egg(o, d, head + vec3(0., -.03, .19), vec3(.13, .1, .05)), egg(o, d, head + vec3(0., -.5, .22), vec3(.25, .4, .09))); if (a > 0. && a < t) { t = a; c = vec3(.017); }
}
vec3 inLight() { return uDayLow * .55 * (1. - uDayNight) + lampLight(vDay) * .35 + vec3(.004, .005, .007) * uDayNight; }
vec3 cabin(vec3 o, vec3 d) {
  float t = 1e8; vec3 c = vec3(0.), head = vSeat.xyz, by = head * vec3(-1., 1., 1.) + vec3(0., (chance(3.) - .5) * .1, .04); head.y += (chance(1.) - .5) * .09;
  seat(o, d, head, t, c); seat(o, d, by, t, c); sitter(o, d, head, 1.7, DRIVES, t, c); if (chance(5.) < .34) sitter(o, d, by, 2.9, RIDES, t, c);
  if (vUnder.z > .5 && head.z > -.3) for (int i = 0; i < 2; i++) if (chance(7. + float(i)) < .13) sitter(o, d, vec3(i == 0 ? -.36 : .36, head.y - .04, head.z + .86), 4.1 + float(i), RIDES, t, c);
  return t < 1e7 ? c * inLight() : vec3(0.);
}
vec3 saloon(vec3 o, vec3 d, vec3 world, float away) {
  vec3 lamp = mix(uDayLow * .42, vec3(.86, .93, .9), uDayNight), plain = lamp * mix(.1, .42, uDayNight); float near = 1. - smoothstep(45., 75., away); if (near <= 0.) return plain;
  const float HALF = 1.24; vec3 lo = vec3(-HALF, vRoom.z, vRoom.x), hi = vec3(HALF, vRoom.w, vRoom.y); o = clamp(o, lo + .002, hi - .002); d += vec3(equal(d, vec3(0.))) * 1e-5;
  vec3 k = (mix(lo, hi, step(0., d)) - o) / d; float t = min(k.x, min(k.y, k.z)); vec3 p = o + d * t, c;
  if (t == k.y) c = d.y > 0. ? vec3(.5) + step(abs(abs(p.x) - .66), .09) * mix(.6, 1.6, uDayNight) : vec3(.075, .08, .09);
  else { bool window = p.y > 1.14 && p.y < 2.4 && (t == k.x ? abs(fract((p.z - vRoom.x) / 1.45) - .5) < .46 : p.z < 0. && vRoom.x < -4.); c = window ? mirror(world, .22) * (1. - .8 * uDayNight) * .8 / max(lamp, .05) + .02 : p.y > 2.4 ? vec3(.42) : vec3(.3, .31, .32); }
  float s = d.z < 0. ? -1. : 1., row = .84, first = floor((o.z - vRoom.x) / row);
  for (int i = 0; i < 7; i++) {
    float n = first + s * float(i), z = vRoom.x + (n + .5) * row; if ((z - o.z) * s > t * abs(d.z) + .5) break; if (z > vRoom.y - .3 || z < vRoom.x || vSeat.y > 0. && z < vRoom.x + 1.9) continue;
    for (float e = -1.; e < 2.; e += 2.) {
      float a = (z + .24 - o.z) / d.z; vec2 b = (o.xy + d.xy * a - vec2(e * .76, vRoom.z + .52)) / vec2(.44, .5); if (a > 0. && a < t && dot(b * b * b, b * b * b) < 1.) { t = a; c = (d.z < 0. ? vec3(.03, .06, .15) : vec3(.05, .055, .065)) * (.75 + .25 * b.y) * (abs(b.x) < .03 ? .3 : 1.); } // the back of a double seat
      for (float x = .52; x < 1.1; x += .46) { float w = n * 9.7 + e * 2.3 + x * 5.; if (chance(w) < .4) sitter(o, d, vec3(e * x, vRoom.z + 1.24 + .06 * chance(w + 1.), z), w, BUS, t, c); }
    }
    if (chance(n * 3.1 + .5) < .34) { float x = chance(n) * .5 - .25; sitter(o, d, vec3(x, vRoom.z + 1.6 + .12 * chance(n + 2.), z + .3), n * 5.3, STANDS, t, c); }
    float q = (z + .4 - o.z) / d.z; vec2 f = d.xz / length(d.xz), g = vec2((int(abs(n)) & 1) == 0 ? -.3 : .3, z + .4) - o.xz; float along = dot(g, f); if (along > 0. && abs(g.x * f.y - g.y * f.x) < .018 && along / length(d.xz) < t) { t = along / length(d.xz); c = vec3(.75, .5, .06); } // a bar to hold on to
  }
  if (vSeat.y > 0.) sitter(o, d, vSeat.xyz, 1.7, DRIVES, t, c);
  return mix(plain, c * lamp, near);
}
/** Rows of amber lamps: each a dot when near, their mean when far. */
vec3 routeSign(vec2 at, int no, bool numberOnly) {
  if (no < 0 || no >= ${((H - TOP) / ROWS) * (W / DOTS)}) return vec3(0.); vec2 dots = vec2(at.x * (numberOnly ? 30. : ${DOTS}.), (1. - at.y) * ${ROWS}.), px = fwidth(dots), from = vec2(no % ${W / DOTS} * ${DOTS}, ${TOP} + no / ${W / DOTS} * ${ROWS}), size = vec2(${W}., ${H}.);
  float on = textureLod(uWords, (from + floor(dots) + .5) / size, 0.).r * smoothstep(.55, .3, length(fract(dots) - .5)) * 1.9, mean = textureGrad(uWords, (from + clamp(dots, vec2(.5), vec2(${DOTS}., ${ROWS}.) - .5)) / size, dFdx(dots) / size, dFdy(dots) / size).r * .95;
  return vec3(1., .52, .06) * mix(on, mean, smoothstep(.25, .6, max(px.x, px.y))) * mix(1.5, 1.7, uDayNight);
}
`
/** The same for the sun's map: a coarser model, so it is moved away from the sun a little, or it would throw patches of shade on the finer one it stands in for. */
export function shades(u: Uniforms) { const m = new MeshDepthMaterial({ side: DoubleSide }); use(m, 'shades', u, s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform vec3 uDaySun;\n' + PLACE).replace('#include <begin_vertex>', 'vehicle(); vec3 transformed = ownAll - uDaySun * .16;') }); return m }
const HEADER = `in int aSlot; uniform float uDayTime, uDayNight; ${POSE}${JOINTS}`
/** A soft dark patch under each, drawn out away from the sun: the one of the parked cars (paint.ts). */
export function patches(u: Uniforms) {
  const m = new MeshBasicMaterial({ color: 0, transparent: true, depthWrite: false })
  use(m, 'patches', u, s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\n${HEADER} uniform vec3 uDaySun; out vec2 vQ; out float vFade;`).replace('#include <begin_vertex>', `
vec3 transformed; { pose(aSlot); vec4 size = joint(int(lifeLook.x + .5), 25); vec3 a = lifeTurn[0] * size.x * (size.x < 1. ? 1. : 1.3), c = lifeTurn[2] * size.y * (size.y > 9. ? 1.06 : 1.2);
  vec2 cast_ = -uDaySun.xz / max(uDaySun.y, .35) * size.z * .5 * (1. - uDayNight), local = vec2(dot(a.xz, cast_) / dot(a, a), dot(c.xz, cast_) / dot(c, c)), q = position.xz; vQ = q * 2.;
  if (dot(q, local) > 0.) q += local * min(1., 2.5 * dot(q, local) / max(length(local), 1e-4)); transformed = lifeAt + a * q.x + c * q.y + vec3(0., .045, 0.);
  vFade = size.w * born(lifeAt) * (1. - smoothstep(350., 500., distance(cameraPosition, lifeAt))); }`)
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nin vec2 vQ; in float vFade;').replace('#include <opaque_fragment>', `#include <opaque_fragment>
{ vec2 q = max(abs(vQ) - vec2(.45, .62), 0.) / vec2(.55, .38); gl_FragColor.a = vFade * (1. - smoothstep(0., 1., length(q))); }`)
  })
  return m
}
/** The light of the headlamps on the road, a strip a lamp that follows the ground (looks.ts). It multiplies what is there, as light does, so lanes, grain and wet show; and however many pools
 *  meet, together they do no more than MOST, about twice the light of a street lamp. For that the strips are drawn twice. First they are only counted, in the picture's alpha, which nobody else uses
 *  and which is 1 on every surface: each pool takes away a share of what is left above 1 - MOST (and lifts black asphalt to BLACK, the brighter of the two, so this does not add up either).
 *  Then the picture is multiplied by 2 - alpha, and alpha is 1 again: where strips overlap, the second finds nothing left to do.
 *  Corners: position.x across, -1 or 1; y = how far ahead (0 the bumper, 1-4 AHEAD); z = which lamp. */
const MOST = .55, BLACK = [.215, .212, .203]
export function pools(u: Uniforms, count: boolean) {
  return new ShaderMaterial({
    uniforms: u, transparent: true, depthWrite: false, side: DoubleSide, blending: CustomBlending,
    ...count ? { blendEquation: MaxEquation, blendEquationAlpha: AddEquation, blendSrc: OneFactor, blendDst: OneFactor, blendSrcAlpha: ConstantAlphaFactor, blendDstAlpha: OneMinusSrcAlphaFactor, blendAlpha: 1 - MOST }
      : { blendSrc: DstColorFactor, blendDst: OneMinusDstAlphaFactor, blendSrcAlpha: OneFactor, blendDstAlpha: ZeroFactor },
    vertexShader: /* glsl */`
${HEADER} out vec2 at; out float power;
void main() {
  pose(aSlot); int kind = int(lifeLook.x + .5), row = int(position.y + .5); vec4 k = joint(kind, 0), lamp = joint(kind, 26), size = joint(kind, 25), up = mix(looks(aSlot, 5), looks(aSlot, 6), uLifeMix); const float FAR[5] = float[](${[0, ...AHEAD].map(x => x.toFixed(1)).join(', ')});
  bool one = lamp.x == 0., cycle = one && kind != ${KIND.motorcycle}; float d = FAR[row], reach = cycle ? .45 : 1., wide = (.9 + d * .3) * (cycle ? .6 : 1.); d *= reach;
  vec3 p = lifeAt + lifeTurn * vec3((one ? 0. : lamp.x * position.z) + position.z * (one ? 0. : .012 * d) + position.x * wide + d * .02, 0., -size.y * .5 - d); p.y = lifeAt.y + (row == 0 ? size.y * .5 * lifeTurn[2].y * -1. : up[max(row - 1, 0)]) + .05;
  at = vec2(position.x, FAR[row]); float away = distance(cameraPosition, p); power = uDayNight * (cycle ? .2 : one ? .42 : .3) * (1. - smoothstep(${(POOL * .7).toFixed(1)}, ${POOL.toFixed(1)}, distance(cameraPosition, lifeAt))) * born(lifeAt);
  p += (cameraPosition - p) / away * min(.12 + away * .006, away * .5); gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.); if (lamp.y == 0. || one && position.z > 0. || power < .004) gl_Position = vec4(0.);
}`,
    fragmentShader: /* glsl */`
in vec2 at; in float power;
void main() { float x = 1. - at.x * at.x, d = at.y; ${count ? `x *= x * smoothstep(.2, 4.5, d) * (1. - smoothstep(9., 25., d) * .75) * (1. - smoothstep(17., 25., d)); gl_FragColor = vec4(vec3(${BLACK}) * min(x * power * 3.3, 1.), x * power);` : 'gl_FragColor = vec4(1.);'} }`,
  })
}
/** What wheels throw up from a wet road: one soft cloud behind each, as wide as an egg of that length looks from where one stands. */
export function sprays(u: Uniforms) {
  return new ShaderMaterial({
    uniforms: { ...UniformsUtils.merge([UniformsLib.fog]), ...u }, fog: true, transparent: true, depthWrite: false,
    vertexShader: /* glsl */`
#include <fog_pars_vertex>
in int aSlot; uniform float uWet; ${DAY}${POSE}${JOINTS} out vec3 colour; out vec4 at; out float power;
void main() {
  pose(aSlot); vec4 size = joint(int(lifeLook.x + .5), 25); float v = lifeSpeed, heavy = smoothstep(2., 3., size.z), far = 1.2 + v * .26; vec3 egg = vec3(size.x * .62, (.3 + v * .035) * (1. + .6 * heavy), far * .5), mid = lifeAt + lifeTurn * vec3(0., egg.y * .75, size.y * .5 + far * .5 - .5);
  vec3 right = vec3(viewMatrix[0].x, viewMatrix[1].x, viewMatrix[2].x), up = vec3(viewMatrix[0].y, viewMatrix[1].y, viewMatrix[2].y), p = mid + 2.6 * (right * position.x * length(right * lifeTurn * egg) + up * position.y * length(up * lifeTurn * egg)); float away = distance(cameraPosition, mid);
  at = vec4(position.xy * 2., p.y - lifeAt.y, lifeLook.y); power = uWet * smoothstep(2., 13., v) * (.55 + .25 * heavy) * smoothstep(1.5, 6., away) * (1. - smoothstep(180., 250., away));
  vec3 grey = mix(vec3(dot(uDayLow, vec3(.3, .6, .1))), uDayLow, .35); colour = mix(grey * .66, lampLight(mid) * .22 + vec3(.03, .004, .003) + grey, uDayNight); vec4 mvPosition = viewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * mvPosition; if (power < .004) gl_Position = vec4(0.);
  #include <fog_vertex>
}`,
    fragmentShader: /* glsl */`
#include <fog_pars_fragment>
uniform float uDayTime; in vec3 colour; in vec4 at; in float power;
float grain(vec2 p) { vec2 i = floor(p), f = p - i; f *= f * (3. - 2. * f); vec4 h = fract(sin(vec4(0., 1., 57., 58.) + dot(i, vec2(1., 57.))) * 43758.5453); return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y); }
void main() {
  float r = dot(at.xy, at.xy); vec2 p = at.xy * 3. + at.w + vec2(0., -uDayTime * 2.); gl_FragColor = vec4(colour, power * (1. - smoothstep(.1, 1., r)) * smoothstep(.02, .4, at.z) * (.45 + .75 * grain(p) + .35 * grain(p * 2.7)));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}`,
  })
}
export const screen = new Vector2()
/** Lamps as points of light, as the street lamps are (layers/lamps.ts): a core that never gets thinner than a pixel and a soft halo. Corners: position.xy; position.z = which lamp: 0, 1 in front, 2, 3 behind, 4-7 indicators, 8, 9 blue lights. */
export function glows(u: Uniforms) {
  return new ShaderMaterial({
    uniforms: { ...UniformsUtils.merge([UniformsLib.fog]), ...u, uScreen: { value: screen } }, fog: true, transparent: true, depthWrite: false, blending: AdditiveBlending,
    vertexShader: /* glsl */`
#include <fog_pars_vertex>
${HEADER}${LAMPS} uniform vec2 uScreen; out vec2 px; out vec3 colour; out float core, halo, peak, soft, reach, white;
void main() {
  pose(aSlot); int kind = int(lifeLook.x + .5), which = int(position.z + .5); vec4 k = joint(kind, 0), things = looks(aSlot, 2); int flags = int(things.z) & 15; bool cycle = k.x > .5 && kind != ${KIND.motorcycle};
  vec4 lit = lamps(flags, lifeLook.y, uDayNight, cycle); float side = which % 2 == 0 ? -1. : 1., night = uDayNight, on = isOn(lifeLook.y, night) * mix(.6, 1., night); bool blue = which >= 8, turn = which >= 4 && !blue, front = blue || (which % 4) < 2;
  vec4 at = joint(kind, blue ? 28 : front ? 26 : 27); vec3 p = vec3(at.x * side * (turn ? 1.22 : 1.), at.yz); float power = 0., size = 1.; colour = vec3(1., .93, .82); bool one = at.x == 0.;
  if (blue) { power = (flags & 8) != 0 ? step(fract(uDayTime * 1.9 + (side < 0. ? 0. : .5)), .5) * 1.4 : 0.; colour = side < 0. ? vec3(1., .06, .04) : vec3(.1, .25, 1.); size = 1.8; }
  else if (turn) { power = (side < 0. ? lit.z : lit.w) * mix(.0, .8, night); colour = vec3(1., .42, .05); size = .8; }
  else if (front) power = on * (cycle ? .45 : 1.); else { power = ((flags & 1) != 0 ? 1.15 : cycle ? lit.y * .3 : .72) * on; colour = vec3(1., .06, .03); size = cycle ? .5 : .85; }
  if (at.y == 0. || one && !blue && side > 0.) power = 0.; if (one) p.x = 0.;
  vec3 world = lifeTurn * p + lifeAt, to = cameraPosition - world; float away = length(to), facing = dot(to / away, lifeTurn[2]) * (front ? -1. : 1.); // seen from in front, or from behind, and from the air
  if (!blue) power *= smoothstep(-.05, .35, facing + .32 * clamp(to.y / away, 0., 1.)); if (!front && !turn && !blue) power *= mix(1., 1.7, smoothstep(150., 400., away)); /* red is lost sooner than white */ power *= born(lifeAt) * (1. - smoothstep(1500., 2200., away));
  vec4 mvPosition = viewMatrix * vec4(world, 1.); float dist = length(mvPosition.xyz), perMetre = .5 * uScreen.y * projectionMatrix[1][1] / dist; mvPosition.xyz *= max(dist - .25, 0.) / dist;
  float floor_ = mix(.62, .95, smoothstep(150., 450., dist)) * max(1., uScreen.x / 2200.); core = max(.075 * size * perMetre, floor_); halo = clamp(.5 * size * perMetre, 2. * core, 90.);
  peak = (front && !turn ? 1.5 : 1.15) * power * mix(1., 1.35, smoothstep(150., 350., dist)) * mix(1., .55, smoothstep(700., 1700., dist)) * mix(.12, 1., smoothstep(6., 40., dist)); white = front && !turn && !blue ? .8 : .12; soft = .34 * smoothstep(1.5, 7., halo) * power * mix(front ? .7 : .4, 1., smoothstep(6., 40., dist)) * (blue ? .3 + .7 * night : 1.); reach = max(3.2 * core, soft > .001 ? 2. * halo : 0.); px = position.xy * reach;
  gl_Position = projectionMatrix * mvPosition; gl_Position.xy += px * 2. / uScreen * gl_Position.w; if (power < .004) gl_Position = vec4(0.);
  #include <fog_vertex>
}`,
    fragmentShader: /* glsl */`
#include <fog_pars_fragment>
uniform float uLamps; in vec2 px; in vec3 colour; in float core, halo, peak, soft, reach, white;
void main() {
  float r = dot(px, px), a = peak * exp(-.5 * r / (core * core)) + soft * pow(max(1. - sqrt(r) / (2. * halo), 0.), 3.5); gl_FragColor = vec4(mix(colour, vec3(1.), clamp(a - .7, 0., white)) * a, 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #ifdef FOG_EXP2
    gl_FragColor.rgb *= exp(-fogDensity * fogDensity * vFogDepth * vFogDepth * mix(1., .4, uLamps)); // lamps are seen through fog that hides the car
  #endif
}`,
  })
}
