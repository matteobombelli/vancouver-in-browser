// Fences, hedges, front walks, flower beds and what else stands round a house, from pipeline/yards/pack.py. Records become instances cell by cell when the
// camera comes near (layers-lib/yards/data.ts); when the view changes, what reaches the camera from the visible cells is copied into the buffers of six meshes.
import { DynamicDrawUsage, Frustum, InstancedBufferAttribute, MathUtils, Mesh, Vector3, Vector4, type OrthographicCamera, type PerspectiveCamera } from 'three'
import type { LayerFactory } from '../core/types'
import { shadowOnly } from '../core/bundle'
import { day } from '../core/day'
import { parts } from '../core/parts'
import { around, hidden, sees, watch } from '../core/hidden'
import { quality } from '../core/quality'
import { CELL, PARTS, REACH, SIZE, reader, type Cell, type List, type Part } from '../layers-lib/yards/data'
import { empty, leaves } from '../layers-lib/yards/leaves'
import { NEAR, material, shade, shapes, type Shared } from '../layers-lib/yards/material'

const CAST = 110 // metres round the camera where hedges, fences and sheds cast shadows
const make: LayerFactory = async ctx => {
  const u: Shared = { uSpray: { value: empty.sprays() }, uWall: { value: empty.wall() }, uYardPx: { value: .001 }, uYardEye: { value: new Vector4() }, uYardAir: { value: 1 } }, cells = new Map<string, Cell>(); let version = 0, count = 0, read!: ReturnType<typeof reader>
  let pictures: 'none' | 'coming' | 'here' = 'none'
  const fetchLeaves = () => { pictures = 'coming'; leaves().then(p => { u.uSpray.value = p.sprays; u.uWall.value = p.wall }, e => console.error('yards', e)).finally(() => { pictures = 'here'; version++ }) }
  /** One mesh and its buffers. `caster`: seen by the shadow pass alone. */
  function draw(part: Part, most: number, few = false, caster = false) {
    const g = shapes[part](most, few), w = SIZE[part], at = Array.from({ length: w / 4 }, (_, i) => g.getAttribute('a' + i) as InstancedBufferAttribute); for (const a of at) a.setUsage(DynamicDrawUsage)
    const mesh = new Mesh(g, material(part, u)); mesh.name = 'yards ' + part; mesh.frustumCulled = false; mesh.receiveShadow = !caster; let n = 0
    if (caster) { mesh.customDepthMaterial = shade(part, u); mesh.castShadow = true; mesh.onBeforeShadow = (_r, _o, _c, sun) => { g.instanceCount = u.uYardAir.value > 1.5 && (sun as OrthographicCamera).right > 200 ? 0 : n }; mesh.onAfterShadow = () => { g.instanceCount = 0 }; shadowOnly(ctx, mesh) }
    mesh.matrixAutoUpdate = false; ctx.scene.add(mesh)
    return {
      clear() { n = 0 },
      push(l: List, k: number) {
        const m = Math.min(k, most - n)
        for (let j = 0; j < at.length; j++) { const b = at[j].array; for (let i = 0, o = j * 4, p = n * 4; i < m; i++, o += w, p += 4) { b[p] = l.data[o]; b[p + 1] = l.data[o + 1]; b[p + 2] = l.data[o + 2]; b[p + 3] = l.data[o + 3] } }
        if (m > 0) n += m
      },
      send() { for (const a of at) { a.clearUpdateRanges(); a.addUpdateRange(0, n * 4); a.needsUpdate = n > 0 } if (!caster) { g.instanceCount = n; mesh.visible = n > 0 } },
    }
  }
  const mesh = { panel: draw('panel', 9000), block: draw('block', 9000), round: draw('round', 1500), lump: draw('lump', 7000), leaf: draw('leaf', 2600), few: draw('leaf', 9000, true) }
  const cast = { panel: draw('panel', 4000, false, true), lump: draw('lump', 4000, false, true), block: draw('block', 2500, false, true) }
  const stream = await parts('yards', REACH + 300, head => {
    read = reader(head)
    return {
      *add(tile, d) { if (d.byteLength && pictures === 'none') fetchLeaves(); for (const c of read.cells(tile, d)) cells.set(`${c.x / CELL},${c.z / CELL}`, { ...c, id: ++count }); version++ },
      drop(tile) { for (const [k, c] of cells) if (c.tile === tile) cells.delete(k); version++ },
    }
  })
  /** How many of a list are still seen from d metres. */
  const upto = (l: List, d: number) => { let a = 0, b = l.n; while (a < b) { const m = a + b >> 1; if (l.reach[m] > d) a = m + 1; else b = m } return a }
  const away = ({ box: b }: Cell, p: Vector3) => Math.hypot(Math.max(b[0] - p.x, p.x - b[3], 0), Math.max(b[1] - p.y, p.y - b[4], 0), Math.max(b[2] - p.z, p.z - b[5], 0)) / quality.range
  const look = watch(ctx, 1, 1); let made = -1, range = 0, again = 0
  const frustum = new Frustum(), from = new Vector3(1e9, 0, 0), STEP = 5, HIDE = 600; let near: [number, Cell][] = [], shown: number[] = [], next: number[] = [], waiting = 0, stale = false
  return {
    name: 'yards', busy: () => stream.busy() || waiting > 0 || pictures === 'coming',
    update(_dt, camera) {
      stream.update(camera); const p = camera.position, cam = camera as PerspectiveCamera, now = performance.now()
      u.uYardEye.value.set(p.x, p.y, p.z, 1 / quality.range); u.uYardPx.value = 2 / (cam.projectionMatrix.elements[5] * ctx.renderer.domElement.height); if (!look(version !== made || range !== quality.range || waiting > 0 || stale || now > again)) return
      made = version; range = quality.range; again = Infinity; around(ctx, frustum, 1)
      const reach = REACH * quality.range + CELL / 4, i0 = Math.floor((p.x - reach) / CELL), i1 = Math.floor((p.x + reach) / CELL), j0 = Math.floor((p.z - reach) / CELL), j1 = Math.floor((p.z + reach) / CELL)
      near = []; for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) { const c = cells.get(`${i},${j}`), d = c ? away(c, p) : REACH; if (d < REACH) near.push([d, c!]) }
      near.sort((a, b) => a[0] - b[0]); waiting = 0; 
      const high = near.length ? p.y - near[0][1].box[1] : 0, air = u.uYardAir.value = 1 + 1.2 * MathUtils.smoothstep(high, 20, 60), small = new Set<Part>(['block', 'round', 'leaf']); next = [version * 100 + Math.round(air * 20)]
      for (const e of near) { // which cells, and how much of each: only a change of that costs anything
        const c = e[1]; if (!c.lists) { if (performance.now() - now > 2) { waiting++; continue } read.open(c); stale = true }
        if (!sees(frustum, c.box)) continue
        if (e[0] < 8 || !hidden(ctx, 'yards/' + c.id, c.box)) c.behind = 0; else if (!c.behind) { c.behind = now; again = now + 100 } else if (now - c.behind > HIDE) continue; else again = now + 100
        next.push(c.id, e[0] / STEP | 0, e[0] > NEAR ? 1 : 0)
      }
      if (next.length !== shown.length || next.some((v, i) => v !== shown[i])) {
        shown = next; for (const m of Object.values(mesh)) m.clear(); const by = new Map(near.map(e => [e[1].id, e[1]]))
        for (let i = 1; i < next.length; i += 3) { const l = by.get(next[i])!.lists!, d = next[i + 1] * STEP; for (const k of PARTS) (k === 'leaf' && next[i + 2] ? mesh.few : mesh[k]).push(l[k], upto(l[k], small.has(k) ? d * air : d)) }
        for (const m of Object.values(mesh)) m.send()
      }
      if (stale && !waiting || from.distanceTo(p) > 20) {
        from.copy(p); stale = false; for (const c of cells.values()) if (c.lists && Math.hypot(c.x - p.x, c.z - p.z) > 2 * REACH + 100) c.lists = undefined // opened again when somebody comes back
        for (const m of Object.values(cast)) m.clear()
        for (const [d, c] of near) if (c.lists && d < CAST) { cast.panel.push(c.lists.panel, c.lists.panel.n); cast.lump.push(c.lists.lump, upto(c.lists.lump, 120)); cast.block.push(c.lists.block, upto(c.lists.block, 185)) }
        for (const m of Object.values(cast)) m.send(); day.shadows++
      }
    },
  }
}
export default make
