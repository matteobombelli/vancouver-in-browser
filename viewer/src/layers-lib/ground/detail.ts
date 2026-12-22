import { DataTexture, NearestFilter, RedFormat } from 'three'
import { ORIGIN } from '../../core/types'
/** Close-up ground: what each kind of surface looks like, shared by layers/terrain.ts and layers/streets.ts (both pass through share(), which brings surf()).
 *  A pixel's kind is a number: an index into NAMES of pipeline/ground/paint.py, read from the class picture (classes.ts) or from the alpha of a street mesh's colour.
 *  gMaterial(kind) is the one place that turns it into a surface: to use another photo for a kind, change its SURF_ name there.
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
/** pipeline/ground/paint.py NAMES and RGB, in the same order */
export const KINDS: [string, number, number, number][] = [
  ['lot', 134, 131, 125], ['asphalt', 110, 111, 112], ['lane', 117, 114, 109], ['sidewalk', 156, 153, 147], ['yard', 110, 117, 80], ['grass', 92, 116, 50], ['wood', 80, 89, 58],
  ['plaza', 160, 153, 143], ['sand', 183, 167, 133], ['ballast', 116, 105, 94], ['pier', 139, 127, 111], ['sea', 62, 70, 68], ['pond', 74, 94, 96], ['dirt', 137, 120, 99], ['deck', 152, 148, 141],
  ['drive', 103, 103, 102], ['path', 113, 111, 107], ['bike', 106, 108, 109], ['gravel', 158, 146, 126], ['trail', 111, 93, 72], ['boulevard', 104, 122, 60], ['apron', 150, 147, 140], ['shoulder', 122, 112, 92],
  ['court', 84, 112, 98], ['mulch', 124, 98, 72], ['board', 131, 113, 92], ['kerb', 176, 173, 165], ['white', 214, 214, 208], ['yellow', 212, 168, 44], ['green', 66, 124, 82], ['steps', 160, 157, 150], ['pit', 92, 76, 58], ['lawn', 100, 122, 56], ['rough', 117, 119, 74], ['bed', 78, 62, 48], ['patio', 148, 141, 132],
]
const linear = (v: number) => (((v / 255 + .055) / 1.055) ** 2.4).toFixed(4)
/** Goes after <common>. The caller runs gStart(world xz) and sets gNear (1 close up, 0 from 80 m), then calls gMaterial.
 *  It returns what to multiply the colour by (average 1) and sets gSlope (world x, z), gRough and gSky (how much sky it mirrors). */
