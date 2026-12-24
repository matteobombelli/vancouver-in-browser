import { DoubleSide, FrontSide, MeshDepthMaterial, MeshStandardMaterial, type Material, type Side } from 'three'
import { share } from '../../../core/day'
import { BONES, DOG_PARENT, M, PARENT } from './frame'
import { TEXELS } from './look'
import { QUAT } from './pose'
import { PART, SMILE } from './head'
import { ACROSS, TILE } from './loft'
/** Puts every corner where its bones are, and paints skin, faces, hair and clothes. One material for everything the people layer draws. */
export const LOOKS = 64, POSES = 8 // people side by side in the look texture, and in the picture of bones
const defs = `#define SMILE ${SMILE}\n#define PART ${PART}\n` + Object.entries(M).map(([k, v]) => `#define M_${k.toUpperCase()} ${v}`).join('\n')
export const READ = /* glsl */`
uniform highp sampler2D uFlesh, uTurns, uPlaces, uLook;
vec4 flesh(int i) { return texelFetch(uFlesh, ivec2(i & ${TILE - 1}, i / ${TILE}), 0); }
// a slot here is the slot + 8192 x the strip of bones they have at the moment (crowd.ts, strip)
vec4 look(int slot, int k) { return texelFetch(uLook, ivec2((slot & ${LOOKS - 1}) * ${TEXELS} + k, (slot & 8191) / ${LOOKS}), 0); }
ivec2 boneAt(int slot, int j) { slot >>= 13; return ivec2((slot & ${POSES - 1}) * ${BONES / 2} + (j & ${BONES / 2 - 1}), slot / ${POSES} * 2 + j / ${BONES / 2}); }
/** How a bone is turned; where its joint is, and its size. Bone 0: the place on the floor and the way they face; gaze, blink, mouth, and how far they are here. */
vec4 turnOf(int slot, int j) { return texelFetch(uTurns, boneAt(slot, j), 0); } vec4 placeOf(int slot, int j) { return texelFetch(uPlaces, boneAt(slot, j), 0); }
`
const VERTEX = defs + QUAT + READ + /* glsl */`
attribute ivec4 aItem; // slot, first texel, kind + 16 x corners, level of detail
varying vec2 vAt; varying vec3 vRest; varying float vOpen, vFar, vHere; flat varying int vSlot, vWhat, vLevel; flat varying vec4 vMood;
const int PARENT[${BONES}] = int[](${PARENT.join()}), DOGS[${BONES}] = int[](${[...DOG_PARENT, ...Array(BONES - DOG_PARENT.length).fill(0)].join()});
vec3 oct(float p) { vec2 e = vec2(floor(p / 4096.), mod(p, 4096.)) / 4095. * 2. - 1.; vec3 n = vec3(e, 1. - abs(e.x) - abs(e.y)); if (n.z < 0.) n.xy = (1. - abs(n.yx)) * vec2(n.x < 0. ? -1. : 1., n.y < 0. ? -1. : 1.); return normalize(n); }
vec3 bodyAt, bodyN; // from the point on the floor under them, world directions
vec4 bodyRoot;
/** A skirt on somebody seated lies on both thighs and falls over the knees; its back ends on the seat behind them. uv: round it (0 = front, in turns), and down it (0 = hips, 1 = knees). */
void drape(int slot, vec2 uv, float open, inout vec3 at, inout vec3 N) {
  float sit = smoothstep(.45, .68, turnOf(slot, 28).x) * smoothstep(-1.1, .1, uv.y); if (sit <= 0.) return;
  vec4 a = placeOf(slot, 6); vec3 HL = a.xyz, KL = placeOf(slot, 7).xyz, HR = placeOf(slot, 10).xyz, KR = placeOf(slot, 11).xyz, T = normalize(KL + KR - HL - HR); float c = cos(uv.x * 6.2831853), S = sin(uv.x * 6.2831853), thigh = distance(HL, KL), len = max(uv.y, 0.) * thigh + .045 * a.w * smoothstep(.4, 1., uv.y), t = min(len / thigh, mix(.88, 1., smoothstep(-.9, -.1, c)));
  float r = (mix(.094, .083, t) * (1. + .3 * clamp(look(slot, 7).z, 0., 1.)) * 1.14 - (open < .35 ? .01 : 0.)) * a.w, over = c > 0. ? max(len - thigh, 0.) : 0., bent = min(over / r, 1.45); vec3 X = normalize(mix(HR - HL, KR - KL, t) + vec3(1e-4, 0., 0.)), U = normalize(cross(X, T)), up = U * cos(bent) + T * sin(bent);
  at = mix(at, mix(HL + HR, KL + KR, t) * .5 + mix(HR - HL, KR - KL, t) * .5 * S + X * S * r * .9 + up * sign(c) * pow(abs(c), .7) * r + (T * cos(bent) - U * sin(bent)) * max(over - 1.45 * r, 0.) * max(c, 0.), sit); N = normalize(mix(N, normalize(X * S * .6 + up * c), sit));
}
void body() {
  int slot = aItem.x, base = aItem.y, kind = aItem.z & 15, n = aItem.z >> 4, v = int(position.x + .5); vec3 N0; vec4 root = turnOf(slot, 0), mood = placeOf(slot, 0); vec3 eye = cameraPosition - root.xyz; float here = mood.w * (abs(eye.y - .9) > 1.1 ? 1. : smoothstep(.9, 1.3, length(eye.xz))); // nobody is cut open by the eye that passes through them
  if (kind == 4) { // a leash: from the owner's left hand (their slot = base) to the collar
    vec4 his = turnOf(base, 0); vec3 h = placeOf(base, 31).xyz, c = placeOf(slot, 3).xyz + qrot(turnOf(slot, 3), vec3(0., .115, .05) * look(slot, 6).w), A = vec3(cos(his.w) * h.x + sin(his.w) * h.z, h.y, cos(his.w) * h.z - sin(his.w) * h.x) + (his.xyz - root.xyz), B = vec3(cos(root.w) * c.x + sin(root.w) * c.z, c.y, cos(root.w) * c.z - sin(root.w) * c.x);
    float t = float(v % ${ACROSS + 1}) / ${ACROSS}., g = float(v / ${ACROSS + 1}) * 1.5707963, d = distance(A, B); vec3 along = normalize(B - A), side = normalize(vec3(-along.z, 0., along.x) + 1e-5), at = mix(A, B, t); if (d > 3.) at = B; at.y = max(at.y - 1.1 * sqrt(max(1.25 - d, .02)) * t * (1. - t), .015); N0 = side * cos(g) + cross(side, along) * sin(g);
    bodyAt = at + N0 * .0045; bodyN = N0; bodyRoot = root; vAt = vec2(0.); vRest = vec3(0.); vOpen = 1.; vSlot = slot; vWhat = M_STRAP; vLevel = aItem.w; vMood = mood; vFar = length(root.xyz - cameraPosition + vec3(0., 1., 0.)); vHere = here; return;
  }
  vec4 s = flesh(base + v); int j = int(s.x), what = int(s.w); float w = min(fract(s.x) * 1.0011, 1.), size; vec3 rel, N;
  if (kind == 0) { vec4 a = flesh(base + n + v); rel = a.xyz; N = oct(a.w); size = placeOf(slot, j).w; }
  else { vec4 L = look(slot, kind == 2 ? 8 : 7), a = flesh(base + n * (1 + int(L.x)) + v), b = flesh(base + n * (1 + int(L.y)) + v); rel = mix(a.xyz, b.xyz, L.z); N = normalize(mix(oct(a.w), oct(b.w), L.z)); size = L.w; if (what == M_STRAP) rel += N * (look(slot, 6).w + .002) / size; if (aItem.w > 0 && (what == M_TORSO || what == M_VEST || what == M_STRAP)) rel += N * .009 * (1. - smoothstep(2.5, 4.5, s.z)); /* few corners: keep shirts outside trousers */ }
  vRest = rel - vec3(0., j == 4 ? .17 : .08, 0.); rel *= size; int up = kind == 3 ? DOGS[j] : PARENT[j]; vec4 q, c = turnOf(slot, j), J = placeOf(slot, j), p = up == 0 ? vec4(0, 0, 0, 1) : turnOf(slot, up);
  if (what == M_SKIRT) q = qmix(turnOf(slot, 1), qmix(turnOf(slot, 29), turnOf(slot, 28), w), smoothstep(.07, -.16, rel.y)); else q = w > .998 || j < 2 ? c : qmix(p, c, w);
  vec3 at = J.xyz + qrot(q, rel); N = qrot(q, N); float sn = sin(root.w), cs = cos(root.w); mat3 turn = mat3(cs, 0., -sn, 0., 1., 0., sn, 0., cs);
  if (what == M_SKIRT) drape(slot, s.yz, fract(s.w), at, N);
  bodyAt = turn * at; bodyN = turn * N; bodyRoot = root; vAt = s.yz; vOpen = min(fract(s.w) * 1.0011, 1.); vSlot = slot; vWhat = what; vLevel = aItem.w; vMood = mood; vFar = length(root.xyz - cameraPosition + vec3(0., 1., 0.)); vHere = here;
}
`
const SEEN = /* glsl */`
varying vec2 vAt; varying vec3 vRest; /* on a head: metres from between the eyes */ varying float vOpen, vFar, vHere; flat varying int vSlot, vWhat, vLevel; flat varying vec4 vMood; uniform float uReach[5], uCast;
float hash2(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }
float hash1(float x) { return fract(sin(x * 12.9898) * 43758.5453); }
float noise1(vec2 p) { vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f); float h = i.x + i.y * 57.31;
  return mix(mix(hash1(h), hash1(h + 1.), f.x), mix(hash1(h + 57.31), hash1(h + 58.31), f.x), f.y); }
/** Two levels of detail share a band in which each pixel shows one or the other. */
void levels() { float r = hash2(gl_FragCoord.xy), d = vFar * (1. + (r - .5) * .12); if (d < uReach[vLevel] || d >= uReach[vLevel + 1] || vHere < r) discard; }
`
const PAINT = /* glsl */`
float gloss, shine = .35; vec3 bumps = vec3(0.); float skinny = 0., under = 0.; /* below the nose */ vec2 weft; /* place on the cloth, m */ bool dry = false; /* under an umbrella of their own */
uniform float uRain, uSnow;
/** Rain and snow on people, instead of what core/day.ts does to walls: shoulders, hood and hat turn dark, or a little white; a few flakes elsewhere, none on the skin. */
void weathered(inout vec3 c, inout float rough, vec3 n, vec3 p) {
  float h = vAt.y, up = smoothstep(.35, .9, n.y), open = exposed(p), hangs = vWhat == M_CANOPY ? 1. : dry ? 0. : vWhat == M_HAT || vWhat == M_BRIM || vWhat == M_WRAP || vWhat == M_HAIR || vWhat == M_CURLS ? up : vWhat == M_HOOD || vWhat == M_COLLAR || vWhat == M_GEAR ? up : vWhat == M_TORSO || vWhat == M_VEST ? up * smoothstep(5.5, 7.5, h) : vWhat == M_SLEEVE ? up * smoothstep(.5, .0, h) : 0.;
  float wet = min(uRain * 4., 1.) * open * (vWhat == M_CANOPY ? 1. : vWhat == M_SHOE ? .7 : (dry ? .0 : .25) + .75 * hangs);
  if (skinny > 0.) rough = mix(rough, .48, wet * .5); else { c *= 1. - .3 * wet * smoothstep(.35, .7, rough); rough = mix(rough, vWhat == M_CANOPY ? .3 : rough * .72, wet); }
  float fall = smoothstep(0., .15, uSnow) * open; if (fall <= 0. || skinny > 0. || vWhat == M_LENS) return;
  float some = fall * (vWhat == M_CANOPY ? .6 * smoothstep(.3, .9, n.y) : .5 * hangs + (dry || n.y < -.2 ? .0 : .035)), flakes = noise1(weft * 420.) * .6 + noise1(weft * 1100.) * .4;
  c = mix(c, vec3(.8, .83, .87), mix(smoothstep(.98 - some, 1.12 - some, flakes + .3 * some), some * .75, smoothstep(4., 12., vFar))); }
float line(float d, float w) { float e = fwidth(d); return (1. - smoothstep(w - e, w + e, abs(d))) * min(w * 2. / max(e, 1e-6), 1.); } // a stripe that thins out instead of flickering
float inside(float d) { float e = max(fwidth(d), 1e-6); return smoothstep(-e, e, d); }
vec3 face(vec3 skin, vec4 hair, float age, float seed, vec4 iris) {
  float u = vAt.x, v = vAt.y, x = abs(u), sd = u < 0. ? -1. : 1., px = fwidth(v); vec3 c = skin; float red = exp(-pow((x - .045) / .017, 2.) - pow((v + .03) / .016, 2.)) * .8 + exp(-pow(u / .013, 2.) - pow((v + .046) / .011, 2.)) * .7, pale = dot(skin, vec3(.33));
  vec3 blood = vec3(1.06, .8, .77); c *= mix(vec3(1.), blood, red * mix(.35, .75, smoothstep(.05, .36, pale)));
  c *= 1. - .16 * exp(-pow((x - .029) / .013, 2.) - pow((v + .0125) / .004, 2.)) * (.5 + age); // under the eyes
  float mottle = noise1(vAt * 700. + seed * 90.) * .5 + noise1(vAt * 260.) * .5; c *= .965 + .07 * mottle;
  if (age > .45) { float o = (age - .45) * 1.8, w = sin(v * 900. + 2.5 * sin(u * 45.)) * smoothstep(.034, .042, v) * smoothstep(.066, .056, v) * smoothstep(.04, .02, x), f = sin(atan(v + .002, x - .05) * 9.) * smoothstep(.05, .056, x) * smoothstep(.068, .06, x) * smoothstep(.02, .0, abs(v)); c *= 1. - o * .13 * (max(w, 0.) + max(f, 0.)); }
  // shaved or growing beard, and hair cut to nothing above the ears
  float low = smoothstep(-.052, -.062, v - .5 * max(x - .03, 0.) - .02 * smoothstep(.045, .06, x)) * (1. - smoothstep(.06, .09, x)) * smoothstep(-.158, -.124, v), lip = 1. - smoothstep(.8, 1.1, length(vec2(u / .03, (v + .0765) / .011))); c = mix(c, mix(hair.rgb, c * .55, .4), low * (1. - lip) * hair.w * .55 * (.75 + .5 * noise1(vAt * vec2(2400., 1500.))));
  // lips
  float smile = SMILE * min(x * x / .000729, 1.6), v0 = v; v -= smile; float bow = .0012 * exp(-pow((x - .0055) / .0045, 2.)) - .0007 * exp(-pow(u / .0028, 2.)), wide = 1. - pow(min(x / .0275, 1.), 2.), top = -.0757 + (.0083 + bow) * pow(wide, .65), under = -.0757 - .0098 * pow(wide, .55), mouth = -.0761;
  float lips = smoothstep(-.0006 - px, .0006 + px, min(top - v, v - under)) * step(x, .0275); vec3 rose = skin * mix(vec3(.86, .5, .5), vec3(.9, .4, .42), iris.w * .6); rose = mix(rose, vec3(.32, .05, .07), max(iris.w - .5, 0.) * .5); c = mix(c, rose, lips * (.72 + .28 * step(v, mouth) * .6)); float open = vMood.z; c *= 1. - .5 * exp(-pow((v - mouth) / .0013, 2.)) * smoothstep(.0305, .026, x);
  c = mix(c, skin * vec3(.16, .07, .06), (1. - smoothstep(.0004, .0011 + px * .7, abs(v - mouth) - open * .0045 * wide)) * smoothstep(.0298, .025, x) * mix(.55, .92, open) * min(1., .0025 / max(px, 1e-5))); c *= 1. - .2 * exp(-pow((x - .0288) / .0022, 2.) - pow((v + .0755) / .0022, 2.));
  v = v0; c *= 1. - .5 * smoothstep(1.4, .5, length(vec2((x - .0066) / .004, (v + .0568) / .002))); // nostrils
  // eyes
  float ex = (x - .0312) / .0157, q = max(1. - ex * ex, 0.), tilt = ex * .0009, lidUp = tilt + .0061 * pow(q, .62), lidLow = tilt - .0043 * pow(q, .75), y = v + .0006; lidUp = mix(lidUp, lidLow + .0004, vMood.y);
  float eye = smoothstep(-px * .6, px * .6, min(lidUp - y, y - lidLow)) * step(abs(ex), 1.); vec2 g = vec2(u - sd * .0312 - vMood.x, y - .0006); float r = length(g), e1 = px * .6;
  vec3 ball = mix(vec3(.55, .505, .48), vec3(.5, .3, .26), smoothstep(-.7, -1., ex)); ball *= mix(1., .45, smoothstep(.0035, 0., lidUp - y)) * mix(.75, 1., q); vec3 ir = iris.rgb * (1.3 + .7 * sin(atan(g.y, g.x) * 23. + seed * 9.) * .25) * mix(1.5, .55, smoothstep(.0028, .0062, r)); ball = mix(ball, ir * mix(1., .6, smoothstep(.003, 0., lidUp - y)), 1. - smoothstep(.0065 - e1, .0065 + e1, r)); ball = mix(ball, vec3(.004), 1. - smoothstep(.0025 - e1, .0025 + e1, r));
  ball *= mix(1., .62, smoothstep(.0006, .003, px)); /* from a few metres an eye is dark: lids and lashes shade it */ ball += vec3(.95) * (1. - smoothstep(.0007, .0013 + e1, length(g - vec2(.0021, .0022)))) * day.x * pow(.0012 / (.0012 + e1), 2.); float fold = exp(-pow((y - tilt - .0104 * pow(q, .5)) / .0011, 2.)) * step(abs(ex), 1.05); c *= 1. - .34 * fold;
  c = mix(c, c * .78, smoothstep(.0045, .0, y - lidUp) * step(lidUp, y) * step(abs(ex), 1.)); c = mix(c, ball, eye); float lash = line(y - lidUp, .0006 + .0005 * iris.w + .0003 * max(ex, 0.)) * step(abs(ex), 1.03); c = mix(c, hair.rgb * .35 * .5 + skin * .03, lash * .8); c = mix(c, skin * vec3(.6, .42, .38), line(y - lidLow, .0004) * step(abs(ex), 1.) * .4);
  // brows
  float bx = (x - .0125) / .034, arc = .0148 + .0046 * sin(clamp(bx, 0., 1.) * 2.1) - .0035 * max(bx - .55, 0.) , thick = mix(.0044, .0014, clamp(bx, 0., 1.)) * mix(1.1, .8, step(.01, iris.w)), b = (1. - smoothstep(thick * .5, thick * 1.15 + px, abs(v - arc))) * smoothstep(-.06, .2, bx) * smoothstep(1.05, .8, bx), hairs = .72 + .28 * noise1(vec2(u * 1500. + v * 900. * sd, v * 260.)); c = mix(c, mix(hair.rgb, skin * .3, .22), b * hairs * mix(.92, .76, step(.01, iris.w)));
  return c;
}
`
const MAIN = /* glsl */`
if (!gl_FrontFacing && vLevel < 2 && (vWhat == M_TORSO && vAt.y > 1.6 && vAt.y < 7.5 || vWhat == M_LEG && vAt.y < 1.8)) discard; /* the inside of what is closed: nobody looks up a jacket or down a collar here */ levels(); int me = vSlot; vec4 L0 = look(me, 0), tint; dry = L0.w > 1.5; float age = mod(L0.w, 2.), seed = look(me, 9).w, ao = vOpen; vec2 at = vAt; weft = at * .1; vec3 col = vec3(.5), sky; gloss = .85;
if (vWhat == M_FACE) { vec4 hr = look(me, 1), hide = look(me, 3); col = face(L0.rgb, hr, age, seed, look(me, 10)); skinny = 1.; shine = .23; gloss = .63; under = exp(-pow(at.x / .017, 2.)) * smoothstep(-.07, -.062, at.y) * smoothstep(-.044, -.052, at.y); float x = abs(at.x), hairy = smoothstep(.0635, .073, at.y + .012 * smoothstep(.03, .06, x) + .004 * noise1(vec2(at.x * 900., 1.))) + smoothstep(.071, .084, x + .35 * min(at.y, 0.) + .003 * noise1(at * 900.)) * step(-.085, at.y) * smoothstep(-.05, -.02, at.y + max(x - .1, 0.)); if (hide.w < .9) { float sideways = smoothstep(.064, .088, x - .4 * max(at.y - .012, 0.) + .008 * noise1(at * 220.)) * smoothstep(.098, .05, at.y + .01 * noise1(at * 180.)); hairy = min(hairy, 1.); hairy *= hide.w > .5 ? .42 : sideways * .85; hairy *= .75 + .5 * noise1(at * vec2(2900., 2500.)); } col = mix(col, hr.rgb * (.6 + .4 * noise1(vec2(at.x * 1400., at.y * 90.))), min(hairy, 1.)); if (x < .0465 && x > .016 && at.y < .007 && at.y > -.005) { gloss = .24; shine = .8; } }
else if (vWhat == M_SKIN || vWhat == M_SHANK || vWhat == M_HAND) { col = vWhat == M_SHANK ? look(me, 11).rgb : L0.rgb; skinny = 1.; gloss = .63; shine = .25; if (vWhat == M_HAND) { bool nail = at.x < 2. && at.y > .5; col *= mix(vec3(1.), vec3(1.03, .86, .82), .5 * smoothstep(.42, .55, at.y)); if (at.x > 2.) col = mix(col, max(col, vec3(.35, .2, .15)), .35); float f = fract((at.x + 1.) * 2.) - .5; if (nail && at.y < 1.5) { float n = smoothstep(1.1, .8, length(vec2(f / .3, (at.y - .955) / .035))); col = mix(col, col * 1.12 + vec3(.05, .025, .02), n * .7); gloss = mix(gloss, .4, n); } } col *= .97 + .06 * noise1(at * vec2(300., 90.)); }
else if (vWhat == M_HAIR || vWhat == M_CURLS || vWhat == M_SCALP) {
  vec4 h = look(me, 1); col = h.rgb; ao *= 1. + .45 * h.r; /* light goes through pale hair */ float on = look(me, 3).w; if (vLevel > 1 && on > 1.5) col = on > 2.5 ? look(me, 9).rgb : look(me, 2).rgb; if (vWhat == M_SCALP) { col = mix(L0.rgb, h.rgb, look(me, 3).w > .5 && look(me, 3).w < .9 ? .45 : 0.); skinny = 1.; gloss = .42; }
  else { // u: across the strands. They fall from the crown, or sideways from a parting, or run back to a knot
    float flow = floor(at.x * .5 + .5), u = (at.x - flow * 2.) * 360., v = at.y, deg = abs(u); vec3 p = vRest; float top = smoothstep(.03, .075, p.y) * smoothstep(.05, .0, p.z), near_ = 1. - smoothstep(3., 9., vFar) * .75;
    if (flow == 1.) u = mix(u, (p.x > PART ? 1. : -1.) * (90. + p.z * 640.), top); else if (flow == 2.) u = atan(p.x, p.y - .03) * 57.3;
    if (flow == 1. && vLevel == 0 && v > .42 && p.y < .03 + .012 * noise1(vec2(deg * .7, seed * 30.)) && deg > 54.5 && deg < 66. + 7. * noise1(vec2(v * 9., seed * 90. + step(0., at.x - 2.) * 7.)) + 3. * noise1(vec2(v * 34., 3.))) discard; // no straight edge beside the face
    vec2 cg = at * vec2(95., 24.); cg += 1.6 * vec2(noise1(cg * 1.6), noise1(cg * 1.6 + 9.)); float s = vWhat == M_CURLS ? noise1(cg * 1.7) * .6 + noise1(cg * 4.1) * .4 : noise1(vec2(u * 1.3 + 2. * sin(v * 5.), v * 3.)) * .55 + noise1(vec2(u * 4.7, v * 7.)) * .45, lock = noise1(vec2(u * .21 + seed * 40., v * 2.6)); s = mix(.5, s, near_);
    if (vLevel == 0 && v > 1. - .06 * noise1(vec2(u * 2.6, 3.)) - .05 * noise1(vec2(u * .6, 8.))) discard;
    col *= (.62 + .6 * s) * (.8 + .4 * lock); shine = .22; gloss = .66 + .16 * s; bumps.x = (s - .5) * (vWhat == M_CURLS ? .9 : .4);
    if (flow == 1.) { float part = p.x - PART - .0016 * noise1(vec2(p.z * 260., 1.)), on = smoothstep(.045, .03, p.z) * smoothstep(.04, .055, p.y); col *= 1. - .3 * on * exp(-pow(part / .005, 2.)); col = mix(col, L0.rgb * .6, on * line(part, .0008) * .38); } }
}
else {
  vec4 T = look(me, 2), B = look(me, 4); int cut = int(T.w + .5); bool down = cut == 9; if (down) cut = 5; float near_ = 1. - smoothstep(6., 14., vFar), h = at.y; vec2 mt = vec2(at.x, h * .09); float thread = 0., weave = 0.; col = T.rgb;
  if (vWhat == M_COLLAR) { if (cut == 6) col = look(me, 3).rgb; }
  else if (vWhat == M_TORSO || vWhat == M_VEST || vWhat == M_HOOD) {
    float x = abs(at.x), hem = 0.; gloss = cut == 3 ? .68 : cut == 5 ? .66 : .9;
    if (cut == 7) { float band = line(h - 2.6, .28) + line(x - .13, .028) * step(2.6, h); col = mix(col, vec3(.62), min(band, 1.)); gloss = mix(.7, .35, min(band, 1.)); }
    if (cut == 8) col = mix(col, look(me, 3).rgb, step(.5, fract(h * 1.7)));
    if (cut == 0 || cut == 8) { hem = line(h - 1.25, .015) * .3 * step(vAt.y, 1.5) + line(h - 8.72, .03) * .35; }
    if (cut == 1 || cut == 2) { thread = 1.; float rib = step(h, 1.85) + step(8.8, h); col *= 1. - .16 * rib * smoothstep(.2, .8, .5 + .5 * sin(at.x * 900.)) * near_; hem = line(h - 1.87, .03) * .4 + line(h - 8.8, .03) * .4; }
    if (cut == 2 && vWhat == M_TORSO) { float pk = max(abs(h - 2.75) - .75, (x - .15 + .05 * smoothstep(2.4, 3.5, h)) * 12.); hem += line(pk, .02) * .4; }
    if (cut == 3 || cut == 5) { hem += line(at.x, .0035) * .55 + line(x - .012, .0015) * .25; if (cut == 3) hem += line(x - .14 - .02 * (h - 2.), .003) * step(1.7, h) * step(h, 3.4) * .5 + line(h - 6.3 - .4 * x, .025) * .25; }
    if (cut == 5) { float q = sin(h * 4.6); weave = 0.; col *= .9 + .1 * abs(q); }
    if (cut == 4) { hem += line(at.x - .014, .0012) * .35 + line(at.x + .014, .0012) * .2 + step(.02, x) * line(max(abs(h - 5.7) - .45, (abs(at.x + .085) - .032) * 14.), .02) * .3; vec2 bt = vec2(at.x, (fract(h * .95) - .5) * .09 / .95); if (length(bt) < .0045 && h > 1.) { col *= .75; gloss = .35; } }
    if (cut == 6) { float open = .062 * smoothstep(3.9, 8.6, h) - .004; vec3 sh = look(me, 3).rgb; float sd = at.x + .006 * step(h, 3.9); if (x < open) { col = sh * (.9 - .35 * smoothstep(open - .02, open, x)); hem = line(at.x, .0012) * .3; gloss = .85; } else { float lapel = open + .055 * smoothstep(3.9, 7.2, h) * smoothstep(8.8, 7.3, h); hem = line(x - lapel, .0016) * .5 * step(4., h) + line(sd, .0016) * .6 * step(h, 3.9); if (length(vec2(at.x - .014, (h - 3.3) * .09)) < .006 || length(vec2(at.x - .014, (h - 2.3) * .09)) < .006) { col *= .5; gloss = .3; } hem += line(max(abs(h - 2.3) - .08, (abs(x - .15) - .06) * 12.), .012) * .35; gloss = .85; } }
    col *= 1. - hem;
  } else if (vWhat == M_SLEEVE) { if (down) col *= .88 + .12 * abs(sin(h * 9.)); else if ((cut == 5 || cut == 7) && h > .13) { col = look(me, 3).rgb; thread = 1.; col *= 1. - .4 * smoothstep(.17, .13, h); } if (cut == 8) col = mix(col, look(me, 3).rgb, step(.5, fract(h * 5.6))); if (cut == 1 || cut == 2) { thread = 1.; if (h > 1.8) col *= 1. - .16 * smoothstep(.2, .8, .5 + .5 * sin(at.x * 260.)) * near_; } gloss = cut == 3 ? .68 : down ? .66 : .9; mt = vec2(at.x * .32, h * .27); }
  else if (vWhat == M_LEG || vWhat == M_SKIRT) {
    col = B.rgb; float u = abs(at.x), q = at.y; int f = int(B.w + .5); mt = vec2(at.x * .45, q * .4); gloss = f == 2 ? .7 : .92;
    if (vWhat == M_LEG && f < 2) { float seam = line(u - .25, .0028) * .3 + line(q + 2.12, .03) * .4 * step(q, -1.9); float pocket = line(q + 1.98 - 3.2 * max(.27 - u, 0.) * step(.12, u), .03) * step(.13, u) * step(u, .25) * step(-2.2, q) * step(q, -1.4), back = line(max(abs(q + 1.05) - .42, (abs(u - .405) - .055) * 8.), .035); seam += (pocket + back * step(.3, u)) * .45; col *= 1. - seam;
      if (f == 0) { weave = 1.; float worn = exp(-pow((q - .35) / .5, 2.)) * exp(-pow(at.x / .13, 2.)) * .8 + exp(-pow((q - 1.) / .12, 2.)) * exp(-pow(at.x / .16, 2.)) * .5 + exp(-pow((q + .3) / .4, 2.)) * exp(-pow((u - .4) / .08, 2.)) * .5; col = mix(col, col * 1.45 + .03, worn * .55 * (.7 + .6 * noise1(at * vec2(24., 14.)))); } }
  }
  else if (vWhat == M_SHOE) { vec4 S = look(me, 5); bool sporty = S.w > .5 || S.w > .15; col = S.rgb; gloss = sporty ? .75 : .4; float sole = sporty ? .098 : .072; if (at.y < sole + .004) { col = mix(vec3(.02), vec3(.72), S.w); gloss = .85; if (at.y < .02) col *= .6; } else { col *= 1. - .4 * line(at.y - sole - .006, .004); if (sporty) { float t = smoothstep(.0, .02, min(at.x - .42, .68 - at.x)) * smoothstep(.17, .19, at.y); col = mix(col, col * mix(.7, 1.25, step(.45, fract(at.x * 26.))), t * near_); col *= 1. - .3 * line(at.x - .78 - (at.y - .1) * .4, .004); } } ao *= .9; }
  else if (vWhat == M_HAT || vWhat == M_BRIM || vWhat == M_WRAP) { col = look(me, 9).rgb; gloss = .9; float u = abs(fract(at.x * 6. + .5) - .5); if (vWhat == M_HAT) col *= 1. - .25 * line(u * .16, .0012); if (vWhat == M_BRIM) col *= 1. - .15 * step(.5, fract(at.y * 7.)) * near_; if (at.y > 1.) col *= .4; mt = at; }
  else if (vWhat == M_GEAR || vWhat == M_STRAP) { col = abs(look(me, 6).rgb) * (vWhat == M_STRAP ? .6 : 1.); gloss = .7; }
  else if (vWhat == M_CANOPY) { vec4 c = look(me, 6); float rib = min(abs(fract(at.x + .5) - .5), 1.), wire = max(1. - smoothstep(.0, .02 + fwidth(at.x), rib) , step(.965, at.y)); near_ = 0.; if (c.x < 0.) { if (wire < .5 && hash2(gl_FragCoord.yx + 7.) > .3) discard; col = mix(vec3(.62, .67, .7), vec3(.3), wire); gloss = .12; shine = 3.; } else { col = c.rgb * (1. - .25 * wire); gloss = .75; if (gl_FrontFacing == false) col *= .55; } }
  else if (vWhat == M_WOOD) { col = vec3(.36, .19, .08) * (.85 + .3 * noise1(at * vec2(9., 60.))); gloss = .4; shine = .8; } else if (vWhat == M_BOARD) { col = vec3(.42, .27, .13); if (length(vAt - vec2(10.12, 0.)) < .2) col = vec3(.01); gloss = .5; }
  else if (vWhat == M_CUP) { col = at.y > .12 && at.y < .22 ? vec3(.3, .19, .1) : vec3(.72, .7, .66); gloss = .8; } else if (vWhat == M_SCREEN) { col = vec3(.02, .025, .03); gloss = .15; shine = 1.; }
  else if (vWhat == M_WHEEL) { float r = length(at), g = atan(at.y, at.x), big = vOpen; ao = 1.; col = vec3(.016); if (r < .86) { float sp = big > .2 ? line(abs(fract(g * 24. / 6.2831853) - .5) * r * .26, .006) : step(.0, sin(g * 5.)) * .8; col = r > .8 || r < .12 || sp > .5 ? vec3(.4) : vec3(.05); if (big > .2 && r < .8 && r > .12 && sp < .5) discard; gloss = .4; } }
  else if (vWhat == M_FUR) { vec3 two = look(me, 3).rgb; int pat = int(T.w + .5); float part = floor(at.y), along = fract(at.y), high = at.x, n = noise1(at * vec2(7., 9.) + seed * 40.), second = 0.;
    if (pat == 1) second = part == 0. ? smoothstep(.42, .62, high + .2 * n) : part == 2. ? smoothstep(.6, .8, along) * .9 : part == 6. ? smoothstep(.3, .7, high) : part == 7. ? .75 : 0.;
    else if (pat == 2) second = smoothstep(.5, .56, noise1(at * vec2(2.4, 4.5) + seed * 70. + part * 3.)) * (part == 4. || part == 5. ? 0. : 1.) + (part == 7. ? 1. : 0.);
    else if (pat == 3) second = part == 0. ? smoothstep(.45, .1, high) : part == 2. ? smoothstep(.55, .3, high) * smoothstep(.3, .6, along) : part > 3. && part < 6. ? smoothstep(.55, .85, along) : part == 6. ? smoothstep(.5, .1, high) : 0.;
    else if (pat == 4) second = part == 2. ? smoothstep(.45, .7, along) : part == 7. ? 1. : 0.;
    col = mix(col, two, min(second, 1.)); float s = noise1(at * vec2(90., 34.)) * .6 + noise1(at * vec2(190., 70.)) * .4; col *= .72 + .5 * s; bumps.x = (s - .5) * .35 * near_; gloss = .72; if (part == 7. && gl_FrontFacing == false) col *= .75; }
  else if (vWhat == M_NOSE) { col = vec3(.012, .009, .008); gloss = .18; shine = 1.6; }
  else if (vWhat == M_DARK) { col = vec3(.018); gloss = .5; } else if (vWhat == M_METAL) { col = vec3(.42, .43, .45); gloss = .3; shine = 4.; } else if (vWhat == M_PALE) { col = vec3(.68, .67, .64); gloss = .8; }
  else if (vWhat == M_LENS) { col = vec3(.006); gloss = .12; shine = 1.; } else if (vWhat == M_CUT) discard;
  weft = mt; if (near_ > 0.) { // threads, when close
    vec4 s = surf(SURF_STUCCO, mt * 2.2); col *= mix(1., s.x, near_ * .28); bumps.xy += s.yz * near_ * .12;
    if (thread > .5) { vec2 k = mt * vec2(230., 210.); float r = abs(fract(k.x) - .5) * 2., v = fract(k.y + r * .55), e = max(fwidth(k.x), fwidth(k.y)), on = 1. - smoothstep(.25, .7, e); col *= mix(.93, .74 + .34 * smoothstep(0., .35, v) * smoothstep(1., .7, v) * smoothstep(1.02, .75, r), on); } if (weave > .5) { float d = sin((mt.x + mt.y * 1.05) * 5200.), w = 1. - smoothstep(1.5, 3., vFar); col *= 1. + .16 * d * w; }
  }
}
diffuseColor.rgb = col;
`
/** The same for far.ts, a few pixels wide each: plain colours. The big one above costs as much for a pixel nobody can make out. */
const AWAY = /* glsl */`
levels(); if (vWhat == M_CUT) discard; int me = vSlot; float ao = vOpen, h = vAt.y; vec4 L0 = look(me, 0); dry = L0.w > 1.5; weft = vAt * .1; vec3 col = L0.rgb; gloss = .88;
if (vWhat == M_SKIN || vWhat == M_SHANK) { if (vWhat == M_SHANK) col = look(me, 11).rgb; skinny = 1.; gloss = .63; shine = .25; }
else if (vWhat == M_HAIR) { float on = look(me, 3).w; col = look(me, 1).rgb; ao *= 1. + .45 * col.r; col = .92 * (on > 2.5 ? look(me, 9).rgb : on > 1.5 ? look(me, 2).rgb : col); shine = .22; gloss = .74; }
else if (vWhat == M_SHOE) { col = look(me, 5).rgb; ao *= .9; } else if (vWhat == M_LEG || vWhat == M_SKIRT) col = look(me, 4).rgb;
else { vec4 T = look(me, 2), two = look(me, 3); int cut = int(T.w + .5); bool arm = vWhat == M_SLEEVE; col = T.rgb;
  if (cut == 8) col = mix(col, two.rgb, step(.5, fract(h * (arm ? 5.6 : 1.7)))); else if (arm && (cut == 5 || cut == 7) && h > .13) col = two.rgb;
  else if (!arm && cut == 7) col = mix(col, vec3(.62), step(abs(h - 2.6), .28)); else if (!arm && cut == 6 && abs(vAt.x) < .062 * smoothstep(3.9, 8.6, h) - .004) col = two.rgb * .8; }
diffuseColor.rgb = col;
`
export function skin(uniforms: Record<string, { value: unknown }>) {
  const place = <T extends Material>(m: T, away = false) => {
    const depth = !!(m as { isMeshDepthMaterial?: boolean }).isMeshDepthMaterial
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, uniforms)
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + VERTEX).replace('#include <beginnormal_vertex>', 'body(); vec3 objectNormal = bodyN;').replace('#include <begin_vertex>', `${depth ? 'body();' : ''} vec3 transformed = bodyRoot.xyz + bodyAt${depth ? ' - bodyN * .009' : ''};`)
      if (depth) { s.fragmentShader = s.fragmentShader.replace('void main() {', defs + READ + SEEN + 'void main() { if (vWhat == M_CUT || vFar > uCast * (1. - .2 * hash2(gl_FragCoord.xy))) discard; // thins out towards the last ones that throw one\n'); return }
      // from the eye, not from the middle of the city: 32 bits are too few for a millimetre over there
      s.vertexShader = s.vertexShader.replace('#include <logdepthbuf_vertex>', 'mvPosition = vec4(mat3(viewMatrix) * (bodyRoot.xyz - cameraPosition + bodyAt), 1.); gl_Position = projectionMatrix * mvPosition;')
      s.fragmentShader = s.fragmentShader.replace('void main() {', defs + READ + SEEN + PAINT.replaceAll('day.x', '(1. - uDayNight * .7)').replace('', '') + 'void main() {').replace('#include <color_fragment>', away ? AWAY : MAIN).replace('#include <roughnessmap_fragment>', 'float roughnessFactor = gloss;')
        .replace('#include <normal_fragment_maps>', away ? '' : /* glsl */`if (under > 0.) { vec3 w = inverseTransformDirection(normal, viewMatrix); w.y *= 1. - .5 * under; normal = normalize(transformDirection(w, viewMatrix)); } { vec3 dx = dFdx(-vViewPosition), dy = dFdy(-vViewPosition); vec2 ux = dFdx(vAt), uy = dFdy(vAt); float det = ux.x * uy.y - ux.y * uy.x; if (abs(det) > 1e-12 && (bumps.x != 0. || bumps.y != 0.)) { vec3 T = normalize((dx * uy.y - dy * ux.y) * sign(det) + 1e-9), B = normalize((dy * ux.x - dx * uy.x) * sign(det) + 1e-9); normal = normalize(normal - T * bumps.x - B * bumps.y); } }`)
        .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularColor *= shine; if (skinny > 0.) material.specularF90 *= .45;')
        .replace('#include <lights_fragment_end>', /* glsl */`#include <lights_fragment_end>
if (skinny > 0.) ao *= 1. + (.9 + 1.5 * under) * max(-inverseTransformDirection(normal, viewMatrix).y, 0.); /* light off their own clothes, under chin and nose */ reflectedLight.indirectDiffuse *= ao * mix(vec3(1.), vec3(1.2, .96, .88), under); ao = min(ao, 1.); reflectedLight.directDiffuse *= mix(1., ao, .5); reflectedLight.directSpecular *= ao; reflectedLight.indirectSpecular *= ao;
#if NUM_DIR_LIGHTS > 0
if (skinny > 0.) { float k = dot(normal, directLight.direction); reflectedLight.directDiffuse += diffuseColor.rgb * RECIPROCAL_PI * directLight.color * vec3(.1, .036, .024) * smoothstep(0., .1, k) * (1. - smoothstep(.1, .4, k)) * ao; } // only where core/day.ts has worked out the shadow
#endif`)
    }
    m.customProgramCacheKey = () => `people ${m.type} ${away}`; return m
  }
  const painted = (side: Side, away = false) => { const m = share(place(new MeshStandardMaterial({ side }), away)), shared = m.onBeforeCompile; m.onBeforeCompile = (s, r) => { shared.call(m, s, r); s.fragmentShader = s.fragmentShader.replace(/weathered\(diffuseColor\.rgb, roughnessFactor, (.*?), vDay, distance\(vDay, cameraPosition\)\)/, 'weathered(diffuseColor.rgb, roughnessFactor, $1, vDay)'); if (!s.fragmentShader.includes('viewMatrix), vDay);')) console.error('people: core/day.ts lays the weather on in another way now') }; return m }
  const shade = place(new MeshDepthMaterial({ side: DoubleSide })); return { paint: painted(DoubleSide), /** for what is closed */ firm: painted(FrontSide), /** far away */ away: painted(FrontSide, true), shade }
}
