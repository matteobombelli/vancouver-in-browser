/** What someone on foot meets. Layers that open rooms fill it while a room is near; layers/fly.ts reads it in walking mode. World metres. */
export interface Room {
  /** The floor: a corner, the two edges from it, and the level. Inside it the walker stands on `y`, and building walls no longer count. */
  x: number; z: number; ux: number; uz: number; vx: number; vz: number; y: number
  /** Everything one can't walk through: party walls, back wall, counters, tables. Six numbers each: x0, z0, x1, z1, bottom, top (bottom and top are heights in the world). A box is four of them; leave out what is lower than 0.3 m. */
  walls: Float32Array
  /** Openings in the front: middle of the threshold, its level, half the free width, and the unit vector pointing out to the street. */
  doors: { x: number; y: number; z: number; half: number; nx: number; nz: number }[]
}
export const rooms = new Set<Room>()
/** true while the camera walks; layers may keep doors open for it */
export const walker: { on: boolean, x: number, y: number, z: number, toggle?: () => void } = { on: false, x: 0, y: 0, z: 0 }
