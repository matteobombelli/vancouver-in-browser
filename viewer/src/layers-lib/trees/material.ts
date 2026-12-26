// How trees are drawn. All levels share one light: the sun is dimmed along its way through the crown (sunPath), so a crown is bright on its sunny side and dark
// inside, and leaves let some of it through. Far trees are pictures taken of the near ones at start-up (bake.ts), lit in the same way.
import { TWIGS } from './geometry'
import { DoubleSide, FrontSide, MeshDepthMaterial, MeshStandardMaterial, ShaderMaterial, Vector3, type IUniform, type Material } from 'three'
import { day, share } from '../../core/day'
import { SURFACES } from '../../core/surfaces'
import { weather } from '../../core/weather'
import { RANKS } from './data'
import { BARK, BARKS, FORMS, FORM_OF, KINDS, type Form } from './species'

/** Levels: full tree (CLOSE: the twigs that replace its big sprays close up), simple tree, card, then two that only cast shadows (leaves, a solid with holes), then the photographer. */
export const NEAR = 0, MID = 1, FAR = 2, CASTER = 3, SOLID = 4, BAKE = 5, CLOSE = 6
/** The nearest few broadleaf trees have twigs of the true size instead of big sprays: metres from the edge of the crown between which one gives way to the other. */
export const TWIG = [14, 20] as const
/** Cross-fade bands in metres: full tree -> simple tree -> card; then cards -> groves, and groves -> nothing (the ground picture has trees painted in from there). */
export const BAND = [[38, 50], [130, 165]] as const
export const CARD_END = [1900, 2300] as const, CLUMP_END = [6500, 8000] as const
/** Cards thin out beyond this distance, and the ones left widen to cover the same ground. */
export const THIN = 1000, KEEP = .25, CLUMP_THIN = 4000, CLUMP_KEEP = .3      // the second pair: groves
/** Pictures of a shape: columns of the bake, 6 directions at 6 degrees up, 6 at 38, 4 at 78. */
export const VIEWS = 16, ROWS = [[6, 6, 0], [38, 6, 6], [78, 4, 12]] as const // degrees up, directions, first column
/** where the crown begins in the pictures, of the height */
export const BASE = Object.fromEntries(FORMS.map(q => [q, q === 'palm' ? .75 : q === 'pine' ? .35 : ['cedar', 'flame', 'shrub'].includes(q) ? .05 : ['grove', 'firs'].includes(q) ? .06 : .22])) as Record<Form, number>
/** How the wind moves leaves: x, z = how far the tips of a high crown are pushed (m), y = how much they flutter; 0, 1, 0 in the 3 m/s of fair weather. */
const push = new Vector3(), uSway = { get value() { const v = weather.now.wind, w = weather.u.uWind.value, more = Math.max(v - 3, 0) * .035 / Math.max(v, 1); return push.set(w.x * more, v / 3, w.y * more) } }
export type Uniforms = Record<'uLeaf' | 'uKinds' | 'uShots' | 'uRange' | 'uEye' | 'uSunDir', IUniform>

