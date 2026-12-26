import { Box3, BoxGeometry, BufferAttribute, BufferGeometry, Color, DynamicDrawUsage, Frustum, InstancedBufferAttribute, InstancedMesh, Matrix4, type Material, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { day } from '../core/day'
import { around, hidden, watch } from '../core/hidden'
import { fittingMaterial, RAIL, WHAT } from '../layers-lib/fittings'
import { offsets, parts, type Tile } from '../core/parts'
// Balconies from pipeline/balconies/pack.py. Three instanced meshes: slabs, rails (glass, pickets or concrete), and near by a few chairs and plants.
// Cells of 250 m are refilled into them: everything within NEAR (so the shadows are whole), farther out only what the camera sees.
// Tiles come and go with core/parts.ts; the meshes have a fixed size and the farthest cells are left out when they are full.
const CELL = 250, NEAR = 320, FAR = 900, STUFF = 130, MOST = 30000, THINGS = 4000, SLAB = .2
const LEFT = 1, RIGHT = 2

/** Only the three faces that can show: the front, the side nearer the eye, and the bottom or the top. As it stands here (right side, bottom) it casts the shadow: that is drawn from the faces turned away from the sun. */
function slabGeometry() {
  const g = new BufferGeometry(), y = -SLAB, z0 = -.02, z1 = 1
  g.setAttribute('position', new BufferAttribute(new Float32Array([-.5, y, z1, .5, y, z1, .5, 0, z1, -.5, 0, z1, .5, y, z1, .5, y, z0, .5, 0, z0, .5, 0, z1, .5, y, z1, -.5, y, z1, -.5, y, z0, .5, y, z0]), 3))
  g.setAttribute('normal', new BufferAttribute(new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1, 0]), 3))
  return g.setIndex([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7, 8, 9, 10, 8, 10, 11])
}

/** Front (side 0), left (1) and right (2) of a rail round a 1 x RAIL x 1 balcony, each with its back: so it can share the program of what has only fronts. */
function railGeometry() {
  const p: number[] = [], n: number[] = [], side: number[] = [], ix: number[] = []
  const quad = (s: number, a: number[], b: number[], normal: number[], back = false) => {
    const k = p.length / 3
    p.push(a[0], 0, a[1], b[0], 0, b[1], b[0], RAIL, b[1], a[0], RAIL, a[1])
    for (let i = 0; i < 4; i++) { n.push(...normal); side.push(s, 0, 0, 0) }
    ix.push(k, k + 1, k + 2, k, k + 2, k + 3)
    if (!back) quad(s, b, a, normal.map(x => -x), true)
  }
  quad(0, [-.5, 1], [.5, 1], [0, 0, 1]); quad(1, [-.5, 0], [-.5, 1], [-1, 0, 0]); quad(2, [.5, 1], [.5, 0], [1, 0, 0])
  const g = new BufferGeometry()
  g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3)); g.setAttribute('normal', new BufferAttribute(new Float32Array(n), 3))
  g.setAttribute('aInfo', new BufferAttribute(new Float32Array(side), 4)); g.setIndex(ix)
  return g
}

interface Cell { tile: string; box: Box3; n: number; m: Float32Array; rail: Float32Array; col: Float32Array; things: number; tm: Float32Array; tc: Float32Array }

const rand = (a: number, b: number) => { const x = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return x - Math.floor(x) }

