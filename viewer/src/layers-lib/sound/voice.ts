/** What the page and the mixer (an audio worklet) say to each other. No code to speak of here: both sides load it. */
export const VOICES = 32 // sounds at once
/** Numbers a voice, posted as one block: */
export const FIELDS = 13, /** changes with every new sound, 0 = nobody */ ID = 0, /** number of a sound made in advance (shots.ts, NAMES), or MACHINE + one of MACHINES */ WHAT = 1, /** when it starts, in the audio clock's seconds; one that goes round starts anywhere in itself */ START = 2,
  /** 1 = as loud as 94 dB; distance, walls and all counted in */ GAIN = 3, /** -1 left .. 1 right; 2 = from all around */ PAN = 4, /** Hz above which little is left: air, walls */ CUT = 5, /** Doppler */ RATE = 6, /** how much goes into the street's echo */ ECHO = 7,
  /** machines: m/s */ SPEED = 8, /** 0..1 how hard it works, where the speed alone does not say it */ EFFORT = 9, /** 0..1, always the same for the same thing */ SEED = 10, /** 0..1 wet road */ WET = 11, /** what is special to one machine */ MORE = 12
export const MACHINE = 1000
export const MACHINES = ['car', 'electric', 'van', 'truck', 'bus', 'trolley', 'motorcycle', 'bicycle', 'linear', 'inverter', 'canada', 'train', 'wagons', 'locomotive', 'motorboat', 'ferry', 'seabus', 'ship', 'propeller', 'jet', 'helicopter', 'siren', 'city', 'wind', 'rail bell'] as const
export type Machine = typeof MACHINES[number]
export const machine = Object.fromEntries(MACHINES.map((m, i) => [m, MACHINE + i])) as Record<Machine, number>
export type Said = { waves: [number, Float32Array][] } | { voices: Float64Array } | { /** the user's loudness 0..1, metres between the fronts, how much comes back 0..1 */ room: [number, number, number] } | { port: MessagePort }
export interface Heard { /** share of the time one block may take */ load: number; /** loudness at the ear, dB */ ear: number; /** loudest sample since the last report */ peak: number; voices: number }
