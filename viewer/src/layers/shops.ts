import { BoxGeometry, BufferAttribute, BufferGeometry, Color, CylinderGeometry, DataTexture, DoubleSide, Euler, Group, InstancedBufferAttribute, InstancedMesh, Matrix4, MeshStandardMaterial,
  PlaneGeometry, Quaternion, RedFormat, TextureLoader, Vector2, Vector3, type Texture, type WebGLProgramParametersWithUniforms } from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { LayerFactory } from '../core/types'
import { toWorld } from '../core/types'
import { day, share } from '../core/day'
// Shopfronts from pipeline/shops/pack.py: one record per part, five instanced meshes a tile, refilled by 250 m cell.
const CELL = 250, FAR = 400
const BOX = 0, AWNING = 1, GLASS = 2, TEXT = 3

const awning = () => {                                  // unit sheet: high at the wall (y 1, z 0), low at the front (y 0, z 1), closed sides
  const g = new BufferGeometry(), a = [-.5, 1, 0], b = [.5, 1, 0], c = [.5, 0, 1], d = [-.5, 0, 1], e = [-.5, 0, 0], f = [.5, 0, 0]
  g.setAttribute('position', new BufferAttribute(new Float32Array([a, d, c, a, c, b, e, d, a, f, b, c].flat()), 3)); g.computeVertexNormals(); return g
}
const cafe = () => {                                    // a round table and two chairs
  const box = (w: number, h: number, d: number, x: number, y: number) => new BoxGeometry(w, h, d).translate(x, y, 0)
  const parts: BufferGeometry[] = [new CylinderGeometry(.33, .33, .03, 10).translate(0, .73, 0), new CylinderGeometry(.03, .03, .72, 5).translate(0, .36, 0), new CylinderGeometry(.2, .22, .03, 8).translate(0, .015, 0)]
  for (const s of [-1, 1]) {
    parts.push(box(.4, .04, .4, s * .55, .45), box(.04, .42, .4, s * .73, .68))
    for (const i of [-.16, .16]) for (const k of [-.16, .16]) parts.push(new BoxGeometry(.025, .44, .025).translate(s * .55 + i, .22, k))
  }
  return mergeGeometries(parts)!
}

const px = { value: .001 }                              // metres per screen pixel, one metre away
function material(kind: number, atlas: Texture | null, cap: number) {
  const m = new MeshStandardMaterial({ roughness: kind === GLASS ? .05 : .65 })
  if (kind === GLASS) Object.assign(m, { transparent: true, opacity: .38, depthWrite: false })
  if (kind === AWNING) m.side = DoubleSide
  if (kind === TEXT) m.alphaToCoverage = true
  m.onBeforeCompile = (s: WebGLProgramParametersWithUniforms) => {
    s.uniforms.uPx = px; s.uniforms.uText = { value: atlas }
    s.vertexShader = `attribute float aGlow, aFar; varying float vGlow, vShow, vStripe; uniform float uPx;
${kind === TEXT ? 'attribute vec4 aRect; varying vec2 vText;' : ''}
` + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
{ float far = distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz);
  vGlow = aGlow; vStripe = -1.;
  ${kind === AWNING ? 'if (aGlow > .0) { vGlow = 0.; vStripe = (position.x + .5) * length(instanceMatrix[0].xyz) / .5; }' : ''}
  ${kind === TEXT ? `vText = aRect.xy + vec2(uv.x, 1. - uv.y) * aRect.zw;
  vShow = smoothstep(1.8, 3., length(instanceMatrix[1].xyz) * ${cap.toFixed(3)} / (far * uPx)) * (1. - smoothstep(${FAR * .75}., ${FAR}., far));
  transformed *= step(.001, vShow);` : 'vShow = 1.; transformed *= 1. - smoothstep(aFar * .75, aFar, far);'} }`)
    s.fragmentShader = `varying float vGlow, vShow, vStripe;
${kind === TEXT ? 'uniform sampler2D uText; varying vec2 vText;' : ''}
` + s.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
${kind === TEXT ? `{ float d = texture2D(uText, vText / vec2(textureSize(uText, 0))).r, w = clamp(fwidth(d) * .7, .01, .45);
  diffuseColor.a = smoothstep(.5 - w, .5 + w, d) * vShow; if (diffuseColor.a < .03) discard; }` : ''}
${kind === AWNING ? 'if (vStripe >= 0.) { float w = fwidth(vStripe); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.72, .68, .58), mix(smoothstep(.5 - w, .5 + w, abs(fract(vStripe) - .5) * 2.), .5, smoothstep(.3, .7, w))); }' : ''}`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * vGlow * uDayNight;')
  }
  m.customProgramCacheKey = () => 'shops' + kind
  return share(m)
}

