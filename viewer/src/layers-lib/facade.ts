// Windows and wall materials in the shader. Every pattern is box-filtered over the pixel footprint and fades to
// its mean colour before its period gets under ~2 px, so nothing shimmers far away.
import { BufferAttribute, MeshStandardMaterial, type BufferGeometry } from 'three'

/** Per wall face: where it starts along u, its width (0 = too small for windows), its top, and a style 1..7. */
export function prepareFacade(g: BufferGeometry) {
  const uv = g.getAttribute('uv'), f = g.getAttribute('_facade'), col = g.getAttribute('color'), ix = g.getIndex()!, n = uv.count
  const parent = Int32Array.from({ length: n }, (_, i) => i)
  const find = (i: number) => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i }
  for (let t = 0; t < ix.count; t += 3) { const a = find(ix.getX(t)); parent[find(ix.getX(t + 1))] = a; parent[find(ix.getX(t + 2))] = a }
  // building height, to guess a style while the data has none (seed + colour identifies a building)
  const key = (i: number) => f.getZ(i) * 16777216 + Math.round(col.getX(i) * 255) * 65536 + Math.round(col.getY(i) * 255) * 256 + Math.round(col.getZ(i) * 255)
  const height = new Map<number, number>(), box = new Map<number, number[]>()
  for (let i = 0; i < n; i++) {
    if (!f.getX(i)) continue
    const u = uv.getX(i), v = uv.getY(i), r = find(i), k = key(i), b = box.get(r)
    if (!b) box.set(r, [u, u, v, v]); else { b[0] = Math.min(b[0], u); b[1] = Math.max(b[1], u); b[2] = Math.min(b[2], v); b[3] = Math.max(b[3], v) }
    height.set(k, Math.max(height.get(k) ?? 0, v))
  }
  const out = new Float32Array(n * 4)
  for (let i = 0; i < n; i++) {
    const b = box.get(find(i))
    if (!b) continue
    const w = b[1] - b[0], tall = b[3] - Math.max(b[2], 0)
    out.set([b[0], w < 1.8 || tall < 2.5 ? 0 : w, b[3], f.getY(i) || fallback(f.getZ(i), height.get(key(i))!)], i * 4)
  }
  g.setAttribute('aFace', new BufferAttribute(out, 4))
}

function fallback(seed: number, h: number) {
  const r = (seed * 0.6180339887) % 1
  const pick = (t: [number, number][]) => t.find(([p]) => r < p)![1]
  if (h > 35) return pick([[.55, 2], [.77, 1], [1, 3]])
  if (h > 13) return pick([[.4, 2], [.68, 3], [.92, 4], [1, 1]])
  return pick([[.58, 5], [.78, 4], [.9, 6], [.97, 3], [1, 7]])
}

const PARS = /* glsl */`
flat varying vec4 vFace;
flat varying vec3 vKind; // is-wall, seed, floor height (0 = unknown)
float hash(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
// fraction of the pixel [x-w/2, x+w/2] inside [a, b]
float band(float x, float w, float a, float b) { return clamp((min(x + .5 * w, b) - max(x - .5 * w, a)) / w, 0., 1.); }
// same for [a, b] repeating every P, going to the mean (b-a)/P before P reaches 2 px
float pulseSum(float x, float P, float a, float b) { float k = floor(x / P); return k * (b - a) + clamp(x - k * P - a, 0., b - a); }
float pulse(float x, float w, float P, float a, float b) {
  float c = (pulseSum(x + .5 * w, P, a, b) - pulseSum(x - .5 * w, P, a, b)) / w;
  return mix(c, (b - a) / P, smoothstep(.18, .42, w / P));
}
float noise(vec2 p) {
  vec2 i = floor(p), t = fract(p); t = t * t * (3. - 2. * t);
  return mix(mix(hash(vec3(i, 1.)), hash(vec3(i + vec2(1, 0), 1.)), t.x), mix(hash(vec3(i + vec2(0, 1), 1.)), hash(vec3(i + 1., 1.)), t.x), t.y);
}
`

