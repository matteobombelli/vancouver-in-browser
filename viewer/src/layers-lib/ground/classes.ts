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
/** Goes after GROUND. gGround(picture colour) -> the ground's colour here, sharp and with its material's detail close up; the picture alone from where a pixel covers a metre of it. */
export const CLASSES = /* glsl */`
uniform sampler2D uClass, uWeather; uniform vec2 uLeaf[4];
bool gKnown(vec2 p) { vec2 l = floor(p / ${LEAF.toFixed(1)}), h = mod(l, 2.); return uLeaf[int(h.x + 2. * h.y)] == l; }
int gAt(vec2 p) { return int(texelFetch(uClass, ivec2(mod(floor(p * 4.), ${(2 * PX).toFixed(1)})), 0).r * 255. + .5); }
/** how much lighter or darker than its material the ground is here */
float gTone(vec2 p) { return gDark = gKnown(p) ? pow(1. + (textureLod(uWeather, p / ${(2 * LEAF).toFixed(1)}, 0.).r * 255. - 128.) / 400., 2.2) : 1.; }
const int gNatural[${KINDS.length}] = int[${KINDS.length}](${KINDS.map(([k]) => +NATURAL.includes(k)).join(', ')});
int gSoft(int k) { return k < ${KINDS.length} ? gNatural[k] : 0; }
/** the two kinds that meet nearest p, and the share t (.5 to 1) of the first: edges run smoothly between the picture's squares. d: 0 on the edge, 1 a quarter metre off it */
void gEdge(vec2 p, float px, out int a, out int b, out float t, out float d) {
  vec2 q = p * 4. - .5, f = fract(q); p = (floor(q) + .5) * .25; ivec4 c = ivec4(gAt(p), gAt(p + vec2(.25, 0)), gAt(p + vec2(0, .25)), gAt(p + .25)); a = b = c.x; t = d = 1.;
  if (c == c.xxxx) return;
  vec4 w = vec4((1. - f.x) * (1. - f.y), f.x * (1. - f.y), (1. - f.x) * f.y, f.x * f.y), s = vec4(dot(w, vec4(equal(c, c.xxxx))), dot(w, vec4(equal(c, c.yyyy))), dot(w, vec4(equal(c, c.zzzz))), dot(w, vec4(equal(c, c.wwww))));
  float m = max(max(s.x, s.y), max(s.z, s.w)); a = s.x == m ? c.x : s.y == m ? c.y : s.z == m ? c.z : c.w; s *= vec4(notEqual(c, ivec4(a))); float n = max(max(s.x, s.y), max(s.z, s.w)); b = s.x == n ? c.x : s.y == n ? c.y : s.z == n ? c.z : c.w;
  d = m - n; t = clamp(.5 + d / (8. * max(px, .004)), .5, 1.);
}
/** what a colour gives away, where the kind is not known (yet) */
int gGuess(vec3 c) {
  vec3 p = pow(c, vec3(1. / 2.2)) * 255.; float green = (2. * p.g - p.r - p.b) / (p.r + p.g + p.b + 1.);
  return p.b > p.r + 4. && p.g < 100. ? K_SEA : p.r - p.b > 100. ? K_YELLOW : p.g > 195. ? K_WHITE : green > .05 ? p.g < 102. ? K_WOOD : K_GRASS : p.r - p.b > .14 * p.r ? K_DIRT : p.g > 138. ? K_SIDEWALK : K_ASPHALT;
}
vec3 gGround(vec3 c) {
  float la = length(gDx), lb = length(gDy), big = max(la, lb), small = min(la, lb), sharp = (1. - smoothstep(.5, 1.1, big)) * (1. - smoothstep(.15, .3, small));
  if (!gKnown(gP)) return gNear > 0. ? c * mix(vec3(1), gMaterial(gGuess(c)), gNear) : c;
  if (sharp <= 0. && gNear <= 0.) return c;
  int a, b; float t, d; gEdge(gP, small, a, b, t, d); float tone = gTone(gP); gRough = mix(1., gGloss(a), sharp);
  if (gNear > .3 && a != b) { // grass creeps over a path's edge, earth frays; paving stays straight
    int soft = gSoft(a) + gSoft(b), a2, b2; float far = soft == 2 ? .34 : soft == 1 ? .04 : 0., t2, d2;
    if (soft > 0) {
      gEdge(gP + far * vec2(gNoise(gP * 2.7) + .5 * gNoise(gP * 9.1), gNoise(gP * 2.7 + 31.) + .5 * gNoise(gP * 9.1 + 17.)), small, a2, b2, t2, d2);
      if (soft == 1 || gSoft(a2) + gSoft(b2) == 2) { a = a2; b = b2; t = t2; d = d2; } // never so far that the road beyond shows up in the grass
    }
    if (soft == 2 && a != b) { // lawn, earth and gravel run into each other over 20 to 40 cm, in tufts and crumbs
      float n = (gNoise(gP * 13.) + .7 * gNoise(gP * 34.)) * (a < b ? 1. : -1.) * (1. - smoothstep(.02, .07, small)); t = smoothstep(.1, .9, .5 + .5 * d + .8 * n * (1. - d));
    }
  }
  if (sharp > 0.) {
    vec3 s = mix(gPalette[b], gPalette[a], t);
    if (big > .12) { vec2 d = (la > lb ? gDx : gDy) * .25; s = (gPalette[gAt(gP - 1.5 * d)] + gPalette[gAt(gP - .5 * d)] + gPalette[gAt(gP + .5 * d)] + gPalette[gAt(gP + 1.5 * d)]) * .25; } // a long pixel sees several
    c = mix(c, s * tone, sharp);
  }
  if (gNear > 0.) {
    vec3 k = gMaterial(a);
    if (t < .97) { vec2 s = gSlope; float r = gRough, y = gSky; vec3 o = gMaterial(b); k = mix(o, k, t); gSlope = mix(gSlope, s, t); gRough = mix(gRough, r, t); gSky = mix(gSky, y, t); }
    c *= mix(vec3(1), k, gNear);
  }
  return c;
}
`
