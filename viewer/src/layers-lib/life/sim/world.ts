import { table, type Table } from '../table'
import type { Now } from '../state'
/** What traffic.ts and walkers.ts share. A tile gets a number when it comes; a row of a tile is known everywhere by key(tile, row). */
export interface Tile { no: number; name: string; x: number; z: number; note: any; t: Table; /** refs of this file -> tile numbers; -1 = not here (yet) */ near: Int32Array }
export const NONE = 0xffffffff, ROWS = 1 << 22
export const key = (tile: number, row: number) => tile * ROWS + row, tileOf = (k: number) => Math.floor(k / ROWS), rowOf = (k: number) => k % ROWS
export class Net {
  tiles: (Tile | undefined)[] = []; byName = new Map<string, Tile>(); /** grows with every tile that comes or goes */ version = 0
  add(name: string, x: number, z: number, note: any, data: ArrayBuffer) {
    let no = this.tiles.indexOf(undefined); if (no < 0) no = this.tiles.length
    const names: string[] = note?.near ?? [], t: Tile = { no, name, x, z, note, t: table(data), near: new Int32Array(names.length + 1).fill(-1) }
    this.tiles[no] = t; this.byName.set(name, t); this.version++; this.join(); return t
  }
  drop(name: string) { const t = this.byName.get(name); if (!t) return; this.byName.delete(name); this.tiles[t.no] = undefined; this.version++; this.join(); return t }
  private join() { for (const t of this.tiles) if (t) { t.near[0] = t.no; (t.note?.near as string[] | undefined)?.forEach((n, i) => { t.near[i + 1] = this.byName.get(n)?.no ?? -1 }) } }
  /** A ref found in tile t -> key, or -1 if there is none or its tile is not loaded. */
  to(t: Tile, ref: number) { if (ref === NONE) return -1; const no = t.near[ref >>> 24]; return no === undefined || no < 0 ? -1 : key(no, ref & 0xffffff) }
}
export const CAR = 6
/** numbers a person in `folk` */ export const FOLK = 4
export class World {
  roads = new Net(); walks = new Net(); now!: Now
  /** Crossings, by key in `walks`. Walkers write where on it people are or will be within the next seconds, or that somebody waits to cross (all of it): bits of parts(); */ on = new Map<number, number>()
  /** traffic writes in how many seconds the next vehicle that is not going to stop reaches it (missing = none in sight; below 0: a vehicle has waited long for people, those who are not on it yet let it go). */ gap = new Map<number, number>()
  /** Buses that stand at a stop with open doors, by a key of traffic's own: x, y, z = the front door, at the kerb. Traffic writes; walkers find the stop group (`spot_use` 1) within 25 m of it, and get on and off. */ bus = new Map<number, { slot: number; x: number; y: number; z: number; yaw: number; long: boolean; since: number }>()
  /** Vehicles on a crossing or with less than 6 m to go to one on their way, and every vehicle within 15 m of somebody in `folk`, CAR numbers each: x, z, yaw, half length, half width, speed (m/s). Traffic empties and fills it every step (more than fit: the nearest to the eye); walkers read it.
   *  A trailer and the back half of a long bus are entries of their own. */ cars = new Float32Array(CAR * 512); nCars = 0
   /** x, z and speed in x and z of everybody on a roadway outside a crossing (back lanes, shared streets), nearest to the eye first. Walkers fill it every step; drivers stay behind them at walking pace, or pass at 3 m/s where 1 m is free */ folk = new Float32Array(FOLK * 256); nFolk = 0
  /** Level crossings of the railways (tiles/rides/all.bin, comes once, may come late or never): `gate` x, z in cm; crossing i is closed from second shut[2k] to shut[2k + 1] of the hour (`now.time`) for k = shut0[i] .. shut0[i + 1] - 1, from 25 s before the train until 4 s after it. */
  rails?: { gate: Int32Array; shut0: Uint32Array; shut: Uint16Array }
}
/** The 32nds of a crossing `len` metres long that lie from a to b metres after its start, as bits. */
export const parts = (len: number, a: number, b: number) => { const k = 32 / Math.max(len, .1), i = Math.max(Math.floor(a * k), 0), j = Math.min(Math.floor(b * k), 31); return i > j ? 0 : 0xffffffff >>> 31 - j + i << i }
/** Where something that lives gets its place in the arrays: the same slot until it goes. */
export class Slots {
  free: number[] = []; top = 0; count = 0
  constructor(public most: number) {}
  take() { if (this.free.length) { this.count++; return this.free.pop()! } if (this.top < this.most) { this.count++; return this.top++ } return -1 }
  give(i: number) { this.free.push(i); this.count-- }
}
/** What each of the two simulations is. */
export interface Part { /** a tile of either net came or went */ changed(): void; /** dt = STEP */ step(dt: number): void; /** MOVE numbers a slot into `out` */ write(out: Float32Array): void; look: Float32Array; /** set when `look` has changed; the shell clears it */ news: boolean; count: number }
/** Repeatable chance: x -> 0..1 */
export const chance = (x: number) => { x = Math.imul(x ^ x >>> 15, 0x2c1b3c6d); x = Math.imul(x ^ x >>> 12, 0x297a2d39); return ((x ^ x >>> 15) >>> 0) / 4294967296 }
