import { Vector2, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { day } from '../core/day'
import { parts, type Tile } from '../core/parts'
import { quality } from '../core/quality'
import { bars, SIZE, type Tower } from '../layers-lib/pylons/tower'
import { barMesh, LOD, wireMesh, WIRES } from '../layers-lib/pylons/bars'
// High-voltage lines and radio masts from pipeline/pylons/pack.py: towers as steel bars, wires as hanging curves, all in two draws.
const FAR = 5300, STEP = 40                                 // metres; the lists are filled again after so many metres of flight
const MOST = { bars: 60000, wires: 14000 }
interface Stand { x: number; z: number; far: number; always: Float32Array; near: Float32Array }
interface Span { x: number; z: number; r: number; kind: number; data: number[] }

const make: LayerFactory = async ctx => {
  const view = { value: new Vector2(1600, 900) }, reach = { value: 1 }, iron = barMesh(MOST.bars, view, reach), line = wireMesh(MOST.wires, view, reach)
  ctx.scene.add(iron.mesh, line.mesh)
  const tiles = new Map<string, { stands: Stand[]; spans: Span[] }>(); let version = 0

  function* add(tile: Tile, d: DataView) {
    const own = tile.own as { towers: number; wires: number }, stands: Stand[] = [], spans: Span[] = [], at = (o: number, a: number) => d.getInt32(o + a * 4, true) / 100 + [tile.x, 0, tile.z][a]
    for (let i = 0; i < own.towers; i++) {
      const o = i * 52, s = (k: number) => d.getInt8(o + k) / 10, u = (k: number) => d.getUint16(o + k, true) / 100, arms = d.getUint8(o + 29), kind = d.getUint8(o + 12), flags = d.getUint8(o + 13), out = { always: [] as number[], near: [] as number[] }
      const t: Tower = {
        kind, x: at(o, 0), y: at(o, 1), z: at(o, 2), yaw: d.getUint16(o + 14, true) / 65536 * Math.PI * 2, top: u(16), foot: d.getUint8(o + 18) / 20, waist: d.getUint8(o + 19) / 50, neck: u(20), legs: [22, 23, 24, 25].map(s),
        posts: [26, 27, 28].slice(0, flags >> 1 & 3).map(s), arms: Array.from({ length: arms }, (_, k) => [u(30 + k * 4), d.getUint8(o + 32 + k * 4) / 10, d.getUint8(o + 33 + k * 4) / 10]), seed: d.getUint16(o + 50, true), steel: (flags & 1) > 0,
      }
      if (kind >= 5) for (const a of t.arms) { a[1] *= 10; a[2] *= 10 } // counts of antennas, not metres
      bars(t, out); stands.push({ x: t.x, z: t.z, far: out.always[9], always: new Float32Array(out.always), near: new Float32Array(out.near) })
      if (i % 4 === 3) yield
    }
    for (let i = 0; i < own.wires; i++) {
      const o = own.towers * 52 + i * 28, a = [at(o, 0), at(o, 1), at(o, 2)], b = [at(o + 12, 0), at(o + 12, 1), at(o + 12, 2)]
      spans.push({ x: (a[0] + b[0]) / 2, z: (a[2] + b[2]) / 2, r: Math.hypot(a[0] - b[0], a[2] - b[2]) / 2, kind: d.getUint8(o + 26), data: [...a, ...b, d.getUint16(o + 24, true) / 100] })
      if (i % 200 === 199) yield
    }
    tiles.set(tile.name, { stands, spans }); version++
  }
  const stream = await parts('pylons', FAR, () => ({ add, drop: t => { tiles.delete(t.name); version++ } }))

  const last = new Vector3(1e9, 0, 0); let drawn = -1, range = 0, cast = ''
  const STRING = 5, POST = 6 // insulators, drawn as bars: hanging or pulled along the wire; standing off a pole
  const bar = new Float32Array(SIZE)
  function fill(p: Vector3) {
    let n = 0, w = 0, near = ''; const [from, to, hang] = line.data, k = quality.range
    const away = (s: { x: number; z: number }, more: number) => Math.max(Math.hypot(s.x - p.x, s.z - p.z) - more - STEP, 0) / k
    for (const [name, t] of tiles) t.stands.forEach((s, i) => {
      const d = away(s, 0); if (d > s.far) return
      n = iron.put(s.always, n); if (d < LOD[1]) { n = iron.put(s.near, n); near += name + i }
    })
    for (const t of tiles.values()) for (const s of t.spans) {
      const d = away(s, s.r), q = s.data
      if (s.kind >= STRING) { if (d < 900) { bar.set(q); const thick = s.kind === POST ? .13 : .26; bar.set([thick, thick, 0, s.kind === POST ? 420 : 900, 2, 2], 6); n = iron.put(bar, n) }; continue }
      if (d > WIRES.gone[s.kind]) continue
      const pieces = d < 350 ? Math.min(6, Math.max(1, Math.ceil(s.r / 40))) : 1 // rounder from close by
      for (let i = 0; i < pieces && w < MOST.wires; i++, w++) { for (let j = 0; j < 3; j++) { from[w * 3 + j] = q[j]; to[w * 3 + j] = q[j + 3] } hang[w * 4] = q[6]; hang[w * 4 + 1] = s.kind; hang[w * 4 + 2] = i / pieces; hang[w * 4 + 3] = (i + 1) / pieces }
    }
    iron.send(n); line.send(w); if (near !== cast) { cast = near; day.shadows++ }
  }
  return {
    name: 'pylons', busy: stream.busy,
    update(_dt, camera) {
      stream.update(camera); ctx.renderer.getDrawingBufferSize(view.value); const p = camera.position
      if (drawn === version && range === quality.range && last.distanceTo(p) < STEP) return
      drawn = version; range = reach.value = quality.range; last.copy(p); fill(p)
    },
  }
}
export default make
