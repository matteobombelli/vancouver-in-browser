import { POSE } from '../host'
import { ROW } from '../state'
import { BONE } from './build'
import { TEXELS } from './looks'
import { COLUMNS, CORNERS, WIDE } from './pack'
/** GLSL that puts one corner of a vehicle where it belongs. Needs fleet.u, uKit and uJoints (the picture of all models, and the row in it that describes the kinds: pack.ts), uLooks (looks.ts), uDayTime.
 *  An instance is one piece of a model: aPiece = slot | far shape << 12 | piece << 13; position.x = which of its corners.
 *  Columns of that row, by kind: 0 (two wheels?, someone drives?, bus?, car?), 1-6 axles (x, y, z, radius), 7 fork (rake, y, z), 8 its wheel, 9 (half width of the bus inside), 10 crank (length, y, z), 13 (thigh, hip y, z, shin),
 *  19 (how far doors slide), 21 bellows (z of the head's end, of the tail's front), 22 and 23 wipers (x, y, z of the ends about which they swing; w: which way is up the windscreen, y and z), 24 drum (y, z, tilt), 25 (width, length, height, how dark its shadow), 26 lamps in front, 27 behind (x, y, z), 28 blue lights (x, y, z), 29 edges of the doors, 30 the driver's head, 31 inside of a bus (front, back, floor, ceiling). */