export const GROUND = /* glsl */`
uniform sampler2D uStreet;
${KINDS.map(([k], i) => `#define K_${k.toUpperCase()} ${i}`).join('\n')}
const vec3 gPalette[${KINDS.length}] = vec3[${KINDS.length}](${KINDS.map(([, r, g, b]) => `vec3(${linear(r)}, ${linear(g)}, ${linear(b)})`).join(', ')});
vec2 gP, gDx, gDy, gWorn, gSlope = vec2(0); float gNear = 0., gRough = 1., gSky = 0.;
/** call outside any if: it needs the neighbouring pixels */
void gStart(vec2 p) { gP = p; gDx = dFdx(p); gDy = dFdy(p); gWorn = wear(p); }
float gHash(vec2 p) { vec3 q = fract(p.xyx * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float gNoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(gHash(i), gHash(i + vec2(1, 0)), f.x), mix(gHash(i + vec2(0, 1)), gHash(i + 1.), f.x), f.y) - .5; }
/** turns world xz into street-grid coordinates */
mat2 gGrid() { float t = texelFetch(uStreet, ivec2((gP - ${WEST.toFixed(1)}) / ${CELL.toFixed(1)}), 0).r * (255. / 2. * .0174533), c = cos(t), s = sin(t); return mat2(c, s, s, -c); }
/** share of a pixel fw wide, d from the middle of a line w wide, that the line covers */
float gLine(float d, float w, float fw) { return clamp((clamp(d + fw * .5, -w * .5, w * .5) - clamp(d - fw * .5, -w * .5, w * .5)) / fw, 0., 1.); }
/** Photo k laid flat, z times its real size, its joints (if any) along the grid M. contrast and bump scale what it does. */
vec3 gLay(int k, mat2 M, vec2 off, float z, float contrast, float bump, bool loose) {
  vec2 dx = M * gDx / z, dy = M * gDy / z;
  // seen at a grazing angle one side of a pixel is many times the other: a few taps a sample are enough
  float ax = dot(dx, dx), ay = dot(dy, dy); dx *= max(1., sqrt(ay / max(ax, 1e-12)) * .25); dy *= max(1., sqrt(ax / max(ay, 1e-12)) * .25);
  vec3 tint; vec2 m = (M * gP + off) / z; vec4 t = loose ? surfFree(k, m, dx, dy, tint) : surfGrad(k, m, dx, dy, tint);
  gSlope = (t.yz * M) * bump * gNear; gRough = mix(1., t.w, gNear); return max(1. + (tint - 1.) * contrast, 0.);
}
const mat2 gPlain = mat2(1, 0, 0, 1);
/** what lies there (its colour c, with the slope and roughness just set) under a share w of what is laid next: vec3 u = gUnder(); c = gOver(u, c, <new colour>, w) */
vec3 gUnder() { return vec3(gSlope, gRough); }
vec3 gOver(vec3 u, vec3 c, vec3 k, float w) { gSlope = mix(u.xy, gSlope, w); gRough = mix(u.z, gRough, w); return mix(c, k, w); }
/** needles, twigs and leaves lying about: how much is covered, and their colour */
float gLitter(float much) { float a = gNoise(gP * .7) + .6 * gNoise(gP * 2.9), b = gNoise(gP * vec2(31, 47)) + gNoise(gP.yx * vec2(53, 29)); return smoothstep(.62, .78, a + b * .75 + much) * smoothstep(.09, .02, length(gDx) + length(gDy) * .3); }
const vec3 gLeaf = vec3(.95, .62, .34);

