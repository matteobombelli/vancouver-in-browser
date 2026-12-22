import { MAT } from './maker'
import type { Font } from './text'
import { pick, tone, WOODS, BLACK, WHITE, CHROME, BRASS, type Rng } from './furniture'
// What pipeline/interiors/pack.py says about a room, and the colours and materials it gets by trade.
export interface Bays { px: number; pitch: number; n: number; lo: number; hi: number; y0: number; y1: number; s0: number; s1: number }
export interface Shop { x: number; y: number; z: number; yaw: number; W: number; D: number; H: number; kind: string; seed: number; name: string; num: number; bays: Bays; back: number; panes: number; transom: number; frame: number; house: boolean
  door: { x: number; w: number; h: number; colour: number; /** 0 none, 1 single, 2 pair, 3 main door of a building, 4 front door of a home */ kind: number; form: number }; wall: number }
export interface Look { floor: number; floorMat: number; wall: number; wallMat: number; accent: number; accentMat: number; ceiling: number; ceilingMat: number; trim: number; wood: number; metal: number; seat: number; lamp: 'panel' | 'pot' | 'pendant' | 'strip' | 'track' | 'globe'; shade: number; light: number; power: number; font: Font; style: number; /** the lower part of the walls, where it differs: height, colour, material */ dado?: [number, number, number] }

