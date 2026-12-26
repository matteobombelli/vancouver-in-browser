import { DataTexture, FloatType, NearestFilter, RGBAFormat, type Vector3 } from 'three'
import type { Ctx } from '../../../core/types'
import type { Fleet } from '../host'
import { chance } from '../sim/world'
import { BRAKE, DOORS, FRESH, LEFT, LOOK, MORE, MOVE, BITS, PARKED, PITCH, RIGHT, ROW, SEED, SLOTS, SPEED, STEP, WAY, WHAT, WRAP, X, Y, YAW, Z } from '../state'
import { WEAR } from './build'
import { KIND, KINDS } from './kinds'
/** What the simulation does not say about a vehicle, worked out once a state (10 a second): its colours, who sits on it, and how it leans, steers, dives, pedals and opens its doors, all smoothed.
 *  TEXELS a slot: [steer, lean, dive, crank] before, the same now, [doors before, doors now, flags, paint], [clothes above, below, skin, hair], [helmet, bag, rims, height], how much higher the road is AHEAD metres in front of the bumper before, the same now. Colours are sRGB numbers. */
export const TEXELS = 7, AHEAD = [4, 9, 16, 25]
/** Metres from the camera within which lamps light up the road. */ export const POOL = 160
/** flags: 1 brake, 2 left, 4 right, 8 blue lights, 16 parked, and `wears` times 32: bit WEAR.x */ const WEARS = 32
const TWO = new Set(['motorcycle', 'city bike', 'road bike', 'e-bike', 'cargo bike', 'scooter', 'share bike'].map(n => KIND[n])), CYCLE = new Set([...TWO].filter(k => k !== KIND.motorcycle)), BLUE = new Set([KIND.police, KIND.ambulance, KIND['fire engine']])
const pick = (list: [number, number][], x: number) => { let s = 0; for (const e of list) s += e[1]; x *= s; for (const [v, w] of list) if ((x -= w) < 0) return v; return list[0][0] }
/** as the parked ones (pipeline/cars/pack.py, layers-lib/life/vehicles/cars.ts) */ const CARS: [number, number][] = [[0xdfe1e2, 27.7], [0x9da1a6, 9.8], [0x5c6066, 19.6], [0x16181c, 20.5], [0x1b3d78, 11.6], [0x981a16, 8], [0x1f4a37, 1.7], [0xa39474, 1.3]]
const PAINT: Record<string, [number, number][]> = { taxi: [[0xe2a916, 6], [0xe4e6e6, 4]], police: [[0xe6e8ea, 1]], ambulance: [[0xe8eaea, 1]], 'fire engine': [[0xa81812, 1]], delivery: [[0xdfe1e2, 7], [0x9da1a6, 1], [0x2a3038, 1], [0x3c5a7a, .7], [0x54412c, .6]], truck: [[0xe0e2e3, 7], [0x23467e, 1], [0x8c1c18, 1], [0x2b2e33, 1]], garbage: [[0xdfe2e2, 3], [0x2d6a46, 1]], concrete: [[0xdfe1e2, 3], [0x1f4d86, 1], [0xc9661c, 1]], tractor: [[0xdfe1e2, 4], [0x1c3a78, 2], [0x8e1a16, 2], [0x1a1c20, 2], [0x24523c, 1]],
  bus: [[0xe3e6e8, 3], [0xb9bfc4, 2]], motorcycle: [[0x15171a, 5], [0x9a1a16, 2], [0x1f3f86, 1.5], [0xc7cacc, 1], [0xc8641a, .6]], 'share bike': [[0x1f9fb0, 1]], 'cargo bike': [[0x23262a, 2], [0x2f5f4c, 1], [0xd8d2c0, 1]], bike: [[0x1b1d20, 5], [0x9da1a5, 2], [0x2b4f86, 2], [0xa3241c, 2], [0x2f6a52, 1.4], [0xe3e2da, 1.5], [0xd9862a, .7], [0x5fa3b5, .8]] }