/** Road surface. repairs: share of 7 x 5 m blocks with a patch; cracks 0..1; litter: leaves */
vec3 gTarmac(int k, float repairs, float cracks, float litter) {
  mat2 G = gGrid(); vec3 c = gLay(k, G, vec2(0), 1., .85, .8, true);
  if (cracks > 0.) { float w = smoothstep(.12, .3, gNoise(gP * .11) + .35 * gNoise(gP * .43) + cracks - .3); if (w > 0.) { vec3 u = gUnder(), k = gLay(SURF_ASPHALT_CRACKED, G, vec2(1.3), 1., 1.1, 1., true); c = gOver(u, c, k, w); } }
  c *= (1. + .16 * gNoise(gP * .55) + .07 * gNoise(gP * 3.1)) * (1. - .1 * smoothstep(.7, .9, gWorn.x)); // oil and dirt
  if (repairs > 0.) { // a rectangle of newer tar, a little darker or lighter, with a sealed edge
    vec2 m = G * gP, fw = abs(G * gDx) + abs(G * gDy), id = floor(m / vec2(7, 5)); float r = gHash(id);
    if (r < repairs) {
      vec2 h = vec2(.6, .35) + vec2(2.2, 1.4) * vec2(gHash(id + 7.), gHash(id + 13.)), mid = (id + .5) * vec2(7, 5) + (vec2(gHash(id + 3.), gHash(id + 5.)) - .5) * (vec2(6.8, 4.8) - 2. * h);
      vec2 q = abs(m - mid) - h; float px = max(max(fw.x, fw.y), 1e-4), e = max(q.x, q.y) + .03 * gNoise(gP * 5.), in_ = clamp(.5 - e / px, 0., 1.);
      if (in_ > 0.) { vec3 u = gUnder(), k = gLay(SURF_TAR, G, vec2(2.7), 1., .8, .8, true) * (r < repairs * .7 ? .84 : 1.1); c = gOver(u, c, k, in_); }
      c *= 1. - .35 * gLine(e, .035, px);
    }
  }
  if (litter > 0.) { float l = gLitter(litter); c = mix(c, gLeaf * (.9 + .9 * gNoise(gP * 23.)), l * .8); }
  gSky = gNear; return c;
}
/** broom-finished concrete scored in squares of S metres along the street, with a trowelled band round each */
vec3 gConcrete(float S) {
  mat2 G = gGrid(); vec2 m = G * gP, fw = max(abs(G * gDx) + abs(G * gDy), 1e-4), id = floor(m / S), f = m - id * S, e = min(f, S - f);
  float r = gHash(id), px = max(fw.x, fw.y);
  vec3 c = gLay(SURF_SIDEWALK, r < .5 ? G : mat2(G[0].yx, G[1].yx), vec2(r, gHash(id + 9.)) * 3., 1., .8, .9, false);
  vec2 joint = vec2(gLine(e.x, .012, fw.x), gLine(e.y, .012, fw.y));
  float band = 1. - smoothstep(.055, .055 + px, min(e.x, e.y)), blot = smoothstep(.55, .95, gWorn.x); // the band is smooth and a touch lighter
  vec2 g = floor(gP * 4.), o = vec2(gHash(g + 1.), gHash(g + 2.)) * .6 + .2; // old chewing gum
  float gum = gHash(g) < .03 ? clamp(.5 - (length(gP * 4. - g - o) - .09) / (4. * px), 0., 1.) * (1. - smoothstep(.02, .06, px)) : 0.;
  float moss = smoothstep(.1, .3, gNoise(gP * .37)) * max(joint.x, joint.y);
  c = mix(c, vec3(1.02), band * .5) * (1. + .12 * (r - .5) - .12 * (blot - .2) - .35 * gum + .05 * gNoise(gP * .35)) * (1. - .5 * max(joint.x, joint.y)) * mix(vec3(1), vec3(.8, .95, .6), moss);
  gSlope += (sign(f - S * .5) * joint * step(e, vec2(.012)) * .5) * G * gNear; // the joint is a shallow V
  return c;
}
/** lawns. worn: bare earth showing; rough: longer and patchier */
vec3 gLawn(float worn, float rough) {
  float a = gNoise(gP * .23), b = gNoise(gP * 1.3), d = gNoise(gP * .55); vec3 c = rough > .5 ? gLay(SURF_GRASS, gPlain, vec2(0), 1., .9, .7, true) : gLay(SURF_LAWN, gPlain, vec2(0), 1., .9, .6, true);
  c *= (1. + .2 * b + .16 * a) * (1. + vec3(.28, .08, -.06) * (d + .5 * a)); // drier here, greener there, never blue
  float w = smoothstep(.4, .75, d + .6 * b + worn + (.35 * gNoise(gP * 6.3) + .3 * gNoise(gP * 17.)) * (1. - smoothstep(.03, .1, length(gDx) + length(gDy) * .3))); if (w > 0.) { vec3 u = gUnder(), e = gLay(SURF_EARTH, gPlain, vec2(0), 1., .8, .6, true) * vec3(1.05, .82, .72); c = gOver(u, c, e, w * .8); }
  return c;
}
/** trodden earth of a forest trail: roots across it, stones, needles blown in from the sides */
vec3 gTrail() {
  vec3 c = gLay(SURF_EARTH, gPlain, vec2(0), 1., .9, .8, true) * (1. + .3 * gNoise(gP * .8)); float px = length(gDx) + length(gDy);
  float g = gNoise(gP * .31), v = gNoise(gP * vec2(1.1, 1.3) + 40.) + .35 * gNoise(gP * 3.7), root = (1. - smoothstep(.012, .03 + px, abs(v))) * smoothstep(.08, .2, g); // here and there
  c = mix(c, vec3(.78, .7, .6) * (1. + .5 * gNoise(gP * 19.)), root); gSlope += root * vec2(gNoise(gP * 9.), gNoise(gP * 9. + 7.)) * 1.5 * gNear;
  return mix(c, gLeaf * 1.15 * (.9 + .9 * gNoise(gP * 23.)), gLitter(.12) * .75);
}
vec3 gFloor() { // under trees: leaves, moss, bare earth
  float m = smoothstep(-.1, .25, gNoise(gP * .33) + .5 * gNoise(gP * 1.1)); vec3 c = gLay(SURF_LEAVES, gPlain, vec2(0), 1., .9, .7, true) * mix(vec3(1.25, 1., .8), vec3(.85, 1.1, .75), m); return c * (1. + .3 * gNoise(gP * .9));
}
vec3 gLoose(int k, float z, float contrast) { vec3 c = gLay(k, gPlain, vec2(0), z, contrast, .7, true); return c * (1. + .2 * gNoise(gP * .8) + .08 * gNoise(gP * 3.3)); }
/** paint rolled onto rough asphalt, worn through on the high stones: 0 = gone, 1 = whole */
float gWear() { float px = length(gDx) + length(gDy); return 1. - .75 * smoothstep(.04, .42, gNoise(gP * 1.9) + .45 * gNoise(gP * 7.) + gNoise(gP * 38.) * .6 * (1. - smoothstep(.01, .05, px))); }

