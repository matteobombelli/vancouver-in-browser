import { DataTexture, NearestFilter, RedFormat } from 'three'
import { ORIGIN } from '../../core/types'
/** Close-up paving, roads and ground, shared by layers/terrain.ts and layers/streets.ts (both pass through share(), which brings surf()'s uniforms).
 *  uStreet holds the local street-grid bearing (degrees mod 90, x 2) in 50 m cells, from pipeline/ground/pack.py; 44.5 (downtown) where nothing is loaded. */
const N = 256, CELL = 50, WEST = -N * CELL / 2
const bearing = new Uint8Array(N * N).fill(89)
const tex = new DataTexture(bearing, N, N, RedFormat); tex.magFilter = tex.minFilter = NearestFilter; tex.needsUpdate = true
export const streetUniforms = { uStreet: { value: tex } }
const asked = new Set<string>()
/** Fetch the bearings of the 1.5 km source tile that holds map point e, n. */
export function loadBearings(e: number, n: number) {
  const e0 = Math.floor(e / 1500) * 1500, n0 = Math.floor(n / 1500) * 1500, key = `${e0}_${n0}`; if (asked.has(key)) return; asked.add(key)
  fetch(`/tiles/ground/dir/${key}.bin`).then(r => r.ok ? r.arrayBuffer() : null).then(b => {
    if (!b || b.byteLength !== 900) return
    const a = new Uint8Array(b), col = (e0 - ORIGIN.e - WEST) / CELL, row = (ORIGIN.n - n0 - WEST) / CELL - 1 // file row 0 = south, texture row = +z
    for (let j = 0; j < 30; j++) if (row - j >= 0 && row - j < N && col >= 0 && col + 30 <= N) bearing.set(a.subarray(j * 30, j * 30 + 30), (row - j) * N + col)
    tex.needsUpdate = true
  })
}
/** Goes after <common>. The caller sets gNear (1 close up, 0 from 80 m), gP = world xz and gDx, gDy = its screen derivatives, then calls one material.
 *  Each returns what to multiply the colour by (average 1) and sets gSlope (world x, z), gRough and gSky. */
