import { BoxGeometry, BufferAttribute, BufferGeometry, Color, CylinderGeometry, InstancedMesh, Matrix4, MeshStandardMaterial, TorusGeometry, Vector3 } from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { LayerFactory } from '../core/types'
import { share } from '../core/day'
// Street furniture from pipeline/furniture/pack.py. Every model stands at the origin with its front (or arm) along -z.
const CELL = 250, FAR = 700, NEAR = 250
const paint = (g: BufferGeometry, hex: number) => {
  const c = new Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3)
  for (let i = 0; i < n; i++) c.toArray(a, i * 3)
  g.deleteAttribute('uv'); return g.setAttribute('color', new BufferAttribute(a, 3))
}
const box = (c: number, w: number, h: number, d: number, x = 0, y = 0, z = 0) => paint(new BoxGeometry(w, h, d).translate(x, y, z), c)
/** Upright tapered tube from y0 to y1. */
const tube = (c: number, r0: number, r1: number, y0: number, y1: number, sides = 6, x = 0, z = 0) =>
  paint(new CylinderGeometry(r1, r0, y1 - y0, sides).translate(x, (y0 + y1) / 2, z), c)
const join = (...g: BufferGeometry[]) => mergeGeometries(g)!
const STEEL = 0x8b9093, DARK = 0x1f2422, RED = 0xb3201b
const CAPS = [RED, 0x1f5fc4, 0x2c8a3a, 0xe8c21c, RED, 0xdfe6f2].map(c => new Color(c))

// Reference sizes: lamps are modelled 9 m tall, posts 4.5 m, signal poles 6.5 m; arms are 1 m long and stretched.
const MODELS = {
  lamp: { r: FAR, g: () => join(tube(STEEL, .15, .09, 0, 8.7), box(STEEL, .09, .09, 1.9, 0, 8.72, -.92), box(STEEL, .34, .17, .7, 0, 8.76, -2.1), box(0xf3ecd2, .24, .06, .42, 0, 8.65, -2.15)) },
  post: { r: FAR, g: () => join(tube(DARK, .2, .14, 0, .7), tube(DARK, .08, .06, .7, 3.9), tube(0xf6e7b6, .14, .28, 3.9, 4.35), tube(DARK, .34, .03, 4.35, 4.6)) },
  signalPole: { r: FAR, g: () => join(tube(STEEL, .2, .13, 0, 6.5), box(DARK, .3, .42, .3, 0, 2.9, .22)) },
  arm: { r: FAR, g: () => box(STEEL, .14, .14, 1, 0, 0, -.5) },
  // heads hang from the arm and face the approaching traffic (-x, to the side of the arm)
  head: { r: FAR, g: () => join(box(0xd9a514, .18, 1.12, .48), box(DARK, .08, .98, .36, -.08), box(RED, .04, .24, .24, -.12, .32), box(0x6b4c0c, .04, .24, .24, -.12), box(0x0d4a2a, .04, .24, .24, -.12, -.32)) },
  beacon: { r: FAR, g: () => join(tube(STEEL, .08, .07, 0, 3), box(0xd8e021, .75, .75, .06, 0, 2.6, -.1), box(0xe59a12, .5, .16, .12, 0, 2.05, -.1)) },
  hydrant: { r: NEAR, g: () => join(tube(RED, .21, .21, 0, .08, 8), tube(RED, .14, .13, .08, .55, 8), box(RED, .46, .12, .12, 0, .42), tube(RED, .17, .17, .55, .62, 8)) },
  cap: { r: NEAR, g: () => join(tube(0xffffff, .14, .04, .62, .76, 8), box(0xffffff, .09, .15, .15, .26, .42), box(0xffffff, .09, .15, .15, -.26, .42), box(0xffffff, .19, .19, .1, 0, .38, -.17)) },
  bench: { r: NEAR, g: () => join(box(0x7a5a38, 1.7, .08, .48, 0, .45), box(0x7a5a38, 1.7, .36, .06, 0, .74, .24), box(DARK, .08, .45, .46, .72, .22), box(DARK, .08, .45, .46, -.72, .22)) },
  bus_stop: { r: NEAR * 1.6, g: () => join(tube(STEEL, .045, .045, 0, 2.7), box(0x0a4f9e, .42, .55, .05, 0, 2.4), box(0xf2f2f2, .36, .14, .07, 0, 2.55)) },
  waste_basket: { r: NEAR, g: () => join(tube(0x2e3b34, .27, .31, 0, .9, 8), tube(DARK, .33, .2, .9, 1.02, 8)) },
  bicycle_parking: { r: NEAR, g: () => paint(new TorusGeometry(.4, .03, 4, 8, Math.PI).translate(0, .45, 0), STEEL) },
  bollard: { r: NEAR, g: () => join(tube(DARK, .08, .08, 0, .85), tube(0xd8d8d0, .09, .06, .85, .95)) },
  post_box: { r: NEAR, g: () => join(box(RED, .55, .95, .5, 0, .7), box(DARK, .5, .22, .45, 0, .11), box(DARK, .34, .05, .02, 0, 1.02, -.26)) },
}
type Name = keyof typeof MODELS
interface Put { name: Name; m: Matrix4; colour?: Color }

