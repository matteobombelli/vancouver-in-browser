import { MAT } from './maker'
import type { Font } from './text'
import { pick, tone, WOODS, BLACK, WHITE, CHROME, BRASS, type Rng } from './furniture'
// What pipeline/interiors/pack.py says about a room, and the colours and materials it gets by trade.
export interface Bays { px: number; pitch: number; n: number; lo: number; hi: number; y0: number; y1: number; s0: number; s1: number }
export interface Pane { bays: Bays; back: number; panes: number; transom: number; frame: number; house: boolean }
export interface Shop extends Pane { x: number; y: number; z: number; yaw: number; W: number; D: number; /** to the ceiling, and to the head of the wall by the window */ H: number; top: number; kind: string; seed: number; name: string; num: number;
  /** Left and right of the room, how much of a painted window it hides behind a pier. */ sl: number; sr: number
  /** A corner shop's second shop window: in the right or left side wall, its bays counted from the left as seen from that street. */ side?: Pane & { right: boolean }
  door: { x: number; w: number; h: number; colour: number; /** 0 none, 1 single, 2 pair, 3 main door of a building, 4 front door of a home */ kind: number; form: number }; wall: number }
export interface Look { floor: number; floorMat: number; wall: number; wallMat: number; accent: number; accentMat: number; ceiling: number; ceilingMat: number; trim: number; wood: number; metal: number; seat: number; lamp: 'panel' | 'pot' | 'pendant' | 'strip' | 'track' | 'globe'; shade: number; light: number; power: number; font: Font; /** a chain whose colours people know */ brand?: boolean; style: number; /** the lower part of the walls, where it differs: height, colour, material */ dado?: [number, number, number] }

