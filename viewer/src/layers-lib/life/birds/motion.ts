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
export const MOTION = /* glsl */`
#define STAND 0
#define WALK 1
#define SWIM 2
#define ROUND 3
#define WAY 4
#define TRACK 5
attribute vec4 iAt, iWho, iDo, iFly; attribute float part;
uniform sampler2D uBuild, uWays; uniform vec2 uClock; uniform float uPx, uAbout[6], uRough, uMinds[32]; uniform vec4 uFoot; uniform float uFootY, uFine; uniform float uFirst[32];
varying vec2 vAt; varying float vShow; flat varying float vPart, vPage, vOpen; flat varying vec3 vTint; flat varying vec4 vEye; varying vec3 vEyeAt;
int kind, own, flock; // of this animal
vec4 num(int i) { return texelFetch(uBuild, ivec2(i, kind * ${ROWS} + 3), 0); }
float h1(int a, int b) { uint h = uint(a) * 1597334677u ^ uint(b) * 3812015801u; h = (h ^ (h >> 15u)) * 2246822519u; h ^= h >> 13u; return float(h & 0xffffffu) / 16777216.; }
/** k rounds an hour: which one it is (0 .. k - 1), and how much of it has passed. */
float cyc(int k, float lead, float dt, out int n) {
  int s = int(uClock.x) * k, w = s / 3600; float r = float(s - w * 3600) / 3600. + (uClock.y + dt) * float(k) / 3600. + lead, f = floor(r);
  n = (w + int(f)) % k; if (n < 0) n += k; return r - f;
}
float turnTo(float a, float b, float k) { float d = mod(b - a + PI, 2. * PI) - PI; return a + d * k; }
vec2 dir(float a) { return vec2(cos(a), sin(a)); }
float pulse(float a, float b, float soft, float x) { return smoothstep(a - soft, a + soft, x) * (1. - smoothstep(b - soft, b + soft, x)); }
/** 1 while a slot of k an hour is one of the lucky share, eased by soft (share of a slot). */
float luck(int k, float share, int salt, float soft) { int n; float f = cyc(k, h1(own, salt), 0., n); return step(h1(own, n + salt * 5000), share) * smoothstep(0., soft, f) * (1. - smoothstep(1. - soft, 1., f)); }

// ---- the state of the animal in this frame
vec3 at; float yaw, pitch, roll, fly, open_, beat, head, look, tilt, went, pacing, duck, fan, legsOut, glideNow, sit;

/** Seconds into a flight off the ground, or below 0; its length, the loop and rounds. */
float flight(float speed, out float len, out float whole, out int loop) {
  vec4 e = num(12), u = num(13); int looks = int(e.w), n; float span = 3600. / e.w, f = cyc(looks, float(flock) / 512., 0., n) * span, most = floor(u.w * .5), likely = iFly.y, since = -9., rounds = 1.;
  loop = int(iDo.w); float late = h1(own, 3) * .8;
  if (iFly.x >= 0.) { since = mod(uClock.x + uClock.y - iFly.x + 1800., 3600.) - 1800.; rounds = iFly.y; loop = int(iFly.z); late *= .55; }
  else if (h1(flock, n * 7 + 1) < likely) { since = f - 8. - h1(flock, n * 7 + 2) * span * .35; rounds = 1. + floor(h1(flock, n * 7 + 3) * most); }
  if (loop > 32767) return -9.;
  float R = float[4](${RADII.map(r => r.toFixed(1)).join()})[(loop >> 5) & 3] * (1. + .06 * (h1(own, 4) - .5)); whole = rounds * 2. * PI * R; len = whole / speed + ${TAKEOFF}; return since - late;
}
/** The way through the air of birds that go round, from its middle; heading, lean and climb follow from how fast it changes. */
vec3 around() {
  int n, m; float idx = iFly.w, ka = iDo.w; bool tight = kind == 2 || kind == 10; int k = int(ka); float lead = tight ? 0. : kind == 0 ? -idx * .9 * ka / 3600. : h1(own, 5), rate = 2. * PI * ka / 3600.;
  float f = cyc(k, float(flock) / 512. + lead, 0., n) * 2. * PI, wide = 1., d1 = 0., d2 = 0.;
  if (kind == 12) { int q = int(180. + 90. * h1(own, 7)); float A = 2. * PI * cyc(k * 3, h1(own, 6), 0., m), B = 2. * PI * cyc(q, 0., 0., m), a = rate * 3., b = 2. * PI * float(q) / 3600.; wide = 1. + .3 * sin(A) * sin(B); d1 = .3 * (a * cos(A) * sin(B) + b * sin(A) * cos(B)); d2 = .3 * (2. * a * b * cos(A) * cos(B) - (a * a + b * b) * sin(A) * sin(B)); } // swallows jink
  else if (!tight) wide = 1. - .16 * h1(own, 6) + .1 * sin(2. * PI * cyc(41 + int(40. * h1(own, 7)), h1(own, 8), 0., m));
  mat2 turn = mat2(cos(iDo.z), sin(iDo.z), -sin(iDo.z), cos(iDo.z)); vec2 e = vec2(cos(f), sin(f)) * iDo.xy, e1 = vec2(-sin(f), cos(f)) * iDo.xy * rate, p = turn * e * wide, v = turn * (e1 * wide + e * d1), g = turn * (e * (d2 - rate * rate * wide) + 2. * e1 * d1);
  int up = kind == 12 ? 700 + int(500. * h1(own, 9)) : 60 + int(90. * h1(own, 9)); float s = kind == 12 ? .5 : 1.2, h = 2. * PI * cyc(up, h1(own, 10), 0., m), fast = max(length(v), .1); vec3 o = vec3(p.x, s * (1. + sin(h)), p.y);
  yaw = atan(v.y, v.x); pitch = atan(s * cos(h) * 2. * PI * float(up) / 3600., fast) * .7; roll = atan(dot(g, vec2(-v.y, v.x) / fast), 9.8);
  if (kind == 0) o += vec3(5. * (h1(own, 11) - .5), 7. * h1(own, 12), 5. * (h1(own, 13) - .5)) * (iWho.y > 31.5 ? 2.6 : 1.);
  if (tight) { // a flock: every bird keeps its place, and shifts it a little
    float r = kind == 2 ? 2.6 : 3.4; vec3 q = vec3(h1(own, 11), h1(own, 12), h1(own, 13)) * 2. - 1.; q.xz *= r; q.y = (q.y + 1.) * r * .45;
    float w = 2. * PI * cyc(200 + int(200. * h1(own, 14)), h1(own, 15), 0., m); o += q + .35 * vec3(cos(w), .6 * sin(w * 2.), sin(w));
  }
  return o;
}
/** Along a flyway, a smooth curve through its 64 points: the place, and heading, lean and climb. iWho.z = passes an hour, below 0 the other way. */
vec3 along() {
  int n, m, row = int(iDo.x); float k = iWho.z, s = cyc(int(abs(k)), iDo.y, 0., n); if (k < 0.) s = 1. - s; float g = s * 63.; int i = int(min(g, 62.)); float f = g - float(i);
  vec3 a = texelFetch(uWays, ivec2(max(i - 1, 0), row), 0).xyz, b = texelFetch(uWays, ivec2(i, row), 0).xyz, c = texelFetch(uWays, ivec2(i + 1, row), 0).xyz, d = texelFetch(uWays, ivec2(min(i + 2, 63), row), 0).xyz, e = 2. * a - 5. * b + 4. * c - d, h = 3. * b - a - 3. * c + d;
  vec3 p = .5 * (2. * b + (c - a) * f + e * f * f + h * f * f * f), v = (c - a + 2. * e * f + 3. * h * f * f) * sign(k); vec2 t = normalize(v.xz), side = vec2(-t.y, t.x); float w = 2. * PI * cyc(50 + int(60. * h1(own, 9)), h1(own, 10), 0., m);
  bool vee = kind == 3 || kind == 13; float gather = vee ? 1. : .45 + .55 * smoothstep(0., .12, 1. - s); p.xz += side * (iDo.z * gather + (vee ? .12 : 2.) * sin(w)); p.y += iDo.w * gather + (vee ? .08 : .9) * sin(w * 2. + 1.);
  yaw = atan(t.y, t.x) + (vee ? 0. : .12 * cos(w)); pitch = atan(v.y, length(v.xz)) * .7; roll = vee ? 0. : -.16 * sin(w * 3.); return p;
}
vec3 trackPoint(int row, float s, out vec2 t) { s = fract(s) * 32.; int i = int(s) % 32; vec3 a = texelFetch(uWays, ivec2(i, row), 0).xyz, b = texelFetch(uWays, ivec2((i + 1) % 32, row), 0).xyz, c = texelFetch(uWays, ivec2((i + 31) % 32, row), 0).xyz; t = mix(normalize(b.xz - c.xz), normalize(b.xz - a.xz), .5); vec3 d = texelFetch(uWays, ivec2((i + 2) % 32, row), 0).xyz; t = normalize(mix(b.xz - c.xz, d.xz - a.xz, fract(s))); return mix(a, b, fract(s)); }
vec2 spot(int n, float room, int k) { n = (n % k + k) % k; return dir(2. * PI * h1(own, n * 3 + 11)) * room * sqrt(h1(own, n * 3 + 12)); }

void live() {
  int what = int(mod(iWho.y, 8.) + .5), n; float mine = h1(own, 1); vec4 W = num(10), P = num(11), S = num(9); at = iAt.xyz; yaw = iWho.z; pitch = roll = fly = open_ = head = look = tilt = went = pacing = duck = fan = legsOut = glideNow = sit = 0.; beat = 1.;
  if (what <= SWIM) {
    float len, whole, since; int loop; since = flight(S.z, len, whole, loop); vec2 off = vec2(0.), slope = iDo.xy; float room = min(iDo.z, P.z), calm = 1.;
    if (what == WALK && room > .05) { // from spot to spot, with a stop at each
      int k = int(W.z), step_; float span = 3600. / W.z, f = cyc(k, h1(own, 2), 0., step_) * span; vec2 a = spot(step_ - 1, room, k), b = spot(step_, room, k), c = spot(step_ + 1, room, k); float d = length(c - b), t0 = .4 + h1(own, step_ * 3 + 13) * span * .3, dur = min(d / W.x, span - t0 - .25), g = clamp((f - t0) / dur, 0., 1.);
      off = mix(b, c, g); went = d * g; pacing = smoothstep(t0 - .02, t0 + .12, f) * (1. - smoothstep(t0 + dur - .12, t0 + dur + .02, f)); yaw = turnTo(atan(b.y - a.y, b.x - a.x), atan(c.y - b.y, c.x - b.x), smoothstep(t0 - .3, t0 + .15, f)); calm = 1. - pacing;
    }
    if (what == SWIM) {
      float t = 2. * PI * cyc(kind == 14 ? 20 : 34 + int(mine * 14.), h1(own, 2), 0., n), way = 2. * PI * h1(own, 6); vec2 e = room * .85 * vec2(cos(t), .55 * sin(t)), v = vec2(-sin(t), .55 * cos(t)); off = mat2(cos(way), sin(way), -sin(way), cos(way)) * e; v = mat2(cos(way), sin(way), -sin(way), cos(way)) * v; yaw = atan(v.y, v.x);
      at.y += .012 * sin(2. * PI * cyc(1500, mine, 0., n)) - num(7).w; pitch = .03 * sin(2. * PI * cyc(1300, mine, 0., n)); duck = -1.;
      if (kind == 4 || kind == 5) tilt = luck(300, .22, 21, .08); // tail up, head under
      if (kind == 6) { float d = luck(100, .4, 22, .03); at.y -= .5 * d; pitch -= .7 * d * (1. - d) * 4.; }
      if (kind == 14) { float f = cyc(80 + int(30. * mine), h1(own, 3), 0., n); at.y -= .42 * (1. - pulse(.04, .5, .03, f)) - .02 * sin(f * 60.); look = .9 * sin(f * 9. + mine * 6.); pitch = .12; }
    }
    // the walker comes near: they step aside, away from him, as far as there is room
    if (what != STAND && uFoot.z > 0. && abs(at.y - uFootY) < 2.5) { vec2 d = at.xz + off - uFoot.xy; float r = length(d), push = max(P.w - r, 0.) * uFoot.z; if (push > 0.) { vec2 to = off + d / max(r, .05) * push; float far = length(to), most = max(iDo.z, .01); if (far > most) to *= most / far; float moved = length(to - off); went += moved; pacing = max(pacing, smoothstep(.02, .1, moved) * step(.01, uFoot.w)); calm = 0.; yaw = turnTo(yaw, atan(d.y, d.x), smoothstep(0., .35, push)); off = to; } }
    at.xz += off; at.y += dot(slope, off) * step(float(what), 1.5);
    if (kind == 15) sit = calm * luck(450, .6, 40, .05);
    // what it does while it stands
    if (uFine > .5 || kind == 3 || kind == 13) {
    int k, looks = int(3600. / (kind == 1 || kind == 7 ? 2.6 : 1.3)); float turn = cyc(looks, h1(own, 7), 0., k); if (kind != 14) look = mix(h1(own, k + 100), h1(own, (k + 1) % looks + 100), smoothstep(.0, .1, turn)) * 1.7 - .85; look *= 1. - .7 * pacing;
    float slot = P.x; int pk = int(3600. / slot); if (kind == 3 || kind == 13 || kind == 4 || kind == 5) head = what == SWIM ? luck(pk, P.y * .25, 8, .12) : luck(pk, P.y, 8, .09) * (.94 + .06 * sin(2. * PI * cyc(7200, mine, 0., k))); else { float f = cyc(pk, h1(own, 8), 0., k); head = step(h1(own, k / 7 + 700), P.y * 1.6) * step(h1(own, k + 300), .7) * pulse(.3, .62, .12, f); }
    if (what == STAND && kind != 7) head *= .25; if (kind == 15) head *= 1. - sit; head *= calm; look *= 1. - head; }
    if (kind == 6 && what == STAND && h1(own, 9) < .45) { open_ = .999; glideNow = 1.; fan = .3; legsOut = 1.; } // wings out to dry
    // up, round and down again
    if (since > -.35 && since < len + 1.4) {
      float a0 = float(loop & 15) * PI / 8., side = 1. - 2. * float((loop >> 4) & 1), t = clamp(since, 0., len), R = whole / max(1., floor(whole / (2. * PI * float[4](${RADII.map(r => r.toFixed(1)).join()})[(loop >> 5) & 3]) + .5)) / (2. * PI), up = float(loop >> 7) * .5, lap = 2. * PI * R;
      float s = t < ${TAKEOFF} ? S.z * t * t / ${(2 * TAKEOFF).toFixed(1)} : t > len - ${TAKEOFF} ? whole - S.z * (len - t) * (len - t) / ${(2 * TAKEOFF).toFixed(1)} : S.z * (t - ${(TAKEOFF / 2).toFixed(2)}), a = s / R, in_ = clamp(s / (.3 * lap), 0., 1.), out_ = clamp((whole - s) / (.3 * lap), 0., 1.), pace = min(1., min(t, len - t) / ${TAKEOFF});
      vec2 f = dir(a0), r = vec2(-f.y, f.x) * side; at.xz += R * (sin(a) * f + (1. - cos(a)) * r); at.y += up * sin(PI / 2. * in_) * sin(PI / 2. * out_);
      float climb = up * PI / 2. / (.3 * lap) * (cos(PI / 2. * in_) * step(in_, .999) - cos(PI / 2. * out_) * step(out_, .999)), landing = smoothstep(len - 1.5, len - .25, since) * (1. - smoothstep(len, len + .35, since)), away = smoothstep(0., .16, since) * (1. - smoothstep(len - .05, len + .3, since));
      yaw = turnTo(yaw, a0 + side * a, smoothstep(-.3, .1, since) * (1. - smoothstep(len + .5, len + 1.2, since))); fly = smoothstep(0., .3, since) * (1. - smoothstep(len - .5, len + .15, since)); open_ = smoothstep(-.02, .16, since) * (1. - smoothstep(len + .02, len + .4, since));
      pitch = atan(climb) * .75 * away + .75 * landing + .35 * (1. - smoothstep(.3, 1.3, since)) * away; roll = side * atan(S.z * S.z * pace * pace / (9.8 * R)) * away; fan = landing + .6 * (1. - smoothstep(.2, 1.2, since)) * away; legsOut = max(landing, 1. - smoothstep(.1, .5, since)); duck = max(duck, 0.) + pulse(-.22, -.02, .08, since) + .6 * pulse(len, len + .2, .08, since);
      float rest = 1. - max(smoothstep(len - .25, len + .3, since), 0.), g = pulse(len - 4., len - 1.6, .35, since); beat = (1.25 - .25 * smoothstep(.8, 2., since) + .3 * landing) * open_ * mix(rest, 1., .15); glideNow = max(g, 1. - rest); head *= 1. - open_; look *= 1. - fly; pacing *= 1. - fly; tilt = 0.; if (what == SWIM) at.y += num(7).w * smoothstep(0., .4, since) * (1. - smoothstep(len - .3, len, since));
    }
  } else if (what == TRACK) {
    int row = int(iDo.x), k = int(iWho.z); float f = cyc(k, 0., 0., n), stops = kind == 16 ? 4. : 0.; vec2 t; if (stops > 0.) { pacing = smoothstep(.02, .3, 1. - cos(2. * PI * stops * f)); f -= sin(2. * PI * stops * f) / (2. * PI * stops); } else pacing = 1.;
    at += trackPoint(row, f, t); yaw = atan(t.y, t.x); went = f * iDo.y; head = kind == 16 ? (1. - pacing) * .9 : .25 * luck(200, .4, 8, .1); look = (1. - head) * .5 * sin(2. * PI * cyc(500, mine, 0., n));
  } else {
    at += what == ROUND ? around() : along(); fly = open_ = 1.; float bend = abs(roll); fan = kind == 8 || kind == 9 ? 1. : .4 * smoothstep(.2, .6, bend);
    vec4 F = num(8); int k; float f = cyc(int(3600. / (kind == 12 || kind == 10 || kind == 11 ? .9 : kind == 8 || kind == 9 ? 14. : 5.)), h1(own, 16), 0., k), share = F.w * (.6 + .8 * h1(own, k + 900)); if (what == WAY) share *= .5; glideNow = F.w > .9 ? 1. - step(h1(own, k + 800), .3) * pulse(.3, .5, .04, f) : smoothstep(0., .1, f) * (1. - smoothstep(share - .1, share, f)); // soaring: a few beats now and then
  }
}
// ---- the body
vec4 ring(int i) {
  float k = max(fly, sit); int row = kind * ${ROWS}; vec4 c = vec4(0.);
  if (k < 1.) { c = texelFetch(uBuild, ivec2(i, row), 0); if (head > 0.) { vec4 a = c, p = texelFetch(uBuild, ivec2(i, row + 2), 0); c = mix(a, p, head); if (i < 8) { vec2 a8 = texelFetch(uBuild, ivec2(8, row), 0).xy, p8 = texelFetch(uBuild, ivec2(8, row + 2), 0).xy, d = mix(a.xy - a8, p.xy - p8, head); c.xy = mix(a8, p8, head) + d * mix(length(a.xy - a8), length(p.xy - p8), head) / max(length(d), 1e-4); } } }
  if (k > 0.) c = mix(c, texelFetch(uBuild, ivec2(i, row + 1), 0), k); if (i > 11 && kind < 14) c.z *= 1. + fan * (i == 13 ? .7 : .25); return c;
}
/** A place on the skin: along = rings, a = angle from the back. */
void skin(float along, float a, float out_, out vec3 p, out vec3 n) {
  int i = int(clamp(along, 0., ${RINGS - 1}.)); float f = along - float(i); vec4 m = ring(i), q0 = ring(max(i - 1, 0)), q1 = ring(min(i + 1, ${RINGS - 1})); vec2 t = normalize(q0.xy - q1.xy), u = vec2(-t.y, t.x); float grow = (mix(q1.z, q1.w, abs(cos(a))) - mix(q0.z, q0.w, abs(cos(a)))) / max(distance(q0.xy, q1.xy), 1e-4);
  if (f > 0.) m = mix(m, q1, f); float s = sin(a), c = cos(a); vec2 k = normalize(vec2(c * max(m.z, .001), s * max(m.w, .001))); n = normalize(vec3(u * k.x, k.y) + vec3(t, 0.) * clamp(grow, -1.5, 1.5)); p = vec3(m.xy + u * c * m.w, s * m.z) + vec3(u * k.x, k.y) * out_;
}
/** Head turned to the side; a pigeon's head stays where it is while the body walks on, then jerks forward. */
void nod(inout vec3 p, inout vec3 n, float along, float stride) {
  float w = 1. - smoothstep(3.5, 6.5, along); if (w <= 0.) return; vec4 o = ring(5); float a = look * w * .9, c = cos(a), s = sin(a); vec2 q = vec2(p.x - o.x, p.z); p.x = o.x + q.x * c - q.y * s; p.z = q.x * s + q.y * c; q = n.xz; n.x = q.x * c - q.y * s; n.z = q.x * s + q.y * c;
  float f = fract(2. * went / stride); p.x += num(9).w * w * pacing * (f < .7 ? 1. - 2. * f / .7 : 2. * (f - .7) / .3 - 1.);
}
void wing(int st, float u, float side, out vec3 p, out vec3 n) {
  vec4 w = texelFetch(uBuild, ivec2(st, kind * ${ROWS} + 3), 0); float along = float[5](0., .25, .45, .75, 1.)[st]; p = vec3(0.); n = vec3(0., 1., 0.);
  if (open_ > 0.) {
  float reach = w.z * along, wrist = w.z * .45, d1 = min(reach, wrist), d2 = max(reach - wrist, 0.); vec4 F = num(8), S = num(9); int k; vec3 q, m; skin(7.6, 1.15, 0., q, m);
  float v = (1. + .08 * (h1(own, 17) - .5)), t = 2. * PI * cyc(int(F.x * v), h1(own, 18), 0., k), mid = (F.y - F.z) * .5, amp = (F.y + F.z) * .5 * beat, live_ = 1. - glideNow;
  float a = mix(S.x, mid + amp * cos(t), live_), rise = live_ * beat * max(0., sin(t + PI)), b = mix(S.y, .32 * amp * cos(t + 1.5) - .15 - .55 * rise, live_); // the hand follows the arm, and folds a little on the way up
  if (glideNow > .99 && kind == 6 && fly < .01) { a = .2; b = -.75; d1 *= .72; d2 *= .6; }
  float c = a + b, lean = live_ * beat * sin(t) * .5; q.y -= .25 * ring(8).w; p = q * vec3(1., 1., side) + vec3(0., d1 * sin(a) + d2 * sin(c), side * (d1 * cos(a) + d2 * cos(c) * (1. - .3 * rise)));
  p.x += w.x - w.y * u + .06 * w.z - rise * d2 * .55; p.y += (u - .3) * w.y * (lean - .12) - w.y * .12 * (2. * u - 1.) * (2. * u - 1.); float e = st > 2 ? c : a; n = normalize(vec3((.5 - u) * .5 + lean * .6, cos(e), -side * sin(e)));
  }
  if (open_ < 1.) { // at rest: along the flank, front edge down, the feathers' tips over the tail
    float g = along, low = mix(mix(2.05, 1.85, min(g * 2., 1.)), .55, smoothstep(.5, 1., g)), top = mix(.62, .1, smoothstep(0., .7, g)); vec3 r, o; skin(mix(7.35, w.w, pow(g, .85)), mix(low, top, u), .0, r, o); float L = ring(3).y; r += o * (.02 + .02 * sin(PI * u)) * w.z * (.5 + sin(PI * min(g + .2, 1.))); r.y += smoothstep(.6, 1., g) * .02 * w.z; r.z *= side; o.z *= side; float x = smoothstep(0., 1., open_); p = mix(r, p, x); n = normalize(mix(o, n, x));
  }
}
void leg(int joint, float a, float side, bool toe, int which, int corner, out vec3 p, out vec3 n) {
  vec4 L = num(5), M = num(7), W = num(10); bool hind = abs(side) > 1.5, beast = kind > 13; float s = sign(side), stride = W.y, thick = L.w, lead = beast ? (kind == 15 ? (hind ? .5 : 0.) + (s > 0. ? .07 : 0.) : kind == 16 ? (hind ? 0. : .25) + (s > 0. ? .5 : 0.) : (hind == (s > 0.)) ? .5 : 0.) : s > 0. ? .5 : 0.;
  float f = fract(went / stride + lead), sw = clamp((f - .6) / .4, 0., 1.); vec3 foot = vec3((f < .6 ? .3 - f : -.3 + .6 * sw * sw * (3. - 2. * sw)) * stride * pacing, stride * .16 * sin(PI * sw) * pacing, s * L.z), hip = vec3(L.x, L.y, s * L.z * .8);
  if (beast) { hip.x = hind ? M.x : L.x; vec4 r = ring(hind ? 8 : 5); hip.y = r.y - .2 * r.w; hip.x = mix(hip.x, r.x, sit); foot.x += hip.x; if (sit > .5) foot = hind ? vec3(hip.x + .03, 0., s * L.z) : vec3(r.x + .035, r.y - .035, s * .012); } else { foot.x += .02 * L.y / .13; }
  if (W.w > 0. && !beast && pacing > 0.) { foot.x = .02; foot.y = 0.; }
  vec3 knee = mix(hip, foot, .5) + vec3(beast ? (hind ? -.16 : .05) * hip.y : -.16 * L.y, 0., 0.);
  if (!beast && fly > 0.) { float k = fly * (1. - legsOut); vec4 r = ring(10); hip = mix(hip, vec3(r.x, r.y - r.w * .4, hip.z), fly); vec3 up_ = M.y > .5 ? vec3(-L.y * 1.02, .03, 0.) : vec3(-L.y * .25, r.w * .2, 0.), down = vec3(.25, -.85, 0.) * L.y; foot = hip + mix(down, up_, k); knee = mix(hip, foot, .5) + vec3(-.12, 0., 0.) * L.y * (1. - k); if (M.y < .5) thick *= 1. - .95 * k; }
  if (!toe) { p = joint == 0 ? hip : joint == 1 ? knee : foot; vec3 ax = normalize(joint == 0 ? hip - knee : joint == 1 ? hip - foot : knee - foot), u = normalize(cross(ax, vec3(0., 0., 1.))), v = cross(ax, u); n = u * cos(a) + v * sin(a); p += n * thick * (beast ? (joint == 0 ? 2.1 : joint == 1 ? 1.1 : 1.) : joint == 0 ? 1.9 : 1.); if (joint == 2 && !beast) p.y += .002; }
  else { float t = float(which - 1) * .55 + (which == 3 ? 2.04 : 0.), len = num(6).w * (which == 3 ? .5 : 1.); vec2 d = dir(t); vec3 e = vec3(d.x, 0., d.y), w = vec3(-d.y, 0., d.x); if (corner == 2) p = foot + e * len * (1. - .6 * fly) + vec3(0., .002, 0.); else p = foot + w * (corner == 0 ? -1. : 1.) * max(thick * 1.3, num(6).w * (kind == 1 || (kind > 2 && kind < 7) || kind == 13 ? .2 : .07)) + vec3(0., thick + .002, 0.); n = vec3(0., 1., 0.); if (fly > .5 && legsOut < .5) p = foot; }
}
vec3 bP, bN;
/** Bad weather: fewer about, the highest are the first to come down; those that sit stay, ducks do not mind, and crows go to the roost all the same. The same in birds.ts. */
float stays(int what, int when) {
  if (uRough <= 0. || what == WAY || (kind == 0 && when > 0)) return 1.; bool small = kind > 9 && kind != 13; float share = 1. - uRough * uMinds[kind] * (what == ROUND || small ? 1. : what == STAND ? 0. : .6), mine = what == ROUND ? .7 * iFly.z + .3 * h1(own, 20) : h1(own, 20);
  return clamp((share * 1.04 - mine) / .04, 0., 1.);
}
void animal() {
  int code = int(iWho.x + .5), what = int(mod(iWho.y, 8.) + .5), when = int(iWho.y / 8.), me = int(part + .5); kind = code % 32; own = int(iAt.w + .5); flock = int(iWho.w + .5); vPart = part; vPage = (uFirst[kind] + float(code / 32)) * 4.; vTint = num(6).rgb; vEye = vec4(0.); vEyeAt = vec3(9.); vOpen = 1.; vAt = vec2(0.); bN = vec3(0., 1., 0.);
  float there = clamp((uAbout[when] * 1.04 - h1(own, 19)) / .04, 0., 1.) * stays(what, when); bP = vec3(0.); vShow = 0.; if (there <= 0. || (code / 32 == 7) != (me == 4)) return;
  live(); vec4 w0 = texelFetch(uBuild, ivec2(0, kind * ${ROWS} + 3), 0); vec4 head0 = texelFetch(uBuild, ivec2(0, kind * ${ROWS}), 0), tail0 = texelFetch(uBuild, ivec2(13, kind * ${ROWS}), 0); vec3 eye = (modelMatrix * vec4(at, 1.)).xyz - cameraPosition; float size = max(length(head0.xy - tail0.xy) * (kind == 15 ? 1.4 : 1.), w0.z * 2. * open_);
  vShow = there * smoothstep(2., 2.9, size / (length(eye) * uPx)); if (vShow <= .004) { vShow = 0.; return; }
  vec3 p, n = vec3(0., 1., 0.); vec4 mid = ring(9); float stride = num(10).y;
  if (me == 0) { float a = position.y; skin(position.x, a, 0., p, n); nod(p, n, position.x, stride); vAt = vec2(position.x / ${RINGS - 1}., a < PI ? a / PI : 2. - a / PI); if (uFine > 1.5) { vec4 e = num(12); vec3 q, m; skin(e.x, e.y * PI, 0., q, m); nod(q, m, e.x, stride); q.z = abs(q.z); vEye = vec4(num(13).rgb, e.z); vEyeAt = vec3(p.xy - q.xy, position.x > 1.5 && position.x < 5.5 ? abs(p.z) - q.z : 9.); } }
  else if (me == 1) { if (w0.z <= 0.) return; int st = int(position.x + .5); wing(st, position.y, position.z, p, n); vAt = vec2(float[5](0., .25, .45, .75, 1.)[st], position.y); vOpen = open_ < .5 ? 0. : 1. + num(7).z; }
  else if (me == 2 || me == 3) { if (num(5).w <= 0. || (kind < 14 && abs(position.z) > 1.5) || (what == SWIM && fly < .3) || (me == 3 && kind > 13)) return; leg(int(position.x + .5), position.y, position.z, me == 3, int(position.x + .5), int(position.y + .5), p, n); }
  else if (me == 5) { if (kind < 15) return; vec3 m; float s = kind == 17 ? 2.6 : kind == 16 ? 1.4 : .62, k = position.x; skin(3.1, .75, 0., p, m); p += vec3(k < .5 ? .012 : k < 1.5 ? -.014 : -.004, k > 1.5 ? .034 : -.004, k > 1.5 ? .008 : k > .5 ? .008 : -.004) * s; p.z *= position.z; n = vec3(.8, .3, .5 * position.z); nod(p, n, 3., stride); vTint = kind == 17 ? vec3(.3, .2, .11) : kind == 16 ? vec3(.2, .18, .16) : vec3(.13, .11, .09); }
  if (me == 4) { // the soft dark patch under what stands on the ground
    if (what != WALK && what != TRACK) return; float r = length(head0.xy - tail0.xy) * .62; vAt = position.xy; vec2 d = dir(yaw), q = vec2(position.x * r + mid.x * .5, position.y * r * .48), o = vec2(q.x * d.x - q.y * d.y, q.x * d.y + q.y * d.x); vec3 g = at; float up = 0.; vec2 base = iAt.xz; if (what == WALK) { g.y = iAt.y + dot(iDo.xy, at.xz - base); up = at.y - g.y; }
    vShow *= .42 * (1. - smoothstep(.0, 1.2, up)); bP = g + vec3(o.x, .012 + (what == WALK ? dot(iDo.xy, o) : 0.), o.y); return;
  }
  // the whole of it: tipped over, leaning, turned, set in its place
  p.y -= max(duck, 0.) * .13 * mid.y; if (num(10).w > 0.) p.y += num(10).w * abs(sin(PI * went / stride)) * pacing; else p.y += .004 * stride / .2 * sin(4. * PI * went / stride) * pacing; if (kind < 14) p.z += .035 * mid.y * sin(2. * PI * went / stride) * pacing;
  if (tilt > 0.) { pitch -= 1.35 * tilt; p.y -= .03 * tilt; } if (open_ > .5 && what != SWIM) { int k; vec4 F = num(8); p.y -= .05 * w0.z * beat * (1. - glideNow) * cos(2. * PI * cyc(int(F.x * (1. + .08 * (h1(own, 17) - .5))), h1(own, 18), 0., k)); }
  vec3 o = vec3(mid.x, mid.y, 0.); float cp = cos(pitch), sp = sin(pitch), cr = cos(roll), sr = sin(roll), cy = cos(yaw), sy = sin(yaw); p -= o;
  p = vec3(p.x, p.y * cr - p.z * sr, p.y * sr + p.z * cr); n = vec3(n.x, n.y * cr - n.z * sr, n.y * sr + n.z * cr); p = vec3(p.x * cp - p.y * sp, p.x * sp + p.y * cp, p.z); n = vec3(n.x * cp - n.y * sp, n.x * sp + n.y * cp, n.z); p += o * vec3(1. - fly, 1., 1.);
  bP = at + vec3(p.x * cy - p.z * sy, p.y, p.x * sy + p.z * cy); bN = vec3(n.x * cy - n.z * sy, n.y, n.x * sy + n.z * cy);
}
`
