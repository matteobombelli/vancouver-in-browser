import { AdditiveBlending, BatchedMesh, BufferAttribute, BufferGeometry, Matrix3, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, MeshStandardMaterial, Points, ShaderMaterial, UniformsLib, UniformsUtils, Vector2, Vector3, type Object3D } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { ORIGIN, type LayerFactory } from '../core/types'
import { day } from '../core/day'
import { hidden } from '../core/hidden'

// Night: invented lights over the built-up land (main streets on an 800 m grid, scattered ones between), ski runs on
// Grouse, and the streaks all shore lights leave on the water (the city's from the real lamp positions). Seeded, so always alike.
const SEA = .29, CELL = 40, X0 = -16000, Z0 = -18000, NX = 800, NZ = 675
const rand = (a: number, b = 0) => { let h = Math.imul(a | 0, 1597334673) ^ Math.imul(b | 0, 3812015801 | 0); h = Math.imul(h ^ h >>> 15, 2246822519 | 0); return ((h ^ h >>> 13) >>> 0) / 4294967296 }

/** The mesh on a 40 m grid: height (NaN = none) and whether it is built-up land. */
function survey(root: Object3D, detailed: (x: number, z: number) => boolean) {
  const height = new Float32Array(NX * NZ).fill(NaN), town = new Uint8Array(NX * NZ), v = [new Vector3(), new Vector3(), new Vector3()]
  root.updateMatrixWorld(true)
  root.traverse(o => {
    if (!(o instanceof Mesh)) return
    const P = o.geometry.getAttribute('position'), C = o.geometry.getAttribute('color'), I = o.geometry.index!
    for (let t = 0; t < I.count; t += 3) {
      const k = [I.getX(t), I.getX(t + 1), I.getX(t + 2)]
      k.forEach((n, i) => v[i].fromBufferAttribute(P, n).applyMatrix4(o.matrixWorld))
      const [a, b, c] = v, det = (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z)
      if (!det) continue
      const red = k.map(n => C.getX(n) - C.getY(n))
      const i0 = Math.max(0, Math.ceil((Math.min(a.x, b.x, c.x) - X0) / CELL - .5)), i1 = Math.min(NX - 1, Math.floor((Math.max(a.x, b.x, c.x) - X0) / CELL - .5))
      const j0 = Math.max(0, Math.ceil((Math.min(a.z, b.z, c.z) - Z0) / CELL - .5)), j1 = Math.min(NZ - 1, Math.floor((Math.max(a.z, b.z, c.z) - Z0) / CELL - .5))
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const x = X0 + (i + .5) * CELL, z = Z0 + (j + .5) * CELL
        const p = ((b.z - c.z) * (x - c.x) + (c.x - b.x) * (z - c.z)) / det, q = ((c.z - a.z) * (x - c.x) + (a.x - c.x) * (z - c.z)) / det, r = 1 - p - q
        if (p < -1e-6 || q < -1e-6 || r < -1e-6) continue
        const y = p * a.y + q * b.y + r * c.y
        height[j * NX + i] = y
        town[j * NX + i] = +(p * red[0] + q * red[1] + r * red[2] > -.012 && y > 1 && y < 330
          && Math.hypot((x + 1150) / 850, (z + 4650) / 1250) > 1.05 // Stanley Park
          && !detailed(x, z))                                       // the detailed city lights itself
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
  for (let axis = 0; axis < 2; axis++) for (let k = -22; k <= 20; k++) {
    const at = k * 800 + (rand(k, axis) - .5) * 260, warm = rand(k, axis + 2) < .6 ? .8 : .2
    for (let n = 0; n < 680; n++) {
      const along = X0 - 2000 + n * 50 + (rand(n, k * 2 + axis) - .5) * 24
      if (rand(n * 2 + axis, k + 77) < .85) add(axis ? along : at, axis ? at : along, warm, .45 + .6 * rand(n, k + 5), n * 97 + k)
    }
  }
  // everything between them
  for (let j = 0; j < 340; j++) for (let i = 0; i < 400; i++) if (rand(i, j) < .62)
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

/** Reflections: a strip of water from each light towards us, broken up by the waves. */
function streaks(data: number[]) {
  const n = data.length / 5, lamp = new Float32Array(n * 4), power = new Float32Array(n)
  for (let i = 0; i < n; i++) { lamp.set(data.slice(i * 5, i * 5 + 4), i * 4); power[i] = data[i * 5 + 4] }
  const geo = new InstancedBufferGeometry()
  geo.setAttribute('position', new BufferAttribute(new Float32Array([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0]), 3)); geo.setIndex([0, 1, 2, 0, 2, 3])
  geo.setAttribute('lamp', new InstancedBufferAttribute(lamp, 4)); geo.setAttribute('power', new InstancedBufferAttribute(power, 1)); geo.instanceCount = n
  return new Mesh(geo, new ShaderMaterial({
    uniforms: uniforms(), fog: true, transparent: true, depthWrite: false, blending: AdditiveBlending, side: 2,
    vertexShader: /* glsl */`
#include <fog_pars_vertex>
attribute vec4 lamp; attribute float power; uniform vec2 screen; uniform float night;
varying vec3 colour; varying float across, along, height, mid, spread, seed;
void main() {
  vec2 to = lamp.xz - cameraPosition.xz; float D = length(to); vec2 dir = to / D;
  height = cameraPosition.y - ${SEA};
  // angles below the eye: of the flat-water mirror image, and of the near and far ends the waves stretch it to
  mid = atan((height + lamp.y - ${SEA}) / D);
  spread = .03 + .1 * mid;
  float nearD = height / tan(min(mid + spread, 1.5)), farD = height / tan(max(mid - spread, atan(height / D)));
  along = mix(nearD, farD, position.y); across = position.x;
  seed = fract(dot(lamp.xz, vec2(.1031, .11369)));
  float wide = max(.8, 1.5 * length(vec2(along, height)) * 2. / (projectionMatrix[1][1] * screen.y));
  vec2 at = cameraPosition.xz + dir * along + vec2(-dir.y, dir.x) * position.x * wide;
  vec4 mvPosition = viewMatrix * vec4(at.x, ${SEA} + .03 + along * 3e-5, at.y, 1.);
  colour = mix(vec3(1., .86, .66), vec3(1., .5, .13), lamp.w) * power * night * exp(-D / 9000.);
  gl_Position = height > 1. ? projectionMatrix * mvPosition : vec4(0., 0., 0., 0.);
  #include <fog_vertex>
}`,
    fragmentShader: /* glsl */`
#include <fog_pars_fragment>
uniform float time;
varying vec3 colour; varying float across, along, height, mid, spread, seed;
float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main() {
  float e = atan(height / along), t = (e - mid) / spread;
  // dashes about three pixels tall that come and go; averaged out where they would get finer than that
  float k = e * 330. + seed * 57. + time * 1.1, f = fract(k); f = f * f * (3. - 2. * f);
  float wave = mix(hash(vec2(floor(k), seed)), hash(vec2(floor(k) + 1., seed)), f);
  wave = mix(smoothstep(.38, .8, wave), .3, smoothstep(.35, 1., fwidth(k)));
  float x = across + (hash(vec2(floor(k * .5), seed + 1.)) - .5) * .5;
  gl_FragColor = vec4(colour * wave * exp(-2.2 * t * t - 3. * x * x), 1.);
  ${TONE}
}`,
  }))
}
/** Cuts the mesh into 4 km blocks, drawn with one call, so that what is behind the camera costs nothing. */
function blocks(root: Object3D, mat: MeshStandardMaterial) {
  const parts: BufferGeometry[] = [], v = new Vector3(), n = new Matrix3(); let verts = 0, idx = 0; root.updateMatrixWorld(true)
  root.traverse(o => {
    if (!(o instanceof Mesh)) return
    const { position: P, normal: N, color: C } = o.geometry.attributes, I = o.geometry.index!, cells = new Map<string, number[]>(); n.getNormalMatrix(o.matrixWorld)
    for (let t = 0; t < I.count; t += 3) { v.fromBufferAttribute(P, I.getX(t)).applyMatrix4(o.matrixWorld); const k = `${Math.floor(v.x / 4000)},${Math.floor(v.z / 4000)}`; let c = cells.get(k); if (!c) cells.set(k, c = []); c.push(I.getX(t), I.getX(t + 1), I.getX(t + 2)) }
    for (const list of cells.values()) {
      const at = new Map<number, number>(), index = list.map(i => { let j = at.get(i); if (j === undefined) at.set(i, j = at.size); return j }), pos = new Float32Array(at.size * 3), nor = new Int8Array(at.size * 4), col = new Uint8Array(at.size * 4)
      for (const [i, j] of at) { v.fromBufferAttribute(P, i).applyMatrix4(o.matrixWorld).toArray(pos, j * 3); v.fromBufferAttribute(N, i).applyMatrix3(n).normalize(); nor.set([v.x * 127, v.y * 127, v.z * 127], j * 4); col.set([C.getX(i) * 255 + .5, C.getY(i) * 255 + .5, C.getZ(i) * 255 + .5, 255], j * 4) }
      parts.push(new BufferGeometry().setIndex(new BufferAttribute(new Uint32Array(index), 1)).setAttribute('position', new BufferAttribute(pos, 3)).setAttribute('normal', new BufferAttribute(nor, 4, true)).setAttribute('color', new BufferAttribute(col, 4, true))); verts += at.size; idx += index.length
    }
  })
  const out = new BatchedMesh(parts.length, verts, idx, mat); out.name = 'backdrop'; out.frustumCulled = out.sortObjects = false; const boxes = parts.map(g => { const id = out.addInstance(out.addGeometry(g)); g.computeBoundingBox(); const { min, max } = g.boundingBox!; return { id, on: true, box: [min.x, min.y, min.z, max.x, max.y, max.z] } }); return { out, boxes }
}
/** The far mountains and suburbs: one static mesh, loaded whole. Built by pipeline/backdrop. */
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ roughness: 1, vertexColors: true })
  // COLOR_0 holds sRGB bytes. Low flat land is one "built-up" colour there (redder than it is green): break it
  // into streets-and-gardens here, and deepen the forest. Noise fades to its average before it gets smaller than a pixel.
  mat.onBeforeCompile = s => {
    s.vertexShader = 'varying vec3 vAt;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvAt = (modelMatrix * vec4(transformed, 1.)).xyz;')
    s.fragmentShader = `varying vec3 vAt;
float hash(vec2 p) { uvec2 q = uvec2(ivec2(p)) * uvec2(1597334673u, 3812015801u); return float((q.x ^ q.y) * 1597334673u) * (1. / 4294967295.); }
float noise(float size, float px) { vec2 p = mat2(.8, .6, -.6, .8) * vAt.xz / size, i = floor(p), f = fract(p); f *= f * (3. - 2. * f);
  float n = mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + 1.), f.x), f.y);
  return mix(n - .5, 0., smoothstep(.3, .9, px / size)); }
` + s.fragmentShader.replace('#include <color_fragment>', `
      float px = length(fwidth(vAt.xz)), fine = noise(34., px), mid = noise(140., px), wide = noise(620., px);
      vec3 raw = pow(vColor.rgb, vec3(2.2));
      float town = smoothstep(-.045, .012, vColor.r - vColor.g) * (1. - smoothstep(250., 450., vAt.y));
      // Stanley Park has the built-up colour in the data (low and flat), but it is forest
      float park = 1. - smoothstep(.9, 1.1, length((vAt.xz - vec2(-1150., -4650.)) / vec2(850., 1250.)));
      town *= 1. - park; raw = mix(raw, vec3(.040, .065, .040), park);
      // a street grid of blocks, each a little different: mostly trees and grey roofs, a few pale flat ones
      vec2 cell = vAt.xz / vec2(190., 95.) + vec2(.35 * wide, 0.);
      float one = mix(hash(floor(cell)) - .5, 0., smoothstep(.25, .8, px / 95.));
      vec2 street = smoothstep(.0, .09, .5 - abs(fract(cell) - .5));
      float road = (1. - street.x * street.y) * (1. - smoothstep(6., 30., px));
      vec3 built = mix(vec3(.038, .082, .046), vec3(.098, .132, .112), clamp(.5 + .7 * one + .5 * mid + .5 * fine + .4 * wide, 0., 1.));
      // roofs: rectangles of about one large lot, more of them in the busier blocks
      vec2 lot = vAt.xz / vec2(38., 24.);
      float roof = mix(step(.80 - .3 * mid, hash(floor(lot))), .2 + .3 * mid, smoothstep(.25, .8, px / 24.));
      built = mix(built, vec3(.22, .235, .225), .75 * roof);
      built = mix(built, vec3(.12, .135, .13), .45 * road);
      vec3 wood = raw * vec3(.62, .80, .74) * (1. + .5 * fine + .45 * mid + .3 * wide);
      // high rock and snow keep their own colour
      wood = mix(wood, raw, smoothstep(.09, .15, raw.g));
      diffuseColor.rgb *= mix(wood, built, town);`)
  }
  let busy = true, look = () => {}, night: (Points<BufferGeometry, ShaderMaterial> | Mesh<InstancedBufferGeometry, ShaderMaterial>)[] = []
  new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync('/tiles/backdrop/backdrop.glb').then(g => {
    const { out, boxes } = blocks(g.scene, mat); ctx.scene.add(out); look = () => { for (const b of boxes) { const on = !hidden(ctx, 'backdrop/' + b.id, b.box); if (on !== b.on) out.setVisibleAt(b.id, b.on = on) } }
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