export const GROUND = /* glsl */`
uniform sampler2D uStreet;
vec2 gP, gDx, gDy, gSlope = vec2(0); float gNear = 0., gRough = 1., gSky = 0.;
float gHash(vec2 p) { vec3 q = fract(p.xyx * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float gNoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(gHash(i), gHash(i + vec2(1, 0)), f.x), mix(gHash(i + vec2(0, 1)), gHash(i + 1.), f.x), f.y) - .5; }
/** turns world xz into street-grid coordinates */
mat2 gGrid() { float t = texelFetch(uStreet, ivec2((gP - ${WEST.toFixed(1)}) / ${CELL.toFixed(1)}), 0).r * (255. / 2. * .0174533), c = cos(t), s = sin(t); return mat2(c, s, s, -c); }
/** surf() of the material k in coordinates m = M * gP + offset: x brightness, yz slope turned back to world xz, w roughness */
vec4 gSurf(int k, mat2 M, vec2 off) {
  float s = 1. / SURF_SIZE[k]; vec2 dx = M * gDx * s, dy = M * gDy * s;
  // seen at a grazing angle one side of a pixel is many times the other: four taps a sample are enough, eight cost twice that
  float ax = dot(dx, dx), ay = dot(dy, dy); dx *= max(1., sqrt(ay / max(ax, 1e-12)) * .25); dy *= max(1., sqrt(ax / max(ay, 1e-12)) * .25);
  vec4 t = textureGrad(uSurf, vec3((M * gP + off) * s, float(k)), dx, dy);
  return vec4(t.r * 2., ((t.gb - .5) * 2.) * M / max(length(M[0]), 1e-3), t.a);
}
/** share of a pixel fw wide, d from the middle of a line w wide, that the line covers */
float gLine(float d, float w, float fw) { return clamp((clamp(d + fw * .5, -w * .5, w * .5) - clamp(d - fw * .5, -w * .5, w * .5)) / fw, 0., 1.); }
/** two samples at unrelated sizes and angles, swapped by slow noise, so nothing repeats down a street */
vec4 gTwice(int k, mat2 M) {
  float t = smoothstep(-.06, .06, gNoise(gP * .29));               // most pixels need only one of the two
  vec4 v = vec4(0); if (t < 1.) v = gSurf(k, M, vec2(0)) * (1. - t); if (t > 0.) v += gSurf(k, mat2(.63, .48, -.48, .63) * M, vec2(17.3, 5.1)) * t;
  return v;
}
float gUse(vec4 t, float contrast, float slope) { gSlope = t.yz * slope * gNear; gRough = mix(1., t.w, gNear); return 1. + (t.x - 1.) * contrast; }

float gAsphalt() {
  mat2 G = gGrid(); float k = gUse(gTwice(SURF_ASPHALT, G), 1.25, 1.);
  vec2 m = G * gP, fw = abs(G * gDx) + abs(G * gDy);
  k *= 1. + .16 * gNoise(gP * .55) + .08 * gNoise(gP * 3.1);
  // repairs: a rectangle in some blocks of 7 x 5 m, a little darker or lighter, with a tarred edge
  vec2 id = floor(m / vec2(7, 5)); float r = gHash(id);
  if (r < .22) {
    vec2 half_ = vec2(.6, .35) + vec2(2.2, 1.4) * vec2(gHash(id + 7.), gHash(id + 13.)), mid = (id + .5) * vec2(7, 5) + (vec2(gHash(id + 3.), gHash(id + 5.)) - .5) * (vec2(6.8, 4.8) - 2. * half_);
    vec2 q = abs(m - mid) - half_; float e = max(q.x, q.y) + .03 * gNoise(gP * 5.), px = max(fw.x, fw.y);
    float fill = clamp(.5 - e / px, 0., 1.);
    k *= mix(1., r < .15 ? .82 : 1.11, fill) * (1. - .35 * gLine(e, .035, px));
  }
  gSky = gNear;
  return k;
}
/** broom-finished concrete scored in squares of 1.1 m along the street, with a trowelled band round each */
float gConcrete() {
  const float S = 1.1;
  mat2 G = gGrid(); vec2 m = G * gP, fw = max(abs(G * gDx) + abs(G * gDy), 1e-4), id = floor(m / S), f = m - id * S, e = min(f, S - f);
  float r = gHash(id), px = max(fw.x, fw.y);
  vec4 t = gSurf(SURF_CONCRETE, G, vec2(r, gHash(id + 9.)) * 3.);
  float k = gUse(t, .85, 1.2);
  vec2 joint = vec2(gLine(e.x, .012, fw.x), gLine(e.y, .012, fw.y));
  float band = 1. - smoothstep(.055, .055 + px, min(e.x, e.y));       // trowelled: smooth and a touch lighter
  // broom strokes across the walk, turned square by square
  vec2 b = r < .5 ? m : m.yx;
  float broom = gNoise(b * vec2(160, 5) + id * 31.) * (1. - smoothstep(.003, .008, px)) * (1. - band);
  float blot = smoothstep(.08, .38, gNoise(gP * 1.7) + .5 * gNoise(gP * 4.3));
  // old chewing gum
  vec2 c = floor(gP * 4.), o = vec2(gHash(c + 1.), gHash(c + 2.)) * .6 + .2;
  float gum = gHash(c) < .035 ? clamp(.5 - (length(gP * 4. - c - o) - .09) / (4. * px), 0., 1.) * (1. - smoothstep(.02, .06, px)) : 0.;
  k = mix(k, 1. + (k - 1.) * .4, band) * (1. + gNear * (.09 * (r - .5) + .035 * band + .2 * broom - .12 * (blot - .12) - .35 * gum + .025 * gNoise(gP * .35)));
  k *= (1. - .42 * max(joint.x, joint.y) * gNear) * (1. + .009 * gNear);
  // the joint is a shallow V
  vec2 side = sign(f - S * .5) * joint * step(e, vec2(.012));
  gSlope += side * .5 * G * gNear;
  return k;
}
float gPaver() {
  mat2 G = gGrid(); vec4 t = gSurf(SURF_PAVER, G * .5, vec2(0));   // 400 x 200 mm
  return gUse(t, .6, .8) * (1. + .14 * gNoise(gP * .8) + .07 * gNoise(gP * 3.7));
}
`
