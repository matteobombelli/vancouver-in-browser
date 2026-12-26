// The city's trees. Each frame the camera moves, the trees within 165 m are sorted by shape into full and simple models, tree by tree; beyond that ready-made
// records are copied into one buffer of cards from 250 m cells (a thinned prefix; none while they are hidden), and past 2 km groves of the far file from 500 m cells.
// Full models turn into simple ones spray by spray, those into cards by dots, so nothing jumps. Shapes: layers-lib/trees/geometry.ts, kinds: species.ts.
import { DoubleSide, DynamicDrawUsage, Frustum, InstancedBufferAttribute, Mesh, MeshBasicMaterial, Sphere, Vector3, type InstancedBufferGeometry } from 'three'
import { shadowOnly } from '../core/bundle'
import { day } from '../core/day'
import { around, hidden, watch } from '../core/hidden'
import { parts, type Tile } from '../core/parts'
import { quality } from '../core/quality'
import type { LayerFactory } from '../core/types'
import { art } from '../layers-lib/trees/art'
import { photograph } from '../layers-lib/trees/bake'
import { CELL, GROVES, RANKS, SUB, UNIT, cellsOf, groves, type Cell, type Grove } from '../layers-lib/trees/data'
import { card, foliage, grow, shade, TWIGGY } from '../layers-lib/trees/geometry'
import { BAND, CARD_END, CASTER, CLOSE, CLUMP_END, CLUMP_KEEP, CLUMP_THIN, FAR, KEEP, MID, NEAR, SOLID, THIN, treeMaterial, TWIG, type Uniforms } from '../layers-lib/trees/material'
import { FORMS, FORM_OF, kindTexture } from '../layers-lib/trees/species'

const LEAFY = 90, SHADOW = 500 // metres: shadows with leaves in them, shadows at all
const BEHIND = 450 // cells farther than any shadow reaches are left out while they are wholly behind other things

