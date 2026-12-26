import { DataTexture, LinearFilter, RepeatWrapping } from 'three'
import { ORIGIN } from '../../core/types'
import { SURFACES } from '../../core/surfaces'
/** Close-up ground: what each kind of surface looks like, shared by layers/terrain.ts and layers/streets.ts (both pass through share(), which brings surf()).
 *  A pixel's kind is a number: an index into NAMES of pipeline/ground/paint.py, read from the class picture (classes.ts) or from the alpha of a street mesh's colour.
 *  gMaterial(kind) is the one place that turns it into a surface: to use another photo for a kind, change its line in LOOKS.
 *  uStreet holds in red the local street-grid bearing (degrees mod 90, x 2) in 50 m cells, from pipeline/ground/pack.py; 44.5 (downtown) where nothing is loaded; read it with texelFetch.
 *  Its other three colours are smooth noise, which has nothing to do with streets: a texture of its own would be one more than a shader may have. */
const N = 256, CELL = 50, WEST = -N * CELL / 2
/** The noise: random numbers GRID to a side, STEPS texels from one to the next, run over smoothly between them (the card does the rest). It repeats after GRID of its cells, so blots of 2 m after 256 m */
export const GRID = 128
const STEPS = 4, SIDE = GRID * STEPS
const pixels = new Uint8Array(4 * SIDE * SIDE).fill(89)
{
  let seed = 0x9e3779b9; const dice = Float32Array.from({ length: 3 * GRID * GRID }, () => { seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5; return (seed >>> 0) / 2 ** 32 * 255 })
  const ease = Array.from({ length: STEPS }, (_, i) => (i / STEPS) ** 2 * (3 - 2 * i / STEPS))
  for (let y = 0; y < SIDE; y++) for (let x = 0; x < SIDE; x++) for (let k = 0; k < 3; k++) {
    const i = x / STEPS | 0, j = y / STEPS | 0, u = ease[x % STEPS], v = ease[y % STEPS], at = (a: number, b: number) => dice[3 * ((b % GRID) * GRID + a % GRID) + k]
    pixels[4 * (y * SIDE + x) + 1 + k] = (at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v) + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v + .5
  }
}
const tex = new DataTexture(pixels, SIDE, SIDE); tex.magFilter = tex.minFilter = LinearFilter; tex.wrapS = tex.wrapT = RepeatWrapping; tex.needsUpdate = true
const asked = new Set<string>()
/** Fetch the bearings of the 1.5 km source tile that holds map point e, n. */
export function loadBearings(e: number, n: number) {
  const e0 = Math.floor(e / 1500) * 1500, n0 = Math.floor(n / 1500) * 1500, key = `${e0}_${n0}`; if (asked.has(key)) return; asked.add(key)
  fetch(`/tiles/ground/dir/${key}.bin`).then(r => r.ok ? r.arrayBuffer() : null).then(b => {
    if (!b || b.byteLength !== 900) return
    const a = new Uint8Array(b), col = (e0 - ORIGIN.e - WEST) / CELL, row = (ORIGIN.n - n0 - WEST) / CELL - 1 // file row 0 = south, texture row = +z
    for (let j = 0; j < 30; j++) if (row - j >= 0 && row - j < N && col >= 0 && col + 30 <= N) for (let i = 0; i < 30; i++) pixels[4 * ((row - j) * SIDE + col + i)] = a[j * 30 + i]
    tex.needsUpdate = true
  })
}
/** pipeline/ground/paint.py NAMES and RGB, in the same order */
export const KINDS: [string, number, number, number][] = [
  ['lot', 126, 126, 124], ['asphalt', 103, 107, 112], ['lane', 107, 109, 110], ['sidewalk', 156, 153, 147], ['yard', 106, 118, 68], ['grass', 92, 116, 50], ['wood', 80, 89, 58],
  ['plaza', 160, 153, 143], ['sand', 183, 167, 133], ['ballast', 116, 105, 94], ['pier', 139, 127, 111], ['sea', 62, 70, 68], ['pond', 74, 94, 96], ['dirt', 137, 120, 99], ['deck', 152, 148, 141],
  ['drive', 98, 100, 103], ['path', 107, 109, 109], ['bike', 103, 106, 110], ['gravel', 158, 146, 126], ['trail', 111, 93, 72], ['boulevard', 104, 122, 60], ['apron', 150, 147, 140], ['shoulder', 122, 112, 92],
  ['court', 84, 112, 98], ['mulch', 124, 98, 72], ['board', 131, 113, 92], ['kerb', 176, 173, 165], ['white', 214, 214, 208], ['yellow', 212, 168, 44], ['green', 66, 124, 82], ['steps', 160, 157, 150], ['pit', 92, 76, 58], ['lawn', 100, 122, 56], ['rough', 117, 119, 74], ['bed', 78, 62, 48], ['patio', 148, 141, 132],
  ['rock', 112, 109, 102], ['moss', 97, 101, 76], ['shingle', 128, 122, 111],
]
/** What a kind is made of up close. photo: a key of SURFACES, z times its real size, of whose colours the share `rich` shows and of whose slopes `bump`. laid: 1 = along the streets, 2 = and it has joints, so no second copy is mixed in to hide the repeat; 3 = joints, in a plane of its own (walls, slopes).
 *  vary: lighter and darker by how much, at how many blots a metre, and once more, finer. litter: leaves and needles: how much lies there, how light they are, the share they hide of what is below.
 *  under: a second photo that shows through (photo, z, rich, bump). gloss: roughness where the photo has faded out; asphalt keeps a little gloss, so that a road glints far off. sky: how much sky it mirrors.
 *  how: what gMaterial does to it afterwards, and p, q for that. */
