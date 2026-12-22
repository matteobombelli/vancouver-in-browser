import { BoxGeometry, BufferAttribute, BufferGeometry, Color, CylinderGeometry, InstancedBufferAttribute, InstancedBufferGeometry, InstancedMesh, Matrix4, Mesh, MeshStandardMaterial, ShaderMaterial, Vector2, Vector3 } from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { LayerFactory } from '../core/types'
import { DAY, day, share } from '../core/day'
// Overhead wires and their poles from pipeline/wires/pack.py. All wires are one instanced ribbon; poles are instances like furniture.ts.
const CELL = 125, FAR = 450, POLE_FAR = 700
// by wire type: contact, span, hanger, power, telephone, service drop
const WIDTH = [.012, .008, .008, .015, .03, .015]
const COLOUR = [0x584636, 0x3c3f41, 0x3c3f41, 0x35383a, 0x1b1c1d, 0x222324].map(c => new Color(c))

const paint = (g: BufferGeometry, hex: number) => {
  const c = new Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3)
  for (let i = 0; i < n; i++) c.toArray(a, i * 3)
  g.deleteAttribute('uv'); return g.setAttribute('color', new BufferAttribute(a, 3))
}
const box = (c: number, w: number, h: number, d: number, x = 0, y = 0, z = 0) => paint(new BoxGeometry(w, h, d).translate(x, y, z), c)
const tube = (c: number, r0: number, r1: number, y0: number, y1: number, sides = 6, x = 0, z = 0) =>
  paint(new CylinderGeometry(r1, r0, y1 - y0, sides).translate(x, (y0 + y1) / 2, z), c)
const WOODEN = 0x57422f, INSULATOR = 0x6f8f8a, CAN = 0x9aa0a3, STEEL = 0x6d7376
// the wooden pole is modelled 12 m tall with its crossarm across x; the steel one 8 m; a transformer hangs below the arm
const POLES = [
  { h: 12, g: () => mergeGeometries([tube(WOODEN, .17, .11, 0, 12), box(WOODEN, 2.2, .11, .12, 0, 11.93, .14), box(WOODEN, .7, .08, .1, 0, 9.9, .15),
    ...[-.95, 0, .95].map(x => tube(INSULATOR, .05, .03, x ? 11.98 : 12, x ? 12.14 : 12.3, 5, x, x ? .14 : 0))])! },
  { h: 12, g: () => mergeGeometries([tube(CAN, .28, .28, 10.1, 11, 8, .38), tube(0x55595c, .06, .03, 11, 11.2, 5, .38), box(0x3a3d3f, .3, .1, .1, .15, 10.6)])! },
  { h: 8, g: () => mergeGeometries([tube(STEEL, .15, .1, 0, 8), tube(STEEL, .22, .2, 0, .25)])! },
]