const make: LayerFactory = async ctx => {
  const h = await (await fetch('/tiles/furniture/furniture.json')).json()
  const d = new DataView(await (await fetch('/tiles/furniture/' + h.file)).arrayBuffer())
  const off: Record<string, number> = Object.fromEntries(h.fields.map((f: [string, string, number]) => [f[0], f[2]]))
  const kinds: string[] = h.units.kind
  // cell key -> the things standing in it
  const cells = new Map<string, Put[]>(), turn = new Matrix4(), v = new Vector3()
  for (let i = 0; i < h.count; i++) {
    const o = i * h.stride, at = (k: 'x' | 'y' | 'z', a: number) => h.origin[a] + h.scale * d.getInt32(o + off[k], true)
    const x = at('x', 0), y = at('y', 1), z = at('z', 2), kind = kinds[d.getUint8(o + off.kind)]
    const yaw = -d.getUint8(o + off.heading) / 256 * Math.PI * 2, height = d.getUint8(o + off.height) * h.units.height, seed = d.getUint8(o + off.seed)
    const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`; let list = cells.get(key); if (!list) cells.set(key, list = [])
    turn.makeRotationY(yaw)
    const put = (name: Name, sy = 1, sz = 1, fwd = 0, up = 0, colour?: Color) => {
      v.set(0, up, -fwd).applyMatrix4(turn)
      list.push({ name, colour, m: new Matrix4().makeRotationY(yaw).scale(new Vector3(1, sy, sz)).setPosition(x + v.x, y + v.y, z + v.z) })
    }
    if (kind === 'lamp') put('lamp', height / 9)
    else if (kind === 'post') put('post', height / 4.5)
    else if (kind === 'signal') {
      const arm = seed * .1
      put('signalPole', height / 6.5); put('arm', 1, arm, 0, height - .25)
      put('head', 1, 1, arm - .3, height - .7); if (arm > 5) put('head', 1, 1, arm * .55, height - .7)
      put('head', 1, 1, .3, 3.6)
    } else if (kind === 'hydrant') { put('hydrant'); put('cap', 1, 1, 0, 0, CAPS[seed] ?? CAPS[0]) }
    else put(kind as Name)
  }
  const meshes = {} as Record<Name, InstancedMesh>, most = {} as Record<Name, number>
  // capacity: the busiest window of cells the camera could ever draw
  const span = (r: number) => Math.ceil(r / CELL)
  for (const name of Object.keys(MODELS) as Name[]) {
    const n = span(MODELS[name].r), per = new Map<string, number>()
    for (const [key, list] of cells) {
      const c = list.filter(p => p.name === name).length; if (!c) continue
      const [i, j] = key.split(',').map(Number)
      for (let a = i - n; a <= i + n; a++) for (let b = j - n; b <= j + n; b++) per.set(`${a},${b}`, (per.get(`${a},${b}`) ?? 0) + c)
    }
    most[name] = Math.max(0, ...per.values())
    if (!most[name]) continue
    const R = MODELS[name].r.toFixed(1), mat = new MeshStandardMaterial({ vertexColors: true, roughness: .7 })
    mat.onBeforeCompile = s => {   // shrink away to nothing toward the draw distance
      s.vertexShader = s.vertexShader.replace('#include <begin_vertex>',
        `#include <begin_vertex>\ntransformed *= 1. - smoothstep(${R} * .75, ${R}, distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz));`)
    }
    mat.customProgramCacheKey = () => 'furniture' + R
    const m = meshes[name] = new InstancedMesh(MODELS[name].g(), share(mat), most[name])
    if (name === 'cap') m.setColorAt(0, CAPS[0])
    m.count = 0; m.visible = false; m.frustumCulled = false; ctx.scene.add(m)
  }
  let last = ''
  return {
    name: 'furniture',
    update(_dt, camera) {
      const p = camera.position, ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), high = p.y > FAR + 250
      const key = high ? 'high' : `${ci},${cj}`
      if (key === last) return          // refill only when the camera changes cell
      last = key
      for (const m of Object.values(meshes)) m.count = 0
      if (!high) for (let a = -span(FAR); a <= span(FAR); a++) for (let b = -span(FAR); b <= span(FAR); b++) {
        for (const put of cells.get(`${ci + a},${cj + b}`) ?? []) {
          if (Math.max(Math.abs(a), Math.abs(b)) > span(MODELS[put.name].r)) continue
          const m = meshes[put.name]; m.setMatrixAt(m.count, put.m); if (put.colour) m.setColorAt(m.count, put.colour); m.count++
        }
      }
      for (const m of Object.values(meshes)) {
        m.visible = m.count > 0; m.instanceMatrix.needsUpdate = true; if (m.instanceColor) m.instanceColor.needsUpdate = true
      }
    },
  }
}
export default make
