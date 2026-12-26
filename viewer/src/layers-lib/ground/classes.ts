import { Box2, DataTexture, LinearFilter, NearestFilter, RedFormat, RepeatWrapping, Vector2, type Texture, type Vector3, type WebGLRenderer } from 'three'
import { ORIGIN } from '../../core/types'
import { KINDS } from './detail'
/** What the ground is, pixel by pixel, round the camera: the class picture (0.25 m, an index into KINDS of detail.ts) and how light or dark the material is there (0.5 m, `weather`),
 *  written by pipeline/ground/pack.py as tiles/ground/class/E_N.webp and tiles/ground/weather/E_N.webp per 500 m leaf.
 *  The four leaves nearest the camera live in one texture, each in the quarter given by its number modulo 2, so nothing moves when the camera does. */
const LEAF = 500, PX = 2000, TONE = 1000, STRIP = 250
const blank = (n: number) => { const t = new DataTexture(null, n, n, RedFormat); t.source.dataReady = false; t.wrapS = t.wrapT = RepeatWrapping; t.unpackAlignment = 1; t.needsUpdate = true; return t }
const kinds = blank(2 * PX), weather = blank(2 * TONE); kinds.magFilter = kinds.minFilter = NearestFilter; weather.magFilter = weather.minFilter = LinearFilter
const leaves = Array.from({ length: 4 }, () => new Vector2(1e6, 1e6))
export const classUniforms = { uClass: { value: kinds as Texture }, uWeather: { value: weather as Texture }, uLeaf: { value: leaves } }
type Job = { slot: number; leaf: Vector2; kind: Uint8Array | null; tone: Uint8Array | null; left: number; row: number }
const want = Array.from({ length: 4 }, () => new Vector2(1e6, 1e6)), jobs = new Map<string, Job>()
let worker: Worker | null = null
/** Call once a frame. Spreads each leaf's upload over 8 frames (0.5 MB each). */
export function followClasses(renderer: WebGLRenderer, p: Vector3) {
  if (!worker) {
    worker = new Worker(new URL('./class.worker.ts', import.meta.url), { type: 'module' })
    worker.onmessage = ({ data: { id, out } }) => { const j = jobs.get(id.slice(1)); if (!j) return; if (!out) { jobs.delete(id.slice(1)); return } if (id[0] === 'k') j.kind = out; else j.tone = out; j.left-- }
  }
  const x = Math.floor((p.x - LEAF / 2) / LEAF), z = Math.floor((p.z - LEAF / 2) / LEAF)
  for (let i = x; i < x + 2; i++) for (let k = z; k < z + 2; k++) {
    const slot = (i & 1) + 2 * (k & 1); if (want[slot].x === i && want[slot].y === k) continue
    want[slot].set(i, k); const name = `${i * LEAF + ORIGIN.e}_${ORIGIN.n - (k + 1) * LEAF}`
    for (const [key, j] of jobs) if (j.slot === slot) jobs.delete(key)
    jobs.set(name, { slot, leaf: new Vector2(i, k), kind: null, tone: null, left: 2, row: 0 })
    worker.postMessage({ id: 'k' + name, url: new URL(`/tiles/ground/class/${name}.webp`, location.href).href, n: PX }); worker.postMessage({ id: 't' + name, url: new URL(`/tiles/ground/weather/${name}.webp`, location.href).href, n: TONE })
  }
  for (const [name, j] of jobs) {
    if (j.left) continue
    const sx = j.slot & 1, sy = j.slot >> 1
    const put = (data: Uint8Array, n: number, to: Texture, y: number, rows: number) => { const t = new DataTexture(data, n, n, RedFormat); t.unpackAlignment = 1; renderer.copyTextureToTexture(t, to, new Box2(new Vector2(0, y), new Vector2(n, y + rows)), new Vector2(sx * n, sy * n + y)) }
    if (!j.row) leaves[j.slot].set(1e6, 1e6)
    put(j.kind!, PX, kinds, j.row, STRIP); j.row += STRIP
    if (j.row >= PX) { put(j.tone!, TONE, weather, 0, TONE); leaves[j.slot].copy(j.leaf); jobs.delete(name) }
    break
  }
}
export const classesBusy = () => jobs.size > 0
/** kinds without a straight edge: they run into each other */
const NATURAL = ['yard', 'grass', 'wood', 'sand', 'ballast', 'sea', 'pond', 'dirt', 'gravel', 'trail', 'boulevard', 'shoulder', 'mulch', 'lawn', 'rough', 'bed', 'pit', 'rock', 'moss', 'shingle']
const bits = (from: number) => `0x${KINDS.reduce((n, [k], i) => i >= from && i < from + 32 && NATURAL.includes(k) ? n + 2 ** (i - from) : n, 0).toString(16)}u` // one bit a kind
/** Goes after GROUND. gGround(picture colour, kind) -> the ground's colour here, sharp close up; the picture alone from where a pixel covers a metre of it. And the kind it is, for gMaterial.
 *  The class picture is read with its own repeat (1000 m) and four squares at a time: Direct3D's compiler is slow, and its time grows faster than the code (see gMaterial). */
