import { ACT, GEAR } from './kinds'
import { BONES } from './frame'
import { ROWS } from './moves'
/** How everyone stands, walks and does things. One pass over a small picture works out every bone of everyone near once a frame; the bodies and their shadows only read it.
 *  Own space: x right, y up from the floor, z back (they face -z), real metres. Hands and feet are put where they belong and the elbows and knees follow. */
const id = (s: string) => s.replace(/\W+/g, '_').toUpperCase(), n = (x: number) => { const s = x.toFixed(4); return s.includes('.') ? s : s + '.' }
/** Metres covered in two steps at v m/s by legs `leg` long (hip to floor). Longer steps when faster, as people do; the page counts the phase with the same sum, so feet do not slide. */
export const stride = (v: number, leg: number) => { const k = Math.min(Math.max((v - 1.9) / .45, 0), 1), run = k * k * (3 - 2 * k); return 2 * (Math.sqrt(.39 * Math.max(v, .12)) * (1 - run) + (.3 * v + .16) * run) * leg / .92 }
const STRIDE = 'float stride(float v, float leg) { return 2. * mix(sqrt(.39 * max(v, .12)), .3 * v + .16, smoothstep(1.9, 2.35, v)) * leg / .92; }'
export const QUAT = /* glsl */`
vec4 qmul(vec4 a, vec4 b) { return vec4(a.w * b.xyz + b.w * a.xyz + cross(a.xyz, b.xyz), a.w * b.w - dot(a.xyz, b.xyz)); }
vec3 qrot(vec4 q, vec3 v) { return v + 2. * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
vec4 qmix(vec4 a, vec4 b, float t) { return normalize(mix(a, dot(a, b) < 0. ? -b : b, t)); }`
export const DEFINES = ACT.map((a, i) => `#define A_${id(a)} ${i}`).concat(GEAR.map((g, i) => `#define G_${id(g)} ${i}`)).join('\n') + `\n#define BONES ${BONES}\n`
/** For all programs of pass.ts. */
export const TOOLS = DEFINES + ROWS + '\n' + STRIDE + QUAT + /* glsl */`
#define PI 3.14159265
#define ROW(row, i) texelFetch(uMoves, ivec2(i, row), 0)
uniform highp sampler2D uMoves, uLook; uniform float uTime, uRain, uSnow; uniform vec2 uWind;
/** ry(r.y) * rx(r.x) * rz(r.z): nod (+ = looks up), turn (+ = left), tilt (+ = right side up) */ vec4 euler(vec3 r) { vec3 s = sin(r * .5), c = cos(r * .5); vec4 a = vec4(c.y * s.x, s.y * c.x, -s.y * s.x, c.y * c.x); return a * c.z + vec4(a.y, -a.x, a.w, -a.z) * s.z; }
/** the three directions of a turn */ mat3 axes(vec4 q) { vec3 d = q.xyz * 2., s = q.xyz * d, w = q.w * d; float xy = q.x * d.y, xz = q.x * d.z, yz = q.y * d.z; return mat3(1. - s.y - s.z, xy + w.z, xz - w.y, xy - w.z, 1. - s.x - s.z, yz + w.x, xz + w.y, yz - w.x, 1. - s.x - s.y); }
/** Middle joint of a limb a + b long from A to B (B is brought within reach), bending towards \`pole\`. */
vec3 bend(vec3 A, inout vec3 B, float a, float b, vec3 pole) { vec3 d = B - A; float l = max(length(d), 1e-4), m = clamp(l, abs(a - b) + .02, (a + b) * .9995), x = (a * a - b * b + m * m) / (2. * m); d /= l; B = A + d * m; return A + d * x + normalize(pole - d * dot(pole, d)) * sqrt(max(a * a - x * x, 0.)); }
float hash(float x) { return fract(sin(x * 12.9898) * 43758.5453); }
/** slow, uneven to and fro, -1..1 */ vec3 sway(vec3 t, vec3 k) { return sin(t + k * 6.) * .6 + sin(t * .61 + k * 17.) * .4; }
/** holds still, then goes to a new value (-1..1) every \`gap\` s */ float turnTo(float t, float gap, float k, float quick) { t = t / gap + k * 31.; float i = floor(t), f = fract(t); return mix(hash(i + k * 7.), hash(i + 1. + k * 7.), smoothstep(1. - quick / gap, 1., f)) * 2. - 1.; }
float since(float t) { return mod(uTime - t + 1800., 3600.) - 1800.; }
struct Man { float s, hipX, hip, knee, ankle, ball, waist, chest, neck, head, headZ, armX, arm, up, fo, hand, belly, wide, hs, side, hips, seed, luck, whim, brolly, k, move, phase, v, spin, slope; } m; // k: how far they have come from what they did to what they do; move: standing 0 .. walking 1; brolly: 0 furled .. 1 up; spin: turning on the spot, + = to the left; hips: half their width; luck, whim: two numbers of their own by chance, drawn once, for another program may draw others from the same seed
#define S(i) (i == 0 ? -1. : 1.)
/** The beat of an act (moves.ts): what comes and goes with the time, as a sine or as things done now and then. */
vec2 beat(int a, float k, float at, out float c) { vec4 b = ROW(a, 0); c = fract(uTime_ * b.x + k); vec4 u = smoothstep(ROW(a, 1), ROW(a, 1).zwzw, vec4(c)), d = smoothstep(ROW(a, 2), ROW(a, 2).zwzw, vec4(c)); float s = sin(uTime_ * b.z + at); return vec2(s, abs(s)) + u.xy * (1. - d.xy); }
`.replaceAll('uTime_', 'm_t').replace('float since', 'float m_t; /* their own time */ float since')
/** Legs, hips and back, once per person: seven rows of numbers, namely hips and left knee, turn of the hips and right knee, back and nod, left foot and turn of the head, right foot and tilt, turns of the feet. */
export const LOWER = /* glsl */`
bool skirt; void who(vec4 L) {
  int a = R_BUILD + int(L.x), b = R_BUILD + int(L.y); vec4 B[5]; for (int i = 0; i < 5; i++) B[i] = mix(ROW(a, i), ROW(b, i), L.z) * L.w;
  m.s = L.w * mix(ROW(a, 3).w, ROW(b, 3).w, .5) / 1.76; m.hipX = B[0].x; m.hip = B[0].y; m.knee = B[0].z; m.ankle = B[0].w; m.ball = B[1].x; m.waist = B[1].y; m.chest = B[1].z; m.neck = B[1].w; m.head = B[2].x; m.headZ = B[2].y; m.armX = B[2].z; m.arm = B[2].w; m.up = B[3].x; m.fo = B[3].y; m.hand = B[3].z; m.belly = max(B[4].y - .11 * m.s, 0.); m.wide = clamp(L.z, 0., 1.); m.hips = B[4].z; m.side = max(B[4].z + .02 - m.armX + .015, 0.) * 1.5 + .05 * m.wide;
}
/** On their feet: the weight on one leg, then on the other. Left and right at once. */
void stand(out vec4 b[7]) {
  float k = m.seed * 40., go = smoothstep(-.35, .35, sin(m_t * .21 + k) + .35 * sin(m_t * .13 + k * 3.)) * 2. - 1.; const vec2 e = vec2(-1., 1.);
  vec2 free = max(-go * e, 0.), x = e * (.088 + .03 * hash(k + 2.) + .02 * free) * m.s, z = (-e * (hash(k) - .5) * .07 - free * .05) * m.s, turn = -e * (.1 + .16 * hash(k + 5.) + .1 * free);
  vec2 c = fract(m.phase + vec2(0., .5)), u = max(c * 2. - 1., 0.), w = mix(.39 - 1.57 * c, .785 * smoothstep(0., 1., u) - .39, step(.5, c)) * m.spin, up = sin(PI * u) * abs(m.spin), C = cos(w), S = sin(w), x0 = x; x = C * x0 + S * z; z = C * z - S * x0; vec2 y = m.ankle + .05 * up * m.s; turn += w; // turning on the spot, in small steps: a foot stays where it is put while the body turns over it
  vec3 tilt = vec3(0., go * -.05, go * .055), X = qrot(euler(tilt), vec3(m.hipX, 0., 0.)); float hx = go * .032 * m.s, full = m.hip - m.ankle; vec2 dx = x - e * X.x - hx, dz = z - e * X.z, low = y - e * X.y + sqrt(max(full * full * .9965 - dx * dx - dz * dz, .01)); // the leg that carries is straight
  b[0] = vec4(hx, min(low.x, low.y), 0., .12); b[1] = vec4(tilt, .12); b[2] = vec4(0., go * .04, -go * .075, 0.); b[3] = vec4(x.x, y.x, z.x, 0.); b[4] = vec4(x.y, y.y, z.y, 0.); b[5] = vec4(-.25 * up.x, turn.x, 0., 0.); b[6] = vec4(-.25 * up.y, turn.y, 0., 0.);
}
/** On a seat so high: upright or leaning forward, ankles crossed, or one leg over the other; short legs dangle. */
void sit(float seat, float lean, out vec4 b[7]) {
  float k = hash(m.seed * 91.), s = m.s, hy = seat + .088 * s * mix(1., 1.15, m.wide), thigh = m.hip - m.knee, y = max(hy - .01 - m.knee, 0.), knee = skirt ? -.03 : .1 + .12 * hash(k * 3.), wide = skirt ? .05 : .085 + .05 * hash(k * 9.), flat_ = y < .02 ? 1. - lean : 0., crossed = k < .22 ? flat_ : 0., over = k > .72 && !skirt ? flat_ : 0.; vec3 w = sway(m_t * vec3(.2, .17, 0.), vec3(k));
  vec3 l = vec3(-wide * s, m.ankle + y, -(thigh * .93 + (hash(k * 5. - 1.) - .35) * .16 * s)), r = vec3(wide * s, l.y, -(thigh * .93 + (hash(k * 5. + 1.) - .35) * .16 * s)), t = vec3(y > .02 ? -.3 : 0., skirt ? 0. : .15, 0.), t2 = vec3(t.x, -t.y, 0.); // knees together in a skirt
  r = mix(mix(r, l + vec3(.045, .01, -.03) * s, crossed), vec3(-.06 * s, hy + .02 * s - m.knee * .62, -thigh - m.knee * .5), over); t2 = mix(t2, vec3(-.35 + .1 * sin(m_t * 1.7), .1, 0.), over); t2.x += .1 * crossed; l.x += .02 * crossed; l.z = mix(l.z, -thigh * .92, over);
  b[0] = vec4(0., hy, 0., knee); b[1] = vec4(mix(.16, -.12, lean), 0., .03 * over, mix(knee, -.12, over)); b[2] = vec4(mix(-.1 - .05 * w.x, -.42, lean), .05 * w.y, 0., 0.); b[3] = vec4(l, 0.); b[4] = vec4(r, 0.); b[5] = vec4(t, 0.); b[6] = vec4(t2, 0.);
}
/** leaning forward on their seat */ float leans(int a) { return a == A_SIT_FORWARD || a == A_TYPE && m.luck > .7 ? 1. : 0.; }
/** What they do with it: one row of moves.ts over that. */
void lower(int a, bool seated, vec4 st[7], vec4 si[7], out vec4 p[7]) {
  float k = m.luck, c, s = m.s; vec2 o = beat(a, k, 0., c); int row = int(ROW(a, 0).w); row += a == A_SIT_ON_GROUND ? (skirt || k >= .42 && k < .72 ? 1 : k < .42 ? 0 : 2) : a == A_LIE && k > .4 || a == A_LEAN && k > .55 ? 1 : 0; row = seated && a != A_SWING ? B_AS : row; o.x = a == A_JUMP ? max(4. * (c - .55) * (1. - c) / .2025, 0.) : o.x;
  vec4 on = ROW(row, 21), keep[7] = vec4[](vec4(step(.75, on.x), step(.25, on.x), step(.75, on.x), on.w), vec4(on.yyy, on.w), vec4(on.zzz, 0.), on.wwww, on.wwww, on.wwww, on.wwww), size[7] = vec4[](vec4(s, s, s, 1.), vec4(1.), vec4(1.), vec4(s, s, s, 1.), vec4(s, s, s, 1.), vec4(1.), vec4(1.));
  for (int i = 0; i < 7; i++) p[i] = (seated ? si[i] : st[i]) * keep[i] + size[i] * (ROW(row, i) + o.x * ROW(row, i + 7) + o.y * ROW(row, i + 14));
  p[0].y += (on.x > 0. ? 0. : 1.) * .02 * m.wide * s; p[0].z = a == A_LEAN ? .11 : p[0].z; /* from the wall */ p[3].y += (1. - on.w) * m.ankle; p[4].y += (1. - on.w) * m.ankle; p[2].z += a == A_STRETCH ? o.x * .38 * sin(c * 25.) : 0.;
}
`
/** Walking and running, left and right at once. */
export const GAIT = /* glsl */`
void gait(out vec4 b[7]) {
  float v = m.v, run = smoothstep(1.9, 2.35, v), L = stride(v, m.hip), d = mix(mix(.665, .605, smoothstep(.5, 1.5, v)), .36, run), A = L * d * .5, G = L * (1. - d), top = m.hip + .03 * m.s, w = 2. * PI * fract(m.phase), go = smoothstep(.15, 1.1, v), full = m.hip - m.ankle, strike = mix(.36, .06, run) * go, push = mix(1.12, 1.15, run) * mix(.75, 1., go); const vec2 e = vec2(-1., 1.);
  vec3 tilt = vec3(-.02 - .05 * run, -(.075 + .03 * run) * cos(w) * go, -.05 * cos(w - 1.45) * go), X = qrot(euler(tilt), vec3(m.hipX, 0., 0.));
  vec2 c = fract(m.phase + vec2(0., .5)), down = step(c, vec2(d)), s = c / d, u = max((c - d) / (1. - d), 0.), u2 = u * u, u3 = u2 * u, arc = sin(PI * u); // on the ground, s of its time there; in the air, u of it
  vec2 z = mix(A * (2. * u3 - 3. * u2 + 1.) + G * (u3 - 2. * u2 + u) - A * (3. * u2 - 2. * u3) + G * (u3 - u2), c * L - A, down) + mix(.25, .12, run) * A, lift = (1. - down) * (mix(.028 * m.s * arc, m.hip * .3 * sin(PI * pow(u, vec2(.75))) * (1. - .55 * u), run) + max(m.slope, 0.) * .25 * arc * m.hip);
  vec2 pitch = mix(mix(vec2(-push * .985), vec2(strike), smoothstep(0., mix(.78, .9, run), u)), strike * (1. - smoothstep(0., .15, s)) - push * pow(smoothstep(mix(.5, .38, run), 1.02, s), vec2(1.35)), down), toe = mix(push * (1. - smoothstep(0., .35, u)), max(-pitch, 0.), down), reach = mix((1. - smoothstep(.72, 1., u)) * .14, smoothstep(.72, .95, s) * .12, down);
  vec2 C = cos(pitch), S = sin(pitch), ay = vec2(-m.ankle), az = mix(vec2(.05 * m.s), vec2(-m.ball), step(pitch, vec2(-1e-6))), y = m.ankle + lift + ay - (ay * C - az * S) - m.slope * z, x = e * mix(.052, .034, run) * m.s; z += az - (ay * S + az * C); // about the ball when the heel is up, about the heel when the toes are
  vec2 lm = full * (.9978 - down * .0085 * smoothstep(0., .14, s) * (1. - smoothstep(.2, .48, s))), dx = x - e * X.x, dz = z - e * X.z, low = y - e * X.y + sqrt(max(lm * lm - dx * dx - dz * dz, .01)) + reach * m.s; pitch += down * atan(m.slope) * (1. - smoothstep(.1, .5, -pitch));
  float soft = -.012 * log(exp(min((top - low.x) / .012, 80.)) + exp(min((top - low.y) / .012, 80.)) + .02) + top, bob = m.hip * .945 - .033 * m.s * cos(2. * (w - PI * d)); // walking: over the straight leg; running: lowest in the middle of each step
  b[0] = vec4(-.02 * cos(w - 1.75) * go * (1. - run * .6) * m.s, mix(soft, bob, run), 0., .02); b[1] = vec4(tilt, .02); b[2] = vec4(-(.03 + .02 * v) * mix(1., 1.25, run) - max(m.slope, 0.) * .35, (.17 + .08 * run) * cos(w - .1) * go, .035 * cos(w - 1.45) * go, 0.);
  b[3] = vec4(x.x, y.x, z.x, 0.); b[4] = vec4(x.y, y.y, z.y, 0.); b[5] = vec4(pitch.x, .09, toe.x, 0.); b[6] = vec4(pitch.y, -.09, toe.y, 0.);
}
`
/** One hand at a time, now and before: which rows of moves.ts hold, and how far the second has come over the first. The branches only choose rows; the sum is written once. */
export const UPPER = /* glsl */`
/** hand, elbow's direction, fingers, palm: each with one number of the others beside it, as the picture of arms keeps them */
void upper(int a, bool seated, float seat, int g, int I, bool coat, bool skirt, vec3 ankle, out vec4 h[4]) {
  float t = m_t, k = m.whim, e = S(I), w = 2. * PI * fract(m.phase), run = smoothstep(1.9, 2.35, m.v) * m.move, q = e * cos(w - .12) * m.move * mix(.28 * smoothstep(.2, 1.5, m.v) + .05, .62, run) * mix(.8, 1.2, k), c, on = 1.; bool right = I == 1, left = !right, going = m.move >= .5;
  vec4 nod = ROW(a, 3), sw = ROW(a, 4), rows = ROW(a, 5); int f = int(sw.w); bool cup = g == G_COFFEE && (f & 1) == 1 || a == A_DRINK, call = a == A_PHONE || g == G_PHONE_IN_HAND && (f & 2) == 2 && !seated && !going; int by_ = cup ? A_DRINK : a; vec2 b = beat(by_, (ROW(a, 0).y > .5 ? m.luck : m.whim), right ? rows.w : rows.z, c); if (cup && going && a != A_DRINK) b.x = 0.;
  head += nod.xyz + sw.xyz * sway(t * vec3(1.7, .6, .9), k + vec3(0., 0., .5)); head.x += ROW(by_, 3).w * b.x - (call ? .42 * mix(1., .75, m.move) : 0.) - (g == G_WALKER ? .12 : 0.) - (a == A_LISTEN ? .07 * smoothstep(.55, 1., sin(t * .9 + k * 9.)) * (.5 + .5 * sin(t * 7.)) : 0.);
  // hanging, or swinging against the legs; else in a pocket, folded before or behind them
  vec3 o0 = vec3(.03 + q - .06 * m.move + .1 * run, .115 + .02 * m.move, mix(.2 + .12 * k + m.move * (.14 + .55 * max(q, 0.)), 1.62 + .5 * q, run)), o = vec3(b.x); int A = H_HANG, B = int(right ? rows.y : rows.x), G = -1;
  if (seated) A = k < .55 ? H_LAP : H_CLASPEDLOW;
  else if (!going && (a == A_STAND || a == A_WALK || a == A_LISTEN || a == A_LEAN || a == A_SMOKE_BREAK)) {
    float u = a == A_LISTEN ? fract(k * 3.7) * .7 + .3 : fract(k * 5.3); bool L = g == G_DOG_ON_LEASH || g == G_SKATEBOARD || g == G_SHOPPING_BAGS, R = g == G_COFFEE || g == G_UMBRELLA || g == G_SUITCASE || g == G_WHITE_CANE || g == G_PHONE_IN_HAND || g == G_SHOPPING_BAGS, any = L || R;
    if (any ? u > .5 && L != R && right == L : u >= .3 && u < .5 && (left || u < .42)) A = coat ? H_POCKETCOAT : H_POCKET; else if (!any && u >= .5) A = u < .72 ? H_CLASPED : H_CROSSED;
  }
  if (a == A_SIT_ON_GROUND) { float u = skirt ? .6 : m.luck; B += u < .42 ? 0 : u < .72 ? 2 : 4; } if (a == A_LIE && right && k <= .5) B = H_LIEBELLY; if (call) B = right || k > .55 ? H_PHONE : -1; if (cup && right) B = H_DRINK;
  if (a == A_TALK) { vec3 j = sway(t * vec3(2.3, 3.1, 1.9), k + vec3(0., .3, .6)); o = right ? j : j.yzx; on = smoothstep(-.2, .5, sin(t * .55 + k * 9.) + .6 * sin(t * .23 + k * 4.)) * (right ? 1. : smoothstep(0., .6, sin(t * .37 + k * 20.))); }
  if (a == A_TYPE || a == A_PLAY_GUITAR) { float u = turnTo(t, a == A_TYPE ? .7 : 1.4, a == A_TYPE ? k + e : k, .2); o = a == A_TYPE ? vec3(u, 0., sin(t * 17. + e * 2.)) : vec3(right ? sin(t * 8.4) : u); }
  if (a == A_JUMP) o.x = mix(-.5, 2.2, smoothstep(.42, .7, c)) * smoothstep(.1, .4, c) * (1. - smoothstep(.85, 1., c));
  // what they have with them comes before what they do
  if (a == A_PUSH || g == G_STROLLER || g == G_WALKER) G = g == G_WALKER ? H_WALKER : H_PUSH; if (g == G_WHEELCHAIR) G = H_RIMS; if (left && (g == G_DOG_ON_LEASH || a == A_LEAD_DOG)) G = H_LEASH; if (right && g == G_WHITE_CANE) G = H_CANE;
  if (!seated) { if (right && g == G_SUITCASE) G = m.move > .3 ? H_PULL : H_HANDLE; if (right && g == G_UMBRELLA && m.brolly < 1. && a != A_PHONE) G = H_FURLED; if (left && g == G_SKATEBOARD) G = H_BOARD; if (left && g == G_SHOULDER_BAG && k > .45 && a != A_PHONE && run < .1) G = H_STRAP; }
  if (G >= 0) { B = G; on = 1.; o = vec3((G == H_LEASH ? sin(w) : cos(w)) * m.move); if (g == G_WHEELCHAIR) { float c = fract(m.v > .05 ? m.phase * 1.1 : 0.), q = c < .5 ? c * 2. : 2. - c * 2.; A = H_WHEELS; on = smoothstep(.05, .3, m.v); o = vec3(0., .3 + .3 * cos(.7 - q * 1.35) + (c < .5 ? 0. : .05), .05 - .3 * sin(q * 1.35 - .7)); } }
  else if (a == A_THROW) { B = H_BACK; on = b.x; if (right) { on = smoothstep(.3, .55, c); if (c > .6) { B = H_THROWN; on = smoothstep(.6, .68, c) * (1. - smoothstep(.76, 1., c)); if (c < .7) A = H_BACK; } } } else if (a == A_STRETCH) { B = c < .51 ? H_UP : H_HOLD; on = c < .51 ? b.x : b.y; }
  if (!seated) { if (g == G_SHOPPING_BAGS && a != A_WAVE) { if (going && right || k > .5) { float z = m.up * sin(o0.x) + m.fo * sin(o0.x + o0.z); o.x = B < 0 ? z : mix(z, -ROW(B + I, 0).z * m.s, on); B = H_BAGS; on = 1.; } else A = H_BAGS0; }
    if (g == G_UMBRELLA) { if (right && m.brolly > 0.) { if (B >= 0 && on >= 1.) A = B; B = H_BROLLY; on = m.brolly; o.x = 0.; } else if (left && a == A_PHONE && m.brolly > .5) { B = H_PHONELEFT; on = 1.; } } }
  if (B < 0) { B = A; o = o0; on = 1.; }
  float in_ = mix(.1, max(.42 - 3.2 * m.belly, .06), run); /* round a belly, not through it */ vec3 joint = vec3(e * m.armX, m.arm - m.chest, 0.);
  for (int i = 0; i < 2; i++) {
    if (i == 0 && on >= 1.) continue; int row = (i == 0 ? A : B) + I; vec3 O = i == 0 ? o0 : o; vec4 T = ROW(row, 0), By = ROW(row, 1), F = ROW(row, 2), N = ROW(row, 3), X = ROW(row, 4), Y = ROW(row, 5), L = ROW(row, 6), M = ROW(row, 7); int from = int(T.w);
    vec3 to = T.xyz + X.xyz * O, by = By.xyz + vec3(M.w * in_, 0., M.z * O.x), fi = F.xyz + Y.xyz * O, pa = N.xyz;
    if (from == 3) { vec4 r = vec4(to.x, to.y + m.side, to.z, to.x + to.z), s = sin(r), c = cos(r); vec3 E = vec3(e * s.y, -c.y * c.x, -c.y * s.x) * m.up, f = normalize(vec3(e * (s.y * c.z - by.x), -c.w, -s.w)), W = E + f * m.fo; if (dot(pa, pa) == 0.) { fi = f; pa = vec3(-e, 0., .3 + by.x); } to = joint + W; by = E - W * .5 + vec3(e * .01, 0., .03); }
    else to = to * mix(vec3(1.), vec3(m.s), vec3(abs(F.w), max(F.ww, 0.))) + vec3(X.w * m.hips, M.x * seat + M.y * m.slope, -Y.w * m.belly * m.s) + (from == 2 ? joint : vec3(0.));
    mat3 D = from == 5 ? axes(Qp) : from == 0 || from == 4 || from == 6 || from == 8 ? mat3(1.) : Mc; to = D * to + (from == 0 ? vec3(0.) : from < 4 ? Jc : from < 6 ? Jp : from < 8 ? Jh : ankle); to = mix(to, Jh + qrot(Qh, L.xyz * m.hs), N.w * O.x); by = D * by; fi = normalize(D * fi); pa = normalize(D * pa); float fist = By.w + L.w * O.z;
    if (i == 1 && on < 1.) { to = mix(h[1].xyz, to, on); by = mix(normalize(h[2].xyz), by, on); fi = normalize(mix(vec3(h[1].w, h[2].w, h[3].w), fi, on)); pa = normalize(mix(h[3].xyz, pa, on)); fist = mix(h[0].w, fist, on); }
    h[0] = vec4(head, fist); h[1] = vec4(to, fi.x); h[2] = vec4(by, fi.y); h[3] = vec4(pa, fi.z);
  }
}
`
/** The bones. Each only says where its joint is and either along what it lies (Y up along it, Z towards its back) or how it is turned; the turn itself is worked out once, at the end of bone(). */
export const SKELETON = /* glsl */`
uniform highp sampler2D uArm;
/** the arm on side i, coming from what it did before */
void reach(ivec2 at, int i, out vec4 h[4]) { at = at / ivec2(BONES / 2, 4) * 4 + ivec2(i, 0); for (int r = 0; r < 4; r++) h[r] = texelFetch(uArm, at + ivec2(0, r), 0); if (m.k < 1.) for (int r = 0; r < 4; r++) h[r] = mix(texelFetch(uArm, at + ivec2(2, r), 0), h[r], m.k); }
/** palm: right, up and back of a hand that points and looks that way */ void palm(vec4 h[4], float e, out vec3 X, out vec3 Y, out vec3 Z) { Y = -normalize(vec3(h[1].w, h[2].w, h[3].w)); X = -e * h[3].xyz; X = normalize(X - Y * dot(X, Y)); Z = cross(X, Y); }
void bone(int b, ivec2 at, int act, int g) {
  bool other = g == G_UMBRELLA && act == A_PHONE && m.brolly > .5; int i = b < 21 ? 0 : b < 30 ? 1 : b == 30 ? (other ? 0 : 1) : g == G_UMBRELLA ? 1 : 0; vec4 h[4]; reach(at, i, h); head = h[0].xyz;
  if (act != A_PHONE && act != A_READ && act != A_LIE) { head.y += turnTo(m_t * .8, 4.5, m.seed, .6) * mix(.32, .16, m.move); head.x += turnTo(m_t, 7., m.seed + .3, .5) * .08; } neck();
  if (b < 6) { turn = b == 1 ? Qp : b == 2 ? Qs : b == 3 ? Qc : b == 4 ? Qn : Qh; J = b == 1 ? Jp : b == 2 ? Js : b == 3 ? Jc : b == 4 ? Jn : Jh; if (b > 3) size = m.hs; return; }
  if (b < 14) { bool l = b < 10; int n = (b - 6) & 3; int o = l ? 0 : 1; vec3 H = LEG(L_HIP + o).xyz, K = LEG(L_KNEE + o).xyz, A = LEG(L_FOOT + o).xyz, r = LEG(L_TURN + o).xyz;
    if (n < 2) { tied = true; J = n == 0 ? H : K; Y = n == 0 ? H - K : K - A; Z = (H + A) * .5 - K; if (n == 0 || dot(Z, Z) < 1e-6) Z = LEG(L_BACK + o).xyz; return; }
    J = A; loc = vec3(r.x, r.y, 0.); if (n == 3) { vec2 s = sin(r.xy), c = cos(r.xy), v = vec2(-.78 * m.ankle * c.x + m.ball * s.x, -.78 * m.ankle * s.x - m.ball * c.x); J += vec3(v.y * s.y, v.x, v.y * c.y); loc.x += r.z; } return; }
  if (b == 28 || b == 29) { J = Jp; loc.x = b == 28 ? rise.x : rise.y; return; } // cloth over both legs
  // shoulder, elbow, wrist
  float e = S(i), c = h[0].w; vec3 X, P, Aw = h[1].xyz, As = Jc + Mc * vec3(e * m.armX, m.arm - m.chest, 0.), d = Aw - As, pole = normalize(h[2].xyz); As += Mc[1] * (smoothstep(-.15, .45, d.y) * .05 * m.s) + (d + Mc[1] * (m.up + m.fo)) * .035; vec3 Ae = bend(As, Aw, m.up, m.fo, pole); palm(h, e, X, Y, Z); P = Aw - X * (e * .028 * m.s) - Y * (.44 * m.hand); tied = true; J = Aw;
  if (b < 30) { int l = (b - 14) % 7; if (l < 2) { J = l == 0 ? As : Ae; Y = l == 0 ? As - Ae : Ae - Aw; Z = normalize(Ae - (As + Aw) * .5 + 1e-5) + pole * .2; } else if (l == 2) Y = Ae - Aw; /* skin twists all the way from the elbow, not at the wrist */
    else if (l == 4 || l == 5) { float a = -e * c * 1.25; off.y = -.49 * m.hand; loc.z = a; if (l == 5) { off += vec3(sin(a), -cos(a), 0.) * .24 * m.hand; loc.z = a - e * c * 1.45; } } else if (l == 6) { off = vec3(-e * .04, -.14, -.13) * m.hand; loc = vec3(0., e * (.15 + .5 * c), -e * (.1 + .35 * c)); } return; }
  // what they carry
  size = act == A_THROW && fract(m_t / 3.2 + m.luck) > .66 ? 0. : 1.; J = P; vec3 up = vec3(0., 1., 0.), back = vec3(0., 0., 1.); bool first = b == 30;
  if (g == G_STROLLER || g == G_WALKER || g == G_WHEELCHAIR) { tied = false; float z = g == G_STROLLER ? .78 : g == G_WALKER ? .28 : 0.; J = vec3(0., m.slope * z, -z); loc.x = atan(m.slope); }
  else if (g == G_COFFEE || act == A_DRINK) { Z = Y; Y = up - Y * Y.y; }
  else if (g == G_SHOPPING_BAGS) { tied = false; loc = vec3(m.v > .2 ? .1 * cos(2. * PI * fract(m.phase) + (first ? .7 : PI + .7)) : 0., first ? .1 : -.1, 0.); }
  else if (g == G_UMBRELLA && !first) { size = m.s * m.brolly; float yaw = GOT(L_ROOT).w; vec2 wd = vec2(cos(yaw) * uWind.x - sin(yaw) * uWind.y, sin(yaw) * uWind.x + cos(yaw) * uWind.y); vec3 s = sway(m_t * vec3(.9, 0., .7), m.seed + vec3(0., 0., .4)); Y = normalize(Jh + vec3(.06, .3, -.05) * m.s - J) + vec3(-wd.x, 0., -wd.y) * .016 + vec3(s.x, 0., s.z) * .02; Z = back; } // up: over the head, a little against the wind
  else if (other) { vec3 y = Y; Y = -Z; Z = -y; } else if (g == G_UMBRELLA) { tied = false; size = 1. - m.brolly; loc.x = -.12 + (m.v > .2 ? .1 * cos(2. * PI * m.phase + .5) : 0.); }
  else if (g == G_SUITCASE) { Y = vec3(m.v > .15 ? -.03 : 0., P.y - .05, m.v > .15 ? -.6 : 0.); Z = back; } else if (g == G_WHITE_CANE) { bool on = m.v > .15; Y = P - vec3(on ? .42 * sin(2. * PI * m.phase) : .12, .012, on ? -1.2 : -.55); Z = vec3(0., .4, 1.); } else if (g == G_SKATEBOARD && !first) { tied = false; turn = Qp; }
  else if (act == A_WORK || act == A_CARRY || act == A_READ) { // in both hands
    vec4 h2[4]; reach(at, 1 - i, h2); vec3 X2, Y2, Z2; palm(h2, -e, X2, Y2, Z2); vec3 P2 = h2[1].xyz + X2 * (e * .028 * m.s) - Y2 * (.44 * m.hand), l = first ? P2 : P, r = first ? P : P2; J = act == A_WORK ? l : (l + r) * .5;
    if (act == A_WORK) { Y = r - l; Z = back; } else if (act == A_CARRY) { tied = false; turn = Qc; } else { Z = normalize(Jh - J); Y = cross(Z, r - l); } }
}
/** the turn that lays Y up along the bone and Z towards its back */
vec4 along(vec3 Y, vec3 Z) {
  Y = normalize(Y); vec3 X = normalize(cross(Y, Z)); Z = cross(X, Y); float t = X.x + Y.y + Z.z; vec4 q;
  if (t > 0.) q = vec4(Y.z - Z.y, Z.x - X.z, X.y - Y.x, t + 1.); else if (X.x > Y.y && X.x > Z.z) q = vec4(1. + X.x - Y.y - Z.z, X.y + Y.x, Z.x + X.z, Y.z - Z.y);
  else if (Y.y > Z.z) q = vec4(X.y + Y.x, 1. - X.x + Y.y - Z.z, Y.z + Z.y, Z.x - X.z); else q = vec4(Z.x + X.z, Y.z + Z.y, 1. - X.x - Y.y + Z.z, X.y - Y.x); return normalize(q);
}
`
