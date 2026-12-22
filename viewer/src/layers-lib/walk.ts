/** Someone on foot: stands on the ground, bridge decks and room floors, and can't pass walls. The walls are read from the drawn buildings themselves, a little every frame, so what you see is what you bump into. */
import { Matrix4, Raycaster, Vector3 } from 'three'
import type { BufferGeometry, Mesh } from 'three'
import type { Ctx } from '../core/types'
import { rooms, walker } from '../core/solid'

export const EYE = 1.7
const HERE = new Matrix4()
const BODY = .28, STEP = .6, CELL = 2, SLICE = 1.5, GRAVITY = 14, SEA = .2
const BUILT = ['buildings', 'landmarks'], DECKS = ['bridges', 'landmarks']
/** Six numbers a wall: x0, z0, x1, z1, bottom, top. Cells of 2 m say which ones are near. */
interface Index { shape: BufferGeometry; place: Matrix4; at: number; done: boolean; seg: number[]; cells: Map<number, number[]> }
const key = (i: number, j: number) => (i + 32768) * 65536 + j + 32768

export function walk(ctx: Ctx) {
  const cam = ctx.camera, known = new WeakMap<BufferGeometry, Index>(), down = new Raycaster(), DOWN = new Vector3(0, -1, 0), from = new Vector3()
  const a = new Vector3(), b = new Vector3(), c = new Vector3(), n = new Vector3(), m = new Matrix4()
  let near: Index[] = [], lookIn = 0, feet = 0, fall = 0, eye = 0, deckIn = 0
  let deck: { x: number, y: number, z: number, sx: number, sz: number } | null = null
  const groups = (names: string[]) => names.map(k => ctx.scene.getObjectByName(k)).filter(o => o !== undefined)

  const add = (t: Index, x0: number, z0: number, x1: number, z1: number, lo: number, hi: number) => {
    const k = t.seg.length, d = Math.hypot(x1 - x0, z1 - z0), steps = Math.max(1, Math.ceil(d / CELL * 2)); let last = NaN
    t.seg.push(x0, z0, x1, z1, lo, hi)
    for (let i = 0; i <= steps; i++) {
      const q = key(Math.floor((x0 + (x1 - x0) * i / steps) / CELL), Math.floor((z0 + (z1 - z0) * i / steps) / CELL)); if (q === last) continue
      last = q; const l = t.cells.get(q); if (l) l.push(k); else t.cells.set(q, [k])
    }
  }
  /** Goes on reading one mesh until `end`. Only upright faces that reach down to where people walk count. */
  const read = (t: Index, end: number) => {
    const g = t.shape, p = g.getAttribute('position'), ix = g.index, total = ix ? ix.count : p.count
    m.copy(t.place)
    while (t.at < total) {
      for (const stop = Math.min(t.at + 3000, total); t.at < stop; t.at += 3) {
        const i = ix ? ix.getX(t.at) : t.at, j = ix ? ix.getX(t.at + 1) : t.at + 1, k = ix ? ix.getX(t.at + 2) : t.at + 2
        a.fromBufferAttribute(p, i).applyMatrix4(m); b.fromBufferAttribute(p, j).applyMatrix4(m); c.fromBufferAttribute(p, k).applyMatrix4(m)
        const lo = Math.min(a.y, b.y, c.y), hi = Math.max(a.y, b.y, c.y); if (hi - lo < .5) continue
        n.set((b.y - a.y) * (c.z - a.z) - (b.z - a.z) * (c.y - a.y), (b.z - a.z) * (c.x - a.x) - (b.x - a.x) * (c.z - a.z), (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x))
        const len = n.length(); if (len < 1e-4 || Math.abs(n.y) > .4 * len) continue
        const g0 = ctx.groundAt((a.x + b.x + c.x) / 3, (a.z + b.z + c.z) / 3); if (g0 !== null && (lo > g0 + 2.2 || hi < g0 + .3)) continue
        // seen from above an upright triangle is a line: its two corners that lie farthest apart
        const ab = (a.x - b.x) ** 2 + (a.z - b.z) ** 2, bc = (b.x - c.x) ** 2 + (b.z - c.z) ** 2, ca = (c.x - a.x) ** 2 + (c.z - a.z) ** 2
        const [s, e] = ab >= bc && ab >= ca ? [a, b] : bc >= ca ? [b, c] : [c, a]
        add(t, s.x, s.z, e.x, e.z, lo, hi)
      }
      if (performance.now() > end) return
    }
    t.done = true
  }
  /** Which shapes are round the walker, drawn or not: walls behind the back hold too. */
  const survey = (x: number, z: number) => {
    near = []
    const consider = (shape: BufferGeometry, place: Matrix4) => {
      const s = shape.boundingSphere ?? (shape.computeBoundingSphere(), shape.boundingSphere!), mid = a.copy(s.center).applyMatrix4(place), r = s.radius * place.getMaxScaleOnAxis() + 20
      if ((mid.x - x) ** 2 + (mid.z - z) ** 2 > r * r) return
      let t = known.get(shape); if (!t) known.set(shape, t = { shape, place: place.clone(), at: 0, done: false, seg: [], cells: new Map() })
      near.push(t)
    }
    const city = ctx.scene.getObjectByName('buildings') as any
    city?.tilesRenderer?.forEachLoadedModel((scene: any, tile: any) => { if (/(^|\/)0\//.test(tile.content.uri)) scene.traverse((o: Mesh) => { if (o.isMesh) { o.updateWorldMatrix(true, false); consider(o.geometry, o.matrixWorld) } }) })
    const sights: Map<string, BufferGeometry> | undefined = ctx.scene.getObjectByName('landmarks')?.userData.near
    sights?.forEach(g => consider(g, HERE))
  }

  const roomAt = (x: number, z: number) => {
    for (const r of rooms) {
      const dx = x - r.x, dz = z - r.z, u = (dx * r.ux + dz * r.uz) / (r.ux ** 2 + r.uz ** 2), v = (dx * r.vx + dz * r.vz) / (r.vx ** 2 + r.vz ** 2)
      if (u >= 0 && u <= 1 && v >= 0 && v <= 1 && Math.abs(r.y - feet) < 2.5) return r
    }
    return null
  }
  const doorAt = (x: number, z: number) => {
    for (const r of rooms) for (const d of r.doors) {
      const dx = x - d.x, dz = z - d.z
      if (Math.abs(dx * d.nx + dz * d.nz) < 1.4 && Math.abs(dz * d.nx - dx * d.nz) < d.half + .05 && Math.abs(d.y - feet) < 1.2) return d
    }
    return null
  }
  const at = { x: 0, z: 0 }
  /** Nobody aims at a door to the centimetre: walking at one, or at its frame, leads through the middle. */
  const guide = (dx: number, dz: number) => {
    const go = Math.hypot(dx, dz); if (go < 1e-5) return
    for (const r of rooms) for (const d of r.doors) {
      const ex = at.x - d.x, ez = at.z - d.z, out = ex * d.nx + ez * d.nz, side = ez * d.nx - ex * d.nz, toward = -(dx * d.nx + dz * d.nz) * Math.sign(out) / go
      if (Math.abs(out) > 1.6 || Math.abs(side) > d.half + .6 || toward < .6 || Math.abs(d.y - feet) > 1.2) continue
      const slack = Math.max(d.half - BODY - .05, 0), off = side - Math.min(Math.max(side, -slack), slack), move = Math.sign(off) * Math.min(Math.abs(off), go * .9)
      at.x += move * d.nz; at.z -= move * d.nx; return
    }
  }
  /** Pushes the body out of one wall; true if it touched. */
  const push = (s: ArrayLike<number>, k: number, city: boolean) => {
    if (s[k + 4] > feet + EYE || s[k + 5] < feet + STEP) return false
    const x0 = s[k], z0 = s[k + 1], ex = s[k + 2] - x0, ez = s[k + 3] - z0, q = ex * ex + ez * ez, u = q ? Math.min(Math.max(((at.x - x0) * ex + (at.z - z0) * ez) / q, 0), 1) : 0
    const cx = x0 + ex * u, cz = z0 + ez * u, dx = at.x - cx, dz = at.z - cz, d = Math.hypot(dx, dz)
    if (d >= BODY || (city && doorAt(cx, cz))) return false
    const f = d > 1e-5 ? (BODY - d) / d : 0
    at.x += dx * f; at.z += dz * f; return true
  }
  const squeeze = () => {
    for (let pass = 0; pass < 4; pass++) {
      let hit = false; const inside = roomAt(at.x, at.z)
      if (!inside) for (const t of near) {
        const i0 = Math.floor((at.x - BODY) / CELL), i1 = Math.floor((at.x + BODY) / CELL), j0 = Math.floor((at.z - BODY) / CELL), j1 = Math.floor((at.z + BODY) / CELL)
        for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) for (const k of t.cells.get(key(i, j)) ?? []) hit = push(t.seg, k, true) || hit
      }
      for (const r of rooms) if ((r.x - at.x) ** 2 + (r.z - at.z) ** 2 < 3600) for (let k = 0; k < r.walls.length; k += 6) hit = push(r.walls, k, false) || hit
      if (!hit) return true
    }
    return false
  }
  /** The level one would stand on at a place, coming from `feet`. null = nothing known there. */
  const support = (x: number, z: number): number | null => {
    const r = roomAt(x, z); if (r) return r.y
    const g = ctx.groundAt(x, z), y = deck && deck.y + (x - deck.x) * deck.sx + (z - deck.z) * deck.sz
    return y !== null && y <= feet + STEP + .1 && (g === null || y > g) ? y : g
  }
  const probe = (x: number, z: number, top: number) => {
    down.set(from.set(x, top, z), DOWN); down.far = top - feet + 60
    const h = down.intersectObjects(groups(DECKS), true).find(h => h.face && Math.abs(n.copy(h.face.normal).transformDirection(h.object.matrixWorld).y) > .7)
    deck = h ? { x, y: h.point.y, z, sx: -n.x / n.y, sz: -n.z / n.y } : null
  }

  return {
    /** Where to start for a point one looks at: on the bridge there, else as near to it as one can stand outdoors. */
    land(x: number, y: number, z: number) {
      const low = ctx.groundAt(x, z) ?? 0; feet = y; probe(x, z, y + 1.5)
      if (deck && Math.abs(deck.y - y) < 2 && deck.y > low + 2) return { x, y: deck.y + EYE, z }
      const roof = new Raycaster(), blocks = groups(BUILT), stand = (px: number, pz: number) => {
        const g = ctx.groundAt(px, pz); if (g === null || g < SEA) return false
        roof.set(from.set(px, g + 400, pz), DOWN); roof.far = 399
        return !roof.intersectObjects(blocks, true).length
      }
      let sx = x, sz = z
      search: for (let r = 0; r <= 60; r += 3) for (let i = 0, k = r ? Math.ceil(r * 1.6) : 1; i < k; i++) {
        const px = x + r * Math.cos(i / k * 6.283), pz = z + r * Math.sin(i / k * 6.283); if (stand(px, pz)) { sx = px; sz = pz; break search }
      }
      return { x: sx, y: (ctx.groundAt(sx, sz) ?? 0) + EYE, z: sz }
    },
    begin() { feet = cam.position.y - EYE; eye = cam.position.y; fall = 0; lookIn = deckIn = 0; walker.on = true },
    end() { walker.on = false; near = []; deck = null },
    /** Moves by (dx, dz) metres in the world, `jump` off the ground if standing. */
    step(dt: number, dx: number, dz: number, jump: boolean) {
      const p = cam.position
      if ((lookIn -= dt) <= 0) { lookIn = .4; survey(p.x, p.z) }
      if ((deckIn -= dt) <= 0) { deckIn = .1; probe(p.x + dx * 3, p.z + dz * 3, feet + EYE) }
      const end = performance.now() + SLICE; for (const t of near) if (!t.done && performance.now() < end) read(t, end)
      const parts = Math.max(1, Math.ceil(Math.hypot(dx, dz) / .12))
      at.x = p.x; at.z = p.z
      for (let i = 0; i < parts; i++) {
        const x0 = at.x, z0 = at.z, here = support(x0, z0)
        at.x += dx / parts; at.z += dz / parts; guide(dx / parts, dz / parts)
        const free = squeeze(), y = support(at.x, at.z)
        // too high a step, or water: stay. Unless one is already in it.
        if (!free || (y !== null && here !== null && ((y > feet + STEP && here <= feet + STEP) || (y < SEA && here >= SEA)))) { at.x = x0; at.z = z0; break }
        if (y !== null && y > feet) { feet = y; fall = 0 }
      }
      p.x = at.x; p.z = at.z
      const y = support(p.x, p.z) ?? feet
      if (jump && feet <= y + .02) fall = 4.6
      fall -= GRAVITY * dt; feet += fall * dt
      if (feet <= y + (fall <= 0 && feet - y < .35 && !jump ? .35 : 0) && fall <= 0) { feet = y; fall = 0 }   // follows a slope or a kerb down instead of hopping
      eye += (feet + EYE - eye) * (1 - Math.exp(-(fall ? 40 : 14) * dt)); p.y = eye
      walker.x = p.x; walker.y = feet; walker.z = p.z
    },
    /** For testers. */
    state: () => ({ feet, near: near.map(t => [t.done, t.seg.length / 6]), deck, rooms: rooms.size }),
  }
}
