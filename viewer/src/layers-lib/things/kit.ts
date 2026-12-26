import { type BufferGeometry, type Camera, Color, DynamicDrawUsage, Frustum, InstancedBufferAttribute, InstancedMesh, Matrix4, MeshStandardMaterial, type PerspectiveCamera, Quaternion, Vector3 } from 'three'
import type { Ctx } from '../../core/types'
import { bundle, shadowOnly } from '../../core/bundle'
import { day, share } from '../../core/day'
import { hidden, news, sees, watch } from '../../core/hidden'
import { quality } from '../../core/quality'
import { build, GLOW, LENS, type Part, TINT, WATER } from './shape'
/** Many copies of small things, each drawn from the lightest shape that looks the same (shape.ts), only where the camera looks and nothing hides them. */
export interface Model { parts: Part[]; /** gone beyond so many metres */ range: number; /** the rounded shape up to here */ close?: number; /** throws no shadow */ flat?: boolean }
interface Bag { count: number; m: Float32Array; c: Float32Array }
interface Block { key: string; box: number[]; bags: Map<string, Bag>; d: number }
const CELL = 125, CLOSE = 26, FAR = 90, CAST = 70, WHITE = [1, 1, 1]

/** One program for everything. Strips (`rod` = axis, signed half width) turn to the eye; lenses are lit by the clock: colour of the copy = offset in s, which axis, how many axes. */
const VERTEX = /* glsl */`
attribute vec4 rod, skin, look; uniform float uDayTime, uReach; varying vec4 vSkin; varying vec2 vUvm; varying vec3 vShine; flat varying vec3 vLook; varying float vNear;
vec3 lensLight(int id, vec3 phase) {
  float slot = 60. / phase.z, k = id >= 8 ? mod(phase.y + 1., phase.z) : phase.y, t = mod(uDayTime + phase.x - k * slot, 60.); id = id % 8;
  if (id < 3) { int on = t < slot - 5. ? 2 : t < slot - 2. ? 1 : 0; return id != on ? vec3(0) : id == 0 ? vec3(3.6, .12, .05) : id == 1 ? vec3(3.4, 1.5, .02) : vec3(.05, 3., 1.3); }
  bool walk = t < slot - 12.; // walk with the traffic alongside; then the hand flashes, then stays
  if (id == 4) return walk ? vec3(2.6, 2.7, 2.8) : vec3(0);
  return !walk && (t > slot - 2. || fract(t) < .5) ? vec3(3.2, .9, .03) : vec3(0);
}`
const START = /* glsl */`
int mode = int(look.y + .5); vSkin = skin; vUvm = uv; vLook = vec3(look.x - 1., look.z / 100., look.w / 50.); vShine = vec3(0);
vec3 objectNormal = normal, moved = position; float dist = distance(cameraPosition, instanceMatrix[3].xyz); vNear = 1. - smoothstep(18., ${CLOSE}., dist);
if (mode == ${TINT}) vSkin.rgb = instanceColor;
else if (mode == ${GLOW}) { vShine = skin.rgb * vLook.y * (.1 + uDayNight); vLook.y = 0.; }
else if (mode == ${WATER}) vLook.x = -3.;
else if (mode >= ${LENS}) { vShine = lensLight(mode - ${LENS}, instanceColor); vLook.y = 0.; }
if (dot(rod.xyz, rod.xyz) > .1) {
  mat3 M = mat3(instanceMatrix); vec3 axis = M * rod.xyz, eye = cameraPosition - (instanceMatrix * vec4(position, 1.)).xyz, side = normalize(cross(axis, eye)), front = normalize(cross(side, axis));
  moved += inverse(M) * side * rod.w; objectNormal = transpose(M) * normalize(front + side * sign(rod.w) * .9);
}`
const FRAGMENT = /* glsl */`
varying vec4 vSkin; varying vec2 vUvm; varying vec3 vShine; flat varying vec3 vLook; varying float vNear; float thingRough; vec2 thingSlope;
void thing(inout vec3 c) {
  vec2 m = vUvm / max(vLook.z, .02), dx = dFdx(m), dy = dFdy(m); thingRough = vSkin.a; thingSlope = vec2(0); c = vSkin.rgb;
  if (vLook.x < -2.) { // water in a basin: small waves that cross
    vec2 p = vDay.xz; float t = uDayTime; for (int i = 0; i < 5; i++) { float a = float(i) * 2.4 + .7, k = 7. + 5. * float(i); vec2 d = vec2(cos(a), sin(a)); thingSlope += d * cos(dot(p, d) * k + t * (2. + .6 * float(i))) * .035; } return; }
  if (vNear <= 0.) return;
  float dirt = wear(vec2(vDay.x + .62 * vDay.z, vDay.y + .3 * vDay.x - .48 * vDay.z) * .9).x; // not the same on any two
  if (vLook.x > -.5) { vec3 t; vec4 s = surfGrad(int(vLook.x + .5), m, dx, dy, t); c *= mix(vec3(1), t, vNear); thingSlope = s.yz * vNear; thingRough = mix(thingRough, .5 * (s.w + thingRough), vNear); }
  c *= 1. - vNear * (.22 * smoothstep(.55, .95, dirt) - .05); thingRough = clamp(thingRough + vNear * .25 * (dirt - .4), .08, 1.);
}`
function material(reach: { value: number }) {
  const m = new MeshStandardMaterial({ roughness: 1, metalness: 1 })
  m.onBeforeCompile = s => {
    s.uniforms.uReach = reach; s.uniforms.uDayTime = day.u.uDayTime; s.uniforms.uDayNight = day.u.uDayNight
    s.vertexShader = 'uniform float uDayNight;' + VERTEX + '\n' + s.vertexShader.replace('#include <beginnormal_vertex>', START).replace('#include <color_vertex>', '')
      .replace('#include <begin_vertex>', 'vec3 transformed = moved * (1. - smoothstep(uReach * .85, uReach, dist));') // shrinks away toward the end of its range
    s.fragmentShader = s.fragmentShader.replace('#include <clipping_planes_pars_fragment>', '#include <clipping_planes_pars_fragment>\n' + FRAGMENT)
      .replace('#include <color_fragment>', 'thing(diffuseColor.rgb);')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = thingRough;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = vLook.y;')
      .replace('#include <normal_fragment_maps>', `if (vLook.x < -2.) normal = normalize(mat3(viewMatrix) * vec3(-thingSlope.x, 1., -thingSlope.y));
else if (vNear > 0. && vLook.x > -.5) {
  vec3 px = dFdx(-vViewPosition), py = dFdy(-vViewPosition); vec2 ux = dFdx(vUvm), uy = dFdy(vUvm); float det = ux.x * uy.y - uy.x * ux.y;
  if (abs(det) > 1e-14) normal = normalize(normal - (normalize((px * uy.y - py * ux.y) * sign(det)) * thingSlope.x + normalize((py * ux.x - px * uy.x) * sign(det)) * thingSlope.y) * .8); }`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
totalEmissiveRadiance += vShine;
if (vLook.x < -2.) { vec3 V = normalize(vDay - cameraPosition), N = inverseTransformDirection(normal, viewMatrix); totalEmissiveRadiance += mirror(reflect(V, N), .05) * (.03 + .97 * pow(1. - clamp(dot(-V, N), 0., 1.), 5.)); }`)
  }
  m.customProgramCacheKey = () => 'things'; return share(m)
}

/** `models`: what there is. Fill it tile by tile: put() everything, then done(tile); drop(tile) forgets it. Call update() every frame. */
export function kit<N extends string>(ctx: Ctx, name: string, models: Record<N, Model>) {
  type Level = { from: number; to: number; mesh: InstancedMesh; sig: string }
  const names = Object.keys(models) as N[], most = Math.max(...names.map(k => models[k].range)), sets = {} as Record<N, { levels: Level[]; cast?: InstancedMesh; range: number }>, mats = new Map<number, [MeshStandardMaterial, { value: number }]>()
  const mesh = (g: BufferGeometry, mat: MeshStandardMaterial, label: string) => {
    const m = new InstancedMesh(g, mat, 16); m.name = `${name} ${label}`; m.setColorAt(0, new Color()); m.instanceMatrix.setUsage(DynamicDrawUsage); m.instanceColor!.setUsage(DynamicDrawUsage)
    m.count = 0; m.visible = false; m.frustumCulled = false; m.receiveShadow = true; m.raycast = () => {}; m.matrixAutoUpdate = false; ctx.scene.add(m); if (label.endsWith(' shadow')) shadowOnly(ctx, m); else bundle(ctx, m, m, 'things'); return m
  }
  /** Twice the room when it is full. */
  const room = (m: InstancedMesh, n: number) => {
    if (n <= m.instanceMatrix.count) return
    const size = Math.max(n, m.instanceMatrix.count * 2); m.dispose() // frees the old buffers
    m.instanceMatrix = new InstancedBufferAttribute(new Float32Array(size * 16), 16); m.instanceColor = new InstancedBufferAttribute(new Float32Array(size * 3), 3); for (const a of [m.instanceMatrix, m.instanceColor]) a.setUsage(DynamicDrawUsage)
  }
  for (const k of names) {
    const { parts, range, close = CLOSE, flat } = models[k]; let mat = mats.get(range); if (!mat) { const v = { value: range }; mats.set(range, mat = [material(v), v]); mat[0].userData.own = { uReach: v } /* core/bundle.ts */ }
    const levels: Level[] = [{ from: 0, to: close, mesh: mesh(build(parts, 'close'), mat[0], k), sig: '' }]
    for (const [from, to, how] of [[close, FAR, 'light'], [FAR, 1e9, 'far']] as const) if (from < range) { const g = build(parts, how, from); if (g.index!.count) levels.push({ from, to: Math.min(to, range), mesh: mesh(g, mat[0], `${k} ${how}`), sig: '' }) }
    let cast: InstancedMesh | undefined
    if (!flat) { // drawn into the shadow map only
      const c = cast = mesh(build(parts, 'cast'), mat[0], `${k} shadow`); let n = 0; c.castShadow = true
      c.onBeforeShadow = () => { c.count = n }; c.onAfterShadow = () => { c.count = 0 }; c.userData.set = (x: number) => { n = x; c.visible = x > 0 }
    }
    sets[k] = { levels, cast, range }
  }
  // ---- what stands where
  const filling = new Map<string, Map<N, number[]>>(), blocks = new Map<string, Block[]>(); let version = 0
  const put = (model: N, m: Matrix4, colour: ArrayLike<number> = WHITE) => {
    const e = m.elements, key = `${Math.floor(e[12] / CELL)},${Math.floor(e[14] / CELL)}`; let c = filling.get(key); if (!c) filling.set(key, c = new Map())
    let l = c.get(model); if (!l) c.set(model, l = []); for (let i = 0; i < 16; i++) l.push(e[i]); l.push(colour[0], colour[1], colour[2])
  }
  const done = (tile: string) => {
    const all: Block[] = []
    for (const [key, c] of filling) {
      const box = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9], bags = new Map<string, Bag>()
      for (const [model, l] of c) {
        const n = l.length / 19, b: Bag = { count: n, m: new Float32Array(n * 16), c: new Float32Array(n * 3) }; bags.set(model, b)
        for (let i = 0; i < n; i++) {
          for (let k = 0; k < 16; k++) b.m[i * 16 + k] = l[i * 19 + k]
          for (let k = 0; k < 3; k++) { b.c[i * 3 + k] = l[i * 19 + 16 + k]; const p = l[i * 19 + 12 + k]; box[k] = Math.min(box[k], p - (k === 1 ? .5 : 3)); box[k + 3] = Math.max(box[k + 3], p + (k === 1 ? 14 : 3)) }
        }
      }
      all.push({ key: `${name} ${tile} ${key}`, box, bags, d: 0 })
    }
    filling.clear(); blocks.set(tile, all); version++
  }
  const drop = (tile: string) => { if (blocks.delete(tile)) version++ }

  // ---- who is drawn how
  const view = new Frustum(), vp = new Matrix4(), at = new Vector3(1e9, 0, 0), turn = new Quaternion(), p = new Vector3(), shade = new Vector3(1e9, 0, 0), wide = [0, 0, 0, 0, 0, 0], look = watch(ctx, 1, .7); let seen = -1, heard = -1, range = 0, lens = 0, shaded = -1, casting = false
  const flat = (b: number[]) => Math.hypot(Math.max(b[0] - p.x, 0, p.x - b[3]), Math.max(b[1] - p.y, 0, p.y - b[4]), Math.max(b[2] - p.z, 0, p.z - b[5]))
  const end = (b: number[]) => Math.hypot(Math.max(p.x - b[0], b[3] - p.x), Math.max(p.y - b[1], b[4] - p.y), Math.max(p.z - b[2], b[5] - p.z))
  /** The copies of a model between two distances, into a mesh; nothing is sent if they are the same ones as before (`old`). */
  const fill = (list: Block[], k: N, mesh: InstancedMesh, from: number, to: number, old: string): [n: number, sig: string] => {
    let n = 0, sig = `${version}:`; const pieces: [Bag, number[] | null][] = []
    for (const b of list) {
      const bag = b.bags.get(k); if (!bag || b.d > to) continue; const last = end(b.box); if (last < from) continue
      if (b.d >= from && last <= to) { pieces.push([bag, null]); n += bag.count; sig += b.key + ';'; continue }
      const some: number[] = []; for (let i = 0; i < bag.count; i++) { const d = Math.hypot(bag.m[i * 16 + 12] - p.x, bag.m[i * 16 + 13] - p.y, bag.m[i * 16 + 14] - p.z); if (d >= from && d < to) some.push(i) }
      if (some.length) { pieces.push([bag, some]); n += some.length; sig += b.key + some.join() + ';' }
    }
    if (sig === old) return [n, sig]
    room(mesh, n); let o = 0; const M = mesh.instanceMatrix.array as Float32Array, C = mesh.instanceColor!.array as Float32Array
    for (const [bag, some] of pieces) if (!some) { M.set(bag.m, o * 16); C.set(bag.c, o * 3); o += bag.count } else for (const i of some) { for (let q = 0; q < 16; q++) M[o * 16 + q] = bag.m[i * 16 + q]; for (let q = 0; q < 3; q++) C[o * 3 + q] = bag.c[i * 3 + q]; o++ }
    if (n) for (const a of [mesh.instanceMatrix, mesh.instanceColor!]) { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true }
    return [n, sig]
  }
  return {
    put, done, drop,
    update(camera: Camera) {
      const cam = camera as PerspectiveCamera, zoom = cam.fov * cam.aspect; cam.getWorldPosition(p); if (!look(seen !== version || range !== quality.range)) return // the edge of the picture is taken wide enough below
      const near: Block[] = []; for (const l of blocks.values()) for (const b of l) if ((b.d = flat(b.box)) < most) near.push(b)
      vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); view.setFromProjectionMatrix(vp, cam.coordinateSystem, cam.reversedDepth)
      // the edge of the picture is taken a little wide, so that a small turn needs no new filling; asked every frame, so that hidden() stays up to date
      const list = near.filter(b => { const s = 4 + b.d * .06; for (let i = 0; i < 6; i++) wide[i] = b.box[i] + (i < 3 ? -s : s); return b.d < 5 || sees(view, wide) && !(b.d > 30 && hidden(ctx, b.key, b.box)) })
      if (seen !== version || heard !== news() || range !== quality.range || lens !== zoom || at.distanceTo(p) > 2 || Math.abs(turn.dot(cam.quaternion)) < .9998) {
        seen = version; heard = news(); range = quality.range; lens = zoom; at.copy(p); turn.copy(cam.quaternion); for (const [r, [, v]] of mats) v.value = r * range
        for (const k of names) for (const l of sets[k].levels) { const [n, sig] = fill(list, k, l.mesh, l.from, Math.min(l.to, sets[k].range * range), l.sig); l.sig = sig; l.mesh.count = n; l.mesh.visible = n > 0 }
      }
      if (shaded !== version || shade.distanceTo(p) > 15) { // shadows: from all that stands round about, seen or not
        shaded = version; shade.copy(p); let any = false
        for (const k of names) { const c = sets[k].cast; if (!c) continue; const [n] = fill(near, k, c, 0, CAST, ''); c.userData.set(n); any ||= n > 0 }
        if (any || casting) day.shadows++; casting = any
      }
    },
  }
}
