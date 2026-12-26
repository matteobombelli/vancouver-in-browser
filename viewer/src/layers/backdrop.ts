import { AdditiveBlending, BatchedMesh, BufferAttribute, BufferGeometry, ClampToEdgeWrapping, CustomBlending, OneFactor, OneMinusDstColorFactor, DataTexture, LinearFilter, LinearMipmapLinearFilter, Matrix3, RedFormat, RepeatWrapping, Texture, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, MeshStandardMaterial, Points, ShaderMaterial, UniformsLib, UniformsUtils, Vector2, Vector3, type Object3D } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { shared } from '../core/files'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { ORIGIN, type LayerFactory } from '../core/types'
import { day } from '../core/day'
import { hidden, watch } from '../core/hidden'
import { still } from '../core/bundle'

// Night: invented lights over the built-up land (main streets on an 800 m grid, scattered ones between), ski runs on
// Grouse, and the streaks all shore lights leave on the water (the city's from the real lamp positions). Seeded, so always alike.
const SEA = .29, CELL = 40, X0 = -16000, Z0 = -18000, NX = 1175, NZ = 1175 // to the east and south edge of the picture (BOX below)
const rand = (a: number, b = 0) => { let h = Math.imul(a | 0, 1597334673) ^ Math.imul(b | 0, 3812015801 | 0); h = Math.imul(h ^ h >>> 15, 2246822519 | 0); return ((h ^ h >>> 13) >>> 0) / 4294967296 }

/** The mesh on a 40 m grid: height (NaN = none) and whether it is built-up land. */
function survey(root: Object3D, detailed: (x: number, z: number) => boolean) {
  const height = new Float32Array(NX * NZ).fill(NaN), town = new Uint8Array(NX * NZ)
  root.updateMatrixWorld(true)
  root.traverse(o => {
    if (!(o instanceof Mesh)) return
    const C = o.geometry.getAttribute('color'), I = o.geometry.index!.array, n = C.count, P = o.geometry.getAttribute('position'), at = new Float64Array(n * 4), v = new Vector3() // x, y, z, the share of roofs and paving (pipeline/backdrop/build.py)
    for (let k = 0; k < n; k++) { v.fromBufferAttribute(P, k).applyMatrix4(o.matrixWorld).toArray(at, k * 4); at[k * 4 + 3] = C.getW(k) }
    for (let t = 0; t < I.length; t += 3) {
      const a = I[t] * 4, b = I[t + 1] * 4, c = I[t + 2] * 4, ax = at[a], az = at[a + 2], bx = at[b], bz = at[b + 2], cx = at[c], cz = at[c + 2], det = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
      if (!det) continue
      const i0 = Math.max(0, Math.ceil((Math.min(ax, bx, cx) - X0) / CELL - .5)), i1 = Math.min(NX - 1, Math.floor((Math.max(ax, bx, cx) - X0) / CELL - .5))
      const j0 = Math.max(0, Math.ceil((Math.min(az, bz, cz) - Z0) / CELL - .5)), j1 = Math.min(NZ - 1, Math.floor((Math.max(az, bz, cz) - Z0) / CELL - .5))
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const x = X0 + (i + .5) * CELL, z = Z0 + (j + .5) * CELL
        const p = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / det, q = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / det, r = 1 - p - q
        if (p < -1e-6 || q < -1e-6 || r < -1e-6) continue
        const y = p * at[a + 1] + q * at[b + 1] + r * at[c + 1]
        height[j * NX + i] = y
        town[j * NX + i] = +(p * at[a + 3] + q * at[b + 3] + r * at[c + 3] > .28 && y > 1 && !detailed(x, z)) // the detailed city lights itself
      }
    }
  })
  return { height, town }
}

