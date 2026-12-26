import type { Camera } from 'three'
import { ORIGIN } from './types'
/** Records per 1.5 km source tile, from pipeline/common/parts.py: /tiles/<layer>/index.json and <SRC>.bin.
 *  A tile is fetched when the camera comes within `reach` metres of it (flat distance), and dropped 1 km beyond that.
 *  `add` is a generator: yield every few hundred records and the work is spread out, at most 2 ms a frame. It must sort things into cells it can find again;
 *  `drop` forgets them. Cells of 50, 100, 125, 250 or 500 m never straddle two tiles if they start at a multiple of their size in world x and z. */
export interface Index { stride: number; fields: [string, string, number][]; tiles: Record<string, any>; [k: string]: any }
/** `up`: metres to add to the tile's heights, for a tile up in the mountains */
export interface Tile { up: number; name: string; /** world x of the west edge, z of the north edge */ x: number; z: number; own: any }
export async function parts(layer: string, reach: number, setup: (head: Index) => { add: (t: Tile, d: DataView) => Iterator<unknown>; drop: (t: Tile) => void }) {
  const head: Index = await fetch(`/tiles/${layer}/index.json`).then(r => { if (!r.ok) throw new Error(`${layer} ${r.status}`); return r.json() }), { add, drop } = setup(head)
  const all = Object.entries(head.tiles).map(([name, own]) => { const [e, n] = name.split('_').map(Number); return { t: { up: own?.up ?? 0, name, x: e - ORIGIN.e, z: ORIGIN.n - n - 1500, own } as Tile, state: 'away' as 'away' | 'coming' | 'here' } })
  const queue: { s: typeof all[0]; work: Iterator<unknown> }[] = [], near = reach ** 2, far = (reach + 1000) ** 2; let pending = 0, atX = 1e9, atZ = 0
  return {
    head, busy: () => pending > 0,
    /** Call every frame. True when a tile has just been finished or dropped: refill then. */
    update(camera: Camera) {
      let changed = false; const p = camera.position, gone = (p.x - atX) ** 2 + (p.z - atZ) ** 2 > 400; if (gone) { atX = p.x; atZ = p.z } // the tiles are looked through every 20 m: reach has that much to spare
      if (gone) for (const s of all) {
        const x = Math.max(s.t.x - p.x, 0, p.x - s.t.x - 1500), z = Math.max(s.t.z - p.z, 0, p.z - s.t.z - 1500), d = x * x + z * z
        if (s.state === 'away' && d < near) {
          s.state = 'coming'; pending++
          fetch(`/tiles/${layer}/${s.t.name}.bin`).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.arrayBuffer() }).then(b => { queue.push({ s, work: add(s.t, new DataView(b)) }) }, e => { console.error('tile failed', layer, s.t.name, e); pending-- })
        } else if (s.state === 'here' && d > far) { s.state = 'away'; drop(s.t); changed = true }
      }
      const t0 = performance.now()
      while (queue.length && performance.now() - t0 < 2) {
        let done: boolean | undefined = true; try { done = queue[0].work.next().done } catch (e) { console.error('tile broken', layer, queue[0].s.t.name, String(e)) } // its other records stay
        if (done) { queue.shift()!.s.state = 'here'; pending--; changed = true }
      }
      return changed
    },
  }
}
/** Byte offsets of the fields by name. */
export const offsets = (h: Index): Record<string, number> => Object.fromEntries(h.fields.map(f => [f[0], f[2]]))
