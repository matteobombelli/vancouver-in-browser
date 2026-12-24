/** The vehicles there are: WHAT in the state = index here. Shared by the simulation (how long, how quick) and the models (vehicles/). Sizes of cars as the parked ones (layers/cars.ts). No three.js here.
 *  A thing in two parts (long bus, truck with trailer, someone towing) takes two slots: `tail` is the kind of the second, which follows the joint; MORE of the tail = slot of the head. */
export interface Kind { name: string; /** metres */ L: number; W: number; H: number; /** centre of the thing to its front and rear axle (its place in the state is midway between the ends, on the ground) */ front: number; rear: number
  /** share of ordinary traffic on a main road; 0 = comes only as something special */ share: number; /** bit in the lanes' `allow` */ on: 1 | 2 | 4 | 8; /** m/s2 */ quick: number; brakes: number; tail?: number; /** joint, metres from the head's centre back, and from the tail's centre forward */ joint?: [number, number] }
const k = (name: string, L: number, W: number, H: number, front: number, rear: number, share: number, on: Kind['on'], quick = 2, brakes = 3, more: Partial<Kind> = {}): Kind => ({ name, L, W, H, front, rear, share, on, quick, brakes, ...more })
export const KINDS: Kind[] = [
  k('hatchback', 4.3, 1.8, 1.5, 1.33, 1.33, 16, 1), k('sedan', 4.8, 1.84, 1.45, 1.49, 1.49, 26, 1), k('suv', 4.7, 1.92, 1.72, 1.46, 1.46, 32, 1), k('van', 5.2, 2, 2.2, 1.61, 1.61, 6, 1), k('pickup', 5.6, 2, 1.92, 1.74, 1.74, 9, 1),
  k('taxi', 4.8, 1.84, 1.6, 1.49, 1.49, 2, 1),
  k('delivery', 6.2, 2.05, 2.75, 2.1, 1.9, 4, 2, 1.6), k('truck', 8.5, 2.45, 3.4, 3, 2.2, 3, 2, 1.2, 2.5), k('garbage', 9.2, 2.5, 3.5, 3.3, 2.3, .3, 2, 1, 2.5), k('concrete', 9, 2.5, 3.7, 3.2, 2.4, .5, 2, 1, 2.5),
  k('bus', 12.2, 2.6, 3.15, 3.7, 2.7, 0, 4, 1.1, 1.6), k('trolley', 12.2, 2.6, 3.4, 3.7, 2.7, 0, 4, 1.2, 1.6),
  k('long bus', 10.6, 2.6, 3.15, 2.6, 2.6, 0, 4, 1.1, 1.6, { tail: 13, joint: [5.9, 3.9] }), k('long bus tail', 6.6, 2.6, 3.15, 0, .1, 0, 4), k('long trolley', 10.6, 2.6, 3.4, 2.6, 2.6, 0, 4, 1.2, 1.6, { tail: 15, joint: [5.9, 3.9] }), k('long trolley tail', 6.6, 2.6, 3.4, 0, .1, 0, 4),
  k('shuttle', 7.6, 2.3, 2.9, 2.4, 1.9, 0, 4, 1.4, 2),
  k('tractor', 6.2, 2.5, 3.6, 2.1, 1.9, .5, 2, .8, 2, { tail: 18, joint: [1.9, 6] }), k('trailer', 13.6, 2.55, 4, 0, 4.2, 0, 2),
  k('motorcycle', 2.15, .8, 1.5, .7, .7, .7, 1, 3, 4),
  // bicycles: with their riders. 1.8 m long
  k('city bike', 1.8, .6, 1.75, .52, .52, 0, 8, .9, 2), k('road bike', 1.75, .5, 1.65, .5, .5, 0, 8, 1.1, 2.5), k('e-bike', 1.85, .62, 1.75, .55, .55, 0, 8, 1.5, 2.5), k('cargo bike', 2.4, .7, 1.75, .9, .7, 0, 8, .8, 2), k('scooter', 1.2, .5, 1.85, .45, .45, 0, 8, 1.4, 2.5), k('share bike', 1.8, .62, 1.75, .52, .52, 0, 8, .9, 2),
  // now and then; blue lights only when the simulation sets DOORS on them
  k('police', 4.7, 1.92, 1.9, 1.46, 1.46, .2, 1, 3, 4), k('ambulance', 6.6, 2.2, 2.9, 2.1, 1.9, .1, 1, 2, 3), k('fire engine', 9.5, 2.5, 3.3, 3.2, 2.4, .05, 2, 1.4, 2.5),
]
export const KIND = Object.fromEntries(KINDS.map((x, i) => [x.name, i])) as Record<string, number>
