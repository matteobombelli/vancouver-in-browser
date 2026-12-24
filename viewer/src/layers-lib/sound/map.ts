import { table, type Table } from '../life/table'
/** What stands still round the camera and matters to the ear, worked out in a worker (ears.worker.ts) from published files. No three.js, no browser: tests use it under Node. */
export const CELL = 6, WIDE = 256 // metres a cell of the heights, cells a side
/** Numbers a crossing: both ends (x, z), height, the signal's offset, axis and axes, what it gives (pipeline/life/sounds.py: 1 sound, 2 tick, 4 melody), 1 = one crosses north-south */
export const CROSS = 10, WALKWAYS = 4 // and a walkway's piece: x, z, half its width, kind
export interface Around { x: number; z: number; crossings: Float32Array; /** x, z, number in `kinds` */ places: Float32Array; kinds: string[]; /** pieces of soft walkway near by, for the sound of one's own steps */ ways: Float32Array; /** corner of the heights in world metres; top of whatever is built in each cell, metres, -99 = nothing */ x0: number; z0: number; tops: Float32Array; /** level crossings of the railway: x, z, and up to 8 times [from, to] in seconds of the hour, -1 = none */ gates: Float32Array }
export type Job = { type: 'fixed'; sound: ArrayBuffer; note: { places: string[] }; rides: ArrayBuffer | null } | { type: 'tile'; layer: 'walks' | 'b' | 'far'; name: string; data: ArrayBuffer } | { type: 'around'; x: number; z: number }
const REACH: Record<string, number> = { beach: 700, shore: 90, playground: 220, schoolyard: 260, fountain: 130, switch: 260, cafe: 45, bar: 45 }, WALKED = .05, GRID = 60 // metres; metres a unit of a walk's place
/** Which way one walks when one crosses: north-south or east-west, as the city means it. Downtown's streets lie at 45 degrees, and there those running to the north-east (Burrard, Granville) are the north-south ones; New Westminster's lie the other way about. */
export function northSouth(dx: number, dz: number, x: number, z: number) { const a = (Math.atan2(dx, -dz) * 180 / Math.PI + 360) % 180, newWest = x > 13000 && x < 18000 && z > 2500 && z < 7000; return newWest ? a > 95 || a < 5 : a < 67 || a > 157 }
export class CityMap {
  private cross = new Map<number, number[]>(); private xz: ArrayLike<number> = []; private gives: ArrayLike<number> = []; private place: ArrayLike<number> = []; private what: ArrayLike<number> = []; private kinds: string[] = []; private gates: Table | undefined; private walks = new Map<string, { crossings: number[]; ways: Float32Array }>(); private built = new Map<string, Float32Array>()
  fixed(sound: ArrayBuffer, places: string[], rides: ArrayBuffer | null) { const t = table(sound); this.xz = t.cross.data; this.gives = t.gives.data; this.place = t.place.data; this.what = t.what.data; this.kinds = places; if (rides) { const r = table(rides); if (r.gate && r.shut0 && r.shut) this.gates = r } for (let i = 0; i < this.gives.length; i++) { const k = this.key(this.xz[i * 2], this.xz[i * 2 + 1]), l = this.cross.get(k); if (l) l.push(i); else this.cross.set(k, [i]) } }
  private key(x: number, z: number) { return Math.floor(x / GRID) * 4096 + Math.floor(z / GRID) }
  /** Is this crossing one that speaks? OpenStreetMap's nearest crossing at a signal within 14 m says so; one it does not know keeps quiet. */
  private says(x: number, z: number) { let best = 14, g = 0; for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const n of this.cross.get(this.key(x + i * GRID, z + j * GRID)) ?? []) { const d = Math.hypot(this.xz[n * 2] - x, this.xz[n * 2 + 1] - z); if (d < best) { best = d; g = this.gives[n] } } return g }
  tile(layer: 'walks' | 'b' | 'far', name: string, data: ArrayBuffer) {
    const [e, n] = name.split('_').map(Number), key = `${layer}/${name}`
    if (layer === 'walks') {
      const t = table(data), cx = e - 491000 + 750, cz = 5456000 - n - 750, first = t.first.data, xz = t.xz.data, y = t.y.data, crossings: number[] = [], ways: number[] = []
      for (let w = 0; w < t.kind.rows; w++) {
        const a = first[w], b = first[w + 1] - 1, kind = t.kind.data[w], X = (i: number) => cx + xz[i * 2] * WALKED, Z = (i: number) => cz + xz[i * 2 + 1] * WALKED
        if (kind === 3) { if (t.guard.data[w] === 1) { const g = this.says((X(a) + X(b)) / 2, (Z(a) + Z(b)) / 2); if (g) crossings.push(X(a), Z(a), X(b), Z(b), y[a] * .025 - 50, t.sig.data[w * 3], t.sig.data[w * 3 + 1], t.sig.data[w * 3 + 2], g, +northSouth(X(b) - X(a), Z(b) - Z(a), X(a), Z(a))) } }
        else if (kind === 2 || kind === 7 || kind === 8 || kind === 1) for (let i = a; i < b; i++) { const L = Math.hypot(X(i + 1) - X(i), Z(i + 1) - Z(i)), k = Math.max(1, Math.round(L / 3)); for (let j = 0; j < k; j++) ways.push(X(i) + (X(i + 1) - X(i)) * j / k, Z(i) + (Z(i + 1) - Z(i)) * j / k, 1.6, kind) } // only where it is not hard pavement
      }
      this.walks.set(key, { crossings, ways: new Float32Array(ways) })
    } else { // boxes of buildings: REC in pipeline/buildings/pack.py
      const size = layer === 'b' ? 1500 : 6000, v = new DataView(data), k = Math.floor(data.byteLength / 20), o = new Float32Array(k * 6)
      for (let i = 0; i < k; i++) { const p = i * 20, wide = v.getUint8(p + 16) & 128, eave = v.getUint8(p + 8) ** 2 / 256, ridge = v.getUint8(p + 9) * .1; o.set([e - 491000 + v.getUint16(p, true) / 65535 * size, 5456000 - n - size + v.getUint16(p + 2, true) / 65535 * size, v.getUint16(p + 4, true) * (wide ? .025 : .01) - 50 + eave + ridge * .5, (v.getUint8(p + 10) / 16) ** 2, (v.getUint8(p + 11) / 16) ** 2, v.getUint8(p + 12) * Math.PI / 256], i * 6) }
      this.built.set(key, o)
    }
    if (this.walks.size > 9) this.walks.delete(this.walks.keys().next().value!); if (this.built.size > 14) this.built.delete(this.built.keys().next().value!)
  }
  around(x: number, z: number): Around {
    const x0 = Math.round(x / 96) * 96 - CELL * WIDE / 2, z0 = Math.round(z / 96) * 96 - CELL * WIDE / 2, tops = new Float32Array(WIDE * WIDE).fill(-99), cs: number[] = [], ps: number[] = [], ws: number[] = [], gs: number[] = [], far = CELL * WIDE
    for (const o of this.built.values()) for (let i = 0; i < o.length; i += 6) {
      const px = o[i] - x0, pz = o[i + 1] - z0, top = o[i + 2], L = o[i + 3], W = o[i + 4], r = (L + W) / 2; if (px < -r || pz < -r || px > far + r || pz > far + r) continue
      const ux = Math.cos(o[i + 5]), uz = -Math.sin(o[i + 5]), hl = L / 2 + 1, hw = W / 2 + 1, bx = Math.abs(ux) * hl + Math.abs(uz) * hw, bz = Math.abs(uz) * hl + Math.abs(ux) * hw
      for (let j = Math.max(0, Math.floor((pz - bz) / CELL)); j <= Math.min(WIDE - 1, (pz + bz) / CELL); j++) for (let k = Math.max(0, Math.floor((px - bx) / CELL)); k <= Math.min(WIDE - 1, (px + bx) / CELL); k++) { const dx = (k + .5) * CELL - px, dz = (j + .5) * CELL - pz; if (Math.abs(dx * ux + dz * uz) <= hl && Math.abs(dx * uz - dz * ux) <= hw && tops[j * WIDE + k] < top) tops[j * WIDE + k] = top }
    }
    for (const w of this.walks.values()) { const c = w.crossings; for (let i = 0; i < c.length; i += CROSS) if (Math.hypot((c[i] + c[i + 2]) / 2 - x, (c[i + 1] + c[i + 3]) / 2 - z) < 260) for (let k = 0; k < CROSS; k++) cs.push(c[i + k]); const q = w.ways; for (let i = 0; i < q.length; i += WALKWAYS) if (Math.abs(q[i] - x) < 80 && Math.abs(q[i + 1] - z) < 80) ws.push(q[i], q[i + 1], q[i + 2], q[i + 3]) }
    for (let i = 0; i < this.what.length; i++) { const px = this.place[i * 2], pz = this.place[i * 2 + 1], k = this.what[i]; if (Math.abs(px - x) < 760 && Math.abs(pz - z) < 760 && Math.hypot(px - x, pz - z) < REACH[this.kinds[k]] + 60) ps.push(px, pz, k) }
    if (this.gates) { const g = this.gates.gate.data, s0 = this.gates.shut0.data, s = this.gates.shut.data; for (let i = 0; i < this.gates.gate.rows; i++) if (Math.hypot(g[i * 2] / 100 - x, g[i * 2 + 1] / 100 - z) < 700) { const t = Array(16).fill(-1); for (let k = s0[i], n = 0; k < s0[i + 1] && n < 16; k++) { t[n++] = s[k * 2]; t[n++] = s[k * 2 + 1] } gs.push(g[i * 2] / 100, g[i * 2 + 1] / 100, ...t) } }
    return { x, z, crossings: new Float32Array(cs), places: new Float32Array(ps), kinds: this.kinds, ways: new Float32Array(ws), x0, z0, tops, gates: new Float32Array(gs) }
  }
}
