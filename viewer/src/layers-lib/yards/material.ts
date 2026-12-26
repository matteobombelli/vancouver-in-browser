// The five shapes of a garden. Fences are thin boxes: the shader works out where the line of sight meets boards, pickets, rails and posts inside the box,
// and how much of the pixel they cover, so ten triangles hold every picket at any distance. Hedges and bushes are a solid leafy lump with cards of leaves on it.
import { BoxGeometry, BufferAttribute, CylinderGeometry, DoubleSide, FrontSide, InstancedBufferAttribute, InstancedBufferGeometry, MeshDepthMaterial, MeshStandardMaterial, type BufferGeometry, type IUniform, type Material } from 'three'
import { day, share } from '../../core/day'
import { SURFACES } from '../../core/surfaces'
import { GRID, streetUniforms } from '../ground/detail'
import { PANEL_REACH, SIZE, type Part } from './data'
import { SPRAY as S } from './leaves'

/** Cards of leaves on a bush: all of them near by, FEW from where a cell may switch (NEAR metres) on. */
export const CARDS = 44, FEW = 12, NEAR = 45
/** a crossing over a kerb: how high the kerb stands, how far the flares reach to either side */
const KERB = .15, FLARE = .35
const inst = (g: BufferGeometry, part: Part, most: number) => {
  const i = new InstancedBufferGeometry(); i.index = g.index; for (const [k, a] of Object.entries(g.attributes)) i.setAttribute(k, a)
  for (let k = 0; k < SIZE[part] / 4; k++) i.setAttribute('a' + k, new InstancedBufferAttribute(new Float32Array(most * 4), 4)); i.instanceCount = 0; return i
}
const mesh = (p: number[], n: number[], ix: number[]) => { const g = new InstancedBufferGeometry(); g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3)); g.setAttribute('normal', new BufferAttribute(new Float32Array(n), 3)); g.setIndex(ix); return g }
/** Without its underside, which nobody sees. */
function open(g: BufferGeometry) { const n = g.attributes.normal, a = g.index!.array, o: number[] = []; for (let i = 0; i < a.length; i += 3) if (n.getY(a[i]) > -.5) o.push(a[i], a[i + 1], a[i + 2]); g.setIndex(o); g.deleteAttribute('uv'); return g }
export const shapes: Record<Part, (most: number, few?: boolean) => InstancedBufferGeometry> = {
  panel: most => inst(open(new BoxGeometry(1, 1, 1).translate(.5, .5, 0)), 'panel', most),
  block: most => inst(open(new BoxGeometry(1, 1, 1).translate(0, .5, 0)), 'block', most),
  round: most => inst(open(new CylinderGeometry(.5, .5, 1, 14).translate(0, .5, 0)), 'round', most),
  /** x along 0..1, the cross-section in y (0..1) and z (-1..1), closed ends. The shader rounds and dents it. */
  lump: most => {
    const C = [[-1, 0], [-1, .45], [-.93, .84], [-.55, 1], [.55, 1], [.93, .84], [1, .45], [1, 0]], m = C.length, N = 3, p: number[] = [], n: number[] = [], ix: number[] = []
    for (let i = 0; i < N; i++) for (const [z, y] of C) { const u = Math.max(0, y - .45) * 1.6, q = Math.hypot(z, u); p.push(i / (N - 1), y, z); n.push(0, u / q, z / q) }
    for (let i = 0; i < N - 1; i++) for (let k = 0; k < m - 1; k++) { const a = i * m + k; ix.push(a, a + 1, a + m, a + 1, a + m + 1, a + m) }
    for (const e of [0, 1]) {
      const b = p.length / 3; p.push(e, 0, 0); n.push(e * 2 - 1, .1, 0); for (const [z, y] of C) { p.push(e, y, z); n.push((e * 2 - 1) * .8, y * .4, z * .5) }
      for (let k = 1; k < m; k++) if (e) ix.push(b, b + k, b + k + 1); else ix.push(b, b + k + 1, b + k)
    }
    return inst(mesh(p, n, ix), 'lump', most)
  },
  leaf: (most, few) => {
    const p: number[] = [], ix: number[] = []; for (let i = 0; i < (few ? FEW : CARDS); i++) { const b = i * 4; p.push(-1, -1, i, 1, -1, i, 1, 1, i, -1, 1, i); ix.push(b, b + 1, b + 2, b, b + 2, b + 3) }
    return inst(mesh(p, p.map(() => 0), ix), 'leaf', most)
  },
}
const HASH = /* glsl */`
float yHash(vec2 p) { vec3 q = fract(p.xyx * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float yNoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(yHash(i), yHash(i + vec2(1, 0)), f.x), mix(yHash(i + vec2(0, 1)), yHash(i + 1.), f.x), f.y); }
`
/** For the pixels the same noise is read from the ground's picture of it: four hashes a call are a tenth of the time these shaders take to build */
const PIXEL = HASH.replace(/float yNoise.*/, `uniform sampler2D uStreet; float yNoise(vec2 p) { return textureLod(uStreet, p * ${1 / GRID}, 0.).g; }`)
const VERT = HASH + /* glsl */`
uniform float uDayTime, uYardAir; uniform vec4 uYardEye;                             // w = 1 / quality.range: on a weak machine everything counts as farther away
/** things sink away before they are too small to see; the shadow pass has another camera, so the eye is a uniform */
float yShown(vec3 at, float reach) { return 1. - smoothstep(reach * .72, reach, distance(uYardEye.xyz, at) * uYardEye.w); }
/** beds, paving, furniture and leaves go sooner when seen from the air (uYardAir > 1): the picture on the ground has the beds and the paving too */
float ySmall(vec3 at, float reach) { return yShown(at, reach / uYardAir); }
vec2 yWind(vec2 at, float ph) { float gust = yNoise(at * .12 - uDayTime * vec2(.35, .2)); return vec2(1., .6) * gust * (.012 + .016 * sin(uDayTime * 2.1 + ph * 6.3 + at.x * .7)); }
`
// ---- fences ----------------------------------------------------------------------------------------------------------------------
const PANEL_V = VERT + /* glsl */`
const float yFar[7] = float[7](${PANEL_REACH.map(v => v.toFixed(1)).join()});
attribute vec4 a0, a1, a2;                                             // start, height | run, kind + 16 x (gate 1, free start 2, free end 4) | colour, seed
varying vec3 vL, vEyeL; flat varying vec4 vF, vC, vRail, vThick; flat varying vec3 vDir;
/** where the level bars of each kind run (middle, half the height; -9 = none): rails, the frame of a lattice, the boards of a ranch fence */
void yRails(int kind, float H, bool gate) {
  vThick = vec4(kind == 6 ? .06 : kind > 3 ? .02 : .044); if (kind == 1) vThick.zw = vec2(.0225);
  vRail = kind == 0 ? vec4(.2, H - .24, H > 1.5 ? H * .55 : -9., -9.) : kind == 1 ? vec4(.2, H - .55, H - .3775, H + .0025) : kind == 2 ? vec4(-9.) : kind == 3 ? vec4(.2, H - .24, -9., -9.) : kind == 4 ? vec4(.2, H - .11, H - .0025, -9.)
    : kind == 5 ? vec4(H, gate ? .06 : -9., -9., -9.) : vec4(H - .1, .18, H > 1.02 ? H * .5 + .04 : -9., -9.);
}
void yard(out vec3 P, out vec3 N) {
  float L = max(length(a1.xz), .01), flags = floor(a1.w / 16.), kind = a1.w - flags * 16., s = yShown(a0.xyz, yFar[int(kind)]), sink = (1. - s) * (a0.w + .3); vec2 d = a1.xz / L;
  float ea = mod(floor(flags / 2.), 2.), eb = floor(flags / 4.);
  vL = vec3(position.x < .5 ? -.055 * ea : L + .055 * eb, mix(-.15, a0.w + .1, position.y), position.z * .13);
  vec3 e = uYardEye.xyz - a0.xyz; float du = dot(e.xz, d); vEyeL = vec3(du, e.y - a1.y / L * du + sink, dot(e.xz, vec2(-d.y, d.x)));
  P = a0.xyz + vec3(d.x, 0., d.y) * vL.x + vec3(0., vL.y - sink + a1.y / L * vL.x, 0.) + vec3(-d.y, 0., d.x) * vL.z;
  vF = vec4(L, a0.w, kind, mod(flags, 2.)); vC = a2; yRails(int(kind + .5), a0.w, vF.w > .5); vDir = vec3(d, a1.y / L);
  N = vec3(d.x * normal.x - d.y * normal.z, normal.y, d.y * normal.x + d.x * normal.z); if (s <= 0.) P = vec3(0);
}
`
const PANEL_F = PIXEL + /* glsl */`
uniform float uYardPx;                                                 // metres a pixel covers at 1 m
varying vec3 vL, vEyeL; flat varying vec4 vF, vC, vRail, vThick; flat varying vec3 vDir;
vec3 yN = vec3(0), yCol = vec3(0); float yA = 0., yPxU, yPxV, yFacing, yT = .065; vec2 yK, yP;   // normal, colour and cover so far; pixel size; side of the eye; half the thickness; slope of the view; where it enters
/** share of a pixel f wide round x that lies in a..b */
float yIn(float x, float a, float b, float f) { return clamp((min(x + f * .5, b) - max(x - f * .5, a)) / f, 0., 1.); }
/** the same for bars from a to b, repeated every p */
float yBars(float x, float a, float b, float p, float f) { float w = b - a; if (w >= p) return 1.; float lo = (x - a - f * .5) / p, hi = lo + f / p; vec2 k = vec2(floor(lo), floor(hi)) * (w / p) + min(vec2(fract(lo), fract(hi)), w / p); return clamp((k.y - k.x) * p / f, 0., 1.); }
vec4 yIn(vec4 x, vec4 a, vec4 b, float f) { return clamp((min(x + f * .5, b) - max(x - f * .5, a)) / f, 0., 1.); }
/** how deep the plane at w lies along the way in */
float yDeep(float w) { return yT - w * yFacing; }
/** where a line of sight may enter to meet a..b between two depths */
vec2 yReach(vec2 s, float k, float a, float b) { return vec2(a - max(k * s.x, k * s.y), b - min(k * s.x, k * s.y)); }
vec2 ySpan(float w0, float w1) { float a = yDeep(w0), b = yDeep(w1); return vec2(min(a, b), max(a, b)); }
/** Where the boards of the two pictures lie, so that each board here shows one whole board there. */
const float yUp[8] = float[8](.295, .404, .508, .61, .719, .829, .942, .06);
bool wood0(int kind) { return kind <= 2 || kind == 6; }
/** What is in the way of a line of sight: boards or bars on the +w side; level rails and posts behind them. How much of the pixel each covers is worked out for all alike, then the nearer laid over the farther.
 *  Direct3D's compiler writes every call out again and takes more than twice as long for twice the code: so boards and slats are one piece of code with the axes swapped, four rails and four uprights are done at once, and the photo is read in one place, for what shows most here. */
void yFence() {
  float L = vF.x, H = vF.y; int kind = int(vF.z + .5); bool gate = vF.w > .5; vec3 e = vL - vEyeL; float dist = length(e), px = dist * uYardPx; yFacing = e.z > 0. ? -1. : 1.;
  yK = e.xy / max(abs(e.z), dist * .035); yP = vL.xy - yK * abs(vL.z - yT * yFacing);
  yPxU = clamp(abs(dFdx(vL.x)) + abs(dFdy(vL.x)), px, px * 14.); yPxV = clamp(abs(dFdx(vL.y)) + abs(dFdy(vL.y)), px, px * 14.);
  vec3 base = vC.rgb, face = vec3(0, 0, yFacing);
  if (px > .075) {                                                      // a picket is smaller than a pixel: what the bars below come to on average
    float c = kind == 0 ? .97 : kind == 1 ? .93 : kind == 2 ? .86 : kind == 3 ? .7 : kind == 4 ? .24 : kind == 5 ? .16 : .3;
    yA = (1. - pow(1. - c, clamp(dist / max(abs(e.z), .05), 1., 4.))) * yIn(yP.x, 0., L, yPxU) * yIn(yP.y, .03, H + .03, yPxV); yCol = base * (wood0(kind) ? .84 : .95) * yA; yN = vec3(0, .15, yFacing) * yA;
  } else {
    float seed = vC.a, age = fract(seed * 7.31) * (kind == 2 ? .8 : kind == 3 ? .25 : 1.), lift = gate ? .07 : .04, a0 = gate ? .012 : 0., a1 = gate ? L - .012 : L, top = kind == 1 ? H - .38 : H, both = (yPxU + yPxV) * .7;
    // boards. x: across them, y: along
    bool level = kind == 2, weave; vec2 s = kind == 4 ? ySpan(-.008, .008) : ySpan(0., .02), K = level ? yK.yx : yK, P = level ? yP.yx : yP, F = level ? vec2(yPxV, yPxU) : vec2(yPxU, yPxV), q = P + K * s.x, along, U, V; float B = 0., shade = 1., id = 5.; vec3 n = face;
    weave = kind == 5 || kind == 1 && q.y > top; along = vec2(q.x, 0.);
    if (weave) {                                                        // chain link, or a lattice on top
      vec4 w = kind == 5 ? vec4(.0064, .07, .03, H) : vec4(.045, .118, top, H); q = yP + yK * yDeep(kind == 5 ? 0. : .008); float one = yBars(q.x + q.y, 0., w.x, w.y, both), two = yBars(q.x - q.y, 0., w.x, w.y, both);
      B = (1. - (1. - one) * (1. - two)) * yIn(q.x, 0., L, yPxU) * yIn(q.y, w.z, w.w, yPxV); shade = kind == 5 ? .9 : one > .5 ? 1. : .78; if (kind == 5) n = vec3(0, .447, yFacing * .894);
    } else if (kind != 6) {
      float p = kind < 2 ? .142 : level ? .105 : kind == 3 ? .115 : .11, wide = level ? .09 : kind == 3 ? .072 : .016, o = level ? lift : a0; if (!level) p = (a1 - a0) / max(1., floor((a1 - a0) / p + .5)); if (kind < 2) wide = p - .0035;
      float mid = level ? 0. : (p - wide) * .5; id = floor((q.x - o) / p); float f = q.x - o - id * p, x = f - mid - wide * .5, r = wide * .5 - abs(x), tip = 0.; bool edge = r < 0.;
      if (kind == 3) { tip = seed < .55 ? max(0., abs(x) - .004) * 1.15 : seed < .8 ? x * x * 14. : 0.; if (gate) top += .05; } else if (kind == 0) { if (seed > .82) tip = max(0., abs(x) - .045); else if (seed < .5) top -= .012 * yHash(vec2(id, 3.)); }
      U = yReach(s, K.x, o + mid, o + mid + wide); V = yReach(s, K.y, level ? a0 : kind == 4 ? .1 : lift, level ? a1 : top - tip); vec2 ends = level ? vec2(U.x, lift + floor((H - lift) / p) * p - .015) : vec2(a0, a1) + vec2(-.05, .05) * abs(K.x);
      B = yBars(P.x, U.x, U.y, p, F.x) * yIn(P.y, V.x, V.y, F.y) * yIn(P.x, ends.x, ends.y, F.x);
      if (!level && q.y > top - tip && K.y < 0.) n = vec3(0, 1, 0); else if (edge) { float to = K.x > 0. ? -1. : 1.; n = level ? vec3(0., to, 0.) : vec3(to, 0., 0.); if (level) shade = .7; }
      if (!level && kind != 4) shade = mix(.62, 1., smoothstep(-.05, .35, q.y + .08 * yNoise(vec2(q.x * 9., 1.))));                                                                               // splashed with earth at the foot
      if (kind < 2) { shade *= 1. - .6 * (1. - smoothstep(0., .004 + yPxU, r)) * min(1., .012 / (yPxU + .004)); if (!edge) n.x += sign(x) * .3 * (1. - smoothstep(0., .008, r)); }   // eased edges, dark joints
      along = vec2(q.y, x); id += floor(seed * 90.);
    }
    // rails; half a post at either end (the next panel has the other half) and the uprights of a gate
    bool iron = kind == 4 || kind == 5; vec4 mids = vec4(0., L, gate && kind != 5 ? vec2(a0 + .035, a1 - .035) : vec2(-9.)); float ph = H + (kind == 0 ? .02 : kind == 1 ? .05 : kind == 2 ? -.02 : kind == 3 ? 0. : kind == 4 ? .06 : kind == 5 ? .04 : .08), pr = iron ? .026 : .046;
    vec2 sr = iron ? ySpan(-.02, .02) : kind == 6 ? ySpan(-.02, .025) : ySpan(-.042, kind == 1 ? .03 : 0.), sp = iron ? ySpan(-.026, .026) : kind == 6 ? ySpan(-.05, .05) : ySpan(-.063, kind == 1 ? .03 : -.002), X = yReach(sr, yK.x, a0, a1), Y = yReach(sp, yK.x, 0., 0.), Z = yReach(sp, yK.y, 0., 0.), at = yP + yK * sr.x, on = yP + yK * sp.x;
    V = yReach(sr, yK.y, 0., 0.); vec4 rails = yIn(vec4(yP.y), vRail - vThick + V.x, vRail + vThick + V.y, yPxV) * yIn(yP.x, X.x, X.y, yPxU), half_ = vec4(pr, pr, .035, .035);
    vec4 posts = yIn(vec4(yP.x), mids - half_ + Y.x, mids + half_ + Y.y, yPxU) * yIn(vec4(yP.y), vec4(-.2, -.2, .06, .06) + Z.x, vec4(ph, ph, H - .04, H - .04) + Z.y, yPxV);
    float R = min(dot(rails, vec4(1)), 1.), Q = min(dot(posts, vec4(1)), 1.), off = dot(posts, yP.x + yK.x * sp.x - mids) / max(Q, 1e-4), lid = dot(rails, step(vRail + vThick, at.yyyy)) / max(R, 1e-4);
    R *= 1. - Q; if (yFacing > 0.) { Q *= 1. - B; R *= 1. - B; } else B *= 1. - Q - R;
    yA = min(B + R + Q, 1.); yCol = base * (B * shade + (R + Q) * (kind == 6 ? 1. : .95)); vec2 bump = vec2(0);
    if (kind < 4 || kind == 6) {                                        // the grain of what shows most here, silver with the years
      bool upright = !level && !weave; if (Q > max(B, R)) { along = vec2(vL.y, off); id = 43.; upright = true; } else if (R > B) { along = vec2(vL.x, dot(rails, vL.y - vRail) / max(dot(rails, vec4(1)), 1e-4)); id = 11. + floor(dot(rails, vec4(0, 1, 2, 3)) + .5); upright = false; } else if (upright && n.z != 0.) bump = vec2(.6);
      float h = yHash(vec2(id, seed * 57.)), k = floor(h * 87.99); vec3 t; vec2 f = vec2(yPxU, yPxV) * .7, m = upright ? vec2((yUp[int(mod(k, 8.))] + along.y * .72) * 1.25, along.x + k * .37) : vec2(along.x + k * .37, (.13 + .0914 * mod(k, 11.)) * 1.1 + along.y * .9);
      vec4 g = surfGrad(upright ? SURF_BOARD : SURF_CEDAR, m, vec2(f.x, 0.), vec2(0., f.y), t); vec3 c = yCol * t * (.88 + .24 * h); c = mix(c, vec3(dot(c, vec3(.33))) * vec3(1.02, 1., .95), age * (.35 + .4 * h)); yCol = kind == 3 ? mix(yCol, c, .35 + .3 * age) : c;   // paint hides most of the grain
      n.xy -= g.yz * bump * (kind == 3 ? .4 : 1.);
    }
    yN = n * B + mix(face, vec3(0, 1, 0), lid) * R + (on.y > ph ? vec3(0, 1, 0) : abs(off) > pr ? vec3(sign(off), 0., 0.) : face) * Q;
  }
  if (gate) { float y = min(H * .72, 1.05), c = yIn(yP.x, L - .15, L - .07, yPxU) * yIn(yP.y, y - .05, y + .05, yPxV); yCol = mix(yCol, vec3(.02) * yA, c); }
}
`
// ---- walks, boxes, pots ----------------------------------------------------------------------------------------------------------
const BLOCK_V = VERT + /* glsl */`
attribute vec4 a0, a1, a2, a3;                                         // middle of the foot, yaw | size, rise along it | colour, surface + seed | rise across it, taper, lies on the ground, reach
varying vec3 vP, vNl; flat varying vec3 vS; flat varying vec4 vC; flat varying float vLies;
void yard(out vec3 P, out vec3 N) {
  float s = ySmall(a0.xyz, a3.w), c = cos(a0.w), k = sin(a0.w); vec3 q = position, n = normal; float slope = step(1.5, a3.z); vLies = min(a3.z, 1.);
  if (a3.z > .5 && a3.y < 0.) { vec2 h = a1.xz * .5, m = max(h + a3.y * q.y, h * .3); q.xz *= m / h; n = normalize(n + vec3(sign(position.x), 0., sign(position.z)) * .25 * step(.5, n.y)); }   // a bed: heaped soil
  else q.xz *= a3.y < 0. ? 1. + a3.y * (1. - q.y) : 1. - a3.y * (1. - q.y);
  if (slope > .5 && abs(n.x) > .5) { q.x += sign(q.x) * (1. - position.y) * (.5 - position.z) * ${FLARE.toFixed(2)} * a1.y / ${KERB.toFixed(2)} / a1.x; n = normalize(vec3(sign(n.x) * ${KERB.toFixed(2)}, ${FLARE.toFixed(2)}, 0.)); }   // an apron over a kerb: its sides slope away, wide at the kerb, to nothing at the gutter
  vP = q * a1.xyz; vS = a1.xyz; vNl = n; vC = a2;                       // what lies on the ground sinks into it by its own thickness only
  P = a0.xyz + vec3(c * vP.x + k * vP.z, vP.y * mix(s, 1., vLies) + a1.w * q.z + a3.x * vP.x - vLies * (1. - s) * (.12 + slope * .1), -k * vP.x + c * vP.z);
  if (abs(n.y) > .5) n = normalize(vec3(n.x - a3.x * n.y, n.y, n.z - a1.w / max(a1.z, .01) * n.y)); N = normalize(vec3(c * n.x + k * n.z, n.y, -k * n.x + c * n.z)); if (s <= 0.) P = vec3(0);
}
`
const BLOCK_F = PIXEL + /* glsl */`
varying vec3 vP, vNl; flat varying vec3 vS; flat varying vec4 vC; flat varying float vLies;
float yRough = .9, yMetal = 0.; vec2 ySlope = vec2(0);
/** What each surface is made of: photo (+ .5: in two copies turned against each other), its scale, how much of its slopes, 1 = its roughness too; then blots a metre and how strong, roughness, metal. Uniforms: Direct3D's compiler writes a constant array out for every pixel */
uniform vec4 uMade[32];
vec3 yBlock() {
  int mat = int(vC.w); float seed = fract(vC.w); vec3 c = vC.rgb, n = abs(vNl); bool top = n.y > .5, lies = vLies > .5;
  vec2 m = top ? vP.xz : n.x > n.z ? vP.zy : vP.xy, w = top ? vDay.xz : m + seed * 9., mx = dFdx(m), my = dFdy(m), dx = dFdx(w), dy = dFdy(w), q = w; float px = max(length(abs(mx) + abs(my)) * .7, 1e-4), near = 1. - smoothstep(.012, .05, px);
  // first what differs: which photo and where on it. Then it is read, in one place
  int row = mat == 3 && top ? 2 : mat; bool slab = mat < 2 || mat == 6 || mat == 15; vec4 look = uMade[2 * row], more = uMade[2 * row + 1]; int photo = int(look.x); vec2 cell = vec2(9.); float far = 9.; yRough = more.z; yMetal = more.w;
  if (lies && (mat == 0 || mat == 15)) photo = SURF_SIDEWALK;
  if (mat == 9) {                                                      // planks along the longest side
    bool big = min(vS.x, vS.z) > .5, turn = !big && (!top && vS.y > max(vS.x, vS.z) * .6 || top && vS.z > vS.x); q = (turn ? m.yx : m) + seed * 7.; dx = turn ? mx.yx : mx; dy = turn ? my.yx : my; photo = big && !top ? SURF_BOARD : big ? SURF_CEDAR : SURF_OAK;
  }
  // flagstone, irregular flat stones: x distance to the joint, y which stone. How often the loop runs is only known at run time, or it would be written out nine times
  vec2 i = floor(m * 2.1), f = m * 2.1 - i; for (int j = 0; j < (mat == 4 ? 9 : 0); j++) { vec2 g = vec2(j % 3, j / 3) - 1., o = g + .5 + .38 * sin(6.283 * vec2(yHash(i + g), yHash(i + g + 31.))) - f; float d = max(abs(o.x), abs(o.y)) * .6 + length(o) * .4; if (d < cell.x) { far = cell.x; cell = vec2(d, yHash(i + g + 7.)); } else far = min(far, d); }
  if (mat == 4) q += cell.y * 9.;
  float z = look.y; vec3 k = vec3(1); vec4 t = vec4(0); if (look.x >= 0.) t = surfFree(photo, q * z, dx * z, dy * z, fract(look.x) > .25 ? surfTurned(q * z) : 0., k);
  c *= mix(vec3(1), k, mat == 1 ? .75 : 1.); ySlope = t.yz * look.z; if (look.w > 0.) yRough = t.w;
  c *= 1. + more.y * (yNoise(w * more.x) - .5) * (row == 2 ? near : 1.); if (row == 2 || lies && slab) c *= mix(1.04, .77, smoothstep(.5, .95, wear(w, dx, dy).x));
  if (lies && slab && mat != 6) {                                      // joints, and the smooth rim the trowel leaves
    float gap = mat == 1 ? 1.8 : 1.25, d = .5 * gap - abs(fract((vP.z + seed * 3.) / gap) - .5) * gap; c *= 1. - .5 * (1. - smoothstep(.004, .008 + px, d)) * min(1., .012 / px);
    if (mat == 0) c *= 1. + .07 * (1. - smoothstep(.05, .06, min(vS.x * .5 - abs(vP.x), d))) * near;
  } else if (row == 2) {                                               // pavers, brick, in a running bond
    vec2 b = mat == 3 ? vec2(.215, .072) : top ? vec2(.3, .2) : vec2(.3, .15), p = m / b; p.x += .5 * mod(floor(p.y), 2.); vec2 id = floor(p), f = (fract(p) - .5) * b, h = b * .5 - abs(f); float d = min(h.x, h.y), joint = (1. - smoothstep(.003, .006 + px, d)) * min(1., .01 / px);
    c *= mix(1., .72 + .56 * yHash(id + seed * 77.), 1. - smoothstep(.1, .3, px)); c = mix(c, vec3(.16, .15, .13), joint * .85); ySlope = sign(f) * step(h.xy, h.yx) * (1. - smoothstep(.002, .012, d)) * .7 * near;
  } else if (mat == 4) {
    float joint = (1. - smoothstep(.04, .09 + px * 2., far - cell.x)) * min(1., .12 / (px * 2. + .02)); c *= mix(1., .7 + .6 * cell.y, 1. - smoothstep(.15, .4, px)) * mix(vec3(1.08, .98, .86), vec3(.9, 1., 1.08), fract(cell.y * 9.)); c = mix(c, vec3(.07, .075, .045), joint * .8); ySlope *= near;
  } else if (mat == 11 || mat == 13) {                                 // pots: earth at the foot; lime and moss in blots
    float blot = yNoise(m * (mat == 11 ? vec2(9., 4.) : vec2(7., 14.)) + seed * 20.);
    if (mat == 11) { if (!top) c = mix(c, vec3(.12, .105, .085), .4 * (1. - smoothstep(0., .5, vP.y)) * blot); } else { c = mix(c, vec3(.5, .47, .42), .35 * smoothstep(.45, .8, blot)); if (vP.y > vS.y * .84) c *= 1.12; }
  } else if (mat == 14) { vec2 q = vP.xz / vec2(.3, .14); q.x += .5 * mod(floor(q.y), 2.); c *= (.75 + .5 * yHash(floor(q))) * mix(1., .55 + .45 * smoothstep(0., .25, fract(q.y)), near); }
  if (!top) c *= lies ? .72 : mix(.72, 1., smoothstep(0., .25, vP.y)); // dirt at the foot
  return c;
}
`
// ---- the solid middle of hedges and bushes ---------------------------------------------------------------------------------------
const GREENS = /* glsl */`
/** No shears cut a hedge with a ruler: how far its top is off, in metres. */
float yTop(vec2 at, float h) { return ((yNoise(at * .45) - .5) * .2 + (yNoise(at * 1.7 + 9.) - .5) * .1) * min(h, 1.6) * .8; }
/** Leaf colour of each kind (young, old), linear: plants 0-14 as PLANTS in pack.py, hedges 32-36 as HEDGES. */
void yGreen(int k, float s, out vec3 a, out vec3 b) {
  a = vec3(.055, .108, .027); b = vec3(.024, .058, .015);
  if (k == 0) { a = vec3(.085, .165, .035); b = vec3(.042, .098, .022); }
  else if (k == 1) { a = vec3(.055, .11, .026); b = vec3(.02, .055, .014); }
  else if (k == 2 || k == 34) { a = vec3(.056, .1, .026); b = vec3(.024, .053, .014); }
  else if (k == 3) { a = vec3(.13, .165, .11); b = vec3(.08, .105, .068); }
  else if (k == 4) { a = s < .3 ? vec3(.2, .075, .05) : s < .65 ? vec3(.24, .23, .085) : vec3(.12, .175, .055); b = a * .55; }
  else if (k == 5) { a = vec3(.075, .165, .035); b = vec3(.035, .09, .018); }
  else if (k == 6) { a = s < .5 ? vec3(.1, .17, .075) : vec3(.12, .2, .04); b = a * .5; }
  else if (k == 8) { a = s < .45 ? vec3(.24, .03, .022) : s < .75 ? vec3(.36, .13, .018) : vec3(.12, .16, .025); b = a * .5; }
  else if (k == 9) { a = vec3(.085, .12, .04); b = vec3(.045, .07, .022); }
  else if (k == 11) { a = vec3(.06, .12, .06); b = vec3(.028, .066, .036); }
  else if (k == 12) { a = s < .3 ? vec3(.11, .06, .07) : vec3(.095, .2, .035); b = a * .5; }
  else if (k == 13 || k == 33) { a = vec3(.052, .096, .023); b = vec3(.019, .045, .012); }
  else if (k == 32) { a = vec3(.05, .104, .022); b = vec3(.017, .048, .012); }
  else if (k == 35) { a = vec3(.062, .105, .03); b = vec3(.026, .056, .017); }
  a = mix(a, vec3(dot(a, vec3(.3, .6, .1))), .2); b = mix(b, vec3(dot(b, vec3(.3, .6, .1))), .15);
}
`
const LUMP_V = VERT + GREENS + /* glsl */`
attribute vec4 a0, a1, a2;                                             // start, height | run, width | kind (a hedge, or 8 + a plant), seed, free ends, reach
varying vec3 vNl; flat varying vec3 vYoung, vOld; flat varying float vLeafy; varying float vUp;
void yard(out vec3 P, out vec3 N) {
  float L = max(length(a1.xz), .0001), w = a1.w * .5, kind = a2.x, s = yShown(a0.xyz, a2.w); vec2 d = a1.xz / L; bool bush = kind > 7.5; vec3 q = position, n = normal, v;
  if (bush) {                                                          // an egg, or a cone for a column
    float t = q.x * 2. - 1., r = kind > 20.5 && kind < 21.5 ? mix(1., .1, q.y * q.y) : mix(.82, 1., smoothstep(0., .45, q.y)) * mix(1., .5, q.y * q.y * q.y); vec2 h = vec2(t * .85, q.z * (abs(t) > .5 ? .62 : 1.)); v = vec3(h.x * w * r, q.y * a0.w, h.y * w * r); n = normalize(vec3(h.x, .25 + q.y * .7, h.y));
  } else {
    float in_ = min(.22, L * .3) * step(.8, q.y) * .6; v = vec3(q.x * L + (q.x < .1 ? mod(a2.z, 2.) : q.x > .9 ? -floor(a2.z * .5) : 0.) * in_, q.y * a0.w, q.z * w);
  }
  P = a0.xyz + vec3(d.x, 0., d.y) * v.x + vec3(-d.y, 0., d.x) * v.z; P.y += v.y * s + a1.y / L * (bush ? 0. : v.x);
  // shears leave a straight hedge almost flat, loose ones bulge
  float loose = bush ? .34 : kind > 3.5 ? .3 : kind < .5 ? .13 : .07, bump = yNoise(P.xz * 1.3 + P.y * .9) + .5 * yNoise(P.xz * 3.1 + P.y * 2.3) - .75;
  if (bush) P.xz += (d * n.x + vec2(-d.y, d.x) * n.z) * bump * loose * w; else P.xz += vec2(-d.y, d.x) * sign(position.z) * step(.3, position.y) * bump * loose;
  P.y += (bump * loose * .6 + (bush ? 0. : yTop(P.xz, a0.w) - .02)) * step(.7, position.y) * s - .12 * step(position.y, .01); N = normalize(vec3(d.x * n.x - d.y * n.z, n.y, d.y * n.x + d.x * n.z)); vNl = N; vUp = clamp(v.y / max(a0.w, .1), 0., 1.);
  yGreen(int(bush ? kind - 8. : kind + 32.), a2.y, vYoung, vOld); vLeafy = kind < .5 || kind == 8. || kind == 9. ? 0. : kind == 1. || kind == 21. || kind == 19. ? 2. : 1.; if (s <= 0.) P = vec3(0);
}
`
const LUMP_F = PIXEL + /* glsl */`
uniform highp sampler2DArray uWall;
varying vec3 vNl; flat varying vec3 vYoung, vOld; flat varying float vLeafy; varying float vUp;
vec3 yTilt = vec3(0);
vec3 yLump() {                                                         // laurel leaves of 9 cm, box of 2.5, cedar fronds of 12
  float size = vLeafy < .5 ? .7 : vLeafy < 1.5 ? .46 : .8; vec3 n = abs(vNl), p = vDay / size; bool top = n.y > .72, side = n.x > n.z; vec2 q = top ? p.xz : side ? vec2(p.z, -p.y) : vec2(p.x, -p.y);
  vec4 t = texture(uWall, vec3(q, vLeafy)); vec2 s = (t.ba - .5) * 1.7 * (1. - .7 * smoothstep(18., 60., distance(vDay, cameraPosition))); yTilt = top ? vec3(s.x, 0., s.y) : side ? vec3(0., s.y, s.x) : vec3(s.x, s.y, 0.);
  float tuft = yNoise(vDay.xz * 1.1 + vDay.y * .7) * .6 + yNoise(vDay.xz * 4.3 + vDay.y * 3.) * .4, l = t.r * 1.35;
  return mix(vOld, vYoung, clamp(l * l + (tuft - .5) * .7, 0., 1.)) * (.14 + 1.15 * l) * vec3(1. + (t.g - .5) * .5, 1., 1.) * mix(.5, 1.08, smoothstep(0., .55, vUp)) * (.85 + .3 * tuft);
}
`
// ---- cards of leaves -------------------------------------------------------------------------------------------------------------
const LEAF_V = VERT + GREENS + /* glsl */`
attribute vec4 a0, a1, a2;                                             // foot, height | run (hedges), width | kind, seed, reach
varying vec2 vSpray; varying vec3 vYoung, vOld; varying vec4 vBloom; varying float vLight;
vec4 yRnd(vec2 p, float s) { return fract(sin(vec4(dot(p, vec2(12.9898, 78.233)), dot(p, vec2(39.346, 11.135)), dot(p, vec2(73.156, 52.235)), dot(p, vec2(27.17, 94.61))) + s * 17.31) * 43758.5453); }
void yard(out vec3 P, out vec3 N) {
  int kind = int(a2.x + .5); float i = position.z, s = ySmall(a0.xyz, a2.z), h = a0.w, r = a1.w * .5, n = ${CARDS}., few = ${FEW}.; vec2 key = fract(a0.xz * .37) * 9. + fract(a0.y); vec4 q = yRnd(key, i), z = yRnd(key, i + 53.);
  float extra = 1. - smoothstep(${NEAR - 18}., ${NEAR - 2}., distance(uYardEye.xyz, a0.xyz) * uYardEye.w), grown = i < few ? 1. : extra, wider = mix(1.75, 1., extra);   // the first few grow as the others go
  float a = (i + q.x * .7) * 2.39996, tile = ${S.small}., size = .36 * r + .06, stand = 0., flower = 0., t = (i + .5) / (i < few ? few : n), sy = 1. - t * 1.02, rim = sqrt(max(0., 1. - sy * sy)); vec3 bloom = vec3(.5), dir, c, up = vec3(0, 1, 0); bool hedge = kind >= 32;
  yGreen(kind, a2.y, vYoung, vOld);
  if (hedge) {                                                         // over the sides and the top of a clipped box
    float L = max(length(a1.xz), .01), x = (q.x - .5) * L, side = q.w < .5 ? -1. : 1., b = q.y, y, across; vec2 e = a1.xz / L, o = vec2(-e.y, e.x);
    if (mod(i, 5.) < 1.) { y = mix(.3, .84, b) * h; across = side * r; dir = vec3(o.x * side, .1, o.y * side); }                              // a few on the sides, most on the two rounded upper edges, where they make the outline
    else if (mod(i, 5.) < 2.) { y = h; across = (b - .5) * r; dir = vec3(0, 1, 0); }
    else { y = mix(.8, 1., b) * h; across = side * mix(.98, .5, b * b) * r; dir = vec3(o.x * side * (1.2 - b), .3 + b, o.y * side * (1.2 - b)); }
    dir = normalize(dir); c = vec3(e.x * x + o.x * across, y + a1.y / L * x, e.y * x + o.y * across); c.y += yTop(a0.xz + c.xz, h) * smoothstep(.5, .85, y / h); c += dir * ((kind == 36 ? .08 : kind == 32 ? .04 : .0) + .03 * (z.w - .7));
    size = (kind == 32 ? .13 : kind == 33 ? .15 : kind == 36 ? .17 : .09) * (.75 + .5 * z.y); tile = kind == 32 ? ${S.broad}. : kind == 33 ? ${S.cedar}. : ${S.small}.; vLight = mix(.5, .72, smoothstep(.2, .9, y / h)); if (kind == 33) stand = .75;
    if (kind == 36 && z.x > .86) { flower = 1.; bloom = a2.y < .5 ? vec3(.62, .55, .5) : vec3(.5, .1, .16); tile = ${S.mophead}.; }
  } else {
    dir = normalize(vec3(cos(a) * rim, max(sy, .02) + .05, sin(a) * rim)); c = vec3(dir.x * r, sy * h, dir.z * r) * (.72 + .2 * q.y); c.y = max(c.y, size * .5); vLight = mix(.55, 1.08, smoothstep(-.1, .8, sy + .2 * q.y));
    if (kind == 0) { bool head = i < 26. || mod(i, 3.) < 1.; tile = head ? ${S.mophead}. : ${S.broad}.; flower = head ? 1. : 0.; size = .27 * sqrt(max(r, .2)) + .02; bloom = a2.y < .4 ? vec3(.17, .2, .52) : a2.y < .65 ? vec3(.46, .17, .3) : a2.y < .85 ? vec3(.55, .56, .42) : vec3(.3, .15, .4); }
    else if (kind == 1) { tile = ${S.broad}.; size = .13 * r + .11; }
    else if (kind == 2) { size = .3 * r + .03; c = dir * vec3(r, h, r) * .8; }
    else if (kind == 11) { tile = ${S.cedar}.; stand = .3; size = .4 * r; }
    else if (kind == 10) { size = .33 * r + .05; if (q.w > .72) { flower = 1.; tile = ${S.mophead}.; size *= .55; } bloom = a2.y < .35 ? vec3(.62, .04, .05) : a2.y < .7 ? vec3(.7, .3, .33) : vec3(.75, .68, .5); }
    else if (kind == 13) { tile = ${S.cedar}.; stand = .85; float y = pow(t, 1.25); c = vec3(cos(a), 0., sin(a)) * r * (1. - y * .88) * .85; c.y = y * h * .93 + .06; dir = normalize(vec3(cos(a), .25, sin(a))); size = .3 * r + .13; vLight = mix(.6, 1.05, y); }
    else if (kind == 8) { tile = ${S.maple}.; float lay = floor(q.z * 4.) / 4., R = r * sqrt(q.y) * (1. - .45 * lay); c = vec3(cos(a) * R, h * (.52 + .44 * lay) - .16 * h * R / r, sin(a) * R); dir = normalize(vec3(cos(a) * .35, 1., sin(a) * .35)); size = .36 * r + .06; vLight = mix(.75, 1.1, lay); }
    else if (kind == 14) { dir = vec3(0, 1, 0); c = vec3(cos(a) * r * sqrt(q.y), h * .7 * q.z + .02, sin(a) * r * sqrt(q.y)); size = .3 * r + .05; vLight = .85; }
    else {                                                             // what rises from the ground: blades, spikes, fronds, flowers
      float lean = q.y * (kind == 6 ? 1.15 : kind == 5 ? 1. : kind == 3 ? .55 : .5), tall = h * (.72 + .36 * q.z); up = dir = normalize(vec3(cos(a) * lean, 1., sin(a) * lean)); stand = 1.; size = kind == 6 ? .3 * r + .08 : tall * (kind == 12 ? .48 : .54); vLight = .95;
      tile = kind == 3 || kind == 9 ? ${S.spikes}. : kind == 4 ? ${S.blades}. : kind == 5 ? ${S.cedar}. : kind == 7 ? ${S.daisies}. : ${S.broad}.; c = vec3(cos(a) * r * .55 * q.w, tall * .5, sin(a) * r * .55 * q.w) + vec3(dir.x, 0., dir.z) * tall * .35; flower = kind == 7 || kind == 3 || kind == 9 ? 1. : 0.;
      bloom = kind == 3 ? vec3(.2, .15, .34) : kind == 9 ? (a2.y < .5 ? vec3(.42, .12, .3) : vec3(.6, .55, .5)) : a2.y < .25 ? vec3(.75, .48, .02) : a2.y < .5 ? vec3(.62, .12, .1) : a2.y < .75 ? vec3(.3, .16, .5) : vec3(.72, .7, .62);
    }
  }
  float k = grown * s * wider * size; c.y *= s; P = a0.xyz + c; P.xz += yWind(a0.xz, q.x) * smoothstep(0., 1.4, c.y) * (hedge ? .4 : 1.6);
  vec3 eye = normalize(uYardEye.xyz - P); if (hedge || kind < 3 || kind == 10 || kind == 11 || kind == 13) k *= smoothstep(-.6, -.3, dot(dir, eye));   // behind the solid middle
  // a card lies on the bush, half turned to the eye so that it never shows its edge
  vec3 f = normalize(dir * (hedge ? .9 : .6) + eye + (z.xyz - .5) * .7), v0 = normalize(cross(f, vec3(sin(q.w * 6.3), .3, cos(q.w * 6.3)))); if (stand > .5) { v0 = up; f = normalize(vec3(eye.x, 0., eye.z) + (z.xyz - .5) * vec3(1.6, 0., 1.6) + 1e-4); }
  P += (normalize(cross(v0, f)) * position.x + v0 * position.y) * k; if (!hedge && stand > .9) P.y = max(P.y, a0.y - .02);
  vSpray = (vec2(z.w > .5 ? -position.x : position.x, -position.y) * .49 + .5 + vec2(mod(tile, 4.), floor(tile * .25))) * vec2(.25, .5); vBloom = vec4(bloom, flower); vYoung *= .85 + .3 * q.z; vOld *= .85 + .3 * q.z;
  N = normalize(dir + vec3(0., .35, 0.) + (z.xyz - .5) * .55); if (k <= .002) P = vec3(0);
}
`
const LEAF_F = /* glsl */`
uniform sampler2D uSpray;
varying vec2 vSpray; varying vec3 vYoung, vOld; varying vec4 vBloom; varying float vLight;
`
const THROUGH = /* glsl */`
#include <lights_fragment_end>
#if NUM_DIR_LIGHTS > 0
{ float back = max(dot(-normalize(vViewPosition), directLight.direction), 0.), b2 = back * back; reflectedLight.directDiffuse += directLight.color * diffuseColor.rgb * vec3(.9, 1., .35) * (b2 * .3 + .05); }
#endif
`
/** Leaves and boards have no shine: without it they cost half as much, and low sun does not turn the tips white. */
const MATT = /* glsl */`
#include <lights_physical_pars_fragment>
#undef RE_Direct
#undef RE_IndirectDiffuse
#undef RE_IndirectSpecular
void yDirect(const in IncidentLight l, const in vec3 p, const in vec3 n, const in vec3 v, const in vec3 c, const in PhysicalMaterial m, inout ReflectedLight o) { o.directDiffuse += saturate(dot(n, l.direction)) * l.color * BRDF_Lambert(m.diffuseColor); }
void yAround(const in vec3 e, const in vec3 p, const in vec3 n, const in vec3 v, const in vec3 c, const in PhysicalMaterial m, inout ReflectedLight o) { o.indirectDiffuse += e * BRDF_Lambert(m.diffuseColor); }
#define RE_Direct yDirect
#define RE_IndirectDiffuse yAround
`
const photo = (k: keyof typeof SURFACES, turned = false) => Object.keys(SURFACES).indexOf(k) + (turned ? .5 : 0), NONE = [-1, 1, 0, 0]
/** the surfaces 0 to 15 of pack.py, see uMade: concrete, exposed aggregate, pavers, brick, flagstone, gravel, asphalt, soil, bark mulch, planks, metal, glazed, rubble, terracotta, shingles, cast stone */
const MADE = { value: new Float32Array([
  [photo('concrete', true), 1, .8, 1], [0, 0, .9, 0], [photo('gravel', true), 1.8, .5, 1], [0, 0, .9, 0], [photo('concrete'), 1.7, 0, 0], [60, .3, .9, 0], [photo('brick'), 1, 0, 0], [0, 0, .9, 0], [photo('granite'), 1, 1, 0], [0, 0, .9, 0], [photo('gravel', true), 1, 1, 1], [0, 0, .9, 0],
  [photo('asphalt_old', true), 1, .8, 1], [0, 0, .9, 0], [photo('soil', true), 1, 1, 1], [5, .4, .9, 0], [photo('mulch', true), 1, 1, 1], [5, .4, .9, 0], [photo('oak'), 1, 0, 1], [0, 0, .9, 0], NONE, [14, .16, .42, .3], NONE, [6, .2, .5, 0],
  [photo('rubble'), 1.25, 0, 1], [0, 0, .9, 0], NONE, [9, .3, .85, 0], NONE, [0, 0, .9, 0], [photo('concrete', true), 1, .8, 1], [0, 0, .9, 0],
].flat()) }
export type Shared = Record<'uSpray' | 'uWall' | 'uYardPx' | 'uYardEye' | 'uYardAir', IUniform>
const V: Record<Part, string> = { panel: PANEL_V, block: BLOCK_V, round: BLOCK_V, lump: LUMP_V, leaf: LEAF_V }, F: Record<Part, string> = { panel: PANEL_F, block: BLOCK_F, round: BLOCK_F, lump: LUMP_F, leaf: LEAF_F }
const vertex = (s: { vertexShader: string }, part: Part) => { s.vertexShader = V[part] + s.vertexShader.replace('#include <shadowmap_vertex>', part === 'leaf' ? '#ifdef USE_SHADOWMAP\nworldPosition.xyz += yardN * .2;\n#endif\n#include <shadowmap_vertex>' : '#include <shadowmap_vertex>') /* or cards lie in the shadow of the hedge they sit on */.replace('void main() {', 'void main() {\n vec3 yardP, yardN; yard(yardP, yardN);').replace('#include <beginnormal_vertex>', 'vec3 objectNormal = yardN;').replace('#include <begin_vertex>', 'vec3 transformed = yardP;') }
const COLOUR: Record<Part, string> = {
  panel: 'yFence(); if (yA < .02) discard; diffuseColor = vec4(yCol / yA, yA);', block: 'diffuseColor.rgb = yBlock();', round: 'diffuseColor.rgb = yBlock();', lump: 'diffuseColor.rgb = yLump();',
  leaf: `vec4 lf = texture(uSpray, vSpray); diffuseColor.a = clamp((lf.a - .5) / max(fwidth(lf.a), .02) + .5, 0., 1.); if (diffuseColor.a < .05) discard;
  float l = lf.r * 1.25; diffuseColor.rgb = (lf.b > .5 && vBloom.a > .5 ? vBloom.rgb * (.3 + .75 * lf.r) * (.85 + .3 * lf.g) : mix(vOld, vYoung, min(l * l, 1.)) * (.15 + 1.15 * l) * vec3(1. + (lf.g - .5) * .5, 1., 1.)) * vLight;`,
}
const bent = (v: string) => `vec3 normal = normalize(${v}), nonPerturbedNormal = normal;`
const NORMAL: Partial<Record<Part, string>> = { panel: 'yN.z += 1e-3; ' + bent('mat3(viewMatrix) * vec3(vDir.x * yN.x - vDir.y * yN.z, yN.y, vDir.y * yN.x + vDir.x * yN.z)'), lump: bent('vNormal + mat3(viewMatrix) * yTilt'), leaf: bent('vNormal') }
export function material(part: Part, u: Shared): Material {
  const m = new MeshStandardMaterial({ roughness: 1, side: part === 'leaf' ? DoubleSide : FrontSide, alphaToCoverage: part === 'panel' || part === 'leaf' })
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u, { uDayTime: day.u.uDayTime, uMade: MADE, uStreet: streetUniforms.uStreet }); vertex(s, part)
    s.fragmentShader = s.fragmentShader.replace('#include <clipping_planes_pars_fragment>', '#include <clipping_planes_pars_fragment>\n' + F[part]).replace('#include <color_fragment>', COLOUR[part])
    if (NORMAL[part]) s.fragmentShader = s.fragmentShader.replace('#include <normal_fragment_begin>', NORMAL[part]!)
    else s.fragmentShader = s.fragmentShader.replace('#include <roughnessmap_fragment>', 'float roughnessFactor = yRough;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = yMetal;').replace('#include <normal_fragment_maps>', 'if (vNl.y > .5) normal = normalize(normal - mat3(viewMatrix) * vec3(ySlope.x, 0., ySlope.y));')
    if (part === 'leaf' || part === 'lump') s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_end>', THROUGH)
    if (part === 'leaf' || part === 'lump' || part === 'panel') s.fragmentShader = s.fragmentShader.replace('#include <lights_physical_pars_fragment>', MATT)
  }
  m.customProgramCacheKey = () => 'yards ' + (part === 'round' ? 'block' : part) // the same program
  return share(m)
}
/** For the shadow pass: solid things only, so no pickets, iron or chain link. */
export function shade(part: Part, u: Shared): Material {
  const m = new MeshDepthMaterial({ side: DoubleSide })
  m.onBeforeCompile = s => { Object.assign(s.uniforms, u, { uDayTime: day.u.uDayTime }); vertex(s, part); if (part === 'panel') s.vertexShader = s.vertexShader.replace('if (s <= 0.) P', 'if (s <= 0. || kind > 2.5) P') }
  m.customProgramCacheKey = () => 'yards shade ' + part; return m
}
