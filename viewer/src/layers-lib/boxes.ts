import { BufferAttribute, BufferGeometry, InstancedBufferAttribute, InstancedBufferGeometry, InstancedInterleavedBuffer, InterleavedBufferAttribute, Mesh, Sphere, Vector3, type MeshStandardMaterial } from 'three'
import { ORIGIN, type Ctx } from '../core/types'
import { share } from '../core/day'
import { hidden } from '../core/hidden'
import { quality } from '../core/quality'
import type { Cell, Tiles } from '../core/tileset'
// Buildings as boxes of 20 bytes each, from pipeline/buildings/pack.py: houses from where their real roofs end (900 m), everything tall or large from where its blocks end (5 km).
// One draw call per file. They wear the same walls and roofs as the real shapes. A house has a hipped roof up to 1.9 km; with distance it flattens, and when it is a pixel or two it sinks into the ground.
const SIZE = 350, FLAT = [1500, 1900], HOUSES = 4200, SKYLINE = 30000 // metres of range per metre of size; where roofs flatten; files are fetched this near

const SHAPE = /* glsl */`
attribute vec4 aA, aB; attribute vec2 aC; attribute float aShare; // see REC in the pack; aShare: 1 = drawn, 0 = its real shape stands there, between = fading in (+) or out (-)
uniform vec3 uEye; uniform float uReach;
vec3 bP, bN, bWall; vec2 bUv; float bW, bTop;
vec2 pair(float v) { float h = floor(v / 256.); return vec2(v - h * 256., h); }
void box() {
  float s = modelMatrix[0][0], k = modelMatrix[1][1]; vec2 er = pair(aB.x), lw = pair(aB.y) / 16.; lw *= lw;
  float eave = er.x * er.x / 256., rise = er.y * .1, turn = pair(aB.z).x * ${Math.PI / 256};
  vec3 U = vec3(cos(turn), 0., -sin(turn)), V = vec3(U.z, 0., -U.x), at = vec3(modelMatrix[3].x + aA.x * s, aA.z * .01 * k - 50., modelMatrix[3].z + aA.y * s);
  float far = distance(uEye, at), low = 1. - smoothstep(.8, 1., far / (pair(aC.y).x * ${SIZE / 2}. * uReach)), level = smoothstep(${FLAT[0]}., ${FLAT[1]}., far);
  if (aShare == 0. || low <= 0.) { bP = vec3(aA.x, -1e4, aA.y); bN = vec3(0., 1., 0.); return; }
  eave += .5 * rise * level; rise *= 1. - level; bTop = eave;
  vec3 eye = cameraPosition - at;
  vec2 p = position.xy; float half_ = min(lw.y * .5, lw.x * .5 - .1), y = position.z == 0. ? -3. : position.z == 1. ? eave : eave + rise; vec3 n;
  if (normal.z == 0.) { // only the two walls that face the camera: each is turned round when its back would show
    n = U * normal.x + V * normal.y; bW = normal.x != 0. ? lw.y : lw.x; bUv = vec2((normal.x != 0. ? p.y + .5 : .5 - p.x) * bW, y);
    if (dot(n, eye) < 0.) { p = -p; n = -n; }
  } else { // roof
    if (position.z == 2.) p = vec2(sign(p.x) * (lw.x * .5 - half_) / lw.x, 0.);
    n = normalize((U * normal.x + V * normal.y) * rise + vec3(0., normal.x != 0. ? half_ : lw.y * .5, 0.)); if (rise < .01) n = vec3(0., 1., 0.); bW = -1.;
  }
  vec3 d = U * p.x * lw.x + V * p.y * lw.y;
  bP = vec3(aA.x + d.x / s, (at.y + y * low) / k, aA.y + d.z / s); bN = vec3(n.x * s, n.y * k, n.z * s); bWall = n;
  if (bW < 0.) bUv = vec2(bP.x, -bP.z) * s;
}
vec3 c565(float v) { float r = floor(v / 2048.), g = floor((v - r * 2048.) / 32.); return vec3(r / 31., g / 63., (v - r * 2048. - g * 32.) / 31.); }
`
/** Two walls and a roof: position = along the long side, along the short side, 0 foot / 1 eave / 2 ridge; normal = the same two directions, 1 for a roof. */
function shape(hipped: boolean) {
  const p: number[] = [], n: number[] = [], ix: number[] = []
  const face = (normal: number[], ...q: number[][]) => { const k = p.length / 3; for (const v of q) { p.push(...v); n.push(...normal) } ix.push(k, k + 1, k + 2); if (q.length > 3) ix.push(k, k + 2, k + 3) }
  face([1, 0, 0], [.5, -.5, 0], [.5, .5, 0], [.5, .5, 1], [.5, -.5, 1]); face([0, 1, 0], [.5, .5, 0], [-.5, .5, 0], [-.5, .5, 1], [.5, .5, 1])
  const a = [-.5, -.5, 1], b = [.5, -.5, 1], c = [.5, .5, 1], d = [-.5, .5, 1], l = [-.5, 0, 2], r = [.5, 0, 2]
  if (hipped) { face([0, -1, 1], a, b, r, l); face([0, 1, 1], c, d, l, r); face([1, 0, 1], b, c, r); face([-1, 0, 1], d, a, l) } else face([0, 0, 1], a, b, c, d)
  return new BufferGeometry().setAttribute('position', new BufferAttribute(new Float32Array(p), 3)).setAttribute('normal', new BufferAttribute(new Float32Array(n), 3)).setIndex(ix)
}
const STRIDE = 20
interface Lot { x: number; z: number; size: number; tall: boolean; url: string; n: number; names: string[]; box: number[]; wide: boolean /* counts heights in steps of 2.5 cm: something in it stands above 605 m */; state: 'away' | 'coming' | 'here'; mesh?: Mesh; shapes?: InstancedBufferGeometry[]; shares?: InstancedBufferAttribute; upto?: Uint32Array; cell?: Uint8Array; now: string }