const f = (x: number) => x.toFixed(4)
const COMMON = /* glsl */`
/** metres of crown between p and the sun; p from the crown's centre, R its half sizes. end: metres to the far side of the crown. */
float sunPath(vec3 p, vec3 R, vec3 s, out float end) {
  vec3 q = p / R, d = s / R; float a = dot(d, d), b = dot(q, d), c = dot(q, q) - 1., h = b * b - a * c;
  if (h <= 0.) { end = 0.; return 0.; }
  h = sqrt(h); end = max((h - b) / a, 0.); return end - max((-b - h) / a, 0.);
}
`
/** The near levels share one program and tell each other apart by a number: they differ in a few lines, but each took a third of a second to build. */
const WHICH = /* glsl */`
#if LEVEL == 0
uniform int uLevel;
#else
const int uLevel = LEVEL;
#endif
#define NEARBY (uLevel == 0 || uLevel >= 6) // near enough for wind and bark
`, TWIGGY = 7 // the full tree of a kind that has twigs
const PARS = /* glsl */`
attribute ivec4 aTree; // x and z / 0.05 m, y / 0.05 m << 16 | height / 0.5 m << 8 | radius / 0.1 m, kind << 24 | stem << 16 | rank << 11 (data.ts)
uniform vec3 uEye; uniform float uRange; // share of the usual distances (core/quality.ts)
 uniform highp sampler2D uKinds;
#if LEVEL != 2
${WHICH}
attribute vec3 aOff; attribute vec2 aUv; attribute vec4 aTag;
varying vec3 vLeafUv; // z = tile
#endif
varying vec3 vTint, vTurned; varying vec4 vLit; // vLit: light that reaches the leaf, the sun's share of it, 1 = leaf, metres above the ground
flat varying vec4 vTree; // random, dots below this are left out, and dots above this, conifer
#if LEVEL == 2
varying vec4 vCard; flat varying vec3 vRight, vUp, vToEye, vHalf; flat varying vec4 vCells, vMix; flat varying vec3 vWood; uniform int uLevel; // 1 = groves
#endif
#if LEVEL == 5
uniform float uRow; uniform vec4 uBox; // half width, height of what is photographed; 1 = depth runs backwards
#endif
float treePush; // metres towards the sun at which a leaf looks up its shadow: past its own crown
const float FORM[${KINDS.length}] = float[${KINDS.length}](${[...FORM_OF].map(f).join(', ')});
const float SIZE[${BARK.length}] = float[${BARK.length}](${BARK.map(b => f(SURFACES[BARKS[b]][0])).join(', ')});
${COMMON}
uint mixBits(uint a) { a ^= a >> 16u; a *= 0x7feb352du; a ^= a >> 15u; a *= 0x846ca68bu; return a ^ (a >> 16u); }
void treeVertex(out vec3 P, out vec3 N) {
  vec3 base = vec3(float(aTree.x) * .05, float((aTree.z >> 16) & 65535) * .05 - 10., float(aTree.y) * .05);
  float h = float((aTree.z >> 8) & 255) * .5, r = float(aTree.z & 255) * .1;
  int kind = (aTree.w >> 24) & 255, stem = (aTree.w >> 16) & 255; float rank = float((aTree.w >> 11) & 31);
  float cb = max(float(stem & 15) * .05, .03), trunk = .025 * pow(1.3, float(stem >> 4)), form = FORM[kind];
  vec4 k0 = texelFetch(uKinds, ivec2(0, kind), 0), k1 = texelFetch(uKinds, ivec2(1, kind), 0), k2 = texelFetch(uKinds, ivec2(2, kind), 0), k3 = texelFetch(uKinds, ivec2(3, kind), 0);
  uint s = mixBits(uint(aTree.x) * 73856093u ^ uint(aTree.y) * 19349663u);
  float ra = float(s & 1023u) / 1023., rb = float((s >> 10u) & 1023u) / 1023., rc = float(s >> 20u) / 4095.;
  float conifer = float(form > 6.5 && form < 11.5), thick = fract(k3.w);
#if LEVEL == 5
  float d = 0.;
#else
  float d = distance(uEye, base) / uRange;
#endif
  float f0 = smoothstep(${f(TWIG[0])}, ${f(TWIG[1])}, d - r);
  float f1 = smoothstep(${f(BAND[0][0])}, ${f(BAND[0][1])}, d), f2 = smoothstep(${f(BAND[1][0])}, ${f(BAND[1][1])}, d), f3 = smoothstep(${f(CARD_END[0])}, ${f(CARD_END[1])}, d);
  bool gone = h <= 0.; treePush = 0.;
  vec3 own = (.78 + .5 * rb) * mix(vec3(1.09, 1.02, .86), vec3(.94, 1., 1.08), fract(ra * 5.7 + rb)); // no two of a kind quite the same green
  // autumn: some trees of some kinds have begun to turn, each as a whole; few are far on
  float far_ = fract(ra * 13.7 + rb * 5.3), turning = fract(ra * 7.3 + rb * 3.1) < k2.w ? .2 + .7 * far_ * far_ : 0.;
#if LEVEL == 2
  vTree = vec4(rc, f3, min(f2 * 2., 1.), conifer); float wider = 1.;
float keep;
  if (uLevel == 1) {
  if ((stem & 1) > 0) f3 = 1.; // nothing else stands there
  float shrink = 1. - smoothstep(${f(CLUMP_END[0])}, ${f(CLUMP_END[1])}, d); keep = clamp(pow(${f(CLUMP_THIN)} / d, 1.5), ${f(CLUMP_KEEP)}, 1.);
  vTree.yz = vec2(0., f3); wider = min(inversesqrt(keep), 1.35); // wider still, and groves on the shore would stand in the water
  h *= shrink; r *= shrink; cb = .06; form = conifer > .5 ? 15. : 14.;
  gone = gone || f3 <= 0. || shrink <= 0. || rank >= keep * ${f(RANKS)};
  } else {
  keep = clamp(pow(${f(THIN)} / d, 1.5), ${f(KEEP)}, 1.); wider = inversesqrt(keep);
  gone = gone || f2 <= 0. || f3 >= 1. || rank >= keep * ${f(RANKS)};
  }
  vec3 c = base + vec3(0., h * .5, 0.), e = normalize(uEye - c), right = normalize(vec3(e.z, 0., -e.x) + vec3(1e-5, 0., 0.)), up = cross(e, right);
  // which pictures: between two heights above the horizon, and at each between two directions
  float el = degrees(asin(clamp(e.y, -1., 1.))), az = fract((atan(e.z, e.x) - rc * 6.2832) / 6.2832 + 1.);
  vec3 lo = el < ${f(ROWS[1][0])} ? vec3(${ROWS[0].map(f)}) : vec3(${ROWS[1].map(f)}), hi = el < ${f(ROWS[1][0])} ? vec3(${ROWS[1].map(f)}) : vec3(${ROWS[2].map(f)});
  float a = az * lo.y, b = az * hi.y;
  vCells = vec4(lo.z + floor(a), lo.z + mod(floor(a) + 1., lo.y), hi.z + floor(b), hi.z + mod(floor(b) + 1., hi.y)); vMix = vec4(smoothstep(.3, .7, fract(a)), smoothstep(.3, .7, fract(b)), smoothstep(.25, .75, (el - lo.x) / (hi.x - lo.x)), form);
  float level = sqrt(max(1. - e.y * e.y, 0.)), W = r * 1.28 * wider, H = level * h * .5 + abs(e.y) * W + r * .2;
  P = c + e * min(r * .5, h * .3) + right * position.x * W + up * position.y * H; N = e;
  vCard = vec4(position.xy, cb, level); vRight = right; vUp = up; vToEye = e; vHalf = vec3(W, H, h); vWood = k3.rgb;
  float t = .3 + .5 * ra; vTint = mix(k0.rgb, k1.rgb, t) * own; vTurned = turning > 0. ? k2.rgb : vTint; vLit = vec4(thick, turning, 0., 0.);
  // (its shadow is looked up pixel by pixel, on the round crown: see SHADOW)
#else
  vTree = vec4(rc, 0., 1., conifer);
  // from one level to the next spray by spray: they shrink away in one model and grow in the other. The card is there before the simple tree goes.
  float there = 1., twig = 0.;
  if (uLevel == 0 || uLevel == ${TWIGGY}) { there = 1. - f1; gone = gone || f1 >= 1.; if (uLevel != 0 && aTag.z > .5) { there = min(there, 2. * f0); gone = gone || f0 <= 0.; } } // the one is there before the other goes
  else if (uLevel == 6) { // as many twigs as cover the crown; if there are not enough, longer ones
  twig = texelFetch(uKinds, ivec2(4, kind), 0).x; float high = (1. - cb) * h * .5, need = 2.6 * 12.57 * r * (r + 2. * high) / 3. / (twig * twig * .45) / ${f(TWIGS)};
  twig *= clamp(sqrt(need * .65), 1., 1.5);
  there = min(need, 1.) * min(1., 2. - 2. * f0); gone = gone || f0 >= 1.;
  } else if (uLevel == 1) { there = min(f1, 2. - 2. * f2); gone = gone || there <= 0. || (aTag.z < .5 && f1 < .5); }
  float soft_ = uLevel == 6 ? .1 : .25; there = aTag.z > .5 || uLevel == 6 ? smoothstep(0., soft_, there * (1. + soft_) - aTag.w) : 1.;
  float an = rc * 6.2832, co = cos(an), si = sin(an), squash = .88 + .24 * rb;
#if LEVEL == 5
  co = 1.; si = 0.; squash = 1.;
#endif
  mat2 turn = mat2(co, si, -si, co);
  bool leaf = aTag.z > .5; float y = position.y, thin = leaf ? r : trunk;
  vec3 wide = vec3(squash, 1., 1. / squash), q = vec3(position.x * r, y < 0. ? (1. + y) * cb * h : (cb + (1. - cb) * y) * h, position.z * r) * wide, o = aOff * thin * there * (leaf ? wide : vec3(1.));
  if (leaf && uLevel == 6) o = aOff * twig * there;
  if (leaf && NEARBY) o *= smoothstep(.7, 1.6, distance(uEye, base + vec3(turn * q.xz, q.y).xzy)); // nothing right before one's eyes
 
  if (leaf && conifer > .5) o.y *= clamp((1. - cb) * h / r / 5., 1., 1.8); // a narrow crown has steeper boughs, or one would see through it
  if (!leaf && y < -.98 && uLevel != 4) o.y -= .25; // roots go into the ground, also on a slope
  float up = max(q.y, 0.);
  // no two alike: the crown bulges and leans its own way
  if (leaf || y > .05) q.xz *= 1. + .15 * sin(2. * atan(q.z, q.x + 1e-4) + rb * 40.) * sin(y * 5. + ra * 20.);
  P = q + o; P.xz += (vec2(ra, rb) - .5) * mix(.07, .035, conifer) * up; N = normal;
  P.xz = turn * P.xz; N.xz = turn * N.xz;
  vec3 R = vec3(r, (1. - cb) * h * .53, r), at = P - vec3(0., (cb + (1. - cb) * .47) * h, 0.); float end = 0., sun = 1.;
  R.xz *= mix(1., mix(1.3, .4, clamp(y, 0., 1.)), conifer);
  if (leaf) { sun = exp(-sunPath(at, R, uSunDir, end) * thick); treePush = end + .6; }
  float id = fract(aTag.y * 7.31 + rc * 3.7);
  vec3 tint = mix(k0.rgb, k1.rgb, clamp(.1 + .45 * ra + .55 * id, 0., 1.)) * own; tint = mix(tint, k2.rgb * (.8 + .4 * id), turning * (.85 + .3 * id));
  vTint = leaf ? tint : k3.rgb * (.8 + .4 * rb); vTurned = vTint;
  vLit = vec4(aTag.x, sun, aTag.z, up);
  // bark in metres, a whole number of tiles round the stick so that no seam shows
  float around = max(aTag.w * 2. * trunk * 6.2832, .05), style = floor(k3.w), tile = SIZE[int(style)], turns = max(1., floor(around / tile + .5));
  if (leaf) {
    vLeafUv = vec3(id > .5 ? 1. - aUv.x : aUv.x, 1. - aUv.y, uLevel == 6 ? k0.w : k1.w);
#if LEVEL == 0
    if (NEARBY) { // a light wind: the tips move a centimetre or three
    float ph = uDayTime * 1.7 + id * 6.28 + base.x * .3; P += vec3(sin(ph), .4 * sin(ph * 1.31 + 1.), cos(ph * .83)) * aUv.y * .022 * min(1., h * .15) * uSway.y + vec3(uSway.x, 0., uSway.z) * min(1., h * h * .012) * (.55 + .45 * sin(uDayTime * 1.3 + base.x * .06) + .3 * aUv.y * sin(uDayTime * 5.1 + id * 6.28)); }
#endif
  } else vLeafUv = vec3(vec2(aUv.x, length(q) / around) * turns * tile, style);
#if LEVEL == 5
  if (leaf) vLit.x *= .72 + .5 * aTag.y; // bunch against bunch: from afar that is all that shows
  // the photographer: every picture is one instance, laid out along a row
  float view = float(gl_InstanceID % ${VIEWS}); vec3 row = view < ${f(ROWS[1][2])} ? vec3(${ROWS[0].map(f)}) : view < ${f(ROWS[2][2])} ? vec3(${ROWS[1].map(f)}) : vec3(${ROWS[2].map(f)});
  float th = radians(row.x), az = (view - row.z) / row.y * 6.2832; vec3 e = vec3(cos(th) * cos(az), sin(th), cos(th) * sin(az)), right = normalize(vec3(e.z, 0., -e.x)), over = cross(e, right);
  vec3 g = base + P - vec3(0., uBox.y * .5, 0.); float W = uBox.x * 1.28, H = cos(th) * uBox.y * .5 + sin(th) * W + uBox.x * .2;
  vec2 cell = vec2(dot(g, right) / W, dot(g, over) / H) * .97; float deep = dot(g, e) / (uBox.x + uBox.y);
  P = vec3((vec2(view, uRow) + cell * .5 + .5) / vec2(${f(VIEWS)}, ${f(FORMS.length)}) * 2. - 1., uBox.z > .5 ? .5 + .5 * deep : -deep);
  N = vec3(dot(N, right), dot(N, over), dot(N, e)); return;
#endif
  P += base;
#endif
  if (gone) P = vec3(0.);
}
`
const FRAG_PARS = /* glsl */`
#if LEVEL == 2 // snow slides off broad leaves
#define SNOW_HOLDS mix(.36, 1., vTree.w)
#else
#define SNOW_HOLDS mix(.36, 1., max(vTree.w, 1. - vLit.z))
#endif
uniform vec3 uSunDir;
varying vec3 vTint, vTurned; varying vec4 vLit; flat varying vec4 vTree;
#if LEVEL == 2
const float BASE[${FORMS.length}] = float[${FORMS.length}](${FORMS.map(q => f(BASE[q])).join(', ')});
uniform sampler2D uShots; varying vec4 vCard; flat varying vec3 vRight, vUp, vToEye, vHalf; flat varying vec4 vCells, vMix; flat varying vec3 vWood;
#else
uniform mediump sampler2DArray uLeaf; varying vec3 vLeafUv;
${WHICH}
#endif
${COMMON}
const int BARKS[${BARK.length}] = int[${BARK.length}](${BARK.map(b => 'SURF_' + BARKS[b].toUpperCase()).join(', ')});
/** A picture's alpha, which filtering makes too thin from afar, as a clean edge one pixel wide. */
float leafEdge(float a, vec2 uv, float size) {
  vec2 x = dFdx(uv) * size, y = dFdy(uv) * size; float lod = max(.5 * log2(max(dot(x, x), dot(y, y))), 0.); a *= 1. + lod * .22; return clamp((a - .5) / max(fwidth(a), .02) + .5, 0., 1.);
}
`
// leaves without a highlight or a mirror: a third of the price. The sun comes round the edge of a bunch, and through the leaves.
const LIGHT = /* glsl */`
#include <lights_physical_pars_fragment>
float gSun = 1., gAo = 1., gLeaf = 0.; vec3 gPush = vec3(0.); // from the card to where the light enters the crown
void leafSun(const in IncidentLight l, const in vec3 p, const in vec3 n, const in vec3 v, const in vec3 cn, const in PhysicalMaterial m, inout ReflectedLight r) {
  float nl = dot(n, l.direction), front = mix(saturate(nl), saturate((nl + .4) / 1.4), gLeaf), into = pow(saturate(-dot(v, l.direction)), 4.);
  vec3 through = gLeaf * vec3(.8, 1.1, .3) * (.18 + .4 * into) * saturate(-nl); // only on the side away from the sun
  r.directDiffuse += l.color * m.diffuseContribution * mix(vec3(1), vec3(.76, .91, 1.02), gLeaf) * RECIPROCAL_PI * (front + through) * gSun; // a waxy leaf takes the yellow off the sun
}
#undef RE_Direct
#define RE_Direct leafSun
#undef RE_IndirectSpecular
`
const COLOUR = /* glsl */`
vec3 treeN;
#if LEVEL == 2
  float dn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))); // cards and groves come and go in dots
  if (dn < vTree.y || dn >= vTree.z) discard;
  vec2 cq = vCard.xy; float cut = .485, cell = 1. / ${f(VIEWS)}, line = 1. / ${f(FORMS.length)};
  vec2 dx = dFdx(cq) * ${f(1 / VIEWS / 2)}, dy = dFdy(cq) * ${f(1 / VIEWS / 2)}; float lod = clamp(.5 * log2(max(dot(dx, dx), dot(dy, dy)) * 4194304.), 0., 4.);
  // the picture's crown begins at BASE of the height, this tree's at vCard.z: stretch the two parts
  float per = vHalf.z * vCard.w / vHalf.y, f = .5 + cq.y / max(per, .01), b0 = BASE[int(vMix.w + .5)], f1 = f < vCard.z ? f * b0 / vCard.z : b0 + (f - vCard.z) * (1. - b0) / (1. - vCard.z);
  vec2 at = vec2(cq.x, clamp(cq.y + (f1 - f) * per, -1., 1.)) * cut + .5; vec4 shot = vec4(0.);
  #define SHOT(col, amount) if (amount > .01) shot += amount * textureLod(uShots, vec2((col + at.x) * cell, (vMix.w + at.y) * line), lod);
  float wl = 1. - vMix.z; SHOT(vCells.x, wl * (1. - vMix.x)) SHOT(vCells.y, wl * vMix.x) SHOT(vCells.z, vMix.z * (1. - vMix.y)) SHOT(vCells.w, vMix.z * vMix.y)
  shot.rgb /= max(shot.a, .02); // the gaps hold nothing, so filtering has only thinned the colour
  float edge = shot.a * (1. + lod * .16); edge = clamp((edge - .5) / max(fwidth(edge), .05) + .5, 0., 1.); if (edge < .05) discard;
  gLeaf = smoothstep(.24, .34, shot.r); float lum = max(shot.r - .3, 0.) * 2.;
  vec2 tilt = shot.gb * 2. - 1.; float toEye = sqrt(max(1. - dot(tilt, tilt), .05)); treeN = vRight * tilt.x + vUp * tilt.y + vToEye * toEye;
  // some bunches lighter: the way they face tells them apart
  float wave = .5 + .5 * sin(tilt.x * 5. + cq.x * 3. + vTree.x * 40.) * sin(tilt.y * 6. + cq.y * 4. + vTree.x * 23.);
  vec3 leafy = mix(vTint, vTurned, vLit.y) * lum * (.82 + .36 * wave); diffuseColor.rgb = mix(vWood * shot.r * 3.3, leafy, gLeaf);
  float tallness = vHalf.z, cb = vCard.z; vec3 R = vec3(vHalf.x * .79, (1. - cb) * tallness * .53, vHalf.x * .79), p = vRight * cq.x * vHalf.x + vUp * cq.y * vHalf.y; p.y -= (cb * .5 - .03) * tallness;
  float up = saturate(.5 + .5 * p.y / R.y), end; R.xz *= mix(1., mix(1.3, .4, up), vTree.w); p += vToEye * toEye * R.x * .7;
  gSun = mix(.6, exp(-sunPath(p * .97, R, uSunDir, end) * vLit.x), gLeaf); gPush = vToEye * toEye * R.x * .7 + uSunDir * (end + .6); gAo = mix(.55, 1., up) * mix(.7, 1., gLeaf);
  diffuseColor.a = edge;
#else
  gLeaf = step(.5, vLit.z); gAo = mix(.3, 1.05, vLit.x); treeN = vNormal; vec2 mx = dFdx(vLeafUv.xy), my = dFdy(vLeafUv.xy);
  if (gLeaf > .5) {
    vec4 t = texture(uLeaf, vLeafUv); // a spray seen from its edge would be a dark spike: let it go
    vec3 fx = dFdx(vViewPosition), fy = dFdy(vViewPosition); float facing = abs(dot(normalize(cross(fx, fy) + 1e-12), normalize(vViewPosition)));
    float edge = leafEdge(t.a * smoothstep(.03, .3, facing) * (NEARBY ? smoothstep(.6, 2.2, length(vViewPosition)) : 1.) /* nor a curtain when one looks out from among the boughs */, vLeafUv.xy, 512.); if (edge < .05) discard;
    diffuseColor.rgb = vTint * t.rgb * 2.; diffuseColor.a = edge; gSun = vLit.y;
  } else {
    vec3 t = vec3(1.); float low = 1. - smoothstep(0., 3., vLit.w); int style = int(vLeafUv.z + .5);
    if (NEARBY) { vec2 m = vLeafUv.xy; vec4 q = surfGrad(BARKS[style], m, mx, my, t);
      if (style == 1 || style == 6) { // cherry and birch: short dark lines round the stem
        vec2 g = m * vec2(9., 34.); g.x += fract(sin(floor(g.y) * 12.9898) * 43758.5) * 9.; float r = fract(sin(dot(floor(g), vec2(78.233, 12.9898))) * 43758.5);
        t *= 1. - (style == 6 ? .75 : .45) * step(.72, r) * smoothstep(.5, .3, abs(fract(g.y) - .5)) * smoothstep(.5, .4, abs(fract(g.x) - .5));
      } else if (style == 4) { float w = wear(m * vec2(2.2, 1.5), mx * vec2(2.2, 1.5), my * vec2(2.2, 1.5)).x; t *= mix(vec3(.62, .66, .5), vec3(1.35, 1.32, 1.1), smoothstep(.42, .5, w)); } // plane: plates that fall off
      vec3 up = normalize((viewMatrix * vec4(0., 1., 0., 0.)).xyz), side = normalize(cross(up, treeN) + 1e-5); treeN = normalize(treeN - side * q.y - up * q.z); }
    diffuseColor.rgb = mix(vTint * t, vec3(.045, .06, .018) * t, .45 * low * smoothstep(.6, 1.3, t.g)) * mix(.55, 1., smoothstep(0., .5, vLit.w)) * vLit.x; // moss and dirt low down
  }
#endif
`
const NORMAL = /* glsl */`
#if LEVEL == 2
  vec3 normal = normalize((viewMatrix * vec4(treeN, 0.)).xyz);
#else
  vec3 normal = normalize(treeN); // foliage: of the bunch, the same for both faces
#endif
  vec3 nonPerturbedNormal = normal;
`
// A neighbour's shadow falls on the round crown, not on the flat card: where the sun runs along the card, every fleck of it would be drawn out into a stripe.
const SHADOW_PARS = /* glsl */`
#include <shadowmap_pars_fragment>
#if LEVEL == 2 && defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 0
uniform mat4 directionalShadowMatrix[NUM_DIR_LIGHT_SHADOWS];
#if NUM_DIR_LIGHT_SHADOWS > 1 && defined(SHADOWMAP_TYPE_PCF)
/** sunShadow() of core/day.ts for a crown beyond 130 m, in eight looks spread over 1.4 m: the shadow of a tree is full of small holes, whose light scatters inside the crown it falls on and must not show as flecks. */
float cardShadow(vec3 a, float facing) {
  vec2 q = abs(a.xy - .5); float w = 1. - smoothstep(.44, .495, max(q.x, q.y)), s = 1.;
  if (w < 1.) { vec3 b = (uDayFar * vec4(a, 1.)).xyz; vec2 e = abs(b.xy - .5); float in_ = 1. - smoothstep(.46, .5, max(e.x, e.y)); if (in_ > 0.) s = mix(1., LOOK4(1, b.xy, uDayPenumbra.w, b.z) * .25, in_); }
  if (w > 0.) { float m = length(vec3(directionalShadowMatrix[0][0][0], directionalShadowMatrix[0][1][0], directionalShadowMatrix[0][2][0])); // share of the map a metre takes
    s = mix(s, smoothstep(.2, .85, (LOOK4(0, a.xy, 1.4 * m, a.z) + LOOK4(0, a.xy, vec2(.55, -.55) * m, a.z)) * .125), w); }
  return s;
}
#endif
#endif
`
const SHADOW = /* glsl */`
#if LEVEL == 2 && defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 0
  vec4 treeCoord[1]; treeCoord[0] = vDirectionalShadowCoord[0]; treeCoord[0].xyz += mat3(directionalShadowMatrix[0]) * gPush;
  #define vDirectionalShadowCoord treeCoord
#if NUM_DIR_LIGHT_SHADOWS > 1 && defined(SHADOWMAP_TYPE_PCF)
  #define sunShadow cardShadow
#endif
#endif
#include <lights_fragment_begin>
`
// leaves take less of a street lamp than the ground does, and greyer (share() has added the full amount)
const LAMP = /* glsl */`
#include <emissivemap_fragment>
totalEmissiveRadiance += (mix(diffuseColor.rgb, vec3(dot(diffuseColor.rgb, vec3(.3, .6, .1))), .55) * .4 - diffuseColor.rgb) * lampHere * gLeaf;
`