const WARM = 0xffd9a8, SOFT = 0xffe8cc, COOL = 0xf2f6ff
const PALETTES: { [k: string]: number[][] } = { // wall, accent, seat, metal
  cosy: [[0xe9e2d3, 0x3f5148, 0x7a4a2e, BLACK], [0xd9cdb8, 0x7a3a2c, 0x33403c, BLACK], [0xf0ece2, 0x26384a, 0xb0793e, BRASS], [0xe4ded6, 0x8a5a3c, 0x4a4640, BLACK], [0xdfe3dc, 0x55684f, 0x94622f, BRASS], [0xefe6da, 0xb56a4a, 0x2e4644, BLACK]],
  dark: [[0x7d7268, 0x4a3a32, 0x7a3228, BRASS], [0x5c6e68, 0x33473f, 0x6a4a36, BRASS], [0x8f7a68, 0x573a28, 0x3a3a3c, BLACK], [0x5f6880, 0x343e58, 0x8a653c, BRASS]],
  bright: [[0xf0eee8, 0x5a7688, 0x55595c, CHROME], [0xeeeee9, 0x688472, 0x4a4d50, CHROME], [0xf1eee6, 0x9a6048, 0x3a3c3f, CHROME], [0xecedec, 0x4f5a6c, 0x2f3336, CHROME], [0xf0ece2, 0xa88c58, 0x47433e, CHROME]],
  calm: [[0xf0eeea, 0xc7b8a4, 0x9a8f80, BRASS], [0xeceeed, 0x8fa39a, 0x5f6b66, CHROME], [0xf2ede8, 0xd9b8a8, 0x7a6a62, BRASS], [0xe6e4e0, 0x55585c, 0x3a3c40, BLACK]],
}
const { planks, tile, checker, terrazzo, concrete, carpet, marble, herringbone, hex, paint, brick, subway, wood: WOOD, slats, wallpaper, ceiling: GRID } = MAT
const FLOORS: [string, [number, number][]][] = [
  ['grocery supermarket pharmacy laundry hardware electronics', [[0xd9d6cc, terrazzo], [0xcfd2d2, concrete], [0xe2dfd6, terrazzo], [0xb9b7b0, concrete]]], ['noodle fastfood', [[0xc9b79a, tile], [0x8f8a80, tile], [0xb5b2ab, checker], [0xa9a69e, concrete], [0xd8d4c8, hex]]],
  ['barber', [[0xc4c1ba, checker], [0x9a6b45, planks]]], ['bank clinic office travel', [[0x6a7078, carpet], [0xcfc8ba, tile], [0x7c746a, carpet], [0xb89468, planks]]], ['hotel offices flats', [[0xddd8ce, marble], [0xcfcac0, terrazzo], [0xb8b0a4, marble], [0xc9b79a, tile]]],
  ['gym', [[0x35373a, carpet], [0x2f3134, concrete]]], ['garage vacant', [[0x9a9a96, concrete]]], ['hall library', [[0xb08a5c, planks], [0xcfc8ba, tile], [0x5f6b72, carpet]]], ['worship', [[0x8a5a34, planks], [0x7a2f2a, carpet]]],
  ['clothes shoes gallery optician furniture sports jewels', [[0xc9a677, planks], [0xb9b7b0, concrete], [0xe0dcd2, terrazzo], [0xa5784a, herringbone]]], ['house', [[0xa5784a, planks], [0x7d5636, planks], [0xc49a66, planks], [0xb07d4a, herringbone], [0xb8ad9a, carpet]]],
  ['', [[0xa5784a, planks], [0x7d5636, planks], [0xc49a66, planks], [0xa9a69e, concrete], [0xb07d4a, herringbone], [0xd8d4c8, hex], [0xb5b2ab, checker]]],
]
// The plain colours people expect of a chain: wall, back wall and counter, seats. No marks, no lettering of theirs.
const BRANDS: [string, number, number, number][] = [
  ['tim horton', 0xefe6d8, 0x9b2a22, 0x5a3a26], ['starbucks', 0xe6dfd2, 0x1f5a41, 0x7a5232], ['blenz', 0xefe8dc, 0x7a2f2a, 0x3a2a22], ['waves coffee', 0xe9e4d8, 0x2a5a7a, 0x5a3a26], ['jj bean', 0xe6dac6, 0x7a3a24, 0x3a2a22], ['caff. artigiano', 0xeae0d0, 0x5a2a20, 0x3a2a22],
  ['mcdonald', 0xeeeae0, 0x8f2a22, 0xd9a632], ['burger king', 0xf0e6d4, 0x8a3822, 0x5a3422], ['\\ba ?& ?w\\b', 0xf1e7d8, 0xb8581f, 0x5a3422], ['subway', 0xefece0, 0x2f7a43, 0xcfa832], ['wendy', 0xf1ece4, 0xa32a2a, 0x3a3432], ['kfc', 0xf2efe9, 0xa0242a, 0x3a3432], ['popeyes', 0xf1e6d6, 0xb8581f, 0x6b2a22],
  ['dairy queen', 0xf3f1ec, 0xa82a38, 0x2f5f8f], ['five guys', 0xf4f2ee, 0xa8262a, 0xa8262a], ['freshii', 0xf0efe6, 0x5f8240, 0xb98a58], ['domino', 0xf1f0ee, 0x24507f, 0xa8262c], ['pizza hut', 0xf1ece2, 0xa0242a, 0x3a2a22], ['panago', 0xf1ece2, 0xa8402a, 0x3a3432], ['white spot', 0xf0ece0, 0x2f5a41, 0x6b3a24], ['chipotle', 0xe9e0d2, 0x5f2a20, 0x9a8f80], ['nando', 0xe9d9c0, 0x8a2f24, 0x3a2a22],
  ['cibc', 0xeeecea, 0x861f33, 0x5a5c60], ['national bank', 0xf1efed, 0xa8262e, 0x4a4c50], ['\\btd\\b|toronto.dominion', 0xf0f1ee, 0x2f7a46, 0x2f5a41], ['\\brbc\\b|royal bank', 0xeff0f0, 0x1f4a86, 0xcfa832], ['scotia', 0xf2f0ee, 0xa8252c, 0x4a4c50], ['\\bbmo\\b|bank of montreal', 0xf0f2f4, 0x24649a, 0x4a4c50], ['hsbc', 0xf2f1ef, 0xa0262c, 0x3a3c3f],
  ['vancity', 0xf1eeea, 0xa0323a, 0x5a5c60], ['coast capital', 0xf0f1f1, 0x2f5f94, 0x4a4c50], ['blueshore', 0xeff0ee, 0x2b6480, 0x6f665a], ['tangerine', 0xf2efea, 0xb8682a, 0x4a4c50],
  ['7.eleven', 0xf2f1ec, 0x2f7448, 0xb8602a], ['shoppers', 0xf2f1ef, 0xa82a30, 0x4a4c50], ['london drugs', 0xeff1f3, 0x244c86, 0x4a4c50], ['rexall', 0xf0f2f3, 0x2a5a90, 0x4a4c50], ['save.on', 0xf1efe8, 0xa8402a, 0x4a4c50], ['safeway', 0xf1efe9, 0xa02a2e, 0x4a4c50], ['whole foods', 0xece8dc, 0x2f5f44, 0x7a5232], ['\\biga\\b', 0xf1efe9, 0xa0262c, 0x4a4c50], ['no frills', 0xf0ead0, 0xcfa832, 0x2a2b2d], ['dollarama', 0xf1f0e8, 0x2f7448, 0xcfa832], ['circle k', 0xf2efea, 0xa8302a, 0xb8602a], ['urban fare', 0xeeeae0, 0x3a4a3a, 0x7a5232],
  ['winners', 0xf1efec, 0xa02a30, 0x4a4c50], ['lululemon', 0xf0eeea, 0x4a4c50, 0x8a2f30], ['aritzia|wilfred|babaton', 0xefebe4, 0xcfc2ae, 0x9a8f80], ['\\bh ?& ?m\\b|uniqlo', 0xf3f2f0, 0xa8262c, 0x3a3c3f], ['zara|sephora|nike|adidas', 0xf0efec, 0x2f3032, 0x3a3c3f], ['old navy|\\bgap\\b', 0xf1f0ed, 0x23406a, 0x4a4c50], ['foot locker|sport ?chek', 0xf0efed, 0xa02a30, 0x2a2b2d], ['mountain equipment|\\bmec\\b', 0xeceae2, 0x2f5f44, 0x4a4c50],
  ['telus|koodo', 0xf1f0f2, 0x543a74, 0x5f8240], ['rogers', 0xf2f0ef, 0xa8262c, 0x4a4c50], ['\\bbell\\b|best buy', 0xf0f1f3, 0x244c86, 0xcfa832], ['\\bfido\\b', 0xf1efe6, 0xcfa832, 0x3a3c3f], ['freedom mobile', 0xf2efea, 0xb8581f, 0x3a3c3f], ['staples|canadian tire', 0xf2f0ef, 0xa0262c, 0x3a3c3f], ['home depot', 0xefece6, 0xb8601f, 0x3a3c3f], ['indigo|chapters', 0xefe9dd, 0x23405a, 0x6b4a34], ['purdys', 0xf1ecee, 0x5a2f64, 0xcfc2ae], ['cobs bread', 0xf1e9da, 0x8a3a24, 0xb98a58], ['liquor store', 0xf0eee8, 0x2a3f5f, 0x6b2a22],
]
const known = BRANDS.map(([k, ...c]) => [new RegExp(k, 'i'), ...c] as [RegExp, number, number, number])
const HIGH: { [k: string]: number } = { worship: 7, gym: 4.4, garage: 4.6, library: 4.2, supermarket: 4.4, hotel: 4.5, offices: 3.7, hall: 3.7, flats: 3.4, gallery: 3.8, furniture: 3.9, sports: 3.7, house: 9 }
/** How high the ceiling hangs: a small shop's is lower than the head of its window; by the glass the room stays open to the full height. */
const ceilingOf = (kind: string, area: number, seed: number) => HIGH[kind] ?? 2.95 + Math.min(area, 160) / 160 * .6 + seed % 4 * .08
/** The height of a room and of its strip by the glass: `full` is what the building has, `glass` the head of the tallest window. Where that is only a little above the ceiling, the ceiling is higher. */
export function heights(kind: string, area: number, seed: number, full: number, glass: number): [number, number] { const c = Math.min(full, ceilingOf(kind, area, seed)), up = Math.min(full, glass + .06), H = up > c && up < c + .5 ? up : c; return [H, Math.max(H, up)] }