export function boxes(ctx: Ctx, tiles: Tiles, facade: () => MeshStandardMaterial) {
  const uEye = { value: new Vector3() }, uReach = { value: 1 }
  /** `fade`: some of the boxes are changing places with their real shapes. */
  const material = (fade: boolean) => {
    const m = facade(), before = m.onBeforeCompile, key = m.customProgramCacheKey()
    m.onBeforeCompile = (s, r) => {
      before.call(m, s, r); Object.assign(s.uniforms, { uEye, uReach })
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + SHAPE + (fade ? 'flat varying float vShare;' : '')).replace('#include <beginnormal_vertex>', 'box(); vec3 objectNormal = bN;')
        .replace('#include <project_vertex>', `transformed = bP; vUv = bUv; vColor = vec4(c565(bW < 0. ? aC.x : aA.w), pair(aC.y).y == 0. ? 1. : pair(aC.y).y / 255.); vPave = vec2(0.); vAlong = vec2(bWall.z, -bWall.x);
{ vec2 look = pair(aB.z), seed = pair(aB.w); float high = floor(look.y / 8.); vFace = vec4(0., bW < 1.8 || bTop < 2.5 ? 0. : bW, bTop, 0.); vEave = vec4(bTop, bTop, bTop, 0.); vKind = vec4(bW < 0. ? 0. : 1., seed.x, high > 0. ? 2.06 + high * .14 : 0., look.y - high * 8.); }
${fade ? 'vShare = aShare;\n' : ''}#include <project_vertex>`)
      if (fade) s.fragmentShader = 'flat varying float vShare;\n' + s.fragmentShader.replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
if (abs(vShare) < 1.) { float at = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))); if (vShare > 0. ? at > vShare : at < 1. + vShare) discard; }`)
    }
    m.customProgramCacheKey = () => `boxes ${fade} ${key}`; return share(m)
  }
  const solid = material(false), mixed = material(true)
  const roofed = shape(true), flat = shape(false), cells = new Map<string, Cell>(), lots: Lot[] = []; let pending = 1, primed = false
  tiles.standIn = true
  const name = (e: number, n: number) => `${e}_${n}`
  fetch('/tiles/buildings/index.json').then(r => r.ok && r.headers.get('content-type')?.includes('json') ? r.json() : { block: 6000, far: {}, tiles: {} }).then(({ block, far, tiles: own, wide = [] }) => {
    const add = (list: Record<string, number>, size: number, tall: boolean, folder: string) => { for (const [k, n] of Object.entries(list)) {
      const [e0, n0] = k.split('_').map(Number), M = size / 500, names: string[] = []
      for (let i = 0; i < M * M; i++) names.push(tall ? name(e0 + i % M * 500, n0 + size - 500 - (i / M | 0) * 500) : name(e0 + i % 3 * 500, n0 + (i / 3 | 0) * 500))
      lots.push({ x: e0 - ORIGIN.e, z: ORIGIN.n - n0 - size, size, tall, url: `/tiles/buildings/${folder}/${k}.bin`, n, names, box: [e0 - ORIGIN.e, 0, ORIGIN.n - n0 - size, e0 - ORIGIN.e + size, 1, ORIGIN.n - n0], wide: tall && wide.includes(k), state: 'away', now: '' })
    } }
    add(far, block, true, 'far'); add(own, 1500, false, 'b')
  }).catch(e => console.error('boxes failed', e)).finally(() => pending--)
  tiles.addEventListener('load-root-tileset', () => { for (const c of tiles.cells) cells.set(c.name, c) })

  function put(l: Lot, b: ArrayBuffer) {
    const data = new InstancedInterleavedBuffer(new Uint16Array(b), STRIDE / 2), raw = new Uint8Array(b); l.n = b.byteLength / STRIDE
    l.shares = new InstancedBufferAttribute(new Int8Array(l.n).fill(127), 1, true); l.cell = new Uint8Array(l.n).map((_, i) => l.tall ? raw[i * STRIDE + 15] : raw[i * STRIDE + 15] & 127); if (!l.tall) l.wide = raw[15] > 127; const k = l.wide ? 2.5 : 1
    l.upto = new Uint32Array(257); for (let i = 0; i < l.n; i++) l.upto[raw[i * STRIDE + 18]]++; for (let s = 255; s >= 0; s--) l.upto[s] += l.upto[s + 1] // upto[s]: how many are at least that big
    l.shapes = [roofed, flat].map(g => { const o = new InstancedBufferGeometry(); o.index = g.index; for (const k in g.attributes) o.setAttribute(k, g.attributes[k]); o.setAttribute('aA', new InterleavedBufferAttribute(data, 4, 0)); o.setAttribute('aB', new InterleavedBufferAttribute(data, 4, 4)); o.setAttribute('aC', new InterleavedBufferAttribute(data, 2, 8)); o.setAttribute('aShare', l.shares!); o.boundingSphere = new Sphere(new Vector3(32767, 60, 32767), l.size * .71 + 150); return o })
    const u = new Uint16Array(b), low = [], high = []; for (let i = 0; i < l.n; i++) { const y = u[i * 10 + 2] / 100 * k - 50; low.push(y); high.push(y + raw[i * STRIDE + 8] ** 2 / 256 + raw[i * STRIDE + 9] / 10) }
    l.box[1] = low.reduce((a, b) => Math.min(a, b)) - 3; l.box[4] = high.reduce((a, b) => Math.max(a, b)) + 1
    if (l.wide) for (const g of l.shapes) g.boundingSphere!.set(new Vector3(32767, (l.box[1] + l.box[4]) / 2 / k, 32767), (l.size * .71 + 150 + (l.box[4] - l.box[1]) / 2) / k) // the mesh is stretched by k
    const m = l.mesh = new Mesh(l.shapes[0], solid); m.name = 'boxes'; m.position.set(l.x, 0, l.z); m.scale.set(l.size / 65535, k, l.size / 65535); m.updateMatrix(); m.matrixAutoUpdate = false
    if (!primed) { primed = true; const o = new Mesh(l.shapes[0], mixed); o.visible = false; tiles.group.add(o) } // for core/warm.ts
    m.receiveShadow = true; m.raycast = () => {}; tiles.group.add(m); l.state = 'here'; l.now = ''
  }
  let version = -1
  /** How much of a leaf stands there in real shapes, 0..1; negative: they are coming. All levels for the tall, the finest for houses. */
  const real = (c: Cell | undefined, tall: boolean) => {
    if (!c) return 0
    const is = (f: { uri: string } | undefined) => !!f && (tall || f.uri[0] === '0'), a = is(c.shown), b = is(c.old), at = c.fade?.at ?? 1
    return a === b || !c.fade ? +a : a ? -at : 1 - at
  }
  return {
    busy: () => pending > 0,
    update() {
      const p = ctx.camera.position, k = quality.range; uEye.value.copy(p); uReach.value = k; const moved = version !== tiles.version; version = tiles.version
      for (const l of lots) {
        const d = Math.hypot(Math.max(l.x - p.x, 0, p.x - l.x - l.size), Math.max(l.z - p.z, 0, p.z - l.z - l.size), Math.max(p.y - 150, 0)), reach = l.tall ? SKYLINE : HOUSES
        if (l.state === 'away') { if (d < reach && pending < 9) { l.state = 'coming'; pending++; fetch(l.url).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.arrayBuffer() }).then(b => put(l, b)).catch(e => console.error('boxes failed', l.url, e)).finally(() => pending--) } continue }
        if (l.state !== 'here') continue
        const m = l.mesh!
        if (d > reach + 1500) { m.removeFromParent(); for (const g of l.shapes!) g.dispose(); l.state = 'away'; l.mesh = l.shapes = l.shares = undefined; continue }
        const n = l.upto![Math.min(256, Math.ceil(d / (SIZE / 2) / k))]; m.visible = n > 0; if (!n) continue
        const g = l.shapes![d > FLAT[1] || l.tall ? 1 : 0]; g.instanceCount = n; m.geometry = g
        if (l.now && !moved) { m.visible = m.userData.any && !hidden(ctx, l.url, l.box); continue }
        const now = l.names.map(x => { const r = real(cells.get(x), l.tall); return r === 0 ? 127 : r === 1 ? 0 : r > 0 ? Math.max(1, Math.round((1 - r) * 126)) : -Math.max(1, Math.round((1 + r) * 126)) }), key = now.join()
        if (key !== l.now) { l.now = key; const a = l.shares!.array; for (let i = 0; i < l.n; i++) a[i] = now[l.cell![i]]; l.shares!.needsUpdate = true; m.material = now.some(x => x && x !== 127) ? mixed : solid; m.userData.any = now.some(x => x) }
        m.visible = m.userData.any && !hidden(ctx, l.url, l.box)
      }
    },
  }
}
