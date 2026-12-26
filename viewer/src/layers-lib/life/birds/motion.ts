import { RINGS, ROWS } from './kinds'
/** How they move. All of it follows from the clock, a number of its own for every bird and one for its flock, so the graphics chip works it out for each frame and nothing is kept.
 *  An hour's clock wraps, so everything that repeats does so a whole number of times an hour: cyc() gives the round it is in and the share of it that has passed, from whole seconds and the rest, exact to a few millionths.
 *  Four numbers by four come with each animal:
 *    iAt   place (from the mesh's origin), its own number
 *    iWho  kind + 32 x coat (7 = only its shade on the ground), what it does (DO) + 8 x when it is about, heading, its flock's number
 *    iDo   stands: 0, 0, 0, a loop | walks: slope along x and z, room, a loop | swims: 0, 0, room, a loop | goes round: half axes, turn, rounds an hour | flyway: its row, share of the way at 0 h, metres aside, metres up
 *    iFly  frightened up: when, rounds, loop; else -1, the chance that it goes up by itself, how high it is among those in the air (0..1) | for the last two: -, -, - ; and its place in the flock */
export const DO = { stand: 0, walk: 1, swim: 2, round: 3, way: 4, track: 5 }
/** The sums of h1() below, for the main thread. */
export const chance = (a: number, b: number) => { let h = Math.imul(a, 1597334677) ^ Math.imul(b, 3812015801); h = Math.imul(h ^ h >>> 15, 2246822519); h ^= h >>> 13; return (h & 0xffffff) / 16777216 }
/** When a flock next goes up by itself: `up` = looked at so often an hour, chance, most rounds. The same as in flight(). -> seconds since it went up (below 0: not yet), or null if it stays this time; and s until the next look */
export function outing(now: number, flock: number, looks: number, likely: number): { since: number | null; left: number; slot: number } {
  const r = now * looks / 3600 + flock / 512, n = ((Math.floor(r) % looks) + looks) % looks, span = 3600 / looks, f = (r - Math.floor(r)) * span
  return { since: chance(flock, n * 7 + 1) < likely ? f - 8 - chance(flock, n * 7 + 2) * span * .35 : null, left: span - f, slot: n }
}
export const TAKEOFF = 1.4 // s to get up to speed, and to come to rest
export const RADII = [12, 20, 32, 50]
export const lasts = (loop: number, rounds: number, speed: number) => rounds * 2 * Math.PI * RADII[loop >> 5 & 3] / speed + TAKEOFF
/** The picture of poses: a row an animal, WIDTH texels: 0 place, how much of it shows | 1 yaw, pitch, roll, 1 = in the air | 2 middle of the body: forward, up; what comes to its height, and to its side | 3 head turned, its jerk, wings open 0..1, 1 = held out to dry
 *  4 wing: angle at the shoulder, at the wrist, how much it folds, how it twists | 5 its root | 6 the eye | RING0.. the rings | LEG0.. hip, knee, foot of the right, left, right hind and left hind leg; w of the hip = thickness, below 0 = none; of the foot, 0 = toes shut */
