import { AddEquation, AdditiveBlending, ConstantAlphaFactor, CustomBlending, DataTexture, DoubleSide, FloatType, DstColorFactor, MaxEquation, MeshBasicMaterial, MeshDepthMaterial, MeshStandardMaterial, OneFactor, OneMinusDstAlphaFactor, OneMinusSrcAlphaFactor, RGBAFormat, ShaderMaterial, UniformsLib, UniformsUtils, Vector2, ZeroFactor, type IUniform, type Material } from 'three'
import { AIR, DAY, airUniforms, share } from '../../../core/day'
import { wetUniforms } from '../../weather/wet'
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
  if ((flags & 16) != 0) return vec4(mix(1.15, .1, night), 0., 0., 0.); float b = blink(seed), on = isOn(seed, night); return vec4(cycle ? on * 2.5 : max(mix(1.15, 4., night), on * 2.6), cycle ? on * (.6 + 1.8 * step(fract(uDayTime * 1.7 + seed * .37), .5)) : max(on * mix(.5, 1.3, night), (flags & 1) != 0 ? mix(1.3 + .5 * on, 2.7, night) : 0.), (flags & 2) != 0 ? b : 0., (flags & 4) != 0 ? b : 0.);
}
`
/** Who and what is seen through the glass, each a row of rods and eggs: a = middle or one end, b = the way to the other end, r = how thick, in metres from the middle of the head; dye = where its colour comes from (own: rgb = seen from behind, w = from in front, below 0: the same), and how light it is there and how much more a metre up.
 *  The first of a row goes round all others. The picture's texels: [a, dye] [b / r, light] [1 / r, more a metre up] [own colour]; a dye below 0 ends the row. Then come where they sit, and who they may be. */
const FORM = { sits: 0, stands: 1, rides: 2, drives: 3, seat: 7, row: 8 }, DYE = { own: 0, phone: 1, skin: 2, face: 3, cap: 4, long: 5, cloth: 6, chest: 7 }, CROWD = 128, PLACES = 9
type V = [number, number, number]; type Rod = [a: V, b: V, r: V, dye: number, light?: number, more?: number, own?: number[]]
function figures() {
  const no: V = [0, 0, 0], all = (r: number): V => [r, r, r], egg = (a: V, r: V, dye: number, light = 1, more = 0, own?: number[]): Rod => [a, no, r, dye, light, more, own], rod = (a: V, b: V, r: number | V, dye: number, light = 1, more = 0, own?: number[]): Rod => [a, [b[0] - a[0], b[1] - a[1], b[2] - a[2]], typeof r === 'number' ? all(r) : r, dye, light, more, own]
  const seat = [egg([0, -.03, .19], [.13, .1, .05], DYE.own, 1, 0, [.017, .017, .017, -1]), egg([0, -.5, .22], [.25, .4, .09], DYE.own, 1, 0, [.017, .017, .017, -1])], round = [egg([0, -.36, -.1], [.46, .75, .62], DYE.own)]
  const body = (how: number, phone: boolean): Rod[] => {
    const up = how === FORM.stands, l = [round[0], egg(no, [.074, .108, .094], DYE.face, .66, 3), egg([0, -.06, -.024], [.054, .066, .068], DYE.face, .66, 3), egg([0, -.022, -.094], [.013, .024, .022], DYE.face, .66, 3), egg([0, .02, .014], [.084, .106, .099], DYE.cap, .7, 3), egg([0, -.11, .048], [.086, .165, .058], DYE.long, .7),
      rod([0, -.07, .012], [0, -.2, .03], .046, DYE.skin, .45), rod([-.145, -.262, .035], [.145, -.262, .035], .068, DYE.chest, 1.34, 1.81), egg([0, -.46, .035], [.172, .3, .118], DYE.chest, 1.34, 1.81)]
    if (up) l[0] = egg([0, -.7, -.04], [.46, 1.12, .4], DYE.own)
    for (const s of [-1, 1]) {
      let el: V = [s * .235, -.52, .01], ha: V = phone ? [s * .035, -.4, -.27] : [s * .07, -.57, -.22]; if (how === FORM.drives) { el = [s * .25, -.47, -.13]; ha = [s * .165, -.35, -.39] }
      if (up) { el = s > 0 ? [.3, -.16, -.12] : [-.24, -.54, .05]; ha = s > 0 ? [.22, .14, -.17] : phone ? [-.05, -.33, -.27] : [-.23, -.79, -.05] } // one hand holds on
      l.push(rod([s * .196, -.28, .035], el, .047, DYE.cloth, 1.25, 1.25), rod(el, ha, .036, DYE.cloth, 1.25, 1.25), egg(ha, [.036, .042, .042], DYE.skin, .75))
      if (how !== FORM.sits) l.push(rod(up ? [s * .085, -.7, .03] : [s * .09, -.66, 0], up ? [s * .1, -1.6, .03] : [s * .12, -.63, -.42], .072, DYE.own, 1, 0, [.018, .022, .035, -1]))
    }
    if (phone) l.push(egg([0, up ? -.29 : -.36, -.29], [.038, .07, .012], DYE.phone, 1, 0, [.5, .7, 1, .012]))
    if (how === FORM.drives) { // the wheel: a dozen short rods and the horn
      const at = (i: number): V => [Math.sin(i * Math.PI / 6) * .178, -.37 + Math.cos(i * Math.PI / 6) * .178 * .917, -.43 - Math.cos(i * Math.PI / 6) * .178 * .4], dark = [.012, .012, .012, -1]; l.push(egg([0, -.37, -.43], [.05, .05, .03], DYE.own, 1, 0, dark)); for (let i = 0; i < 12; i++) l.push(rod(at(i), at(i + 1), .014, DYE.own, 1, 0, dark)) }
    return how === FORM.drives ? [...l, ...seat] : l
  }
  const back = (s: number) => rod([s * .42, .52, .24], [s * 1.1, .52, .24], [.1, .5, .05], DYE.own, .62, .25, [.03, .06, .15, .055]) // in a bus: measured from the floor
  const rows: Rod[][] = []; for (const how of [FORM.sits, FORM.stands, FORM.rides, FORM.drives]) { rows[how] = body(how, false); if (how < 3) rows[how + 4] = body(how, true) }
  rows[FORM.seat] = [round[0], ...seat]; rows[FORM.row] = [egg([0, 1, .3], [1.6, 2, .4], DYE.own), back(-1), back(1), rod([.3, -.5, .4], [.3, 3, .4], .018, DYE.own, 1, 0, [.75, .5, .06, -1])]
  const most = Math.ceil(Math.max(CROWD / 4, ...rows.map(r => r.length + 1))), d = new Float32Array(most * 16 * (PLACES + 9)).fill(-1), put = (x: number, y: number, v: number[]) => d.set(v, (y * most * 4 + x) * 4)
  rows.forEach((r, y) => r.forEach(([a, b, r, dye, light = 1, more = 0, own = [0, 0, 0, 0]], x) => d.set([...a, dye, b[0] / r[0], b[1] / r[1], b[2] / r[2], light, 1 / r[0], 1 / r[1], 1 / r[2], more, ...own], (y * most + x) * 16)))
  // x, y, z, what + how likely it is there. In a car, from the driver's head, x as a share of its own: driver, seat beside, somebody in it, two behind. In a bus, from the middle of the row on the floor
  const sure = .9999; [[0, 0, 0, FORM.drives + sure], [-2, 0, .04, FORM.seat + sure], [-2, .02, .04, FORM.rides + .34], [0, -.04, .86, FORM.rides + .13], [-2, -.04, .86, FORM.rides + .13], [0, 0, 0, FORM.row + sure], [-.52, 1.27, 0, FORM.sits + .4], [-.98, 1.27, 0, FORM.sits + .4], [.52, 1.27, 0, FORM.sits + .4], [.98, 1.27, 0, FORM.sits + .4], [0, 1.66, .3, FORM.stands + .34]].forEach((v, x) => put(x, PLACES, v))
  const mix = (a: V, b: V, t: number) => a.map((x, i) => x + (b[i] - x) * t)
  for (let i = 0; i < CROWD; i++) {
    const c = (n: number) => { const x = Math.sin(i * 12.9898 + n * 78.233) * 43758.5453; return (x - Math.floor(x)) * .999 }, skin = mix([.62, .39, .27], [.11, .05, .03], c(1) ** 2), hair = c(2) > .86 ? [.3, .29, .28] : mix([.012, .009, .007], [.2, .13, .07], c(3) ** 3)
    const cloth = (n: number) => mix([.02, .024, .03], [0, 2.1, 4.2].map(x => .5 + .5 * Math.cos(x + c(n) * 6.28)) as V, c(n + 1) * .22).map(x => x * (.3 + .5 * c(n + 2)) + .01), coat = cloth(10); put(i, PLACES + 1, [c(4), c(5), c(6), 0])
    ;[skin, skin, c(7) < .08 ? cloth(20).map(x => x * 2) : hair, hair, coat, coat, c(8) > .35 ? cloth(30).map(x => x * 1.6 + .03) : skin.map(x => x * .6)].forEach((v, k) => put(i, PLACES + 2 + k, [...v, 1])) // by dye; the last: what the coat leaves open
  }
  const t = new DataTexture(d, most * 4, PLACES + 9, RGBAFormat, FloatType); t.needsUpdate = true; return t
}
const WHAT = { none: 0, cabin: 1, saloon: 2, open: 3, sign: 4, letters: 5, amber: 6, beacon: 7, board: 8, head: 9, tail: 10 }
export function bodies(u: Uniforms) {
  const m = new MeshStandardMaterial({ vertexColors: true, roughness: .35, metalness: .15, side: DoubleSide })
  use(m, 'bodies', { ...u, uFigures: { value: figures() } }, s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
${PLACE}${LAMPS} uniform float uDayNight;
varying float vPart, vTop; varying vec4 vModel; varying vec3 vDoor, vEye; varying vec2 vUv_, vWhat; varying vec4 vLit, vSeat, vRoom; varying vec3 vUnder; varying float vSelf; // the same at all corners; \`flat\` would make the driver sort the corners anew`)
      .replace('#include <color_vertex>', `vehicle();
{ vec4 kind = joint(ownKind, 0), more = looks(ownSlot, 3), last = looks(ownSlot, 4); int p = ownPart; vec3 c = ownColour, paint = paintOf(p >= 20 && p < 24 ? more[p - 20] : p == 24 ? last.x : p == 25 ? last.y : p == 26 ? more.x : ownThings.w); int what = 0; float as = float(p), seed = lifeLook.y; // one of eight colours, unpacked once
  if (p == 0 || p >= 20) { c = paint; as = p == 0 || p == 24 || p == 26 ? 0. : 2.; } else if (p == 7) as = 0.; else if (p == 8) as = 2.;
  else if (p == 1) what = kind.y > .5 && !ownFar ? ${WHAT.cabin} : 0; else if (p == 13) { as = 1.; what = ${WHAT.saloon}; } else if (p == 14) { as = 2.; what = ${WHAT.open}; } else if (p == 3) what = ${WHAT.head}; else if (p == 4) what = ${WHAT.tail};
  else if (p >= 9) { as = 5.; what = p == 9 ? ${WHAT.sign} : p == 10 ? ${WHAT.letters} : p == 11 ? ${WHAT.amber} : p == 12 ? ${WHAT.beacon} : ${WHAT.board}; }
  vec3 rim = ownSpin > 0. ? paintOf(last.z) : vec3(1.); if (p == 6 && kind.x < .5) c *= rim;
  if (ownSpin > 0. && (p == 6 || p == 2)) c = mix(c, vec3(.17) * rim, smoothstep(5., 13., lifeSpeed) * (kind.x > .5 ? 0. : .85)); // too quick to see the spokes
  vColor = vec4(c, 1.); vPart = as; vTop = ownFar ? 0. : ownNormal.y; vModel = ownFar ? vec4(0.) : vec4(ownAt, dot(ownNormal, lifeTurn[0]));
  vDoor = ownFar ? vec3(99.) : joint(ownKind, 29).xyz; vEye = transpose(lifeTurn) * (cameraPosition - lifeAt); vWhat = vec2(what, ownMore >> 2); vUv_ = vec2(ownMore & 1, ownMore >> 1 & 1);
  vLit = lamps(int(ownThings.z) & 31, seed, uDayNight, kind.x > .5 && ownKind != ${KIND.motorcycle}); vSeat = joint(ownKind, 30); vRoom = joint(ownKind, 31); vSelf = seed;
  vUnder = what == ${WHAT.letters} ? c.b > .5 && ownMore >> 2 == 1 ? vec3(.0086, .0497, .2384) : ownMore >> 2 == 4 ? vec3(.88, .82, .64) : paint : vec3(ownKind == ${KIND['long bus tail']} || ownKind == ${KIND['long trolley tail']} ? texelFetch(uLifeLook, ivec2(int(lifeLook.z) & 63, int(lifeLook.z) / 64), 0).z : lifeLook.z, float(int(ownThings.z) >> 3 & 1), kind.w);
}`)
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = ownNormal;').replace('#include <begin_vertex>', 'vec3 transformed = ownAll;')
    s.fragmentShader = bodywork(s.fragmentShader, 'vec2(vSelf * .37)').replace('#include <common>', `#include <common>
varying vec3 vEye; varying vec2 vUv_, vWhat; varying vec4 vLit, vSeat, vRoom; varying vec3 vUnder; varying float vSelf; uniform sampler2D uWords; uniform highp sampler2D uFigures;
#define LIFE_NIGHT uDayNight
`).replace('void main() {', INSIDE + 'void main() {')
      .replace('#include <roughnessmap_fragment>', `
float far_ = distance(vDay, cameraPosition), letter = 0.; int what = int(vWhat.x + .5), which = int(vWhat.y + .5); if (what == ${WHAT.open}) diffuseColor.rgb = vec3(0.);
if (what == ${WHAT.letters}) { vec2 cell = vec2((which - 1) % 2, (which - 1) / 2), at = (cell + vec2(vUv_.x, 1. - vUv_.y)) * vec2(${W / 2}., ${WORD}.); diffuseColor.rgb = mix(vUnder, diffuseColor.rgb, texture(uWords, at / vec2(${W}., ${H}.)).r); }
#include <roughnessmap_fragment>`)
      .replace('#include <lights_physical_fragment>', `
if (what > 0) {
  vec3 glow = vec3(0.); vec3 look = normalize(vModel.xyz - vEye), out_ = normalize(vDay - cameraPosition); float side = vModel.x < 0. ? vLit.z : vLit.w, bend = pow(1. - clamp(abs(dot(out_, inverseTransformDirection(normal, viewMatrix))), 0., 1.), 3.);
  vec3 amber = vec3(1., .36, .03);
  if (what == ${WHAT.cabin} || what == ${WHAT.saloon} || what == ${WHAT.open}) glow = inside(what != ${WHAT.cabin}, vModel.xyz, look, out_, far_) * (what == ${WHAT.cabin} ? 1. - bend : what == ${WHAT.open} ? 1. : (1. - bend) * .8);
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
/** What is seen through the glass: no geometry, the line of sight is followed through a cabin made of rods and eggs. */
const INSIDE = /* glsl */`
/** Way along d into a rod with round ends, from 0 to q, 1 thick; q = 0: a ball. The eye is at p. Where the ray meets the endless rod tells which ball of its row to ask. */
float into(vec3 p, vec3 d, vec3 q) {
  float dd = dot(d, d), qq = dot(q, q), qd = dot(q, d), qp = dot(q, p), A = qq * dd - qd * qd, B = qq * dot(p, d) - qp * qd, h = B * B - A * (qq * (dot(p, p) - 1.) - qp * qp);
  p -= q * clamp((qp - (B + sqrt(max(h, 0.))) / max(A, 1e-6) * qd) / max(qq, 1e-6), 0., 1.); B = dot(p, d); h = B * B - dd * (dot(p, p) - 1.); return h < 0. ? 1e9 : (-B - sqrt(h)) / dd;
}
/** A car's cabin or a bus's saloon. One loop over who and what is in it, in it one over the rods and eggs each is made of (FIGURES, a picture): that way all of it is in the program once. Written out figure by figure this was
 *  nine tenths of the program, and Direct3D's compiler took two to three seconds over it. */
vec3 inside(bool bus, vec3 o, vec3 d, vec3 world, float away) {
  float t = 1e8, near = bus ? 1. - smoothstep(45., 75., away) : 1. - smoothstep(24., 42., away); vec3 c = vec3(0.), lamp = mix(uDayLow * .42, vec3(.86, .93, .9), uDayNight);
  if (near > 0.) {
    vec3 head = vSeat.xyz, P = vec3(0.);
    if (bus) { // the walls, floor and ceiling
      const float HALF = 1.24; vec3 lo = vec3(-HALF, vRoom.z, vRoom.x), hi = vec3(HALF, vRoom.w, vRoom.y); o = clamp(o, lo + .002, hi - .002); d += vec3(equal(d, vec3(0.))) * 1e-5;
      vec3 k = (mix(lo, hi, step(0., d)) - o) / d; t = min(k.x, min(k.y, k.z)); vec3 p = o + d * t;
      if (t == k.y) c = d.y > 0. ? vec3(.5) + step(abs(abs(p.x) - .66), .09) * mix(.6, 1.6, uDayNight) : vec3(.075, .08, .09);
      else { bool window = p.y > 1.14 && p.y < 2.4 && (t == k.x ? abs(fract((p.z - vRoom.x) / 1.45) - .5) < .46 : p.z < 0. && vRoom.x < -4.); c = window ? mix(textureLod(uDayCity, world, 1.5).rgb, uDayLow, uDayVeil) * (1. - .8 * uDayNight) * .8 / max(lamp, .05) + .02 : p.y > 2.4 ? vec3(.42) : vec3(.3, .31, .32); }
    } else head.y += (fract(float(int(vSelf + .5)) * .618) - .5) * .09;
    float way = d.z < 0. ? -1. : 1., first = floor((o.z - vRoom.x) / .84), s = 0.; ivec2 what = ivec2(-1); int whose = 0, who = 0, n = -1, i = 0, form = -1, self = int(vSelf + .5); bool longer = false; vec3 e = vec3(0.), f = d;
    for (;;) if (form < 0) { // the next one
      n++; i = 0; int j = n, r = 0; vec3 at = head, wide = vec3(head.x, 1., 1.); bool there = n > 0 ? n < 3 || vUnder.z > .5 && head.z > -.3 : !bus || head.y > 0.;
      if (bus && n > 0) { // row by row away from the eye
        r = int(first + way * float((n - 1) / 6)); j = 5 + (n - 1) % 6; float z = vRoom.x + (float(r) + .5) * .84; at = vec3(0., vRoom.z, z); wide = vec3(1.); if ((z - o.z) * way > t * abs(d.z) + .5) n = 99;
        there = z < vRoom.y - .3 && z > vRoom.x && !(head.y > 0. && z < vRoom.x + 1.9); }
      if (n >= (bus ? 43 : 5)) break;
      who = self * 7 + r * 13 + j * 29 & ${CROWD - 1}; vec4 place = texelFetch(uFigures, ivec2(j, ${PLACES}), 0), luck = texelFetch(uFigures, ivec2(who, ${PLACES + 1}), 0); at += place.xyz * wide; form = there && luck.x < fract(place.w) ? int(place.w) : -1;
      if (form >= 0 && form < 3 && luck.y < .35) form += 4; // with a phone
      longer = luck.z > .5; e = o - at; f = d; if (!longer) { e.x = -e.x; f.x = -f.x; } s = -dot(e, f); e += f * s; // from the point nearest to the head: more exact
    } else { // its next rod
      vec4 a = texelFetch(uFigures, ivec2(i * 4, form), 0); vec3 r = texelFetch(uFigures, ivec2(i * 4 + 2, form), 0).xyz; float h = s + into((e - a.xyz) * r, f * r, texelFetch(uFigures, ivec2(i * 4 + 1, form), 0).xyz);
      if (i == 0 ? h >= t : a.w < 0.) form = -1; // the first goes round all the others
      else { vec3 p = e + f * (h - s); if (i > 0 && h > 0. && h < t && !(a.w == ${DYE.cap}. && (p.z < -.03 && p.y < .06 || !longer && p.y < -.025 && p.z < .045)) && (longer || a.w != ${DYE.long}.)) { t = h; P = p; what = ivec2(i * 4, form); whose = who; } i++; }
    }
    if (what.x >= 0) {
      int m = int(texelFetch(uFigures, what, 0).w + .5); vec4 own = texelFetch(uFigures, what + ivec2(3, 0), 0); float light = clamp(texelFetch(uFigures, what + ivec2(1, 0), 0).w + texelFetch(uFigures, what + ivec2(2, 0), 0).w * P.y, .3, 1.);
      if (m == ${DYE.face} && P.z < -.03) { vec2 g = abs(vec2(abs(P.x), P.y) - vec2(.031, .004)); light *= 1. - (.6 * smoothstep(.02, .007, g.y) * smoothstep(.022, .012, g.x) + .35 * smoothstep(.008, .003, abs(P.y + .066)) * smoothstep(.028, .018, abs(P.x))) * smoothstep(22., 12., away); } // eyes, mouth
      if (m == ${DYE.chest} && P.z < 0. && abs(P.x) < (P.y + .4) * .3) { m++; light = 1.; } // the shirt
      c = m > 1 ? texelFetch(uFigures, ivec2(whose, ${PLACES} + m), 0).rgb : d.z < 0. || own.w < 0. ? own.rgb * (m == 1 ? mix(.1, 1., uDayNight) : 1.) : own.www; c *= light;
    }
  }
  return bus ? mix(lamp * mix(.1, .42, uDayNight), c * lamp, near) : c * near * (uDayLow * .55 * (1. - uDayNight) + lampHere * .35 + vec3(.004, .005, .007) * uDayNight);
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
    uniforms: { ...u, ...airUniforms, uCount: { value: +count } } /* a number, so that both are one program */, transparent: true, depthWrite: false, side: DoubleSide, blending: CustomBlending,
    ...count ? { blendEquation: MaxEquation, blendEquationAlpha: AddEquation, blendSrc: OneFactor, blendDst: OneFactor, blendSrcAlpha: ConstantAlphaFactor, blendDstAlpha: OneMinusSrcAlphaFactor, blendAlpha: 1 - MOST }
      : { blendSrc: DstColorFactor, blendDst: OneMinusDstAlphaFactor, blendSrcAlpha: OneFactor, blendDstAlpha: ZeroFactor },
    vertexShader: /* glsl */`
${HEADER}${AIR} out vec2 at; out float power;
void main() {
  pose(aSlot); int kind = int(lifeLook.x + .5), row = int(position.y + .5); vec4 k = joint(kind, 0), lamp = joint(kind, 26), size = joint(kind, 25), up = mix(looks(aSlot, 5), looks(aSlot, 6), uLifeMix); const float FAR[5] = float[](${[0, ...AHEAD].map(x => x.toFixed(1)).join(', ')});
  bool one = lamp.x == 0., cycle = one && kind != ${KIND.motorcycle}; float d = FAR[row], reach = cycle ? .45 : 1., wide = (.9 + d * .3) * (cycle ? .6 : 1.); d *= reach;
  vec3 p = lifeAt + lifeTurn * vec3((one ? 0. : lamp.x * position.z) + position.z * (one ? 0. : .012 * d) + position.x * wide + d * .02, 0., -size.y * .5 - d); p.y = lifeAt.y + (row == 0 ? size.y * .5 * lifeTurn[2].y * -1. : up[max(row - 1, 0)]) + .05;
  at = vec2(position.x, FAR[row]); float away = distance(cameraPosition, p); power = uDayNight * (cycle ? .2 : one ? .42 : .3) * (1. - smoothstep(${(POOL * .7).toFixed(1)}, ${POOL.toFixed(1)}, distance(cameraPosition, lifeAt))) * born(lifeAt); if ((int(looks(aSlot, 2).z) & 16) != 0) power = 0.; if (uAir.w > 0.) power *= exp(-airLoss(p - cameraPosition)); // the picture it multiplies is part fog, which it does not light
  p += (cameraPosition - p) / away * min(.12 + away * .006, away * .5); gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.); if (lamp.y == 0. || one && position.z > 0. || power < .004) gl_Position = vec4(0.);
}`,
    fragmentShader: /* glsl */`
in vec2 at; in float power; uniform float uCount;
void main() { float x = 1. - at.x * at.x, d = at.y; x *= x * smoothstep(.2, 4.5, d) * (1. - smoothstep(9., 25., d) * .75) * (1. - smoothstep(17., 25., d)); gl_FragColor = mix(vec4(1.), vec4(vec3(${BLACK}) * min(x * power * 3.3, 1.), x * power), uCount); }`,
  })
}
/** What wheels throw up from a wet road: one soft cloud behind each, as wide as an egg of that length looks from where one stands. */
export function sprays(u: Uniforms) {
  return new ShaderMaterial({
    uniforms: { ...UniformsUtils.merge([UniformsLib.fog]), ...u, ...wetUniforms }, fog: true, transparent: true, depthWrite: false,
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
uniform float uDayTime; uniform sampler2D uDice; in vec3 colour; in vec4 at; in float power;
float grain(vec2 p) { vec2 i = floor(p), f = p - i; return textureLod(uDice, (i + f * f * (3. - 2. * f) + .5) / 256., 0.).r; }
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
  pose(aSlot); int kind = int(lifeLook.x + .5), which = int(position.z + .5); vec4 k = joint(kind, 0), things = looks(aSlot, 2); int flags = int(things.z) & 31; bool cycle = k.x > .5 && kind != ${KIND.motorcycle};
  vec4 lit = lamps(flags, lifeLook.y, uDayNight, cycle); float side = which % 2 == 0 ? -1. : 1., night = uDayNight, on = (flags & 16) != 0 ? 0. : isOn(lifeLook.y, night) * mix(.6, 1., night); bool blue = which >= 8, turn = which >= 4 && !blue, front = blue || (which % 4) < 2;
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
in vec2 px; in vec3 colour; in float core, halo, peak, soft, reach, white;
void main() {
  float r = dot(px, px), a = peak * exp(-.5 * r / (core * core)) + soft * pow(max(1. - sqrt(r) / (2. * halo), 0.), 3.5); gl_FragColor = vec4(mix(colour, vec3(1.), clamp(a - .7, 0., white)) * a, 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #ifdef FOG_EXP2
    float airFar = vFogDepth; gl_FragColor.rgb *= exp(-fogDensity * fogDensity * airFar * airFar); // as the street lamps: added light fades to nothing. Being brighter than the car, it is still seen a little further
  #endif
}`,
  })
}
