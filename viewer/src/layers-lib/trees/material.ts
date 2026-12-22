// Standard material with the tree read from a texture by instance number, so lights, shadows and fog just work.
import { DoubleSide, FrontSide, MeshDepthMaterial, MeshStandardMaterial, type IUniform, type Material } from 'three'

export const NEAR = 0, MID = 1, FAR = 2, CASTER = 3
/** Cross-fade bands in metres: near -> mid and mid -> far. */
export const BAND = [[225, 275], [1050, 1300]] as const
/** Far trees thin out beyond this distance, and the ones left widen to cover the same ground. */
export const THIN = 1500, KEEP = .1
export type Uniforms = Record<'uTree' | 'uList' | 'uEye' | 'uOrigin' | 'uScale' | 'uSunDir', IUniform>

const NOISE = /* glsl */`
float hash3(vec3 p) { p = fract(p * .3183099 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float noise3(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f);
  return mix(mix(mix(hash3(i), hash3(i + vec3(1,0,0)), f.x), mix(hash3(i + vec3(0,1,0)), hash3(i + vec3(1,1,0)), f.x), f.y),
    mix(mix(hash3(i + vec3(0,0,1)), hash3(i + vec3(1,0,1)), f.x), mix(hash3(i + vec3(0,1,1)), hash3(i + vec3(1,1,1)), f.x), f.y), f.z); }
`
const VERT_PARS = /* glsl */`
uniform highp usampler2D uTree, uList;
uniform vec3 uEye, uOrigin; uniform float uScale;
#if LEVEL != 2
attribute float aCrown;
#endif
varying vec3 vLocal, vMetre; varying vec4 vLeaf; // rgb colour, a = crown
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
#if LEVEL == 2
  uint entry = texelFetch(uList, ivec2((gl_InstanceID / 32) & 255, (gl_InstanceID / 32) >> 8), 0).r;
  int id = int(entry) * 32 + gl_InstanceID % 32;
#else
  int id = int(texelFetch(uList, ivec2(gl_InstanceID & 255, gl_InstanceID >> 8), 0).r);
#endif
  uvec4 t = texelFetch(uTree, ivec2(id & 2047, id >> 11), 0);
  vec3 base = uOrigin + uScale * vec3(t.x, t.y & 8191u, t.z);
  uint kind = t.y >> 13u;
  float h = float(t.w & 255u) * .5, r = float(t.w >> 8u) * .1;
  float conifer = float(kind == 1u || kind == 6u), column = float(kind == 5u), spread = float(kind == 4u);
  uint s = mixBits(t.x * 73856093u ^ t.z * 19349663u ^ t.y);
  float ra = float(s & 1023u) / 1023., rb = float((s >> 10u) & 1023u) / 1023., rc = float(s >> 20u) / 4095.;
  float d = distance(uEye, base);
  float f1 = smoothstep(${BAND[0][0]}., ${BAND[0][1]}., d), f2 = smoothstep(${BAND[1][0]}., ${BAND[1][1]}., d);
  vTree = vec4(conifer, rc, f1, f2);
  r *= kind == 6u ? .72 : mix(1., .82, column) * mix(1., 1.1, spread);
  bool gone = h <= 0.;
#if LEVEL == 0
  gone = gone || f1 >= 1.;
#elif LEVEL == 1
  gone = gone || f1 <= 0. || f2 >= 1.;
#elif LEVEL == 2
  float keep = clamp(pow(${THIN}. / d, 1.5), ${KEEP}, 1.), wider = inversesqrt(keep);
  gone = gone || f2 <= 0. || float(mixBits(s) >> 24u) >= keep * 256.;
#endif
  vLeaf = vec4(leafColour(kind, ra, rb) * (.85 + .3 * rc), 1.);
#if LEVEL == 2
  vec3 c = base + vec3(0., h * mix(mix(.64, .55, column), .48, conifer), 0.), e = normalize(uEye - c);
  vec3 right = normalize(vec3(e.z, 0., -e.x) + vec3(1e-4, 0., 0.)), up = cross(e, right);
  float steep = e.y * e.y; // seen from above, every crown is a disc
  float wide = r * mix(1., .72, conifer * (1. - steep)) * wider;
  float tall = mix(h * mix(mix(mix(.37, .45, column), .31, spread), .5, conifer), r * mix(1., .8, conifer) * wider, steep);
  p = c + e * r * .5 + right * position.x * wide + up * position.y * tall;
  n = e; vCard = vec3(position.xy, steep); vRight = right; vUp = up; vToEye = e; vLocal = vMetre = vec3(0.);
#else
  float a = rc * 6.2832, co = cos(a), si = sin(a);
  mat2 turn = mat2(co, si, -si, co);
  float squash = .9 + .2 * rb;
  vec3 q = position * vec3(r, h, r * squash);
  // columnar crowns reach further down, cherries are squat
  if (aCrown > .5) q.y = h * mix(mix(position.y, 1. - (1. - position.y) * 1.3, column), .66 + (position.y - .66) * .86, spread);
  q.xz = turn * q.xz;
  p = base + q;
  // half way between the true normal of the stretched shape and the unit shape's: stays puffy on tall trees
  n = normalize(normal / vec3(r, h, r * squash)) + normal; n.xz = turn * n.xz; n = normalize(n);
  vLocal = position; vLeaf.a = aCrown; vMetre = position * vec3(r, h, r * squash) + 40. * vec3(ra, rb, rc);
#endif
  if (gone) p = vec3(0.);
}
`
const FRAG_PARS = /* glsl */`
uniform vec3 uSunDir;
varying vec3 vLocal, vMetre; varying vec4 vLeaf;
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
if (dn >= vTree.w) discard;
#endif
float ao = 1., clump = 1.;
#if LEVEL == 2
  vec2 cq = vCard.xy; float spike = vTree.x * (1. - vCard.z);
  float edge = spike > .5 ? max(abs(cq.x) - (1. - cq.y) * .65, abs(cq.y) - 1.) : dot(cq, cq) - 1.05;
  if (edge > 0.) discard;
  ao = mix(.55, 1.08, smoothstep(-1., .9, cq.y + .4 * vCard.z));
  diffuseColor.rgb = vLeaf.rgb * ao * .9;
#else
  float wy = vLocal.y, out_ = length(vLocal.xz);
  if (vLeaf.a > .5) {
    ao = vTree.x > .5 ? mix(.62, 1.15, smoothstep(0., .9, out_ / max(1.08 - wy, .12))) * mix(.75, 1.1, wy)
      : mix(.66, 1.12, smoothstep(.3, .98, wy)) * mix(.72, 1.05, smoothstep(.3, .95, length(vec3(vLocal.x, (wy - .64) / .36, vLocal.z))));
    float c1 = noise3(vMetre * 1.1);
  #if LEVEL == 0
    vec3 lp = vMetre * 3.5;
    float c2 = noise3(lp), detail = 1. - smoothstep(.3, 1., length(fwidth(lp)));
    // ragged outline: punch leaf-sized holes where the surface is seen edge-on
    vec3 face = normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition)));
    float grazing = 1. - abs(dot(face, normalize(vViewPosition)));
    if (detail > 0. && noise3(vMetre * 4.3) < detail * (.18 + .55 * smoothstep(.25, .85, grazing))) discard;
    clump = .25 + 1.5 * (c1 * .55 + mix(.5, c2, detail) * .45);
    if (!gl_FrontFacing && vTree.x < .5) clump *= .65; // inside of the crown, seen through the holes
  #else
    clump = .7 + .6 * c1;
  #endif
    diffuseColor.rgb = vLeaf.rgb * ao * clump * vec3(1. + (c1 - .5) * .35, 1., 1.);
  } else diffuseColor.rgb = vec3(.055, .038, .026);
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
  totalEmissiveRadiance += diffuseColor.rgb * vec3(1.3, 1.45, .45) * (.09 * wrap + .35 * through) * min(ao, 1.) * vLeaf.a; }
`

export function treeMaterial(level: number, conifer: boolean, u: Uniforms): Material {
  const depth = level === CASTER
  const m = depth ? new MeshDepthMaterial() : new MeshStandardMaterial({ roughness: 1, envMapIntensity: .8 })
  m.side = m.shadowSide = conifer || depth || level === NEAR ? DoubleSide : FrontSide
  m.defines = { ...m.defines, LEVEL: level }
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u)
    s.vertexShader = VERT_PARS + s.vertexShader
      .replace('void main() {', 'void main() {\n vec3 treeP, treeN; treeVertex(treeP, treeN);')
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = treeN;')
      .replace('#include <begin_vertex>', 'vec3 transformed = treeP;')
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
  return m
}
