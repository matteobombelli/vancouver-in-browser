// Standard material with the tree read from a texture by instance number, so lights, shadows and fog just work.
import { DoubleSide, FrontSide, MeshDepthMaterial, MeshStandardMaterial, type IUniform, type Material } from 'three'

import { share } from '../../core/day'
import { RANKS } from './data'

export const NEAR = 0, MID = 1, FAR = 2, CASTER = 3
/** Cross-fade bands in metres: near shape -> middle shape -> one card a tree; then cards -> clumps, and clumps -> nothing. */
export const BAND = [[180, 230], [600, 800]] as const
export const CARD_END = [1900, 2300] as const, CLUMP_END = [15000, 18000] as const
/** Cards thin out beyond this distance, and the ones left widen to cover the same ground. */
export const THIN = 1200, KEEP = .25, CLUMP_THIN = 4500, CLUMP_KEEP = .22      // the second pair: clumps
export type Uniforms = Record<'uLeaf' | 'uEye' | 'uSunDir', IUniform>

const NOISE = /* glsl */`
float hash3(vec3 p) { p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float noise3(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f);
  return mix(mix(mix(hash3(i), hash3(i + vec3(1,0,0)), f.x), mix(hash3(i + vec3(0,1,0)), hash3(i + vec3(1,1,0)), f.x), f.y),
    mix(mix(hash3(i + vec3(0,0,1)), hash3(i + vec3(1,0,1)), f.x), mix(hash3(i + vec3(0,1,1)), hash3(i + vec3(1,1,1)), f.x), f.y), f.z); }
`
const VERT_PARS = /* glsl */`
attribute vec4 aTree; // x, y, z, height/0.5 + 256 radius/0.1 + 65536 kind + 524288 rank (data.ts)
uniform vec3 uEye;
#if LEVEL != 2
attribute float aCrown; attribute vec4 aCard;
varying vec2 vLeafUv;
#endif
float treePush; // metres towards the sun at which a leaf looks up its shadow: past its own crown
varying vec3 vMetre; varying vec4 vLeaf; // rgb colour, a = 0 for wood, else the light reaching the leaf
flat varying vec4 vTree; // conifer, random, fade near>mid, fade mid>far
#if LEVEL == 2
varying vec3 vCard, vRight, vUp, vToEye;
#endif
uint mixBits(uint a) { a ^= a >> 16u; a *= 0x7feb352du; a ^= a >> 15u; a *= 0x846ca68bu; return a ^ (a >> 16u); }
// late September (linear colours): mostly green, about a quarter of the maples and yellow-turners showing autumn
// kinds: 0 broadleaf, 1 conifer, 2 maple, 3 yellow-turning, 4 cherry/plum, 5 columnar, 6 narrow conifer
vec3 leafColour(uint kind, float a, float b) {
  if (kind == 1u) return mix(vec3(.014, .045, .028), vec3(.035, .082, .040), b);
  if (kind == 6u) return mix(vec3(.022, .050, .018), vec3(.050, .090, .028), b);
  if (kind == 4u) return mix(vec3(.060, .072, .022), vec3(.120, .032, .022), b * b);
  vec3 green = mix(mix(vec3(.030, .080, .012), vec3(.085, .165, .022), b), vec3(.040, .105, .032), step(.7, a));
  if (kind == 2u) return a < .75 ? green : mix(vec3(.40, .11, .012), vec3(.22, .030, .012), b);
  if (kind == 3u) return a < .75 ? mix(green, vec3(.14, .18, .022), .45) : mix(vec3(.42, .29, .022), vec3(.30, .24, .025), b);
  return green;
}
void treeVertex(out vec3 p, out vec3 n) {
  uint w = uint(aTree.w);
  vec3 base = aTree.xyz;
  uint kind = (w >> 16u) & 7u;
  float h = float(w & 255u) * .5, r = float((w >> 8u) & 255u) * .1;
  float conifer = float(kind == 1u || kind == 6u), column = float(kind == 5u), spread = float(kind == 4u);
  uint s = mixBits(uint(int(floor(base.x * 16.))) * 73856093u ^ uint(int(floor(base.z * 16.))) * 19349663u);
  float ra = float(s & 1023u) / 1023., rb = float((s >> 10u) & 1023u) / 1023., rc = float(s >> 20u) / 4095.;
  float d = distance(uEye, base);
  float f1 = smoothstep(${BAND[0][0]}., ${BAND[0][1]}., d), f2 = smoothstep(${BAND[1][0]}., ${BAND[1][1]}., d);
  float f3 = smoothstep(${CARD_END[0]}., ${CARD_END[1]}., d);
  vTree = vec4(conifer, rc, f1, f2);
#ifdef CLUMP
  vTree.zw = vec2(0., f3);
#elif LEVEL == 2
  vTree.zw = vec2(f3, f2);
#endif
  r *= kind == 6u ? .72 : mix(1., .82, column) * mix(1., 1.1, spread);
  bool gone = h <= 0.;
#if LEVEL == 0
  gone = gone || f1 >= 1.;
#elif LEVEL == 1
  gone = gone || f1 <= 0. || f2 >= 1.;
#elif defined(CLUMP)
  float shrink = 1. - smoothstep(${CLUMP_END[0]}., ${CLUMP_END[1]}., d), keep = clamp(pow(${CLUMP_THIN}. / d, 1.5), ${CLUMP_KEEP}, 1.), wider = shrink * inversesqrt(keep);
  h *= shrink;
  gone = gone || f3 <= 0. || shrink <= 0. || float(w >> 19u) >= keep * ${RANKS}.;
#elif LEVEL == 2
  float keep = clamp(pow(${THIN}. / d, 1.5), ${KEEP}, 1.), wider = inversesqrt(keep);
  gone = gone || f2 <= 0. || f3 >= 1. || float(w >> 19u) >= keep * ${RANKS}.;
#endif
  treePush = 0.;
  vLeaf = vec4(leafColour(kind, ra, rb) * (.85 + .3 * rc), 1.);
#if LEVEL == 2
  vec3 c = base + vec3(0., h * mix(mix(.64, .55, column), .48, conifer), 0.), e = normalize(uEye - c);
#ifdef CLUMP
  c.y = base.y + h * .5;
#endif
  vec3 right = normalize(vec3(e.z, 0., -e.x) + vec3(1e-4, 0., 0.)), up = cross(e, right);
  float steep = e.y * e.y; // seen from above, every crown is a disc
  float wide = r * mix(1., .72, conifer * (1. - steep)) * wider;
  float tall = mix(h * mix(mix(mix(.37, .45, column), .31, spread), .5, conifer), r * mix(1., .8, conifer) * wider, steep);
#ifdef CLUMP
  tall = mix(h * .5, r * shrink * .6, steep); // down to the ground, as many crowns at many heights are
#endif
  p = c + e * r * .5 + right * position.x * wide + up * position.y * tall;
  n = e; vCard = vec3(position.xy, steep); vRight = right; vUp = up; vToEye = e; vMetre = vec3(0.);
  treePush = r * 1.2;
#else
  float a = rc * 6.2832, co = cos(a), si = sin(a);
  mat2 turn = mat2(co, si, -si, co);
  float squash = .9 + .2 * rb;
  vec3 q = position * vec3(r, h, r * squash);
  // columnar crowns reach further down, cherries are squat
  if (aCrown > 0.) q.y = h * mix(mix(position.y, 1. - (1. - position.y) * 1.3, column), .66 + (position.y - .66) * .86, spread);
  q.xz = turn * q.xz;
  p = base + q;
  n = normal; n.xz = turn * n.xz;
  if (aCrown > 0.) treePush = r * (.5 + 1.2 * smoothstep(.35, .95, position.y));
  vMetre = position * vec3(r, h, r * squash) + 40. * vec3(ra, rb, rc);
  vec2 uv = aCard.xy;
  if (aCard.z > 0.) { // a spray: no two trees alike, turned mostly to the camera so it never shows edge-on
    vec3 j = fract(sin(vec3(dot(position, vec3(127.1, 311.7, 74.7)), dot(position, vec3(269.5, 183.3, 246.1)), dot(position, vec3(113.5, 271.9, 124.6))) + rc * 40.) * 43758.5453);
    p += (j - .5) * r * vec3(.3, .25, .3);
    vec3 f = normalize(normalize(uEye - p) + n * .6), side = normalize(cross(vec3(0., 1., 0.), f) + vec3(1e-4, 0., 0.)), over = cross(f, side);
    float tall = h * .36 / r, spin = j.x * 6.2832;
    uv = mat2(cos(spin), sin(spin), -sin(spin), cos(spin)) * uv;
    vec3 o = (side * uv.x + over * uv.y) * aCard.z * r * clamp(sqrt(tall), 1., 1.35);
    o.y *= clamp(tall, 1., 1.3);
    p += o; n = normalize(n + o / r * .5);
    uv = aCard.xy;
  }
  if (rb > .5) uv.y = -uv.y;
  float tile = aCard.w;
  vLeafUv = tile < 0. ? vec2(-1.) : (uv * .48 + .5 + vec2(mod(tile, 2.), floor(tile * .5))) * .5;
  vLeaf.a = aCrown;
#endif
  if (gone) p = vec3(0.);
}
`
const FRAG_PARS = /* glsl */`
uniform vec3 uSunDir;
varying vec3 vMetre; varying vec4 vLeaf;
#if LEVEL != 2
uniform sampler2D uLeaf;
varying vec2 vLeafUv;
#endif
flat varying vec4 vTree;
#if LEVEL == 2
varying vec3 vCard, vRight, vUp, vToEye;
#endif
${NOISE}
`
// crowns are darker low down and inside; all levels share this so their brightness matches
const COLOUR = /* glsl */`
float dn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
#if LEVEL == 0
if (dn < vTree.z) discard;
#elif LEVEL == 1
if (dn >= vTree.z || dn < vTree.w) discard;
#else
// a card fades in as the middle shapes (or, a clump, the single cards) fade out, on the same dots
#ifdef CLUMP
if (dn >= vTree.w) discard;
#else
if (dn >= vTree.w || dn < vTree.z) discard;
#endif
#endif
float ao = 1., clump = 1.;
#if LEVEL == 2
  vec2 cq = vCard.xy; float spike = vTree.x * (1. - vCard.z);
  float edge = spike > .5 ? max(abs(cq.x) - (1. - cq.y) * .65, abs(cq.y) - 1.) : dot(cq, cq) - .95;
  if (edge > 0.) discard;
  ao = mix(.68, 1.15, smoothstep(-1., .9, cq.y + .4 * vCard.z));
  diffuseColor.rgb = vLeaf.rgb * ao * mix(1.22, 1.05, vTree.x); // as bright as the sprays of the middle level
#else
  vec4 leaf = texture(uLeaf, vLeafUv);
  if (vLeafUv.x < 0.) leaf = vec4(.72, .5, 0., 1.);
  if (vLeaf.a > .25) {
    if (leaf.a < .5) discard;
    ao = vLeaf.a;
    float c1 = noise3(vMetre * .8);
    diffuseColor.rgb = vLeaf.rgb * ao * (.08 + 1.08 * leaf.r) * (.8 + .4 * c1) * vec3(1. + (leaf.g - .5) * .45, 1., 1.);
  } else diffuseColor.rgb = vec3(.075, .052, .036);
#endif
`
// bent normals are for both faces: do not flip them on the back
const NORMAL = /* glsl */`
  vec3 normal;
#if LEVEL == 2
  float sp = vTree.x * (1. - vCard.z);
  vec3 cn = vRight * vCard.x + vUp * (sp > .5 ? .35 : vCard.y * .8) + vToEye * sqrt(max(1. - dot(vCard.xy, vCard.xy), .1));
  normal = normalize((viewMatrix * vec4(cn + vec3(0., .3, 0.), 0.)).xyz);
#else
  normal = normalize(vNormal);
#endif
  vec3 nonPerturbedNormal = normal;
`
const GLOW = /* glsl */`
#include <emissivemap_fragment>
{ vec3 sunV = normalize((viewMatrix * vec4(uSunDir, 0.)).xyz), V = normalize(vViewPosition);
  float wrap = clamp((dot(normal, sunV) + .6) / 1.6, 0., 1.), through = pow(max(dot(-V, sunV), 0.), 3.);
  // as strong and as coloured as the sun (or moon) of the hour; 1 = mid-afternoon
  vec3 sunC = vec3(1.);
#if NUM_DIR_LIGHTS > 0
  sunC = directionalLights[0].color / vec3(4.2, 3.08, 1.77);
#endif
  totalEmissiveRadiance += diffuseColor.rgb * sunC * vec3(1.3, 1.45, .45) * (.14 * wrap + .6 * through) * min(ao, 1.) * step(.25, vLeaf.a);
  // leaves take less of a street lamp than the ground does, and greyer (share() has added the full amount)
  totalEmissiveRadiance += (mix(diffuseColor.rgb, vec3(dot(diffuseColor.rgb, vec3(.3, .6, .1))), .55) * .4 - diffuseColor.rgb) * lampLight(vDay); }
`

