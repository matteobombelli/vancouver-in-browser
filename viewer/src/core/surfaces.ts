import { CompressedArrayTexture, DataArrayTexture, DataTexture, GLSL3, Group, HalfFloatType, LinearFilter, LinearMipmapLinearFilter, Mesh, OrthographicCamera, PlaneGeometry, RawShaderMaterial, RepeatWrapping, type Texture, WebGLArrayRenderTarget, type WebGLRenderer, WebGLRenderTarget } from 'three'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
/** Close-up materials: real pictures (CC0, baked by pipeline/materials/bake.py into tiles/materials), fetched after the first view. Until then
 *  twelve surfaces drawn on the graphics card stand in, and the two cross over in a second. Brightness averages 1 in both, so nothing changes far away.
 *
 *  In a shader (share() in core/day.ts brings all this), m = metres along the surface, second axis up the wall or slope:
 *    vec4 surf(SURF_X, m)             x brightness (average 1), yz slope along the two axes, w roughness
 *    vec4 surf(SURF_X, m, tint)       the same, and `out vec3 tint`: colour variation WITH the brightness in it (average 1): colour *= tint, instead of colour *= x
 *    vec3 surfTint(SURF_X, m)         tint alone: one texture read instead of two
 *    vec4 surfGrad(SURF_X, m, dx, dy, tint)   for use inside an if, or with a jump in m: pass dFdx(m), dFdy(m) worked out outside
 *    vec4 surfFree(SURF_X, m, dx, dy, tint)   for things without joints (roads, lawns, gravel, stucco): two copies turned against each other, so no repeat shows
 *    vec2 wear(m)   x = soft blotches, spread evenly over 0..1: smoothstep(.7, .8, x) is the dirtiest quarter; y = small spots. Repeats every 8 m; scale m at will
 *    vec2 runs(m)   x = streaks of dirt running down, spread evenly; y = cracks, 0..1. Both also take dx, dy, like surfGrad
 *  Name of a kind in GLSL: SURF_ and the key below in capitals.
 *  Each line: metres one tile covers, steepest slope stored, computed stand-in, what it is for. The table is written by bake.py: change it there. */
