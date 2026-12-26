import { CompressedArrayTexture, DataArrayTexture, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, type Texture, type WebGLRenderer } from 'three'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
/** Close-up materials: real pictures (CC0, baked by pipeline/materials/bake.py into tiles/materials), fetched behind the cover (core/cover.ts).
 *  If they cannot be had, everything stays plain. Brightness averages 1, so nothing changes far away.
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
 *  Each line: metres one tile covers, steepest slope stored, what it is nearest to (no longer used), what it is for. The table is written by bake.py: change it there. */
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
  floor_tile:      [1.9, 0.246, 'paver', "indoor: 475 mm floor tiles laid across"],
  plaster:         [2.0, 0.136, 'stucco', "indoor: painted wall"],
  carpet:          [0.8, 1.200, 'grass', "indoor: carpet"],
  ceiling:         [3.66, 0.226, 'stucco', "indoor: 610 mm ceiling tiles"],
  bark_fir:        [1.8, 0.744, 'wood', "Douglas fir and pine, up = +v"],
  bark_cedar:      [1.2, 0.731, 'wood', "red cedar and other stringy bark"],
  bark_smooth:     [1.6, 0.900, 'wood', "maple, cherry and other street trees"],
  rock_mossy:      [3.0, 1.054, 'stone', "rock under moss and lichen: forest, shaded cliffs"],
  wear:            [8.0, 1.000, 'concrete', "not a material: read it with wear() and runs()"],
} as const
// </table>
const kinds = Object.entries(SURFACES), SLICES = kinds.length * 2, GROUP = 8
/** Until the pictures are in, and if they cannot be had: even brightness, no slope, medium dirt, no cracks. */
const blank = new DataArrayTexture(new Uint8Array(4 * SLICES).map((_, i) => { const k = i >> 2, c = i % 4; return c < 3 ? 128 : k === SLICES - 1 ? 0 : k % 2 || k === SLICES - 2 ? 128 : 230 }), 1, 1, SLICES); blank.needsUpdate = true
export const surfaceUniforms = { uSurfPic: { value: blank as Texture }, uSurfInfo: { value: new Float32Array(kinds.flatMap(([, [size, top]]) => [1 / size, top * 2].map(v => +v.toFixed(4)))) } } // a uniform: a constant array is written out again for every pixel by Direct3D
export const SURF = /* glsl */`
uniform sampler2DArray uSurfPic; // slice 2k = tint / 2 and roughness, 2k + 1 = slope along x (rgb) and y (alpha).
${kinds.map(([k], i) => `#define SURF_${k.toUpperCase()} ${i}`).join('\n')}
uniform vec2 uSurfInfo[${kinds.length}]; // 1 / size, steepest slope x 2
vec4 surfSeen(vec4 c, vec4 s, float top, out vec3 tint) { tint = c.rgb * 2.; return vec4(dot(tint, vec3(.2126, .7152, .0722)), (vec2(s.g, s.a) - .5) * top, c.a); }
vec4 surf(int k, vec2 m, out vec3 tint) {
  vec2 i = uSurfInfo[k]; float s = float(2 * k); m *= i.x;
  return surfSeen(texture(uSurfPic, vec3(m, s)), texture(uSurfPic, vec3(m, s + 1.)), i.y, tint);
}
vec4 surf(int k, vec2 m) { vec3 tint; return surf(k, m, tint); }
vec3 surfTint(int k, vec2 m) { return texture(uSurfPic, vec3(m * uSurfInfo[k].x, float(2 * k))).rgb * 2.; }
vec4 surfGrad(int k, vec2 m, vec2 dx, vec2 dy, out vec3 tint) {
  vec2 i = uSurfInfo[k]; float s = float(2 * k); m *= i.x; dx *= i.x; dy *= i.x;
  return surfSeen(textureGrad(uSurfPic, vec3(m, s), dx, dy), textureGrad(uSurfPic, vec3(m, s + 1.), dx, dy), i.y, tint);
}
float surfTurned(vec2 m) { return smoothstep(-.16, .16, sin(m.x * .71 + 1.3 * sin(m.y * .53)) + sin(m.y * .83 + 1.7 * sin(m.x * .37 + 2.))); }
/** t: share of the turned copy; most pixels need only one of the two */
vec4 surfFree(int k, vec2 m, vec2 dx, vec2 dy, float t, out vec3 tint) {
  const mat2 R = mat2(.6, .8, -.8, .6); vec4 v = vec4(0), w; vec3 c; tint = vec3(0);
  if (t < 1.) { v = surfGrad(k, m, dx, dy, c) * (1. - t); tint = c * (1. - t); }
  if (t > 0.) { w = surfGrad(k, R * m + vec2(17.3, 5.1), R * dx, R * dy, c); w.yz = w.yz * R; v += w * t; tint += c * t; }
  return v;
}
vec4 surfFree(int k, vec2 m, vec2 dx, vec2 dy, out vec3 tint) { return surfFree(k, m, dx, dy, surfTurned(m), tint); }
vec2 wear(vec2 m, vec2 dx, vec2 dy) { return textureGrad(uSurfPic, vec3(m * .125, float(2 * SURF_WEAR)), dx * .125, dy * .125).ga; }
vec2 runs(vec2 m, vec2 dx, vec2 dy) { return textureGrad(uSurfPic, vec3(m * .125, float(2 * SURF_WEAR + 1)), dx * .125, dy * .125).ga; }
vec2 wear(vec2 m) { return texture(uSurfPic, vec3(m * .125, float(2 * SURF_WEAR))).ga; }
vec2 runs(vec2 m) { return texture(uSurfPic, vec3(m * .125, float(2 * SURF_WEAR + 1))).ga; }
`
let ready = false
/** true once the pictures are in (or could not be had) */
export const surfacesReady = () => ready
/** Called once by main.ts. While the cover stands (core/cover.ts) nobody sees a plain wall, so the pictures are simply waited for. */
export async function buildSurfaces(renderer: WebGLRenderer, seen: Promise<unknown>, turn: (work: () => void) => Promise<void>) {
  try { await seen; await fetchPictures(renderer, turn) } catch (e) { console.error('materials failed', e) }
  ready = true
}
async function fetchPictures(renderer: WebGLRenderer, turn: (work: () => void) => Promise<void>) {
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
    await turn(() => { for (let k = i; k < Math.min(i + 4, SLICES); k++) tex.addLayerUpdate(k); tex.needsUpdate = true; renderer.initTexture(tex) }); await new Promise(requestAnimationFrame)
  }
  tex.mipmaps = []; surfaceUniforms.uSurfPic.value = tex
}
