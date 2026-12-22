// Opaque blades and leaves on the standard material, so lights, shadows, fog and the street lamps work as on the ground under them.
import { BufferAttribute, DoubleSide, InstancedBufferGeometry, MeshStandardMaterial } from 'three'
import { day, share } from '../../core/day'
import { classUniforms } from '../ground/classes'
import { KINDS } from '../ground/detail'

/** Tufts thin out past D0 metres (plants past P0) and the ones left widen; everything shrinks away by FAR. */
export const D0 = 5, P0 = 18, FAR = 40
/** Share of the usual reach, from core/quality.ts; layers/grass.ts keeps it up to date. */
export const range = { value: 1 }
/** a tuft is kept while its rank is below (D / distance) ^ FALL */
export const FALL = 1.8
export const BLADES = 6, LEAVES = 18

/** One triangle a blade. position: x = corner 0..2, y = which blade */
export function tuftGeometry() {
  const g = new InstancedBufferGeometry(), p: number[] = []
  for (let b = 0; b < BLADES; b++) for (let c = 0; c < 3; c++) p.push(c, b, 0)
  g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3)); g.setIndex([...Array(BLADES * 3).keys()])
  g.setAttribute('normal', new BufferAttribute(new Float32Array(p.length), 3)) // unused, but without one three shades flat
  return g
}
/** position: x, y = corner of a leaf (-1..1), z = which leaf */
export function plantGeometry() {
  const g = new InstancedBufferGeometry(), p: number[] = [], ix: number[] = []
  for (let b = 0; b < LEAVES; b++) { p.push(-1, 0, b, 0, -1, b, 1, 0, b, 0, 1, b); ix.push(b * 4, b * 4 + 1, b * 4 + 2, b * 4, b * 4 + 2, b * 4 + 3) }
  g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3)); g.setIndex(ix)
  g.setAttribute('normal', new BufferAttribute(new Float32Array(p.length), 3)) // unused, but without one three shades flat
  return g
}
/** What may grow on each kind of ground as drawn: 2 blades, 1 plants and fallen leaves only, 0 nothing. Blades take the ground's own colour from the same table. */
const GROWS: Record<string, number> = { yard: 2, grass: 2, boulevard: 2, lawn: 2, rough: 2, wood: 2, bed: 1, mulch: 1, dirt: 1 }
const linear = (v: number) => (((v / 255 + .055) / 1.055) ** 2.4).toFixed(4)
const PARS = /* glsl */`
uniform mediump sampler2D uClass, uWeather; uniform vec2 uLeaf[4];
const vec4 ground[${KINDS.length}] = vec4[${KINDS.length}](${KINDS.map(([k, r, g, b]) => `vec4(${linear(r)}, ${linear(g)}, ${linear(b)}, ${GROWS[k] ?? 0}.)`).join(', ')});
/** colour of the ground at p, and what may grow there; c where its class is not loaded */
vec4 groundAt(vec2 p, vec3 c) {
  vec2 l = floor(p / 500.), h = mod(l, 2.); if (uLeaf[int(h.x + 2. * h.y)] != l) return vec4(c, 2.);
  int k = int(texelFetch(uClass, ivec2(mod(floor(p * 4.), 4000.)), 0).r * 255. + .5); if (k >= ${KINDS.length}) return vec4(c, 0.);
  return ground[k] * vec4(vec3(pow(1. + (textureLod(uWeather, p / 1000., 0.).r * 255. - 128.) / 400., 2.2)), 1.);
}
attribute vec4 aPos, aCol;          // x, y, z, thinning rank; ground colour (sRGB), level
uniform float uDayTime, uRange;
varying vec3 vBlade; varying vec4 vTint; // albedo; rgb unused, a = how much light can come through
float gHash(vec2 p) { vec3 q = fract(p.xyx * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float gNoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(gHash(i), gHash(i + vec2(1, 0)), f.x), mix(gHash(i + vec2(0, 1)), gHash(i + 1.), f.x), f.y) - .5; }
vec4 rnd(vec2 p, float s) { return fract(sin(vec4(dot(p, vec2(12.9898, 78.233)), dot(p, vec2(39.346, 11.135)), dot(p, vec2(73.156, 52.235)), dot(p, vec2(27.17, 94.61))) + s * 17.31) * 43758.5453); }
/** how much of its size a tuft has: shrinks to nothing as the thinning passes its rank and towards the end of the range */
float grown(float d, float D, out float wider) {
  float keep = min(1., pow(D / d, ${FALL.toFixed(2)})); wider = min(inversesqrt(keep), 4.);
  return clamp((keep - aPos.w) / (.3 * keep), 0., 1.) * (1. - smoothstep(${FAR - 13}., ${FAR}., d / uRange));
}
/** slow gusts: metres the tips move */
vec2 wind(vec2 at, float ph) {
  float gust = .5 + gNoise(at * .12 - uDayTime * vec2(.35, .2));
  return vec2(1., .6) * gust * (.008 + .012 * sin(uDayTime * 2.3 + ph * 6.3 + at.x * .7));
}
/** the ground shader's own light and dark patches (gLawn in ground/detail.ts) */
vec3 patches(vec2 p) { float a = gNoise(p * .23), b = gNoise(p * 1.3); return (1. + .2 * b + .16 * a) * (1. + vec3(.28, .08, -.06) * (gNoise(p * .55) + .5 * a)); }
`
const TUFT = /* glsl */`
void leafVertex(out vec3 P, out vec3 N) {
  float level = floor(aCol.a * 255. + .5), rough = float(level == 2.), lng = float(level == 4.), bed = float(level == 3.), b = position.y;
  // mown: cut off flat, so a wedge from the root to a short edge at the top. Rough: pointed
  float corner = position.x, t = rough > 0. ? step(1.5, corner) : step(.5, corner) * (corner > 1.5 ? .84 : 1.);
  float across = rough > 0. ? (corner < .5 ? -1. : corner < 1.5 ? 1. : 0.) : (corner < .5 ? 0. : corner < 1.5 ? 1. : -1.);
  float wider, s = grown(distance(cameraPosition, aPos.xyz), ${D0.toFixed(2)}, wider);
  vec4 q = rnd(aPos.xz, b), r = rnd(aPos.xz, b + 7.);
  float a = q.x * 6.2832, out_ = q.y * .075 * wider; // far off the clump spreads, so no dots
  vec3 root = aPos.xyz + vec3(cos(a) * out_, -.004, sin(a) * out_);
  vec4 soil = groundAt(root.xz, pow(aCol.rgb, vec3(2.2))); s *= step(1.5, soil.a);
  // a lawn is 3 to 6 cm, a little more along walls and trunks; only rough grass is long
  float H = mix(mix(.045, .062, lng), .24, rough) * (.7 + .6 * q.z) * (1. + (.25 + .75 * rough) * gNoise(aPos.xz * 1.9));
  float W = mix(.0105, .011, rough) * (.8 + .4 * q.w);
  float la = a + (r.x - .5) * 2.5, lean = mix(mix(.6, .8, lng), .6, rough) * (.35 + r.y);
  vec3 dir = vec3(cos(la), 0., sin(la));
  // beds: broad low leaves that close the ground between the plants
  H = mix(H, .05 + .09 * q.z, bed); W = mix(W, .024, bed); lean = mix(lean, 1.3 * (.5 + r.y), bed);
  // turned half towards the eye, so no blade shows only its edge
  vec2 eye = normalize(cameraPosition.xz - root.xz), face = normalize(eye + vec2(cos(r.z * 6.2832), sin(r.z * 6.2832)) * .9);
  vec3 side = vec3(-face.y, 0., face.x);
  // far away the blades left stand for the lost ones: wider, and leaning less
  P = root + side * across * W * wider * step(.001, s)
    + (vec3(0., H / sqrt(1. + lean * lean), 0.) + dir * H * lean / sqrt(1. + lean * lean)) * t * s;
  P.xz += wind(aPos.xz, q.x) * t * s * (1. + 2. * rough);
  N = normalize(vec3(dir.x * .3 + face.x * .15, 1., dir.z * .3 + face.y * .15));
  vec3 c = soil.rgb * patches(P.xz);
  c *= mix(1., mix(.7, 1.32, t) * (.85 + .3 * r.w), 1. / sqrt(wider)); // far off, calmer: no speckle
  c *= mix(vec3(1), mix(vec3(1.3, 1.12, .7), vec3(.85, 1.05, .9), r.x), t * .5);   // tips a little dry or fresh
  c = mix(c, c * vec3(1.55, 1.3, .8), rough * step(.6, r.z) * t);                   // straw among the rough grass
  c = mix(c, mix(vec3(.022, .05, .014), vec3(.06, .11, .02), r.x) * (.5 + .9 * t), bed);
  vBlade = c; vTint = vec4(0., 0., 0., t);
  if (s <= 0.) P = vec3(0);
}
`
const PLANT = /* glsl */`
void leafVertex(out vec3 P, out vec3 N) {
  float level = floor(aCol.a * 255. + .5), b = position.z;
  float wider, s = grown(distance(cameraPosition, aPos.xyz), ${P0.toFixed(2)}, wider) * step(.5, groundAt(aPos.xz, vec3(0)).a);
  vec4 h = rnd(aPos.xz, 3.), q = rnd(aPos.xz, b + 11.), r = rnd(aPos.xz, b + 23.);
  vec3 c, centre, u, v;
  float a = q.x * 6.2832;
  if (level > 4.) {            // fallen leaves, flat on the grass
    centre = aPos.xyz + vec3(cos(a) * q.y * .45, .012 + .02 * q.z, sin(a) * q.y * .45);
    float sz = (.028 + .025 * q.w) * step(b, 3. + h.x * 8.);
    u = vec3(cos(r.x * 6.3), 0., sin(r.x * 6.3)) * sz; v = vec3(-u.z, (r.y - .5) * sz, u.x) * .75;
    c = mix(mix(vec3(.36, .21, .025), vec3(.22, .08, .015), r.z), vec3(.11, .065, .025), step(.6, r.w));
    vTint = vec4(0., 0., 0., .15);
  } else {                     // a low shrub or leafy ground cover
    float shrub = step(.8 - .5 * gNoise(aPos.xz * .6), h.x);
    float H = mix(.09 + .09 * h.y, .3 + .3 * h.y, shrub), R = mix(.19, .17 + .11 * h.z, shrub);
    float up = b < 5. ? q.y * .3 : q.y, rim = sqrt(1. - up * up * .8) * (.4 + .6 * q.z); // the first few low down, to close the middle
    vec3 n = vec3(cos(a) * rim, up, sin(a) * rim);
    centre = aPos.xyz + n * vec3(R, H, R);
    centre.xz += wind(aPos.xz, q.x) * up;
    float sz = (.048 + .03 * q.w) * mix(1., 1.2, shrub);
    vec3 tilt = normalize(n + vec3(0., .9, 0.) + (r.xyz - .5) * 1.2);
    u = normalize(cross(tilt, vec3(cos(r.w * 6.3), 0., sin(r.w * 6.3)))) * sz; v = cross(tilt, u) * .6;
    // a few greens, a patch at a time
    float kind = gNoise(aPos.xz * .45) + (h.w - .5) * .5;
    c = mix(vec3(.028, .068, .016), vec3(.075, .13, .022), smoothstep(-.3, .3, kind));
    c = mix(c, vec3(.045, .085, .05), step(.82, h.w));
    c *= (.55 + .75 * up) * (.8 + .4 * r.x);
    // late September: asters and coneflowers in clumps
    if (gNoise(aPos.xz * .8 + 31.) > .14 && h.z > .45 && b > 14.) {
      c = gNoise(aPos.xz * .23) > 0. ? vec3(.2, .09, .38) : vec3(.72, .42, .01);
      centre.y = aPos.y + H * (1.05 + .15 * r.y); u *= .6; v = vec3(-u.z, 0., u.x) * .9;
    }
    vTint = vec4(0., 0., 0., .6);
  }
  float g = s * min(wider, 2.5);
  P = centre + (u * position.x + v * position.y) * g;
  P.y = mix(aPos.y, P.y, min(s, 1.));
  N = normalize(cross(u, v)); if (N.y < 0.) N = -N;
  N = normalize(N + vec3(0., .8, 0.));
  vBlade = c * mix(vec3(1), patches(P.xz), .4);
  if (s <= 0.) P = vec3(0);
}
`
// light coming through the blades when looking towards the sun; directLight is the sun with its shadow already in
const THROUGH = /* glsl */`
#include <lights_fragment_end>
reflectedLight.indirectDiffuse *= 1. + .024 / max(diffuseColor.rgb, vec3(.02)); // the sky's reflection the ground has and MATT leaves out: without it blades are dark specks in the shade
#if NUM_DIR_LIGHTS > 0
{ float back = max(dot(-normalize(vViewPosition), directLight.direction), 0.), b2 = back * back;
  reflectedLight.directDiffuse += directLight.color * diffuseColor.rgb * vec3(.85, 1., .3) * (b2 * b2 * .55 * vTint.a); }
#endif
`
// Matt leaves: sun and sky diffuse only. The standard material's highlight and sky mirror cost more than the rest of the layer
const MATT = /* glsl */`
#include <lights_physical_pars_fragment>
void leafSun(const in IncidentLight directLight, const in vec3 p, const in vec3 n, const in vec3 v, const in vec3 cn, const in PhysicalMaterial m, inout ReflectedLight r) {
  r.directDiffuse += saturate(dot(n, directLight.direction)) * directLight.color * m.diffuseContribution * RECIPROCAL_PI;
}
#undef RE_Direct
#define RE_Direct leafSun
#undef RE_IndirectSpecular
`
export function leafMaterial(plants: boolean) {
  const m = new MeshStandardMaterial({ roughness: 1, side: DoubleSide })
  m.onBeforeCompile = s => {
    s.uniforms.uDayTime = day.u.uDayTime; s.uniforms.uRange = range; Object.assign(s.uniforms, classUniforms)
    s.vertexShader = PARS + (plants ? PLANT : TUFT) + s.vertexShader
      .replace('void main() {', 'void main() {\n vec3 leafP, leafN; leafVertex(leafP, leafN);')
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = leafN;')
      .replace('#include <begin_vertex>', 'vec3 transformed = leafP;')
    s.fragmentShader = 'varying vec3 vBlade; varying vec4 vTint;\n' + s.fragmentShader
      .replace('#include <lights_physical_pars_fragment>', MATT)
      .replace('#include <color_fragment>', 'diffuseColor.rgb = vBlade;')
      .replace('#include <normal_fragment_begin>', 'vec3 normal = normalize(vNormal), nonPerturbedNormal = normal;') // the same on both faces
      .replace('#include <lights_fragment_end>', THROUGH)
  }
  m.customProgramCacheKey = () => plants ? 'grass plants' : 'grass tufts'
  return share(m)
}