/** x, y, z, warmth, brightness of each light; `shore` the same for those whose reflection shows. */
function scatter({ height, town }: ReturnType<typeof survey>) {
  const lights: number[] = [], shore: number[] = []
  const cell = (x: number, z: number) => { const i = Math.floor((x - X0) / CELL), j = Math.floor((z - Z0) / CELL); return i < 0 || j < 0 || i >= NX || j >= NZ ? -1 : j * NX + i }
  const wet = (x: number, z: number) => { const c = cell(x, z); return c >= 0 && !(height[c] > SEA) }
  const coast = (x: number, z: number) => [[1, 0], [-1, 0], [0, 1], [0, -1], [.7, .7], [-.7, .7], [.7, -.7], [-.7, -.7]].some(([a, b]) => wet(x + a * 130, z + b * 130))
  const add = (x: number, z: number, warm: number, power: number, seed: number) => {
    const c = cell(x, z); if (c < 0 || !town[c]) return
    lights.push(x, height[c] + 8, z, warm, power)
    if (rand(seed, 9) < .6 && coast(x, z)) shore.push(x, height[c] + 8, z, warm, .5 * power)
  }
  // main streets
  for (let axis = 0; axis < 2; axis++) for (let k = -22; k * 800 < X0 + NX * CELL; k++) {
    const at = k * 800 + (rand(k, axis) - .5) * 260, warm = rand(k, axis + 2) < .6 ? .8 : .2
    for (let n = 0; n * 50 < NX * CELL + 2000; n++) {
      const along = X0 - 2000 + n * 50 + (rand(n, k * 2 + axis) - .5) * 24
      if (rand(n * 2 + axis, k + 77) < .85) add(axis ? along : at, axis ? at : along, warm, .45 + .6 * rand(n, k + 5), n * 97 + k)
    }
  }
  // everything between them
  for (let j = 0; j < NZ / 2; j++) for (let i = 0; i < NX / 2; i++) if (rand(i, j) < .62)
    add(X0 + (i + rand(i, j + 1000)) * 80, Z0 + (j + rand(i, j + 2000)) * 80, rand(i, j + 3000) < .7 ? .55 + .4 * rand(i, j) : .05, .2 + .6 * rand(i, j + 4000) ** 2, i * 831 + j)
  // Grouse: three lit runs down the face that looks at the city
  for (let run = 0; run < 3; run++) for (let n = 0; n < 34; n++) {
    const t = n / 33, x = 3430 + (run - 1) * (110 + 420 * t) + 90 * Math.sin(t * 5 + run * 2), z = -14360 + t * (820 + run * 130), c = cell(x, z)
    if (c >= 0 && height[c] > 450) lights.push(x, height[c] + 10, z, .1, 1.1)
  }
  return { lights, shore }
}

/** From the lamp pipeline: the detailed city's 1500 m tiles, and its waterfront from the lamps that are really there (some get a lit window above). */
async function city() {
  const [index, bin] = await Promise.all(['index.json', 'shore.bin'].map(f => fetch('/tiles/lamplight/' + f)))
  const tiles = new Set<string>(index.ok ? (await index.json()).city : []), a = new Float32Array(bin.ok ? await bin.arrayBuffer() : new ArrayBuffer(0)), shore: number[] = []
  for (let i = 0; i < a.length; i += 4) {
    const [x, y, z, warm] = a.subarray(i, i + 4)
    shore.push(x, y, z, warm, .55)
    if (rand(i, 1) < .45) shore.push(x + 8 * rand(i, 2), y + 6 + 45 * rand(i, 3) ** 2, z + 8, .35 + .5 * rand(i, 4), .4)
  }
  const detailed = (x: number, z: number) => tiles.has(`${Math.floor((x + ORIGIN.e) / 1500) * 1500}_${Math.floor((ORIGIN.n - z) / 1500) * 1500}`)
  return { shore, detailed }
}

