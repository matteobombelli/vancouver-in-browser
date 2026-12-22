// The floor of a wood round the camera: sword fern in clumps, salal in thickets, logs and stumps lying about, all where the mask says "forest floor" (level 6).
// Invented, but always the same: everything comes from a hash of the world position. 10 m patches, each kept in thinning order like the grass.
import { range } from './material'
import { DoubleSide, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry, BufferAttribute, Mesh, MeshStandardMaterial, Vector3, type Scene, type Texture } from 'three'
import { day, share } from '../../core/day'
import { hash, maskAt, type Mask } from './field'
import { LEAF } from '../trees/species'

export const FLOOR = 10, REACH = 48
const NEAR = [14, 11, 48, 48], FALL = 1.7 // each kind thins out beyond this distance, by (NEAR / distance) ^ FALL
const FERN = 0, SALAL = 1, LOG = 2, STUMP = 3, CAPACITY = [1500, 2200, 120, 160]
interface Kind { data: Float32Array; count: number } // x, y, z, rank; turn, size, random, lean (logs: the slope they lie on)
export interface Floor { x: number; z: number; kinds: Kind[]; y: number }

const noise = (x: number, z: number, s: number) => { const i = Math.floor(x), j = Math.floor(z), f = (t: number) => t * t * (3 - 2 * t), u = f(x - i), v = f(z - j); return (hash(i, j, s) * (1 - u) + hash(i + 1, j, s) * u) * (1 - v) + (hash(i, j + 1, s) * (1 - u) + hash(i + 1, j + 1, s) * u) * v }
const SLOTS = [14, 18, 2, 3] // a side of a patch
/** null: nothing grows there; undefined: the ground is not loaded yet. */
export function plant(px: number, pz: number, masks: (Mask | null)[], groundAt: (x: number, z: number) => number | null): Floor | null | undefined {
  const x0 = px * FLOOR, z0 = pz * FLOOR, wood = (x: number, z: number) => { const m = maskAt(masks, x, z); return !!m && m[0] > 0 && (m[0] - 1) % m[1].levels === 5 }
  let any = false; for (let i = 1; i < FLOOR && !any; i += 2) for (let j = 1; j < FLOOR && !any; j += 2) any = wood(x0 + i, z0 + j)
  if (!any) return null
  const y = groundAt(x0 + FLOOR / 2, z0 + FLOOR / 2); if (y === null) return undefined
  const kinds = SLOTS.map((n, k) => {
    const rows: number[][] = [], step = FLOOR / n
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const gx = px * n + i, gz = pz * n + j, h = (s: number) => hash(gx, gz, s + k * 20 + 70), x = x0 + (i + h(0)) * step, z = z0 + (j + h(1)) * step, r = h(2)
      if (!wood(x, z)) continue
      const thicket = noise(x * .09, z * .09, 5), moist = noise(x * .06 + 9, z * .06, 6)
      if (k === FERN ? r > .14 + 1.2 * (moist - .3) || thicket > .72 : k === SALAL ? r > smoothstep(.5, .68, thicket) * .9 : k === LOG ? r > .3 : r > .1) continue
      const turn = h(3) * 6.2832, size = k === FERN ? .55 + .6 * h(4) ** 1.5 : k === SALAL ? .45 + .5 * h(4) : k === LOG ? 3 + 9 * h(4) ** 2 : .3 + .5 * h(4)
      let ground = groundAt(x, z), lean = 0; if (ground === null) continue
      if (k === LOG) { // both ends on the ground, and none of it on a way
        const dx = Math.cos(turn) * size / 2, dz = Math.sin(turn) * size / 2, a = groundAt(x - dx, z - dz), b = groundAt(x + dx, z + dz); if (a === null || b === null) continue
        if (![-1, -.5, .5, 1].every(t => wood(x + dx * t, z + dz * t))) continue
        lean = (b - a) / size; ground = (a + b) / 2
      }
      rows.push([x, ground, z, h(5), turn, size, h(6), lean])
    }
    rows.sort((a, b) => a[3] - b[3]); return { data: Float32Array.from(rows.flat()), count: rows.length }
  })
  return { x: x0, z: z0, kinds, y }
}
const smoothstep = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }

/** position: along the leaf or stick, across it, number of the leaf (wood: angle round it) */
function shape(kind: number) {
  const p: number[] = [], ix: number[] = []
  if (kind <= SALAL) { // leaves that arch over: three cross lines each
    for (let f = 0; f < (kind === FERN ? 14 : 8); f++) { const a = p.length / 3; for (let i = 0; i < 3; i++) p.push(i / 2, -1, f, i / 2, 1, f); for (let i = 0; i < 2; i++) ix.push(a + i * 2, a + i * 2 + 1, a + i * 2 + 2, a + i * 2 + 1, a + i * 2 + 3, a + i * 2 + 2) }
  } else {
    const S = 9, rings = kind === LOG ? 5 : 4
    for (let i = 0; i < rings; i++) for (let k = 0; k <= S; k++) p.push(i / (rings - 1), k / S, 0)
    for (let i = 0; i < rings - 1; i++) for (let k = 0; k < S; k++) { const a = i * (S + 1) + k; ix.push(a, a + 1, a + S + 1, a + 1, a + S + 2, a + S + 1) }
    for (const i of kind === LOG ? [0, rings - 1] : [rings - 1]) { const a = p.length / 3; p.push(i / (rings - 1), 0, 2); for (let k = 0; k <= S; k++) p.push(i / (rings - 1), k / S, 1); for (let k = 0; k < S; k++) ix.push(a, a + 1 + k, a + 2 + k) } // cut faces
  }
  const g = new InstancedBufferGeometry(); g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3)); g.setAttribute('normal', new BufferAttribute(new Float32Array(p.length), 3)); g.setIndex(ix); g.instanceCount = 0
  return g
}
const VERTEX = /* glsl */`
attribute vec4 aAt, aHow; uniform float uDayTime, uRange; varying vec3 vLeaf, vHue; varying float vDeep;
vec4 rnd(vec2 p, float s) { return fract(sin(vec4(dot(p, vec2(12.9898, 78.233)), dot(p, vec2(39.346, 11.135)), dot(p, vec2(73.156, 52.235)), dot(p, vec2(27.17, 94.61))) + s * 17.31) * 43758.5453); }
void floorVertex(out vec3 P, out vec3 N) {
  float d = distance(cameraPosition, aAt.xyz), keep = min(1., pow(NEAR / d, ${FALL})), s = clamp((keep - aAt.w) / (.3 * keep), 0., 1.) * (1. - smoothstep(${REACH - 12}., ${REACH}., d / uRange)), size = aHow.y;
#if KIND < 2
  float f = position.z, t = position.x, wider = min(inversesqrt(keep), 1.8); vec4 q = rnd(aAt.xz, f), r = rnd(aAt.xz, f + 31.);
  float a = aHow.x + f * 2.39996 + q.x * .7; vec3 out_ = vec3(cos(a), 0., sin(a)), side = vec3(-out_.z, 0., out_.x);
#if KIND == 0
  // sword fern: fronds rise and arch over, the young ones upright in the middle
  float up = mix(1.25, .45, f / 14.) + .2 * q.y, L = size * (.75 + .4 * q.z), half_ = .085 * wider * (.6 + .5 * size); vec3 way = normalize(vec3(out_.x, up, out_.z));
  P = way * L * t; P.y -= L * (.5 + .25 * q.w) * t * t; N = normalize(vec3(0., 1., 0.) - out_ * (.2 - t * .8));
  vLeaf = vec3((q.w > .5 ? 0. : .25) + (position.y * .5 + .5) * .25, 1. - t * .97, ${LEAF.indexOf('floor')}.);
  vHue = mix(vec3(.050, .098, .020), vec3(.105, .165, .034), r.x) * mix(1., .8, aHow.z); if (r.y > .95) vHue = vec3(.13, .075, .025); vDeep = mix(.45, 1., t);
#else
  // salal: stiff leathery sprays, all heights
  float L = size * (.5 + .5 * q.z), half_ = .16 * wider * (.6 + .6 * size); vec3 way = normalize(vec3(out_.x, .25 + 1.3 * q.y, out_.z));
  P = vec3(out_.x, 0., out_.z) * .12 * q.w + way * L * t + vec3(0., (.04 + .3 * r.z) * size, 0.); N = normalize(vec3(0., 1., 0.) + out_ * .5 + (r.xyz - .5) * .5);
  vLeaf = vec3((q.w > .5 ? .5 : .75) + (position.y * .5 + .5) * .25, 1. - t * .97, ${LEAF.indexOf('floor')}.);
  vHue = mix(vec3(.030, .068, .017), vec3(.072, .125, .028), r.x); vDeep = mix(.3, 1., clamp(P.y / size * 1.4, 0., 1.));
#endif
  P += side * position.y * half_; P *= s; P.xz += vec2(1., .6) * sin(uDayTime * 1.9 + aHow.x * 5. + aAt.x) * .008 * t; P += aAt.xyz;
#else
  float a = position.y * 6.2832, cap = position.z; vec4 q = rnd(aAt.xz, 3.);
#if KIND == 2
  float R = (.12 + .3 * q.x * size / 10.) * mix(1.15, .7, position.x) * (1. + .1 * sin(a * 3. + q.y * 6.)) * (cap > 1.5 ? 0. : 1.); vec3 along = normalize(vec3(cos(aHow.x), aHow.w, sin(aHow.x))), side = normalize(vec3(-along.z, 0., along.x)), up = cross(side, along);
  N = side * cos(a) + up * sin(a); P = aAt.xyz + along * (position.x - .5) * size * s + N * R * s + vec3(0., R * .55, 0.); vLeaf = vec3(a * .3, position.x * size, 0.); if (cap > .5) N = along * (position.x > .5 ? 1. : -1.);
  vDeep = .5 + .5 * N.y;
#else
  float H = size * (1. + q.x), R = size * .75 * mix(1.7, .8, pow(position.x, .4)) * (1. + .13 * sin(a * 4. + q.y * 6.)) * (cap > 1.5 ? 0. : 1.); N = vec3(cos(a), .1, sin(a)); P = aAt.xyz + vec3(cos(a) * R, position.x * H * (1. + .25 * sin(a * 2. + q.z * 6.) * float(cap < 1.5)) - .15, sin(a) * R) * s;
  vLeaf = vec3(a * .4, position.x * H, 0.); if (cap > .5) N = vec3(0., 1., 0.); vDeep = position.x;
#endif
  vHue = cap > .5 ? vec3(.16, .10, .055) : mix(vec3(.075, .055, .04), vec3(.035, .06, .014), .35 + .65 * smoothstep(.1, .8, N.y)); // moss on top
#endif
  if (s <= 0.) P = vec3(0.);
}
`
const MATT = /* glsl */`
#include <lights_physical_pars_fragment>
void floorSun(const in IncidentLight l, const in vec3 p, const in vec3 n, const in vec3 v, const in vec3 cn, const in PhysicalMaterial m, inout ReflectedLight r) {
  r.directDiffuse += (saturate(dot(n, l.direction)) + LEAFY * vec3(1.1, 1.2, .35) * .5 * pow(saturate(-dot(v, l.direction)), 4.)) * l.color * m.diffuseContribution * RECIPROCAL_PI;
}
#undef RE_Direct
#define RE_Direct floorSun
#undef RE_IndirectSpecular
`
export function floor(scene: Scene, leaf: Texture) {
  const draws = [FERN, SALAL, LOG, STUMP].map(kind => {
    const g = shape(kind), at = new InstancedBufferAttribute(new Float32Array(CAPACITY[kind] * 4), 4).setUsage(DynamicDrawUsage), how = new InstancedBufferAttribute(new Float32Array(CAPACITY[kind] * 4), 4).setUsage(DynamicDrawUsage), leafy = kind <= SALAL
    g.setAttribute('aAt', at); g.setAttribute('aHow', how)
    const m = new MeshStandardMaterial({ roughness: 1, side: DoubleSide }); m.alphaToCoverage = leafy; m.defines = { ...m.defines, KIND: kind, NEAR: NEAR[kind].toFixed(1), LEAFY: leafy ? '1.' : '0.' }
    m.onBeforeCompile = s => {
      s.uniforms.uDayTime = day.u.uDayTime; s.uniforms.uRange = range; s.uniforms.uLeaf = { value: leaf }
      s.vertexShader = VERTEX + s.vertexShader.replace('void main() {', 'void main() {\n vec3 floorP, floorN; floorVertex(floorP, floorN);').replace('#include <beginnormal_vertex>', 'vec3 objectNormal = floorN;').replace('#include <begin_vertex>', 'vec3 transformed = floorP;')
      s.fragmentShader = 'varying vec3 vLeaf, vHue; varying float vDeep; uniform mediump sampler2DArray uLeaf;\n' + s.fragmentShader.replace('#include <lights_physical_pars_fragment>', MATT)
        .replace('#include <normal_fragment_begin>', 'vec3 normal = normalize(vNormal), nonPerturbedNormal = normal;')
        .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.indirectDiffuse *= mix(.35, 1., vDeep);')
        .replace('#include <color_fragment>', leafy ? `vec4 t = texture(uLeaf, vLeaf); vec2 fx = dFdx(vLeaf.xy) * 512., fy = dFdy(vLeaf.xy) * 512.; float lod = max(.5 * log2(max(dot(fx, fx), dot(fy, fy))), 0.);
 float edge = clamp((t.a * (1. + lod * .2) - .5) / max(fwidth(t.a), .02) + .5, 0., 1.); if (edge < .05) discard; diffuseColor = vec4(vHue * t.rgb * 2. * mix(.5, 1.05, vDeep), edge);`
          : 'vec3 t; surf(SURF_BARK_CEDAR, vLeaf.xy, t); diffuseColor.rgb = vHue * t * mix(.6, 1.05, vDeep);')
    }
    m.customProgramCacheKey = () => 'forest floor ' + kind
    const mesh = new Mesh(g, share(m)); mesh.name = 'grass'; mesh.frustumCulled = false; mesh.receiveShadow = true; mesh.visible = false; scene.add(mesh)
    let n = 0
    return {
      clear() { n = 0 },
      add(k: Kind, keep: number) { for (let i = 0; i < k.count && k.data[i * 8 + 3] < keep && n < CAPACITY[kind]; i++, n++) { at.array.set(k.data.subarray(i * 8, i * 8 + 4), n * 4); how.array.set(k.data.subarray(i * 8 + 4, i * 8 + 8), n * 4) } },
      send() { g.instanceCount = n; mesh.visible = n > 0; if (n) for (const a of [at, how]) { a.clearUpdateRanges(); a.addUpdateRange(0, n * 4); a.needsUpdate = true } },
    }
  })
  const patches = new Map<string, Floor | null>()
  return {
    forget() { patches.clear() },
    hide() { for (const d of draws) { d.clear(); d.send() } },
    /** Fills the buffers for this view; true while some patches still have to be made (at most two a frame). */
    fill(p: Vector3, masks: (Mask | null)[], groundAt: (x: number, z: number) => number | null, visible: (x: number, y: number, z: number, r: number) => boolean) {
      for (const d of draws) d.clear()
      const cx = Math.floor(p.x / FLOOR), cz = Math.floor(p.z / FLOOR), R = Math.ceil(REACH / FLOOR), list: [number, number, number][] = []; let budget = 2, more = false
      for (let j = -R; j <= R; j++) for (let i = -R; i <= R; i++) { const x = (cx + i) * FLOOR, z = (cz + j) * FLOOR, d = Math.hypot(Math.max(x - p.x, p.x - x - FLOOR, 0), Math.max(z - p.z, p.z - z - FLOOR, 0)); if (d < REACH * range.value) list.push([d, cx + i, cz + j]) }
      for (const [flat, px, pz] of list.sort((a, b) => a[0] - b[0])) {
        const key = px + ',' + pz; let f = patches.get(key)
        if (f === undefined) { if (budget <= 0) { more = true; continue } f = plant(px, pz, masks, groundAt); if (f === undefined) { more = true; continue } if (f) budget--; if (f || !masks.includes(null)) patches.set(key, f) }
        if (!f || !visible(f.x + FLOOR / 2, f.y, f.z + FLOOR / 2, 9)) continue
        const d = Math.max(Math.hypot(flat, Math.max(Math.abs(p.y - f.y) - 3, 0)), .1); f.kinds.forEach((k, i) => draws[i].add(k, (NEAR[i] / d) ** FALL))
      }
      for (const d of draws) d.send()
      if (patches.size > 400) for (const key of patches.keys()) { const [a, b] = key.split(',').map(Number); if (Math.hypot(a - cx, b - cz) > 2 * R) patches.delete(key) }
      return more
    },
  }
}