// <table> python -m pipeline.materials.bake
export const SURFACES = {
  asphalt:         [2.1, 0.426, 'asphalt', "road laid in the last ten years: fine, even"],
  concrete:        [2.5, 0.137, 'concrete', "plain cast concrete without joints: kerbs, steps, planters, plazas"],
  brick:           [2.93, 1.164, 'brick', "common red brick, 75 mm courses, old"],
  stone:           [3.0, 0.144, 'stone', "smooth sandstone or terracotta blocks, 600 mm courses"],
  stucco:          [1.8, 0.707, 'stucco', "smooth or sand-finished stucco"],
  gravel:          [1.5, 0.756, 'gravel', "gravel path or drive"],
  membrane:        [2.0, 0.166, 'membrane', "torch-on roofing with mineral grit"],
  grass:           [1.4, 0.733, 'grass', "rough, longer grass"],
  paver:           [2.0, 0.459, 'paver', "herringbone pavers, 200 x 100 mm"],
  metal:           [2.0, 1.200, 'metal', "profiled metal sheet, ribs upright: sheds, plant screens, roofs"],
  wood:            [1.57, 1.040, 'wood', "bare weathered boards lying flat, 112 mm: boardwalks, decks, old barns"],
  soil:            [2.6, 0.968, 'soil', "stony bare soil"],
  asphalt_old:     [1.8, 0.902, 'asphalt', "road worn down to its stones: most of the city"],
  asphalt_cracked: [3.0, 0.422, 'asphalt', "the same with long cracks; blend in here and there"],
  sidewalk:        [2.0, 0.424, 'concrete', "broomed concrete, strokes along u; draw the joints yourself"],
  cast:            [1.8, 0.140, 'concrete', "clean cast wall with form lines every 600 mm"],
  weathered:       [2.7, 0.405, 'concrete', "old cast wall: pits, tie holes, rust"],
  brick_brown:     [1.2, 1.200, 'brick', "even brown or buff brick, 75 mm courses"],
  brick_dark:      [1.05, 1.200, 'brick', "clinker brick, every one different"],
  brick_painted:   [1.65, 1.200, 'brick', "brick under old paint"],
  granite:         [2.3, 0.220, 'stone', "cut granite slabs, 460 mm: bases, plazas"],
  rockface:        [3.4, 1.200, 'stone', "rock-faced blocks: bases of old buildings"],
  dash:            [1.1, 0.953, 'gravel', "pebble-dash (rock-dash) stucco of houses 1930-70; pale roof gravel at any size"],
  siding:          [1.5, 0.900, 'wood', "painted lap siding, 125 mm shows"],
  shingle_wall:    [3.0, 1.106, 'wood', "cedar shingles: walls, gables, old roofs; 115 mm courses"],
  board:           [1.25, 1.200, 'wood', "upright bare boards, 140 mm: fences, sheds"],
  cedar:           [1.1, 1.078, 'wood', "stained cedar cladding lying flat, 100 mm: new houses"],
  shingle:         [2.24, 0.800, 'asphalt', "asphalt roof shingles, 140 mm courses, up the slope = +v"],
  tar:             [2.2, 0.358, 'asphalt', "tar with loose gravel; new patches in a road"],
  lawn:            [1.6, 0.732, 'grass', "mown lawn"],
  earth:           [3.0, 0.337, 'soil', "trodden earth of trails, with bits of leaf"],
  mulch:           [1.6, 0.558, 'soil', "bark mulch, chip paths, planting beds"],
  leaves:          [3.0, 1.200, 'soil', "forest floor: leaves, twigs, moss"],
  sand:            [2.0, 0.110, 'concrete', "beach sand"],
  rock:            [2.7, 0.885, 'stone', "natural rock in a neutral grey: cliffs, riprap, sea stacks"],
  rubble:          [2.0, 1.200, 'stone', "fieldstone wall: gardens, old foundations"],
  floor:           [1.7, 0.080, 'wood', "indoor: oak floor, boards along v, 190 mm"],
  oak:             [1.2, 0.080, 'wood', "indoor: clear wood, grain along u: doors, tables, counters"],
  tile:            [1.27, 0.420, 'paver', "indoor: small wall tiles"],
  floor_tile:      [1.9, 0.246, 'paver', "indoor: 475 mm floor tiles laid across"],
  plaster:         [2.0, 0.136, 'stucco', "indoor: painted wall"],
  carpet:          [0.8, 1.200, 'grass', "indoor: carpet"],
  ceiling:         [3.66, 0.226, 'stucco', "indoor: 610 mm ceiling tiles"],
  setts:           [2.0, 0.744, 'paver', "rows of setts, 118 mm: Gastown, lanes, gutters"],
  bark_fir:        [1.8, 0.744, 'wood', "Douglas fir and pine, up = +v"],
  bark_cedar:      [1.2, 0.731, 'wood', "red cedar and other stringy bark"],
  bark_smooth:     [1.6, 0.900, 'wood', "maple, cherry and other street trees"],
  rock_mossy:      [3.0, 1.054, 'stone', "rock under moss and lichen: forest, shaded cliffs"],
  wear:            [8.0, 1.000, 'concrete', "not a material: read it with wear() and runs()"],
} as const
// </table>
/** the computed ones: metres one tile covers */
const COMPUTED = { asphalt: 4, concrete: 3, brick: 1.8, stone: 2.4, stucco: 2, gravel: 2, membrane: 6, grass: 3, paver: 1.2, metal: 2.4, wood: 1.2, soil: 2 } as const
const kinds = Object.entries(SURFACES), old = Object.keys(COMPUTED), n = old.length, SLICES = kinds.length * 2, GROUP = 8
const plain = new DataArrayTexture(new Uint8Array(4 * n).map((_, i) => i % 4 === 3 ? 230 : 128), 1, 1, n); plain.needsUpdate = true
export const surfaceUniforms = { uSurf: { value: plain as Texture }, uSurfPic: { value: plain as Texture }, uSurfMix: { value: 0 } }
const f = (v: number) => v.toFixed(4)
export const SURF = /* glsl */`
uniform sampler2DArray uSurf, uSurfPic; // stand-ins: brightness / 2, slopes, roughness. Pictures: slice 2k = tint / 2 and roughness, 2k + 1 = slope along x (rgb) and y (alpha)
uniform float uSurfMix; // 0 = stand-ins, 1 = pictures
${kinds.map(([k], i) => `#define SURF_${k.toUpperCase()} ${i}`).join('\n')}
const float SURF_SIZE[${n}] = float[${n}](${Object.values(COMPUTED).map(f).join(', ')}); // of the stand-ins only
const vec4 SURF_INFO[${kinds.length}] = vec4[${kinds.length}](${kinds.map(([, [size, top, by]]) => `vec4(${f(1 / size)}, ${f(top * 2)}, ${old.indexOf(by)}., ${f(1 / COMPUTED[by])})`).join(', ')});
vec4 surfMade(vec4 t) { return vec4(t.r * 2., (t.gb - .5) * 2., t.a); }
vec4 surfSeen(vec4 c, vec4 s, float top, out vec3 tint) { tint = c.rgb * 2.; return vec4(dot(tint, vec3(.2126, .7152, .0722)), (vec2(s.g, s.a) - .5) * top, c.a); }
vec4 surf(int k, vec2 m, out vec3 tint) {
  vec4 i = SURF_INFO[k], v = vec4(0); tint = vec3(0);
  if (uSurfMix > 0.) v = surfSeen(texture(uSurfPic, vec3(m * i.x, float(2 * k))), texture(uSurfPic, vec3(m * i.x, float(2 * k + 1))), i.y, tint);
  if (uSurfMix < 1.) { vec4 o = surfMade(texture(uSurf, vec3(m * i.w, i.z))); v = mix(o, v, uSurfMix); tint = mix(vec3(o.x), tint, uSurfMix); }
  return v;
}
vec4 surf(int k, vec2 m) { vec3 tint; return surf(k, m, tint); }
vec3 surfTint(int k, vec2 m) {
  vec4 i = SURF_INFO[k]; vec3 t = vec3(0);
  if (uSurfMix > 0.) t = texture(uSurfPic, vec3(m * i.x, float(2 * k))).rgb * 2.;
  return uSurfMix < 1. ? mix(vec3(texture(uSurf, vec3(m * i.w, i.z)).r * 2.), t, uSurfMix) : t;
}
vec4 surfGrad(int k, vec2 m, vec2 dx, vec2 dy, out vec3 tint) {
  vec4 i = SURF_INFO[k], v = vec4(0); tint = vec3(0);
  if (uSurfMix > 0.) { vec2 a = dx * i.x, b = dy * i.x; v = surfSeen(textureGrad(uSurfPic, vec3(m * i.x, float(2 * k)), a, b), textureGrad(uSurfPic, vec3(m * i.x, float(2 * k + 1)), a, b), i.y, tint); }
  if (uSurfMix < 1.) { vec4 o = surfMade(textureGrad(uSurf, vec3(m * i.w, i.z), dx * i.w, dy * i.w)); v = mix(o, v, uSurfMix); tint = mix(vec3(o.x), tint, uSurfMix); }
  return v;
}
vec4 surfFree(int k, vec2 m, vec2 dx, vec2 dy, out vec3 tint) {
  const mat2 R = mat2(.6, .8, -.8, .6); // most pixels need only one of the two
  float t = smoothstep(-.16, .16, sin(m.x * .71 + 1.3 * sin(m.y * .53)) + sin(m.y * .83 + 1.7 * sin(m.x * .37 + 2.))); vec4 v = vec4(0), w; vec3 c; tint = vec3(0);
  if (t < 1.) { v = surfGrad(k, m, dx, dy, c) * (1. - t); tint = c * (1. - t); }
  if (t > 0.) { w = surfGrad(k, R * m + vec2(17.3, 5.1), R * dx, R * dy, c); w.yz = w.yz * R; v += w * t; tint += c * t; }
  return v;
}
vec2 wear(vec2 m, vec2 dx, vec2 dy) { return uSurfMix > 0. ? mix(vec2(.5), textureGrad(uSurfPic, vec3(m * .125, float(2 * SURF_WEAR)), dx * .125, dy * .125).ga, uSurfMix) : vec2(.5); }
vec2 runs(vec2 m, vec2 dx, vec2 dy) { return uSurfMix > 0. ? mix(vec2(.5, 0), textureGrad(uSurfPic, vec3(m * .125, float(2 * SURF_WEAR + 1)), dx * .125, dy * .125).ga, uSurfMix) : vec2(.5, 0); }
vec2 wear(vec2 m) { return wear(m, dFdx(m), dFdy(m)); }
vec2 runs(vec2 m) { return runs(m, dFdx(m), dFdy(m)); }
`
// Pass 1 writes brightness, height (millimetres) and roughness of one material; pass 2 turns height into slope. All noise wraps at the tile edge.
const PAINT = /* glsl */`
precision highp float; precision highp int;
out vec4 o;
const float PI = 3.14159265;
vec2 uv; float px, S; // position in the tile 0..1, one texel and the tile size in metres
float b = 1., h = 0., a = .9;
uniform sampler2D dice; // 512 x 512 random texels: a hash worked out in the shader takes over half a second to compile
vec4 hash(vec2 c, int seed) { return texelFetch(dice, (ivec2(c) + seed * ivec2(131, 269)) & 511, 0) * (255. / 256.); }
float noise(vec2 p, vec2 n, int seed) { p *= n; vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f);
  float x = hash(mod(i, n), seed).x, y = hash(mod(i + vec2(1, 0), n), seed).x, z = hash(mod(i + vec2(0, 1), n), seed).x, w = hash(mod(i + 1., n), seed).x;
  return mix(mix(x, y, f.x), mix(z, w, f.x), f.y); }