type Look = { photo: keyof typeof SURFACES; how?: keyof typeof HOW; z?: number; rich?: number; bump?: number; laid?: 1 | 2 | 3; p?: number; q?: number; vary?: number[]; litter?: number[]; under?: [Look['photo'], number, number, number]; gloss?: number; sky?: number }
/** blots a metre of the two noises each `how` needs, and of two more, finer ones */
const HOW = { plain: [0, 0, 23, 0], road: [.11, .43, 5, 0], slabs: [.37, .35, 0, 0], lawn: [.23, 1.3, 6.3, 17], floor: [.33, 1.1, 23, 0], trail: [.31, 3.7, 1.3, 19], shore: [0, 0, 23, 0], bank: [0, 0, 0, 0] }
/** patched: share of 7 x 5 m blocks with a patch of newer tar; cracked: 0..1 */
const road = (photo: Look['photo'], patched: number, cracked: number): Look => ({ how: 'road', photo, p: patched, q: cracked, laid: 1, rich: .85, bump: .8, vary: [.16, .55, .07, 3.1], under: ['asphalt_cracked', 1, 1.1, 1], gloss: .8, sky: 1 })
const slabs = (metres: number): Look => ({ how: 'slabs', photo: 'sidewalk', p: metres, laid: 2, rich: .8, bump: .9 })
/** worn: bare earth showing */
const lawn = (photo: 'lawn' | 'grass', worn: number): Look => ({ how: 'lawn', photo, p: worn, rich: .9, bump: photo === 'grass' ? .7 : .6, vary: [0, .55], under: ['earth', 1, .8, .6] })
const loose = (photo: Look['photo'], z: number, rich: number): Look => ({ photo, z, rich, vary: [.2, .8, .08, 3.3] })
/** bare shore: rock or stones; boulders: share of the places for one that have one */
const shore = (boulders: number, l: Look): Look => ({ z: 1.6, rich: 1.15, bump: 1.2, vary: [.3, .45], ...l, how: 'shore', p: boulders })
const boards: Look = { photo: 'wood', laid: 2, rich: .9, bump: .8, vary: [.12, .6] }, cast: Look = { photo: 'concrete', laid: 1, vary: [.2, 2.1] }, mulch = loose('mulch', 1, 1)
/** a slope too steep for anything to grow: earth or rock, and p of it rock again, larger */
const bank = (photo: Look['photo']): Look => ({ how: 'bank', photo, laid: 3, rich: 1.3, bump: 1.3, p: .45, under: ['rock', 4.7, 1.3, 1] }), upright: Look = { photo: 'weathered', laid: 3, bump: 1 }, coping: Look = { photo: 'concrete', laid: 1, rich: .9, bump: .6 }
const LOOKS: Record<string, Look> = {
  asphalt: road('asphalt_old', .2, .32), lot: road('asphalt_old', .12, .4), lane: road('asphalt_old', .35, .5), drive: { ...road('asphalt_old', 0, .3), litter: [.06, 1, .8] }, path: road('asphalt', 0, .22), bike: road('asphalt', 0, .12), court: { photo: 'asphalt', z: .8, rich: .35, bump: .3 },
  sidewalk: slabs(1.2), apron: slabs(2.4), patio: slabs(.6), steps: cast, kerb: cast, plaza: { photo: 'paver', laid: 2, rich: .8, bump: .8, vary: [.14, .8, .07, 3.7] }, pier: boards, deck: boards, board: boards,
  grass: lawn('lawn', 0), boulevard: lawn('lawn', .12), lawn: lawn('lawn', .04), yard: lawn('grass', .2), rough: lawn('grass', .2), wood: { how: 'floor', photo: 'leaves', rich: .9, vary: [.3, .9] }, trail: { how: 'trail', photo: 'earth', rich: .9, bump: .8, vary: [.3, .8], litter: [.12, 1.15, .75] },
  gravel: { ...loose('gravel', .8, .6), litter: [0, .75, .6] }, shoulder: { ...loose('gravel', 1, .8), litter: [.3, .9, .8] }, ballast: loose('gravel', 2.2, 1), sand: loose('sand', 1, 1), dirt: loose('soil', 1, .9), mulch, bed: mulch, pit: mulch,
  rock: shore(.3, { photo: 'rock' }), moss: shore(.15, { photo: 'rock_mossy' }), shingle: shore(.2, { ...loose('gravel', 3.2, 1.15), bump: .7 }),
}
/** Kinds that are in no picture: walls and slopes (terrain.ts), with their colours. The order of the first eight is that of `_WALL`: concrete, fieldstone, block, timber, and the coping of each */
const MORE: [string, Look, number, number, number][] = [
  ['wall', upright, .33, .32, .3], ['rubble', { ...upright, photo: 'rubble', z: 1.3 }, .27, .25, .225], ['block', { ...upright, photo: 'rockface', z: .55, bump: .7 }, .34, .31, .27], ['timber', { ...upright, photo: 'wood', z: 1.4 }, .15, .112, .078],
  ['cap', { ...coping, photo: 'weathered' }, .37, .358, .336], ['cap_rubble', coping, .302, .28, .252], ['cap_block', coping, .381, .347, .302], ['cap_timber', { ...coping, photo: 'wood', laid: 2 }, .15, .112, .078],
  ['cast', { ...upright, photo: 'cast' }, .33, .32, .3], ['face', { ...upright, photo: 'concrete' }, .33, .32, .3], ['bank', bank('earth'), .235, .19, .135], ['cliff', bank('rock'), .2, .19, .175],
]
const PAINT = ['white', 'yellow', 'green'], PAVED = ['asphalt', 'lane', 'sidewalk', 'plaza', 'drive', 'path', 'bike', 'apron'] // steeper than any street: a retaining wall
/** Eight rows of four numbers a kind, as two matrices (the last two rows are empty), and as many for a kind that is not in LOOKS. Uniforms and not constants: a constant array is written out again for every pixel by Direct3D (ANGLE does not tell it that nobody writes to it) */
const ALL: [string, Look | undefined][] = [...KINDS.map(([k]) => [k, LOOKS[k]] as [string, Look]), ...MORE.map(([k, l]) => [k, l] as [string, Look]), ['none', undefined]], photo = (k: Look['photo']) => Object.keys(SURFACES).indexOf(k)
const rows = ALL.flatMap(([k, l]) => { const how = l?.how ?? 'plain', [a = 0, b = 0, c = 0, d = 0] = l?.vary ?? [], [much = 0, light = 0, hides = 0] = l?.litter ?? [], [below, ...rest] = l?.under ?? ['rock', 1, 0, 0]
  return [Object.keys(HOW).indexOf(how), l?.laid ?? 0, ...HOW[how].slice(0, 2), l ? photo(l.photo) : -1, l?.z ?? 1, l?.rich ?? 1, l?.bump ?? .7, photo(below), ...rest, a, b, c, d, much, light, hides, +PAVED.includes(k), l?.p ?? 0, l?.q ?? 0, PAINT.includes(k) ? .86 : l?.gloss ?? 1, PAINT.includes(k) ? .35 : l?.sky ?? 0, HOW[how][2], HOW[how][3], 0, 0, 0, 0, 0, 0] })
