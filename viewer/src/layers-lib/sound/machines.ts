import type { Machine } from './voice'
/** How things that go on and on sound, from what they do. A machine is one table turned at some rate (an engine's cycle), a few pure tones, and noise in a few bands; every 128 samples its rule says how fast and how loud each of them is.
 *  Strengths are in dB as sound pressure one metre away. PHYSICS: pitch from speed through wheels, gears and poles; JUDGED: the balance between the parts, and gear ratios where no source gives them. */
export const TONES = 12, BANDS = 3
export class Part {
  // what the rule reads
  v = 0; /** m/s2, smoothed */ a = 0; effort = 0; seed = 0; wet = 0; more = 0; /** seconds since it began */ t = 0; /** for the rule's own use */ gear = 0; shift = 0; mood = 0; rpm = 0; keep = 0
  // what it sets
  /** table, turns a second, strength */ table = 0; turn = 0; engine = 0; f = new Float64Array(TONES); s = new Float64Array(TONES); n = 0
  /** noise: middle in Hz, sharpness, strength */ fc = new Float64Array(BANDS); q = new Float64Array(BANDS).fill(.6); b = new Float64Array(BANDS); /** band 0 comes in knocks: so many a second (0 = steady), each gone after `ring` s; and where in one round they sit */ knock = 0; ring = .01; knocks: number[] = ONE
  tone(f: number, s: number) { if (this.n < TONES && s > 0) { this.f[this.n] = f; this.s[this.n++] = s } }
  noise(k: number, fc: number, q: number, s: number) { this.fc[k] = fc; this.q[k] = q; this.b[k] = s }
}
const ONE = [0], AXLES = [.05, .2, .62, .77]
/** strength (root mean square) of so many dB */
export const dB = (x: number) => 10 ** ((x - 94) / 20)
const up = (x: number, a: number, b: number) => { const t = Math.min(Math.max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t) }, clamp = (x: number, a: number, b: number) => Math.min(Math.max(x, a), b)
/** Slow restless movement round 0, -1..1 */
const drift = (t: number, seed: number) => (Math.sin(t * .31 + seed * 40) + Math.sin(t * .83 + seed * 91) * .7 + Math.sin(t * 2.1 + seed * 17) * .4) / 2.1
/** Tyres. SOURCE-like: some 66 dB at 7.5 m for a car at 50 km/h, plus 35 log(speed) (PHYSICS: 1 m = +17.5 dB); water lifts the hiss most of all. */
function tyres(p: Part, above: number, low = 850) { const x = Math.max(p.v, 0) / 13.9, s = dB(83.5 + above) * x ** 1.75; p.noise(0, low + 14 * p.v, .55, s); p.noise(1, 3400 + 60 * p.v, .5, s * (.16 + 1.15 * p.wet * up(p.v, 1, 9))) }
/** An engine behind a gearbox: rpm per m/s in each gear. */
function geared(p: Part, dt: number, idle: number, gears: number[], shiftUp: number, shiftDown: number, slips: number) {
  const work = clamp(.18 + p.a * .55 + p.v * .012, 0, 1); p.shift = Math.max(0, p.shift - dt); let r = gears[p.gear] * p.v
  if (!p.shift && p.gear < gears.length - 1 && r > shiftUp * (.72 + .4 * work)) { p.gear++; p.shift = .45 } else if (!p.shift && p.gear > 0 && r < shiftDown) { p.gear--; p.shift = .35 }
  r = Math.max(idle * (1 + .012 * drift(p.t * 3, p.seed)), gears[p.gear] * p.v + (p.gear === 0 ? slips * work * up(p.v, 0, .6) * (1 - up(p.v, 2, 6)) : 0)); p.rpm += (r - p.rpm) * (1 - Math.exp(-dt / .12)) || 0; if (p.rpm < idle * .7) p.rpm = idle
  p.mood += ((p.shift > .15 ? .1 : p.a < -.25 ? .04 : work) - p.mood) * (1 - Math.exp(-dt / .1)); return p.mood
}
const CAR = [440, 255, 170, 125, 96, 76], DIESEL = [368, 215, 152, 107, 89, 63]
const engine = (p: Part, table: number, idle: number, atIdle: number, more: number) => { p.table = table; p.turn = p.rpm / 120; p.engine = dB(atIdle + 30 * Math.log10(p.rpm / idle) + more * p.mood) }
/** Tables made in advance, by number: the mixer looks them up by name once they have come. */
export const TABLES = ['four', 'six', 'sixHard', 'twin', 'sixteen', 'prop', 'rotor'] as const
const [FOUR, SIX, SIXHARD, TWIN, SIXTEEN, PROP, ROTOR] = [0, 1, 2, 3, 4, 5, 6]
/** A bus's body: fans at the back, air that is let go now and then. */
const fans = (p: Part, s: number) => { p.noise(2, 420 + 700 * p.mood, .5, dB(s + 9 * p.mood)); p.tone(118 + 9 * p.seed, dB(s - 9)) }
/** Motors fed by an inverter: lines at the switching rate, split by twice the frequency they run at. */
const switching = (p: Part, fc: number, fe: number, s: number) => { p.tone(fc - 2 * fe, s); p.tone(fc + 2 * fe, s * .85); p.tone(fc, s * .3); p.tone(2 * fc - fe, s * .5); p.tone(2 * fc + fe, s * .45) }
/** Wheels on a rail, or rubber on none: steel roars higher as it goes faster. */
const rails = (p: Part, at22: number, fc: number) => { const x = p.v / 22, s = dB(at22) * x ** 1.5; p.noise(0, fc * (.5 + .5 * x), .5, s); p.noise(1, 2600 + 900 * x, .6, s * .3); p.noise(2, 95, .8, s * .8) }
export const RULES: Record<Machine, (p: Part, dt: number) => void> = {
  car(p, dt) { geared(p, dt, 720 + 90 * p.seed, CAR, 2650, 1250, 900); tyres(p, 2 * p.seed - 1); engine(p, FOUR, 750, 59 + 3 * p.seed, 8); p.noise(2, 300, .7, dB(55)) },
  /** the tone below 30 km/h is asked for by law (CMVSS 141: 50 to 56 dB at 2 m, pitch rising with speed by 1 % per km/h or so); which tones is JUDGED */ electric(p) { tyres(p, 2 * p.seed - 1); const kmh = p.v * 3.6, k = (1 - up(kmh, 24, 32)) * (p.v > .2 ? 1 : .35), f = (1 + .012 * kmh) * (.94 + .12 * p.seed), s = dB(56) * k * (1 + .15 * Math.sin(p.t * 5.5)); p.tone(392 * f, s); p.tone(588 * f, s * .7); p.tone(1176 * f, s * .3); p.tone(80 + 173 * p.v, dB(44 + 12 * Math.abs(p.a)) * up(p.v, .5, 6)); p.noise(2, 700, .5, dB(48) * k) },
  van(p, dt) { geared(p, dt, 760, CAR, 2300, 1200, 700); tyres(p, 3); engine(p, FOUR, 760, 65 + 2 * p.seed, 9); p.noise(2, 340, .6, dB(60)) },
  truck(p, dt) { geared(p, dt, 640 + 60 * p.seed, DIESEL, 1650, 850, 350); tyres(p, 8, 640); engine(p, SIXHARD, 650, 71 + 2 * p.seed, 9); p.noise(2, 260, .6, dB(66 + 14 * p.mood)); p.tone(p.rpm * 42 / 60 * (1 + .5 * p.mood), dB(56 + 13 * p.mood)) },
  /** 12 m diesel or hybrid: six cylinders idling at 700 rpm (35 Hz, PHYSICS), automatic gearbox; the turbocharger's whistle follows the load, the retarder growls as it brakes. JUDGED: 77 dB at 7.5 m pulling away */
  bus(p, dt) { geared(p, dt, 690 + 40 * p.seed, DIESEL, 1700, 830, 420); p.keep += (p.mood - p.keep) * (1 - Math.exp(-dt / .5)); tyres(p, 6, 620); engine(p, SIX, 700, 73, 11); fans(p, 66); p.tone((700 + 900 * p.keep) * (p.rpm / 1500) ** .6, dB(56 + 17 * p.keep)); p.tone(19 * p.rpm / 60, dB(58 + 6 * p.mood)); if (p.a < -.35) p.tone(2 * 23 * p.v / 3, dB(70) * up(p.v, 2, 5)) },
  /** SOURCE: Vancouver's trolley buses have one asynchronous motor behind an inverter and low-floor wheels. PHYSICS: a 0.96 m wheel geared about 9.8 to 1 (assumed) turns the motor 3.25 times a second for each m/s: lines at twice and six times that field, the gear's teeth at 17. JUDGED: 2 kHz switching, strongest at the start; poles hissing on the wires */
  trolley(p) {
    const n = 3.25 * Math.max(p.v, 0), pull = clamp(Math.abs(p.a) / 1.1, 0, 1), fe = 2 * n + (p.a > 0 ? 1.6 : -1.6) * pull, moves = up(p.v, .05, .6); tyres(p, 5, 620); p.noise(1, 5200, .7, p.b[1] * .6 + dB(66) * (p.v / 14) ** 1.3)
    p.tone(17 * n, dB(60 + 16 * pull) * moves * (.4 + .6 * up(p.v, 1, 8))); p.tone(34 * n, dB(52 + 15 * pull) * moves); p.tone(28 * n, dB(54 + 15 * pull) * up(p.v, 1, 5)); p.tone(6 * Math.abs(fe), dB(60 + 14 * pull) * moves); switching(p, 2000, Math.abs(fe), dB(62) * pull * (1 - .75 * up(p.v, 3, 8)) * up(p.v + p.a, .1, .5))
    const turn = (p.t + 60 * p.seed) % 75, pump = up(turn, 0, .3) * (1 - up(turn, 11, 11.3)); p.noise(2, 330, .8, dB(61) + dB(64) * pump); p.tone(48, dB(66) * pump); p.tone(96, dB(64) * pump); p.tone(144, dB(60) * pump)
  },
  motorcycle(p, dt) { geared(p, dt, 950, [520, 340, 250, 200, 165], 4200, 1700, 1500); tyres(p, -4); engine(p, TWIN, 950, 74 + 4 * p.seed, 12); p.noise(2, 900, .5, dB(60 + 16 * p.mood)) },
  /** PHYSICS: the freewheel's pawls click 24 times a turn of a 2.1 m wheel, but only while the rider does not pedal */ bicycle(p) { const free = up(drift(p.t * .7, p.seed) - 6 * Math.min(p.a, 0), -.1, .2), s = p.v / 6; p.knock = Math.max(p.v, 0) * 24 / 2.1; p.ring = .0012; p.noise(0, 3600 + 1500 * p.seed, 2.2, dB(59) * free * up(p.v, .8, 2)); p.noise(1, 2400, .4, dB(50) * s ** 1.5 * (1 + 2 * p.wet)); p.noise(2, 500, .7, dB(46) * s) },
  /** The Expo and Millennium lines' first trains. SOURCE: linear motors under the floor fed by an inverter. PHYSICS: poles some 0.29 m apart, so the field runs at v / 0.574 + slip; JUDGED: an inverter of that time switches 45, then 21, then 9 times a turn of the field, so its howl climbs three times as the train starts and falls three times as it stops */
  linear(p) {
    rails(p, 99, 900); const pull = clamp(Math.max(Math.abs(p.a) / .9, p.effort), 0, 1) * up(p.v + Math.abs(p.a), .1, .4), fe = Math.max(p.v / .574 + 5 * (p.a < -.1 ? -.5 : 1), 1), g = fe < 10 ? 45 : fe < 23 ? 21 : 9, fc = Math.min(g * fe, 900)
    if (g !== p.gear) { p.gear = g; p.shift = .05 } p.shift = Math.max(0, p.shift - .0027); const s = dB(91) * pull * (p.shift ? .4 : 1) * (1 - .55 * up(p.v, 15, 22))
    p.tone(fc - 2 * fe, s * .8); p.tone(fc + 2 * fe, s); p.tone(fc, s * .35); p.tone(2 * fc - fe, s * .6); p.tone(2 * fc + fe, s * .55); p.tone(3 * fc - 2 * fe, s * .3); p.tone(3 * fc + 2 * fe, s * .28); p.tone(4 * fc + fe, s * .15); p.tone(6 * fe, s * .25); p.tone(120, dB(66)); p.b[2] += dB(66)
  },
  /** The newer trains on the same lines: the same motors, a modern inverter at one steady pitch. JUDGED: 700 Hz */ inverter(p) { rails(p, 96, 850); const pull = clamp(Math.max(Math.abs(p.a) / .9, p.effort), 0, 1) * up(p.v + Math.abs(p.a), .1, .4), fe = Math.max(p.v / .574 + 5, 1); switching(p, 700, fe, dB(83) * pull); p.tone(6 * fe, dB(76) * pull); p.tone(120, dB(64)); p.b[2] += dB(65) },
  /** Canada Line: ordinary motors turning wheels. PHYSICS: 0.85 m wheels, gear about 5.9 to 1 (assumed), so 2.2 turns a second for each m/s; the gear's 20 teeth sing up to 1 kHz */ canada(p) { rails(p, 97, 780); const pull = clamp(Math.max(Math.abs(p.a) / .9, p.effort), 0, 1) * up(p.v + Math.abs(p.a), .1, .4), n = 2.2 * p.v; switching(p, 1050, 2 * n + 2, dB(80) * pull * (1 - .6 * up(p.v, 6, 14))); p.tone(20 * n, dB(78 + 7 * pull) * up(p.v, 1, 6)); p.tone(40 * n, dB(70 + 6 * pull) * up(p.v, 1, 6)); p.tone(6 * n, dB(76) * pull); p.b[2] += dB(63) },
  /** commuter coaches behind a diesel */ train(p) { rails(p, 98, 700); p.b[2] += dB(66) },
  /** PHYSICS: rail in 11.9 m lengths, and the four axles about two couplers knock on every joint */ wagons(p) { const x = p.v / 14; rails(p, 97, 520); p.b[1] = p.b[0] * .7; p.fc[1] = 620; p.knock = p.v / 11.9; p.knocks = AXLES; p.ring = .035; p.noise(0, 420, 1.1, dB(101) * x) },
  /** PHYSICS: a 16-cylinder two-stroke fires 16 times a turn, 300 rpm idling, 900 at full power */ locomotive(p, dt) { const want = 300 + 600 * p.effort; p.rpm += (want - p.rpm) * (1 - Math.exp(-dt / 1.5)); if (p.rpm < 200) p.rpm = want; p.table = SIXTEEN; p.turn = p.rpm / 60; p.engine = dB(88 + 16 * p.effort); p.noise(0, 170, .7, dB(88 + 12 * p.effort)); p.noise(1, 1300, .5, dB(78 + 10 * p.effort)); p.noise(2, 75, .8, dB(90) * p.v / 14); p.tone(p.rpm * 1.9 + 400, dB(68 + 16 * p.effort)) },
  motorboat(p, dt) { const want = 750 + Math.min(p.v, 16) * 200 * (1 - .3 * p.more); p.rpm += (want - p.rpm) * (1 - Math.exp(-dt / .5)); if (p.rpm < 500) p.rpm = want; p.table = p.more ? SIX : FOUR; p.turn = p.rpm / 120; p.engine = dB(72 + 14 * p.effort + 10 * up(p.v, 0, 12)); p.noise(0, 420, .5, dB(64) + dB(84) * (p.v / 10) ** 1.5); p.noise(1, 2300, .5, dB(78) * (p.v / 10) ** 1.7); p.noise(2, 110, .8, dB(68)) },
  ferry(p) { p.table = SIX; p.turn = (7 + 3 * p.effort) / 1.5; p.engine = dB(92 + 6 * p.effort); p.noise(0, 90, .7, dB(94)); p.noise(1, 700, .4, dB(76) + dB(94) * (p.v / 10) ** 1.5); p.noise(2, 260, .6, dB(84)) },
  /** SeaBus. SOURCE: 34 m, four screws, diesel; PHYSICS: engines of its size run at 700 to 1800 rpm */ seabus(p, dt) { const want = 750 + 850 * p.effort; p.rpm += (want - p.rpm) * (1 - Math.exp(-dt / 1.2)); if (p.rpm < 400) p.rpm = want; p.table = SIX; p.turn = p.rpm / 120; p.engine = dB(82 + 8 * p.effort); p.noise(0, 330, .5, dB(76) + dB(88) * (p.v / 6) ** 1.4); p.noise(1, 1900, .45, dB(66) + dB(84) * (p.v / 6) ** 1.5); p.noise(2, 140, .8, dB(82)); p.tone(p.rpm / 60 * 31, dB(68 + 8 * p.effort)) },
  /** at anchor: generators and fans, far below everything else */ ship(p) { p.table = SIX; p.turn = 4; p.engine = dB(86); p.noise(0, 210, .6, dB(90)); p.noise(1, 900, .5, dB(78)); p.noise(2, 70, .8, dB(92)); p.tone(60, dB(84)); p.tone(180, dB(76)) },
  /** SOURCE: harbour seaplanes are single-engine turboprops with three blades, 2000 to 2200 turns a minute at take-off; PHYSICS: so the blades beat 100 to 110 times a second. The older piston ones (more = 1): two blades, 73 Hz */ propeller(p, dt) {
    const rpm = (p.more ? 900 + 1300 * p.effort : 1000 + 1150 * p.effort); p.rpm += (rpm - p.rpm) * (1 - Math.exp(-dt / .8)); if (p.rpm < 300) p.rpm = rpm; const w = p.effort ** 1.2; p.table = PROP; p.turn = p.rpm / 60 * (p.more ? 2 / 3 : 1); p.engine = dB(88 + 25 * w); p.noise(0, 480, .5, dB(82 + 20 * w)); p.noise(1, 2300, .5, dB(74 + 18 * w)); p.noise(2, 130, .7, dB(80 + 18 * w)); if (p.more) p.tone(p.rpm / 60 * 4.5, dB(84 + 18 * w)); else p.tone(5200 + 900 * p.effort, dB(82 + 8 * w)) },
  jet(p) { const w = p.effort; p.noise(0, 230 + 260 * w, .45, dB(118 + 20 * w)); p.noise(1, 1500, .4, dB(110 + 16 * w)); p.noise(2, 80, .7, dB(114 + 16 * w)); p.tone(2300 + 700 * w, dB(108 + 8 * w)); p.tone(2380 + 720 * w, dB(105 + 8 * w)) },
  /** PHYSICS: four blades at some 293 turns a minute slap 20 times a second, the tail rotor hums near 108 Hz */ helicopter(p) { p.table = ROTOR; p.turn = 293 / 60; p.engine = dB(96 + 8 * p.effort); p.knock = 293 / 60 * 4; p.ring = .013; p.noise(0, 110, .8, dB(113 + 6 * p.effort)); p.noise(1, 1100, .4, dB(94)); p.noise(2, 330, .5, dB(96)); for (let h = 1; h < 6; h++) p.tone(108 * h, dB(100 - 4 * h)); p.tone(6100, dB(88)) },
  /** SOURCE: the wail goes up and down some 11 to 20 times a minute, the yelp some 240 times, about 120 dB at 3 m; JUDGED: 600 to 1500 Hz, and yelp for 4 s in every 14 (near a crossing) */ siren(p) { const c = (p.t + 14 * p.seed) % 14, yelp = c > 10, x = yelp ? .5 - .5 * Math.cos(2 * Math.PI * 4 * (c - 10)) : .5 - .5 * Math.cos(2 * Math.PI * c / 5), f = 620 * (1480 / 620) ** x; for (let h = 1; h < 9; h++) p.tone(f * h, dB(119) * h ** -.9 * (1 + .9 * Math.exp(-(((f * h - 2200) / 900) ** 2)))) },
  /** everything too far away to be told apart. `more` = how much is going on, 0..1 */ city(p) { const s = .25 + p.more, w = 1 + .25 * drift(p.t, .3); p.noise(0, 210, .4, dB(94) * s * w); p.noise(1, 760, .4, dB(87) * s * (1 + .3 * drift(p.t * 1.3, .7)) * (1 + 1.5 * p.wet)); p.noise(2, 62, .7, dB(95) * s) },
  /** `v` = m/s of air going past the ears, `more` = trees about. JUDGED: 45 dB at 5 m/s, 18 dB more each doubling, as far as 58: in a gale it would drown all else */ wind(p) { const g = 1 + .55 * drift(p.t * 1.2, .5) + .25 * drift(p.t * 4, .2), v = Math.max(p.v * g, .1) / 5, s = Math.min(dB(45) * v ** 3, dB(58)); p.noise(0, 130 + 40 * v, .5, s); p.noise(1, 380 + 150 * v, .9, s * .45); p.noise(2, 1900 + 500 * drift(p.t * 2, .9), .5, dB(43) * p.more * Math.min(v, 3) ** 1.6) },
  /** at a level crossing: two gongs in turn, about three strokes a second */ 'rail bell'(p) { const c = (p.t * 3.1) % 1, e = Math.exp(-c * 3.2) * dB(100); p.tone(760, e); p.tone(1520 * 1.02, e * .55); p.tone(2290, e * .4); p.tone(3340, e * .25) },
}