const WARM = 0xffd9a8, SOFT = 0xffe8cc, COOL = 0xf2f6ff
const PALETTES: { [k: string]: number[][] } = { // wall, accent, seat, metal
  cosy: [[0xe9e2d3, 0x3f5148, 0x7a4a2e, BLACK], [0xd9cdb8, 0x7a3a2c, 0x33403c, BLACK], [0xf0ece2, 0x26384a, 0xb0793e, BRASS], [0xe4ded6, 0x8a5a3c, 0x4a4640, BLACK], [0xdfe3dc, 0x55684f, 0x94622f, BRASS], [0xefe6da, 0xb56a4a, 0x2e4644, BLACK]],
  dark: [[0x4a4440, 0x2b2320, 0x6a2a22, BRASS], [0x37423f, 0x1f2b29, 0x5a4030, BRASS], [0x5a4a40, 0x3a2418, 0x2a2a2c, BLACK], [0x3d4250, 0x22283a, 0x7a5a34, BRASS]],
  bright: [[0xf3f2ee, 0x2f77b5, 0x55595c, CHROME], [0xf1f1ee, 0x3f8f6a, 0x4a4d50, CHROME], [0xf4f2ec, 0xc8502e, 0x3a3c3f, CHROME], [0xeff1f2, 0x4a5a7a, 0x2f3336, CHROME], [0xf2efe8, 0xd09a2e, 0x47433e, CHROME]],
  calm: [[0xf0eeea, 0xc7b8a4, 0x9a8f80, BRASS], [0xeceeed, 0x8fa39a, 0x5f6b66, CHROME], [0xf2ede8, 0xd9b8a8, 0x7a6a62, BRASS], [0xe6e4e0, 0x55585c, 0x3a3c40, BLACK]],
}
const { planks, tile, checker, terrazzo, concrete, carpet, marble, herringbone, hex, paint, brick, subway, wood: WOOD, slats, wallpaper, ceiling: GRID } = MAT
const FLOORS: [string, [number, number][]][] = [
  ['grocery supermarket pharmacy laundry goods hardware electronics', [[0xd9d6cc, terrazzo], [0xcfd2d2, concrete], [0xe2dfd6, terrazzo], [0xb9b7b0, concrete]]], ['noodle fastfood', [[0xc9b79a, tile], [0x8f8a80, tile], [0xb5b2ab, checker], [0xa9a69e, concrete], [0xd8d4c8, hex]]],
  ['barber', [[0xc4c1ba, checker], [0x9a6b45, planks]]], ['bank clinic office travel', [[0x6a7078, carpet], [0xcfc8ba, tile], [0x7c746a, carpet], [0xb89468, planks]]], ['hotel offices flats', [[0xddd8ce, marble], [0xcfcac0, terrazzo], [0xb8b0a4, marble], [0xc9b79a, tile]]],
  ['gym', [[0x35373a, carpet], [0x2f3134, concrete]]], ['garage vacant', [[0x9a9a96, concrete]]], ['hall library', [[0xb08a5c, planks], [0xcfc8ba, tile], [0x5f6b72, carpet]]], ['worship', [[0x8a5a34, planks], [0x7a2f2a, carpet]]],
  ['clothes shoes gallery optician', [[0xc9a677, planks], [0xb9b7b0, concrete], [0xe0dcd2, terrazzo], [0xa5784a, herringbone]]], ['house', [[0xa5784a, planks], [0x7d5636, planks], [0xc49a66, planks], [0xb07d4a, herringbone], [0xb8ad9a, carpet]]],
  ['', [[0xa5784a, planks], [0x7d5636, planks], [0xc49a66, planks], [0xa9a69e, concrete], [0xb07d4a, herringbone], [0xd8d4c8, hex], [0xb5b2ab, checker]]],
]
export function look(kind: string, r: Rng): Look {
  const is = (s: string) => s.split(' ').includes(kind)
  const group = is('bar cannabis') || is('restaurant') && r() < .4 || is('barber') && r() < .5 ? 'dark' : is('cafe bakery noodle books florist pets restaurant barber house liquor') ? 'cosy' : is('salon clothes shoes gallery optician hotel flats offices worship library') ? 'calm' : 'bright'
  const [wall, accent, seat, metal] = pick(r, PALETTES[group]), wood = pick(r, WOODS), [floor, floorMat] = pick(r, FLOORS.find(f => !f[0] || is(f[0]))![1])
  const tiles = is('grocery supermarket pharmacy bank clinic laundry goods electronics office travel hardware fastfood liquor'), bare = is('gym garage') || !is('flats house hotel worship') && r() < .3
  const [ceiling, ceilingMat] = tiles ? [0xf2f1ec, GRID] : bare ? pick(r, [[0x2a2b2d, paint], [0x8d8b86, concrete], [0x3a3532, WOOD]]) : [0xf0eee8, paint]
  const accentMat = is('cafe bakery noodle restaurant bar barber') ? pick(r, [brick, subway, WOOD, paint, slats, paint]) : is('house') ? pick(r, [paint, wallpaper, paint]) : is('hotel offices flats') ? pick(r, [WOOD, marble, slats, paint]) : paint
  const back = accentMat === brick ? pick(r, [0xa8674a, 0x8a5540, 0xc9c0b4]) : accentMat === subway ? pick(r, [0xe9e8e2, 0x3f6a60, 0x2f4a5a, 0xd9e0d8]) : accentMat === WOOD || accentMat === slats ? wood : accentMat === marble ? 0xd8d4cb : accent
  const lamp = tiles ? 'panel' : is('gym garage') ? 'strip' : is('clothes shoes gallery optician') ? 'track' : is('house') ? 'globe' : is('flats offices hall library salon') ? pick(r, ['pot', 'strip', 'globe'] as const) : is('cafe restaurant bar bakery noodle barber florist books hotel worship') ? pick(r, ['pendant', 'pendant', 'track'] as const) : 'pot'
  return {
    floor, floorMat, wall: is('garage') ? 0xb9b8b2 : is('vacant') ? 0xd9d6ce : wall, wallMat: paint, accent: is('vacant') ? 0xcfcbc2 : back, accentMat, ceiling, ceilingMat, trim: group === 'dark' ? tone(wall, .7) : 0xe9e6de, wood, metal, seat, lamp, shade: pick(r, [BLACK, 0x2f4a40, BRASS, WHITE, 0x7a2f2a, 0x3a4a5a]),
    light: tiles || is('gym garage gallery') ? pick(r, [SOFT, COOL]) : is('clothes shoes optician salon') ? SOFT : WARM, power: group === 'dark' ? .62 : is('grocery supermarket pharmacy electronics') ? 1.15 : is('house flats worship') ? .7 : is('vacant') ? .2 : .95,
    font: is('cafe bakery florist') ? pick(r, ['chalk', 'script', 'serif', 'futura'] as const) : is('bar barber') ? pick(r, ['slab', 'type', 'serif'] as const) : is('books gallery restaurant hotel') ? pick(r, ['serif', 'futura', 'light'] as const) : pick(r, ['sans', 'futura', 'light'] as const), style: Math.floor(r() * 1e6),
    dado: is('cafe bakery restaurant noodle bar barber hotel') && r() < .65 ? pick(r, [[1.12, wood, WOOD], [1.3, tone(wall, .62), paint], [1.05, wood, slats], [1.35, pick(r, [0xe9e8e2, 0x3f6a60, 0x2f4a5a, 0x8a3f30]), subway], [1.2, accent, paint]]) : is('house') && r() < .35 ? [.95, 0xe9e6de, paint] : is('clinic salon library hall flats') && r() < .3 ? [1.1, tone(wall, .8), paint] : undefined,
  }
}
/** Is a trade open at this hour? Homes and lobbies always have a light on somewhere. */
export function isOpen(kind: string, hour: number, seed: number) {
  const late = (seed % 7) / 7, [a, b] = ({ cafe: [6.5, 18.5], bakery: [6.5, 18], restaurant: [11, 22.5], noodle: [11, 22], fastfood: [7, 24], bar: [15, 26], grocery: [8, 22], supermarket: [7, 23], pharmacy: [8, 21], gym: [5.5, 23], laundry: [7, 22], liquor: [10, 23], cannabis: [10, 23], hotel: [0, 24], flats: [0, 24], offices: [6, 21], house: [6, 23.5], library: [10, 20.5], hall: [8, 21.5], barber: [9.5, 19], vacant: [0, 0], garage: [8, 17.5] } as { [k: string]: number[] })[kind] ?? [9.5, 18.5]
  const h = hour < 4 ? hour + 24 : hour; return h >= a + late && h < b + late || b >= 24 && a === 0
}
