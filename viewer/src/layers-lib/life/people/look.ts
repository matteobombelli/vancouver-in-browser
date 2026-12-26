import { BUILDS } from './frame'
import { farParts } from './far'
import { GEAR_PARTS } from './gear'
import { BODIES, type Gear } from './kinds'
/** How someone looks, from SEED alone: the same seed always gives the same person. No three.js here. */
export const TEXELS = 12 // of four numbers each, in the look texture
/** First thing someone is seen doing; decides what they put on this morning. */
export type Dress = 'usual' | 'sport' | 'light' | 'work'
/** What the weather makes them put on over it: as it is, under 12 degrees, rain, snow. */
export const SKY = { mild: 0, cool: 1, rain: 2, snow: 3 } as const
export interface Look { /** names of parts (body.ts, head.ts, gear.ts), without the detail level */ parts: string[]; /** the same for far away: three sheets, and one */ far: string[]; dot: string[]; data: Float32Array; leg: number }
const lin = Array.from({ length: 256 }, (_, i) => { const c = i / 255; return c < .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4 }) // a power is slow, and everyone who comes has a dozen colours
export const rgb = (h: number): [number, number, number] => [lin[h >> 16], lin[h >> 8 & 255], lin[h & 255]]
export const dice = (seed: number) => { let a = Math.imul(seed + 1, 0x9e3779b1); return () => { a = a + 0x6d2b79f5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 } }
const SKIN = [0xc4a28e, 0xbf9880, 0xb98c70, 0xb18062, 0xa3785a, 0x95694b, 0x825b42, 0x6d4b37, 0x5a3c2c, 0x473023, 0x39271e] // the palest gives back about half the light
const CLOTH = { // muted, as on a real street; the last few are the bright ones
  tee: [0xf0efeb, 0xe4e2dc, 0x1b1c1f, 0x24272d, 0x5b6067, 0x9aa0a4, 0x2c3a52, 0x44586e, 0x6b7d6a, 0x7a3b38, 0xb9a88f, 0x4b5a48, 0xc9d3da, 0x86604c, 0xd8b04e, 0x3d7c8c, 0xb5493c],
  knit: [0x2a2d33, 0x52565c, 0x8d8f8e, 0xcfc8ba, 0xe6e0d2, 0x2f3d55, 0x5d6f5c, 0x7a5a42, 0x6e3038, 0xa78665, 0x46525f, 0x8a7f93, 0xb98a3e, 0x3c6d6a],
  shell: [0x17191d, 0x22303f, 0x2f4a45, 0x3c4247, 0x57614f, 0x31506e, 0x6d7276, 0x8c2f2c, 0xc78a2d, 0x2e7d8a, 0x9fae3e, 0xc9563a],
  shirt: [0xeef0f2, 0xdde6ee, 0xa9bdd0, 0x7f93a8, 0x2f3b4d, 0xe9e3d8, 0x8c9b8e, 0xd9b8b0, 0x3a3c40, 0x6f3a3c],
  blazer: [0x1d2028, 0x2a2f3a, 0x4a4d52, 0x6b6257, 0x8d7b62, 0x3a4438, 0x23344a, 0xbfb29c],
  vest: [0x17181b, 0x23262b, 0x2b3a50, 0x3f4a3c, 0x6a6d70, 0x7c2e2e, 0xb8a684, 0xcf8a2e, 0x365f7a],
  denim: [0x2b3a52, 0x35486a, 0x4b6286, 0x1c222c, 0x6d86a5, 0x23262b, 0x8aa0b8], chino: [0xb09a78, 0x8e7c60, 0x4a4b47, 0x2a2d33, 0x5e6450, 0x6f5a44, 0x3b4350, 0xc7bba4],
  tight: [0x141518, 0x1b1d22, 0x23262d, 0x2f3440, 0x4b3540, 0x2f4644], dress: [0x1d1f26, 0x2f3f58, 0x5a2f3a, 0x4f6350, 0x9a5a48, 0xc9b79c, 0x7b86a0, 0x3d6470, 0xb8895a, 0xd9cfc2],
  shoe: [0xeceae6, 0xe2dfd9, 0x17181a, 0x222327, 0x54585e, 0x6a4a33, 0x3e2b20, 0x8b8f93, 0x3a4a62, 0xb9b1a4], leather: [0x17130f, 0x2b1d15, 0x4b3120, 0x6b452b, 0x1b1b1d], hat: [0x1a1c20, 0x2c3a52, 0x5a5f57, 0x8f8574, 0x6e2f2f, 0xd9d4c8, 0x3f5a50, 0xb0803a],
  gear: [0x1a1c20, 0x2b3240, 0x4b5148, 0x3a3d42, 0x6e5a42, 0x7a2f2c, 0x2f5a6e, 0xc08a34, 0x596b52],
}
const HAIRS = { black: 0x15110f, dark: 0x261a13, brown: 0x3b2b21, mid: 0x594633, fair: 0x8b7452, blond: 0xb49c6c, red: 0x74402a, grey: 0x7f7e7c, white: 0xbfbcb6 }
export function person(kind: number, seed: number, gear: Gear, dress: Dress = 'usual', sky = 0): Look {
  // three rows of dice: who they are, what they wear, what they carry; so the same seed is the same person in any weather
  let r = dice(seed * 8 + kind); const pick = <T>(l: readonly T[]) => l[Math.floor(r() * l.length)], odds = (o: Record<string, number>) => { let x = r() * Object.values(o).reduce((a, b) => a + b); for (const k in o) if ((x -= o[k]) < 0) return k; return Object.keys(o)[0] }
  const old = kind === 2, child = kind === 4, teen = kind === 3, woman = kind === 1 || (kind > 1 && r() < .5), age = old ? .75 + r() * .25 : child || teen ? 0 : r() ** 1.3 * .72, parts: string[] = []
  const tone = Math.min(Math.max((r() < .62 ? r() * 4.2 : 2.6 + r() * 7.4) + (r() - .5), 0), 9.99), ti = Math.floor(tone), a = rgb(SKIN[ti]), b = rgb(SKIN[ti + 1]), warm = 1 + (r() - .5) * .07, skin = a.map((x, i) => (x + (b[i] - x) * (tone - ti)) * [warm, 1, 2 - warm][i])
  // hair
  let shade = odds(tone > 5.5 ? { black: 7, dark: 3 } : tone > 2.6 ? { black: 5, dark: 4, brown: 2, mid: .4 } : { black: 2.6, dark: 2.6, brown: 2.6, mid: 1.8, fair: 1, blond: 1.1, red: .5 }); if (child && shade === 'fair') shade = 'blond'
  const greying = age < .42 ? (r(), 0) : Math.max(age - .5, 0) * 2.2 + (r() - .5) * .3; let hair = rgb(HAIRS[shade as keyof typeof HAIRS]); const g = Math.min(Math.max(greying, 0), 1), to = rgb(r() < .5 || old && r() < .5 ? HAIRS.white : HAIRS.grey); hair = hair.map((x, i) => x + (to[i] - x) * g) as typeof hair
  const style = woman ? odds(child ? { long: 3, bob: 2, ponytail: 3, wavy: 2, curly: 1, bun: 1 } : old ? { side: 4, curly: 3, bob: 4, bun: 1, long: .6, scarf: .3 } : { long: 5, wavy: 3.5, bob: 3, ponytail: 3.5, bun: 1.6, topbun: .7, curly: 1.4, afro: .7, side: 1, scarf: .8 })
    : odds(child ? { side: 4, short: 4, crop: 2, curly: 1.4 } : old ? { crop: 3, bald: 3, side: 3, short: 2, turban: .3 } : { short: 5, crop: 4, side: 3, curly: 1.4, bald: age > .4 ? 2.4 : .5, afro: .4, topbun: .3, turban: .45, bob: .3 })
  const faceHair = !woman && !child && !teen ? style === 'turban' ? 'fullbeard' : odds({ none: 6, stubble: 2.6, stubby: 1.5, beard: 1, fullbeard: old ? .4 : .15 }) : 'none'; if (['stubby', 'beard', 'fullbeard'].includes(faceHair)) parts.push(faceHair)
  const eyes = r(); if (eyes < (old ? .5 : child ? .06 : .24)) parts.push(r() < .65 ? 'glasses' : 'wires'); else if (eyes > .9 && !child && sky < 2) parts.push('glasses', 'shades')
  // build and face
  const m = BODIES[kind], pair = child ? 4 : woman ? 2 : 0, z = () => (r() + r() + r()) * 2 / 3 - 1, tall = (kind > 1 && !child ? (woman ? 1.6 : 1.72) - (old ? .03 : 0) - (teen ? .04 : 0) : m.tall) * (1 + z() * (child ? .16 : .085)), heavy = child ? r() * .7 - .3 : teen ? r() * .75 - .4 : Math.max(-.38, -.3 + r() * .55 + r() ** 3 * .95 + (old ? .12 : 0)), s = tall / BUILDS[pair].tall
  const faces = child ? [8, woman ? 5 : 3] : [(woman ? 4 : 0) + Math.floor(r() * 4), old ? 9 : (woman ? 4 : 0) + Math.floor(r() * 4)], blend = child ? r() * .4 : old ? .25 + r() * .45 : r() ** 1.5 * .6 /* one of the two shows */, hs = child ? .9 + .06 * (s - 1) : (woman ? .945 : 1) * (1 + (s - 1) * .35 + z() * .03)
  const iris = rgb(tone > 4 || ['black', 'dark'].includes(shade) && r() < .85 ? pick([0x2b1a10, 0x3a2415, 0x4a2f1b]) : pick([0x4a3320, 0x5d7a8c, 0x6b8294, 0x5f7350, 0x6e5a36])), lipstick = woman && !child ? r() * .8 : 0, stubble = r(), own = r()
  // clothes
  r = dice(seed * 8 + kind + 524288)
  let top = woman ? odds(child ? { tee: 3, sweater: 3, hoodie: 3, shell: 1.5, dress: 1.5 } : teen ? { tee: 3, fit: 3, hoodie: 4, sweater: 2, shell: 1.5 } : old ? { sweater: 5, shirt: 2, shell: 3, vest: 1.6, blazer: 1.5 } : { fit: 3, tee: 2.6, shirt: 1.8, sweater: 4, hoodie: 1.5, shell: 2.4, vest: 1, blazer: 2, dress: 2 })
    : odds(child ? { tee: 4, hoodie: 4, sweater: 2, shell: 1.5 } : teen ? { tee: 4, hoodie: 5, sweater: 1.5, shell: 1.5 } : old ? { sweater: 4, shirt: 3, shell: 3.4, vest: 1.6, blazer: 1.6 } : { tee: 4.4, shirt: 2.6, sweater: 2.8, hoodie: 3, shell: 2.6, vest: 1.1, blazer: 1.7 })
  let bottom = woman ? odds(old ? { jeans: 4, wide: 2, slim: 2, skirt: 1 } : child ? { leggings: 4, jeans: 3, skirt: 1.4 } : top === 'blazer' ? { slim: 3, wide: 3, pencil: 1.6, jeans: 1 } : { slim: 4, jeans: 3.4, leggings: 2.8, wide: 2, skirt: 1.4, pencil: .3 }) : odds(old ? { jeans: 9, wide: .6 } : child || teen ? { jeans: 5, slim: 3, shorts: 2 } : top === 'blazer' ? { jeans: 2, slim: 2 } : { jeans: 6, slim: 3.4, shorts: 1 })
  if (dress === 'sport') { top = r() < .75 ? (woman ? 'fit' : 'tee') : 'sweater'; bottom = r() < (woman ? .7 : .2) ? 'leggings' : 'shorts' } else if (dress === 'light') { top = woman && r() < .6 ? 'fit' : 'tee'; bottom = r() < .6 ? 'shorts' : woman ? 'slim' : 'jeans' } else if (dress === 'work') { top = 'hivis'; bottom = 'jeans' }
  if (sky && dress === 'sport') { if (sky > 1 || r() < .4) top = 'shell' } else if (sky && dress !== 'work') { // no T-shirts, no shorts
    top = odds(sky === SKY.cool ? { shell: 3, puffer: 1.8, hoodie: 1.6, sweater: 1.4, vest: .7, blazer: child ? 0 : 1.1 } : sky === SKY.rain ? { shell: 6.5, puffer: 1.6, hoodie: 1.2, blazer: child ? 0 : .5 } : { puffer: 5, shell: 3.2 })
    if (['shorts', 'dress'].includes(bottom) || bottom === 'skirt' && r() < .6) bottom = woman ? 'slim' : 'jeans'
  }
  if (gear === 'yoga mat') { bottom = 'leggings'; if (top === 'dress' || top === 'blazer') top = 'hoodie' }
  if (top === 'dress') bottom = 'dress'
  const denim = bottom === 'jeans' || bottom === 'slim' ? top === 'blazer' ? r() < .25 : r() < .62 : false, legs = rgb(bottom === 'leggings' ? pick(CLOTH.tight) : bottom === 'dress' || bottom === 'skirt' || bottom === 'pencil' ? pick(CLOTH.dress) : dress === 'work' ? 0x2b3240 : denim ? pick(CLOTH.denim) : pick(CLOTH.chino))
  const tops: Record<string, [string, string, number[], number]> = { tee: ['tee', 'short', CLOTH.tee, 0], fit: ['fit', r() < .6 ? 'short' : 'long', CLOTH.tee, 0], sweater: ['sweater', 'loose', CLOTH.knit, 1], hoodie: ['sweater', 'loose', CLOTH.knit, 2], shell: ['shell', 'coat', CLOTH.shell, 3], shirt: ['shirt', r() < .8 ? 'long' : 'short', CLOTH.shirt, 4], vest: ['vest', r() < .7 ? 'loose' : 'long', CLOTH.vest, 5], blazer: ['blazer', 'suit', CLOTH.blazer, 6], dress: ['fit', r() < .5 ? 'short' : 'long', CLOTH.dress, 0], hivis: ['vest', 'loose', [0xd9e021, 0xe8641b], 7] }
  tops.puffer = ['vest', 'coat', CLOTH.vest, 9]; const [body, arms, colours, cut] = tops[top], choice = sky ? [...colours.slice(0, 6), ...colours.slice(0, 6), ...colours] /* in bad weather most wear something dark */ : colours; let cloth = top === 'dress' ? legs : rgb(pick(choice)); const second = rgb(top === 'hivis' ? 0x23304a : pick(top === 'blazer' ? CLOTH.shirt : top === 'vest' ? CLOTH.knit : CLOTH.tee)); if (top !== 'dress' && Math.hypot(...cloth.map((x, i) => x - legs[i])) < .02) cloth = rgb(pick(choice)) // trousers and top seldom match
  parts.push(top === 'hivis' ? 'shell' : body); for (const s of ['L', 'R']) { parts.push(arms + s, 'hand' + s); if (arms === 'short') parts.push('arm' + s) }
  const hooded = top === 'hoodie' || top === 'shell' && (r() < .7 || sky > 1), hoodUp = r() < (gear === 'umbrella' ? .15 : sky === SKY.rain ? .55 : .35) && hooded && sky > 1 && gear !== 'helmet' && gear !== 'headphones' && style !== 'turban' && style !== 'scarf'
  const bare = ['shorts', 'skirt', 'pencil', 'dress'].includes(bottom), open = bare && bottom !== 'shorts' || bottom === 'leggings'; if (bare && bottom !== 'shorts') parts.push(bottom); else for (const s of ['L', 'R']) parts.push(bottom + s); if (bare || bottom === 'leggings') for (const s of ['L', 'R']) parts.push((bare ? 'shank' : 'ankle') + s)
  const smart = dress === 'work' || dress === 'usual' && !child && r() < (top === 'blazer' ? .85 : woman && open ? .4 : old ? .45 : .2), feet = rgb(pick(smart ? CLOTH.leather : CLOTH.shoe)); for (const s of ['L', 'R']) parts.push((smart ? 'boot' : 'sneaker') + s)
  const tights = bare && bottom !== 'shorts' && r() < .55 ? rgb(pick([0x17181c, 0x1d1c22, 0x2a2630])) : bottom === 'leggings' ? null : skin, striped = r() < .13, pale = r() < .75
  // on the head: rolled anew, for it goes with the weather
  r = dice(seed * 8 + kind + 786432); const headwear = gear === 'helmet' ? 'bikehelmet' : dress === 'work' ? 'hardhat' : style === 'scarf' || style === 'turban' || hoodUp ? '' : r() < (sky === SKY.snow ? .6 : (woman ? .07 : .15) + (sky ? .05 : 0)) ? r() < (sky === SKY.snow ? 0 : sky ? .5 : .7) ? 'cap' : 'beanie' : ''
  const hat = rgb(style === 'scarf' ? pick([0x23262d, 0x5a4a52, 0x8a7f78, 0xc9b9a6, 0x3d5563, 0x6d3f45, 0x9aa08c]) : style === 'turban' ? pick([0x1c2230, 0x5d2430, 0x23405c, 0xb5642a, 0x2b2b2e, 0x8a8577]) : pick(CLOTH.hat))
  const under: Record<string, string[]> = { long: ['long'], wavy: ['wavy'], bob: ['bob'], ponytail: ['pulled', 'tail'], bun: ['pulled', 'bun'], topbun: ['pulled', 'topbun'], bald: [], scarf: ['scarf'], turban: ['turban'] }
  if (hoodUp) parts.push('hoodup'); else if (headwear) { parts.push(headwear); parts.push(...({ long: ['longunder'], wavy: ['longunder'], bob: ['longunder'], ponytail: ['tail'], bun: ['bun'] } as Record<string, string[]>)[style] ?? []) } else parts.push(...under[style] ?? [style])
  parts.push('head'); if (style !== 'scarf' && !hoodUp) parts.push('ears'); if (hooded && !hoodUp) parts.push('hood'); if (top === 'shirt' || top === 'blazer') parts.push('collar'); parts.push(...GEAR_PARTS[gear] ?? [])
  r = dice(seed * 8 + kind + 1048576); const G: number[] = rgb(gear === 'coffee' ? 0xe9e4da : gear === 'phone in hand' ? 0x17181b : gear === 'instrument' ? 0xa8692f : dress === 'work' ? pick([0xf0c419, 0xeeeeea, 0xe2631e]) : gear === 'yoga mat' ? pick([0x5a4a78, 0x2f6d6a, 0x7d3f55, 0x3f5470]) : gear === 'shopping bags' ? pick([0xd9c7a6, 0xe8e6e0, 0x9aa88a, 0x3a3d42]) : gear === 'umbrella' ? r() < .62 ? 0x121316 : pick([0x1e2c46, 0x5d1f2a, 0x24443c, 0x4a4d52, 0x8c2f2c, 0x31506e]) : pick(CLOTH.gear))
  if (gear === 'umbrella' && r() < .19) G[0] = -.6 // a clear one: the shader sees through it
  const d = new Float32Array(TEXELS * 4), set = (i: number, c: readonly number[], w: number) => d.set([c[0], c[1], c[2], w], i * 4), cutNow = top === 'tee' && striped ? 8 : cut, fabric = denim ? 0 : bottom === 'leggings' ? 2 : ['skirt', 'pencil', 'dress'].includes(bottom) ? 3 : 1
  set(0, skin, age + (gear === 'umbrella' ? 2 : 0)); /* + 2: keeps dry */ set(1, hair, faceHair === 'stubble' ? .55 + stubble * .3 : ['stubby', 'beard', 'fullbeard'].includes(faceHair) ? .3 : !woman && !child && !teen ? .12 : 0); set(2, cloth, cutNow); set(3, second, hoodUp ? 2 : headwear ? 3 : style === 'bald' ? stubble < .5 ? .75 : .15 : 1); set(4, legs, fabric); set(5, feet, smart ? .12 : pale ? .85 : .2); set(6, G, { tee: .012, fit: .009, sweater: .027, shell: .036, shirt: .018, vest: .046, blazer: .023 }[body] ?? .03)
  d.set([pair, pair + 1, heavy, s], 28); d.set([faces[0], faces[1], blend, hs], 32); set(9, hat, own); set(10, iris, lipstick); set(11, tights ?? skin, 0)
  const long = arms !== 'short'; return { parts, ...farParts(bare ? bottom === 'shorts' ? 'shorts' : 'skirt' : 'long', long ? 'S' : 's', ['long', 'wavy', 'scarf'].includes(style) ? 'H' : 'h'), data: d, leg: BUILDS[pair].hip * s }
}