vec3 gMaterial(int k) {
  gSlope = vec2(0); gRough = 1.; gSky = 0.;
  switch (k) {
    case K_ASPHALT: return gTarmac(SURF_ASPHALT_OLD, .2, .32, 0.);
    case K_LOT: return gTarmac(SURF_ASPHALT_OLD, .12, .4, 0.);
    case K_LANE: return gTarmac(SURF_ASPHALT_OLD, .35, .5, 0.);
    case K_DRIVE: return gTarmac(SURF_ASPHALT_OLD, 0., .3, .06);
    case K_PATH: return gTarmac(SURF_ASPHALT, 0., .22, .1);
    case K_BIKE: return gTarmac(SURF_ASPHALT, 0., .12, 0.);
    case K_COURT: return gLay(SURF_ASPHALT, gPlain, vec2(0), .8, .35, .3, true);
    case K_SIDEWALK: return gConcrete(1.2);
    case K_APRON: return gConcrete(2.4);
    case K_STEPS: case K_KERB: return gLay(SURF_CONCRETE, gGrid(), vec2(0), 1., 1., .7, true) * (1. + .2 * gNoise(gP * 2.1));
    case K_PLAZA: return gLay(SURF_PAVER, gGrid(), vec2(0), 1., .8, .8, false) * (1. + .14 * gNoise(gP * .8) + .07 * gNoise(gP * 3.7));
    case K_GRASS: return gLawn(0., 0.);
    case K_BOULEVARD: return gLawn(.12, 0.);
    case K_LAWN: return gLawn(.04, 0.);
    case K_YARD: case K_ROUGH: return gLawn(.2, 1.);
    case K_WOOD: return gFloor();
    case K_TRAIL: return gTrail();
    case K_GRAVEL: { vec3 c = gLoose(SURF_GRAVEL, .8, .6); return mix(c, gLeaf * .75, gLitter(0.) * .6); }
    case K_SHOULDER: { vec3 c = gLoose(SURF_GRAVEL, 1., .8); return mix(c, gLeaf * .9, gLitter(.3) * .8); }
    case K_BALLAST: return gLoose(SURF_GRAVEL, 2.2, 1.);
    case K_SAND: return gLoose(SURF_SAND, 1., 1.);
    case K_DIRT: return gLoose(SURF_SOIL, 1., .9);
    case K_PATIO: return gConcrete(.6);
    case K_MULCH: case K_BED: case K_PIT: return gLoose(SURF_MULCH, 1., 1.);
    case K_PIER: case K_DECK: case K_BOARD: return gLay(SURF_WOOD, gGrid(), vec2(0), 1., .9, .8, false) * (1. + .12 * gNoise(gP * .6));
    case K_WHITE: case K_YELLOW: case K_GREEN: gRough = mix(1., .7, gNear); gSky = .5 * gNear; return vec3(1);
  }
  return vec3(1);
}
`