const make: LayerFactory = async ctx => {
  const head = await (await fetch('/tiles/wires/wires.json')).json()
  const segCells = new Map<string, number[]>(), poleCells = new Map<string, { kind: number, m: Matrix4 }[]>()
  const cell = (x: number, z: number) => `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`
  for (const [src, t] of Object.entries<any>(head.tiles)) {
    const d = new DataView(await (await fetch(`/tiles/wires/${src}.bin`)).arrayBuffer())
    const at = (o: number) => [0, 1, 2].map(a => t.origin[a] + t.scale * d.getUint16(o + 2 * a, true))
    for (let i = 0; i + 1 < t.vertices; i++) {
      if (!d.getUint8(i * 8 + 7)) continue
      const a = at(i * 8), b = at(i * 8 + 8), key = cell((a[0] + b[0]) / 2, (a[2] + b[2]) / 2)
      let list = segCells.get(key); if (!list) segCells.set(key, list = [])
      list.push(...a, ...b, d.getUint8(i * 8 + 6))
    }
    for (let i = 0; i < t.poles; i++) {
      const o = t.vertices * 8 + i * 10, p = at(o), kind = d.getUint8(o + 6), height = d.getUint8(o + 8) / 10, key = cell(p[0], p[2])
      let list = poleCells.get(key); if (!list) poleCells.set(key, list = [])
      list.push({ kind, m: new Matrix4().makeRotationY(-d.getUint8(o + 7) / 256 * Math.PI * 2).scale(new Vector3(1, height / POLES[kind].h, 1)).setPosition(p[0], p[1], p[2]) })
    }
  }
  const segs = new Map([...segCells].map(([k, v]) => [k, new Float32Array(v)]))
  // the busiest window of cells the camera could ever draw
  const span = (r: number) => Math.ceil(r / CELL)
  const busiest = <T,>(cells: Map<string, T>, r: number, size: (v: T) => number) => {
    const n = span(r), per = new Map<string, number>()
    for (const [key, v] of cells) {
      const c = size(v); if (!c) continue
      const [i, j] = key.split(',').map(Number)
      for (let a = i - n; a <= i + n; a++) for (let b = j - n; b <= j + n; b++) per.set(`${a},${b}`, (per.get(`${a},${b}`) ?? 0) + c)
    }
    return Math.max(0, ...per.values())
  }

  // wires: a camera-facing ribbon per segment, never thinner than 1.1 pixels; a thinner wire is made fainter instead
  const data = new Float32Array(busiest(segs, FAR, v => v.length)), buffer = new InstancedBufferAttribute(new Float32Array(data.length / 7 * 3), 3)
  const to = new InstancedBufferAttribute(new Float32Array(data.length / 7 * 3), 3), type = new InstancedBufferAttribute(new Float32Array(data.length / 7), 1)
  const ribbon = new InstancedBufferGeometry()
  ribbon.setAttribute('position', new BufferAttribute(new Float32Array([0, -1, 0, 1, -1, 0, 1, 1, 0, 0, 1, 0]), 3)); ribbon.setIndex([0, 1, 2, 0, 2, 3])
  ribbon.setAttribute('from', buffer); ribbon.setAttribute('to', to); ribbon.setAttribute('kind', type)
  const view = { value: new Vector2(1600, 900) }
  const wires = new Mesh(ribbon, new ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { ...day.u, view, widths: { value: WIDTH }, colours: { value: COLOUR } },
    vertexShader: DAY + /* glsl */`
      attribute vec3 from, to; attribute float kind; uniform vec2 view; uniform float widths[6]; uniform vec3 colours[6];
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
        vAlpha = max(widths[k] / wide, k == 2 ? .08 : .16) * (1. - smoothstep(${FAR - 100}., ${FAR}., distance(w, cameraPosition)));
        if (k == 2) vAlpha *= 1. - smoothstep(90., 150., -p.z);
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

  const poles = POLES.map((model, k) => {
    const most = busiest(poleCells, POLE_FAR, v => v.filter(p => p.kind === k).length)
    const mat = new MeshStandardMaterial({ vertexColors: true, roughness: .8 })
    mat.onBeforeCompile = s => {   // shrink away to nothing toward the draw distance
      s.vertexShader = s.vertexShader.replace('#include <begin_vertex>',
        `#include <begin_vertex>\ntransformed *= 1. - smoothstep(${POLE_FAR * .75}., ${POLE_FAR}., distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz));`)
    }
    mat.customProgramCacheKey = () => 'wires pole'
    const m = new InstancedMesh(model.g(), share(mat), Math.max(1, most))
    m.count = 0; m.visible = false; m.frustumCulled = false; ctx.scene.add(m); return m
  })

  let last = ''
  return {
    name: 'wires',
    update(_dt, camera) {
      ctx.renderer.getDrawingBufferSize(view.value)
      const p = camera.position, ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), high = p.y > POLE_FAR + 200
      const key = high ? 'high' : `${ci},${cj}`
      if (key === last) return          // refill only when the camera changes cell
      last = key
      let n = 0
      for (const m of poles) m.count = 0
      if (!high) for (let a = -span(POLE_FAR); a <= span(POLE_FAR); a++) for (let b = -span(POLE_FAR); b <= span(POLE_FAR); b++) {
        const k = `${ci + a},${cj + b}`
        for (const put of poleCells.get(k) ?? []) { const m = poles[put.kind]; m.setMatrixAt(m.count++, put.m) }
        const s = Math.max(Math.abs(a), Math.abs(b)) <= span(FAR) && segs.get(k)
        if (s) { data.set(s, n); n += s.length }
      }
      for (let i = 0, j = 0; j < n; i++, j += 7) {
        buffer.array.set([data[j], data[j + 1], data[j + 2]], i * 3); to.array.set([data[j + 3], data[j + 4], data[j + 5]], i * 3); type.array[i] = data[j + 6]
      }
      ribbon.instanceCount = n / 7; wires.visible = n > 0
      buffer.needsUpdate = to.needsUpdate = type.needsUpdate = true
      for (const m of poles) { m.visible = m.count > 0; m.instanceMatrix.needsUpdate = true }
    },
  }
}
export default make
