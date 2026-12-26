import { BufferAttribute, Color, Frustum, InstancedBufferAttribute, InstancedBufferGeometry, Matrix4, Mesh, ShaderMaterial, Vector2, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { AIR, airUniforms, DAY, day } from '../core/day'
import { hidden, news, sees, watch } from '../core/hidden'
import { parts, type Tile } from '../core/parts'
import { quality } from '../core/quality'
import { kit } from '../layers-lib/things/kit'
import { POLES } from '../layers-lib/things/models'
// Overhead wires and their poles from pipeline/wires/pack.py. All wires are one instanced ribbon; the poles come from the same kit as furniture.ts.
const CELL = 125, FAR = 450
const MOST = 50000                                 // segments; the farthest are left out
const PIECES = 6                                   // a hanging span is drawn as this many straight pieces
// by wire type: contact, span, hanger, power, telephone, service drop
const WIDTH = [.012, .008, .008, .015, .03, .015]
const COLOUR = [0x584636, 0x3c3f41, 0x3c3f41, 0x35383a, 0x1b1c1d, 0x222324].map(c => new Color(c))

/** The packs' heights are of poles modelled this tall (layers-lib/things/models.ts): wooden pole, transformer, steel pole. */
const KIND = ['wood', 'can', 'steel'] as const, TALL = [12, 12, 8]

const make: LayerFactory = async ctx => {
  interface Cell { from: Float32Array; to: Float32Array; type: Float32Array; box: number[]; key: string }
  const poles = kit(ctx, 'wires', POLES), cells = new Map<string, Map<string, Cell>>()   // cell -> tile -> what that tile has there
  let version = 0, scale = 0, pad = 0

  function* add(tile: Tile, d: DataView) {
    const own = tile.own as { vertices: number, poles: number }, mine = new Map<string, { from: number[], to: number[], type: number[] }>()
    const origin = [tile.x - pad, -10, tile.z - pad]
    const at = (o: number) => [0, 1, 2].map(a => origin[a] + scale * d.getUint16(o + 2 * a, true))
    const cell = (x: number, z: number) => {
      const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`
      let c = mine.get(key); if (!c) mine.set(key, c = { from: [], to: [], type: [] })
      return c
    }
    for (let i = 0; i + 1 < own.vertices; i++) {
      const next = d.getUint8(i * 8 + 7); if (!next) continue
      const a = at(i * 8), b = at(i * 8 + 8), c = cell((a[0] + b[0]) / 2, (a[2] + b[2]) / 2), type = d.getUint8(i * 8 + 6)
      const n = next > 1 ? PIECES : 1, sag = (next - 1) / 100
      for (let k = 0; k < n; k++) for (const [list, u] of [[c.from, k / n], [c.to, (k + 1) / n]] as const)
        list.push(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u - 4 * u * (1 - u) * sag, a[2] + (b[2] - a[2]) * u)
      for (let k = 0; k < n; k++) c.type.push(type)
      if (i % 200 === 199) yield
    }
    for (let i = 0; i < own.poles; i++) {
      const o = own.vertices * 8 + i * 10, p = at(o), kind = d.getUint8(o + 6), height = d.getUint8(o + 8) / 10
      poles.put(KIND[kind], new Matrix4().makeRotationY(-d.getUint8(o + 7) / 256 * Math.PI * 2).scale(new Vector3(1, height / TALL[kind], 1)).setPosition(p[0], p[1], p[2]))
      if (i % 200 === 199) yield
    }
    poles.done(tile.name)
    for (const [key, c] of mine) {
      let list = cells.get(key); if (!list) cells.set(key, list = new Map())
      const box = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9]; for (const l of [c.from, c.to]) for (let i = 0; i < l.length; i++) { box[i % 3] = Math.min(box[i % 3], l[i] - .5); box[i % 3 + 3] = Math.max(box[i % 3 + 3], l[i] + .5) }
      list.set(tile.name, { from: new Float32Array(c.from), to: new Float32Array(c.to), type: new Float32Array(c.type), box, key: `wires ${tile.name} ${key}` })
      version++
      yield
    }
  }
  const stream = await parts('wires', 820, head => {
    scale = head.scale; pad = head.pad
    return { add, drop: tile => { poles.drop(tile.name); for (const [key, c] of cells) { c.delete(tile.name); if (!c.size) cells.delete(key) } version++ } }
  })
  // wires: a camera-facing ribbon per segment, never thinner than 1.1 pixels; a thinner wire is made fainter instead
  const buffer = new InstancedBufferAttribute(new Float32Array(MOST * 3), 3)
  const to = new InstancedBufferAttribute(new Float32Array(MOST * 3), 3), type = new InstancedBufferAttribute(new Float32Array(MOST), 1)
  const ribbon = new InstancedBufferGeometry()
  ribbon.setAttribute('position', new BufferAttribute(new Float32Array([0, -1, 0, 1, -1, 0, 1, 1, 0, 0, 1, 0]), 3)); ribbon.setIndex([0, 1, 2, 0, 2, 3])
  ribbon.setAttribute('from', buffer); ribbon.setAttribute('to', to); ribbon.setAttribute('kind', type)
  const view = { value: new Vector2(1600, 900) }, uFar = { value: FAR }
  const wires = new Mesh(ribbon, new ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { ...day.u, ...airUniforms, view, uFar, widths: { value: WIDTH }, colours: { value: COLOUR } },
    vertexShader: DAY + AIR + /* glsl */`
      attribute vec3 from, to; attribute float kind; uniform vec2 view; uniform float uFar; uniform float widths[6]; uniform vec3 colours[6];
      varying vec3 vColour; varying float vAlpha, vAcross, vHalf;
      void main() {
        vec3 a = (viewMatrix * vec4(from, 1.)).xyz, b = (viewMatrix * vec4(to, 1.)).xyz;
        if (a.z > -1. && b.z > -1.) { gl_Position = vec4(0., 0., 2., 1.); return; }        // wholly behind
        if (a.z > -1.) a = mix(a, b, (a.z + 1.) / (a.z - b.z)); else if (b.z > -1.) b = mix(b, a, (b.z + 1.) / (b.z - a.z));
        vec3 p = mix(a, b, position.x), side = normalize(cross(b - a, p));
        int k = int(kind + .5);
        float px = -p.z * 2. / (projectionMatrix[1][1] * view.y), wide = max(widths[k], 1.1 * px);
        vHalf = wide / px * .5; vAcross = position.y * (vHalf + .5);
        p += side * vAcross * px;
        vec3 w = mix(from, to, position.x);
        vAlpha = max(widths[k] / wide, k == 2 ? .08 : .16) * (1. - smoothstep(uFar - 100., uFar, distance(w, cameraPosition)));
        if (k == 2) vAlpha *= 1. - smoothstep(90., 150., -p.z);
        if (uAir.w > 0.) vAlpha *= exp(-airLoss(w - cameraPosition)); // fog
        vColour = colours[k] * (mix(1., .08, uDayNight) + lampLight(w));
        gl_Position = projectionMatrix * vec4(p, 1.);
      }`,
    fragmentShader: /* glsl */`
      varying vec3 vColour; varying float vAlpha, vAcross, vHalf;
      void main() {
        float a = vAlpha * clamp(vHalf + .5 - abs(vAcross), 0., 1.);
        if (a < .01) discard;
        gl_FragColor = vec4(vColour, a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  }))
  wires.frustumCulled = false; wires.visible = false; ctx.scene.add(wires)

  const look = watch(ctx, 1.5, 1); let seen = -1, range = 0, last = '', heard = -1; const frustum = new Frustum(), vp = new Matrix4(), wide = [0, 0, 0, 0, 0, 0]
  const used = (a: InstancedBufferAttribute, n: number) => { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true }
  return {
    name: 'wires',
    busy: stream.busy,
    update(_dt, camera) {
      stream.update(camera); poles.update(camera)
      ctx.renderer.getDrawingBufferSize(view.value)
      const p = camera.position, reach = uFar.value = FAR * quality.range, near: [number, Cell][] = []; if (!look(version !== seen || reach !== range)) return
      seen = version; range = reach
      for (const l of cells.values()) for (const c of l.values()) { const b = c.box, d = Math.hypot(Math.max(b[0] - p.x, 0, p.x - b[3]), Math.max(b[1] - p.y, 0, p.y - b[4]), Math.max(b[2] - p.z, 0, p.z - b[5])); if (d < reach) near.push([d, c]) }
      frustum.setFromProjectionMatrix(vp.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse), camera.coordinateSystem, camera.reversedDepth)
      const list = near.filter(([d, c]) => { const s = 3 + d * .06; for (let i = 0; i < 6; i++) wide[i] = c.box[i] + (i < 3 ? -s : s); return d < 5 || sees(frustum, wide) && !(d > 30 && hidden(ctx, c.key, c.box)) }).sort((a, b) => a[0] - b[0])
      const key = `${version} ` + list.map(l => l[1].key).join()
      if (key === last && heard === news()) return          // refilled only when other squares are seen
      last = key; heard = news(); let n = 0
      for (const [, c] of list) { const k = c.type.length; if (n + k > MOST) break; buffer.array.set(c.from, n * 3); to.array.set(c.to, n * 3); type.array.set(c.type, n); n += k }
      ribbon.instanceCount = n; wires.visible = n > 0
      if (n) { used(buffer, n); used(to, n); used(type, n) }
    },
  }
}
export default make