export function treeMaterial(level: number, u: Uniforms, clump = false, twiggy = false): Material {
  const depth = level === CASTER || level === SOLID
  const m = depth ? new MeshDepthMaterial() : new MeshStandardMaterial({ roughness: 1, envMapIntensity: .8 })
  m.side = m.shadowSide = level === FAR ? FrontSide : DoubleSide
  m.alphaToCoverage = !depth // soft leaf edges, also in the canvas's own alpha: layers/trees.ts puts black behind the canvas. (Blending that kept it opaque cost 5 ms.)
  const near = level === NEAR || level === MID || level === CLOSE; m.defines = { ...m.defines, LEVEL: near ? NEAR : level }
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u, { uDayTime: day.u.uDayTime, uSway, uLevel: { value: near ? twiggy ? TWIGGY : level : +clump } })
    s.vertexShader = 'uniform vec3 uSunDir, uSway; uniform float uDayTime;\n' + PARS + s.vertexShader
      .replace('void main() {', 'void main() {\n vec3 treeP, treeN; treeVertex(treeP, treeN);')
      .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = treeN;')
      .replace('#include <begin_vertex>', 'vec3 transformed = treeP;')
      .replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\n#ifdef USE_SHADOWMAP\n worldPosition.xyz += uSunDir * treePush;\n#endif')
    if (depth) {
      s.fragmentShader = 'uniform mediump sampler2DArray uLeaf; varying vec3 vLeafUv; varying vec4 vLit;\n' + s.fragmentShader.replace('void main() {', level === CASTER
        ? 'void main() {\n if (vLit.z > .5 && texture(uLeaf, vLeafUv).a < .45) discard;'
        : 'void main() {\n if (vLit.z > .5 && fract(sin(dot(floor(gl_FragCoord.xy / 3.), vec2(12.9898, 78.233))) * 43758.5453) < .3) discard;') // sun flecks
      return
    }
    s.fragmentShader = FRAG_PARS + s.fragmentShader
      .replace('#include <shadowmap_pars_fragment>', SHADOW_PARS)
      .replace('#include <lights_physical_pars_fragment>', LIGHT)
      .replace('#include <color_fragment>', COLOUR)
      .replace('#include <normal_fragment_begin>', NORMAL)
      .replace('#include <emissivemap_fragment>', LAMP)
      .replace('#include <lights_fragment_begin>', SHADOW)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.indirectDiffuse *= gAo;')
  }
  m.customProgramCacheKey = () => `trees ${near ? NEAR : level}`
  return share(m)
}