float fbm(vec2 p, float n, int seed) { return (noise(p, vec2(n), seed) * 4. + noise(p, vec2(n * 2.), seed + 1) * 2. + noise(p, vec2(n * 4.), seed + 2)) / 7.; }
/** distance in metres to the edges of a box of half size r around 0; positive inside */
float box(vec2 d, vec2 r) { vec2 q = r - abs(d); return min(q.x, q.y); }
float inside(float d) { return smoothstep(-.5, .5, d / (px * S)); }
float line(float d, float w) { return 1. - smoothstep(-.5, .5, (abs(d) - w * .5) / (px * S)); }
/** scattered cells: x = distance to the nearest point, y = how far inside its Voronoi cell (both in cells), zw = its random numbers */
vec4 cells(vec2 p, float n, int seed) { p *= n; vec2 i = floor(p); float d1 = 9., d2 = 9.; vec2 r = vec2(0);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 c = i + vec2(x, y); vec4 q = hash(mod(c, n), seed);
    float d = length(c + .1 + .8 * q.xy - p); if (d < d1) { d2 = d1; d1 = d; r = q.zw; } else d2 = min(d2, d); }
  return vec4(d1, d2 - d1, r); }
/** overlapping pieces, one a cell, turned any way: returns the top one's height 0..1 (0 = gap) and its random number */
vec2 pieces(float n, vec2 r, int seed, float spread) { vec2 p = uv * n, i = floor(p), top = vec2(0);
  for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) { vec2 c = i + vec2(x, y); vec4 q = hash(mod(c, n), seed), t = hash(mod(c, n), seed + 7);
    float an = (t.x - .5) * spread; vec2 d = p - c - q.xy; d = vec2(d.x * cos(an) + d.y * sin(an), d.y * cos(an) - d.x * sin(an));
    vec2 size = r * (.7 + .6 * t.yz); float e = box(d, size) / min(size.x, size.y) + (noise(uv, vec2(n * 3.), seed + 9) - .5) * .5;
    if (e > 0.) { float z = .15 + .7 * q.z + min(e, .3) * .5 + d.x * (t.w - .5) * .3; if (z > top.x) top = vec2(z, q.w); } }
  return top; }