export function treeMaterial(level: number, conifer: boolean, u: Uniforms, clump = false): Material {
  const depth = level === CASTER
  const m = depth ? new MeshDepthMaterial() : new MeshStandardMaterial({ roughness: 1, envMapIntensity: .8 })
  m.side = m.shadowSide = level === FAR ? FrontSide : DoubleSide
  m.defines = { ...m.defines, LEVEL: level, ...(clump && { CLUMP: 1 }) }
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u)
    s.vertexShader = 'uniform vec3 uSunDir;\n' + VERT_PARS + s.vertexShader
      .replace('void main() {', 'void main() {\n vec3 treeP, treeN; treeVertex(treeP, treeN);')
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = treeN;')
      .replace('#include <begin_vertex>', 'vec3 transformed = treeP;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\n#ifdef USE_SHADOWMAP\n worldPosition.xyz += uSunDir * treePush;\n#endif')
    if (depth) { // dappled shadows
      s.vertexShader = 'varying vec3 vMetreS;\n' + s.vertexShader.replace('vec3 transformed = treeP;', 'vec3 transformed = treeP; vMetreS = vMetre;')
      s.fragmentShader = 'varying vec3 vMetreS;\n' + NOISE + s.fragmentShader.replace('void main() {', 'void main() {\n if (noise3(vMetreS * 1.7) < .34) discard;')
      return
    }
    s.fragmentShader = FRAG_PARS + s.fragmentShader
      .replace('#include <color_fragment>', COLOUR)
      .replace('#include <normal_fragment_begin>', NORMAL)
      .replace('#include <emissivemap_fragment>', GLOW)
  }
  return share(m)
}