/** Shops that sell anything cheaply look like a store, not like a gift shop. */
export const CHEAP = /dollar|discount|warehouse|surplus|liquidat|trading|import|mart\b/i
export function look(kind: string, r: Rng, name = ''): Look {
  const l = plain(kind === 'goods' && CHEAP.test(name) ? 'hardware' : kind, r), b = name ? known.find(k => k[0].test(name)) : undefined
  if (b && !'offices flats hotel hall'.includes(kind)) { [, l.wall, l.accent, l.seat] = b; l.brand = true; l.accentMat = l.accentMat === MAT.brick || l.accentMat === MAT.wood || l.accentMat === MAT.slats ? MAT.paint : l.accentMat; l.trim = 0xe9e6de; if (l.dado) l.dado = undefined; l.power = Math.max(l.power, .95) }
  return l
}
function plain(kind: string, r: Rng): Look {
  const is = (s: string) => s.split(' ').includes(kind)
  const group = is('bar cannabis') || is('restaurant') && r() < .4 || is('barber') && r() < .5 ? 'dark' : is('cafe bakery noodle books florist pets restaurant barber house liquor goods furniture') ? 'cosy' : is('salon clothes shoes gallery optician hotel flats offices worship library jewels') ? 'calm' : 'bright'
  const [wall, accent, seat, metal] = pick(r, PALETTES[group]), wood = pick(r, WOODS), [floor, floorMat] = pick(r, FLOORS.find(f => !f[0] || is(f[0]))![1])
  const tiles = is('grocery supermarket pharmacy bank clinic laundry electronics office travel hardware fastfood liquor'), bare = is('gym garage') || !is('flats house hotel worship') && r() < .3
  const [ceiling, ceilingMat] = tiles ? [0xf2f1ec, GRID] : bare ? pick(r, [[0x2a2b2d, paint], [0x8d8b86, concrete], [0x3a3532, WOOD]]) : [0xf0eee8, paint]
  const accentMat = is('cafe bakery noodle restaurant bar barber') ? pick(r, [brick, subway, WOOD, paint, slats, paint]) : is('house') ? pick(r, [paint, wallpaper, paint]) : is('hotel offices flats') ? pick(r, [WOOD, marble, slats, paint]) : paint
  const back = accentMat === brick ? pick(r, [0xa8674a, 0x8a5540, 0xc9c0b4]) : accentMat === subway ? pick(r, [0xe9e8e2, 0x3f6a60, 0x2f4a5a, 0xd9e0d8]) : accentMat === WOOD || accentMat === slats ? wood : accentMat === marble ? 0xd8d4cb : accent
  const lamp = tiles ? 'panel' : is('gym garage') ? 'strip' : is('clothes shoes gallery optician furniture sports') ? 'track' : is('house') ? 'globe' : is('flats offices hall library salon') ? pick(r, ['pot', 'strip', 'globe'] as const) : is('cafe restaurant bar bakery noodle barber florist books hotel worship') ? pick(r, ['pendant', 'pendant', 'track'] as const) : 'pot'
  return {
    floor, floorMat, wall: is('garage') ? 0xb9b8b2 : is('vacant') ? 0xd9d6ce : wall, wallMat: paint, accent: is('vacant') ? 0xcfcbc2 : back, accentMat, ceiling, ceilingMat, trim: group === 'dark' ? tone(wall, .7) : 0xe9e6de, wood, metal, seat, lamp, shade: pick(r, [BLACK, 0x2f4a40, BRASS, WHITE, 0x7a2f2a, 0x3a4a5a]),
    light: tiles || is('gym garage gallery sports') ? pick(r, [SOFT, COOL]) : is('clothes shoes optician salon jewels furniture') ? SOFT : WARM, power: group === 'dark' ? 1.15 : is('grocery supermarket pharmacy electronics') ? 1.15 : is('house flats worship') ? .95 : is('vacant') ? .5 : .95,
    font: is('cafe bakery florist') ? pick(r, ['chalk', 'script', 'serif', 'futura'] as const) : is('bar barber') ? pick(r, ['slab', 'type', 'serif'] as const) : is('books gallery restaurant hotel') ? pick(r, ['serif', 'futura', 'light'] as const) : pick(r, ['sans', 'futura', 'light'] as const), style: Math.floor(r() * 1e6),
    dado: is('cafe bakery restaurant noodle bar barber hotel') && r() < .65 ? pick(r, [[1.12, wood, WOOD], [1.3, tone(wall, .62), paint], [1.05, wood, slats], [1.35, pick(r, [0xe9e8e2, 0x3f6a60, 0x2f4a5a, 0x8a3f30]), subway], [1.2, accent, paint]]) : is('house') && r() < .35 ? [.95, 0xe9e6de, paint] : is('clinic salon library hall flats') && r() < .3 ? [1.1, tone(wall, .8), paint] : undefined,
  }
}
/** Is a trade open at this hour? Homes and lobbies always have a light on somewhere. */
export function isOpen(kind: string, hour: number, seed: number) {
  const late = (seed % 7) / 7, [a, b] = ({ cafe: [6.5, 18.5], bakery: [6.5, 18], restaurant: [11, 22.5], noodle: [11, 22], fastfood: [7, 24], bar: [15, 26], grocery: [8, 22], supermarket: [7, 23], pharmacy: [8, 21], gym: [5.5, 23], laundry: [7, 22], liquor: [10, 23], cannabis: [10, 23], hotel: [0, 24], flats: [0, 24], offices: [6, 21], house: [6, 23.5], library: [10, 20.5], hall: [8, 21.5], barber: [9.5, 19], vacant: [0, 0], garage: [8, 17.5] } as { [k: string]: number[] })[kind] ?? [9.5, 18.5]
  const h = hour < 4 ? hour + 24 : hour; return h >= a + late && h < b + late || b >= 24 && a === 0
}