const BODY: [number, number][] = [[0xe4e6e7, 7], [0xc9ced1, 2], [0x8d9296, 1]], HAUL: [number, number][] = [[0xdadddf, 5], [0x2f7048, 3], [0x2d5c94, 1.5]], DRUM: [number, number][] = [[0x1f4d86, 2], [0xb5301f, 2], [0x2f7048, 1.4], [0xd08a22, 1]]
const TOPS: [number, number][] = [[0x23272d, 5], [0x3f4a56, 3], [0x27405f, 3], [0xd7d8d4, 2.4], [0x8e9499, 2], [0x7a2a26, 1.4], [0x3e5b46, 1.6], [0xd8e04a, 1.3], [0xe2701e, .8], [0x5b86a8, 1.4], [0xb08f63, 1], [0x6d4b6e, .8]]
const TROUSERS: [number, number][] = [[0x1f2226, 5], [0x2c3a4e, 4], [0x4a4e52, 2], [0x7b6d57, 1.4], [0x43506a, 2]], SKINS: [number, number][] = [[0xe0b393, 3], [0xc99572, 3], [0xe8c3a4, 2.6], [0xa8714d, 2], [0x7a4d33, 1.6], [0x53341f, 1]], HAIRS: [number, number][] = [[0x17130f, 5], [0x35251a, 3], [0x5d4129, 2], [0x96734a, 1], [0x9a9896, 1.2]], HELMETS: [number, number][] = [[0xe4e5e3, 3], [0x1c1e22, 4], [0xa9201c, 1], [0x2a5a9a, 1], [0xd3dc3a, 1], [0x6a7076, 1.3]], BAGS: [number, number][] = [[0x1e2125, 4], [0x3a4a3c, 1.4], [0x7c3a22, 1], [0xb7391f, .6], [0x2c4468, 1]]
const near = (x: number, most: number) => x > most ? most : x < -most ? -most : x
export class Looks {
  readonly data = new Float32Array(SLOTS * TEXELS * 4); readonly texture = new DataTexture(this.data, ROW * TEXELS, SLOTS / ROW, RGBAFormat, FloatType)
  private who = new Float64Array(SLOTS).fill(-1); private yaw = new Float32Array(SLOTS); private way = new Float32Array(SLOTS); private fast = new Float32Array(SLOTS); private push = new Float32Array(SLOTS); private lit = new Uint8Array(SLOTS)
  constructor() { this.texture.minFilter = this.texture.magFilter = NearestFilter; this.texture.generateMipmaps = false; this.texture.needsUpdate = true }
  /** Colours and belongings of whoever has just taken slot i. */
  private dress(i: number, kind: number, seed: number) {
    const o = i * TEXELS * 4, d = this.data, c = (n: number) => chance(seed * 64 + n), name = KINDS[kind].name, two = TWO.has(kind), motor = kind === KIND.motorcycle
    d[o + 11] = pick(PAINT[name] ?? (/bus|trolley|shuttle/.test(name) ? PAINT.bus : CYCLE.has(kind) ? PAINT.bike : CARS), c(1))
    d[o + 12] = two ? pick(TOPS, c(2)) : pick(name === 'garbage' ? HAUL : name === 'concrete' ? DRUM : BODY, c(2)); d[o + 13] = pick(TROUSERS, c(3)); d[o + 14] = pick(SKINS, c(4)); d[o + 15] = pick(HAIRS, c(5)); d[o + 16] = pick(HELMETS, c(6)); d[o + 17] = pick(BAGS, c(7))
    d[o + 18] = pick([[0xffffff, 6], [0x4a4c50, 3], [0xb0b2b5, 2]], c(8)); d[o + 19] = kind < 5 ? .95 + .1 * c(9) : 1
    let wears = 1 << WEAR.always; if (two) { const safe = motor || c(10) < (kind === KIND['share bike'] || kind === KIND.scooter ? .45 : .82); wears |= safe ? 1 << WEAR.helmet : 1 << WEAR.bare; if (!motor) { if (c(11) < (kind === KIND['road bike'] || kind === KIND['share bike'] ? .04 : .38)) wears |= 1 << WEAR.bag; if (c(12) < .3) wears |= 1 << WEAR.pack; if (c(13) < .32) wears |= 1 << WEAR.long } }
    this.data[o + 10] = wears * WEARS // the five lamp bits are added below
  }
  /** Where the light of its lamps falls: the ground, or, on a bridge, straight on. */
  private ahead(i: number, m: number, move: Float32Array, L: number, fresh: boolean, groundAt: Ctx['groundAt']) {
    const d = this.data, o = i * TEXELS * 4 + 20, x = move[m + X], z = move[m + Z], here = groundAt(x, z), sx = -Math.sin(move[m + YAW]), sz = -Math.cos(move[m + YAW]), up = Math.sin(move[m + PITCH]), bridge = here === null || Math.abs(here - move[m + Y]) > .7
    for (let j = 0; j < 4; j++) { const far = L / 2 + AHEAD[j], there = bridge ? null : groundAt(x + sx * far, z + sz * far), h = there === null ? up * far : there - here!; d[o + j] = fresh ? h : d[o + 4 + j]; d[o + 4 + j] = h }
  }
  /** Call it for every new state. */
  step(f: Fleet, time: number, eye: Vector3, groundAt: Ctx['groundAt'] | undefined) {
    const { move, look } = f, d = this.data
    for (let i = 0; i < SLOTS; i++) {
      const kind = look[i * LOOK + WHAT]; if (kind < 0) { this.who[i] = -1; continue }
      const o = i * TEXELS * 4, m = i * MOVE, seed = look[i * LOOK + SEED], who = (kind * 65536 + seed) * 4096 + Math.floor(look[i * LOOK + 3]), bits = move[m + BITS], v = move[m + SPEED], isNew = this.who[i] !== who, fresh = isNew || (bits & FRESH) > 0
      if (isNew) { this.who[i] = who; this.dress(i, kind, seed) }
      if (fresh) { this.yaw[i] = move[m + YAW]; this.way[i] = move[m + WAY]; this.fast[i] = v; this.push[i] = 0; for (let j = 0; j < 8; j++) d[o + j] = 0; d[o + 3] = d[o + 7] = chance(seed) * 6.28; d[o + 8] = d[o + 9] = bits & DOORS ? 1 : 0 }
      const turn = (move[m + YAW] - this.yaw[i] + 9.42477796) % 6.28318531 - 3.14159265, yawing = turn / STEP; let on = move[m + WAY] - this.way[i]; if (on < -WRAP / 2) on += WRAP
      this.push[i] += ((v - this.fast[i]) / STEP - this.push[i]) * .3; this.yaw[i] = move[m + YAW]; this.way[i] = move[m + WAY]; this.fast[i] = v
      const two = TWO.has(kind), cycle = CYCLE.has(kind), K = KINDS[kind], push = this.push[i], out = v * yawing
      for (let j = 0; j < 4; j++) d[o + j] = d[o + 4 + j]
      if (v > .4) d[o + 4] += (near(Math.atan(yawing * (K.front + K.rear) / Math.max(v, 1.2)), .6) - d[o + 4]) * .4
      // two wheels lean in and, standing, over to the foot on the ground; a car's body leans out; a low-floor bus kneels at its doors
      d[o + 5] += ((two ? v < .3 ? .09 : near(Math.atan(out / 9.8), .5) : near(out * -.007, .035) - (K.on === 4 ? d[o + 9] * .02 : 0)) - d[o + 5]) * .35
      d[o + 6] += ((two ? 0 : near(push * .0045, .018)) - d[o + 6]) * .35
      if (cycle) { const coasts = push < -.35 || v > 8.5 || Math.sin(time * .23 + seed) > .72; if (!coasts) d[o + 7] += on * 6.28318531 / 4.9; if (d[o + 3] > 60) { d[o + 3] -= 50.2654825; d[o + 7] -= 50.2654825 } }
      if (groundAt) { const dx = move[m + X] - eye.x, dz = move[m + Z] - eye.z, lit = dx * dx + dz * dz < POOL * POOL; if (lit) this.ahead(i, m, move, K.L, fresh || !this.lit[i], groundAt); this.lit[i] = lit ? 1 : 0 }
      d[o + 8] = d[o + 9]; const open = two ? v < .3 : K.on === 4 && (bits & DOORS) > 0, step = STEP / (two ? .5 : 1.3); d[o + 9] = near(d[o + 9] + (open ? step : -step), 1); if (d[o + 9] < 0) d[o + 9] = 0
      const own = KINDS[kind].name.endsWith('tail') || kind === KIND.trailer ? move[Math.max(0, look[i * LOOK + MORE]) * MOVE + BITS] | bits : bits // what is drawn behind shows the lamps of what pulls it
      d[o + 10] = Math.floor(d[o + 10] / WEARS) * WEARS + ((own & BRAKE ? 1 : 0) + (own & LEFT ? 2 : 0) + (own & RIGHT ? 4 : 0) + (BLUE.has(kind) && own & DOORS ? 8 : 0) + (own & PARKED ? 16 : 0))
    }
    this.texture.needsUpdate = true
  }
}
