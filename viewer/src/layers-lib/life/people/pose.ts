import { ACT, GEAR } from './kinds'
import { BONES, BUILDS } from './frame'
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
const FRAME = `const vec4 BUILD[${BUILDS.length * 5}] = vec4[](${BUILDS.map(b => [[b.hipX, b.hip, b.knee, b.ankle], [b.ball, b.waist, b.chest, b.neck], [b.head, b.headZ, b.armX, b.arm], [b.upper, b.fore, b.hand, b.tall], [b.trunk[3][1], b.trunk[3][2], b.trunk[1][1], b.limb]].map(v => `vec4(${v.map(n)})`)).join(',')});`
export const POSES = DEFINES + QUAT + STRIDE + FRAME + /* glsl */`
#define PI 3.14159265
vec4 about(vec3 axis, float a) { return vec4(axis * sin(a * .5), cos(a * .5)); }
vec4 rx(float a) { return about(vec3(1, 0, 0), a); } vec4 ry(float a) { return about(vec3(0, 1, 0), a); } vec4 rz(float a) { return about(vec3(0, 0, 1), a); }
/** nod (+ = looks up), turn (+ = left), tilt (+ = right side up) */ vec4 euler(vec3 r) { return qmul(ry(r.y), qmul(rx(r.x), rz(r.z))); }
vec4 frame(vec3 X, vec3 Y, vec3 Z) { // turn that takes the axes to these
  float t = X.x + Y.y + Z.z; vec4 q;
  if (t > 0.) q = vec4(Y.z - Z.y, Z.x - X.z, X.y - Y.x, t + 1.); else if (X.x > Y.y && X.x > Z.z) q = vec4(1. + X.x - Y.y - Z.z, X.y + Y.x, Z.x + X.z, Y.z - Z.y);
  else if (Y.y > Z.z) q = vec4(X.y + Y.x, 1. - X.x + Y.y - Z.z, Y.z + Z.y, Z.x - X.z); else q = vec4(Z.x + X.z, Y.z + Z.y, 1. - X.x - Y.y + Z.z, X.y - Y.x);
  return normalize(q);
}
/** Y = up along a hanging bone, Z = towards its back */ vec4 hang(vec3 Y, vec3 Z) { Y = normalize(Y); vec3 X = normalize(cross(Y, Z)); return frame(X, Y, cross(X, Y)); }
/** Middle joint of a limb a + b long from A to B (B is brought within reach), bending towards \`pole\`. */
vec3 bend(vec3 A, inout vec3 B, float a, float b, vec3 pole) {
  vec3 d = B - A; float l = length(d), m = (a + b) * .9995; if (l > m) { d *= m / l; l = m; } float lo = abs(a - b) + .02; if (l < lo) { d *= lo / max(l, 1e-4); l = lo; } B = A + d; d /= l;
  float x = (a * a - b * b + l * l) / (2. * l), h = sqrt(max(a * a - x * x, 0.)); return A + d * x + normalize(pole - d * dot(pole, d)) * h;
}
float hash(float x) { return fract(sin(x * 12.9898) * 43758.5453); }
/** slow, uneven to and fro, -1..1 */ float sway(float t, float k) { return sin(t + k * 6.) * .6 + sin(t * .61 + k * 17.) * .4; }
/** holds still, then goes to a new value (-1..1) every \`gap\` s */ float turnTo(float t, float gap, float k, float quick) { t = t / gap + k * 31.; float i = floor(t), f = fract(t); return mix(hash(i + k * 7.), hash(i + 1. + k * 7.), smoothstep(1. - quick / gap, 1., f)) * 2. - 1.; }
struct Pose { vec3 hip, hipR, spine, head, foot[2], footR[2]; float knee[2]; vec3 hand[2], pole[2], f[2], n[2]; float curl[2]; };
struct Man { float hipX, hip, knee, ankle, ball, waist, chest, neck, head, headZ, armX, arm, up, fo, hand, s, hs, belly, wide, side, seed, t, v, phase, slope, seat, limb, yaw, /** 0 furled .. 1 up */ brolly; /** half the width of the hips */ float hips; bool coat, skirt; /** turning on the spot, + = to the left */ float spin; int gear, act; } m;
Pose p; vec4 Qp, Qs, Qc, Qn, Qh; vec3 Jp, Js, Jc, Jn, Jh;
#define S(i) (i == 0 ? -1. : 1.)
#define FLAT 0
// ---- legs, hips and back
void stand(float shift) {
  float k = m.seed * 40., go = smoothstep(-.35, .35, sin(m.t * .21 + k) + .35 * sin(m.t * .13 + k * 3.)) * 2. - 1.; go *= shift; // weight on one leg, then on the other
  p.hip = vec3(go * .032 * m.s, m.hip - .008 * m.s - .012 * abs(go) * m.s, .0); p.hipR = vec3(0, go * -.05, go * .055); p.spine = vec3(0, go * .04, -go * .075);
  for (int i = 0; i < 2; i++) { float e = S(i), free = max(-go * e, 0.); p.foot[i] = vec3(e * (.088 + .03 * hash(k + 2.) + .02 * free) * m.s + 0., m.ankle, -e * (hash(k) - .5) * .07 * m.s - free * .05 * m.s); p.footR[i] = vec3(0, -e * (.1 + .16 * hash(k + 5.) + .1 * free), 0); p.knee[i] = .12;
    if (m.spin != 0.) { float c = fract(m.phase + .5 * float(i)), u = max(c * 2. - 1., 0.), w = (c < .5 ? .39 - 1.57 * c : .785 * smoothstep(0., 1., u) - .39) * m.spin; p.foot[i] = qrot(ry(w), p.foot[i]) + vec3(0, .05 * sin(PI * u) * abs(m.spin) * m.s, 0); p.footR[i] += vec3(-.25 * sin(PI * u) * abs(m.spin), w, 0); } } // small steps: a foot stays where it is put while the body turns over it
  vec4 q = euler(p.hipR); float full = m.hip - m.ankle, low = 9.; for (int i = 0; i < 2; i++) { vec3 h = qrot(q, vec3(S(i) * m.hipX, 0, 0)), d = p.foot[i] - h - vec3(p.hip.x, 0, p.hip.z); low = min(low, d.y + sqrt(max(full * full * .9965 - d.x * d.x - d.z * d.z, .01))); } p.hip.y = low; // the leg that carries is straight
}
void gait() {
  float v = m.v, run = smoothstep(1.9, 2.35, v), leg = m.hip, L = stride(v, leg), d = mix(mix(.665, .605, smoothstep(.5, 1.5, v)), .36, run), A = L * d * .5, bias = mix(.25, .12, run) * A, up = m.hip + .03 * m.s, c0 = fract(m.phase), w = 2. * PI * c0, go = smoothstep(.15, 1.1, v), full = m.knee - m.ankle + m.hip - m.knee, low[2];
  p.hipR = vec3(-.02 - .05 * run, -(.075 + .03 * run) * cos(w) * go, -.05 * cos(w - 1.45) * go); vec4 q = euler(p.hipR);
  for (int i = 0; i < 2; i++) {
    float e = S(i), c = fract(c0 + (i == 0 ? 0. : .5)), z, lift = 0., pitch, toe = 0., reach = 9.;
    float strike = mix(.36, .06, run) * go, push = mix(1.12, 1.15, run) * mix(.75, 1., go);
    if (c < d) { float s = c / d; z = c * L - A; pitch = strike * (1. - smoothstep(0., .15, s)) - push * pow(smoothstep(mix(.5, .38, run), 1.02, s), 1.35); toe = max(-pitch, 0.); reach = smoothstep(.72, .95, s) * .12; }
    else {
      float u = (c - d) / (1. - d), g = L * (1. - d), u2 = u * u, u3 = u2 * u; z = A * (2. * u3 - 3. * u2 + 1.) + g * (u3 - 2. * u2 + u) - A * (3. * u2 - 2. * u3) + g * (u3 - u2);
      lift = mix(.028 * m.s * sin(PI * u), leg * (.3 * sin(PI * pow(u, .75)) * (1. - .55 * u)), run) + max(m.slope, 0.) * .25 * sin(PI * u) * leg; pitch = mix(-push * .985, strike, smoothstep(0., mix(.78, .9, run), u)); toe = push * (1. - smoothstep(0., .35, u)); reach = (1. - smoothstep(.72, 1., u)) * .14;
    }
    z += bias; vec2 at = pitch < 0. ? vec2(-m.ankle, -m.ball) : vec2(-m.ankle, .05 * m.s), k = vec2(cos(pitch), sin(pitch)); // about the ball when the heel is up, about the heel when the toes are
    vec2 off = at - vec2(at.x * k.x - at.y * k.y, at.x * k.y + at.y * k.x);
    vec3 F = vec3(e * mix(.052, .034, run) * m.s, m.ankle + lift + off.x - m.slope * z, z + off.y); p.foot[i] = F; p.footR[i] = vec3(pitch + (c < d ? atan(m.slope) * (1. - smoothstep(.1, .5, -pitch)) : 0.), -e * .09, toe); p.knee[i] = .02;
    vec3 h = qrot(q, vec3(e * m.hipX, 0, 0)); float lm = full * (.9978 - (c < d ? .0085 * smoothstep(0., .14, c / d) * (1. - smoothstep(.2, .48, c / d)) : 0.)), dx = F.x - h.x, dz = F.z - h.z; low[i] = F.y - h.y + sqrt(max(lm * lm - dx * dx - dz * dz, .01)) + reach * m.s;
  }
  float kk = .012, soft = -kk * log(exp(-(low[0] - up) / kk) + exp(-(low[1] - up) / kk) + .02) + up, bob = m.hip * .945 - .033 * m.s * cos(2. * (w - PI * d)); // walking: over the straight leg; running: lowest in the middle of each step
  p.hip = vec3(-.02 * cos(w - 1.75) * go * (1. - run * .6) * m.s, mix(soft, bob, run), 0);
  p.spine = vec3(-(.03 + .02 * v) * mix(1., 1.25, run) - max(m.slope, 0.) * .35, (.17 + .08 * run) * cos(w - .1) * go, .035 * cos(w - 1.45) * go);
}
void sit(float seat, bool lean) {
  float k = hash(m.seed * 91.), f = seat; float hy = f + .088 * m.s * mix(1., 1.15, m.wide); p.hip = vec3(0, hy, 0); p.hipR = vec3(lean ? -.12 : .16, 0, 0); p.spine = vec3(lean ? -.42 : -.1 - .05 * sway(m.t * .2, k), .05 * sway(m.t * .17, k), 0);
  float thigh = m.hip - m.knee, shin = m.knee, y = max(hy + .02 - shin - .03, 0.); // short legs dangle
  for (int i = 0; i < 2; i++) { float e = S(i); p.foot[i] = vec3(e * (.085 + .05 * hash(k * 9.)) * m.s, m.ankle + y, -(thigh * .93 + (hash(k * 5. + e) - .35) * .16 * m.s)); p.footR[i] = vec3(y > .02 ? -.3 : 0., -e * .15, 0); p.knee[i] = .1 + .12 * hash(k * 3.); if (m.skirt) { p.foot[i].x = e * .05 * m.s; p.knee[i] = -.03; p.footR[i].y = 0.; } } // knees together in a skirt
  if (!lean && y < .02) { if (k < .22) { p.foot[1] = p.foot[0] + vec3(.045, .01, -.03) * m.s; p.foot[0].x += .02; p.footR[1].x = .1; } // ankles crossed
    else if (k > .72 && !m.skirt) { p.foot[1] = vec3(-.06 * m.s, hy + .02 * m.s - shin * .62, -thigh - shin * .5); p.footR[1] = vec3(-.35 + .1 * sin(m.t * 1.7), .1, 0); p.knee[1] = -.12; p.foot[0].z = -thigh * .92; p.hipR.z = .03; } } // one leg over the other
}
void lower(int a, bool seated) {
  float k = hash(m.seed * 57.), t = m.t; p.head = vec3(0);
  if (seated) { sit(m.seat, a == A_SIT_FORWARD || a == A_TYPE && k > .7); if (a == A_SWING) for (int i = 0; i < 2; i++) { p.foot[i].z += .22 * sin(t * 2.4) * m.s; p.foot[i].y += .06; } return; }
  stand(1.);
  if (a == A_SIT_ON_GROUND) {
    if (m.skirt) k = .6;    p.hip = vec3(0, .105 * m.s * mix(1., 1.2, m.wide), 0); p.hipR = vec3(.12, 0, 0); p.spine = vec3(-.3, .05 * sway(t * .2, k), 0); float th = m.hip - m.knee;
    if (k < .42) for (int i = 0; i < 2; i++) { float e = S(i); p.foot[i] = vec3(-e * .16, .075 + (i == 0 ? .0 : .035), -.3 - (i == 0 ? .0 : .07)) * m.s; p.footR[i] = vec3(-.5, -e * 1.3, 0); p.knee[i] = 1.12; } // cross-legged
    else if (k < .72) { p.hipR.x = .42; p.spine = vec3(-.18, 0, 0); for (int i = 0; i < 2; i++) { float e = S(i); p.foot[i] = vec3(e * .1 * m.s, m.ankle * .75, -(m.hip - m.ankle) * (i == 0 ? .97 : .72)); p.footR[i] = vec3(i == 0 ? 1.1 : .1, -e * .25, 0); p.knee[i] = .1; } } // legs out, leaning on the hands
    else for (int i = 0; i < 2; i++) { float e = S(i); p.foot[i] = vec3(e * .1 * m.s, m.ankle, -th * 1.02); p.footR[i] = vec3(0, -e * .1, 0); p.knee[i] = .1; } // knees up
  } else if (a == A_LIE) {
    p.hip = vec3(0, .115 * m.s * mix(1., 1.2, m.wide), 0); p.hipR = vec3(1.5, 0, 0); p.spine = vec3(0); p.head = vec3(-.25, k > .5 ? .5 : -.3, 0);
    for (int i = 0; i < 2; i++) { float e = S(i); bool up = k > .4 && i == 0; p.foot[i] = vec3(e * .12 * m.s, up ? m.ankle : m.ankle * .8, -(m.hip - m.ankle) * (up ? .62 : .985)); p.footR[i] = vec3(up ? 0. : 1.15, -e * .35, 0); p.knee[i] = .1; }
  } else if (a == A_LEAN) {
    bool foot = k > .55; p.hip = vec3(.0, m.hip - .035 * m.s, .11); p.hipR = vec3(.1, 0, 0); p.spine = vec3(.02, 0, 0); for (int i = 0; i < 2; i++) { p.foot[i].z = -.09 * m.s; p.foot[i].x = S(i) * .1 * m.s; } if (foot) { p.foot[0] = vec3(-.09 * m.s, m.knee * .72, .2); p.footR[0] = vec3(-.75, .05, 0); p.knee[0] = .15; } else { p.foot[1] = vec3(-.02 * m.s, m.ankle, -.2 * m.s); p.footR[1] = vec3(0, .1, 0); }
  } else if (a == A_CROUCH) { p.hip = vec3(0, m.knee * .72, .1 * m.s); p.hipR = vec3(-.35, 0, 0); p.spine = vec3(-.5, 0, 0); p.head = vec3(.35, .2 * sway(t * .3, k), 0); for (int i = 0; i < 2; i++) { float e = S(i); p.foot[i] = vec3(e * .12 * m.s, m.ankle + (i == 0 ? .05 : .02) * m.s, (i == 0 ? .02 : -.1) * m.s); p.footR[i] = vec3(i == 0 ? -.45 : -.2, -e * .25, i == 0 ? .45 : .2); p.knee[i] = .35; } }
  else if (a == A_BEND || a == A_WORK) {
    float g = a == A_BEND ? .95 + .06 * sin(t * .9) : .36 + .1 * sin(t * 1.9); p.hipR = vec3(-g * .55, a == A_WORK ? .12 * sin(t * 1.9) : 0., 0); p.spine = vec3(-g * .7, a == A_WORK ? .18 * sin(t * 1.9 - .3) : 0., 0); p.head = vec3(g * .25, 0, 0); p.hip += vec3(0, -.05 * g, .13 * g) * m.s;
    p.foot[0] += vec3(-.03, 0, -.14) * m.s; p.foot[1] += vec3(.05, 0, .1) * m.s; if (a == A_BEND) { p.foot[0].z += .1 * m.s; p.hip.y -= .04 * m.s; }
  } else if (a == A_KICK) { float c = fract(t / 2.8 + k), b = smoothstep(.3, .5, c) * (1. - smoothstep(.5, .6, c)), f = smoothstep(.52, .62, c) * (1. - smoothstep(.68, .95, c)); p.foot[1] += vec3(0, .22 * b + .28 * f, .42 * b - .55 * f) * m.s; p.footR[1].x = -.8 * b - .3 * f; p.spine.y += .25 * f - .2 * b; p.hipR.x -= .08 * b; p.hip.y -= .03 * (b + f) * m.s; }
  else if (a == A_THROW) { float c = fract(t / 3.2 + k), b = smoothstep(.3, .55, c) * (1. - smoothstep(.58, .68, c)), f = smoothstep(.6, .7, c) * (1. - smoothstep(.78, 1., c)); p.spine = vec3(.12 * b - .22 * f, -.55 * b + .45 * f, 0); p.foot[0] += vec3(0, .1 * b * f, -.22) * m.s; p.foot[1].z += .16 * m.s; p.hip.z += (.05 * b - .1 * f) * m.s; p.hip.y -= .04 * m.s; p.head.y = .3 * b - .2 * f; }
  else if (a == A_STRETCH) { float c = fract(t / 16. + k), r = smoothstep(.0, .06, c) * (1. - smoothstep(.42, .5, c)), q = smoothstep(.52, .6, c) * (1. - smoothstep(.92, 1., c)); p.spine.z += r * .38 * sin(c * 25.); p.foot[0].x -= .1 * r * m.s; p.foot[1].x += .1 * r * m.s; p.foot[1] = mix(p.foot[1], vec3(.1 * m.s, m.knee * .95, .28 * m.s), q); p.footR[1].x = mix(p.footR[1].x, -1.9, q); p.hip.x -= .05 * q * m.s; }
  else if (a == A_DANCE) { float b = t * 5.6; p.hip.y -= (.03 + .025 * cos(b * 2.)) * m.s; p.hip.x = .05 * sin(b) * m.s; p.hipR = vec3(0, .15 * sin(b), .1 * sin(b)); p.spine = vec3(-.06, -.25 * sin(b), -.14 * sin(b)); p.head = vec3(.06 * cos(b * 2.), .1 * sin(b * .5), .05 * sin(b)); for (int i = 0; i < 2; i++) { float u = max(sin(b) * -S(i), 0.); p.foot[i].y += .05 * u * m.s; p.footR[i].x = -.3 * u; } }
  else if (a == A_JUMP) { float c = fract(t / 1.5 + k), y = c < .55 ? 0. : 4. * (c - .55) * (1. - c) / .2025, q = smoothstep(.2, .45, c) * (1. - smoothstep(.45, .58, c)); p.hip.y += (.28 * y - .16 * q) * m.s; p.spine.x = -.35 * q; for (int i = 0; i < 2; i++) { p.foot[i].y += .28 * y * m.s; p.footR[i].x = -.7 * smoothstep(0., .4, y); } }
  else if (a == A_HOLD_RAIL) { p.hipR.x = -.08; p.spine.x = -.1; }
  else if (a == A_CARRY) p.spine.x = .06;
  else if (a == A_PLAY_GUITAR) { p.spine.x = -.08; p.hip.y -= .008 * (1. + sin(t * 4.2)); }
}
// ---- arms: in the chest's own directions, from the shoulders
vec3 shoulder(int i) { return Jc + qrot(Qc, vec3(S(i) * m.armX, m.arm - m.chest, 0)); }
/** x, y, z from the middle of the chest, in metres of a man 1.76 tall */ vec3 C(float x, float y, float z) { return Jc + qrot(Qc, vec3(x, y, z - m.belly * .5) * m.s); }
void put(int i, vec3 at, vec3 pole, vec3 f, vec3 n, float curl) { p.hand[i] = at; p.pole[i] = pole; p.f[i] = normalize(f); p.n[i] = normalize(n); p.curl[i] = curl; }
void swing(int i, float flex, float out_, float elbow, float in_, float curl) {
  float e = S(i), a = flex + elbow; out_ += m.side; vec3 u = vec3(e * sin(out_), -cos(out_) * cos(flex), -cos(out_) * sin(flex)), f = normalize(vec3(e * (sin(out_) * cos(elbow) - in_), -cos(a), -sin(a))), E = u * m.up, W = E + f * m.fo;
  put(i, shoulder(i) + qrot(Qc, W), qrot(Qc, E - W * .5 + vec3(e * .01, 0, .03)), qrot(Qc, f), qrot(Qc, vec3(-e, 0, .3 + in_)), curl);
}
void pocket(int i) { float e = S(i); if (m.coat) { put(i, Jp + qrot(Qp, vec3(e * (m.hips - .045 * m.s), .115 * m.s, -.066 * m.s - .75 * m.belly)), qrot(Qc, vec3(e, 0, .8)), qrot(Qp, vec3(-e * .75, -.62, -.12)), qrot(Qp, vec3(0, -.15, 1)), .3); return; } put(i, Jp + qrot(Qp, vec3(e * (m.hips - .045 * m.s), .02 * m.s, -.018 * m.s)), qrot(Qc, vec3(e * .8, 0, 1)), qrot(Qp, vec3(-e * .1, -1, -.12)), qrot(Qp, vec3(-e, 0, .15)), .25); }
void crossed() { put(0, C(.075, -.055, -.205), vec3(-1, -.7, -.1), qrot(Qc, vec3(1, .22, -.05)), qrot(Qc, vec3(0, -.2, 1)), .35); put(1, C(-.055, -.01, -.235), vec3(1, -.75, -.1), qrot(Qc, vec3(-1, -.02, .25)), qrot(Qc, vec3(0, 0, 1)), .5); }
void clasped(float y) { put(0, C(-.035, y, -.2 - .5 * m.belly), vec3(-1, -.2, .6), qrot(Qc, vec3(.75, -.55, -.2)), qrot(Qc, vec3(.2, .1, 1)), .55); put(1, C(.035, y + .008, -.215 - .5 * m.belly), vec3(1, -.2, .6), qrot(Qc, vec3(-.75, -.55, -.2)), qrot(Qc, vec3(-.2, .1, 1)), .55); }
void lap() { for (int i = 0; i < 2; i++) { float e = S(i); vec3 th = p.foot[i]; put(i, Jp + vec3(e * .105 * m.s, .122 * m.s, -.27 * m.s), vec3(e * .8, 0, .8), vec3(-e * .35, -.22, -1), vec3(-e * .1, -1, .1), .3); } }
void upper(int a, bool seated, float move) {
  float k = hash(m.seed * 23.), t = m.t, w = 2. * PI * fract(m.phase), run = smoothstep(1.9, 2.35, m.v) * move, amp = move * mix(.28 * smoothstep(.2, 1.5, m.v) + .05, .62, run) * mix(.8, 1.2, k); int g = m.gear;
  // hanging, or swinging against the legs
  if (seated) { if (k < .55) lap(); else clasped(-.155); }
  else for (int i = 0; i < 2; i++) { float s = -S(i) * -cos(w - .12) * amp; swing(i, .03 + s - .06 * move + .1 * run, .115 + .02 * move, mix(.2 + .12 * k + move * (.14 + .55 * max(s, 0.)), 1.62 + .5 * s, run), mix(.1, max(.42 - 3.2 * m.belly, .06), run) /* round a belly, not through it */, mix(.42, .75, run)); }
  p.head += vec3(-.03, 0, 0) - vec3(p.spine.x * .7, p.spine.y * .85 + p.hipR.y, p.spine.z * .6); // looks ahead whatever the back does
  if (!seated && move < .5 && (a == A_STAND || a == A_WALK || a == A_LISTEN || a == A_LEAN || a == A_SMOKE_BREAK)) { float q = a == A_LISTEN ? fract(k * 3.7) * .7 + .3 : fract(k * 5.3); bool L = g == G_DOG_ON_LEASH || g == G_SKATEBOARD || g == G_SHOPPING_BAGS, R = g == G_COFFEE || g == G_UMBRELLA || g == G_SUITCASE || g == G_WHITE_CANE || g == G_PHONE_IN_HAND || g == G_SHOPPING_BAGS; if (L || R) { if (q > .5 && !(L && R)) pocket(L ? 1 : 0); } else if (q < .3) { } else if (q < .5) { pocket(0); if (q < .42) pocket(1); } else if (q < .72) clasped(-.33); else crossed(); }
  if (a == A_SWING) for (int i = 0; i < 2; i++) { float e = S(i); put(i, C(e * .25, .13, -.13), vec3(e, -1, .3), qrot(Qc, vec3(0, 1, -.25)), qrot(Qc, vec3(-e, 0, -.2)), .85); } // on the chains
  if (a == A_SIT_FORWARD) for (int i = 0; i < 2; i++) { float e = S(i); put(i, vec3(e * .03, m.seat + .1 * m.s, -.46 * m.s), vec3(e, -.8, .3), vec3(-e * .55, -.45, -.7), vec3(-e, .1, .3), .5); }
  if (a == A_SIT_ON_GROUND) { if (k > .42 && k < .72) {} float q = m.skirt ? .6 : hash(m.seed * 57.); if (q < .42) for (int i = 0; i < 2; i++) { float e = S(i); put(i, vec3(e * .23, .2, -.24) * m.s, vec3(e, -.1, .6), vec3(-e * .5, -.35, -.8), vec3(0, -1, 0), .3); } else if (q < .72) for (int i = 0; i < 2; i++) { float e = S(i); put(i, vec3(e * .26, .07, .3) * m.s, vec3(e * .5, 0, 1), vec3(e * .3, -.25, 1), vec3(0, -1, 0), .1); } else { float z = -(m.hip - m.knee) * .8; put(0, vec3(-.03, m.knee * .66, z - .12 * m.s), vec3(-1, -.4, 0), vec3(.9, -.2, -.2), vec3(0, 0, 1), .4); put(1, vec3(.03, m.knee * .7, z - .14 * m.s), vec3(1, -.4, 0), vec3(-.9, -.2, -.2), vec3(0, 0, 1), .4); } }
  if (a == A_LIE) { put(0, Jh + vec3(-.05 * m.s, -.03, .13 * m.s), vec3(-1, .15, .4), vec3(.8, -.1, .1), vec3(0, 1, 0), .2); if (k > .5) put(1, Jh + vec3(.05 * m.s, -.03, .13 * m.s), vec3(1, .15, .4), vec3(-.8, -.1, .1), vec3(0, 1, 0), .2); else put(1, Jp + vec3(.03, .13 + .3 * m.belly, .16 * m.s), vec3(1, .2, 0), vec3(-1, 0, .1), vec3(0, -1, 0), .15); }
  if (a == A_CROUCH) for (int i = 0; i < 2; i++) { float e = S(i); put(i, vec3(e * .1, .34, -.42) * m.s, vec3(e, 0, .4), vec3(0, -.6, -1), vec3(-e, -.3, 0), .35); }
  if (a == A_BEND) for (int i = 0; i < 2; i++) { float e = S(i); put(i, vec3(e * .09, .22 + .05 * sin(t * 1.3 + e), -.36) * m.s, vec3(e * .6, .4, 1), vec3(0, -1, -.3), vec3(-e, 0, 0), .4); }
  if (a == A_PHONE || g == G_PHONE_IN_HAND && a != A_WAVE && !seated && move < .5 && a != A_TALK) { put(1, C(.055, -.02 + .004 * sin(t * 2.), -.275), vec3(1, -1.2, .4), qrot(Qc, vec3(-.62, .62, -.42)), qrot(Qc, vec3(-.25, .42, .86)), .45); if (k > .55) put(0, C(-.035, -.045, -.265), vec3(-1, -1.2, .4), qrot(Qc, vec3(.62, .62, -.42)), qrot(Qc, vec3(.35, .4, .86)), .5); p.head.x -= .42 * mix(1., .75, move); }
  if (a == A_TALK) {
    float on = smoothstep(-.2, .5, sin(t * .55 + k * 9.) + .6 * sin(t * .23 + k * 4.)), q = smoothstep(0., .6, sin(t * .37 + k * 20.)); vec3 j = vec3(sway(t * 2.3, k), sway(t * 3.1, k + .3), sway(t * 1.9, k + .6)); vec3 h = p.hand[1], f = p.f[1], nn = p.n[1], o = p.pole[1], h0 = p.hand[0], f0 = p.f[0], n0 = p.n[0], o0 = p.pole[0]; float cu = p.curl[1], c0 = p.curl[0];
    put(1, C(.155 + .05 * j.x, -.1 + .06 * j.y, -.27 + .05 * j.z), vec3(.8, -1, .7), qrot(Qc, vec3(-.35 + .3 * j.x, .35 + .3 * j.y, -1)), qrot(Qc, vec3(-.8, .5 + .4 * j.z, .1)), .28); p.hand[1] = mix(h, p.hand[1], on); p.f[1] = normalize(mix(f, p.f[1], on)); p.n[1] = normalize(mix(nn, p.n[1], on)); p.pole[1] = mix(normalize(o), p.pole[1], on); p.curl[1] = mix(cu, .28, on);
    put(0, C(-.15 + .05 * j.y, -.12 + .05 * j.z, -.26 + .04 * j.x), vec3(-.8, -1, .7), qrot(Qc, vec3(.35 - .3 * j.y, .3 + .3 * j.x, -1)), qrot(Qc, vec3(.8, .55 + .3 * j.y, .1)), .28); q *= on; p.hand[0] = mix(h0, p.hand[0], q); p.f[0] = normalize(mix(f0, p.f[0], q)); p.n[0] = normalize(mix(n0, p.n[0], q)); p.pole[0] = mix(normalize(o0), p.pole[0], q); p.curl[0] = mix(c0, .28, q);
    p.head += vec3(.05 * sway(t * 1.7, k), .1 * sway(t * .6, k), .05 * sway(t * .9, k + .5));
  }
  if (a == A_LISTEN) p.head += vec3(-.07 * smoothstep(.55, 1., sin(t * .9 + k * 9.)) * (.5 + .5 * sin(t * 7.)), .06 * sway(t * .4, k), .05 * sway(t * .3, k));
  if (a == A_WAVE) { float q = sin(t * 11.); put(1, shoulder(1) + qrot(Qc, vec3(.15 + .05 * q, .3, -.16) * m.s), vec3(1, -.6, .3), qrot(Qc, vec3(.22 * q, 1, -.1)), qrot(Qc, vec3(0, .05, -1)), .08); p.head.x += .06; }
  if (a == A_EAT) { float q = smoothstep(.55, .7, fract(t / 5.5 + k)) * (1. - smoothstep(.82, .97, fract(t / 5.5 + k))); put(1, mix(C(.07, -.13, -.27), Jh + qrot(Qh, vec3(.035, -.055, -.175) * m.hs), q), vec3(1, -1, .4), qrot(Qc, mix(vec3(-.7, -.1, -.6), vec3(-.55, .55, .5), q)), qrot(Qc, vec3(-.3, .3, .9)), .5); put(0, C(-.045, -.15, -.27), vec3(-1, -1, .4), qrot(Qc, vec3(.8, .1, -.5)), qrot(Qc, vec3(.1, 1, .3)), .4); p.head.x -= .22 * (1. - q); }
  if (a == A_DRINK || g == G_COFFEE && a != A_TALK && a != A_WAVE) { float c = fract(t / 9. + k), q = a == A_DRINK || move < .5 ? smoothstep(.6, .7, c) * (1. - smoothstep(.8, .92, c)) : 0.; put(1, mix(C(.15, -.135, -.235), Jh + qrot(Qh, vec3(.062, -.075, -.17) * m.hs), q), vec3(1, -1, .7 - .6 * q), qrot(Qc, mix(vec3(-.45, .12, -1), vec3(-.8, .3, -.35), q)), qrot(Qc, vec3(-1, .05, .35)), .52); p.head.x += .12 * q; }
  if (a == A_READ) { for (int i = 0; i < 2; i++) { float e = S(i); put(i, C(e * .115, -.1, -.26), vec3(e, -1, .4), qrot(Qc, vec3(-e * .25, .45, -.8)), qrot(Qc, vec3(-e * .55, .7, .55)), .3); } p.head.x -= .38; }
  if (a == A_PLAY_GUITAR) { float q = sin(t * 8.4); put(1, C(.1, -.19 + .035 * q, -.235), vec3(1, -.2, .5), qrot(Qc, vec3(-.85, -.35 + .15 * q, -.1)), qrot(Qc, vec3(-.1, .1, 1)), .5); put(0, C(-.36, .0 + .03 * turnTo(t, 1.4, k, .2), -.27), vec3(-.6, -1, .3), qrot(Qc, vec3(.35, .75, -.2)), qrot(Qc, vec3(.55, .1, .8)), .72); p.head += vec3(-.18, .3, .06 * sin(t * 2.1)); }
  if (a == A_THROW) { float c = fract(t / 3.2 + hash(m.seed * 57.)), b = smoothstep(.3, .55, c) * (1. - smoothstep(.58, .68, c)), f = smoothstep(.6, .68, c) * (1. - smoothstep(.76, 1., c)); vec3 h = p.hand[1]; h = mix(h, shoulder(1) + qrot(Qc, vec3(.2, .24, .22) * m.s), b); h = mix(h, shoulder(1) + qrot(Qc, vec3(-.12, .02, -.5) * m.s), f); p.hand[1] = h; p.pole[1] = mix(p.pole[1], vec3(1, -.1, .4), max(b, f)); p.f[1] = normalize(mix(p.f[1], qrot(Qc, vec3(0, 1. - f * 1.4, .3 - f)), max(b, f))); p.n[1] = normalize(mix(p.n[1], qrot(Qc, vec3(0, -.3, -1)), max(b, f))); p.curl[1] = .5 - .35 * f; p.hand[0] = mix(p.hand[0], shoulder(0) + qrot(Qc, vec3(.05, -.1, -.45) * m.s), b); }
  if (a == A_STRETCH) { float c = fract(t / 16. + hash(m.seed * 57.)), r = smoothstep(.0, .06, c) * (1. - smoothstep(.42, .5, c)), q = smoothstep(.52, .6, c) * (1. - smoothstep(.92, 1., c)); for (int i = 0; i < 2; i++) { float e = S(i); p.hand[i] = mix(p.hand[i], Jh + qrot(Qc, vec3(e * .03, .42, .02) * m.s), r); p.pole[i] = mix(p.pole[i], qrot(Qc, vec3(e, 0, .2)), r); p.f[i] = normalize(mix(p.f[i], qrot(Qc, vec3(-e * .3, 1, 0)), r)); p.n[i] = normalize(mix(p.n[i], qrot(Qc, vec3(-e, 0, -.3)), r)); } p.hand[1] = mix(p.hand[1], p.foot[1] + vec3(0, .03, .07) * m.s, q); p.pole[1] = mix(p.pole[1], vec3(.6, .3, 1), q); p.hand[0] = mix(p.hand[0], C(-.45, .1, -.2), q); }
  if (a == A_WORK) { float q = sin(t * 1.9); put(0, C(-.02 + .1 * q, -.17, -.36), vec3(-1, -.5, .3), qrot(Qc, vec3(.3, -.6, -.6)), qrot(Qc, vec3(.6, 0, .7)), .85); put(1, C(.16 + .1 * q, .06, -.24), vec3(1, -.5, .3), qrot(Qc, vec3(-.5, -.3, -.7)), qrot(Qc, vec3(-.5, -.6, .3)), .85); p.head.x -= .2; }
  if (a == A_DANCE) for (int i = 0; i < 2; i++) { float e = S(i), b = sin(t * 5.6 + (e > 0. ? 0. : 1.4)); put(i, C(e * (.24 + .05 * b), .0 + .13 * b, -.26), vec3(e, -.7, .5), qrot(Qc, vec3(-e * .4, .9, -.4)), qrot(Qc, vec3(-e, 0, .2)), .55); }
  if (a == A_JUMP) for (int i = 0; i < 2; i++) { float c = fract(t / 1.5 + hash(m.seed * 57.)); swing(i, mix(-.5, 2.2, smoothstep(.42, .7, c)) * smoothstep(.1, .4, c) * (1. - smoothstep(.85, 1., c)), .35, .5, .1, .3); }
  if (a == A_POINT) { put(1, shoulder(1) + qrot(Qc, vec3(.1, .02, -.56) * m.s), vec3(1, -.8, .2), qrot(Qc, vec3(.12, .06, -1)), qrot(Qc, vec3(-.9, -.4, 0)), .16); p.head.y -= .15; }
  if (a == A_HOLD_RAIL) for (int i = 0; i < 2; i++) { float e = S(i); put(i, vec3(e * .24 * m.s, 1.03, -.36), vec3(e, -.6, .5), vec3(-e * .15, -.25, -1), vec3(0, -1, -.2), .7); }
  if (a == A_TYPE) for (int i = 0; i < 2; i++) { float e = S(i); put(i, vec3(e * .1 * m.s + .02 * turnTo(t, .7, k + e, .2), m.seat + .28 * m.s, -.34 * m.s), vec3(e * .9, -.5, .7), vec3(-e * .2, -.08, -1), vec3(0, -1, -.1), .3 + .12 * sin(t * 17. + e * 2.)); if (i == 1) p.head.x -= .16; }
  if (a == A_CARRY) for (int i = 0; i < 2; i++) { float e = S(i); put(i, C(e * .17, -.24, -.26), vec3(e, -.4, 1), qrot(Qc, vec3(-e * .35, .1, -1)), qrot(Qc, vec3(-e * .5, 1, 0)), .25); }
  if (a == A_SMOKE_BREAK) { float c = fract(t / 11. + k), q = smoothstep(.55, .66, c) * (1. - smoothstep(.76, .9, c)); put(1, mix(C(.17, -.08, -.24), Jh + qrot(Qh, vec3(.03, -.06, -.17) * m.hs), q), vec3(1, -1, .2), qrot(Qc, mix(vec3(-.1, .75, -.6), vec3(-.6, .7, .3), q)), qrot(Qc, vec3(-.9, .1, .4)), .35); }
  // what they have with them
  if (a == A_PUSH || g == G_STROLLER || g == G_WALKER) { bool pram = g != G_WALKER; for (int i = 0; i < 2; i++) { float e = S(i); put(i, vec3(e * (pram ? .19 : .235), (pram ? 1.0 : .86) * mix(1., m.s, .4) + m.slope * .4, pram ? -.43 : -.24), vec3(e * .8, -.4, 1), vec3(-e * .1, -.2, -1), vec3(pram ? 0. : -e, -1, 0), .82); } p.head.x -= g == G_WALKER ? .12 : 0.; }
  if (g == G_WHEELCHAIR) for (int i = 0; i < 2; i++) { float e = S(i), c = fract(m.v > .05 ? m.phase * 1.1 : 0.), q = c < .5 ? c * 2. : 2. - c * 2., on = smoothstep(.05, .3, m.v); vec3 r = vec3(e * .315, .3 + .3 * cos(.7 - q * 1.35) + (c < .5 ? 0. : .05), .05 - .3 * sin(q * 1.35 - .7)); put(i, mix(Jp + vec3(e * .12, .1, -.25) * m.s, r, on), vec3(e * .7, 0, 1), mix(vec3(-e * .3, -.2, -1), vec3(0, -.9, -.5), on), mix(vec3(0, -1, 0), vec3(-e, 0, 0), on), .5); }
  if (g == G_DOG_ON_LEASH || a == A_LEAD_DOG) { swing(0, .16 + .05 * sin(w) * move, .12, .95, .05, .85); }
  if (g == G_WHITE_CANE) { float q = move > .3 ? cos(w) : 0.; put(1, C(.1 + .03 * q, -.17, -.27), vec3(1, -.6, .8), qrot(Qc, vec3(-.1 + .2 * q, -.45, -1)), qrot(Qc, vec3(-1, 0, .1)), .7); }
  if (g == G_SUITCASE && !seated) { if (move > .3) swing(1, -.42, .16, .12, 0., .9); else put(1, vec3(.36 * m.s, .98, .02), vec3(1, 0, 1), vec3(0, -.8, -.5), vec3(-.3, -1, 0), .9); }
  if (g == G_SHOPPING_BAGS && !seated && a != A_WAVE) for (int i = 0; i < 2; i++) { p.curl[i] = .92; if (move > .5 && i == 1 || k > .5) swing(i, .02 + .35 * dot(p.hand[i] - shoulder(i), vec3(0, 0, -1)), .13, .1, 0., .92); }
  if (g == G_UMBRELLA && !seated) {
    vec3 h = p.hand[1], f = p.f[1], nn = p.n[1], o = p.pole[1]; if (m.brolly < 1. && a != A_PHONE) { swing(1, .12 + .16 * cos(w) * move, .1, .5, 0., .85); h = p.hand[1]; f = p.f[1]; nn = p.n[1]; o = p.pole[1]; }
    if (m.brolly > 0.) { put(1, C(.16, -.085 + .008 * sin(w * 2.) * move, -.2 - .03 * k), vec3(1, -1, .5), qrot(Qc, vec3(-.35, .12, -1)), qrot(Qc, vec3(-1, .05, .35)), .8); p.hand[1] = mix(h, p.hand[1], m.brolly); p.f[1] = normalize(mix(f, p.f[1], m.brolly)); p.n[1] = normalize(mix(nn, p.n[1], m.brolly)); p.pole[1] = mix(normalize(o), p.pole[1], m.brolly);
      if (a == A_PHONE && m.brolly > .5) put(0, C(-.05, -.03, -.275), vec3(-1, -1.2, .4), qrot(Qc, vec3(.62, .62, -.42)), qrot(Qc, vec3(.25, .42, .86)), .45); }
  }
  if (g == G_SKATEBOARD && !seated) { swing(0, -.05, .2, .42, .1, .5); p.f[0] = normalize(qrot(Qc, vec3(.12, -1, -.3))); p.n[0] = qrot(Qc, vec3(1, 0, 0)); }
  if (g == G_SHOULDER_BAG && k > .45 && !seated && a != A_PHONE && run < .1) put(0, C(-.12, .02, -.14), vec3(-1, -1, .3), qrot(Qc, vec3(.25, .95, .15)), qrot(Qc, vec3(.5, 0, .9)), .8);
}
`
export const SKELETON = /* glsl */`
void trunk() {
  Qp = euler(p.hipR); Jp = p.hip; vec3 b = p.spine, h = p.head; Js = Jp + qrot(Qp, vec3(0, m.waist - m.hip, .012 * m.s)); Qs = qmul(Qp, euler(b * .45)); Jc = Js + qrot(Qs, vec3(0, m.chest - m.waist, 0)); Qc = qmul(Qs, euler(b * .55));
  Jn = Jc + qrot(Qc, vec3(0, m.neck - m.chest, .004 * m.s)); Qn = qmul(Qc, euler(h * .4)); Jh = Jn + qrot(Qn, vec3(0, m.head - m.neck, m.headZ - .016 * m.s)); Qh = qmul(Qn, euler(h * .6));
}
Pose blendLow(Pose a, Pose b, float k) { b.hip = mix(a.hip, b.hip, k); b.hipR = mix(a.hipR, b.hipR, k); b.spine = mix(a.spine, b.spine, k); b.head = mix(a.head, b.head, k); for (int i = 0; i < 2; i++) { b.foot[i] = mix(a.foot[i], b.foot[i], k); b.footR[i] = mix(a.footR[i], b.footR[i], k); b.knee[i] = mix(a.knee[i], b.knee[i], k); } return b; }
Pose blendTop(Pose a, Pose b, float k) { b.head = mix(a.head, b.head, k); for (int i = 0; i < 2; i++) { b.hand[i] = mix(a.hand[i], b.hand[i], k); b.pole[i] = mix(normalize(a.pole[i]), normalize(b.pole[i]), k); b.f[i] = mix(a.f[i], b.f[i], k); b.n[i] = mix(a.n[i], b.n[i], k); b.curl[i] = mix(a.curl[i], b.curl[i], k); } return b; }
void leg(int i, out vec3 H, out vec3 K, out vec3 A, out vec4 q) {
  H = Jp + qrot(Qp, vec3(S(i) * m.hipX, 0, 0)); A = p.foot[i]; float o = -S(i) * p.knee[i]; vec3 fwd = vec3(-sin(o), 0, -cos(o)), pole = normalize(fwd + vec3(0, .35, 0) + qrot(Qp, vec3(0, 0, -.4))); K = bend(H, A, m.hip - m.knee, m.knee - m.ankle, pole);
  vec3 e = K - (H + A) * .5; q = hang(H - K, dot(e, e) > 1e-6 ? -normalize(e) - pole * .15 : -pole);
}
void arm(int i, out vec3 S_, out vec3 E, out vec3 W, out vec4 qu, out vec4 qf, out vec4 qh) {
  S_ = shoulder(i); W = p.hand[i]; vec3 d = W - S_; S_ += qrot(Qc, vec3(0, 1, 0)) * smoothstep(-.15, .45, d.y) * .05 * m.s + (d + qrot(Qc, vec3(0, m.up + m.fo, 0))) * .035; E = bend(S_, W, m.up, m.fo, p.pole[i]);
  vec3 e = normalize(normalize(E - (S_ + W) * .5 + 1e-5) + normalize(p.pole[i]) * .2), X = -S(i) * p.n[i], Y = -normalize(p.f[i]); qu = hang(S_ - E, e); qf = hang(E - W, e); X = normalize(X - Y * dot(X, Y)); qh = frame(X, Y, cross(X, Y));
}
/** The forearm with the hand's own turn about it: skin twists all the way from the elbow, not at the wrist. */ vec4 twisted(vec4 qf, vec4 qh) { vec3 Y = qrot(qf, vec3(0, 1, 0)), Z = qrot(qh, vec3(0, 0, 1)); return hang(Y, Z - Y * dot(Z, Y)); }
vec3 palm(int i, out vec4 qh) { vec3 H, E, W; vec4 qu, qf; arm(i, H, E, W, qu, qf, qh); return W + qrot(qh, vec3(-S(i) * .028 * m.s, -.44 * m.hand, 0)); }
void gear(int k, out vec4 q, out vec3 J, out float s) {
  int g = m.gear; vec4 qh, q2; s = 1.; if (m.act == A_THROW && fract(m.t / 3.2 + hash(m.seed * 57.)) > .66) s = 0.; q = vec4(0, 0, 0, 1); J = vec3(0);
  if (g == G_STROLLER) { J = vec3(0, m.slope * .78, -.78); q = rx(atan(m.slope)); return; }
  if (g == G_WALKER) { J = vec3(0, m.slope * .28, -.28); q = rx(atan(m.slope)); return; }
  if (g == G_WHEELCHAIR) { q = rx(atan(m.slope)); return; }
  vec3 a = palm(k == 0 ? 1 : 0, qh), up = vec3(0, 1, 0); vec3 f = qrot(qh, vec3(0, -1, 0)), side = qrot(Qc, vec3(1, 0, 0)); J = a; q = qh;
  if (g == G_COFFEE || m.act == A_DRINK) { vec3 Y = normalize(up - f * dot(up, f)); q = hang(Y, cross(normalize(cross(Y, f)), Y) * -1.); return; }
  if (g == G_SHOPPING_BAGS) { float w = 2. * PI * fract(m.phase); q = qmul(ry(k == 0 ? .1 : -.1), rx(m.v > .2 ? .1 * cos(w + float(k) * PI + .7) : 0.)); return; }
  if (g == G_UMBRELLA && k == 1) { // up: over the head, a little against the wind
    s = m.s * m.brolly; vec2 wd = vec2(cos(m.yaw) * uWind.x - sin(m.yaw) * uWind.y, sin(m.yaw) * uWind.x + cos(m.yaw) * uWind.y); vec3 to = Jh + vec3(.06, .3, -.05) * m.s; J = palm(1, qh); q = hang(normalize(to - J) + vec3(-wd.x, 0, -wd.y) * .016 + vec3(sway(m.t * .9, m.seed), 0, sway(m.t * .7, m.seed + .4)) * .02, vec3(0, 0, 1)); return; }
  if (g == G_UMBRELLA && m.act == A_PHONE && m.brolly > .5) { J = palm(0, qh); q = qmul(qh, vec4(0., .711, -.703, 0.)); return; }
  if (g == G_UMBRELLA) { s = 1. - m.brolly; q = rx(-.12 + (m.v > .2 ? .1 * cos(2. * PI * m.phase + .5) : 0.)); return; }
  if (g == G_SUITCASE) { vec3 foot = m.v > .15 ? vec3(a.x + .03, .05, a.z + .6) : vec3(a.x, .05, a.z); q = hang(a - foot, vec3(0, 0, 1)); return; }
  if (g == G_WHITE_CANE) { vec3 tip = vec3(m.v > .15 ? .42 * sin(2. * PI * m.phase) : .12, .012, m.v > .15 ? -1.2 : -.55); q = hang(a - tip, vec3(0, .4, 1)); return; }
  if (g == G_SKATEBOARD && k == 1) { q = Qp; return; }
  if (m.act == A_WORK) { vec3 lo = palm(0, q2), hi = palm(1, qh); J = lo; q = hang(hi - lo, vec3(0, 0, 1)); return; }
  if (m.act == A_CARRY || m.act == A_READ) { vec3 l = palm(0, q2), r = palm(1, qh); J = (l + r) * .5; if (m.act == A_CARRY) { q = Qc; return; } vec3 look = normalize(Jh - J), X = normalize(r - l); q = frame(X, cross(look, X), look); }
}
void bone(int b, out vec4 q, out vec3 J, out float s) {
  s = m.s; q = Qp; J = Jp;
  if (b < 6) { if (b == 2) { q = Qs; J = Js; } else if (b == 3) { q = Qc; J = Jc; } else if (b == 4) { q = Qn; J = Jn; s = m.hs; } else if (b == 5) { q = Qh; J = Jh; s = m.hs; } return; }
  if (b < 14 || b == 28 || b == 29) {
    vec3 H, K, A; int i = b < 10 ? 0 : 1, l = (b - 6) & 3;
    if (b >= 28) { float r[2]; for (int k = 0; k < 2; k++) { leg(k, H, K, A, q); vec3 d = H - K; r[k] = atan(-d.z, d.y) * -1.; } q = rx(b == 28 ? max(r[0], r[1]) + .02 : min(r[0], r[1]) - .02); return; }
    leg(i, H, K, A, q); if (l == 0) { J = H; return; }
    vec3 e = K - (H + A) * .5; if (l == 1) { J = K; q = hang(K - A, dot(e, e) > 1e-6 ? -normalize(e) : qrot(q, vec3(0, 0, 1))); return; }
    vec3 r = p.footR[i]; q = qmul(ry(r.y), rx(r.x)); J = A; if (l == 3) { J = A + qrot(q, vec3(0, -.78 * m.ankle, -m.ball)); q = qmul(q, rx(r.z)); } return;
  }
  vec3 H, E, W; vec4 qu, qf, qh; int i = b < 21 ? 0 : 1, l = (b - 14) % 7; if (b >= 30) { gear(b - 30, q, J, s); return; }
  arm(i, H, E, W, qu, qf, qh); float c = p.curl[i], e = S(i);
  if (l == 0) { q = qu; J = H; } else if (l == 1) { q = qf; J = E; } else if (l == 2) { q = twisted(qf, qh); J = W; } else if (l == 3) { q = qh; J = W; }
  else if (l < 6) { J = W + qrot(qh, vec3(0, -.49 * m.hand, 0)); q = qmul(qh, rz(-e * c * 1.25)); if (l == 5) { J += qrot(q, vec3(0, -.24 * m.hand, 0)); q = qmul(q, rz(-e * c * 1.45)); } }
  else { J = W + qrot(qh, vec3(-e * .04, -.14, -.13) * m.hand); q = qmul(qh, qmul(ry(e * (.15 + .5 * c)), rz(-e * (.1 + .35 * c)))); }
}
`