const TONE = /* glsl */`
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
#ifdef USE_FOG
  gl_FragColor.rgb *= exp(-fogDensity * fogDensity * vFogDepth * vFogDepth);
#endif`
const uniforms = () => ({ ...UniformsUtils.merge([UniformsLib.fog]), night: day.u.uDayNight, time: day.u.uDayTime, screen: { value: new Vector2(1600, 900) } })

/** One small round dot each, placed to a fraction of a pixel so that it holds still while we move. */
function dots(data: number[]) {
  const n = data.length / 5, pos = new Float32Array(n * 3), look = new Float32Array(n * 2)
  for (let i = 0; i < n; i++) { pos.set(data.slice(i * 5, i * 5 + 3), i * 3); look.set(data.slice(i * 5 + 3, i * 5 + 5), i * 2) }
  const geo = new BufferGeometry(); geo.setAttribute('position', new BufferAttribute(pos, 3)); geo.setAttribute('look', new BufferAttribute(look, 2))
  return new Points(geo, new ShaderMaterial({
    uniforms: uniforms(), fog: true, transparent: true, depthWrite: false, blending: AdditiveBlending,
    vertexShader: /* glsl */`
#include <fog_pars_vertex>
attribute vec2 look; uniform vec2 screen; uniform float night;
varying vec3 colour; varying vec2 centre; varying float sigma;
void main() {
  vec4 mvPosition = viewMatrix * vec4(position, 1.);
  float dist = length(mvPosition.xyz);
  mvPosition.xyz *= .985; // towards the eye: same place on screen, clear of the slope it stands on
  gl_Position = projectionMatrix * mvPosition;
  centre = (gl_Position.xy / gl_Position.w * .5 + .5) * screen;
  sigma = .62 * max(1., screen.y / 1100.);
  gl_PointSize = ceil(sigma * 5.);
  // close up it is a lamp, far off it sinks into the glow of the city
  colour = mix(vec3(1., .9, .74), vec3(1., .5, .14), look.x) * look.y * night * (.16 + 1.25 * exp(-dist / 5500.)) * smoothstep(150., 600., dist);
  #include <fog_vertex>
}`,
    fragmentShader: /* glsl */`
#include <fog_pars_fragment>
varying vec3 colour; varying vec2 centre; varying float sigma;
void main() {
  vec2 d = gl_FragCoord.xy - centre;
  gl_FragColor = vec4(colour * exp(-.5 * dot(d, d) / (sigma * sigma)), 1.);
  ${TONE}
}`,
  }))
}

