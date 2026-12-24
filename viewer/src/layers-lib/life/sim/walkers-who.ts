import { ACT, BODIES, GEAR, type Act, type Gear } from '../people/kinds'
import { BEACH, PATH, PIER, SEAWALL, SQUARE, TRAIL } from './walkers-net'
/** Who is about: how many go together, what bodies they have, how fast they are and what they carry. Invented, the same mix everywhere; only the place and the hour change what people do. */
export const act = (a: Act) => ACT.indexOf(a), gear = (g: Gear) => GEAR.indexOf(g), body = (n: string) => BODIES.findIndex(b => b.name === n)
export const MAN = body('man'), WOMAN = body('woman'), OLD = body('older person'), TEEN = body('teenager'), CHILD = body('child'), HOUND = body('dog')
export interface One { what: number; gear: number; /** m/s on the level */ pace: number; /** m from the middle that others keep away */ r: number }
export interface Party { who: One[]; /** which ways they like: 0 any, 1 out for a run or a stroll, 2 on wheels (walkers-net.ts, LIKE) */ sort: number; dog: boolean }
const SHARE = BODIES.map(b => b.share), SUM = SHARE.reduce((a, b) => a + b)
const G = { bag: gear('shopping bags'), pack: gear('backpack'), brolly: gear('umbrella'), shoulder: gear('shoulder bag'), phone: gear('phone in hand'), coffee: gear('coffee'), stroller: gear('stroller'), suitcase: gear('suitcase'), dog: gear('dog on leash'), yoga: gear('yoga mat'), board: gear('skateboard'), cane: gear('white cane'), walker: gear('walker'), chair: gear('wheelchair'), music: gear('instrument'), helmet: gear('helmet'), ears: gear('headphones') }
export const GEARS = G
/** What falls: `fall` 0 dry .. 1 real rain or snow, `snow` 0..1 how much of it is snow. Set by the walkers each step. */
export const SKY = { fall: 0, snow: 0 }
/** People an hour's place brings out. `crowd` = people per 100 m in its busiest hour; `shop` = they come out of a door on a busy street. */
export function party(rand: () => number, kind: number, crowd: number, hour: number, shop: boolean): Party {
  const green = kind === PATH || kind === TRAIL || kind === SEAWALL || kind === BEACH || kind === PIER, day = hour > 7 && hour < 21, one = (what: number, g = 0): One => ({ what, gear: g, pace: BODIES[what].pace * (.86 + .3 * rand()), r: what === CHILD ? .24 : .3 })
  const any = () => { let v = rand() * (SUM - SHARE[CHILD]); for (let k = 0; k < SHARE.length; k++) if (k !== CHILD && (v -= SHARE[k]) < 0) return k; return MAN }, grown = () => { let k = any(); while (k === TEEN) k = any(); return k }
  const { fall } = SKY, v = rand(), early = hour > 5.5 && hour < 9.5
  // running
  if ((green ? (early ? .3 : .16) : crowd < 30 ? .05 : .012) * (1 + (green ? 1.4 : .3) * fall) > v && hour > 5.5 && hour < 21.5) { const n = rand() < .15 ? 2 : 1, p = 2.6 + .8 * rand(); return { who: Array.from({ length: n }, () => ({ ...one(rand() < .5 ? MAN : WOMAN, rand() < .3 ? G.ears : 0), pace: p })), sort: 1, dog: false } }
  // with a dog
  if (rand() < (green ? .1 : crowd < 6 ? .12 : crowd < 15 ? .035 : .012) * (1 + (green ? 1.4 : .3) * fall)) { const n = rand() < .2 ? 2 : 1, who = Array.from({ length: n }, () => one(grown())); who[0].gear = G.dog; for (const o of who) o.pace *= .9; return { who, sort: green || crowd < 25 ? 1 : 0, dog: true } }
  const size = rand()
  if (size > .8 || size > .72 && green) { // together
    const n = size > .985 ? 4 : size > .945 ? 3 : 2, kids = day && rand() < (green ? .45 : crowd > 60 ? .16 : .35) * (1 - .5 * fall), who: One[] = []
    if (kids) { const pram = rand() < .4; who.push(one(rand() < .6 ? WOMAN : MAN, pram ? G.stroller : 0)); if (pram) who[0].r = .45; while (who.length < n) who.push(rand() < .65 && !(pram && n === 2 && rand() < .7) ? one(CHILD, rand() < .3 ? G.pack : 0) : one(rand() < .5 ? MAN : WOMAN)); const p = pram ? 1.2 : 1.1; for (const o of who) o.pace = Math.min(o.pace, p * (.95 + .1 * rand())); return { who, sort: pram ? 2 : 0, dog: false } }
    const young = rand() < .12, old = rand() < .08; while (who.length < n) who.push(one(young ? TEEN : old ? OLD : rand() < .5 ? MAN : WOMAN)); for (const o of who) carry(rand, o, kind, crowd, hour, shop); if (who[1].gear === G.brolly) who[1].gear = 0 /* two under one */; return { who, sort: who.some(o => o.gear === G.suitcase) ? 2 : 0, dog: false }
  }
  const o = one(any()), s = rand()
  if (s < .006) { o.gear = G.chair; o.pace = 1 + .4 * rand(); o.r = .5; return { who: [o], sort: 2, dog: false } }
  if (o.what === OLD && s < .09 && day) { o.gear = G.walker; o.pace = .6 + .2 * rand(); o.r = .42; return { who: [o], sort: 2, dog: false } }
  if (s < .0075 && o.what !== TEEN) { o.gear = G.cane; o.pace *= .85 } else carry(rand, o, kind, crowd, hour, shop)
  if (hour > 7 && hour < 9.2 || hour > 16.5 && hour < 18) o.pace *= 1.06 // off to work and home
  return { who: [o], sort: o.gear === G.suitcase ? 2 : 0, dog: false }
}
/** What someone has with them. */
export function carry(rand: () => number, o: One, kind: number, crowd: number, hour: number, shop: boolean) {
  if (o.what === CHILD || o.gear) return; const { fall } = SKY, v = rand(), busy = crowd > 50; let g = 0, p = 0; const maybe = (k: number, share: number) => { if (!g && v < (p += share)) g = k }
  maybe(G.bag, (shop ? .3 : busy ? .11 : .03) * (hour > 10.5 && hour < 21.5 ? 1 : .15)); maybe(G.coffee, hour > 6.5 && hour < 11 ? .13 : hour < 17 ? .05 : .01); maybe(G.phone, .1); maybe(G.suitcase, busy ? .022 : .004); maybe(G.yoga, (hour < 12 || hour > 16 ? .012 : .005) * (1 - fall))
  maybe(G.board, o.what === TEEN ? .08 : .003); maybe(G.music, .004); maybe(G.helmet, .012); maybe(G.ears, .07); maybe(G.pack, o.what === TEEN ? .5 : o.what === OLD ? .08 : .2); maybe(G.shoulder, o.what === WOMAN ? .3 : .06)
  if (kind === SQUARE && g === G.suitcase) g = 0; if (fall > .15 && (!g || g === G.pack || g === G.shoulder || g === G.coffee || g === G.phone) && rand() < (SKY.snow > .5 ? .2 : .5) * (g ? .7 : 1)) g = G.brolly; /* one thing a person: who goes out in the rain leaves the cup or bag for it */ o.gear = g; if (g === G.suitcase) o.r = .36; if (g === G.brolly) o.r = .45
}
/** What someone does who sits or stands about for a while, where the place itself says only 'sit' or 'stand'. */
export function pastime(rand: () => number, a: number, hour: number): number {
  const v = rand()
  if (a === act('sit')) return v < .4 ? a : v < .65 ? act('phone') : v < .74 ? act('sit forward') : v < .84 ? act('read') : v < .92 && hour > 11 && hour < 20 ? act('eat') : v < .97 ? act('drink') : a
  if (a === act('stand')) return v < .5 ? a : v < .85 ? act('phone') : v < .92 ? act('drink') : v < .96 ? act('read') : a
  return a
}