const make: LayerFactory = async ctx => {
  const cells = new Set<Cell>(), mat = new Matrix4(), t = new Matrix4(), colour = new Color(), v = new Vector3()
  let version = 0, off: Record<string, number> = {}, stride = 0

  function* add(tile: Tile, d: DataView) {
    const lists = new Map<string, { m: number[]; rail: number[]; col: number[]; tm: number[]; tc: number[]; box: Box3 }>()
    for (let o = 0; o < d.byteLength; o += stride) {
      const u8 = (k: string) => d.getUint8(o + off[k]), u16 = (k: string) => d.getUint16(o + off[k], true)
      const x = tile.x + d.getInt32(o + off.x, true) / 100, y = -10 + tile.up + u16('y') / 100, z = tile.z + d.getInt32(o + off.z, true) / 100
      const yaw = u16('yaw') / 65536 * Math.PI * 2, pitch = u16('pitch') / 1000, width = u16('width') / 100, depth = u8('depth') / 50
      const rail = u8('rail'), flags = u8('flags'), seed = u8('seed'), shade = u8('shade')
      const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`
      let c = lists.get(key); if (!c) lists.set(key, c = { m: [], rail: [], col: [], tm: [], tc: [], box: new Box3() })
      for (let i = 0; i < u8('n'); i++) {
        const fy = y + i * pitch
        colour.setRGB(.5, .48, .44).multiplyScalar(.82 + .34 * shade / 255)
        mat.makeRotationY(yaw).setPosition(x, fy, z)
        c.box.expandByPoint(v.set(x, fy, z))
        c.m.push(...t.copy(mat).scale(v.set(width, 1, depth)).elements); c.rail.push(rail, flags & (LEFT | RIGHT), seed, shade); c.col.push(colour.r, colour.g, colour.b)
        // what people keep out there: a chair, a plant or a bike, on about two balconies in five
        const r = rand(x + z, fy)
        if (r > .42) continue
        const along = (rand(fy, x) - .5) * Math.max(width - 1.4, 0), out = Math.min(depth - .35, .75)
        const put = (w: number, h: number, dp: number, du: number, up: number, hex: number) => {
          c!.tm.push(...t.copy(mat).multiply(new Matrix4().makeTranslation(along + du, up + h / 2, out)).scale(v.set(w, h, dp)).elements)
          colour.set(hex); c!.tc.push(colour.r, colour.g, colour.b)
        }
        const paint = [0xd8d4c8, 0x35393c, 0x8a5a36, 0x2f5d8a, 0x9c3b2e][Math.floor(rand(x, fy) * 5)]
        if (r < .2) { put(.5, .44, .48, 0, 0, paint); put(.5, .5, .07, 0, .44, paint) }        // chair
        else if (r < .34) { put(.34, .36, .34, 0, 0, 0x9a6248); put(.5, .62, .46, 0, .34, 0x3d6130) } // plant in a pot
        else if (width > 2.4) { put(1.55, .06, .05, 0, .55, paint); put(.55, .55, .05, -.55, .02, 0x17191b); put(.55, .55, .05, .55, .02, 0x17191b) } // bike
      }
      if ((o / stride) % 40 === 39) yield
    }
    for (const c of lists.values()) {
      cells.add({
        tile: tile.name, box: c.box.expandByScalar(5), n: c.rail.length / 4, m: new Float32Array(c.m), rail: new Float32Array(c.rail), col: new Float32Array(c.col),
        things: c.tm.length / 16, tm: new Float32Array(c.tm), tc: new Float32Array(c.tc),
      })
      version++
      yield
    }
  }
  const stream = await parts('balconies', FAR + 300, head => {
    off = offsets(head); stride = head.stride;
    return { add, drop: tile => { for (const c of cells) if (c.tile === tile.name) cells.delete(c); version++ } }
  })

  const mesh = (g: BufferGeometry, m: Material, n: number) => {
    const o = new InstancedMesh(g, m, n)
    o.instanceMatrix.setUsage(DynamicDrawUsage); o.receiveShadow = true; o.frustumCulled = false; o.count = 0; o.visible = false; ctx.scene.add(o)
    return o
  }
  // a unit slab: 1 wide, its top at 0, from just inside the wall out to 1
  const slabs = mesh(slabGeometry(), fittingMaterial(WHAT.slab, FAR), MOST)
  slabs.castShadow = true
  const paint = (o: InstancedMesh, n: number) => { const a = new InstancedBufferAttribute(new Float32Array(n * 3), 3); o.geometry.setAttribute('iCol', a); return a }, slabCol = paint(slabs, MOST)
  const rg = railGeometry(), aRail = new InstancedBufferAttribute(new Float32Array(MOST * 4), 4)
  rg.setAttribute('iRect', aRail)
  const rails = mesh(rg, fittingMaterial(WHAT.rail, FAR), MOST)
  const things = mesh(new BoxGeometry(1, 1, 1), fittingMaterial(WHAT.thing, STUFF), THINGS), thingCol = paint(things, THINGS)

  const frustum = new Frustum(), look = watch(ctx, 1.5, 1)
  let seenVersion = -1, late = false, last = '', lastNear = '', id = 0, filled = 0, filledWith = -1, drawn = new Set<number>()
  const ids = new WeakMap<Cell, number>(), used = (a: InstancedBufferAttribute, n: number) => { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true }
  return {
    name: 'balconies',
    busy: stream.busy,
    update(_dt, camera) {
      stream.update(camera); if (!look(version !== seenVersion || late)) return
      seenVersion = version; late = false; around(ctx, frustum, 1.5)
      const show: { c: Cell; d: number; seen: boolean }[] = []
      let key = version + ':', near = version + ':'; const list = new Set<number>()
      for (const c of cells) {
        const d = c.box.distanceToPoint(camera.position)
        if (d > FAR) continue
        const seen = frustum.intersectsBox(c.box)
        if (d > NEAR && !seen) continue
        let i = ids.get(c); if (i === undefined) ids.set(c, i = id++)
        if (d > NEAR && hidden(ctx, 'balconies/' + i, [c.box.min.x, c.box.min.y, c.box.min.z, c.box.max.x, c.box.max.y, c.box.max.z])) continue
        show.push({ c, d, seen }); list.add(i); key += i + ' '
        if (d <= NEAR) near += i + ' '
        if (d <= STUFF && seen) key += 's '
      }
      const now = performance.now(); if (key === last) return
      if (late = now - filled < 1000 && filledWith === version && [...list].every(i => drawn.has(i))) return // something only went out of sight: no hurry
      last = key; filled = now; drawn = list; filledWith = version
      show.sort((a, b) => a.d - b.d)
      let n = 0, k = 0
      for (const { c, d, seen } of show) {
        if (n + c.n <= MOST) {
          slabs.instanceMatrix.array.set(c.m, n * 16); rails.instanceMatrix.array.set(c.m, n * 16)
          slabCol.array.set(c.col, n * 3); aRail.array.set(c.rail, n * 4); n += c.n
        }
        if (d <= STUFF && seen && k + c.things <= THINGS) { things.instanceMatrix.array.set(c.tm, k * 16); thingCol.array.set(c.tc, k * 3); k += c.things }
      }
      slabs.count = rails.count = n; things.count = k
      for (const o of [slabs, rails, things]) { o.visible = o.count > 0; used(o.instanceMatrix, o.count) }
      used(slabCol, n); used(aRail, n); used(thingCol, k)
      if (near !== lastNear) { lastNear = near; day.shadows++ }   // the sky layer redraws the shadows
    },
  }
}
export default make