const linear = (v: number) => +(((v / 255 + .055) / 1.055) ** 2.4).toFixed(4)
export const streetUniforms = { uStreet: { value: tex }, uLook: { value: new Float32Array(rows) }, uPalette: { value: new Float32Array([...KINDS.flatMap(([, ...rgb]) => rgb.map(linear)), ...MORE.flatMap(([, , ...rgb]) => rgb)]) } }
/** Goes after <common>. The caller runs gStart(world xz) and sets gNear (1 close up, 0 from 80 m), then calls gMaterial.
 *  It returns what to multiply the colour by (average 1) and sets gSlope (world x, z), gRough and gSky (how much sky it mirrors). */
export const GROUND = /* glsl */`
uniform sampler2D uStreet;
${ALL.map(([k], i) => `#define K_${k.toUpperCase()} ${i}`).join('\n')}
${Object.keys(HOW).map((h, i) => `#define HOW_${h.toUpperCase()} ${i}`).join('\n')}
uniform mat4 uLook[${rows.length / 16}]; uniform vec3 uPalette[${ALL.length - 1}];
vec2 gP, gDx, gDy, gQ, gTapX, gTapY, gSlope = vec2(0); float gPx, gNear = 0., gRough = 1., gSky = 0., gDark = 1.;
/** gPx: about how large a pixel is on the ground. gDark: how light or dark the ground is here (set by gTone) */
int gRow(int k) { return 2 * min(k, K_NONE); }
float gGloss(int k) { return uLook[gRow(k) + 1][1].z; }
/** where the photos lie: the place on them in metres and how far it moves from one pixel to the next. Seen at a grazing angle one side of a pixel is many times the other: a few taps a sample are enough */
void gPlane(vec2 q, vec2 dx, vec2 dy) { gQ = q; float x = dot(dx, dx), y = dot(dy, dy), r = sqrt(y / max(x, 1e-12)) * .25; gTapX = dx * max(1., r); gTapY = dy * max(1., .0625 / max(r, 1e-9)); }
void gHere(vec2 p, vec2 dx, vec2 dy) { gP = p; gDx = dx; gDy = dy; gPx = length(dx) + length(dy); }
/** call outside any if: it needs the neighbouring pixels */
void gStart(vec2 p) { gHere(p, dFdx(p), dFdy(p)); gPlane(p, gDx, gDy); }
/** smooth noise, -.5 to .5; gNoise2: at two places (xy, zw); gNoise4: two of them at each. Read, not worked out: a tenth of the code of a hash of four corners */
float gNoise(vec2 p) { return textureLod(uStreet, p * ${1 / GRID}, 0.).g - .5; }
vec4 gNoise4(vec4 p) { p *= ${1 / GRID}; return vec4(textureLod(uStreet, p.xy, 0.).gb, textureLod(uStreet, p.zw, 0.).gb) - .5; }
vec2 gNoise2(vec4 p) { return gNoise4(p).xz; }
/** three random numbers for a place on a grid of whole numbers: the noise where it has just one */
vec3 gRand(vec2 id) { return textureLod(uStreet, id * ${1 / GRID} + ${.5 / SIDE}, 0.).gba; }
/** 0 below a, 1 above b, straight between: half of what smoothstep costs */
float gRamp(float a, float b, float x) { return clamp((x - a) / (b - a), 0., 1.); }
/** turns world xz into street-grid coordinates */
mat2 gGrid() { float t = texelFetch(uStreet, ivec2((gP - ${WEST.toFixed(1)}) / ${CELL.toFixed(1)}), 0).r * (255. / 2. * .0174533), c = cos(t), s = sin(t); return mat2(c, s, s, -c); }
/** share of a pixel fw wide, d from the middle of a line w wide, that the line covers */
float gLine(float d, float w, float fw) { return clamp((clamp(d + fw * .5, -w * .5, w * .5) - clamp(d - fw * .5, -w * .5, w * .5)) / fw, 0., 1.); }
/** needles, twigs and leaves lying about: how much is covered, and their colour */
float gLitter(float much) { return gRamp(.64, .76, dot(gNoise2(gP.xyxy * vec4(.7, .7, 2.9, 2.9)), vec2(1., .6)) + dot(gNoise2(gP.xyyx * vec4(31, 47, 53, 29)), vec2(.75)) + much) * gRamp(.09, .02, gPx); }
const vec3 gLeaf = vec3(.95, .62, .34);