/** For bake.ts: brightness (wood below .3, leaves above), the normal's two slopes across the picture, coverage. */
export const bakeMaterial = (u: Uniforms) => new ShaderMaterial({
  side: DoubleSide, defines: { LEVEL: BAKE }, uniforms: { ...u, uRow: { value: 0 }, uBox: { value: new Vector3() }, uDayTime: { value: 0 } },
  vertexShader: `uniform vec3 uSunDir; uniform float uDayTime;\n${PARS}\nvarying vec3 vN;\nvoid main() { vec3 P, N; treeVertex(P, N); vN = N; gl_Position = vec4(P, 1.); }`,
  fragmentShader: /* glsl */`
uniform mediump sampler2DArray uLeaf; varying vec3 vLeafUv, vN; varying vec4 vLit;
void main() {
  float light;
  if (vLit.z > .5) { vec4 t = texture(uLeaf, vLeafUv); if (t.a < .42) discard; light = .3 + .5 * clamp(t.g * 2. * mix(.78, 1.05, vLit.x), .12, 1.4); }
  else light = .24 * vLit.x;
  vec3 n = normalize(vN); if (n.z < 0.) n = normalize(vec3(n.xy, .1));
  gl_FragColor = vec4(light, n.xy * .5 + .5, 1.);
}`,
})