export const JOINTS = /* glsl */`
uniform highp usampler2D uKit; uniform highp sampler2D uLooks; uniform int uJoints;
vec4 joint(int kind, int column) { return uintBitsToFloat(texelFetch(uKit, ivec2(kind * ${COLUMNS} + column, uJoints), 0)); }
vec4 looks(int slot, int texel) { return texelFetch(uLooks, ivec2((slot & ${ROW - 1}) * ${TEXELS} + texel, slot / ${ROW}), 0); }
/** Coming into being, far away only: grows for a second and a half. */
float born(vec3 at) { return mix(1., smoothstep(0., 1.5, mod(uDayTime - lifeLook.w + 3600., 3600.)), smoothstep(200., 250., distance(cameraPosition, at))); }
`
export const PLACE = /* glsl */`
in int aPiece; uniform float uDayTime, uReach, uRain, uSnow;
${POSE}${JOINTS}
int ownSlot, ownKind, ownPart, ownMore; bool ownFar; vec3 ownAt /* in the vehicle's own space */, ownAll /* in the world */, ownNormal, ownColour; vec4 ownLean, ownThings; float ownSpin;
vec3 paintOf(float packed) { int c = int(packed); vec3 s = vec3(c >> 16, c >> 8 & 255, c & 255) / 255.; return mix(s / 12.92, pow((s + .055) / 1.055, vec3(2.4)), step(.04045, s)); }
vec2 swing(vec2 v, float a) { float c = cos(a), s = sin(a); return vec2(v.x * c - v.y * s, v.x * s + v.y * c); } // (y, z) about +x, (x, y) about +z
vec3 about(vec3 v, vec3 axis, float a) { float c = cos(a), s = sin(a); return v * c + cross(axis, v) * s + axis * dot(axis, v) * (1. - c); }
#define RAMP_(a, b, x) clamp(((x) - (a)) / ((b) - (a)), 0., 1.)
void vehicle() {
  ownSlot = aPiece & 4095; ownFar = (aPiece & 4096) != 0; int i = (aPiece >> 13) * ${CORNERS} + int(position.x + .5); pose(ownSlot);
  uvec4 w = texelFetch(uKit, ivec2(i % ${WIDE}, i / ${WIDE}), 0); ownKind = int(lifeLook.x + .5);
  vec3 p = vec3(w.x & 65535u, w.x >> 16, w.y & 65535u) / vec3(2048., 4096., 2048.) - vec3(16., 2., 16.); vec2 o = vec2(w.z & 65535u, w.z >> 16) / 65535. * 2. - 1.;
  vec3 n = vec3(o, 1. - abs(o.x) - abs(o.y)); if (n.z < 0.) n.xy = (1. - abs(n.yx)) * vec2(n.x < 0. ? -1. : 1., n.y < 0. ? -1. : 1.); n = normalize(n);
  ownPart = int(w.y >> 16 & 255u); int bone = int(w.y >> 24); ownMore = int(w.w >> 24);
  vec3 c = vec3(w.w & 255u, w.w >> 8 & 255u, w.w >> 16 & 255u) / 255.; ownColour = mix(c / 12.92, pow((c + .055) / 1.055, vec3(2.4)), step(.04045, c));
  vec4 kind = joint(ownKind, 0); ownThings = looks(ownSlot, 2); ownLean = mix(looks(ownSlot, 0), looks(ownSlot, 1), uLifeMix); float open = mix(ownThings.x, ownThings.y, uLifeMix); ownSpin = 0.;
  bool two = kind.x > .5, rolls = bone >= 1 && bone <= 6 || bone == ${BONE.forkWheel};
  // two turns, one after the other, each about an axis through a point: a wheel spins, then it steers. Which ones is all that differs from bone to bone; turned on the spot each, this was a third longer
  bool drum = bone == ${BONE.drum}, wipes = bone == ${BONE.wiper} || bone == ${BONE.wiper2}; vec3 ax = vec3(1., 0., 0.), at = vec3(0.), ax2 = vec3(0., 1., 0.), at2 = at, by = at; float a1 = 0., a2 = 0.;
  vec4 j = joint(ownKind, rolls ? bone : bone == ${BONE.crank} ? 10 : drum ? 24 : bone == ${BONE.wiper} ? 22 : 23);
  if (rolls) { at = j.xyz; a1 = -lifeWay / j.w; ownSpin = RAMP_(.7, .62, length(p.yz - at.yz) / j.w); at2 = at; if (bone <= 2) a2 = ownLean.x; }
  if (bone == ${BONE.fork} || bone == ${BONE.forkWheel}) { vec4 f = joint(ownKind, 7); ax2 = vec3(0., cos(f.x), sin(f.x)); at2 = vec3(0., f.yz); a2 = ownLean.x * .8; }
  if (bone == ${BONE.crank}) { at = vec3(0., j.yz); a1 = -ownLean.w; }
  if (drum) { ax = vec3(0., 0., 1.); a1 = uDayTime * .9 + lifeLook.y; ax2 = vec3(1., 0., 0.); a2 = -j.z; by = vec3(0., j.xy); }
  if (wipes) { // now and then in drizzle, then without a stop, then fast; those a model does not have of its own are only there in the rain
    float much = uRain + uSnow * .5, beat = much < .1 ? 5. : much < .5 ? 1.7 : 1., when = mod(uDayTime + lifeLook.y * .618, beat) / min(beat, 1.3), turn = min(when, 1.) * 6.2831853;
    if (much >= .02) a1 = kind.z < .5 ? .875 - .875 * cos(turn) : .68 * sin(turn) * (bone == ${BONE.wiper} ? 1. : -1.); // side by side; in buses one against the other
    ax = vec3(0., -joint(ownKind, 23).w, joint(ownKind, 22).w); at = j.xyz; if (a1 != 0.) by = ax * -.02; else if (ownMore > 0 && much < .02) p = at; }
  p = about(p - at, ax, a1) + at - at2; n = about(about(n, ax, a1), ax2, a2); p = about(p, ax2, a2) + at2 + by;
  if (bone > ${BONE.crank} && bone <= ${BONE.foot + 1}) { // the pedals, and legs that reach for them: two bones each, bent at the knee. All worked out together and one of them taken: ifs within ifs took three times as long to compile
    vec4 crank = joint(ownKind, 10), hip = joint(ownKind, 13); float side = bone % 2 == 1 ? -1. : 1., down = side < 0. ? open : 0.; // odd = left; standing: the left foot on the ground
    bool foot = bone >= ${BONE.foot}, shin = bone >= ${BONE.shin}, pedals = bone <= ${BONE.pedal + 1};
    vec2 pedal = crank.yz + swing(vec2(side * crank.x, 0.), -ownLean.w), ankle = mix(pedal + vec2(.095, .06), vec2(.1, hip.z - .12), down), d = ankle - hip.yz; float long_ = length(d), far = min(long_, hip.x + hip.w - .004);
    float c = clamp((hip.x * hip.x + far * far - hip.w * hip.w) / (2. * hip.x * far), -1., 1.); d /= long_; vec2 up = d * c + vec2(-d.y, d.x) * sqrt(1. - c * c), knee = hip.yz + up * hip.x; // the knee points forward
    vec2 along = foot ? vec2(-1., 0.) : shin ? normalize(ankle - knee) : up, from = foot ? ankle : shin ? knee : hip.yz, fore = vec2(along.y, -along.x);
    float out_ = down * side * (foot ? .16 : shin ? .06 - p.y * .23 : -p.y * .14);
    p = pedals ? vec3(p.x, p.yz + pedal) : vec3(p.x + out_, from - along * p.y + fore * p.z); n = pedals ? n : vec3(n.x, - along * n.y + fore * n.z);
  }
  if (bone == ${BONE.fore} || bone == ${BONE.aft}) { p.x += .07 * smoothstep(0., .18, open); p.z += (bone == ${BONE.fore} ? -1. : 1.) * joint(ownKind, 19).x * smoothstep(.12, 1., open); }
  ownAt = p; int wears = int(ownThings.z) / 32; // what only some wear shrinks away; so does what is no part of the far shape
  if (two && ownMore > 0 && ownMore < 6 && (wears >> ownMore & 1) == 0) p = ownAt = vec3(0., .4, 0.);
  if (kind.w > .5) p.y *= looks(ownSlot, 4).w;
  float roll = two || !rolls ? ownLean.y : 0., pitch = two || rolls ? 0. : ownLean.z, low = two ? 0. : .35; // on two wheels it leans about the ground, on four the body sways above them
  p.y -= low; p.xy = swing(p.xy, roll); n.xy = swing(n.xy, roll); p.yz = swing(p.yz, pitch); n.yz = swing(n.yz, pitch); p.y += low;
  float size = born(lifeAt) * (1. - smoothstep(uReach * .88, uReach, distance(cameraPosition, lifeAt) * (two ? 2.2 : 1.)));
  ownAll = lifeTurn * (p * size) + lifeAt; ownNormal = lifeTurn * n;
  if (bone == ${BONE.bellows}) { // stretched between the end of the front section and the front of this one
    vec4 b = joint(ownKind, 21); float t = p.z; vec3 back = lifeTurn * vec3(p.xy, b.y) + lifeAt; vec3 own = lifeTurn * n; vec4 mine = lifeLook; vec3 at = lifeAt; mat3 turned = lifeTurn; float way = lifeWay, speed = lifeSpeed; int bits = lifeBits;
    pose(int(mine.z + .5)); ownAll = mix(lifeTurn * vec3(p.xy, b.x) + lifeAt, back, t); ownNormal = normalize(mix(lifeTurn * n, own, t)); lifeLook = mine; lifeAt = at; lifeTurn = turned; lifeWay = way; lifeSpeed = speed; lifeBits = bits; ownAt.z = -99.;
  }
}
`