/** paint rolled onto rough asphalt, worn through on the high stones: 0 = gone, 1 = whole */
float gWear() { return 1. - .75 * smoothstep(.04, .42, dot(gNoise2(gP.xyxy * vec4(1.9, 1.9, 7, 7)), vec2(1., .45)) + gNoise(gP * 38.) * .6 * gRamp(.05, .01, gPx)); }

/** Every kind goes through the same few photos and noises; what differs between them is in LOOKS. Direct3D's compiler, which nearly every visitor on Windows has, writes out every function at every call, and takes far more than twice the
 *  time for twice the code. So the ground, walls and slopes all call this once, and a photo is read in ONE place: a loop over what lies there (up to three layers, each up to two copies turned against each other), whose number of rounds
 *  is only known at run time, or the compiler would write it out six times. A new kind should get by with what is here. */
vec3 gMaterial(int k) {
  int at = gRow(k); mat4 look = uLook[at], more = uLook[at + 1]; vec4 one = look[0], photo = look[1], vary = look[3], some = more[0], last = more[1]; gSlope = vec2(0); gRough = last.z; gSky = last.w * gNear; vec3 c = vec3(1);
  if (photo.x >= 0.) {
    int how = int(one.x); float p = last.x; mat2 M = mat2(1, 0, 0, 1); if (one.y == 1. || one.y == 2.) M = gGrid();
    vec2 m = M * gP, foot = max(abs(M * gDx) + abs(M * gDy), 1e-4), off = vec2(0), a = gNoise2(gP.xyxy * one.zzww), b = gNoise2(gP.xyxy * vary.yyww), fine = gNoise2(gP.xyxy * more[2].xxyy); float wide = max(foot.x, foot.y), dirt = .5;
    if (how == HOW_ROAD || how == HOW_SLABS) dirt = wear(gP, gDx, gDy).x;
    // first what lies there: the shares of the second photo (w) and of a patch of newer tar (tar), and what each is multiplied by
    float w = 0., tar = 0., dark = .9, seam = 1., t = 0.; vec3 light = vec3(1. + vary.x * b.x + vary.z * b.y), below = light; mat2 along = M;
    if (how == HOW_ROAD) {
      w = gRamp(.15, .27, a.x + .35 * a.y + last.y - .3); light *= 1. - .1 * gRamp(.72, .88, dirt); below = light; // cracks; oil and dirt
      vec2 id = floor(m / vec2(7, 5)); vec3 r = gRand(id);
      if (r.x < p) { // a rectangle of newer tar, a little darker or lighter, with a sealed edge
        vec2 h = vec2(.6, .35) + vec2(2.2, 1.4) * r.yz, d = abs(m - (id + .5) * vec2(7, 5) - (gRand(id + 7.).xy - .5) * (vec2(6.8, 4.8) - 2. * h)) - h;
        float edge = max(d.x, d.y) + .03 * fine.x; tar = clamp(.5 - edge / wide, 0., 1.); if (r.x < p * .7) dark = .74; seam = 1. - .35 * gLine(edge, .035, wide);
      }
    } else if (how == HOW_SLABS) { vec3 r = gRand(floor(m / p)); if (r.x >= .5) along = mat2(M[0].yx, M[1].yx); off = r.xy * 3.; // each slab its own piece of the photo
    } else if (how == HOW_LAWN) {
      light = (1. + .2 * a.y + .16 * a.x) * (1. + vec3(.28, .08, -.06) * (b.x + .5 * a.x)); below = vec3(1.05, .82, .72); // drier here, greener there, never blue
      w = .8 * gRamp(.45, .7, b.x + .6 * a.y + p + dot(fine, vec2(.35, .3)) * gRamp(.1, .03, gPx));
    } else if (how == HOW_FLOOR) light *= mix(vec3(1.25, 1., .8), vec3(.85, 1.1, .75), gRamp(-.05, .2, a.x + .5 * a.y)); // under trees: leaves, moss, bare earth
    else if (how == HOW_BANK) w = p;
    if (one.y < 2.) t = gRamp(-.03, .03, gNoise(gP * .19 + 5.)); // where the turned copy lies; most places have only one of the two

    int taps = w + tar > 0. ? 6 : 2; float rough = 0.; vec3 share = vec3((1. - w) * (1. - tar), w * (1. - tar), tar); mat2 turned = mat2(.6, .8, -.8, .6) * along; c = vec3(0);
    for (int i = 0; i < taps; i++) {
      int l = i >> 1; bool turn = (i & 1) == 1; float all = (l == 0 ? share.x : l == 1 ? share.y : share.z) * (turn ? t : 1. - t); if (all < .004) continue;
      vec4 L = l == 0 ? photo : l == 1 ? look[2] : vec4(SURF_TAR, 1., .8, .8); mat2 T = turn ? turned : along; L.y = 1. / L.y;
      vec3 tint; vec4 v = surfGrad(int(L.x), (T * gQ + off + 1.3 * float(l)) * L.y, T * gTapX * L.y, T * gTapY * L.y, tint);
      c += all * max(1. + (tint - 1.) * L.z, 0.) * (l == 0 ? light : l == 1 ? below : vec3(dark)); gSlope += all * L.w * (v.yz * T); rough += all * v.w;
    }
    gSlope *= gNear; gRough = mix(last.z, rough, gNear);

    if (how == HOW_ROAD) { c *= seam; float polish = clamp((1. - gDark) * 4., 0., 1.); gRough *= 1. - .22 * polish; gSlope *= 1. - .5 * polish; // tyres and oil leave it dark and smooth
    } else if (how == HOW_SLABS) { // broom-finished concrete scored in squares of p metres along the street, with a trowelled band round each
      vec2 f = m - floor(m / p) * p, e = min(f, p - f), joint = clamp((.006 + .5 * foot - e) / foot, 0., 1.) * min(vec2(1), .012 / foot), g = floor(gP * 4.); vec3 r = gRand(g);
      float line = max(joint.x, joint.y), band = clamp(1. - (min(e.x, e.y) - .055) / wide, 0., 1.), moss = gRamp(.12, .28, a.x) * line; // the band is smooth and a touch lighter
      float gum = r.x < .03 ? clamp(.5 - (length(gP * 4. - g - r.yz * .6 - .2) - .09) / (4. * wide), 0., 1.) * gRamp(.06, .02, wide) : 0.; // old chewing gum
      c = mix(c, vec3(1.02), band * .5) * ((.964 + .04 * off.x - .12 * gRamp(.6, .9, dirt) - .35 * gum + .05 * a.y) * (1. - .5 * line)) * (1. - vec3(.2, .05, .4) * moss);
      gSlope += (sign(f - p * .5) * joint * step(e, vec2(.012)) * (.5 * gNear)) * M; // the joint is a shallow V
    } else if (how == HOW_TRAIL) { // trodden earth: roots across it, here and there
      vec2 n = gNoise4(gP.xyxy * 9.).xy; float root = clamp(1. - (abs(fine.x + .35 * a.y) - .012) / (.018 + gPx), 0., 1.) * gRamp(.09, .19, a.x);
      c = mix(c, vec3(.78, .7, .6) * (1. + .5 * fine.y), root); gSlope += root * n * 1.5 * gNear;
    } else if (how == HOW_SHORE) { // two sizes of boulder, both worked out at once; wet where it is dark
      const vec4 Z = vec4(1.7, 1.7, .765, .765); vec4 q = gP.xyxy / Z, i = floor(q); vec3 r = gRand(i.xy), s = gRand(i.zw); q -= i + .3 + .4 * vec4(r.xy, s.xy);
      vec2 R = .2 + .2 * vec2(r.z, s.z), d = vec2(length(q.xy), length(q.zw)) + .12 * gNoise2(gP.xyxy * 5. / Z), is = step(fract(vec2(r.x + r.z, s.x + s.z) * 7.), vec2(p)), in_ = is * clamp((R - d) / max(gPx / Z.xz, .02), 0., 1.), damp = 1. - .45 * is * (1. - in_) * clamp(3.86 - d / (.35 * R), 0., 1.);
      c = mix(c * damp.x, (.75 + .5 * r.y) * (.5 + .5 * c), in_.x); c = mix(c * damp.y, (.75 + .5 * s.y) * (.5 + .5 * c), in_.y); gSlope -= (in_.x * q.xy / R.x + in_.y * q.zw / R.y) * .9 * gNear;
      gRough = mix(gRough, .7, gRamp(.93, .77, gDark)); // .45 shone blue-white under the moon
    }
    if (some.z > 0.) c = mix(c, gLeaf * some.y * (.9 + .9 * fine.x), gLitter(some.x) * some.z); // blown in from the sides
  }
  return c;
}
`
