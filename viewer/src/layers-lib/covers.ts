import { DataTexture, FloatType, RGBAFormat } from 'three'
// The looks of manholes, drains and patches (layers/covers.ts), for the one program of layers-lib/fittings.ts.
export const COVERS = 140 // m, how far they are seen
/** The pieces of iron of each kind, from the ground up: painted in a loop from a table, because written out one call after another they took Direct3D 1.6 s to build. Metres; everything is mirrored left and right, up and down.
 *  middle x, y | half its width, half its height (R: round, the width is its radius) | colour, roughness | the middle's y counts from the upper edge of the lid, 1 = size counts from the edge (2: only the width), half the width of its line (0: filled), 1 = more or less worn, .7 = the same but no metal, 2 = the cast pattern */
const R = 9, IRON: Record<number, number[][]> = (() => {
  const lid = (k: number, r: number) => { const o = (e: number) => [0, 0, r + e, k || r + e]; return [[...o(.065), .115, .105, .095, .5, 0, 0, 0, 1], [...o(.012), .008, .008, .008, .9, 0, 0, 0, 0], [...o(0), 0, 0, 0, 0, 0, 0, 0, 2], [0, 0, .085, k || .085, .12, .11, .1, .45, 0, 0, 0, 1], // collar, seam, lid, a plain boss in the middle
    [...o(-.025), .11, .1, .092, .45, 0, 0, .022, 1], [r - .08, 0, .018, R, .004, .004, .004, 1, 0, 0, 0, 0]] } // a plain outer ring, two pick holes
  const vault = [[0, 0, -.006, -.006, .13, .125, .118, .45, 0, 1, 0, 1], [0, 0, -.032, -.032, .01, .01, .01, .9, 0, 1, 0, 0], [0, 0, -.04, -.04, 0, 0, 0, 0, 0, 1, 0, 2], [0, -.11, .04, .011, .006, .006, .006, .9, 1, 0, 0, 0]] // tread plate in a frame, two grips
  const box = (c: number[]) => [[0, 0, -.025, -.025, ...c, .9, 0, 1, 0, .7], [0, 0, -.025, -.025, .03, .03, .03, .7, 0, 1, .005, 0], [0, .18, .016, R, .02, .02, .02, .6, 0, 0, 0, 0], [0, 0, .07, .022, .11, .11, .11, .5, 0, 0, 0, 0]]
  return { 0: lid(R, .35), 1: lid(0, .33), // manholes, round and square
    2: [[0, 0, -.008, -.008, .1, .092, .082, .5, 0, 1, 0, 1], [0, 0, .222, .297, .012, .01, .008, .9, 0, 0, 0, 0], [0, 0, .212, .287, .15, .14, .128, .36, 0, 0, 0, 1], [0, 0, .18, .262, 0, 0, 0, 0, 0, 0, 0, 2]], // storm drain: frame, grate, slots you can look down into
    3: [[0, 0, .14, R, .09, .082, .072, .55, 0, 0, 0, 1], [0, 0, .108, R, .008, .008, .008, .9, 0, 0, 0, 0], [0, 0, .098, R, .15, .14, .125, .4, 0, 0, 0, 1], [0, 0, .062, R, .035, .028, .022, .7, 0, 0, .009, 0], [0, 0, .038, .009, .01, .01, .01, .9, 0, 0, 0, 0]], // water valve
    4: box([.27, .255, .225]), 7: box([.2, .2, .2]), 5: vault, 6: [...vault, [0, 0, -.04, .007, .008, .008, .008, .9, 0, 2, 0, 0]] } // junction box of concrete or fibreglass; steel lid; telecom vault in two parts
})()
const PIECES = 6; export const iron = (() => { const d = new Float32Array(9 * PIECES * 12); for (let k = 0; k < 9; k++) for (let i = 0; i < PIECES; i++) d.set(IRON[k]?.[i] ?? [0, 0, -9, -9], (k * PIECES + i) * 12); const t = new DataTexture(d, PIECES * 3, 9, RGBAFormat, FloatType); t.needsUpdate = true; return t })()