void asphalt() {
  vec4 s = cells(uv, 260., 1), t = cells(uv, 110., 2);
  float stone = smoothstep(.45, .2, s.x), big = smoothstep(.42, .25, t.x) * step(.55, t.z);
  b = .92 + .2 * (noise(uv, vec2(512), 3) - .5) + stone * (s.z - .35) * .75 + big * (t.w - .3) * .6 + .16 * (fbm(uv, 5., 4) - .5);
  h = stone * 1.5 + big * 2. + noise(uv, vec2(256), 5);
  vec2 w = uv + (vec2(fbm(uv, 12., 6), fbm(uv, 12., 9)) - .5) * .12;
  float crack = line(cells(w, 4., 12).y * S / 8., .006) * smoothstep(.48, .6, fbm(uv, 5., 13));
  b *= 1. - .3 * crack; h -= 2.5 * crack;
  a = .92;
}
void concrete() {
  vec4 s = cells(uv, 140., 21);
  float pit = smoothstep(.26, .06, s.x) * smoothstep(.8, 1., s.z);
  b = 1. + .09 * (noise(uv, vec2(512), 22) - .5) + .13 * (fbm(uv, 24., 23) - .5) + .16 * (fbm(uv, 4., 26) - .5) - .07 * smoothstep(.58, .75, fbm(uv, 7., 29)) - .4 * pit;
  h = 1.2 * fbm(uv, 64., 32) + .4 * noise(uv, vec2(384), 35) - 3. * pit; a = .82;
}
void brick() {
  vec2 p = vec2(uv.x * 9., uv.y * 24.); float row = floor(p.y); p.x += .5 * mod(row, 2.);
  vec2 id = vec2(mod(floor(p.x), 9.), row), d = (fract(p) - .5) * vec2(.2, .075); vec4 q = hash(id, 41), r = hash(id, 42);
  float e = box(d, vec2(.095, .0325)) + (noise(uv, vec2(160), 43) - .5) * .003, m = inside(e);
  float face = .93 + (q.x - .5) * .4 + (r.x > .85 ? -.17 : 0.) + .3 * (fbm(uv, 48., 44) - .5) + .2 * (noise(uv, vec2(300), 47) - .5);
  b = mix(1.3 + .25 * (noise(uv, vec2(384), 48) - .5), face, m);
  h = mix(.8 * noise(uv, vec2(300), 49), 7. + 2. * fbm(uv, 40., 50) + q.y - 2. * smoothstep(.006, 0., e), m); a = mix(.95, .8 + .1 * q.z, m);
}
void stone() {
  float y = uv.y * S, y0 = 0., hh = .35; int row = 0;
  float H[8] = float[8](.35, .25, .3, .3, .35, .2, .35, .3);
  for (; row < 7 && y >= y0 + H[row]; row++) y0 += H[row];
  hh = H[row];
  float n = 3. + floor(hash(vec2(row, 0), 51).x * 2.999), x = uv.x * n + hash(vec2(row, 1), 52).x, i = floor(x);
  #define JOINT(j) (j + (hash(vec2(mod(j, n), float(row)), 53).x - .5) * .6)
  if (x < JOINT(i)) i -= 1.; else if (x > JOINT(i + 1.)) i += 1.;
  float l = (x - JOINT(i)) * S / n, r = (JOINT(i + 1.) - x) * S / n, e = min(min(l, r), min(y - y0, y0 + hh - y)) - .004;
  vec4 q = hash(vec2(mod(i, n), row), 54); float m = inside(e + (noise(uv, vec2(200), 55) - .5) * .004);
  b = mix(.72, 1.02 + (q.x - .5) * .28 + .28 * (fbm(uv + q.yz, 16., 56) - .5) + .2 * (noise(uv, vec2(256), 59) - .5), m);
  h = mix(0., 5. + 5. * fbm(uv, 24., 60) + 2. * noise(uv, vec2(160), 63) - 3. * smoothstep(.015, 0., e), m); a = .85;
}
void stucco() {
  vec4 s = cells(uv + (vec2(noise(uv, vec2(96), 71), noise(uv, vec2(96), 72)) - .5) * .012, 120., 73);
  float dab = smoothstep(.75, .15, s.x);
  h = 3. * dab * (.4 + s.z) + 1.5 * noise(uv, vec2(220), 74) + 2. * fbm(uv, 20., 75);
  b = .9 + .1 * dab + .1 * (noise(uv, vec2(400), 78) - .5) + .1 * (fbm(uv, 3., 79) - .5); a = .93;
}
void gravel() {
  b = .55 + .5 * (noise(uv, vec2(256), 81) - .5); h = 4. * noise(uv, vec2(160), 82);
  for (int l = 0; l < 2; l++) { float n = l == 0 ? 80. : 62.;
    vec4 s = cells(uv + (vec2(noise(uv, vec2(128), 83 + l), noise(uv, vec2(128), 85 + l)) - .5) * .008, n, 87 + l);
    float R = .42 + .2 * s.w, t = s.x / R; if (t >= 1.) continue;
    float z = 5. + 6. * s.z + 13. * sqrt(1. - t * t);
    if (z > h) { h = z; b = (.62 + .9 * s.z * s.z + .2 * (noise(uv, vec2(384), 89) - .5)) * (1. - .25 * t * t * t); } }
  a = .9;
}
void membrane() {
  float y = uv.y * 6., row = floor(y), f = fract(y);                 // strips 1 m wide, lapped along their lower edge
  float x = fract(uv.x - hash(vec2(row, 0), 91).x) * S;               // one end lap a strip
  float lap = smoothstep(.1, .09, f), end = smoothstep(.1, .09, x);
  b = 1. + .35 * (noise(uv, vec2(512), 92) - .5) + .2 * (noise(uv, vec2(256), 93) - .5) + .12 * (fbm(uv, 7., 94) - .5) + (hash(vec2(row, 1), 97).x - .5) * .1;
  h = max(lap, end) * 5. + 1.2 * noise(uv, vec2(256), 98) + 3. * fbm(uv, 10., 99);
  b *= 1. + .12 * max(lap, end) - .45 * max(line((f - .103) * 1., .016), line(x - .103, .016));
  for (int i = 0; i < 3; i++) { vec4 q = hash(vec2(i, 5), 102), r = hash(vec2(i, 6), 103); vec2 d = (fract(uv - q.xy + .5) - .5) * S;
    float e = box(d, .2 + q.zw * vec2(.45, .25)), m = inside(e);
    b = mix(b, b * (r.x < .5 ? .9 : 1.07), m) * (1. - .15 * line(e, .025)); h += 4. * m; }
  a = .85;
}
void grass() {
  float clump = smoothstep(.3, .7, fbm(uv, 14., 111)), patchy = fbm(uv, 4., 114);
  b = .45 + .2 * (noise(uv, vec2(256), 117) - .5); h = 6. * noise(uv, vec2(128), 118);
  for (int l = 0; l < 3; l++) { vec2 t = pieces(l == 2 ? 100. : 80., vec2(.09, .95), 120 + 11 * l, l == 2 ? 6.3 : 2.6);
    float z = t.x * (14. + 14. * clump) + float(l) * 3.; if (t.x > 0. && z > h) { h = z; b = .65 + .65 * t.x + .5 * (t.y - .5); } }
  b = mix(1., b, .85) * (.86 + .28 * clump) * (1. + .2 * (patchy - .5)); a = .95;
}
void paver() {
  vec2 p = uv * 12., c = floor(p); float m = mod(c.x - c.y, 4.); bool up = m > 1.5;   // herringbone of 200 x 100 mm
  vec2 org = c - (m == 1. ? vec2(1, 0) : m == 2. ? vec2(0, 1) : vec2(0)), size = up ? vec2(1, 2) : vec2(2, 1);
  vec2 d = (p - org - size * .5) * .1; vec4 q = hash(mod(org, 12.), 131);
  float e = box(d, size * .05 - .0025), s = inside(e);
  b = mix(.62, 1.03 + (q.x - .5) * .34 + .25 * (noise(uv, vec2(384), 132) - .5) + .15 * (fbm(uv, 16., 133) - .5), s);
  h = mix(0., 5. + q.y + noise(uv, vec2(200), 136) - 2. * smoothstep(.008, 0., e), s); a = .86;
}
void metal() {
  float x = fract(uv.x * 6.) * .4 - .2;                                // standing seams 400 mm apart
  float rib = smoothstep(.02, .008, abs(x)), stiff = smoothstep(.02, 0., abs(abs(x) - .067));
  h = 22. * rib + 1.5 * stiff + 2.5 * fbm(uv, 4., 141);
  b = 1. + .1 * (noise(uv, vec2(120, 3), 144) - .5) + .08 * (fbm(uv, 6., 145) - .5) + .05 * (noise(uv, vec2(512), 148) - .5) + .1 * rib - .28 * line(abs(x) - .019, .01);
  a = .38 + .15 * fbm(uv, 12., 149);
}
void wood() {
  float y = uv.y * 8., row = floor(y), f = fract(y);                   // 150 mm of each board shows
  vec4 q = hash(vec2(row, 0), 151); float x = fract(uv.x - q.x);
  float warp = fbm(uv, 6., 152), grain = noise(uv + vec2(q.y, warp * .06), vec2(5, 180), 155);
  float fine = noise(uv + vec2(0, warp * .03), vec2(40, 384), 156), butt = line((x - .5) * S, .004);
  b = 1.04 + (q.z - .5) * .16 + .3 * (grain - .5) + .2 * (fine - .5) - .5 * smoothstep(.09, .03, f) - .4 * butt;
  h = 12. * min(1. - f, f * 9.) + .8 * grain + .4 * fine - 3. * butt; a = .7;
}
void soil() {
  b = .5 + .5 * (noise(uv, vec2(256), 161) - .5); h = 8. * fbm(uv, 64., 162);
  for (int l = 0; l < 2; l++) { vec2 t = pieces(l == 0 ? 56. : 40., vec2(.75, .27), 165 + 11 * l, 3.2);
    float z = t.x * 22. + float(l) * 5.; if (t.x > 0. && z > h) { h = z; b = .6 + 1.1 * t.y * t.y + .25 * t.x + .3 * (noise(uv, vec2(64, 384), 190) - .5); } }
  b *= .85 + .3 * fbm(uv, 5., 191); a = .95;
}
`
const SLOPE = /* glsl */`
precision highp float; precision highp int;
uniform sampler2D map; uniform float gain, step; out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  #define T(x, y) texelFetch(map, (p + ivec2(x, y)) & 511, 0)
  vec4 t = T(0, 0);
  vec2 s = vec2(T(1, 0).g - T(-1, 0).g, T(0, 1).g - T(0, -1).g) * .001 / (2. * step);
  o = vec4(t.r * .5 * gain, clamp(s, -1., 1.) * .5 + .5, t.b);
}`
/** one small program a material: all twelve in one took half a second more to build */
const paintOne = (name: string, size: number) => `${PAINT}void main() { S = ${size.toFixed(2)}; px = 1. / 512.; uv = gl_FragCoord.xy * px; ${name}(); o = vec4(b, h, a, 1); }`
/** what brings each layer's mean brightness to 1, measured with data/work/S1/sheet.mjs (the random numbers are seeded, so it is the same everywhere) */
const GAIN = [1.029, 1.010, 1.040, 0.970, 1.043, 1.157, 1.003, 1.111, 1.003, 1.006, 1.021, 0.959]
let ready = false
/** true once the pictures are in and faded up (or could not be had) */
export const surfacesReady = () => ready
/** Called once by main.ts: the stand-ins first, then the pictures. */
export async function buildSurfaces(renderer: WebGLRenderer) {
  const made = await drawComputed(renderer)
  try { await fetchPictures(renderer); surfaceUniforms.uSurf.value = plain; made.dispose() /* 17 MB; nothing reads them once the pictures are up */ } catch (e) { console.error('materials failed', e) }
  ready = true
}
async function fetchPictures(renderer: WebGLRenderer) {
  await new Promise(r => setTimeout(r, 300)) // the first tiles go first
  const loader = new KTX2Loader().setTranscoderPath('/basis/').detectSupport(renderer)
  const load = async (name: string) => { const r = await fetch(`/tiles/materials/${name}.ktx2`, { priority: 'low' }); if (!r.ok) throw new Error(`${name}: ${r.status}`); const b = await r.arrayBuffer(); return new Promise<CompressedArrayTexture>((yes, no) => loader.parse(b, t => yes(t as CompressedArrayTexture), no)) }
  const groups = Math.ceil(kinds.length / GROUP), parts = await Promise.all(Array.from({ length: groups * 2 }, (_, i) => load('cs'[i % 2] + (i >> 1))))
  loader.dispose()
  // one array out of the parts: tint and slope slices take turns
  const all = parts[0].mipmaps!.map((mip, l) => {
    const step = (mip.data as Uint8Array).length / parts[0].image.depth, data = new Uint8Array(step * SLICES)
    parts.forEach((p, i) => { const d = p.mipmaps![l].data as Uint8Array; for (let k = 0; k * step < d.length; k++) data.set(d.subarray(k * step, (k + 1) * step), ((i >> 1) * GROUP + k) * 2 * step + i % 2 * step) })
    return { data, width: mip.width, height: mip.height }
  })
  const tex = new CompressedArrayTexture(all as never, all[0].width, all[0].height, SLICES, parts[0].format as never, parts[0].type)
  Object.assign(tex, { wrapS: RepeatWrapping, wrapT: RepeatWrapping, minFilter: LinearMipmapLinearFilter, magFilter: LinearFilter, anisotropy: 8 })
  for (let i = 0; i < SLICES; i += 4) { // 35 MB in one go would hold a frame up
    for (let k = i; k < Math.min(i + 4, SLICES); k++) tex.addLayerUpdate(k)
    tex.needsUpdate = true; renderer.initTexture(tex); await new Promise(requestAnimationFrame)
  }
  tex.mipmaps = []; surfaceUniforms.uSurfPic.value = tex
  const t0 = performance.now(); let t = 0
  while (t < 1) { t = Math.min((performance.now() - t0) / 1200, 1); surfaceUniforms.uSurfMix.value = t * t * (3 - 2 * t); await new Promise(requestAnimationFrame) }
}
/** The shaders build off the main thread and one layer is drawn a frame, so for the first moments every surface is plain. */
async function drawComputed(renderer: WebGLRenderer) {
  const out = new WebGLArrayRenderTarget(512, 512, n, { depthBuffer: false }), tmp = new WebGLRenderTarget(512, 512, { depthBuffer: false, type: HalfFloatType })
  Object.assign(out.texture, { wrapS: RepeatWrapping, wrapT: RepeatWrapping, minFilter: LinearMipmapLinearFilter, magFilter: LinearFilter, generateMipmaps: true, anisotropy: 8 })
  let seed = 0; const random = new Uint8Array(512 * 512 * 4)
  for (let i = 0; i < random.length; i++) { let t = seed = seed + 0x6d2b79f5 | 0; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); random[i] = (t ^ t >>> 14) >>> 24 }
  const dice = new DataTexture(random, 512, 512); dice.needsUpdate = true
  const make = (fragmentShader: string, uniforms: Record<string, { value: any }>) => new RawShaderMaterial({ glslVersion: GLSL3, uniforms, fragmentShader, depthTest: false, depthWrite: false,
    vertexShader: 'in vec3 position; void main() { gl_Position = vec4(position.xy, 0, 1); }' })
  const paints = Object.entries(COMPUTED).map(([name, size]) => make(paintOne(name, size), { dice: { value: dice } }))
  const slope = make(SLOPE, { map: { value: tmp.texture }, gain: { value: 1 }, step: { value: 1 } })
  const plane = new PlaneGeometry(2, 2), quad = new Mesh(plane, slope), camera = new OrthographicCamera(), all = new Group()
  for (const m of [...paints, slope]) all.add(new Mesh(plane, m))
  const bound = () => [renderer.getRenderTarget(), renderer.getActiveCubeFace(), renderer.getActiveMipmapLevel()] as const
  let before = bound(); renderer.setRenderTarget(tmp) // the program depends on what it draws into
  const ready = renderer.compileAsync(all, camera); renderer.setRenderTarget(...before)
  await ready
  for (const [i, size] of Object.values(COMPUTED).entries()) {
    await new Promise(requestAnimationFrame)
    before = bound()
    const check = renderer.debug.checkShaderErrors; renderer.debug.checkShaderErrors = false // asking for the log waits for the graphics process
    quad.material = paints[i]; renderer.setRenderTarget(tmp); renderer.render(quad, camera)
    slope.uniforms.gain.value = GAIN[i]; slope.uniforms.step.value = size / 512; quad.material = slope
    out.texture.mipmapsAutoUpdate = i === n - 1 // one mipmap build for the whole array, after the last layer
    renderer.setRenderTarget(out, i); renderer.render(quad, camera)
    renderer.setRenderTarget(...before); renderer.debug.checkShaderErrors = check
  }
  tmp.dispose(); dice.dispose(); plane.dispose(); for (const m of [...paints, slope]) m.dispose()
  surfaceUniforms.uSurf.value = out.texture; return out
}