const MAIN = /* glsl */`
vec3 base = pow(vColor.rgb, vec3(2.2)); // sRGB bytes
float glassCov = 0., rough = .88;
vec2 fw = max(fwidth(vUv) * 1.2, vec2(.004));
if (vKind.x < .5) {
  float m = max(fw.x, fw.y);
  float g = (noise(vUv * 1.6) - .5) * .35 * (1. - smoothstep(.15, .35, m)) + (noise(vUv * .17) - .5) * .3 * (1. - smoothstep(1.5, 3., m));
  diffuseColor.rgb = base * (1. + g);
} else {
  int style = int(vFace.w + .5);
  float seed = vKind.y, r1 = hash(vec3(seed, 3., 7.)), r2 = hash(vec3(seed, 11., 5.));
  float x = vUv.x - vFace.x, v = vUv.y, width = vFace.y, top = vFace.z;
  vec3 wall = base, frame = vec3(.09), glass = vec3(.045, .07, .085), sill = base;
  float bay = 2.6, fh = 3.8, ground = 4.6; vec4 win = vec4(.23, .77, .9, 2.9); // x0, x1 (share of bay), y0, y1 (m)
  // base = the building's real colour: the wall's, or the glass tint for styles 1 and 2
  if (style == 1) { // glass curtain wall
    bay = 1.5; win = vec4(.03, .97, 1., 3.72);
    glass = base * (.7 + .15 * r2);
    wall = glass * 1.35 + .015; frame = vec3(.22, .25, .27);
  } else if (style == 2) { // residential glass tower
    bay = 3.2; fh = 3.; win = vec4(.025, .975, .32, 3.);
    wall = mix(vec3(.5, .48, .44), vec3(.6, .6, .58), r1); // pale slab edges
    glass = base * .8;
  } else if (style == 4) { // brick or stone
    bay = 2.1; fh = 3.4; win = vec4(.27, .73, .8, 2.6);
    sill = vec3(.55, .5, .42); frame = vec3(.5, .48, .42);
  } else if (style == 5) { // wood frame house / walk-up
    bay = 3.4; fh = 2.9; ground = 0.; win = vec4(.33, .67, 1., 2.25);
    frame = vec3(.55); sill = vec3(.6);
  } else if (style == 6) { // industrial
    bay = 7.; fh = 5.; ground = 0.; win = vec4(.36, .64, 3.3, 4.1);
  }
  if (vKind.z > 0.) { float f = clamp(vKind.z, 2.2, 8.); win.zw *= f / fh; fh = f; }
  vec3 col = wall;
  if (style != 7 && width > 0.) {
    float n = max(1., floor(width / bay + .5)), B = width / n;
    float wx = fw.x, wy = fw.y;
    float vu = v - ground, upper = band(v, wy, ground, top - (style <= 2 ? .25 : .7));
    float inside = band(x, wx, 0., width);
    float cx = pulse(x, wx, B, win.x * B, win.y * B) * inside, cy = pulse(vu, wy, fh, win.z, min(win.w, fh));
    float cov = cx * cy * upper;
    // per-window variation, gone once a window is only a few pixels
    float k = 1. - smoothstep(.15, .35, max(wx / B, wy / fh));
    float colId = floor(x / B), rowId = floor(vu / fh);
    float h = hash(vec3(colId, rowId, seed)), h2 = hash(vec3(rowId, colId + 17., seed));
    float fy = (vu - rowId * fh - win.z) / (min(win.w, fh) - win.z);
    float blind = step(h2, .25) * smoothstep(-.5, .5, (fy - 1. + .2 + h * .7) * (min(win.w, fh) - win.z) / wy);
    blind = mix(.115, blind, k) * (style == 1 ? .15 : .7);
    vec3 pane = glass * mix(1., .72 + .56 * h, k);
    if (style == 1) col = mix(frame, mix(wall, pane, cy), mix(1., cx, upper));
    if (style == 2) {
      // some columns are balconies: deeper shade with a glass rail
      float bal = mix(.4, step(hash(vec3(colId, 29., seed)), .4), 1. - smoothstep(.15, .35, wx / B));
      float rail = pulse(vu, wy, fh, .32, 1.35);
      pane = mix(pane, mix(glass * .3, glass * 1.5 + .06, min(rail / max(cy, .001), 1.)), bal);
      col = mix(wall, mix(frame, mix(pane, vec3(.45, .46, .44), blind), cx), cy * upper);
    } else {
      pane = mix(pane, vec3(.42, .4, .36), blind);
      col = mix(col, pane, cov);
      // frame cross and sill / lintel
      float mull = pulse(x, wx, B, .485 * B, .515 * B) * cy * upper;
      if (style != 1) col = mix(col, frame, mull * step(float(style), 5.5));
      if (style == 4 || style == 5) col = mix(col, sill, cx * upper * (pulse(vu, wy, fh, win.w, win.w + .22) + pulse(vu, wy, fh, win.z - .14, win.z)));
    }
    glassCov = cov * (1. - blind);
    col *= 1. + (hash(vec3(rowId, seed, 53.)) - .5) * .12 * upper * (1. - smoothstep(.15, .35, wy / fh)); // floor to floor
    if (ground > 0.) { // shopfronts and lobby
      float gn = max(1., floor(width / 4.2 + .5)), GB = width / gn;
      float gc = pulse(x, wx, GB, .07 * GB, .93 * GB) * inside * band(v, wy, .35, min(3.5, top - .7));
      col = mix(col, vec3(.03, .045, .055) * mix(1., .5 + hash(vec3(floor(x / GB), 41., seed)), 1. - smoothstep(.15, .35, wx / GB)), gc);
      glassCov = mix(glassCov, 1., gc);
    }
  }
  // coping along the top of the wall
  float cop = band(v, fw.y, top - .3, top + 1.);
  col = mix(col, style == 1 ? frame * 1.6 : wall * 1.25 + .03, cop); glassCov *= 1. - cop;
  diffuseColor.rgb = col;
  rough = mix(.88, .14, glassCov);
}
`

// no environment map: add the sky that the glass would mirror
const SKY = /* glsl */`
if (glassCov > 0.) {
  vec3 V = normalize(vViewPosition);
  float up = (vec4(reflect(-V, normal), 0.) * viewMatrix).y;
  vec3 sky = up > 0. ? mix(vec3(.4, .5, .6), vec3(.17, .3, .53), min(up * 1.6, 1.)) : mix(vec3(.4, .5, .6), vec3(.08, .09, .08), min(-up * 4., 1.));
  totalEmissiveRadiance += sky * glassCov * (.09 + .7 * pow(1. - clamp(dot(normal, V), 0., 1.), 5.));
}
`

export function facadeMaterial() {
  const mat = new MeshStandardMaterial({ vertexColors: true })
  mat.defines = { ...mat.defines, USE_UV: '' }
  mat.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 _facade, aFace;\nflat varying vec4 vFace;\nflat varying vec3 vKind;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvFace = aFace; vKind = vec3(_facade.xz, _facade.w * .025);')
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\n' + PARS)
      .replace('#include <color_fragment>', MAIN)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rough;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' + SKY)
  }
  return mat
}