/** What it reads, by the names of layers-lib/fittings.ts: vQ metres from its middle, vNum its size, vRect kind, type, seed, vOne and vTwo its axes in the world. */
export const COVER = /* glsl */`
uniform highp sampler2D uIron;
float cvRough = .95, cvMetal = 0.; vec2 cvSlope = vec2(0.);
vec4 cvPaint() {
  vec3 e = cameraPosition - vDay, vEye = vec3(dot(e, vOne), dot(e, cross(vTwo, vOne)), dot(e, vTwo)); vec2 vP = vQ, vSize = vNum; vec4 vInfo = vRect;
  int kind = int(vInfo.x + .5), type = int(vInfo.y + .5); bool walk = type >= 128; type &= 127;
  float seed = vInfo.z / 255., wear = .8 + .45 * seed, px = max(length(fwidth(vP)) * .7, 1e-4), r = length(vP), alpha = kind == 0 || kind == 3 ? clamp(.5 - (r - vSize.x * .5) / px, 0., 1.) : 1.; vec2 p = vP, half_ = vSize * .5;
  // what surrounds the iron: newer asphalt in the road, a mortar ring in the sidewalk; a repair patch; the edge of a box
  float grain = surf(walk || kind == 4 ? SURF_CONCRETE : SURF_ASPHALT, kind == 4 ? p + seed : vDay.xz).x, speck = 1. + .2 * (fract(sin(dot(floor(vDay.xz * 40.), vec2(12.99, 78.23))) * 43758.5) - .5) * (1. - smoothstep(.01, .03, px));
  vec3 col = (walk ? vec3(.22, .21, .19) : vec3(.1, .098, .095)) * grain * speck;
  if (kind == 4) { wear = (.75 + .4 * seed) * grain; col = vec3(.09, .088, .082); }
  if (kind == 7) { vec2 q = abs(p) - half_; float seam = clamp(.5 + (max(q.x, q.y) + .018 + .006 * sin(p.x * 23. + p.y * 31.)) / px, 0., 1.); col = mix(vec3(.09, .088, .087) * (.8 + .7 * seed) * grain * speck, vec3(.025), seam); cvRough = mix(.95, .55, seam); } // with a tar seam
  // the cast pattern: three sets of bars, raised, across the directions A, B and C, filtered to their mean once they are finer than a pixel. Squares, rings, diamonds; tread plate; the slots of a drain, and the same 5 cm down as the eye sees them
  int look = type == 1 ? 1 : type == 2 || seed > .7 ? 2 : 0; vec2 A = vec2(1., 0.), B = vec2(0., 1.), C = vec2(0.); vec3 t, pitch = vec3(.06), duty = vec3(.62, .62, 2.);
  if (kind == 2) { A = B; t = vec3(p.y + .04, p.y - vEye.z / max(vEye.y, .15 * length(vEye)) * .05 + .04, 0.); pitch = vec3(.08); duty = vec3(.5, .5, 2.); }
  else {
    if (kind > 2) { vec2 c = floor(p / .07); C = vec2(.7071, mod(c.x + c.y, 2.) < .5 ? .7071 : -.7071); pitch = vec3(.07, .07, .035); duty = vec3(.75, .75, .4); }
    else if (look == 1) { A = p / max(r, 1e-4); pitch.x = .055; duty.xy = vec2(.55, 2.); }
    else if (look == 2) { A = vec2(.7071); B = vec2(.7071, -.7071); pitch = vec3(.065); }
    t = vec3(dot(p, A), dot(p, B), dot(p, C));
  }
  vec3 f = fract(t / pitch) - .5, up = clamp(.5 - (abs(f) - .5 * duty) * pitch / max(px, .004), 0., 1.), far = smoothstep(.3, .8, px / pitch), b = mix(up, min(duty, 1.), far), s = -sign(f) * step(.001, up) * step(up, vec3(.999)) * b.yzx * b.zxy * .006 / max(px, .004) * (1. - smoothstep(.008, .03, px));
  float h = b.x * b.y * b.z, rough = mix(.75, .38, h), metal = .55 * h + .2; vec2 slope = A * s.x + B * s.y + C * s.z; vec3 relief = mix(vec3(.028, .022, .018), vec3(.17, .16, .15) * wear, h); // dark in the hollows, worn bright on top
  if (kind > 2) relief = mix(relief, vec3(.07, .068, .064) * wear, .42);
  if (kind == 2) { vec2 q = p - vEye.xz / max(vEye.y, .15 * length(vEye)) * .05; relief = mix(vec3(.15, .14, .128) * wear, mix(vec3(.04, .028, .02), vec3(.001), b.y * step(abs(q.x), .18) * step(abs(q.y), .262)), b.x);
    rough = mix(.36, 1., b.x); metal = .5 - .5 * b.x; slope = vec2(0., (1. - b.x) * sign(f.x) * smoothstep(.25, .425, abs(f.x)) * .5 * (1. - smoothstep(.006, .025, px))); }
  int row = (kind == 4 && type == 1 ? 7 : kind == 7 ? 8 : kind);
  for (int i = 0; i < ${PIECES}; i++) {
    vec4 at = texelFetch(uIron, ivec2(i * 3, row), 0), of = texelFetch(uIron, ivec2(i * 3 + 1, row), 0), how = texelFetch(uIron, ivec2(i * 3 + 2, row), 0);
    vec2 q = abs(abs(p) - at.xy - vec2(0., how.x * half_.y)), size = at.zw + half_ * vec2(how.y > 0. ? 1. : 0., how.y == 1. ? 1. : 0.); float d = at.w > 8. ? length(q) - at.z : max(q.x - size.x, q.y - size.y); if (how.z > 0.) d = abs(d) - how.z;
    float a = clamp(.5 - d / px, 0., 1.); bool c = how.w > 1.5; col = mix(col, c ? relief : of.rgb * (how.w > .5 ? wear : 1.), a); cvRough = mix(cvRough, c ? rough : of.w, a); cvMetal = mix(cvMetal, c ? metal : how.w == 0. || how.w == 1. ? .5 : 0., a); cvSlope = mix(cvSlope, c ? slope : vec2(0.), a);
  }
  if (kind == 3) cvSlope = p / .098 * .25 * smoothstep(.06, .098, r) * step(r, .098);
  return vec4(col, alpha * (1. - smoothstep(${(COVERS - 50).toFixed(1)}, ${COVERS.toFixed(1)}, distance(vDay, cameraPosition))));
}
`
