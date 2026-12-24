import { BatchedMesh, BufferAttribute, BufferGeometry, Color, Frustum, Matrix4, Mesh, Sphere, SRGBColorSpace, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { day } from '../core/day'
import { parts, offsets } from '../core/parts'
import { hidden } from '../core/hidden'
import { quality } from '../core/quality'
import { rooms, walker, type Room } from '../core/solid'
import { heights, look, isOpen, type Look, type Pane, type Shop } from '../layers-lib/interiors/look'
import { INDICES, Maker, UNIT, VERTS, type Block, type Chunk } from '../layers-lib/interiors/maker'
import { coverMaterial, roomData, roomMaterial, roomTex, SHADE, shadeData, shadeTex, TEXELS } from '../layers-lib/interiors/material'
import { T, type Plan } from '../layers-lib/interiors/plan'
import { furnish, glassAt, lamps, leafTop, leaves, openings, piers, sideways } from '../layers-lib/interiors/shell'
import { openDoors, ROOMS } from '../layers-lib/interiors/state'
import { lettering } from '../layers-lib/interiors/text'
// Rooms behind shopfronts and front doors, from pipeline/interiors/pack.py. Nothing of a room exists until the camera is near: then it is built from its record, 2 ms a frame, and forgotten again.
// How the wall opens: rooms are drawn before the city; then covers that draw only depth go over each opening, so the painted wall behind them stays away. From inside, the room lies in front of everything and its openings show the city.
const SEEN = 60, GONE = 67, CLOSE = 16, FAR = 23          // metres: open a room, forget it; add the small things, drop them
const CHUNKS = 208, QUADS = 36, SLICE = 2, FADE = .5      // pieces of geometry for all rooms; covers a room; ms a frame for building; seconds to cross over
const WALK = 25, DOOR = 2.5                               // solid walls for someone on foot; doors open by themselves

interface Place extends Shop { cx: number; cz: number; c: number; s: number; /** its height without a false ceiling; the head of its tallest window */ full: number; glass: number }
interface Half { ids: number[]; state: 'no' | 'made' | 'yes' }
interface Slot { i: number; rec: Place; look: Look; base: Half; fine: Half; name?: ReturnType<ReturnType<typeof lettering>['name']>; fade: number; open: number; inside: boolean; far: number; plan?: Plan; blocks: Block[]; solid?: Room[]; lit: number; /** its front, a little proud of the wall: a room shows only where this does */ box: number[]; seen: number; key: string }

const make: LayerFactory = async ctx => {
  const { scene, camera: cam, renderer } = ctx, tiles = new Map<string, Place[]>()
  const source = await parts('interiors', 150, head => {
    const at = offsets(head), kinds = head.kinds as string[], text = new TextDecoder(), two = head.corner ? offsets({ fields: head.corner } as unknown as typeof head) : null, size2 = two?.[''] ?? 0
    const rgb = (v: number) => (v >> 11) * 255 / 31 << 16 | (v >> 5 & 63) * 255 / 63 << 8 | (v & 31) * 255 / 31
    return {
      *add(tile, d) {
        const out: Place[] = [], n = tile.own.n as number; let p = n * head.stride
        for (let i = 0; i < n; i++) {
          const o = i * head.stride, u1 = (k: string) => d.getUint8(o + at[k]), u2 = (k: string) => d.getUint16(o + at[k], true), i2 = (k: string) => d.getInt16(o + at[k], true) / 100, i1 = (k: string) => d.getInt8(o + at[k]) / 100
          const yaw = u2('yaw') / 65536 * Math.PI * 2, c = Math.cos(yaw), s = Math.sin(yaw), W = u2('w') / 100, D = u2('d') / 100, x = tile.x - head.pad + d.getUint32(o + at.x, true) / 1000, z = tile.z - head.pad + d.getUint32(o + at.z, true) / 1000, l = u1('look'), len = u1('name')
          const kind = kinds[u1('kind')], seed = u2('seed'), full = u1('h') * .03, glass = Math.max(u1('n') ? i2('y1') + Math.max(0, i1('s1') * (u1('n') - 1)) : 0, u1('dkind') ? u1('dh') * .02 : 0), [H, top] = heights(kind, W * D, seed, full, glass)
          out.push({ x, y: u2('y') / 100 - 10 + tile.up, z, yaw, W, D, H, top, kind, seed, name: text.decode(new Uint8Array(d.buffer, d.byteOffset + p, len)), num: u2('num'), wall: rgb(u2('wall')), back: u1('back') / 100, panes: (l & 3) + 1, transom: l >> 2 & 3, frame: l >> 4 & 7, house: l > 127, sl: 'sl' in at ? u1('sl') / 100 : 0, sr: 'sr' in at ? u1('sr') / 100 : 0,
            bays: { px: i2('px'), pitch: Math.max(u2('pitch') / 100, .01), n: u1('n'), lo: u1('lo') / 250, hi: u1('hi') / 250, y0: i2('y0'), y1: i2('y1'), s0: i1('s0'), s1: i1('s1') }, door: { x: u2('dx') / 100, w: u1('dw') * .02, h: u1('dh') * .02, colour: rgb(u2('dcol')), kind: u1('dkind'), form: u1('dform') }, cx: x + c * W / 2, cz: z - s * W / 2, c, s, full, glass })
          p += len; if (i % 300 === 299) yield
        }
        for (let i = 0; two && i < ((tile.own.corners as number) ?? 0); i++, p += size2) { // the second window of a room at a street corner
          const u1 = (k: string) => d.getUint8(p + two[k]), i2 = (k: string) => d.getInt16(p + two[k], true) / 100, r = out[d.getUint16(p + two.room, true)], l = u1('look')
          const side: Pane = { back: u1('back') / 100, panes: (l & 3) + 1, transom: l >> 2 & 3, frame: l >> 4 & 7, house: l > 127, bays: { px: i2('px'), pitch: d.getUint16(p + two.pitch, true) / 100, n: u1('n'), lo: u1('lo') / 250, hi: u1('hi') / 250, y0: i2('y0'), y1: i2('y1'), s0: i2('s0'), s1: i2('s1') } }
          r.side = { ...side, right: u1('right') > 0 }; [r.H, r.top] = heights(r.kind, r.W * r.D, r.seed, r.full, Math.max(r.glass, side.bays.y1 + Math.max(0, side.bays.s1 * (side.bays.n - 1))))
        }
        tiles.set(tile.name, out)
      },
      drop(tile) { tiles.delete(tile.name); for (const s of slots) if (s && !tiles.size) free(s) },
    }
  })

  // ---- what is drawn: one mesh for all rooms, one for their covers
  const words = lettering(renderer), blank = geometry({ pos: new Int16Array(12), nor: new Int8Array(12), col: new Uint8Array(12), info: new Uint8Array(12), uv: new Int16Array(6), index: new Uint16Array([0, 1, 2]), fine: false })
  const [plain, corner] = [false, true].map(two => roomMaterial(words.tex, renderer.capabilities.reversedDepthBuffer, two)), mesh = new BatchedMesh(CHUNKS, CHUNKS * VERTS, CHUNKS * INDICES, plain), spare: number[] = []
  for (let i = 0; i < CHUNKS; i++) { mesh.addInstance(mesh.addGeometry(blank, VERTS, INDICES)); mesh.setVisibleAt(i, false); spare.push(CHUNKS - 1 - i) }
  mesh.name = 'interiors'; mesh.perObjectFrustumCulled = mesh.sortObjects = mesh.frustumCulled = false; mesh.renderOrder = -20; mesh.raycast = () => { } // zooming picks the wall, not what lies behind it
  const at = new Float32Array(ROOMS * QUADS * 12), index = new Uint16Array(ROOMS * QUADS * 6), cover = new BufferGeometry(), corners = new BufferAttribute(at, 3); for (let i = 0; i < ROOMS * QUADS; i++) index.set([0, 1, 2, 0, 2, 3].map(k => i * 4 + k), i * 6)
  cover.setAttribute('position', corners); cover.setIndex(new BufferAttribute(index, 1)); const covers = new Mesh(cover, coverMaterial()); covers.name = 'interiors covers'; covers.frustumCulled = false; covers.renderOrder = -19; covers.raycast = () => { }
  const first = new BatchedMesh(1, 3, 3, corner); first.addInstance(first.addGeometry(blank)); first.userData.prime = true // its shader is made while the page loads
  scene.add(mesh, covers, first); mesh.visible = covers.visible = first.visible = false

  const slots: (Slot | undefined)[] = Array(ROOMS).fill(undefined), size = 24
  function geometry(c: Chunk) { const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(c.pos, 4)); g.setAttribute('normal', new BufferAttribute(c.nor, 4, true)); g.setAttribute('aCol', new BufferAttribute(c.col, 4)); g.setAttribute('aInfo', new BufferAttribute(c.info, 4)); g.setAttribute('uv', new BufferAttribute(c.uv, 2)); g.setIndex(new BufferAttribute(c.index, 1)); return g }
  const drop = (h: Half) => { for (const id of h.ids) { mesh.setVisibleAt(id, false); spare.push(id) } h.ids = []; h.state = 'no' }
  function free(s: Slot) { if (job?.s === s) job = null; drop(s.base); drop(s.fine); s.solid?.forEach(q => rooms.delete(q)); slots[s.i] = undefined; openDoors.value[s.i].w = 0; roomData.fill(0, s.i * TEXELS * 4, (s.i + 1) * TEXELS * 4); at.fill(-1e4, s.i * QUADS * 12, (s.i + 1) * QUADS * 12); corners.needsUpdate = true }

  // ---- building, a little a frame
  let job: { s: Slot; half: Half; maker: Maker; work: Generator<unknown, Plan>; send: Chunk[] | null } | null = null
  const plan = new Uint8Array(SHADE * SHADE)
  /** What stands on the floor, from above, blurred: shade under and beside the furniture. */
  function shade(s: Slot) {
    const { W, D } = s.rec, S = SHADE, soft = .16; plan.fill(0)
    for (const b of s.blocks) { if (b.y0 > .5) continue; const c = Math.cos(b.yaw), q = Math.sin(b.yaw), r = Math.hypot(b.hx, b.hd) + soft
      for (let j = Math.max(0, Math.floor((b.d - r) / D * S)); j < Math.min(S, (b.d + r) / D * S); j++) for (let i = Math.max(0, Math.floor((b.x - r) / W * S)); i < Math.min(S, (b.x + r) / W * S); i++) {
        const x = (i + .5) / S * W - b.x, d = (j + .5) / S * D - b.d, u = Math.abs(x * c + d * q) - b.hx, v = Math.abs(-x * q + d * c) - b.hd, e = Math.max(u, v), k = Math.min(Math.max(.5 - e / soft / 2, 0), 1) * 255; if (k > plan[j * S + i]) plan[j * S + i] = k } }
    shadeData.set(plan, s.i * S * S); shadeTex.addLayerUpdate(s.i); shadeTex.needsUpdate = true
  }
  function finish(s: Slot, p: Plan, m: Maker) {
    s.plan = p; s.blocks = m.blocks; shade(s); let n = s.i * QUADS * 12; at.fill(-1e4, n, n + QUADS * 12)
    for (const h of [...openings(s.rec), ...piers(s.rec)].slice(0, QUADS)) { for (const [x, y] of [[h.x0, h.y0], [h.x1, h.y0], [h.x1, h.y1], [h.x0, h.y1]]) { at[n++] = x; at[n++] = y; at[n++] = s.i } }
    const { open, shut } = sideways(s.rec), code = s.i + (s.rec.side?.right ? 100 : 200); for (const h of [...open, ...shut]) { if (n >= (s.i + 1) * QUADS * 12) break; for (const [x, y] of [[h.x0, h.y0], [h.x1, h.y0], [h.x1, h.y1], [h.x0, h.y1]]) { at[n++] = x; at[n++] = y; at[n++] = code } } corners.needsUpdate = true
  }
  function build(until: number) {
    if (!job) {
      let best: Slot | undefined; const fine = (s: Slot) => s.base.state === 'yes' && s.fine.state === 'no' && s.seen > 0 && s.far < CLOSE * quality.range
      for (const s of slots) if (s && (s.base.state === 'no' || fine(s)) && (!best || s.far + (s.base.state === 'no' ? 0 : 8) < best.far + (best.base.state === 'no' ? 0 : 8))) best = s
      if (!best) return
      const first = best.base.state === 'no', maker = new Maker(best.i, !first, best.rec.seed * 7919 + 13); if (first) { best.look = look(best.rec.kind, new Maker(0, false, best.rec.seed * 104729 + 7).r, best.rec.name); const n = best.rec.name; best.name = n ? words.name(best.i, n, best.look.font) : undefined }
      job = { s: best, half: first ? best.base : best.fine, maker, work: furnish(maker, best.rec, best.look, words.at, best.name), send: null }
    }
    const { s, half, maker } = job
    while (!job.send) { const r = job.work.next(); if (r.done) { maker.flush(); job.send = maker.chunks; if (half === s.base) finish(s, r.value, maker) } if (performance.now() > until) return }
    while (job.send.length) { // one piece at a time to the graphics card
      const id = spare.pop(); if (id === undefined) { const worst = (ok: (b: Slot) => boolean) => slots.reduce<Slot | undefined>((a, b) => b && b !== s && ok(b) && (!a || b.far > a.far) ? b : a, undefined)
        const small = worst(b => b.fine.ids.length > 0); if (small && (half === s.base || small.far > s.far)) { drop(small.fine); continue }
        const last = half === s.base ? worst(b => b.far > s.far && b.base.ids.length > 0) : undefined; if (last) { room4 = last.far; free(last); continue } // the nearest rooms go first; nothing beyond the one given up opens until there is space again
        job.send.length = 0; break }
      mesh.setGeometryAt(id, geometry(job.send.shift()!)); half.ids.push(id); if (performance.now() > until) return
    }
    half.state = 'yes'; job = null
  }

  // ---- which rooms, and what they look like now
  const p = new Vector3(), ball = new Sphere(), view = new Frustum(), m4 = new Matrix4(), colour = new Color(); let choose = 0, room4 = SEEN
  const local = (r: Place): [number, number, number] => { const dx = p.x - r.x, dz = p.z - r.z; return [dx * r.c - dz * r.s, -(dx * r.s + dz * r.c), p.y - r.y] } // x along the front, d into the room, height over the floor
  const before = (r: Place, x: number, d: number) => d < 0 || !!r.side && (r.side.right ? x > r.W + T : x < -T) // on a street from which one sees into it?
  const away = (r: Place) => { const [x, d, y] = local(r); return Math.hypot(Math.max(-x, 0, x - r.W), Math.max(-d, 0, d - r.D), Math.max(0, y - r.H, -y)) }
  function pick() {
    if (spare.length > CHUNKS / 5) room4 = SEEN
    const list: { r: Place; f: number; s?: Slot }[] = [], held = new Map(slots.filter(s => s !== undefined).map(s => [s.rec, s]))
    for (const t of tiles.values()) for (const r of t) { const s = held.get(r); if (Math.abs(r.cx - p.x) > GONE + 20 || Math.abs(r.cz - p.z) > GONE + 20) continue; const f = away(r), [x, d] = local(r), facing = before(r, x, d) || f === 0 || walker.on && f < WALK; if (f < (s ? GONE : room4) * quality.range && (facing || s && f < 12)) list.push({ r, f: f - (s ? 4 : 0), s }) }
    list.sort((a, b) => a.f - b.f); const keep = new Set(list.slice(0, ROOMS).map(e => e.r)); for (const s of slots) if (s && !keep.has(s.rec)) free(s)
    for (const e of list.slice(0, ROOMS)) if (!e.s) { const i = slots.indexOf(undefined); if (i < 0) break; slots[i] = { i, rec: e.r, look: null!, base: { ids: [], state: 'no' }, fine: { ids: [], state: 'no' }, fade: 0, open: 0, inside: false, far: e.f, blocks: [], lit: -1, seen: 1, box: front(e.r), key: `room ${e.r.x.toFixed(1)},${e.r.z.toFixed(1)}` } }
  }
  const front = (r: Place) => { const o = [r.s * .35, r.c * .35]; if (r.side) { const k = T + .35, e = [[-k, .35], [r.W + k, .35], [-k, -r.D], [r.W + k, -r.D]].map(([x, z]) => [r.x + x * r.c + z * r.s, r.z - x * r.s + z * r.c]), X = e.map(q => q[0]), Z = e.map(q => q[1]); return [Math.min(...X), r.y, Math.min(...Z), Math.max(...X), r.y + r.top, Math.max(...Z)] }
    const a = [r.x, r.z], b = [r.x + r.c * r.W, r.z - r.s * r.W]; return [Math.min(a[0], b[0], a[0] + o[0], b[0] + o[0]), r.y, Math.min(a[1], b[1], a[1] + o[1], b[1] + o[1]), Math.max(a[0], b[0], a[0] + o[0], b[0] + o[0]), r.y + r.top, Math.max(a[1], b[1], a[1] + o[1], b[1] + o[1])] }
  const linear = (c: number, k = 1): [number, number, number] => { colour.setHex(c, SRGBColorSpace); return [colour.r * k, colour.g * k, colour.b * k] }
  function write(s: Slot) {
    const { rec: r, look: l } = s, d = roomData, o = s.i * TEXELS * 4, set = (t: number, ...v: number[]) => d.set(v, o + t * 4), g = lamps(r, l), wide = r.bays, hall = r.kind === 'house' || r.kind === 'flats'
    const lit = isOpen(r.kind, day.hour, r.seed) ? r.kind === 'house' && (r.seed % 5 === 0 || day.u.uDayNight.value < .3) ? .5 : 1 : .1; s.lit = s.lit < 0 ? lit : s.lit + (lit - s.lit) * .02
    const { a, b, slide } = leaves(r), light = linear(l.light, l.power * (hall ? 1.05 : 1.2)), walls = linear(l.wall), area = (b: Pane['bays']) => b.n * b.pitch * (b.hi - b.lo) * Math.max(0, b.y1 - b.y0), glass = area(wide) + (r.side ? area(r.side.bays) : 0), sky = day.u.uDayLow.value, bounce = Math.min(.16, glass / (r.W * r.D) * .35) + .02
    set(0, r.x - p.x, r.y - p.y, r.z - p.z, s.inside ? 1 : 0); set(1, r.c, r.s, r.W, r.D); set(2, r.H, glassAt(r), leafTop(r), slide ? (b - a) / 2 - .1 : 0); set(3, a, b, s.open, r.door.kind); set(4, g.nx, g.nz, g.y, g.soft); set(5, ...light, s.lit)
    set(6, wide.n ? Math.max(wide.px + wide.lo * wide.pitch, .12) : 0, wide.n ? Math.min(wide.px + (wide.n - 1 + wide.hi) * wide.pitch, r.W - .12) : 0, wide.y0, wide.y1); set(7, ...[0, 1, 2].map(i => light[i] * s.lit * .13 * (walls[i] + .3) + [sky.x, sky.y, sky.z][i] * bounce + .004), r.side ? r.side.right ? 1 : -1 : 0)
    set(8, wide.px, wide.pitch, wide.lo, wide.hi); set(9, ...walls, r.panes); set(10, ...linear(l.ceiling), s.fade); set(11, ...linear(l.floor), 0)
    if (r.side) { const b = r.side.bays, { open } = sideways(r); set(12, open.length ? open[0].x0 : 0, open.length ? open[open.length - 1].x1 : 0, b.y0, b.y1); set(13, b.px, b.pitch, b.lo, b.hi); set(14, glassAt(r.side), r.side.panes, 0, 0) }
  }
  /** Walls and doors for someone on foot (core/solid.ts). */
  function solid(s: Slot): Room {
    const { rec: r } = s, out: number[] = [], w = (x: number, d: number) => [r.x + x * r.c - d * r.s, r.z - x * r.s - d * r.c], line = (x0: number, d0: number, x1: number, d1: number, lo = 0, hi = r.H) => out.push(...w(x0, d0), ...w(x1, d1), r.y + lo, r.y + hi)
    line(0, 0, 0, r.D); line(r.W, 0, r.W, r.D); line(0, r.D, r.W, r.D); const k = r.door, a = k.kind ? k.x - k.w / 2 + .07 : r.W, b = k.kind ? k.x + k.w / 2 - .07 : r.W; if (a > .02) line(0, .1, a, .1); if (b < r.W - .02) line(b, .1, r.W, .1)
    for (const q of s.blocks) { if (q.y1 < .3) continue; const c = Math.cos(q.yaw), n = Math.sin(q.yaw), at = (u: number, v: number): [number, number] => [q.x + u * c - v * n, q.d + u * n + v * c], e = [at(-q.hx, -q.hd), at(q.hx, -q.hd), at(q.hx, q.hd), at(-q.hx, q.hd)]; for (let i = 0; i < 4; i++) line(...e[i], ...e[(i + 1) % 4], q.y0, q.y1) }
    const [dx, dz] = w(k.x, 0), l = leaves(r); return { x: r.x, z: r.z, ux: r.c * r.W, uz: -r.s * r.W, vx: -r.s * r.D, vz: -r.c * r.D, y: r.y, walls: new Float32Array(out), doors: k.kind ? [{ x: dx, y: r.y, z: dz, half: (l.b - l.a) / 2, nx: r.s, nz: r.c }] : [] }
  }
  /** The steps up to a door as floors to stand on, tread by tread as layers-lib/shops/models.ts draws them: a walker climbs only 0.6 m at once. */
  function flight(r: Place): Room[] {
    const k = r.door, w = k.w / 2 + .17, at = (x: number, d: number) => [r.x + x * r.c - d * r.s, r.z - x * r.s - d * r.c] as const, rise = (d: number) => r.y - (ctx.groundAt(...at(k.x, -d)) ?? r.y), first = rise(1.2); if (!k.kind || first < .1 || first > 3) return []
    const n = Math.min(Math.ceil(first / .2), 6), D = n * .27 + .5, H = rise(D), run = 1 / (n + 1.6)
    return Array.from({ length: n }, (_, i) => { const out = (1 - i * run) * D, L = i === n - 1 ? out : run * D, [x, z] = at(k.x - w, -out); return { x, z, ux: r.c * w * 2, uz: -r.s * w * 2, vx: -r.s * L, vz: -r.c * L, y: r.y - H * (n - 1 - i) / n, walls: new Float32Array(0), doors: [] } })
  }
  /** The open room at a world position, if any. */
  const roomAt = (x: number, z: number) => { for (const s of slots) if (s?.plan) { const { rec: r } = s, dx = x - r.x, dz = z - r.z, u = dx * r.c - dz * r.s, d = -(dx * r.s + dz * r.c); if (u >= 0 && u <= r.W && d >= 0 && d <= r.D) return s } }

  return {
    name: 'interiors', busy: () => source.busy() || slots.some(s => s && s.far < 40 && s.base.state !== 'yes'),
    update(step) {
      const dt = Math.max(step, 0); p.copy(cam.position); source.update(cam); if ((choose -= dt) <= 0) { choose = .15; pick() }
      let any = false, close = false, two = false; view.setFromProjectionMatrix(m4.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse), cam.coordinateSystem, cam.reversedDepth)
      for (const s of slots) if (s) {
        s.far = away(s.rec); if (s.fine.state === 'yes' && s.far > FAR) drop(s.fine); if (s.base.state !== 'yes') continue
        const { rec: r } = s, [x, d, y] = local(r), k = r.door, inDoor = k.kind > 0 && Math.abs(x - k.x) < k.w / 2 && y < k.h, was = s.inside
        const within = x > 0 && x < r.W && d < r.D && d > (inDoor ? -.12 : was ? -.02 : .01), g = within && !walker.on && y > -.3 && y < r.H + 4 ? ctx.groundAt(p.x, p.z) : null, led = g !== null && Math.abs(p.y - g - 1.7) < .06 // the hill behind a shop can be higher than its floor: who flies at eye height over it is led in here
        s.inside = within && (led || y > -.3 && y < r.H); s.fade = s.inside ? 1 : Math.min(1, s.fade + dt / FADE); if (led) { p.y = cam.position.y = r.y + 1.7; cam.updateMatrixWorld() }
        const want = k.kind && Math.hypot(x - k.x, d) < DOOR && y > -1 && y < 3.5 ? 1 : 0; s.open += Math.min(Math.max(want - s.open, -dt / .7), dt / .5)
        ball.center.set(r.x + r.c * r.W / 2 - r.s * r.D / 2, r.y + r.H / 2, r.z - r.s * r.W / 2 - r.c * r.D / 2); ball.radius = Math.hypot(r.W, r.D, r.H) / 2; s.seen = s.far > 6 && hidden(ctx, s.key, s.box) ? s.seen - dt : 1; const show = (s.inside || before(r, x, d) && s.seen > 0) && view.intersectsSphere(ball); any ||= show; two ||= show && !!r.side; close ||= s.far < 3
        for (const id of s.base.ids) if (mesh.getVisibleAt(id) !== show) mesh.setVisibleAt(id, show); for (const id of s.fine.ids) { const on = show && s.fine.state === 'yes'; if (mesh.getVisibleAt(id) !== on) mesh.setVisibleAt(id, on) }
        write(s); openDoors.value[s.i].set(r.x + r.c * k.x, r.y, r.z - r.s * k.x, k.kind ? s.fade + (k.kind < 3 ? 2 : 0) : 0)
        if (s.far < WALK && !s.solid) (s.solid = [solid(s), ...flight(s.rec)]).forEach(q => rooms.add(q)); else if (s.far > WALK + 5 && s.solid) { s.solid.forEach(q => rooms.delete(q)); s.solid = undefined }
      }
      roomTex.needsUpdate = true; mesh.visible = covers.visible = any; mesh.material = two ? corner : plain
      if (close && cam.near > .08) { cam.near = .08; cam.updateProjectionMatrix() }
      build(performance.now() + SLICE)
    },
    // for testers and other layers through window.van
    ...{ state: () => ({ rooms: slots.filter(s => s).map(s => [s!.rec.kind, s!.rec.name, +s!.far.toFixed(1), s!.base.state, s!.fine.state, s!.inside]), spare: spare.length, bytes: size * VERTS * CHUNKS }), all: () => [...tiles.values()].flat(), roomAt: (x: number, z: number) => roomAt(x, z)?.rec, floorAt: (x: number, z: number) => roomAt(x, z)?.rec.y ?? null, rooms, audit: (r: Place) => audit(r) },
  }
  /** Lays a room out without drawing it: is the way from the door free, does everything stand inside, how much is it? */
  function audit(r: Place) {
    const l = look(r.kind, new Maker(0, false, r.seed * 104729 + 7).r, r.name), run = (fine: boolean) => { const m = new Maker(0, fine, r.seed * 7919 + 13), t = performance.now(), g = furnish(m, r, l, words.at, undefined); let worst = 0, t1 = t, e; do { e = g.next(); const now = performance.now(); worst = Math.max(worst, now - t1); t1 = now } while (!e.done); m.flush(); return { m, plan: e.value, ms: performance.now() - t, worst } }
    const a = run(false), b = run(true), S = .1, nx = Math.ceil(r.W / S), nd = Math.ceil(r.D / S), full = new Uint8Array(nx * nd); let out = 0
    for (const q of a.m.blocks) { const c = Math.abs(Math.cos(q.yaw)), n = Math.abs(Math.sin(q.yaw)), ex = q.hx * c + q.hd * n, ed = q.hx * n + q.hd * c; if (q.x - ex < -.06 || q.x + ex > r.W + .06 || q.d + ed > r.D + .06 || q.d - ed < .1) out++; if (q.y1 < .3 || q.y0 > 1.7) continue; const B = .28; for (let j = Math.max(0, Math.floor((q.d - ed - B) / S)); j < Math.min(nd, (q.d + ed + B) / S); j++) for (let i = Math.max(0, Math.floor((q.x - ex - B) / S)); i < Math.min(nx, (q.x + ex + B) / S); i++) full[j * nx + i] = 1 }
    let proud = 0, blank = 0, what = ''; for (const { pos, nor, col, info, index } of a.m.chunks) for (let k = 0; k < index.length; k += 3) { // the front: how far anything stands out into the street, and how wide the widest plain face is that could show there
      const t = [index[k], index[k + 1], index[k + 2]].map(i => i * 4), z = t.map(i => pos[i + 2] / UNIT), x = t.map(i => pos[i] / UNIT), y = t.map(i => pos[i + 1] / UNIT); if (Math.max(...z) > Math.max(proud, .05)) { proud = Math.max(...z); what = [info[t[0] + 2], col[t[0]] << 16 | col[t[0] + 1] << 8 | col[t[0] + 2], x[0].toFixed(2), y[0].toFixed(2)].join('/') }
      if (nor[t[0] + 2] > 120 && Math.min(...z) > -.05 && Math.max(...y) - Math.min(...y) > .3 && Math.max(...y) > .05) blank = Math.max(blank, Math.max(...x) - Math.min(...x)) }
    const start = [Math.floor(r.door.x / S), 4], seen = new Uint8Array(nx * nd), stack = [start[1] * nx + Math.min(Math.max(start[0], 0), nx - 1)], goal = a.plan.goal; let reach = 0
    while (stack.length) { const k = stack.pop()!; if (seen[k] || full[k]) continue; seen[k] = 1; reach++; const i = k % nx; if (i) stack.push(k - 1); if (i < nx - 1) stack.push(k + 1); if (k >= nx) stack.push(k - nx); if (k < nx * (nd - 1)) stack.push(k + nx) }
    return { kind: r.kind, name: r.name, W: r.W, D: r.D, H: r.H, blocks: a.m.blocks.length, out, way: !r.door.kind || !goal || seen.some((v, k) => v > 0 && Math.hypot((k % nx + .5) * S - goal[0], (Math.floor(k / nx) + .5) * S - goal[1]) < .65), proud, blank, what, reach: reach * S * S, tris: a.m.tris, fine: b.m.tris, chunks: a.m.chunks.length, fineChunks: b.m.chunks.length, ms: a.ms + b.ms, worst: Math.max(a.worst, b.worst) }
  }
}
export default make