const make: LayerFactory = async ctx => {
  const cells = new Map<string, Cell>(), clumps = new Map<string, Grove>()
  const inTile = (t: Tile, c: { x: number; z: number }) => c.x >= t.x && c.x < t.x + 1500 && c.z >= t.z && c.z < t.z + 1500
  const lists = Promise.all([parts('trees', CARD_END[1] + 200, head => ({ add: (t, d) => cellsOf(head, t, d, cells), drop: t => { for (const [k, c] of cells) if (inTile(t, c)) cells.delete(k) } })), groves(CLUMP_END[1], clumps)]) // all asked for at once
  const leaf = await art()
  const u: Uniforms = { uLeaf: { value: leaf }, uKinds: { value: kindTexture() }, uShots: { value: null }, uRange: { value: 1 }, uEye: { value: new Vector3() }, uSunDir: { value: ctx.sun } }
  ctx.canvas.style.background = '#000' // leaf edges leave the canvas a little see-through
  const unseen = new MeshBasicMaterial({ side: DoubleSide, shadowSide: DoubleSide })

  /** A growing buffer of trees and the mesh that draws one `geometry` for each. */
  function draw(geometry: InstancedBufferGeometry, level: number, capacity: number, clump = false, twiggy = false) {
    let data = new Int32Array(capacity * 4), attribute!: InstancedBufferAttribute, n = 0
    const caster = level === CASTER || level === SOLID, material = treeMaterial(level, u, clump, twiggy), mesh = new Mesh(geometry, caster ? unseen : material)
    const attach = () => { attribute = new InstancedBufferAttribute(data, 4); attribute.setUsage(DynamicDrawUsage); geometry.setAttribute('aTree', attribute) }
    const room = (more: number) => { if (n + more <= data.length / 4) return; const was = data; data = new Int32Array(Math.max(was.length * 2, (n + more) * 4)); data.set(was.subarray(0, n * 4)); geometry.dispose(); attach() }
    attach(); mesh.name = 'trees'; mesh.frustumCulled = false; mesh.receiveShadow = !caster; mesh.visible = false; mesh.matrixAutoUpdate = false
    if (caster) { // seen only by the shadow pass: no instances for the camera
      mesh.customDepthMaterial = material; mesh.castShadow = true
      mesh.onBeforeShadow = () => { geometry.instanceCount = n }; mesh.onAfterShadow = () => { geometry.instanceCount = 0 }; shadowOnly(ctx, mesh)
    }
    ctx.scene.add(mesh)
    return {
      clear() { n = 0 },
      /** Copies the trees a..b of `from`. */
      push(from: Int32Array, a: number, b: number) { if (b <= a) return; room(b - a); data.set(from.subarray(a * 4, b * 4), n * 4); n += b - a },
      one(from: Int32Array, i: number) { room(1); const o = n++ * 4; i *= 4; data[o] = from[i]; data[o + 1] = from[i + 1]; data[o + 2] = from[i + 2]; data[o + 3] = from[i + 3] },
      send() {
        mesh.visible = n > 0; if (!caster) geometry.instanceCount = n
        if (n) { attribute.clearUpdateRanges(); attribute.addUpdateRange(0, n * 4); attribute.needsUpdate = true }
      },
    }
  }
  const shapes = FORMS.slice(0, -2), fine = new Map(shapes.map(s => [s, grow(s, true)])), plain = shapes.map(s => grow(s, false))
  u.uShots.value = photograph(ctx.renderer, fine, u)
  const near = shapes.map(s => draw(fine.get(s)!, NEAR, 64, false, TWIGGY.includes(s))), close = shapes.map(s => TWIGGY.includes(s) ? draw(foliage(s), CLOSE, 16) : null), mid = plain.map(g => draw(g, MID, 256))
  const cast = plain.map(g => { const own = g.clone() as InstancedBufferGeometry; own.deleteAttribute('aTree'); return draw(own, CASTER, 256) }), solid = shapes.map(s => draw(shade(s), SOLID, 512))
  const far = draw(card(), FAR, 40000), clump = draw(card(), FAR, 30000, true), seen = [...close.filter(d => d !== null), ...near, ...mid, far, clump], casts = [...cast, ...solid]

  const [trees, distant] = await lists

  const frustum = new Frustum(), SLACK = 3, look = watch(ctx, 1, 1, false), high = watch(ctx, SLACK, 1, false) /* well above the trees */, ball = new Sphere(), stood = new Vector3(1e9, 0, 0), sub = CELL / SUB
  const visible = (x: number, y: number, z: number, r: number) => {
    ball.center.set(x, y, z)
    for (let i = 0; i < 4; i++) if (frustum.planes[i].distanceToPoint(ball.center) < -r) return false // sides only
    return true
  }
  interface Box { x: number; z: number; lo: number; hi: number }
  const distance = (c: Box, size: number, p: Vector3) => Math.hypot(Math.max(c.x - p.x, p.x - c.x - size, 0), Math.max(c.lo - p.y, p.y - c.hi, 0), Math.max(c.z - p.z, p.z - c.z - size, 0))
  const farthest = (c: Box, size: number, p: Vector3) => Math.hypot(Math.abs(c.x + size / 2 - p.x) + size / 2, Math.max(Math.abs(p.y - c.lo), Math.abs(p.y - c.hi)), Math.abs(c.z + size / 2 - p.z) + size / 2)
  /** Is everything that grows in this cell behind something? The answers come a few frames late and must be asked for in every frame: update() goes through `asked`.
   *  A cell shows at once. One that has been showing goes only when it has been hidden for a while, or a cell on the edge would come and go; one just come into the picture goes as soon as the answer is there. */
  const asked: { key: string; box: number[]; hides: boolean }[] = [], shown = new Map<string, [from: number, till: number]>(), WAIT = 700 // ms
  const gone = (key: string, box: number[]) => {
    const hides = hidden(ctx, key, box), now = performance.now(), t = shown.get(key)
    if (!hides) { if (!t || now - t[1] > 2 * WAIT) shown.set(key, [now, now]); else t[1] = now; return false }
    return !t || now - t[1] > Math.min(WAIT, 3 * (t[1] - t[0]))
  }
  const behind = (c: Box, size: number, kind: string) => {
    const key = kind + c.x + ',' + c.z, box = [c.x - 12, c.lo, c.z - 12, c.x + size + 12, c.hi + 2, c.z + size + 12], hides = gone(key, box)
    asked.push({ key, box, hides }); return hides
  }
  /** Calls f(record number, distance from the eye to its foot) for the trees of a cell within `reach`. */
  function each(c: Cell, p: Vector3, reach: number, f: (i: number, d: number) => void) {
    for (let s = 0; s < SUB * SUB; s++) {
      const x = c.x + s % SUB * sub, z = c.z + (s / SUB | 0) * sub; if (Math.hypot(Math.max(x - p.x, p.x - x - sub, 0), Math.max(z - p.z, p.z - z - sub, 0)) > reach) continue
      for (let i = c.start[s]; i < c.start[s + 1]; i++) { const d = Math.hypot(c.near[i * 4] * UNIT - p.x, (c.near[i * 4 + 2] >>> 16) * UNIT - 10 - p.y, c.near[i * 4 + 1] * UNIT - p.z); if (d < reach) f(i, d) }
    }
  }

  function select(p: Vector3) {
    const Q = quality.range
    for (const d of seen) d.clear()
    asked.length = 0; if (shown.size > 5000) shown.clear()
    for (const c of cells.values()) {
      const d = distance(c, CELL, p) / Q; if (d > CARD_END[1] || !visible(c.x + CELL / 2, (c.lo + c.hi) / 2, c.z + CELL / 2, Math.hypot(CELL * .71, (c.hi - c.lo) / 2) + 12)) continue
      if (d * Q > BEHIND && behind(c, CELL, 'trees ')) continue
      // the prefix by rank that the cell's nearest tree could need
      if (farthest(c, CELL, p) / Q > BAND[1][0]) far.push(c.far, 0, c.upto[Math.ceil(Math.max(KEEP, Math.min(1, (THIN / Math.max(d - SLACK, 1)) ** 1.5)) * RANKS)])
      if (d < BAND[1][1]) each(c, p, BAND[1][1] * Q, (i, at) => {
        const d = at / Q
        const a = c.near, q = a[i * 4 + 2], h = (q >> 8 & 255) * .5, r = (q & 255) * .1
        if (!visible(a[i * 4] * UNIT, (q >>> 16) * UNIT - 10 + h / 2, a[i * 4 + 1] * UNIT, Math.hypot(h / 2, r * 1.3))) return
        const form = FORM_OF[a[i * 4 + 3] >>> 24]
        if (d < BAND[0][1]) near[form].one(a, i)
        if (d - r < TWIG[1]) close[form]?.one(a, i)
        if (d > BAND[0][0]) mid[form].one(a, i)
      })
    }
    for (const c of clumps.values()) {
      const d = distance(c, GROVES, p) / Q; if (d > CLUMP_END[1] || !c.alone && farthest(c, GROVES, p) / Q < CARD_END[0] || !visible(c.x + GROVES / 2, (c.lo + c.hi) / 2, c.z + GROVES / 2, GROVES * .75) || behind(c, GROVES, 'groves ')) continue
      clump.push(c.data, 0, c.upto[Math.ceil(Math.max(CLUMP_KEEP, Math.min(1, (CLUMP_THIN / Math.max(d - SLACK, 1)) ** 1.5)) * RANKS)])
    }
    for (const d of seen) d.send()
  }
  function shadows(p: Vector3) {
    for (const d of casts) d.clear()
    for (const c of cells.values()) if (distance(c, CELL, p) < SHADOW) each(c, p, SHADOW, (i, d) => { const form = FORM_OF[c.near[i * 4 + 3] >>> 24]; (d < LEAFY ? cast : solid)[form].one(c.near, i) })
    for (const d of casts) d.send()
    day.shadows++
  }

  let turn = 0; const changed = (a: typeof asked[number]) => gone(a.key, a.box) !== a.hides
  return {
    name: 'trees',
    busy: () => trees.busy() || distant.busy(),
    update(_dt, camera) {
      const p = camera.position, more = trees.update(camera), farther = distant.update(p)
      u.uEye.value.copy(p); if (!(p.y - (ctx.groundAt(p.x, p.z) ?? 0) > 70 ? high : look)(more || farther || u.uRange.value !== quality.range) && ((turn = turn + 1 & 3) || !asked.some(changed))) return
      u.uRange.value = quality.range; around(ctx, frustum, SLACK)
      select(p)
      if (more || p.distanceTo(stood) > 25) { stood.copy(p); shadows(p) }
    },
  }
}
export default make