const RING0 = 7, LEG0 = RING0 + RINGS; export const WIDTH = LEG0 + 12
const HEAD = /* glsl */`
#define STAND 0
#define WALK 1
#define SWIM 2
#define ROUND 3
#define WAY 4
#define TRACK 5
uniform highp sampler2D uBuild; int kind; // of this animal
vec4 num(int i) { return texelFetch(uBuild, ivec2(i, kind * ${ROWS} + 3), 0); }
`, FLAT = (io: string) => `flat ${io} vec4 vA, vB, vC, vD, vE, vF, vW; flat ${io} int vKind, vWhat;`
/** What each animal does in this frame: the vertex shader of a small pass that comes before the birds are drawn (its fragment shader is POSE). Worked out anew for every corner of every bird, as it once was, it took Direct3D's compiler 3 s in each of two programs. */
export const LIVE = '#define PI 3.14159265359\n' + HEAD + FLAT('out') + /* glsl */`
in vec4 iAt, iWho, iDo, iFly; uniform float uBase, uRows, uFine, uPx, uAbout[6], uRough, uMinds[32], uFootY; uniform vec3 uEye; uniform vec2 uClock; uniform vec4 uFoot; uniform highp sampler2D uWays;
int own, flock;
// Direct3D's compiler takes longer the more there is, and four alike at once are one thing to it: hashes, clocks and easings come in fours here.
vec4 h4(int a, ivec4 b) { uvec4 h = uint(a) * 1597334677u ^ uvec4(b) * 3812015801u; h = (h ^ (h >> 15u)) * 2246822519u; h ^= h >> 13u; return vec4(h & 0xffffffu) / 16777216.; }
float h1(int a, int b) { return h4(a, ivec4(b)).x; }
/** k rounds an hour: which one it is (0 .. k - 1), and how much of it has passed. */
vec4 cyc(ivec4 k, vec4 lead, out ivec4 n) {
  uvec4 K = uvec4(k), s = uint(uClock.x) * K, w = s / 3600u; vec4 r = vec4(s - w * 3600u) / 3600. + uClock.y * vec4(k) / 3600. + lead, f = floor(r);
  n = ivec4((w + uvec4(ivec4(f) + k)) % K); return r - f;
}
float turnTo(float a, float b, float k) { float d = mod(b - a + PI, 2. * PI) - PI; return a + d * k; }
vec2 dir(float a) { return vec2(cos(a), sin(a)); }
vec4 pulse(vec4 a, vec4 b, vec4 soft, vec4 x) { return smoothstep(a - soft, a + soft, x) * (1. - smoothstep(b - soft, b + soft, x)); }
/** 1 while round n, of which f has passed, is one of the lucky share, eased by soft (share of a round). */
float luck(float f, int n, float share, int salt, float soft) { return step(h1(own, n + salt * 5000), share) * smoothstep(0., soft, f) * (1. - smoothstep(1. - soft, 1., f)); }

// ---- the state of the animal in this frame
vec3 at; float yaw, pitch, roll, fly, open_, beat, head, look, tilt, went, pacing, duck, fan, legsOut, glideNow, sit; /** its own numbers 1..20, and the clocks everything goes by */ vec4 ha, hb, hc, hd, he, C, D; ivec4 nc, nd;

/** The way through the air of birds that go round, from its middle; heading, lean and climb follow from how fast it changes. D: round, ways of its own (two), up and down. */
vec3 around(bool tight, float ka, int own_, int up) {
  float rate = 2. * PI * ka / 3600., wide = 1., d1 = 0., d2 = 0.; vec4 a = 2. * PI * D, s_ = sin(a), c_ = cos(a);
  if (kind == 12) { float x = rate * 3., y = 2. * PI * float(own_) / 3600.; wide = 1. + .3 * s_.y * s_.z; d1 = .3 * (x * c_.y * s_.z + y * s_.y * c_.z); d2 = .3 * (2. * x * y * c_.y * c_.z - (x * x + y * y) * s_.y * s_.z); } // swallows jink
  else if (!tight) wide = 1. - .16 * hb.y + .1 * s_.y;
  mat2 turn = mat2(cos(iDo.z), sin(iDo.z), -sin(iDo.z), cos(iDo.z)); vec2 e = vec2(c_.x, s_.x) * iDo.xy, e1 = vec2(-s_.x, c_.x) * iDo.xy * rate, p = turn * e * wide, v = turn * (e1 * wide + e * d1), g = turn * (e * (d2 - rate * rate * wide) + 2. * e1 * d1);
  float s = kind == 12 ? .5 : 1.2, fast = max(length(v), .1); vec3 o = vec3(p.x, s * (1. + s_.w), p.y);
  yaw = atan(v.y, v.x); pitch = atan(s * c_.w * 2. * PI * float(up) / 3600., fast) * .7; roll = atan(dot(g, vec2(-v.y, v.x) / fast), 9.8);
  if (kind == 0) o += vec3(5. * (hc.z - .5), 7. * hc.w, 5. * (hd.x - .5)) * (iWho.y > 31.5 ? 2.6 : 1.);
  if (tight) { float r = kind == 2 ? 2.6 : 3.4; vec3 q = vec3(hc.zw, hd.x) * 2. - 1.; q.xz *= r; q.y = (q.y + 1.) * r * .45; o += q + .35 * vec3(c_.y, 1.2 * s_.y * c_.y, s_.y); } // a flock: every bird keeps its place, and shifts it a little
  return o;
}
/** Along a flyway, a smooth curve through its 64 points: the place, and heading, lean and climb. iWho.z = passes an hour, below 0 the other way. */
vec3 along() {
  int row = int(iDo.x); float s = iWho.z < 0. ? 1. - D.x : D.x, g = s * 63.; int i = int(min(g, 62.)); float f = g - float(i);
  vec3 a = texelFetch(uWays, ivec2(max(i - 1, 0), row), 0).xyz, b = texelFetch(uWays, ivec2(i, row), 0).xyz, c = texelFetch(uWays, ivec2(i + 1, row), 0).xyz, d = texelFetch(uWays, ivec2(min(i + 2, 63), row), 0).xyz, e = 2. * a - 5. * b + 4. * c - d, h = 3. * b - a - 3. * c + d;
  vec3 p = .5 * (2. * b + (c - a) * f + e * f * f + h * f * f * f), v = (c - a + 2. * e * f + 3. * h * f * f) * sign(iWho.z); vec2 t = normalize(v.xz), side = vec2(-t.y, t.x); float w = 2. * PI * D.y;
  bool vee = kind == 3 || kind == 13; float gather = vee ? 1. : .45 + .55 * smoothstep(0., .12, 1. - s); p.xz += side * (iDo.z * gather + (vee ? .12 : 2.) * sin(w)); p.y += iDo.w * gather + (vee ? .08 : .9) * sin(w * 2. + 1.);
  yaw = atan(t.y, t.x) + (vee ? 0. : .12 * cos(w)); pitch = atan(v.y, length(v.xz)) * .7; roll = vee ? 0. : -.16 * sin(w * 3.); return p;
}
vec3 trackPoint(int row, float s, out vec2 t) { s = fract(s) * 32.; int i = int(s) & 31; vec3 a = texelFetch(uWays, ivec2(i, row), 0).xyz, b = texelFetch(uWays, ivec2(i + 1 & 31, row), 0).xyz, c = texelFetch(uWays, ivec2(i + 31 & 31, row), 0).xyz, d = texelFetch(uWays, ivec2(i + 2 & 31, row), 0).xyz; t = normalize(mix(b.xz - c.xz, d.xz - a.xz, fract(s))); return mix(a, b, fract(s)); }

void live(int what) {
  bool ground = what <= SWIM, swims = what == SWIM, tight = kind == 2 || kind == 10, goose = kind == 3 || kind == 13, dabbles = kind == 4 || kind == 5; float mine = ha.x; vec4 W = num(10), P = num(11), S = num(9), E = num(12), F = num(8); at = iAt.xyz; yaw = iWho.z; pitch = roll = fly = open_ = head = look = tilt = went = pacing = duck = fan = legsOut = glideNow = sit = 0.; beat = 1.;
  // all clocks at once. C: beat of the wings; when it looks whether to go up, or how long it glides; where it looks; when it pecks. D: what goes with what it does
  int looks = int(3600. / (kind == 1 || kind == 7 ? 2.6 : 1.3)), pk = what == TRACK ? 200 : int(3600. / P.x), up = kind == 12 ? 700 + int(500. * hc.x) : 60 + int(90. * hc.x), q = int(180. + 90. * hb.z), ka = int(iDo.w), salt = kind == 15 ? 40 : kind == 6 ? 22 : 21; float own_ = h1(own, salt); ivec4 K = ivec4(int(W.z), 7200, 450, 1); vec4 lead = vec4(ha.y, mine, own_, 0.);
  if (swims) { K = ivec4(kind == 14 ? 20 : 34 + int(mine * 14.), 1500, 1300, kind == 14 ? 80 + int(30. * mine) : kind == 6 ? 100 : 300); lead = vec4(ha.y, mine, mine, kind == 14 ? ha.z : own_); }
  if (what == ROUND) { K = ivec4(ka, tight ? 200 + int(200. * hd.y) : kind == 12 ? ka * 3 : 41 + int(40. * hb.z), q, up); lead = vec4(float(flock) / 512. + (tight ? 0. : kind == 0 ? -iFly.w * .9 * iDo.w / 3600. : hb.x), tight ? hd.z : kind == 12 ? hb.y : hb.w, 0., hc.y); }
  if (what == WAY) { K.xy = ivec2(int(abs(iWho.z)), 50 + int(60. * hc.x)); lead.xy = vec2(iDo.y, hc.y); } if (what == TRACK) { K.xy = ivec2(int(iWho.z), 500); lead.xy = vec2(0., mine); }
  C = cyc(ivec4(int(F.x * (1. + .08 * (he.x - .5))), ground ? int(E.w) : int(3600. / (kind == 12 || kind == 10 || kind == 11 ? .9 : kind == 8 || kind == 9 ? 14. : 5.)), looks, pk), vec4(he.y, ground ? float(flock) / 512. : hd.w, hb.z, hb.w), nc); D = cyc(K, lead, nd);
  if (ground) {
    vec2 off = vec2(0.), slope = iDo.xy; float room = min(iDo.z, P.z), calm = 1.;
    if (what == WALK && room > .05) { // from spot to spot, with a stop at each
      int k = int(W.z); float span = 3600. / W.z, f = D.x * span; ivec3 N = (nd.x + ivec3(k - 1, 0, 1)) % k * 3; vec4 A = h4(own, ivec4(N + 11, N.y + 13)); vec3 R = room * sqrt(h4(own, ivec4(N + 12, 0)).xyz), X = cos(2. * PI * A.xyz) * R, Z = sin(2. * PI * A.xyz) * R; vec2 a = vec2(X.x, Z.x), b = vec2(X.y, Z.y), c = vec2(X.z, Z.z);
      float d = length(c - b), t0 = .4 + A.w * span * .3, dur = min(d / W.x, span - t0 - .25), g = clamp((f - t0) / dur, 0., 1.); vec3 e = smoothstep(vec3(t0 - .02, t0 + dur - .12, t0 - .3), vec3(t0 + .12, t0 + dur + .02, t0 + .15), vec3(f));
      off = mix(b, c, g); went = d * g; pacing = e.x * (1. - e.y); yaw = turnTo(atan(b.y - a.y, b.x - a.x), atan(c.y - b.y, c.x - b.x), e.z); calm = 1. - pacing;
    }
    if (swims) {
      vec4 t = 2. * PI * D; float way = 2. * PI * hb.y; mat2 m = mat2(cos(way), sin(way), -sin(way), cos(way)); off = m * (room * .85 * vec2(cos(t.x), .55 * sin(t.x))); vec2 v = m * vec2(-sin(t.x), .55 * cos(t.x)); yaw = atan(v.y, v.x); at.y += .012 * sin(t.y) - num(7).w; pitch = .03 * sin(t.z); duck = -1.;
      if (kind == 14) { at.y -= .42 * (1. - pulse(vec4(.04), vec4(.5), vec4(.03), D).w) - .02 * sin(D.w * 60.); look = .9 * sin(D.w * 9. + mine * 6.); pitch = .12; }
    }
    if (swims && (dabbles || kind == 6) || kind == 15) { float d = luck(swims ? D.w : D.z, swims ? nd.w : nd.z, dabbles ? .22 : kind == 6 ? .4 : .6, salt, dabbles ? .08 : kind == 6 ? .03 : .05); if (dabbles) tilt = d; /* tail up, head under */ else if (kind == 6) { at.y -= .5 * d; pitch -= .7 * d * (1. - d) * 4.; } else sit = d; }
    // the walker comes near: they step aside, away from him, as far as there is room
    if (what != STAND && uFoot.z > 0. && abs(at.y - uFootY) < 2.5) { vec2 d = at.xz + off - uFoot.xy; float r = length(d), push = max(P.w - r, 0.) * uFoot.z; if (push > 0.) { vec2 to = off + d / max(r, .05) * push; float far = length(to), most = max(iDo.z, .01); if (far > most) to *= most / far; float moved = length(to - off); went += moved; pacing = max(pacing, smoothstep(.02, .1, moved) * step(.01, uFoot.w)); calm = 0.; yaw = turnTo(yaw, atan(d.y, d.x), smoothstep(0., .35, push)); off = to; } }
    at.xz += off; if (!swims) at.y += dot(slope, off); sit *= calm;
    if (uFine > .5 || goose) { // what it does while it stands
      vec4 l = h4(own, ivec4(nc.z + 100, (nc.z + 1) % looks + 100, nc.w / 7 + 700, nc.w + 300)); if (kind != 14) look = mix(l.x, l.y, smoothstep(.0, .1, C.z)) * 1.7 - .85; look *= 1. - .7 * pacing;
      head = goose || dabbles ? luck(C.w, nc.w, swims ? P.y * .25 : P.y, 8, swims ? .12 : .09) * (swims ? 1. : .94 + .06 * sin(2. * PI * D.y)) : step(l.z, P.y * 1.6) * step(l.w, .7) * pulse(vec4(.3), vec4(.62), vec4(.12), C).w;
      if (what == STAND && kind != 7) head *= .25; if (kind == 15) head *= 1. - sit; head *= calm; look *= 1. - head; }
    if (kind == 6 && what == STAND && hc.x < .45) { open_ = .999; glideNow = 1.; fan = .3; legsOut = 1.; } // wings out to dry
    // up, round and down again
    vec4 u = num(13), h = h4(flock, nc.y * 7 + ivec4(1, 2, 3, 0)); float span = 3600. / E.w, since = -9., rounds = 1., late = ha.z * .8; int loop = int(iDo.w);
    if (iFly.x >= 0.) { since = mod(uClock.x + uClock.y - iFly.x + 1800., 3600.) - 1800.; rounds = iFly.y; loop = int(iFly.z); late *= .55; } else if (h.x < iFly.y) { since = C.y * span - 8. - h.y * span * .35; rounds = 1. + floor(h.z * floor(u.w * .5)); }
    float R = float[4](${RADII.map(r => r.toFixed(1)).join()})[(loop >> 5) & 3] * (1. + .06 * (ha.w - .5)), lap = 2. * PI * R, whole = rounds * lap, len = whole / S.z + ${TAKEOFF}; since -= late;
    if (loop < 32768 && since > -.35 && since < len + 1.4) {
      float a0 = float(loop & 15) * PI / 8., side = 1. - 2. * float((loop >> 4) & 1), t = clamp(since, 0., len), up = float(loop >> 7) * .5, s = t < ${TAKEOFF} ? S.z * t * t / ${(2 * TAKEOFF).toFixed(1)} : t > len - ${TAKEOFF} ? whole - S.z * (len - t) * (len - t) / ${(2 * TAKEOFF).toFixed(1)} : S.z * (t - ${(TAKEOFF / 2).toFixed(2)}), a = s / R, pace = min(1., min(t, len - t) / ${TAKEOFF});
      vec2 f = dir(a0), r = vec2(-f.y, f.x) * side, io = clamp(vec2(s, whole - s) / (.3 * lap), 0., 1.), si = sin(PI / 2. * io), ci = cos(PI / 2. * io) * step(io, vec2(.999)); at.xz += R * (sin(a) * f + (1. - cos(a)) * r); at.y += up * si.x * si.y;
      // how long ago it went up, and how long until it is down: easings of both, e the first, g the second
      float past = since - len; vec4 e = smoothstep(vec4(0., -.3, 0., -.02), vec4(.16, .1, .3, .16), vec4(since)), g = 1. - smoothstep(vec4(-.05, .5, -.5, .02), vec4(.3, 1.2, .15, .4), vec4(past)), i = 1. - smoothstep(vec4(.3, .2, .1, .8), vec4(1.3, 1.2, .5, 2.), vec4(since)), j = smoothstep(vec4(-1.5, 0., -.25, -.3), vec4(-.25, .35, .3, 0.), vec4(past)), p = pulse(vec4(-.22, 0., -4., 0.), vec4(-.02, .2, -1.6, 1.), vec4(.08, .08, .35, 1.), vec4(since, past, past, 0.));
      float climb = up * PI / 2. / (.3 * lap) * (ci.x - ci.y), landing = j.x * (1. - j.y), away = e.x * g.x; yaw = turnTo(yaw, a0 + side * a, e.y * g.y); fly = e.z * g.z; open_ = e.w * g.w;
      pitch = atan(climb) * .75 * away + .75 * landing + .35 * i.x * away; roll = side * atan(S.z * S.z * pace * pace / (9.8 * R)) * away; fan = landing + .6 * i.y * away; legsOut = max(landing, i.z); duck = max(duck, 0.) + p.x + .6 * p.y;
      beat = (1. + .25 * i.w + .3 * landing) * open_ * mix(1. - j.z, 1., .15); glideNow = max(p.z, j.z); head *= 1. - open_; look *= 1. - fly; pacing *= 1. - fly; tilt = 0.; if (swims) at.y += num(7).w * smoothstep(0., .4, since) * (1. - j.w);
    }
  } else if (what == TRACK) {
    float f = D.x, stops = kind == 16 ? 4. : 0., s = 2. * PI * stops * f; vec2 t; pacing = 1.; if (stops > 0.) { pacing = smoothstep(.02, .3, 1. - cos(s)); f -= sin(s) / (2. * PI * stops); }
    at += trackPoint(int(iDo.x), f, t); yaw = atan(t.y, t.x); went = f * iDo.y; head = kind == 16 ? (1. - pacing) * .9 : .25 * luck(C.w, nc.w, .4, 8, .1); look = (1. - head) * .5 * sin(2. * PI * D.y);
  } else {
    if (what == ROUND) at += around(tight, iDo.w, q, up); else at += along(); fly = open_ = 1.; fan = kind == 8 || kind == 9 ? 1. : .4 * smoothstep(.2, .6, abs(roll));
    vec4 h = h4(own, nc.y + ivec4(800, 900, 0, 0)); float share = F.w * (.6 + .8 * h.y); if (what == WAY) share *= .5; glideNow = F.w > .9 ? 1. - step(h.x, .3) * pulse(vec4(.3), vec4(.5), vec4(.04), C).y : smoothstep(0., .1, C.y) * (1. - smoothstep(share - .1, share, C.y)); // soaring: a few beats now and then
  }
}
/** Bad weather: fewer about, the highest are the first to come down; those that sit stay, ducks do not mind, and crows go to the roost all the same. The same in birds.ts. */
float stays(int what, int when) {
  if (uRough <= 0. || what == WAY || (kind == 0 && when > 0)) return 1.; bool small = kind > 9 && kind != 13; float share = 1. - uRough * uMinds[kind] * (what == ROUND || small ? 1. : what == STAND ? 0. : .6), mine = what == ROUND ? .7 * iFly.z + .3 * he.w : he.w;
  return clamp((share * 1.04 - mine) / .04, 0., 1.);
}
void main() {
  gl_Position = vec4(position.x * 2. - 1., (uBase + float(gl_InstanceID) + position.y) / uRows * 2. - 1., 0., 1.);
  int what = int(mod(iWho.y, 8.) + .5), when = int(iWho.y / 8.); kind = int(iWho.x + .5) % 32; own = int(iAt.w + .5); flock = int(iWho.w + .5); vKind = kind; vWhat = what; vA = vB = vC = vD = vE = vF = vW = vec4(0.);
  he = h4(own, ivec4(17, 18, 19, 20)); float there = clamp((uAbout[when] * 1.04 - he.z) / .04, 0., 1.) * stays(what, when); if (there <= 0.) return;
  ha = h4(own, ivec4(1, 2, 3, 4)); hb = h4(own, ivec4(5, 6, 7, 8)); hc = h4(own, ivec4(9, 10, 11, 12)); hd = h4(own, ivec4(13, 14, 15, 16)); live(what); vec4 w0 = num(0), F = num(8), S = num(9), W = num(10); vec2 far = texelFetch(uBuild, ivec2(0, kind * ${ROWS}), 0).xy - texelFetch(uBuild, ivec2(13, kind * ${ROWS}), 0).xy; float size = max(length(far) * (kind == 15 ? 1.4 : 1.), w0.z * 2. * open_);
  vA = vec4(at, there * smoothstep(2., 2.9, size / (distance(at, uEye) * uPx))); if (vA.w <= .004) { vA.w = 0.; return; }
  // the beat of the wings
  float t = 2. * PI * C.x, mid = (F.y - F.z) * .5, amp = (F.y + F.z) * .5 * beat, live_ = 1. - glideNow, rise = live_ * beat * max(0., -sin(t)), dry = glideNow > .99 && kind == 6 && fly < .01 ? 1. : 0.;
  vW = vec4(mix(S.x, mid + amp * cos(t), live_), mix(S.y, .32 * amp * cos(t + 1.5) - .15 - .55 * rise, live_), rise, live_ * beat * sin(t) * .5); if (dry > 0.) vW.xy = vec2(.2, -.75); // the hand follows the arm, and folds a little on the way up
  // how the whole of it goes up and down and from side to side: .x + .y x the height of its middle; to the side .z x that
  float step_ = PI * went / W.y, f = fract(2. * went / W.y); vec3 sway = vec3(W.w > 0. ? W.w * abs(sin(step_)) * pacing : .02 * W.y * sin(4. * step_) * pacing, -max(duck, 0.) * .13, kind < 14 ? .035 * sin(2. * step_) * pacing : 0.);
  if (tilt > 0.) { pitch -= 1.35 * tilt; sway.x -= .03 * tilt; } if (open_ > .5 && what != SWIM) sway.x -= .05 * w0.z * beat * live_ * cos(t);
  vB = vec4(yaw, pitch, roll, fly); vC = vec4(look, S.w * pacing * (f < .7 ? 1. - 2. * f / .7 : 2. * (f - .7) / .3 - 1.), open_, dry); vD = vec4(sway, head); vE = vec4(sit, fan, legsOut, pacing); vF = vec4(went / W.y, 0., 0., 0.);
}
`
export const POSE = 'precision highp float; precision highp int;\n#define PI 3.14159265359\n' + HEAD + FLAT('in') + /* glsl */`
out vec4 o;
/** Ring i, standing, with the head at the ground, stretched out in flight, or between them. */
vec4 ring(int i) {
  float k = max(vB.w, vE.x), head = vD.w; int row = kind * ${ROWS}; vec4 c = vec4(0.);
  if (k < 1.) { c = texelFetch(uBuild, ivec2(i, row), 0); if (head > 0.) { vec4 a = c, p = texelFetch(uBuild, ivec2(i, row + 2), 0); c = mix(a, p, head); if (i < 8) { vec2 a8 = texelFetch(uBuild, ivec2(8, row), 0).xy, p8 = texelFetch(uBuild, ivec2(8, row + 2), 0).xy, d = mix(a.xy - a8, p.xy - p8, head); c.xy = mix(a8, p8, head) + d * mix(length(a.xy - a8), length(p.xy - p8), head) / max(length(d), 1e-4); } } }
  if (k > 0.) c = mix(c, texelFetch(uBuild, ivec2(i, row + 1), 0), k); if (i > 11 && kind < 14) c.z *= 1. + vE.y * (i == 13 ? .7 : .25); return c;
}
void main() {
  int i = int(gl_FragCoord.x); kind = vKind; o = vec4(0.); if (i == 0) o = vA; if (i == 0 || vA.w <= 0.) return; if (i == 1) { o = vB; return; } if (i == 3) { o = vC; return; } if (i == 4) { o = vW; return; }
  // all else hangs on one ring or a few: asked for in one place
  int l = i - ${LEG0}, joint = l % 3; bool leg = l >= 0, hind = l > 5, beast = kind > 13, spot = i == 5 || i == 6; vec4 e = num(12); float along = i == 6 ? e.x : 7.6; int n = i == 2 ? 9 : leg ? (beast ? (hind ? 8 : 5) : 10) : spot ? int(along) : i - ${RING0};
  vec4 r = ring(n); if (!leg && !spot) { o = i == 2 ? vec4(r.xy, vD.x + vD.y * r.y, vD.z * r.y) : r; return; }
  if (spot) { // a place on the skin, as skin() in MOTION: the eye, or where the wing begins
    vec4 q0 = ring(n - 1), q1 = ring(n + 1); float a = i == 6 ? e.y * PI : 1.15; vec2 t = normalize(q0.xy - q1.xy); r = mix(r, q1, along - float(n)); o = vec4(r.xy + vec2(-t.y, t.x) * cos(a) * r.w, sin(a) * r.z, 0.);
    if (i == 5) o.y -= .25 * q1.w; else { float b = vC.x * .9, c = cos(b), s = sin(b), x0 = ring(5).x; vec2 q = vec2(o.x - x0, o.z); o.x = x0 + q.x * c - q.y * s + vC.y; o.z = abs(q.x * s + q.y * c); }
    return;
  }
  vec4 L = num(5), M = num(7), W = num(10); float s = l / 3 % 2 == 0 ? 1. : -1., stride = W.y, fly = vB.w, sit = vE.x, legsOut = vE.z, pacing = vE.w, thick = L.w, toes = 1. - .6 * fly;
  if (L.w <= 0. || (!beast && hind) || (vWhat == SWIM && fly < .3)) { o.w = -1.; return; }
  float lead = beast ? (kind == 15 ? (hind ? .5 : 0.) + (s > 0. ? .07 : 0.) : kind == 16 ? (hind ? 0. : .25) + (s > 0. ? .5 : 0.) : (hind == (s > 0.)) ? .5 : 0.) : s > 0. ? .5 : 0.;
  float f = fract(vF.x + lead), sw = clamp((f - .6) / .4, 0., 1.); vec3 foot = vec3((f < .6 ? .3 - f : -.3 + .6 * sw * sw * (3. - 2. * sw)) * stride * pacing, stride * .16 * sin(PI * sw) * pacing, s * L.z), hip = vec3(L.x, L.y, s * L.z * .8);
  if (beast) { hip.x = mix(hind ? M.x : L.x, r.x, sit); hip.y = r.y - .2 * r.w; foot.x += hip.x; if (sit > .5) foot = hind ? vec3(hip.x + .03, 0., s * L.z) : vec3(r.x + .035, r.y - .035, s * .012); } else { foot.x += .02 * L.y / .13; if (W.w > 0. && pacing > 0.) foot.xy = vec2(.02, 0.); }
  vec3 knee = mix(hip, foot, .5) + vec3(beast ? (hind ? -.16 : .05) * hip.y : -.16 * L.y, 0., 0.);
  if (!beast && fly > 0.) { float k = fly * (1. - legsOut); hip = mix(hip, vec3(r.x, r.y - r.w * .4, hip.z), fly); vec3 up_ = M.y > .5 ? vec3(-L.y * 1.02, .03, 0.) : vec3(-L.y * .25, r.w * .2, 0.), down = vec3(.25, -.85, 0.) * L.y; foot = hip + mix(down, up_, k); knee = mix(hip, foot, .5) + vec3(-.12, 0., 0.) * L.y * (1. - k); if (M.y < .5) thick *= 1. - .95 * k; if (fly > .5 && legsOut < .5) toes = 0.; }
  o = joint == 0 ? vec4(hip, thick) : joint == 1 ? vec4(knee, 0.) : vec4(foot, toes);
}
`
/** Puts each corner where the picture of poses says. */
export const MOTION = HEAD + /* glsl */`
attribute vec4 iAt, iWho, iDo; attribute float part; uniform highp sampler2D uPose; uniform float uBase, uFine, uFirst[32]; int row;
varying vec2 vAt; varying float vShow; flat varying float vPart, vPage, vOpen; flat varying vec3 vTint; flat varying vec4 vEye; varying vec3 vEyeAt;
vec4 pose(int i) { return texelFetch(uPose, ivec2(i, row), 0); }
/** A place on the skin: along = rings, a = angle from the back. */
void skin(float along, float a, out vec3 p, out vec3 n) {
  int i = int(clamp(along, 0., ${RINGS - 1}.)); float f = along - float(i); vec4 m = pose(${RING0} + i), q0 = pose(${RING0} + max(i - 1, 0)), q1 = pose(${RING0} + min(i + 1, ${RINGS - 1})); vec2 t = normalize(q0.xy - q1.xy), u = vec2(-t.y, t.x); float s = sin(a), c = cos(a), grow = (mix(q1.z, q1.w, abs(c)) - mix(q0.z, q0.w, abs(c))) / max(distance(q0.xy, q1.xy), 1e-4);
  if (f > 0.) m = mix(m, q1, f); vec2 k = normalize(vec2(c * max(m.z, .001), s * max(m.w, .001))); n = normalize(vec3(u * k.x, k.y) + vec3(t, 0.) * clamp(grow, -1.5, 1.5)); p = vec3(m.xy + u * c * m.w, s * m.z);
}
vec3 bP, bN;
void animal() {
  int code = int(iWho.x + .5), what = int(mod(iWho.y, 8.) + .5), me = int(part + .5); kind = code % 32; row = int(uBase + .5) + gl_InstanceID; vPart = part; vPage = (uFirst[kind] + float(code / 32)) * 4.; vTint = num(6).rgb; vEye = vec4(0.); vEyeAt = vec3(9.); vOpen = 1.; vAt = vec2(0.); bP = vec3(0.); bN = vec3(0., 1., 0.);
  vec4 A = pose(0); vShow = A.w; if (vShow <= 0. || (code / 32 == 7) != (me == 4)) { vShow = 0.; return; }
  vec4 B = pose(1), M = pose(2), C = pose(3); vec3 at = A.xyz, p = vec3(0.), n = bN; float yaw = B.x, fly = B.w, open_ = C.z;
  if (me == 4) { // the soft dark patch under what stands on the ground
    if (what != WALK && what != TRACK) { vShow = 0.; return; } vec2 slope = what == WALK ? iDo.xy : vec2(0.), d = vec2(cos(yaw), sin(yaw)); float r = distance(texelFetch(uBuild, ivec2(0, kind * ${ROWS}), 0).xy, texelFetch(uBuild, ivec2(13, kind * ${ROWS}), 0).xy) * .62; vAt = position.xy;
    vec2 q = vec2(position.x * r + M.x * .5, position.y * r * .48), o = vec2(q.x * d.x - q.y * d.y, q.x * d.y + q.y * d.x); float y = what == WALK ? iAt.y + dot(slope, at.xz - iAt.xz) : at.y; vShow *= .42 * (1. - smoothstep(.0, 1.2, at.y - y)); bP = vec3(at.x + o.x, y + .012 + dot(slope, o), at.z + o.y); return;
  }
  if (me == 2 || me == 3) {
    bool beast = kind > 13; int j = ${LEG0} + (abs(position.z) > 1.5 ? 6 : 0) + (position.z < 0. ? 3 : 0), joint = int(position.x + .5); vec4 H = pose(j), F = pose(j + 2); vec3 hip = H.xyz, foot = F.xyz; float thick = H.w; if (thick < 0. || (me == 3 && beast)) { vShow = 0.; return; }
    if (me == 2) { vec3 knee = pose(j + 1).xyz; p = joint == 0 ? hip : joint == 1 ? knee : foot; vec3 ax = normalize(joint == 0 ? hip - knee : joint == 1 ? hip - foot : knee - foot), u = normalize(cross(ax, vec3(0., 0., 1.))), v = cross(ax, u); n = u * cos(position.y) + v * sin(position.y); p += n * thick * (beast ? (joint == 0 ? 2.1 : joint == 1 ? 1.1 : 1.) : joint == 0 ? 1.9 : 1.); if (joint == 2 && !beast) p.y += .002; }
    else { bool back = joint == 3; float t = float(joint - 1) * .55 + (back ? 2.04 : 0.), reach = num(6).w; vec2 d = vec2(cos(t), sin(t)); int corner = int(position.y + .5); p = foot; if (F.w > 0.) p += corner == 2 ? vec3(d.x, 0., d.y) * reach * (back ? .5 : 1.) * F.w + vec3(0., .002, 0.) : vec3(-d.y, 0., d.x) * (corner == 0 ? -1. : 1.) * max(thick * 1.3, reach * (kind == 1 || (kind > 2 && kind < 7) || kind == 13 ? .2 : .07)) + vec3(0., thick + .002, 0.); }
  } else {
    // body, ear, or a wing at rest, along the flank, front edge down, the feathers' tips over the tail: all lie on the skin
    vec4 w = vec4(0.); int st = 0; float g = 0., u = position.y, side = position.z, along = position.x, a = position.y;
    if (me == 1) { st = int(position.x + .5); w = num(st); if (w.z <= 0.) { vShow = 0.; return; } g = float[5](0., .25, .45, .75, 1.)[st]; along = mix(7.35, w.w, pow(g, .85)); a = mix(mix(mix(2.05, 1.85, min(g * 2., 1.)), .55, smoothstep(.5, 1., g)), mix(.62, .1, smoothstep(0., .7, g)), u); vAt = vec2(g, u); vOpen = open_ < .5 ? 0. : 1. + num(7).z; }
    if (me == 5) { if (kind < 15) { vShow = 0.; return; } along = 3.1; a = .75; }
    skin(along, a, p, n);
    if (me == 1) {
      p += n * (.02 + .02 * sin(PI * u)) * w.z * (.5 + sin(PI * min(g + .2, 1.))); p.y += smoothstep(.6, 1., g) * .02 * w.z; p.z *= side; n.z *= side;
      if (open_ > 0.) { // spread, and beating
        vec4 W = pose(4); vec3 q = pose(5).xyz; float wrist = w.z * .45, reach = w.z * g, d1 = min(reach, wrist) * mix(1., .72, C.w), d2 = max(reach - wrist, 0.) * mix(1., .6, C.w), c = W.x + W.y, rise = W.z, lean = W.w, e = st > 2 ? c : W.x;
        q = q * vec3(1., 1., side) + vec3(0., d1 * sin(W.x) + d2 * sin(c), side * (d1 * cos(W.x) + d2 * cos(c) * (1. - .3 * rise))); q.x += w.x - w.y * u + .06 * w.z - rise * d2 * .55; q.y += (u - .3) * w.y * (lean - .12) - w.y * .12 * (2. * u - 1.) * (2. * u - 1.);
        float x = smoothstep(0., 1., open_); p = mix(p, q, x); n = normalize(mix(n, normalize(vec3((.5 - u) * .5 + lean * .6, cos(e), -side * sin(e))), x));
      }
    } else {
      if (me == 5) { float s = kind == 17 ? 2.6 : kind == 16 ? 1.4 : .62, k = position.x; p += vec3(k < .5 ? .012 : k < 1.5 ? -.014 : -.004, k > 1.5 ? .034 : -.004, k > 1.5 ? .008 : k > .5 ? .008 : -.004) * s; p.z *= side; n = vec3(.8, .3, .5 * side); vTint = kind == 17 ? vec3(.3, .2, .11) : kind == 16 ? vec3(.2, .18, .16) : vec3(.13, .11, .09); }
      else vAt = vec2(along / ${RINGS - 1}., a < PI ? a / PI : 2. - a / PI);
      // the head turned to the side; a pigeon's stays where it is while the body walks on, then jerks forward
      float v = 1. - smoothstep(3.5, 6.5, along); if (v > 0.) { float b = C.x * v * .9, c = cos(b), s = sin(b), x0 = pose(${RING0 + 5}).x; vec2 q = vec2(p.x - x0, p.z); p.x = x0 + q.x * c - q.y * s + C.y * v; p.z = q.x * s + q.y * c; q = n.xz; n.x = q.x * c - q.y * s; n.z = q.x * s + q.y * c; }
      if (me == 0 && uFine > 1.5) { vec3 q = pose(6).xyz; vEye = vec4(num(13).rgb, num(12).z); vEyeAt = vec3(p.xy - q.xy, along > 1.5 && along < 5.5 ? abs(p.z) - q.z : 9.); }
    }
  }
  // the whole of it: tipped over, leaning, turned, set in its place
  vec3 o = vec3(M.xy, 0.); p.yz += M.zw; float cp = cos(B.y), sp = sin(B.y), cr = cos(B.z), sr = sin(B.z), cy = cos(yaw), sy = sin(yaw); p -= o;
  p = vec3(p.x, p.y * cr - p.z * sr, p.y * sr + p.z * cr); n = vec3(n.x, n.y * cr - n.z * sr, n.y * sr + n.z * cr); p = vec3(p.x * cp - p.y * sp, p.x * sp + p.y * cp, p.z); n = vec3(n.x * cp - n.y * sp, n.x * sp + n.y * cp, n.z); p += o * vec3(1. - fly, 1., 1.);
  bP = at + vec3(p.x * cy - p.z * sy, p.y, p.x * sy + p.z * cy); bN = vec3(n.x * cy - n.z * sy, n.y, n.x * sy + n.z * cy);
}
`