export const CLASSES = /* glsl */`
uniform sampler2D uClass, uWeather; uniform vec2 uLeaf[4];
bool gKnown(vec2 p) { vec2 l = floor(p / ${LEAF.toFixed(1)}), h = mod(l, 2.); return uLeaf[int(h.x + 2. * h.y)] == l; }
#define SQUARE(p) textureLod(uClass, (p) * ${1 / (2 * LEAF)}, 0.).r
int gAt(vec2 p) { return int(SQUARE(p) * 255. + .5); }
float gToneAt(vec2 p) { return pow(1. + (textureLod(uWeather, p / ${(2 * LEAF).toFixed(1)}, 0.).r * 255. - 128.) / 400., 2.2); }
/** how much lighter or darker than its material the ground is here */
float gTone(vec2 p) { return gDark = gKnown(p) ? gToneAt(p) : 1.; }
/** 1 = a kind without a straight edge */
ivec4 gSoft(ivec4 k) { uvec4 low = uvec4(lessThan(k, ivec4(32))), by = uvec4(k & 31); return ivec4(((uvec4(${bits(0)}) >> by) * low + (uvec4(${bits(32)}) >> by) * (1u - low)) & 1u); }
bool gHave = false; ivec4 gFour = ivec4(-1); vec2 gPart = vec2(0); // is the place in the class picture; the four squares round it, and where between them it lies
void gLook(vec2 p) {
  vec2 q = p * 4. - .5, i = floor(q); gPart = q - i; i = (i + .5) * ${1 / (2 * PX)};
  gFour = ivec4(vec4(textureLod(uClass, i, 0.).r, textureLodOffset(uClass, i, 0., ivec2(1, 0)).r, textureLodOffset(uClass, i, 0., ivec2(0, 1)).r, textureLodOffset(uClass, i, 0., ivec2(1, 1)).r) * 255. + .5);
}
/** the two kinds that meet nearest the place of gLook, and the share t (.5 to 1) of the first: edges run smoothly between the picture's squares. d: 0 on the edge, 1 a quarter metre off it */
void gEdge(float px, out int a, out int b, out float t, out float d) {
  ivec4 c = gFour; vec2 f = gPart, g = 1. - f; a = b = c.x; t = d = 1.; if (c == c.xxxx) return;
  vec4 w = vec4(g.x * g.y, f.x * g.y, g.x * f.y, f.x * f.y), s = vec4(dot(w, vec4(equal(c, c.xxxx))), dot(w, vec4(equal(c, c.yyyy))), dot(w, vec4(equal(c, c.zzzz))), dot(w, vec4(equal(c, c.wwww))));
  float m = max(max(s.x, s.y), max(s.z, s.w)); a = s.x == m ? c.x : s.y == m ? c.y : s.z == m ? c.z : c.w; s *= vec4(notEqual(c, ivec4(a))); float n = max(max(s.x, s.y), max(s.z, s.w)); b = s.x == n ? c.x : s.y == n ? c.y : s.z == n ? c.z : c.w;
  d = m - n; t = clamp(.5 + d / (8. * max(px, .004)), .5, 1.);
}
/** what a colour gives away, where the kind is not known (yet) */
int gGuess(vec3 c) {
  vec3 p = pow(c, vec3(1. / 2.2)) * 255.; float green = (2. * p.g - p.r - p.b) / (p.r + p.g + p.b + 1.);
  return p.b > p.r + 4. && p.g < 100. ? K_SEA : p.r - p.b > 100. ? K_YELLOW : p.g > 195. ? K_WHITE : green > .05 ? p.g < 102. ? K_WOOD : K_GRASS : p.r - p.b > .14 * p.r ? K_DIRT : p.g > 138. ? K_SIDEWALK : K_ASPHALT;
}
vec3 gGround(vec3 c, out int kind) {
  float la = length(gDx), lb = length(gDy), big = max(la, lb), small = min(la, lb), sharp = gRamp(1., .6, big) * gRamp(.28, .17, small); kind = K_NONE; gHave = gKnown(gP);
  if (gHave && (big < 1. || gNear > 0.)) {
    gLook(gP); ivec4 here = gFour; vec2 part = gPart; int soft = 0, a, b; float t, d;
    if (gNear > .3 && here != here.xxxx) { // grass creeps over a path's edge, earth frays; paving stays straight
      ivec4 k = gSoft(here); k.xy += k.zw; k.x += k.y; soft = k.x > 3 ? 2 : min(k.x, 1); if (k.x > 0) { vec4 n = gNoise4(gP.xyxy * vec4(2.7, 2.7, 9.1, 9.1)); gLook(gP + (soft == 2 ? .34 : .04) * (n.xy + .5 * n.zw)); if (soft == 2 && gSoft(gFour) != ivec4(1)) { gFour = here; gPart = part; } } // never so far that the road beyond shows up in the grass
    }
    gEdge(small, a, b, t, d); gFour = here; gPart = part; // the pond asks for them
    if (soft == 2 && a != b) // lawn, earth and gravel run into each other over 20 to 40 cm, in tufts and crumbs
      t = gRamp(.2, .8, .5 + .5 * d + dot(gNoise2(gP.xyxy * vec4(13, 13, 34, 34)), vec2(.8, .56)) * (a < b ? 1. : -1.) * gRamp(.06, .03, small) * (1. - d));
    kind = t < .5 ? b : a; // the detail is that of the kind that has more of the pixel: only the colours are mixed, as the detail of either averages to 1
    gDark = gToneAt(gP); gRough = mix(1., gGloss(kind), sharp); vec3 s = mix(uPalette[b], uPalette[a], t);
    if (big > .12 && sharp > 0.) { // a long pixel sees several
      vec2 D = (la > lb ? gDx : gDy) * .125; ivec4 k = ivec4(vec4(SQUARE(gP - 3. * D), SQUARE(gP - D), SQUARE(gP + D), SQUARE(gP + 3. * D)) * 255. + .5); s = .25 * (uPalette[k.x] + uPalette[k.y] + uPalette[k.z] + uPalette[k.w]);
    }
    c = mix(c, s * gDark, sharp);
  } else if (gNear > 0.) kind = gGuess(c);
  return c;
}
`