/** Reflections: a strip of water from each light towards us, broken up by the waves. Across the harbour a short thin one; from a boat or the shore (`close`) long and soft, from the quay to our feet. */
function streaks(data: number[]) {
  const n = data.length / 5, lamp = new Float32Array(n * 4), power = new Float32Array(n)
  for (let i = 0; i < n; i++) { lamp.set(data.slice(i * 5, i * 5 + 4), i * 4); power[i] = data[i * 5 + 4] }
  const geo = new InstancedBufferGeometry()
  geo.setAttribute('position', new BufferAttribute(new Float32Array([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0]), 3)); geo.setIndex([0, 1, 2, 0, 2, 3])
  geo.setAttribute('lamp', new InstancedBufferAttribute(lamp, 4)); geo.setAttribute('power', new InstancedBufferAttribute(power, 1)); geo.instanceCount = n
  // a row of lamps lies one strip over the other: each lights only what the others have left dark, so that they never add up to white
  return new Mesh(geo, new ShaderMaterial({
    uniforms: uniforms(), fog: true, transparent: true, depthWrite: false, blending: CustomBlending, blendSrc: OneMinusDstColorFactor, blendDst: OneFactor, side: 2,
    vertexShader: /* glsl */`
#include <fog_pars_vertex>
attribute vec4 lamp; attribute float power; uniform vec2 screen; uniform float night;
varying vec2 from; flat varying vec3 colour; flat varying vec2 dir, reach; flat varying float far, height, mid, close, seed, pixel;
void main() {
  vec2 to = lamp.xz - cameraPosition.xz; far = length(to); dir = to / far; pixel = 2. / (projectionMatrix[1][1] * screen.y);
  height = cameraPosition.y - ${SEA}; close = (1. - smoothstep(400., 1200., far)) * (1. - smoothstep(20., 80., height));
  // angles below the eye: of the flat-water mirror image, and how far from there the waves stretch it, up and down. Close by it is long and narrow, all the way from the shore
  mid = atan((height + lamp.y - ${SEA}) / far);
  reach = mix(vec2(.03 + .1 * mid), vec2(.85 * mid, .06 + .5 * mid), close);
  float nearD = height / tan(min(mid + reach.y * 1.3, 1.5)), farD = height / tan(max(mid - reach.x * 1.3, atan(height / far))), along = mix(nearD, farD, position.y);
  seed = fract(dot(lamp.xz, vec2(.1031, .11369)));
  float d = length(vec2(along, height)); from = dir * along + vec2(-dir.y, dir.x) * position.x * d * max(.8 / d * (1. - close), max(3. * pixel, .16 * close * height / d));
  vec4 mvPosition = viewMatrix * vec4(cameraPosition.x + from.x, ${SEA} + .03 + along * 3e-5, cameraPosition.z + from.y, 1.);
  colour = mix(vec3(1., .86, .66), vec3(1., .5, .13), lamp.w) * power * night * exp(-far / 9000.);
  gl_Position = height > 1. ? projectionMatrix * mvPosition : vec4(0., 0., 0., 0.);
  #include <fog_vertex>
}`,
    fragmentShader: /* glsl */`
#include <fog_pars_fragment>
uniform float time;
varying vec2 from; flat varying vec3 colour; flat varying vec2 dir, reach; flat varying float far, height, mid, close, seed, pixel;
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
/** one crest after the other, each with its own pace: how much it throws back, and how far to the side it lies */
vec2 crest(float i) { float h = hash(vec2(i, seed)); return vec2(.5 + .5 * sin(time * (1.1 + 1.7 * h) + 40. * h), hash(vec2(i, seed + 1.)) - .5); }
vec2 crests(float q) { float i = floor(q), f = q - i; return mix(crest(i), crest(i + 1.), f * f * (3. - 2. * f)); }
void main() {
  float along = dot(from, dir), side = dot(from, vec2(-dir.y, dir.x)), d = length(vec2(along, height)), e = atan(height / along), t = (e - mid) / (e < mid ? reach.x : reach.y);
  // close by: the crests lie still on the water while we move; never thinner than three pixels, or they would shimmer
  float size = log2(max(3. * pixel * d * d / height, .4)), s = exp2(floor(size)); vec2 w = mix(crests((far - along) / s), crests((far - along) / s * .5), size - floor(size));
  // far off: dashes about three pixels tall that come and go; averaged out where they would get finer than that
  float k = e * 330. + seed * 57. + time * 1.1, f = fract(k); f = f * f * (3. - 2. * f); float wave = mix(hash(vec2(floor(k), seed)), hash(vec2(floor(k) + 1., seed)), f); wave = mix(smoothstep(.38, .8, wave), .3, smoothstep(.35, 1., fwidth(k)));
  float x = side / d / max(mix(.8 / d, .07 * height / d, close), 1.5 * pixel) + mix((hash(vec2(floor(k * .5), seed + 1.)) - .5) * .5, w.y * 1.1, close);
  float mirrors = mix(1., .06 + .94 * pow(1. - min(height / d, 1.), 5.), close); // steeply from above water throws back little
  gl_FragColor = vec4(colour * mirrors * mix(wave, mix(.3, 1., smoothstep(.35, .85, w.x)), close) * exp(-2.2 * t * t - mix(3., 1.6, close) * x * x - (uAir.x + uAir.y) * uAir.w * max(far - d, 0.)), 1.); // fog takes its share on the whole way from the lamp, not only from the water to us
  ${TONE}
}`,
  }))
}
/** Cuts the mesh into 4 km blocks, drawn with one call, so that what is behind the camera costs nothing. */
function blocks(root: Object3D, mat: MeshStandardMaterial) {
  const parts: BufferGeometry[] = [], v = new Vector3(), n = new Matrix3(); let verts = 0, idx = 0; root.updateMatrixWorld(true)
  root.traverse(o => {
    if (!(o instanceof Mesh)) return
    const { position: P, normal: N } = o.geometry.attributes, I = o.geometry.index!, cells = new Map<string, number[]>(); n.getNormalMatrix(o.matrixWorld)
    for (let t = 0; t < I.count; t += 3) { v.fromBufferAttribute(P, I.getX(t)).applyMatrix4(o.matrixWorld); const k = `${Math.floor(v.x / 4000)},${Math.floor(v.z / 4000)}`; let c = cells.get(k); if (!c) cells.set(k, c = []); c.push(I.getX(t), I.getX(t + 1), I.getX(t + 2)) }
    for (const list of cells.values()) {
      const at = new Map<number, number>(), index = list.map(i => { let j = at.get(i); if (j === undefined) at.set(i, j = at.size); return j }), pos = new Float32Array(at.size * 3), nor = new Int8Array(at.size * 4)
      for (const [i, j] of at) { v.fromBufferAttribute(P, i).applyMatrix4(o.matrixWorld).toArray(pos, j * 3); v.fromBufferAttribute(N, i).applyMatrix3(n).normalize(); nor.set([v.x * 127, v.y * 127, v.z * 127], j * 4) }
      parts.push(new BufferGeometry().setIndex(new BufferAttribute(new Uint32Array(index), 1)).setAttribute('position', new BufferAttribute(pos, 3)).setAttribute('normal', new BufferAttribute(nor, 4, true))); verts += at.size; idx += index.length
    }
  })
  const out = new BatchedMesh(parts.length, verts, idx, mat); out.name = 'backdrop'; still(out); out.frustumCulled = out.sortObjects = false; const boxes = parts.map(g => { const id = out.addInstance(out.addGeometry(g)); g.computeBoundingBox(); const { min, max } = g.boundingBox!; return { id, key: 'backdrop/' + id, on: true, box: [min.x, min.y, min.z, max.x, max.y, max.z] } }); return { out, boxes }
}
const BOX = [461000, 5488000, 61000, 1525] as const // the picture of pipeline/backdrop/cover.py: its west and north edge, metres across, pixels
const DOTS = 512, DOT = 3, CROWN = 3 // the spots: pixels of their picture, metres a pixel, pixels from one crown (or roof) to the next
/** Spots of about 9 m, each a crown or a roof. Red = chance, one number for the whole spot; green = its square (so that the filtered picture still tells how much of it is left); blue = height in the crown, 128 on average; alpha = another chance. */
function spots() {
  const n = Math.round(DOTS / CROWN), step = DOTS / n, out = new Uint8Array(DOTS * DOTS * 4), near = new Float32Array(DOTS * DOTS).fill(9); let sum = 0
  for (let b = 0; b < n; b++) for (let a = 0; a < n; a++) {
    const x = (a + .15 + .7 * rand(a, b)) * step, y = (b + .15 + .7 * rand(a, b + 500)) * step, u = rand(a, b + 1000), v = rand(a, b + 1500)
    for (let j = Math.floor(y) - 3; j <= y + 3; j++) for (let i = Math.floor(x) - 3; i <= x + 3; i++) {
      const p = (j & DOTS - 1) * DOTS + (i & DOTS - 1), dx = Math.abs(i + .5 - x), dy = Math.abs(j + .5 - y), d = Math.max(dx, dy) + .35 * Math.min(dx, dy)
      if (d < near[p]) { near[p] = d; out.set([u * 255, u * u * 255, 0, v * 255], p * 4) }
    }
  }
  for (const d of near) sum += 1 - .3 * Math.min(d, 2.5); sum /= near.length
  near.forEach((d, p) => { out[p * 4 + 2] = 128 * (1 - .3 * Math.min(d, 2.5)) / sum })
  const t = new DataTexture(out, DOTS, DOTS); t.wrapS = t.wrapT = RepeatWrapping; t.magFilter = LinearFilter; t.minFilter = LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t
}
/** The far mountains and suburbs: one static mesh, loaded whole. Built by pipeline/backdrop. */
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ roughness: 1 }), blank = new DataTexture(new Uint8Array([90]), 1, 1, RedFormat); blank.needsUpdate = true
  const cover = [0, 1, 2].map(() => ({ value: blank as Texture })), lots = { value: spots() as Texture }
  fetch('/tiles/backdrop/cover.webp').then(r => r.blob()).then(b => Promise.all(cover.map(async (u, k) => {
    const t = new Texture(await createImageBitmap(b, 0, k * BOX[3], BOX[3], BOX[3], { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }))
    t.format = RedFormat; t.flipY = false; t.wrapS = t.wrapT = ClampToEdgeWrapping; t.minFilter = LinearMipmapLinearFilter; t.anisotropy = 4; t.needsUpdate = true; u.value = t
  }))).catch(err => console.error('backdrop cover failed', err))
  // The colours are measured: what our own trees, lawns and roofs add up to from 2 to 6 km away.
  // What stands on each spot is drawn by lot from the shares of conifers, broadleaf trees and shrubs, roofs and paving in the picture; the rest is grass, higher up rock and snow.
  // Where the spots get smaller than a pixel they give way to the average of the same colours, so nothing shimmers and the brightness stays.
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, { uFir: cover[0], uLeaf: cover[1], uBuilt: cover[2], uDots: lots, uDayLow: day.u.uDayLow, uDayTop: day.u.uDayTop })
    s.vertexShader = 'varying vec3 vAt;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvAt = (modelMatrix * vec4(transformed, 1.)).xyz;')
    s.fragmentShader = `varying vec3 vAt; uniform sampler2D uFir, uLeaf, uBuilt, uDots; uniform vec3 uDayLow, uDayTop; float gTree = 0., gWet = 0.;
float hash(vec2 p) { uvec2 q = uvec2(ivec2(p)) * uvec2(1597334673u, 3812015801u); return float((q.x ^ q.y) * 1597334673u) * (1. / 4294967295.); }
float noise(float size, float px) { vec2 p = mat2(.8, .6, -.6, .8) * vAt.xz / size, i = floor(p), f = fract(p); f *= f * (3. - 2. * f);
  float n = mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + 1.), f.x), f.y);
  return mix(n - .5, 0., smoothstep(.3, .9, px / size)); }
` + s.fragmentShader.replace('#include <color_fragment>', `{
  float px = length(fwidth(vAt.xz)), mid = noise(140., px), wide = noise(620., px); vec2 at = (vAt.xz - vec2(${BOX[0] - ORIGIN.e}., ${ORIGIN.n - BOX[1]}.)) / ${BOX[2]}.;
  vec3 is = vec3(texture2D(uFir, at).r, texture2D(uLeaf, at).r, texture2D(uBuilt, at).r); float all = is.x + is.y + is.z; is /= max(all, 1.); gWet = smoothstep(1.3, 2., all); float river = 1. - smoothstep(2.45, 2.85, all);
  // trees stand up: the flatter one looks at the land, the more of what lies between them they hide
  float into = clamp(dot(normalize(vNormal), normalize(vViewPosition)), .05, 1.), flat_ = sqrt(1. - into * into) / into, open = 1. - is.x - is.y, seen = pow(max(open, 0.), 1. + .2 * flat_), more = (1. - seen) / max(1. - open, .001);
  is = vec3(is.xy * more, is.z / max(open, .001) * seen);
  vec4 spot = texture2D(uDots, vAt.xz / ${DOTS * DOT}.); float sharp = clamp((spot.g - spot.r * spot.r) * 13. - .08, 0., 1.);
  #define SHARE(t) mix(t, clamp(((t) * 1.2 - spot.r) / .2, 0., 1.), sharp)
  float a = SHARE(is.z), b = SHARE(1. - is.x - is.y), c = SHARE(1. - is.x), rest = max(b - a, 0.), leaf = max(c - b, 0.), fir = 1. - max(c, b);
  float tone = spot.a - .5, crown = spot.b * 2.; gTree = .3 * (leaf + fir) + .15 * a;
  float up = vAt.y + 160. * wide + 60. * mid, bare = smoothstep(750., 1100., up), snow = smoothstep(1250., 1500., up) * .8;
  vec3 grass = mix(mix(vec3(.124, .172, .063), vec3(.17, .152, .088), smoothstep(.0, .25, wide + .4 * mid)), mix(vec3(.15, .15, .14), vec3(.62, .66, .72), snow), bare);
  vec3 col = fir * vec3(.016, .03, .0137) * (1. + .5 * tone) * crown + leaf * vec3(.05, .071, .036) * (1. + .7 * tone) * crown + rest * grass * (1. + .25 * mid) + a * vec3(.196, .2, .164) * (1. + 1.8 * tone);
  diffuseColor.rgb = mix(col * (1. + .25 * mid + .15 * wide), mix(vec3(.012, .03, .04), vec3(.044, .078, .062), river), gWet);
}`)
      // no gloss: it would make the dark woods twice as bright as ours, whose leaves have none either
      .replace('#include <lights_physical_pars_fragment>', `#include <lights_physical_pars_fragment>
void dullSun(const in IncidentLight l, const in vec3 p, const in vec3 n, const in vec3 v, const in vec3 cn, const in PhysicalMaterial m, inout ReflectedLight r) { r.directDiffuse += l.color * m.diffuseContribution * RECIPROCAL_PI * saturate(dot(n, l.direction)); }
#undef RE_Direct
#define RE_Direct dullSun
#undef RE_IndirectSpecular`)
      // one sees the sides of the crowns, not the ground they stand on: in the sun when it is behind us, in the shade against it
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(mix(normal, normalize(vViewPosition), gTree)); normal = normalize(mix(normal, (viewMatrix * vec4(0., 1., 0., 0.)).xyz, gWet));')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += gWet * mix(uDayTop, uDayLow, .6) * (.03 + .8 * pow(1. - clamp(normalize(cameraPosition - vAt).y, 0., 1.), 4.));')
  }
  let busy = true, look = () => {}, night: (Points<BufferGeometry, ShaderMaterial> | Mesh<InstancedBufferGeometry, ShaderMaterial>)[] = []
  shared(new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), '/tiles/backdrop/backdrop.glb').then(g => {
    const { out, boxes } = blocks(g.scene, mat); ctx.scene.add(out); const moved = watch(ctx, 4, 1); look = () => { if (moved()) for (const b of boxes) { const on = !hidden(ctx, b.key, b.box); if (on !== b.on) out.setVisibleAt(b.id, b.on = on) } }
    return city().then(({ shore: near, detailed }) => {
      const { lights, shore } = scatter(survey(g.scene, detailed))
      night = [dots(lights), streaks(shore.concat(near))]
      for (const o of night) { o.frustumCulled = false; o.visible = false; o.renderOrder = 9; ctx.scene.add(o) }
      busy = false
    })
  }).catch(err => { busy = false; console.error('backdrop failed', err) })
  return {
    name: 'backdrop', busy: () => busy,
    update() {
      look()
      for (const o of night) {
        o.visible = day.u.uDayNight.value > .01
        if (o.visible) ctx.renderer.getDrawingBufferSize(o.material.uniforms.screen.value)
      }
    },
  }
}
export default make
