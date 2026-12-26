import { DataTexture, DoubleSide, LinearFilter, MeshDepthMaterial, MeshStandardMaterial, RedFormat, RepeatWrapping, type Material } from 'three'
import { share } from '../../../core/day'
import { BONES, DOG_PARENT, M, PARENT } from './frame'
import { TEXELS } from './look'
import { STUFF, stuff } from './cloth'
import { QUAT } from './pose'
import { PART, SMILE } from './head'
import { ACROSS, TILE } from './loft'
/** Puts every corner where its bones are, and paints skin, faces, hair and clothes. One material for everything the people layer draws. */
export const LOOKS = 64, POSES = 8 // people side by side in the look texture, and in the picture of bones
const defs = `#define SMILE ${SMILE}\n#define PART ${PART}\n` + Object.entries(M).map(([k, v]) => `#define M_${k.toUpperCase()} ${v}`).join('\n')
export const READ = /* glsl */`
uniform highp sampler2D uFlesh, uBones, uLook;
vec4 flesh(int i) { return texelFetch(uFlesh, ivec2(i & ${TILE - 1}, i / ${TILE}), 0); }
// a slot here is the slot + 8192 x the strip of bones they have at the moment (crowd.ts, strip)
vec4 look(int slot, int k) { return texelFetch(uLook, ivec2((slot & ${LOOKS - 1}) * ${TEXELS} + k, (slot & 8191) / ${LOOKS}), 0); }
ivec2 boneAt(int slot, int j) { slot >>= 13; return ivec2((slot & ${POSES - 1}) * ${BONES / 2} + (j & ${BONES / 2 - 1}), slot / ${POSES} * 4 + j / ${BONES / 2}); }
/** How a bone is turned; where its joint is, and its size. Bone 0: the place on the floor and the way they face; gaze, blink, mouth, and how far they are here. */
vec4 turnOf(int slot, int j) { return texelFetch(uBones, boneAt(slot, j), 0); } vec4 placeOf(int slot, int j) { return texelFetch(uBones, boneAt(slot, j) + ivec2(0, 2), 0); }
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
uniform sampler2D uGrain; /* 256 x 256 numbers by chance: a face alone asks 11 times, and four sines each time cost the compiler and the chip dearly */ float noise1(vec2 p) { vec2 i = floor(p), f = p - i; return textureLod(uGrain, (i + f * f * (3. - 2. * f) + .5) / 256., 0.).r; }
/** at two places at once: xy and zw */ vec2 noise2(vec4 p) { vec4 i = floor(p), f = p - i; i = (i + f * f * (3. - 2. * f) + .5) / 256.; return vec2(textureLod(uGrain, i.xy, 0.).r, textureLod(uGrain, i.zw, 0.).r); }
/** Two levels of detail share a band in which each pixel shows one or the other. */
void levels() { float r = hash2(gl_FragCoord.xy), d = vFar * (1. + (r - .5) * .12); if (d < uReach[vLevel] || d >= uReach[vLevel + 1] || vHere < r) discard; }
`
const PAINT = /* glsl */`
float gloss, shine = .35; vec3 bumps = vec3(0.); float skinny = 0., under = 0.; /* below the nose */ vec2 weft; /* place on the cloth, m */ bool dry = false; /* under an umbrella of their own */
uniform float uRain, uSnow, uAway; uniform highp sampler2D uStuff; // cloth.ts
/** Rain and snow on people, instead of what core/day.ts does to walls: shoulders, hood and hat turn dark, or a little white; a few flakes elsewhere, none on the skin. */
void weathered(inout vec3 c, inout float rough, vec3 n, vec3 p) {
  float h = vAt.y, up = smoothstep(.35, .9, n.y), open = exposed(p), hangs = vWhat == M_CANOPY ? 1. : dry ? 0. : vWhat == M_HAT || vWhat == M_BRIM || vWhat == M_WRAP || vWhat == M_HAIR || vWhat == M_CURLS ? up : vWhat == M_HOOD || vWhat == M_COLLAR || vWhat == M_GEAR ? up : vWhat == M_TORSO || vWhat == M_VEST ? up * smoothstep(5.5, 7.5, h) : vWhat == M_SLEEVE ? up * smoothstep(.5, .0, h) : 0.;
  float wet = min(uRain * 4., 1.) * open * (vWhat == M_CANOPY ? 1. : vWhat == M_SHOE ? .7 : (dry ? .0 : .25) + .75 * hangs);
  if (skinny > 0.) rough = mix(rough, .48, wet * .5); else { c *= 1. - .3 * wet * smoothstep(.35, .7, rough); rough = mix(rough, vWhat == M_CANOPY ? .3 : rough * .72, wet); }
  float fall = smoothstep(0., .15, uSnow) * open; if (fall <= 0. || skinny > 0. || vWhat == M_LENS) return;
  float some = fall * (vWhat == M_CANOPY ? .6 * smoothstep(.3, .9, n.y) : .5 * hangs + (dry || n.y < -.2 ? .0 : .035)), flakes = dot(noise2(weft.xyxy * vec4(420., 420., 1100., 1100.)), vec2(.6, .4));
  c = mix(c, vec3(.8, .83, .87), mix(smoothstep(.98 - some, 1.12 - some, flakes + .3 * some), some * .75, smoothstep(4., 12., vFar))); }
// How fast vAt changes from pixel to pixel, taken once at the top. No fwidth() or texture() further down: Direct3D works out both sides of every branch that has one inside, so each pixel would pay for skin, hair and all clothes, and building took 4 s.
vec2 across, down, pix; /* = fwidth(vAt) */
/** Four stripes that thin out instead of flickering: d = how far from the middle, e = what d changes by from pixel to pixel, w = half the width */ vec4 lines(vec4 d, vec4 e, vec4 w) { return (1. - smoothstep(w - e, w + e, abs(d))) * min(w * 2. / max(e, 1e-6), 1.); }
float line(float d, float e, float w) { return lines(vec4(d), vec4(e), vec4(w)).x; }
vec4 sq(vec4 a) { return a * a; }
vec3 face(vec3 skin, vec4 hair, float cut, float age, float seed, vec4 iris) {
  float u = vAt.x, v = vAt.y, x = abs(u), sd = u < 0. ? -1. : 1., px = pix.y, e1 = px * .6, w = v - SMILE * min(x * x / .000729, 1.6) /* the height if they did not smile */, mouth = -.0761, open = vMood.z, old = max(age - .45, 0.) * 1.8; vec3 c = skin;
  float ex = (x - .0312) / .0157, y = v + .0006, tilt = ex * .0009, on = step(abs(ex), 1.); vec2 q = vec2(1. - min(x * x / .00075625, 1.), max(1. - ex * ex, 0.)); // how far from the corners of the mouth, and of the eye
  // all that is soft and round, four at a time: cheeks, nose, under the eyes, corners of the mouth; the bow of the lips (2), between the lips, fold of the lid
  vec4 spot = exp(-sq((vec4(x, u, x, x) - vec4(.045, 0., .029, .0288)) / vec4(.017, .013, .013, .0022)) - sq((vec4(v, v, v, w) + vec4(.03, .046, .0125, .0755)) / vec4(.016, .011, .004, .0022))), fine = exp(-sq(vec4((x - .0055) / .0045, u / .0028, (w - mouth) / .0013, (y - tilt - .0104 * sqrt(q.y)) / .0011)));
  vec2 mottle = noise2(vec4(vAt * 700. + seed * 90., vAt * 260.)), hairs = noise2(vec4(vAt * vec2(2600., 2000.), u * 1500. + v * 900. * sd, v * 260.)), edge = noise2(vec4(vAt * 900., vAt * 200.));
  c *= mix(vec3(1.), vec3(1.06, .8, .77), (spot.x * .8 + spot.y * .7) * mix(.35, .75, smoothstep(.05, .36, dot(skin, vec3(.33))))) * ((1. - .16 * spot.z * (.5 + age)) * (.965 + .035 * (mottle.x + mottle.y)));
  if (old > 0.) { vec4 a = smoothstep(vec4(.034, .066, .04, .05), vec4(.042, .056, .02, .056), vec4(v, v, x, x)); c *= 1. - old * .13 * (max(sin(v * 900. + 2.5 * sin(u * 45.)) * a.x * a.y * a.z, 0.) + max(sin(atan(v + .002, x - .05) * 9.) * a.w * smoothstep(.068, .06, x) * smoothstep(.02, .0, abs(v)), 0.)); }
  // shaved or growing beard, and hair cut to nothing above the ears
  vec4 a = smoothstep(vec4(.045, .06, -.158, .8), vec4(.06, .09, -.124, 1.1), vec4(x, x, v, length(vec2(u / .03, (v + .0765) / .011)))); c = mix(c, mix(hair.rgb, c * .55, .4), smoothstep(-.052, -.062, v - .5 * max(x - .03, 0.) - .02 * a.x) * (1. - a.y) * a.z * a.w * hair.w * .55 * (.75 + .5 * hairs.x));
  // lips
  vec4 arch = pow(q.xxyy, vec4(.65, .55, .62, .75)) * vec4(.0083 + .0012 * fine.x - .0007 * fine.y, -.0098, .0061, -.0043) + vec4(-.0757, -.0757, tilt, tilt); // upper and lower lip, upper and lower lid
  vec3 rose = mix(skin * mix(vec3(.86, .5, .5), vec3(.9, .4, .42), iris.w * .6), vec3(.32, .05, .07), max(iris.w - .5, 0.) * .5); c = mix(c, rose, smoothstep(-.0006 - px, .0006 + px, min(arch.x - w, w - arch.y)) * step(x, .0275) * (.72 + .28 * step(w, mouth) * .6)); a = smoothstep(vec4(.0305, .0298, 1.4, .0004), vec4(.026, .025, .5, .0011 + px * .7), vec4(x, x, length(vec2((x - .0066) / .004, (v + .0568) / .002)), abs(w - mouth) - open * .0045 * q.x));
  c *= 1. - .5 * fine.z * a.x; c = mix(c, skin * vec3(.16, .07, .06), (1. - a.w) * a.y * mix(.55, .92, open) * min(1., .0025 / max(px, 1e-5))); c *= (1. - .2 * spot.w) * (1. - .5 * a.z); // the last: nostrils
  // eyes
  float low = arch.w, up = mix(arch.z, low + .0004, vMood.y) - y; vec2 g = vec2(u - sd * .0312 - vMood.x, y - .0006); float r = length(g); a = smoothstep(vec4(.0028, .0065 - e1, .0025 - e1, .0007), vec4(.0062, .0065 + e1, .0025 + e1, .0013 + e1), vec4(r, r, r, length(g - vec2(.0021, .0022)))); vec3 b = smoothstep(vec3(.0035, .003, .0045), vec3(0.), vec3(up, up, -up));
  vec3 ball = mix(vec3(.55, .505, .48), vec3(.5, .3, .26), smoothstep(-.7, -1., ex)) * (mix(1., .45, b.x) * mix(.75, 1., q.y)); ball = mix(iris.rgb * ((1.3 + .175 * sin(atan(g.y, g.x) * 23. + seed * 9.)) * mix(1.5, .55, a.x) * mix(1., .6, b.y)), ball, a.y); ball = mix(vec3(.004), ball, a.z);
  ball *= mix(1., .62, smoothstep(.0006, .003, px)); /* from a few metres an eye is dark: lids and lashes shade it */ ball += .95 * (1. - a.w) * day.x * pow(.0012 / (.0012 + e1), 2.); c *= (1. - .34 * fine.w * step(abs(ex), 1.05)) * (1. - .22 * b.z * step(up, 0.) * on);
  c = mix(c, ball, smoothstep(-e1, e1, min(up, y - low)) * on); vec4 lash = lines(vec4(up, y - low, 9., 9.), vec4(pix.y + pix.x * .5 * abs(ex)), vec4(.0006 + .0005 * iris.w + .0003 * max(ex, 0.), .0004, 1., 1.)); c = mix(c, hair.rgb * .175 + skin * .03, lash.x * step(abs(ex), 1.03) * .8); c = mix(c, skin * vec3(.6, .42, .38), lash.y * on * .4);
  // brows
  float bx = (x - .0125) / .034, along = clamp(bx, 0., 1.), arc = .0148 + .0046 * sin(along * 2.1) - .0035 * max(bx - .55, 0.), lady = step(.01, iris.w), thick = mix(.0044, .0014, along) * mix(1.1, .8, lady); a = smoothstep(vec4(thick * .5, -.06, 1.05, .03), vec4(thick * 1.15 + px, .2, .8, .06), vec4(abs(v - arc), bx, bx, x)); c = mix(c, mix(hair.rgb, skin * .3, .22), (1. - a.x) * a.y * a.z * (.72 + .28 * hairs.y) * mix(.92, .76, lady));
  // where the hair begins
  vec4 b4 = smoothstep(vec4(.0635, .071, -.05, .064), vec4(.073, .084, -.02, .088), vec4(v + .012 * a.w + .004 * edge.x, x + .35 * min(v, 0.) + .003 * edge.x, v + max(x - .1, 0.), x - .4 * max(v - .012, 0.) + .008 * edge.y)); float hairy = min(b4.x + b4.y * step(-.085, v) * b4.z, 1.); if (cut < .9) hairy *= (cut > .5 ? .42 : .85 * b4.w * smoothstep(.098, .05, v + .01 * edge.y)) * (.75 + .5 * hairs.x);
  return mix(c, hair.rgb * (.6 + .4 * noise1(vec2(u * 1400., v * 90.))), hairy);
}
`
const NEAR = /* glsl */`
if (vWhat == M_CUT || !gl_FrontFacing && vLevel < 2 && (vWhat == M_TORSO && vAt.y > 1.6 && vAt.y < 7.5 || vWhat == M_LEG && vAt.y < 1.8)) discard; /* the inside of what is closed: nobody looks up a jacket or down a collar here */ float age = mod(L0.w, 2.), seed = look(me, 9).w, near_ = 1. - smoothstep(6., 14., vFar), h = vAt.y, x = abs(vAt.x); vec2 at = vAt; vec4 T = look(me, 2), two = look(me, 3), own = look(me, vWhat == M_SHOE ? 5 : 4);
${STUFF}
// what only one of them has
if (uAway > .5) { // far.ts, a few pixels wide each: plain colours, and that is what the table gives
  if (vWhat == M_HAIR) { ao *= 1. + .45 * look(me, 1).r; if (two.w > 1.5) col = two.w > 2.5 ? look(me, 9).rgb : T.rgb; col *= .92; shine = .22; gloss = .74; } else if (top && cut == 6 && x < .062 * smoothstep(3.9, 8.6, h) - .004) col = two.rgb * .8; }
else if (vWhat == M_FACE) { col = face(L0.rgb, look(me, 1), two.w, age, seed, look(me, 10)); under = exp(-sq(at.xxxx / .017).x) * smoothstep(-.07, -.062, h) * smoothstep(-.044, -.052, h); if (x < .0465 && x > .016 && h < .007 && h > -.005) { gloss = .24; shine = .8; } }
else if (vWhat == M_HAND) { col *= mix(vec3(1.), vec3(1.03, .86, .82), .5 * smoothstep(.42, .55, h)); if (at.x > 2.) col = mix(col, max(col, vec3(.35, .2, .15)), .35); else if (h > .5 && h < 1.5) { float n = smoothstep(1.1, .8, length(vec2((fract((at.x + 1.) * 2.) - .5) / .3, (h - .955) / .035))); col = mix(col, col * 1.12 + vec3(.05, .025, .02), n * .7); gloss = mix(gloss, .4, n); } }
else if (vWhat == M_SCALP) { if (two.w > .5 && two.w < .9) col = mix(col, look(me, 1).rgb, .45); }
else if (vWhat == M_HAIR || vWhat == M_CURLS) { // u: across the strands. They fall from the crown, or sideways from a parting, or run back to a knot
  ao *= 1. + .45 * look(me, 1).r; /* light goes through pale hair */ if (vLevel > 1 && two.w > 1.5) col = two.w > 2.5 ? look(me, 9).rgb : T.rgb;
  float flow = floor(at.x * .5 + .5), u = (at.x - flow * 2.) * 360., v = h, deg = abs(u); vec3 p = vRest; vec4 a = smoothstep(vec4(.03, .05, .045, .04), vec4(.075, .0, .03, .055), p.yzzy);
  if (flow == 1.) u = mix(u, (p.x > PART ? 1. : -1.) * (90. + p.z * 640.), a.x * a.y); else if (flow == 2.) u = atan(p.x, p.y - .03) * 57.3;
  bool curls = vWhat == M_CURLS; vec2 cg = at * vec2(95., 24.); cg += 1.6 * noise2(vec4(cg, cg + 5.6) * 1.6); vec4 spot = curls ? vec4(cg * 1.7, cg * 4.1) : vec4(u * 1.3 + 2. * sin(v * 5.), v * 3., u * 4.7, v * 7.);
  vec2 s2 = noise2(spot), lock = noise2(vec4(u * .21 + seed * 40., v * 2.6, p.y < .042 ? vec2(v * 34., 3.) : vec2(p.z * 260., 1.))), tip = noise2(vec4(u * 2.6, 3., u * .6, 8.)), side = noise2(vec4(deg * .7, seed * 30., v * 9., seed * 90. + step(0., at.x - 2.) * 7.)); float s = mix(.5, dot(s2, curls ? vec2(.6, .4) : vec2(.55, .45)), 1. - smoothstep(3., 9., vFar) * .75);
  if (vLevel == 0 && (v > 1. - .06 * tip.x - .05 * tip.y || flow == 1. && v > .42 && p.y < .03 + .012 * side.x && deg > 54.5 && deg < 66. + 7. * side.y + 3. * lock.y)) discard; // no straight edge beside the face
  col *= (.62 + .6 * s) * (.8 + .4 * lock.x); gloss = .66 + .16 * s; bumps.x = (s - .5) * (curls ? .9 : .4); float part = p.x - PART - .0016 * lock.y, on = flow == 1. ? a.z * a.w : 0.; col *= 1. - .3 * on * exp(-pow(part / .005, 2.)); col = mix(col, L0.rgb * .6, on * line(part, rest, .0008) * .38);
}
else if (vWhat == M_FUR) { float part = floor(h), along = fract(h), high = at.x; vec2 s2 = noise2(at.xyxy * vec4(90., 34., 190., 70.)), n = noise2(vec4(at * vec2(7., 9.) + seed * 40., at * vec2(2.4, 4.5) + seed * 70. + part * 3.)); float s = s2.x * .6 + s2.y * .4;
  // which part of the coat has the second colour: none, saddle and socks, patches, mask and belly, paws
  float second = cut == 1 ? (part == 0. ? smoothstep(.42, .62, high + .2 * n.x) : part == 2. ? smoothstep(.6, .8, along) * .9 : part == 6. ? smoothstep(.3, .7, high) : part == 7. ? .75 : 0.) : cut == 2 ? (part == 7. ? 1. : part == 4. || part == 5. ? 0. : smoothstep(.5, .56, n.y))
    : cut == 3 ? (part == 0. ? smoothstep(.45, .1, high) : part == 2. ? smoothstep(.55, .3, high) * smoothstep(.3, .6, along) : part > 3. && part < 6. ? smoothstep(.55, .85, along) : part == 6. ? smoothstep(.5, .1, high) : 0.) : cut == 4 ? (part == 2. ? smoothstep(.45, .7, along) : part == 7. ? 1. : 0.) : 0.;
  col = mix(col, two.rgb, second) * (.72 + .5 * s); bumps.x = (s - .5) * .35 * near_; if (part == 7. && !gl_FrontFacing) col *= .75; }
else if (vWhat == M_CANOPY) { float wire = max(1. - smoothstep(.0, .02 + pix.x, abs(fract(at.x + .5) - .5)), step(.965, h)); if (look(me, 6).x < 0.) { if (wire < .5 && hash2(gl_FragCoord.yx + 7.) > .3) discard; col = mix(vec3(.62, .67, .7), vec3(.3), wire); gloss = .12; shine = 3.; } else col *= (1. - .25 * wire) * (gl_FrontFacing ? 1. : .55); }
else if (vWhat == M_WHEEL) { ao = 1.; float r = length(at), g = atan(h, at.x), sp = vOpen > .2 ? line(abs(fract(g * 24. / 6.2831853) - .5) * r * .26, max(pix.x, pix.y), .006) : step(.0, sin(g * 5.)) * .8; if (r < .86) { bool gap = r < .8 && r > .12 && sp <= .5; if (gap && vOpen > .2) discard; col = vec3(gap ? .05 : .4); gloss = .4; } }
else if (vWhat == M_CUP) { if (h > .12 && h < .22) col = vec3(.3, .19, .1); } else if (vWhat == M_BOARD) { if (length(vAt - vec2(10.12, 0.)) < .2) col = vec3(.01); }
else if (vWhat == M_SHOE) { ao *= .9; if (h < (sporty ? .102 : .076)) col = mix(vec3(.02), vec3(.72), own.w) * (h < .02 ? .6 : 1.); else if (sporty) col *= mix(1., mix(.7, 1.25, step(.45, fract(at.x * 26.))), smoothstep(.0, .02, min(at.x - .42, .68 - at.x)) * smoothstep(.17, .19, h) * near_); }
else if (vWhat == M_HAT || vWhat == M_BRIM || vWhat == M_WRAP) { if (vWhat == M_BRIM) col *= 1. - .15 * step(.5, fract(h * 7.)) * near_; if (h > 1.) col *= .4; }
else if (d.z == 2.) { vec4 a = exp(-sq((h + vec4(-.35, -1., .3, 0.)) / vec4(.5, .12, .4, 1.)) - sq(vec4(x, x, x - .4, 0.) / vec4(.13, .16, .08, 1.))); col = mix(col, col * 1.45 + .03, dot(a.xyz, vec3(.8, .5, .5)) * .55 * (.7 + .6 * noise1(at * vec2(24., 14.)))); } // jeans, worn on knees and seat
else if (top && (cut == 4 || cut == 6)) { // buttons; and a blazer stands open over the shirt
  if (cut == 6) { float open = .062 * smoothstep(3.9, 8.6, h) - .004, lapel = open + .055 * smoothstep(3.9, 7.2, h) * smoothstep(8.8, 7.3, h); bool in_ = x < open; if (in_) col = two.rgb * (.9 - .35 * smoothstep(open - .02, open, x)); col *= 1. - (in_ ? .3 : .5 * step(4., h)) * line(in_ ? at.x : x - lapel, pix.x + .03 * pix.y, .0014); }
  if (h > 1. && length(cut == 4 ? vec2(at.x, (fract(h * .95) - .5) * .0947) : vec2(at.x - .014, (abs(h - 2.8) - .5) * .09)) < (cut == 4 ? .0045 : .006)) { col *= cut == 4 ? .75 : .5; gloss = .33; } }
if (m.x > 0.) { vec2 mt = weft = at * m; if (near_ > 0. && vWhat != M_CANOPY) { // threads, when close
  vec3 tint; vec4 s = surfGrad(SURF_STUCCO, mt * 2.2, across * m * 2.2, down * m * 2.2, tint); col *= mix(1., s.x, near_ * .28); bumps.xy += s.yz * near_ * .12;
  if (d.z == 1.) { vec2 k = mt * vec2(230., 210.); float r = abs(fract(k.x) - .5) * 2., v = fract(k.y + r * .55), e = max(pix.x * m.x * 230., pix.y * m.y * 210.), on = 1. - smoothstep(.25, .7, e); col *= mix(.93, .74 + .34 * smoothstep(0., .35, v) * smoothstep(1., .7, v) * smoothstep(1.02, .75, r), on); } if (d.z == 2.) col *= 1. + .16 * sin((mt.x + mt.y * 1.05) * 5200.) * (1. - smoothstep(1.5, 3., vFar)); } }
`
/** Near and far in one program: another one would cost the time of a whole material. */
const MAIN = `
levels(); across = dFdx(vAt); down = dFdy(vAt); pix = abs(across) + abs(down); float rest = fwidth(vRest.x), ao = vOpen; int me = vSlot; vec4 L0 = look(me, 0); dry = L0.w > 1.5; weft = vAt * .1; vec3 col;
${NEAR}
diffuseColor.rgb = col;
`
const grain = () => { let s = 7; const t = new DataTexture(Uint8Array.from({ length: 65536 }, () => (s = Math.imul(s, 48271) >>> 0) >>> 12), 256, 256, RedFormat); t.wrapS = t.wrapT = RepeatWrapping; t.minFilter = t.magFilter = LinearFilter; t.needsUpdate = true; return t }
export function skin(uniforms: Record<string, { value: unknown }>) {
  const uGrain = { value: grain() }, uStuff = { value: stuff() }, place = <T extends Material>(m: T, away = false) => {
    const depth = !!(m as { isMeshDepthMaterial?: boolean }).isMeshDepthMaterial
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, uniforms, { uGrain, uStuff, uAway: { value: +away } })
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + VERTEX).replace('#include <beginnormal_vertex>', 'body(); vec3 objectNormal = bodyN;').replace('#include <begin_vertex>', `${depth ? 'body();' : ''} vec3 transformed = bodyRoot.xyz + bodyAt${depth ? ' - bodyN * .009' : ''};`)
      if (depth) { s.fragmentShader = s.fragmentShader.replace('void main() {', defs + READ + SEEN + 'void main() { if (vWhat == M_CUT || vFar > uCast * (1. - .2 * hash2(gl_FragCoord.xy))) discard; // thins out towards the last ones that throw one\n'); return }
      // from the eye, not from the middle of the city: 32 bits are too few for a millimetre over there
      s.vertexShader = s.vertexShader.replace('#include <logdepthbuf_vertex>', 'mvPosition = vec4(mat3(viewMatrix) * (bodyRoot.xyz - cameraPosition + bodyAt), 1.); gl_Position = projectionMatrix * mvPosition;')
      s.fragmentShader = s.fragmentShader.replace('void main() {', defs + READ + SEEN + PAINT.replaceAll('day.x', '(1. - uDayNight * .7)') + 'void main() {').replace('#include <color_fragment>', MAIN).replace('#include <roughnessmap_fragment>', 'float roughnessFactor = gloss;')
        .replace('#include <normal_fragment_maps>', /* glsl */`if (under > 0.) { vec3 w = inverseTransformDirection(normal, viewMatrix); w.y *= 1. - .5 * under; normal = normalize(transformDirection(w, viewMatrix)); } { vec3 dx = dFdx(-vViewPosition), dy = dFdy(-vViewPosition); vec2 ux = across, uy = down; float det = ux.x * uy.y - ux.y * uy.x; if (abs(det) > 1e-12 && (bumps.x != 0. || bumps.y != 0.)) { vec3 T = normalize((dx * uy.y - dy * ux.y) * sign(det) + 1e-9), B = normalize((dy * ux.x - dx * uy.x) * sign(det) + 1e-9); normal = normalize(normal - T * bumps.x - B * bumps.y); } }`)
        .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularColor *= shine; if (skinny > 0.) material.specularF90 *= .45;')
        .replace('#include <lights_fragment_end>', /* glsl */`#include <lights_fragment_end>
if (skinny > 0.) ao *= 1. + (.9 + 1.5 * under) * max(-inverseTransformDirection(normal, viewMatrix).y, 0.); /* light off their own clothes, under chin and nose */ reflectedLight.indirectDiffuse *= ao * mix(vec3(1.), vec3(1.2, .96, .88), under); ao = min(ao, 1.); reflectedLight.directDiffuse *= mix(1., ao, .5); reflectedLight.directSpecular *= ao; reflectedLight.indirectSpecular *= ao;
#if NUM_DIR_LIGHTS > 0
if (skinny > 0.) { float k = dot(normal, directLight.direction); reflectedLight.directDiffuse += diffuseColor.rgb * RECIPROCAL_PI * directLight.color * vec3(.1, .036, .024) * smoothstep(0., .1, k) * (1. - smoothstep(.1, .4, k)) * ao; } // only where core/day.ts has worked out the shadow
#endif`)
    }
    m.customProgramCacheKey = () => `people ${m.type}`; return m
  }
  const painted = (shut: boolean, away = false) => { const m = share(place(new MeshStandardMaterial({ side: DoubleSide }), away)); m.userData.shut = shut; const shared = m.onBeforeCompile; m.onBeforeCompile = (s, r) => { shared.call(m, s, r); s.fragmentShader = s.fragmentShader.replace(/weathered\(diffuseColor\.rgb, roughnessFactor, (.*?), vDay, distance\(vDay, cameraPosition\)\)/, 'weathered(diffuseColor.rgb, roughnessFactor, $1, vDay)'); if (!s.fragmentShader.includes('viewMatrix), vDay);')) console.error('people: core/day.ts lays the weather on in another way now') }; return m }
  const shade = place(new MeshDepthMaterial({ side: DoubleSide })); return { paint: painted(false), /** for what is closed: crowd.ts has its back left out (`shut`) */ firm: painted(true), /** far away */ away: painted(true, true), shade }
}
