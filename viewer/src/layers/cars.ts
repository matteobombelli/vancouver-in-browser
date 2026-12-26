import { BatchedMesh, Vector4, BufferGeometry, Color, DynamicDrawUsage, Euler, Frustum, InstancedBufferAttribute, InstancedMesh, Matrix4, MeshBasicMaterial, MeshStandardMaterial, PerspectiveCamera, PlaneGeometry, Quaternion, Sphere, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { hidden, news, watch } from '../core/hidden'
import { parts, offsets, type Tile } from '../core/parts'
import { quality } from '../core/quality'
import { farModel, model, PAINTS, SHAPE } from '../layers-lib/life/vehicles/cars'
import { material, shadowMaterial, uReach } from '../layers-lib/life/vehicles/paint'
// Parked vehicles from pipeline/cars/pack.py, streamed per source tile; their models and paint are those of the moving ones (layers-lib/life/vehicles). Every model stands on y = 0 with its front along -z, wheels at z = -/+ .31 length.
const HERO = 14, CLOSE = 45, NEAR = 120, FAR = 900, CELL = 100, SLOTS = 700
// most drawn at once, whatever the city holds: cells are filled nearest first, so the farthest are the ones left out
const MOST = 7000, SHADOWS = 4000
interface Car { tile: string; kind: number; model: number; x: number; y: number; z: number; colour: Color; near: Float32Array; far: Float32Array; shadow: Float32Array; dim: number[]; cab: number[] }

const make: LayerFactory = async ctx => {
  type Block = { list: Car[]; box: number[] }
  const cells = new Map<string, Block>(), mine = new Map<string, string[]>()   // cell -> cars, tile -> its cells
  const m = new Matrix4(), e = new Euler(0, 0, 0, 'YXZ'), q = new Quaternion(), v = new Vector3(), s = new Vector3(), size = new Vector3()
  const source = await parts('cars', FAR + 300, head => {
    const off = offsets(head), u = head.units as any, kinds: string[] = u.kind, scale = head.scale as number, yscale = head.yscale as number, pad = head.off as number
    return {
      *add(t: Tile, d: DataView) {
        const keys = new Set<string>()
        for (let i = 0; i < d.byteLength / head.stride; i++) {
          const o = i * head.stride
          const x = t.x + d.getUint16(o + off.x, true) * scale - pad, z = t.z + d.getUint16(o + off.z, true) * scale - pad, y = -10 + t.up + d.getUint16(o + off.y, true) * yscale
          const kc = d.getUint8(o + off.kc), rh = d.getUint8(o + off.rh), kind = kc & 7, name = kinds[kind], shape = SHAPE[name]
          const L = d.getUint8(o + off.length) * u.length, H = SHAPE[name].H * (u.height[0] + (rh & 15) * u.height[1])
          e.set(d.getInt8(o + off.pitch) * u.tilt, -(d.getUint16(o + off.hp, true) & 8191) / 8192 * 2 * Math.PI, -((rh << 24) >> 28) * u.roll); q.setFromEuler(e)
          const mat = (sx: number, sy: number, sz: number, up = 0) => new Float32Array(m.compose(v.set(0, up, 0).applyQuaternion(q).add(s.set(x, y, z)), q, size.set(sx, sy, sz)).elements)
          const artic = name === 'bus' && L > 15, moto = name === 'motorcycle'
          const car: Car = {
            tile: t.name, kind, x, y, z, colour: new Color(PAINTS[u.colour[(kc >> 3) & 7]]),
            model: artic ? kinds.length : kind, near: mat(1, H / shape.H, L / (artic ? 18 : shape.L)), far: mat(1, 1, 1), shadow: mat(shape.W * (moto ? .8 : 1.3), H, L * 1.2, .045),
            dim: [shape.W, H, name === 'truck' ? -shape.belt : shape.belt, L], cab: name === 'bus' ? [-.49, -.485, .49, .495] : name === 'truck' ? [-.49, -.47, .49, .5] : shape.cab,
          }
          const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`; let b = cells.get(key); if (!b) cells.set(key, b = { list: [], box: [1e9, 1e9, 1e9, -1e9, -1e9, -1e9] })
          const r = L * .55; [x - r, y - .5, z - r].forEach((v, k) => { b.box[k] = Math.min(b.box[k], v) }); [x + r, y + H + .3, z + r].forEach((v, k) => { b.box[k + 3] = Math.max(b.box[k + 3], v) }) // it is not made smaller when a tile goes
          b.list.push(car); keys.add(key)
          if (i % 300 === 299) yield
        }
        mine.set(t.name, [...keys])
      },
      drop(t: Tile) {
        for (const key of mine.get(t.name) ?? []) {
          const b = cells.get(key); if (b && (b.list = b.list.filter(c => c.tile !== t.name)).length) continue
          cells.delete(key)
        }
        mine.delete(t.name)
      },
    }
  })
  const kinds: string[] = (source.head.units as any).kind, names = [...kinds, 'artic'], rgba = new Vector4()
  const inst = (g: BufferGeometry, mat: MeshStandardMaterial | MeshBasicMaterial, n: number) => {
    const mesh = new InstancedMesh(g, mat, n); mesh.instanceMatrix.setUsage(DynamicDrawUsage)
    mesh.count = 0; mesh.visible = false; mesh.frustumCulled = false; ctx.scene.add(mesh); return mesh
  }
  const attr = (g: BufferGeometry, name: string, n: number, k: number) => { const a = new InstancedBufferAttribute(new Float32Array(n * k), k); a.setUsage(DynamicDrawUsage); g.setAttribute(name, a); return a }
  // every near model, at arm's length, close and in the middle distance, in one batch: one draw call
  const models = names.map(n => [model(n, 2), model(n, 1), model(n, 0)])
  const batch = new BatchedMesh(SLOTS, models.flat().reduce((n, g) => n + g.attributes.position.count, 0), 0, material(false))
  const ids = models.map(pair => pair.map(g => batch.addGeometry(g)))
  for (let i = 0; i < SLOTS; i++) { batch.addInstance(ids[0][0]); batch.setColorAt(i, rgba); batch.setVisibleAt(i, false) }
  batch.perObjectFrustumCulled = false; batch.sortObjects = false; batch.frustumCulled = false; ctx.scene.add(batch)
  let used = 0
  const fg = farModel(), far = { dim: attr(fg, 'aDim', MOST, 4), cab: attr(fg, 'aCab', MOST, 4), mesh: inst(fg, material(true), MOST) }
  far.mesh.setColorAt(0, new Color())
  const shadows = inst(new PlaneGeometry(1, 1).rotateX(-Math.PI / 2), shadowMaterial(), SHADOWS)
  shadows.renderOrder = 1

  // cell offsets within reach, nearest first
  const span = Math.ceil(FAR / CELL), around: [number, number][] = []
  for (let a = -span; a <= span; a++) for (let b = -span; b <= span; b++) around.push([a, b])
  around.sort((a, b) => a[0] * a[0] + a[1] * a[1] - b[0] * b[0] - b[1] * b[1])
  const frustum = new Frustum(), sphere = new Sphere(), vp = new Matrix4(), lastP = new Vector3(1e9, 0, 0), lastQ = new Quaternion(), look = watch(ctx, 1.5, 1) // the 25 m of slack below allow for far more
  let lastFov = 0, lastKey = '', heard = -1, lastReach = 0
  return {
    name: 'cars',
    busy: source.busy,
    update(_dt, camera) {
      const cam = camera as PerspectiveCamera, p = cam.position, lens = cam.fov * cam.aspect, changed = source.update(camera), k = quality.range, reach = uReach.value = FAR * k; if (!look(changed || reach !== lastReach)) return
      lastReach = reach
      frustum.setFromProjectionMatrix(vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse), cam.coordinateSystem, cam.reversedDepth)
      const ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), list: Block[] = []; let key = ''
      // 25 m of slack, so turning a little before the next refill shows nothing missing. Asked every frame: hidden() forgets what nobody asks for
      for (const [a, b] of around) {
        const c = cells.get(`${ci + a},${cj + b}`); if (!c) continue; const [x0, y0, z0, x1, y1, z1] = c.box
        sphere.center.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); sphere.radius = Math.hypot(x1 - x0, y1 - y0, z1 - z0) / 2 + 25
        const d = Math.hypot(Math.max(x0 - p.x, 0, p.x - x1), Math.max(y0 - p.y, 0, p.y - y1), Math.max(z0 - p.z, 0, p.z - z1)); if (d > reach || !frustum.intersectsSphere(sphere) || d > 30 && hidden(ctx, `cars ${ci + a},${cj + b}`, c.box)) continue
        list.push(c); key += `${ci + a},${cj + b} `
      }
      if (!changed && key === lastKey && heard === news() && p.distanceTo(lastP) < 3 && Math.abs(cam.quaternion.dot(lastQ)) > .9995 && lens === lastFov) return   // refill only when something else is seen
      lastP.copy(p); lastQ.copy(cam.quaternion); lastFov = lens; lastKey = key; heard = news()
      const before = used; used = 0
      far.mesh.count = shadows.count = 0
      for (const { list: some } of list) {
        for (const c of some) {
          sphere.center.set(c.x, c.y + 1, c.z); sphere.radius = 25
          const dist = p.distanceTo(sphere.center); if (dist > reach || !frustum.intersectsSphere(sphere)) continue
          if (dist < NEAR * k && used < SLOTS) {
            const i = used++
            batch.setGeometryIdAt(i, ids[c.model][dist < HERO ? 0 : dist < CLOSE * k ? 1 : 2]); batch.setMatrixAt(i, m.fromArray(c.near)); batch.setVisibleAt(i, true)
            batch.setColorAt(i, rgba.set(c.colour.r, c.colour.g, c.colour.b, 1))
          } else if (kinds[c.kind] !== 'motorcycle' && far.mesh.count < MOST) {
            const i = far.mesh.count++
            far.mesh.instanceMatrix.array.set(c.far, i * 16); c.colour.toArray(far.mesh.instanceColor!.array, i * 3)
            far.dim.array.set(c.dim, i * 4); far.cab.array.set(c.cab, i * 4)
          }
          if (dist < 500 && shadows.count < SHADOWS) shadows.instanceMatrix.array.set(c.shadow, shadows.count++ * 16)
        }
      }
      const send = (mesh: InstancedMesh, ...more: InstancedBufferAttribute[]) => {
        mesh.visible = mesh.count > 0
        for (const a of [mesh.instanceMatrix, mesh.instanceColor, ...more]) if (a) { a.clearUpdateRanges(); a.addUpdateRange(0, Math.max(1, mesh.count) * a.itemSize); a.needsUpdate = true }
      }
      for (let i = used; i < before; i++) batch.setVisibleAt(i, false)
      batch.visible = used > 0
      send(far.mesh, far.dim, far.cab); send(shadows)
    },
  }
}
export default make