interface Put { kind: number; m: Matrix4; colour: Color; glow: number; far: number; rect: number[] }
const make: LayerFactory = async ctx => {
  const head = await fetch('/tiles/shops/shops.json').then(r => r.json())
  const shapes = [new BoxGeometry(), awning(), new BoxGeometry(), new PlaneGeometry(), cafe()]
  let pending = 0
  const build = (shape: BufferGeometry, kind: number, n: number, atlas: Texture) => {
    const g = shape.clone()
    for (const [a, k] of [['aGlow', 1], ['aFar', 1], ['aRect', 4]] as const) g.setAttribute(a, new InstancedBufferAttribute(new Float32Array(n * k), k))
    const m = new InstancedMesh(g, material(kind, atlas, head.cap), n)
    m.setColorAt(0, new Color()); m.count = 0; m.visible = false; m.frustumCulled = false; m.receiveShadow = kind !== GLASS; m.castShadow = kind === AWNING; return m
  }
  // one hidden sign of each kind from the start: shops arrive in mid-flight, and their shaders must be ready by then (core/warm.ts)
  const blank = new DataTexture(new Uint8Array(1), 1, 1, RedFormat); blank.needsUpdate = true
  shapes.forEach((shape, kind) => ctx.scene.add(build(shape, kind, 1, blank)))
  async function load(name: string) {
    pending++
    const [buf, atlas] = await Promise.all([fetch(`/tiles/shops/${name}.bin`).then(r => r.arrayBuffer()), new TextureLoader().loadAsync(`/tiles/shops/${name}.png`)])
    Object.assign(atlas, { format: RedFormat, flipY: false, anisotropy: 8 })
    const d = new DataView(buf), cells = new Map<string, Put[]>(), q = new Quaternion(), e = new Euler(), most = [0, 0, 0, 0, 0]
    for (let o = 0; o < d.byteLength; o += head.stride) {
      const f = (i: number) => d.getFloat32(o + i, true), u = (i: number) => d.getUint16(o + i, true), b = (i: number) => d.getUint8(o + i)
      const pos = new Vector3(f(0), f(4), f(8)), size = new Vector3(u(12) / 1000, u(14) / 1000, u(16) / 1000), kind = b(23)
      const p: Put = { kind, m: new Matrix4().compose(pos, q.setFromEuler(e.set(0, u(18) / 65536 * Math.PI * 2, 0)), size.clone().setZ(size.z || 1)),
        colour: new Color().setRGB(b(20) / 255, b(21) / 255, b(22) / 255, 'srgb'), glow: b(24) / 100,
        far: kind === 4 ? 150 : Math.min(FAR, Math.max(60, Math.max(size.x, size.y, size.z) * 250)), rect: [u(25), u(27), u(29), u(31)] }
      const key = `${Math.floor(pos.x / CELL)},${Math.floor(pos.z / CELL)}`; let list = cells.get(key); if (!list) cells.set(key, list = []); list.push(p); most[kind]++
    }
    const group = new Group(), meshes = shapes.map((shape, kind) => {
      if (!most[kind]) return null
      const m = build(shape, kind, most[kind], atlas); group.add(m); return m
    })
    ctx.scene.add(group); pending--
    let last = ''
    return (p: Vector3) => {
      const ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), high = p.y > FAR + 150, key = high ? 'high' : `${ci},${cj}`
      if (key === last) return
      last = key; const count = [0, 0, 0, 0, 0], n = Math.ceil(FAR / CELL)
      if (!high) for (let a = -n; a <= n; a++) for (let b = -n; b <= n; b++) for (const put of cells.get(`${ci + a},${cj + b}`) ?? []) {
        const m = meshes[put.kind]!, i = count[put.kind]++, g = m.geometry
        m.setMatrixAt(i, put.m); m.setColorAt(i, put.colour)
        g.attributes.aGlow.setX(i, put.glow); g.attributes.aFar.setX(i, put.far); if (put.kind === TEXT) g.attributes.aRect.setXYZW(i, ...put.rect as [number, number, number, number])
      }
      meshes.forEach((m, k) => {
        if (!m) return
        m.count = count[k]; m.visible = m.count > 0; m.instanceMatrix.needsUpdate = m.instanceColor!.needsUpdate = true
        for (const a of ['aGlow', 'aFar', 'aRect']) m.geometry.attributes[a].needsUpdate = true
      })
      day.shadows++
    }
  }
  // a tile's 1.5 km square is fetched when the camera first comes within reach of it
  const tiles = (head.tiles as string[]).map(name => { const [e, n] = name.split('_').map(Number), w = toWorld(e, n); return { name, x: w.x + 750, z: w.z - 750, fill: null as null | ((p: Vector3) => void), asked: false } })
  const size = new Vector2()
  return {
    name: 'shops', busy: () => pending > 0,
    update(_dt, camera) {
      px.value = 2 / (camera.projectionMatrix.elements[5] * ctx.renderer.getDrawingBufferSize(size).y)
      const p = camera.position
      for (const t of tiles) {
        if (!t.asked && Math.max(Math.abs(p.x - t.x), Math.abs(p.z - t.z)) < 750 + FAR) { t.asked = true; load(t.name).then(f => t.fill = f, err => console.error('shops failed', t.name, err)) }
        t.fill?.(p)
      }
    },
  }
}
export default make
