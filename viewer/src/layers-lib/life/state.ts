/** What the simulation (a worker) and the page say to each other. No three.js here. */
export const STEP = .1 // s of city time from one state to the next
export const SLOTS = 4096, ROW = 64 // most vehicles, and most people, at once; slots in one row of the textures
/** A thing keeps its slot while it lives. After every step MOVE numbers a slot, all in world metres and radians: */
export const MOVE = 8, X = 0, Y = 1, Z = 2, /** 0 = faces -z (north), grows counterclockwise seen from above, as three's rotation.y */ YAW = 3, /** nose up */ PITCH = 4, /** m/s, along the way it faces */ SPEED = 5,
  /** metres covered so far, 0 to WRAP: turns wheels and swings legs */ WAY = 6, WRAP = 1024, BITS = 7
/** BITS, added up. FRESH: put here this very step, so there is nothing to move from. */
export const FRESH = 1, BRAKE = 2, LEFT = 4, RIGHT = 8, DOORS = 16, /** 5 bits for a pose (people) or whatever the vehicle needs, times 32 */ POSE = 32, /** a vehicle: it stands at the end of its street with everything off, nobody at the wheel */ PARKED = POSE
/** Set when a slot is taken or freed, LOOK numbers a slot. WHAT: which model (vehicles/kinds.ts, people/kinds.ts), -1 = nobody. SEED 0..65535: paint, clothes, size. MORE: a route's sign, what someone carries. BORN: city time at which it came, to fade it in. */
export const LOOK = 4, WHAT = 0, SEED = 1, MORE = 2, BORN = 3
/** Page -> worker */
export type Order =
  | { type: 'tile'; layer: 'roads' | 'walks'; name: string; /** world x, z of its middle */ x: number; z: number; note: any; data: ArrayBuffer }
  | { type: 'drop'; layer: 'roads' | 'walks'; name: string }
  | { type: 'rails'; gate: Int32Array; shut0: Uint32Array; shut: Uint16Array }
  | { type: 'step'; now: Now; /** arrays to fill, given back */ moves: ArrayBuffer[] }
export interface Now {
  /** day.u.uDayTime at the moment this state is shown: the signals' clock */ time: number
  hour: number; night: number
  eye: [number, number, number]; /** where it looks, unit vector */ gaze: [number, number, number]
  /** quality.range: below 1 the machine is slow, have fewer about */ range: number
  /** the user is on foot: an obstacle, eyes 1.7 m above their feet */ foot: boolean
  /** core/weather.ts: rain and snow 0..1, ground wet 0..1, degrees C. Missing in old test runs = dry and mild */ rain?: number; snow?: number; wet?: number; warm?: number
}
/** Worker -> page. `looks` only when one has changed. */
export interface State { type: 'state'; moves: [vehicles: ArrayBuffer, people: ArrayBuffer]; looks?: [vehicles: Float32Array, people: Float32Array]; /** route signs by number, when a new one came up */ signs?: string[]; counts: [vehicles: number, people: number]; /** what the step took */ ms: number }
