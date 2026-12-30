import { Vector3 } from 'three'
import { day } from '../../core/day'
import { voices as reported, type Voice } from '../../core/heard'
import { busy, CYCLE } from '../../core/pace'
import { floorAt, walker } from '../../core/solid'
import type { Ctx } from '../../core/types'
import { weather } from '../../core/weather'
import { life } from '../life/host'
import { ACT, BODIES } from '../life/people/kinds'
import { stride } from '../life/people/pose'
import { BITS, DOORS, FRESH, LOOK, MOVE, SEED as LIKE, SLOTS, SPEED as FAST, WAY, WHAT as KIND, WRAP, YAW } from '../life/state'
import { KINDS } from '../life/vehicles/kinds'
import { CELL, CROSS, WALKWAYS, WIDE, type Around } from './map'
import type { Name } from './shots'
import { CUT, ECHO, EFFORT, FIELDS, GAIN, ID, MACHINE, machine, MORE, PAN, RATE, SEED, SPEED, START, VOICES, WET, WHAT, type Machine } from './voice'
/** What there is to hear, where, and how loud: 20 times a second the loudest 32 of it go to the mixer. All levels in dB, one metre from the source.
 *  It is a background, not a measurement: what wants to be noticed in a real street (horns, sirens, beeps, bells, barks, brakes) is 10 to 25 dB softer here than there and comes seldom (`may`), and what passes close by is held back (`KNEE`). */
export interface Shots { names: string[]; at: number[]; sec: number[] }
interface Event { id: number; what: number; start: number; end: number; x: number; y: number; z: number; at: number; near: number; rate: number; /** loudness it is given above its due when it comes to who is heard: what tells one something goes first */ first: number; /** a crossing's own signal: does not count as noise of the street */ signal: boolean }
const MOST = 200, /** dB at the ear above which a single thing gains only .4 dB for each */ KNEE = 54, NOON: [number, number, number] = [781, 48, -3466], GUN: [number, number, number] = [456, 4, -4594], TAU = 2 * Math.PI, NONE = -99
const clamp = (x: number, a: number, b: number) => Math.min(Math.max(x, a), b), up = (x: number, a: number, b: number) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t) }, chance = (a: number, b: number) => { const s = Math.sin(a * 12.9898 + b * 78.233) * 43758.5453; return s - Math.floor(s) }, power = (dB: number) => 10 ** (dB / 10), /** the same number for the same place, whatever list it stands in */ place = (x: number, z: number, of: number) => of * 2 ** 40 + Math.round(x * 4 + 2e5) * 2 ** 19 + Math.round(z * 4 + 2e5)
/** Each kind of vehicle: its machine, how loud it is standing, and rolling at 50 km/h (only to choose who is heard) */
const DRIVES: Record<string, [Machine, number, number]> = { van: ['van', 65, 87], delivery: ['van', 66, 88], truck: ['truck', 72, 92], garbage: ['truck', 73, 92], concrete: ['truck', 73, 92], tractor: ['truck', 73, 93], bus: ['bus', 74, 91], 'long bus': ['bus', 74, 92], shuttle: ['van', 67, 88], trolley: ['trolley', 62, 89], 'long trolley': ['trolley', 62, 90], motorcycle: ['motorcycle', 75, 90], 'fire engine': ['truck', 74, 92] }
const CYCLES = /bike|scooter/, RIDES: Record<string, [Machine, number, number]> = { 'skytrain i': ['linear', 70, 9], skytrain: ['inverter', 68, 9], 'canada line': ['canada', 67, 9], 'west coast express': ['train', 72, 12], freight: ['wagons', 60, 10], seabus: ['seabus', 88, 8], ferry: ['ferry', 98, 15], boat: ['motorboat', 82, 3], yacht: ['motorboat', 72, 2], tug: ['seabus', 88, 5], freighter: ['ship', 95, 25], seaplane: ['propeller', 100, 4], airliner: ['jet', 128, 30], helicopter: ['helicopter', 112, 5] }
const HORNS: Record<string, Name> = { seabus: 'seabusHorn', ferry: 'ferryHorn', freighter: 'shipHorn', 'west coast express': 'horn5', tug: 'boatHorn' }
const CALLS: Record<string, Name[]> = { crow: ['crow1', 'crow2', 'crow3'], gull: ['gull1', 'gull1', 'gull2'], goose: ['goose1', 'goose2'], 'goose snow': ['goose2'], 'duck hen': ['duck'], 'duck drake': ['duck'], pigeon: ['coo'], heron: ['heron'], eagle: ['eagle'], hawk: ['eagle'], 'songbird starling': ['starling'], 'songbird sparrow': ['sparrow', 'chickadee', 'robin'], 'songbird swallow': ['chickadee'], seal: ['blow'] }
interface Known { x: number; y: number; z: number; vx: number; vy: number; vz: number; t: number; calls: number; speed: number; seen: number; v: Voice }
export class Scene {
  around: Around | undefined; private list = new Float64Array(MOST * FIELDS); private keys = new Float64Array(MOST); private level = new Float64Array(MOST); private rank = new Float64Array(MOST); private n = 0
  private held = new Float64Array(VOICES); private ids = new Float64Array(VOICES); readonly block = new Float64Array(VOICES * FIELDS); private next = 1; private events: Event[] = []; private order: number[] = []
  private eye = new Vector3(); private was = new Vector3(1e9, 0, 0); private go = new Vector3(); private look = new Vector3(); private side = new Vector3(); private inside = false; private high = 0; private ground = 0; private now = 0; private late = 0; private noise = 1e4; private street = 55
  private cars: number[] = []; private folk: number[] = []; private seen = -1; private state = new Uint8Array(SLOTS); private paid = new Float64Array(SLOTS); private ways = new Float32Array(SLOTS); private known = new Map<string, Known>(); private polled = 0; private polls = 0; private talk = [0, 0, 0, 0, 0, 0, 0, 0]; private guitar = -1
  private hour = -1; private cues = new Map<number, number>(); private own = 0; private foot = 0; private waves = new Map<number, number>(); private dens = .4; wide = 30; back = 0; private looked = 0; private seed = 1; private rests = new Map<string, number>()
  /** what was started, for tests: name, when, how long under way, where, dB at the ear */ log?: (e: { what: string; start: number; way: number; x: number; y: number; z: number; ear: number }) => void
  constructor(private ctx: Ctx, private shots: Shots) {}
  private dice() { this.seed = (this.seed * 48271) % 2147483647; return this.seed / 2147483647 }
  /** Is it time for another one of these? At most every `rest` s, a little more or less, and never in the first seconds. */
  private may(what: string, rest: number) { const t = this.rests.get(what); if (t === undefined || t > this.now) { if (t === undefined) this.rests.set(what, this.now + rest * this.dice()); return false } this.rests.set(what, this.now + rest * (.7 + .6 * this.dice())); return true }
  private no(name: Name) { return this.shots.names.indexOf(name) }
  /** Metres to the eye. */ private far(x: number, y: number, z: number) { return Math.hypot(x - this.eye.x, y - this.eye.y, z - this.eye.z) }
  /** 0 = open air between here and there, 1 = buildings */
  private hidden(x: number, y: number, z: number, d: number) {
    const a = this.around; if (!a || d < 9) return 0; const n = clamp(Math.ceil(d / 7), 3, 14), e = this.eye; let hit = 0
    for (let i = 1; i < n; i++) { const k = i / n, cx = Math.floor((e.x + (x - e.x) * k - a.x0) / CELL), cz = Math.floor((e.z + (z - e.z) * k - a.z0) / CELL); if (cx < 0 || cz < 0 || cx >= WIDE || cz >= WIDE) continue; if (a.tops[cz * WIDE + cx] > e.y + (y - e.y) * k + .8 && ++hit > 1) return 1 } return hit * .4
  }
  /** One more that might be heard: `at` dB at 1 m; `near` = how big it is, within which it gets no louder; its speed as a vector. Gives back where its numbers begin, or -1 when it is lost in the noise. */
  private add(key: number, what: number, at: number, x: number, y: number, z: number, near: number, vx = 0, vy = 0, vz = 0, first = 0, signal = false) {
    const e = this.eye, dx = x - e.x, dy = y - e.y, dz = z - e.z, r = Math.hypot(dx, dy, dz), d = Math.max(r, near); let l = at - 20 * Math.log10(d) - d * .004; if (l < Math.max(this.street - (what >= MACHINE ? 18 : 26) - first, 8) || this.n >= MOST) return -1
    const wall = this.hidden(x, y, z, r); l -= 10 * wall + (this.inside ? 16 : 0); if (l > KNEE) l = KNEE + (l - KNEE) * .4; if (!signal) this.noise += power(l)
    const i = this.n++, o = i * FIELDS, q = this.list, ux = r > .01 ? dx / r : 0, uy = r > .01 ? dy / r : 0, uz = r > .01 ? dz / r : 0, behind = this.look.x * ux + this.look.y * uy + this.look.z * uz < -.1 ? .75 : 1
    let cut = 20000 / (1 + (d / 30) ** .85) * behind * (1 - .25 * weather.lying); if (wall) cut = Math.min(cut, 700 + 5000 * (1 - wall)); if (this.inside) cut = Math.min(cut, 700)
    const g = this.go, away = (vx - g.x) * ux + (vy - g.y) * uy + (vz - g.z) * uz
    this.keys[i] = key; this.level[i] = l; this.rank[i] = l + first; q[o + WHAT] = what; q[o + START] = 0; q[o + GAIN] = 10 ** ((l - (what >= MACHINE ? at : 94)) / 20) // a machine brings its own strength
    q[o + PAN] = clamp((this.side.x * ux + this.side.z * uz) * r / (r + 1.2), -1, 1); q[o + CUT] = cut; q[o + RATE] = 340 / (340 + clamp(away, -110, 110)); q[o + ECHO] = this.inside ? 0 : .3 * Math.exp(-this.high / 40) * (1 + .6 * wall); q[o + SPEED] = 0; q[o + EFFORT] = .5; q[o + SEED] = .5; q[o + WET] = weather.wet; q[o + MORE] = 0; return o
  }
  /** Something that comes from everywhere: `ear` dB where one stands. */
  private bed(key: number, what: number, ear: number, own: number, cut = 20000) { if (ear < 6 || this.n >= MOST) return -1; const i = this.n++, o = i * FIELDS, q = this.list; this.noise += power(ear); this.keys[i] = key; this.level[i] = ear; this.rank[i] = ear + 30; q.fill(0, o, o + FIELDS); q[o + WHAT] = what; q[o + GAIN] = 10 ** ((ear - (what >= MACHINE ? own : 94)) / 20); q[o + PAN] = 2; q[o + CUT] = cut; q[o + RATE] = 1; q[o + SEED] = (key * .37) % 1; q[o + WET] = weather.wet; return o }
  /** Play something made in advance once, `after` s from now; it takes as long as sound does to get here. */
  play(name: Name, x: number, y: number, z: number, more = 0, after = 0, o: { near?: number; first?: number; rate?: number; signal?: boolean } = {}) {
    const what = this.no(name), at = this.shots.at[what] + more, d = this.far(x, y, z), rate = o.rate ?? 1; if (this.shots.sec[what] === undefined || at - 20 * Math.log10(Math.max(d, 1)) < Math.max(this.street - 26 - (o.first ?? 0), 8)) return
    const start = this.now + Math.max(after + d / 340 - this.late, .004); this.events.push({ id: this.next++, what, start, end: start + this.shots.sec[what] / rate + .02, x, y, z, at, near: o.near ?? 1, rate, first: o.first ?? 0, signal: !!o.signal }); this.log?.({ what: name, start, way: d / 340, x, y, z, ear: at - 20 * Math.log10(Math.max(d, o.near ?? 1)) })
  }
  /** dt: s since the last time; now: the audio clock; late: s from there to the loudspeaker, so that what goes with the picture starts that much sooner. */
  tick(dt: number, now: number, late = 0) {
    const { camera } = this.ctx, e = this.eye.copy(camera.position); this.now = now; this.late = late; this.n = 0; this.noise = 1e3
    const jump = e.distanceTo(this.was); if (jump > 60) { this.go.set(0, 0, 0); this.cues.clear(); if (jump > 300) this.events = this.events.filter(v => v.near > 20); this.known.clear() } else { const k = 1 - Math.exp(-dt / .15); this.go.x += ((e.x - this.was.x) / dt - this.go.x) * k; this.go.y += ((e.y - this.was.y) / dt - this.go.y) * k; this.go.z += ((e.z - this.was.z) / dt - this.go.z) * k }
    this.was.copy(e); const flown = this.go.length(); if (flown > 40) this.go.multiplyScalar(40 / flown); camera.getWorldDirection(this.look); this.side.set(-this.look.z, 0, this.look.x).normalize()
    this.ground = this.ctx.groundAt(e.x, e.z) ?? this.ground; this.high = Math.max(e.y - this.ground, 0); this.inside = floorAt(e.x, e.y, e.z) !== null
    const fresh = life().vehicles.version !== this.seen; if (fresh) { this.seen = life().vehicles.version; this.sort() }
    this.beds(dt, flown); this.vehicles(dt, fresh); this.people(fresh); this.others(dt, now); this.crossings(now); this.still(dt, now); this.clock(); this.steps(dt)
    for (let i = this.events.length - 1; i >= 0; i--) { const v = this.events[i]; if (v.end < now - .1) { this.events[i] = this.events[this.events.length - 1]; this.events.pop(); continue } if (v.start > now + .25) continue; const o = this.add(-v.id, v.what, v.at, v.x, v.y, v.z, v.near, 0, 0, 0, v.first + 4, v.signal); if (o >= 0) { this.list[o + START] = v.start; this.list[o + RATE] *= v.rate } }
    this.street += (clamp(10 * Math.log10(this.noise), 24, 95) - this.street) * (1 - Math.exp(-dt / 1.2)); if ((this.looked -= dt) < 0) { this.looked = .4; this.fronts() } this.choose(); return this.block
  }
  /** The loudest get the 32 voices; whoever has one keeps it until something 4 dB louder comes. */
  private choose() {
    const { order, rank, keys, held, ids, block, list } = this; order.length = 0; const has = new Map<number, number>(); for (let v = 0; v < VOICES; v++) if (held[v]) has.set(held[v], v)
    for (let i = 0; i < this.n; i++) { if (has.has(keys[i])) rank[i] += 4; order.push(i) } order.sort((a, b) => rank[b] - rank[a]); if (order.length > VOICES) order.length = VOICES
    const stays = new Uint8Array(VOICES), fresh: number[] = []; for (const i of order) { const v = has.get(keys[i]); if (v === undefined) fresh.push(i); else { stays[v] = 1; block.set(list.subarray(i * FIELDS, (i + 1) * FIELDS), v * FIELDS); block[v * FIELDS + ID] = ids[v] } }
    for (let v = 0; v < VOICES; v++) if (!stays[v]) { const i = fresh.pop(); if (i === undefined) { held[v] = 0; block[v * FIELDS + ID] = 0; continue } held[v] = keys[i]; ids[v] = this.next++; block.set(list.subarray(i * FIELDS, (i + 1) * FIELDS), v * FIELDS); block[v * FIELDS + ID] = ids[v] }
  }
  /** How far apart the fronts stand here, for the echo: the narrowest of four ways across. */
  private fronts() {
    const a = this.around; if (!a) return; let best = 90, tall = 0; const e = this.eye
    for (let k = 0; k < 4; k++) { let sum = 0, h = 1e9; for (const s of [1, -1]) { let r = 4, t = 0; for (; r < 48; r += 4) { const c = Math.floor((e.x + Math.cos(k * TAU / 8) * r * s - a.x0) / CELL), d = Math.floor((e.z + Math.sin(k * TAU / 8) * r * s - a.z0) / CELL); t = c < 0 || d < 0 || c >= WIDE || d >= WIDE ? NONE : a.tops[d * WIDE + c] - e.y; if (t > 3) break } sum += r; h = Math.min(h, t) } if (sum < best && h > 3) { best = sum; tall = h } }
    this.wide += (clamp(best, 10, 70) - this.wide) * .3; this.back += ((best < 90 && !this.inside ? .62 * up(tall, 3, 22) : .12) * Math.exp(-this.high / 60) * (1 - .6 * weather.lying) - this.back) * .3
  }
  /** Ten times a second: which vehicles and people are near enough. */
  private sort() {
    const { vehicles: V, people: P } = life(), e = this.eye, { cars, folk } = this, T = this.talk.fill(0); cars.length = folk.length = 0; this.guitar = -1; let many = 0
    for (let s = 0; s < SLOTS; s++) {
      if (V.look[s * LOOK + KIND] >= 0) { many++; const o = s * MOVE, d = Math.hypot(V.move[o] - e.x, V.move[o + 1] - e.y, V.move[o + 2] - e.z); if (V.move[o + BITS] & FRESH) this.state[s] = 0; if (d < 320) { const k = KINDS[V.look[s * LOOK + KIND]].name, m = DRIVES[k], v = Math.abs(V.move[o + FAST]), cyc = CYCLES.test(k); this.paid[s] = (cyc ? 40 + v * 2 : Math.max(m?.[1] ?? 61, (m?.[2] ?? 84) + 35 * Math.log10(Math.max(v, .1) / 13.9))) - 20 * Math.log10(Math.max(d, 3)); if (!k.endsWith('tail') && k !== 'trailer') cars.push(s) } }
      if (P.look[s * LOOK + KIND] >= 0) { const o = s * MOVE, dx = P.move[o] - e.x, dz = P.move[o + 2] - e.z, d = Math.hypot(dx, P.move[o + 1] - e.y, dz), act = P.move[o + BITS] >> 5 & 31; if (P.move[o + BITS] & FRESH) this.ways[s] = P.move[o + WAY]; if (d > 110) continue; if (d < 16) folk.push(s); if (ACT[act] === 'play guitar') this.guitar = s; const w = ACT[act] === 'talk' || ACT[act] === 'listen' || ACT[act] === 'eat' || ACT[act] === 'drink' ? 1 : .25, n = d < 28 ? 0 : 4, q = w / (1 + d * d / (n ? 900 : 60)); T[n] += w; T[n + 1] += dx * q; T[n + 2] += dz * q; T[n + 3] += q }
    }
    cars.sort((a, b) => this.paid[b] - this.paid[a]); if (cars.length > 18) cars.length = 18; this.dens += ((many ? clamp(many / 700, .03, 1.2) : .35) - this.dens) * .05
  }
  private beds(dt: number, flown: number) {
    const w = weather.now, h = day.hour, traffic = busy('traffic', h), snow = weather.lying * 6, wall = this.inside ? 16 : 0
    // the whole city as one: some 36 dB in a sleeping suburb, 55 downtown at noon (JUDGED); higher up more of it is heard and all of it is farther away
    let o = this.bed(1, machine.city, 35 + 21 * Math.sqrt(traffic * this.dens) - 5 * Math.log10(1 + (this.high / 90) ** 2) - snow - wall, 97 + 20 * Math.log10(.25 + .1 + .6 * traffic * this.dens), this.inside ? 500 : 2600); if (o >= 0) this.list[o + MORE] = .1 + .6 * traffic * this.dens
    const air = w.wind * clamp((Math.max(this.high, 1.5) / 10) ** .2, .6, 2) * (this.high < 8 ? .6 : 1) + Math.min(flown, 60) * .06; if (!this.inside) { o = this.bed(2, machine.wind, 45, 45); this.list[o + SPEED] = air; this.list[o + MORE] = this.high < 25 ? .7 : 0; this.noise += power(Math.min(45 + 60 * Math.log10(Math.max(air, .5) / 5), 58)) }
    if (w.rain > .004) {
      const low = 9 * up(this.high, 15, 120), L = 61 + 18 * Math.log10(w.rain)
      if (this.inside) this.bed(3, this.no('rainRoof'), L - 10, 0, 1800); else { this.bed(4, this.no('rainHard'), L - low, 0); this.bed(5, this.no('rainFew'), Math.min(L + 3, 50) - low, 0); this.bed(6, this.no('rainLeaves'), L - 3 - low, 0) }
    }
    if (weather.wet > .3 && this.high < 6 && !this.inside && this.dice() < dt * 3.5) { const a = this.dice() * TAU, r = 1.5 + 4 * this.dice(); this.play(this.dice() < .6 ? 'drip1' : 'drip2', this.eye.x + Math.cos(a) * r, this.eye.y - 1, this.eye.z + Math.sin(a) * r, 0, 0, { rate: .8 + .5 * this.dice() }) }
  }
  private vehicles(dt: number, fresh: boolean) {
    const V = life().vehicles, m = V.move, now = this.now, a = this.around, hour = day.hour
    for (const s of this.cars) {
      const what = V.look[s * LOOK + KIND]; if (what < 0) continue
      const k = KINDS[what].name, o = s * MOVE, x = m[o], y = m[o + 1] + .6, z = m[o + 2], v = m[o + FAST], seed = V.look[s * LOOK + LIKE], own = seed / 65536, yaw = m[o + YAW], vx = -Math.sin(yaw) * v, vz = -Math.cos(yaw) * v, key = 2 ** 33 + s * 65536 + seed, cyc = CYCLES.test(k), d = this.far(x, y, z)
      const drive = DRIVES[k], kind: Machine = cyc ? 'bicycle' : drive ? drive[0] : chance(own, 3) < (k === 'taxi' ? .3 : .09) ? 'electric' : 'car' // about one car in eleven is electric here (JUDGED from sales; the picture does not say)
      const q = this.add(key, machine[kind], this.paid[s] + 20 * Math.log10(Math.max(d, 3)), x, y, z, 1.8, vx, 0, vz); if (q >= 0) { this.list[q + SPEED] = Math.abs(v); this.list[q + SEED] = own }
      const bits = m[o + BITS], st = this.state[s], lights = /police|ambulance|fire/.test(k) && !!(bits & DOORS)
      if (lights) { const q = this.add(key + 2 ** 32, machine.siren, 94, x, y + 2, z, 3, vx, 0, vz, 6); if (q >= 0) this.list[q + SEED] = own; }
      if (!fresh) continue
      const open = !!(bits & DOORS) && !lights, moves = Math.abs(v) > .35, bus = /bus|trolley|shuttle/.test(k)
      if (bus && d < 50) { // 1 = doors open, 2 = moves, 4 = has just shut them
        if (open && !(st & 1)) { this.play('doorOpen', x, y + .5, z, -8, .25); if (st & 2) this.play('brakes', x, y, z, -20, .05, { near: 2, rate: .94 + .12 * own }); if (chance(own, Math.floor(now / 20)) < .1) this.play('kneel', x, y + .5, z, -12, 1.7) }
        if (!open && st & 1) { this.play('chime', x, y + 1.5, z, -8, 0, { near: 1.5 }); this.play('doorShut', x, y + .5, z, -10) }
        if (moves && st & 4) this.play('brakes', x, y, z, -24, 0, { near: 2, rate: 1.15 })
        if (moves && d < 7 && v > 4 && v < 9 && bits & 2 && this.dice() < .06) this.play('ding', this.eye.x + (x - this.eye.x) * .3, y + 1.4, this.eye.z + (z - this.eye.z) * .3, -14)
        if (kind === 'trolley' && moves && a) for (let i = 0; i < a.places.length; i += 3) if (a.kinds[a.places[i + 2]] === 'switch' && Math.hypot(a.places[i] - x, a.places[i + 1] - z) < 4 && !(this.waves.get(-1 - s)! > now)) { this.waves.set(-1 - s, now + 6); this.play('frog', x, y + 5, z, -12, 0, { rate: .9 + .2 * own }) }
      } else if (kind === 'truck' && !moves && st & 2 && d < 40 && chance(own, now) < .3) this.play('brakes', x, y, z, -22, .1, { near: 2, rate: .9 })
      if (v < -.25 && drive && d < 60 && this.may('reverse', 120)) this.play('reverse', x, y, z, -20)
      this.state[s] = (open ? 1 : 0) | (moves ? 2 : 0) | (!open && st & 1 ? 4 : moves ? 0 : st & 4)
      if (cyc && d < 22 && v > 3 && walker.on && this.may('bikeBell', 90)) this.play('bikeBell', x, y + .5, z, -12)
    }
    const near = this.cars; if (near.length > 4 && this.dice() < dt * busy('traffic', hour) * (hour > 22 || hour < 7 ? .1 : 1) / 700) { const s = near[Math.floor(this.dice() * near.length)], o = s * MOVE, k = KINDS[Math.max(V.look[s * LOOK + KIND], 0)].name; if (!CYCLES.test(k) && this.far(m[o], m[o + 1], m[o + 2]) > 14) this.play(DRIVES[k]?.[0] === 'truck' || /bus|trolley/.test(k) ? 'truckHorn' : this.dice() < .7 ? 'hoot' : 'honk', m[o], m[o + 1] + .7, m[o + 2], -18, 0, { near: 2, rate: .9 + .2 * this.dice() }) }
  }
  /** What the ground is like to walk on. */
  private floor(x: number, z: number): 'hard' | 'grass' | 'gravel' | 'wood' { const w = this.around?.ways; let best = 9, kind = 0; if (w) for (let i = 0; i < w.length; i += WALKWAYS) { const d = (w[i] - x) ** 2 + (w[i + 1] - z) ** 2; if (d < best) { best = d; kind = w[i + 3] } } return kind === 7 ? 'grass' : kind === 2 ? 'gravel' : kind === 8 ? 'wood' : 'hard' }
  private tread(x: number, y: number, z: number, more: number) { let f: string = this.floor(x, z); if (f === 'hard' && weather.wet > .35) f = 'wet'; this.play(`${f}${1 + Math.floor(this.dice() * (f === 'hard' ? 3 : 2))}` as Name, x, y, z, more - weather.lying * 5, 0, { rate: .92 + .16 * this.dice() }) }
  private people(fresh: boolean) {
    const P = life().people, m = P.move, h = day.hour, T = this.talk
    if (fresh) for (const s of this.folk) {
      const body = BODIES[P.look[s * LOOK + KIND]], o = s * MOVE; if (!body) continue
      let way = m[o + WAY] - this.ways[s]; if (way < -WRAP / 2) way += WRAP; if (body.name === 'dog') { if (this.may('dog', 240)) this.play(this.dice() < .5 ? 'dog1' : 'dog2', m[o], m[o + 1] + .4, m[o + 2], -20); continue }
      const v = m[o + FAST], half = stride(v, body.tall * .53) / 2; if (v < .25 || way > 3 * half || way < 0) this.ways[s] = m[o + WAY]; else if (way >= half) { this.ways[s] = (this.ways[s] + half) % WRAP; this.tread(m[o], m[o + 1] + .1, m[o + 2], v > 2 ? -5 : -9) }
    }
    // voices without words, once for those close by and once for the crowd behind them
    for (const n of [0, 4]) if (T[n] > 1.2) { const r = n ? 45 : 7, l = Math.hypot(T[n + 1], T[n + 2]) || 1, spread = l / T[n + 3], k = Math.min(spread, r) / l, o = this.add(3e9 + n, this.no('murmur'), 50 + 7 * Math.log10(T[n]) - (h > 23 || h < 6 ? 3 : 0), this.eye.x + T[n + 1] * k, this.ground + 1.6, this.eye.z + T[n + 2] * k, n ? 25 : 4); if (o >= 0) { this.list[o + SEED] = n ? .61 : .13; this.list[o + RATE] = n ? .96 : 1.03; if (!n && T[0] > 9) this.list[o + PAN] *= .4 } }
    if (this.guitar >= 0) { const o = this.guitar * MOVE; this.add(3e9 + 9, this.no('guitar'), 62, m[o], m[o + 1] + 1, m[o + 2], 1.5) }
  }
  private others(dt: number, now: number) {
    if (now - this.polled > .24 || now < this.polled) { this.polled = now; this.polls++; for (const [layer, all] of reported()) for (const v of all()) { const key = `${layer}/${v.id}`, k = this.known.get(key); if (!k) { this.known.set(key, { x: v.x, y: v.y, z: v.z, vx: 0, vy: 0, vz: 0, t: now, calls: v.call ?? 0, speed: v.speed, seen: this.polls, v }); continue }
      const t = now - k.t; if (t > .05) { const f = Math.hypot(v.x - k.x, v.y - k.y, v.z - k.z) / t < Math.max(30, v.speed * 2) ? 1 / t : 0, u = f ? .6 : 1; k.vx += ((v.x - k.x) * f - k.vx) * u; k.vy += ((v.y - k.y) * f - k.vy) * u; k.vz += ((v.z - k.z) * f - k.vz) * u } k.x = v.x; k.y = v.y; k.z = v.z; k.t = now; k.seen = this.polls; k.v = v
      if (RIDES[v.kind]?.[0] && /sky|canada/.test(v.kind) && v.speed < .05 && k.speed >= .05) this.play('trainDoors', v.x, v.y + 1.5, v.z, -10, .7, { near: 3 }); k.speed = v.speed; const c = (v.call ?? 0) - k.calls; k.calls = v.call ?? 0; if (c > 0) this.call(v) } for (const [key, k] of this.known) if (k.seen < this.polls) this.known.delete(key) }
    for (const k of this.known.values()) {
      const v = k.v, r = RIDES[v.kind]; if (!r) { if (v.which === 'flock' && this.dice() < dt * 1.2 * (v.effort ?? .5)) { const f = () => (this.dice() - .5) * 140; this.play(CALLS.crow[Math.floor(this.dice() * 3)], v.x + f(), v.y + f() * .2, v.z + f(), -12, this.dice() * .3, { rate: .9 + .2 * this.dice() }) } continue }
      const motor = v.kind === 'freight' && v.which === 'engine', effort = v.effort ?? .4; if (v.kind === 'yacht' && effort < .05) continue; const t = Math.min(now - k.t, .5), rail = /sky|canada|express/.test(v.kind), at = motor ? 90 + 14 * effort : rail ? Math.max(r[1] + 18 * effort, 98 + 30 * Math.log10(Math.max(v.speed, .1) / 22)) : v.kind === 'freight' ? 99 + 20 * Math.log10(Math.max(v.speed, .2) / 14) : r[1] + 14 * effort
      const o = this.add(4 * 2 ** 32 + (k.v.id + 1) * 64 + (motor ? 1 : 0), motor ? machine.locomotive : machine[r[0]], at, k.x + k.vx * t, k.y + 1 + k.vy * t, k.z + k.vz * t, r[2], k.vx, k.vy, k.vz); if (o < 0) continue
      this.list[o + SPEED] = v.speed; this.list[o + EFFORT] = effort; this.list[o + SEED] = chance(v.id, 5); this.list[o + MORE] = v.kind === 'seaplane' ? +(v.id % 4 === 0) : v.kind === 'yacht' ? 1 : 0; if (v.kind === 'west coast express') { const p = this.add(4 * 2 ** 32 + (v.id + 1) * 64 + 2, machine.locomotive, 90 + 12 * effort, k.x, k.y + 2, k.z, 12, k.vx, k.vy, k.vz); if (p >= 0) this.list[p + EFFORT] = effort }
    }
  }
  /** Something reported one call more. */
  private call(v: Voice) {
    if (v.which === 'doors') { this.play('chime', v.x, v.y + 2, v.z, -4, .1, { near: 2 }); this.play('trainDoors', v.x, v.y + 1.5, v.z, -10, 1.3, { near: 3 }); return }
    if (v.which === 'wings') return this.play('wings', v.x, v.y, v.z, 6 * (v.effort ?? 0), 0, { near: 3 })
    if (v.kind === 'freight') { if (this.may('horn', 240)) for (const [n, t] of [['horn3', 0], ['horn3', 3.9], ['horn3short', 7.8], ['horn3', 9.6]] as const) this.play(n, v.x, v.y + 4, v.z, -26, t, { near: 5 }); return } // two long, one short, one long before a crossing: the railways' rule 14(l)
    if (v.which === 'horn') { if (this.may('horn', 240)) this.play(HORNS[v.kind] ?? 'boatHorn', v.x, v.y + 6, v.z, -24, 0, { near: 5 }); return }
    const c = CALLS[`${v.kind} ${v.which}`] ?? CALLS[v.kind]; if (c && this.may(v.kind.split(' ')[0], /song/.test(v.kind) ? 7 : 16)) this.play(c[Math.floor(this.dice() * c.length)], v.x, v.y, v.z, (v.which === 'drake' ? -9 : 0) - (/song|pigeon|seal/.test(v.kind) ? 6 : 14), 0, { rate: (v.kind === 'hawk' ? .72 : 1) * (.94 + .12 * chance(v.id, 7)) })
  }
  /** Crossings with a signal for the blind. The bird sings exactly while the drawn light says walk (core/pace.ts), the tick at the push buttons the rest of the time. As loud as the street asks for: the real ones measure it too. Here just loud enough for whoever stands at the crossing. */
  private crossings(now: number) {
    const a = this.around; if (!a) return; const c = a.crossings, time = day.u.uDayTime.value, night = day.hour > 22 || day.hour < 7, bird = clamp(this.street + 4, 48, night ? 52 : 64) - 90, tick = clamp(this.street - 6, 36, 50) - 60
    for (let i = 0; i < c.length; i += CROSS) {
      const mx = (c[i] + c[i + 2]) / 2, mz = (c[i + 1] + c[i + 3]) / 2, y = c[i + 4] + 2.6, d = this.far(mx, y, mz); if (d > 45) continue
      const [offset, axis, axes, gives, ns] = c.subarray(i + 5, i + 10), slot = CYCLE / axes, t = (((time + offset - axis * slot) % CYCLE) + CYCLE) % CYCLE, walk = slot - 12, name: Name = gives & 4 ? 'melody' : ns ? 'cuckoo' : 'peep', every = gives & 4 ? 1.2 : ns ? 1.5 : 1, long = gives & 4 ? 1.2 : ns ? .41 : .14, key = place(c[i] + c[i + 2], c[i + 1] + c[i + 3], 0)
      if (gives & 1) { const n = Math.ceil(t / every - .02) % Math.round(CYCLE / every), wait = ((n * every - t) % CYCLE + CYCLE) % CYCLE, id = Math.round((time + wait) % 3600 * 10); if (wait < .3 && n * every + long <= walk && this.cues.get(key) !== id) { this.cues.set(key, id); for (const e of [0, 2]) this.play(name, c[i + e], y, c[i + e + 1], bird, wait, { first: 2, signal: true }) } }
      if (gives & 2 && d < 40 && (t > walk || !(gives & 1))) for (const e of [0, 2]) if (this.far(c[i + e], y - 1.5, c[i + e + 1]) < 7) { const k = key + (e + 1) * 2 ** 41, own = now + chance(c[i], c[i + 1]) + e * .11, n = Math.ceil(own); if (n - own < .3 && this.cues.get(k) !== n) { this.cues.set(k, n); this.play('tick', c[i + e], y - 1.5, c[i + e + 1], tick, n - own, { signal: true }) } }
    }
  }
  /** Places: beaches, fountains, playgrounds, cafes, the railway's bells. */
  private still(dt: number, now: number) {
    const a = this.around; if (!a) return; const h = day.hour, w = weather.now, p = a.places, dry = 1 - up(w.rain, .02, .15), best: Record<string, [number, number]> = {}
    for (let i = 0; i < p.length; i += 3) { const k = a.kinds[p[i + 2]], d = Math.hypot(p[i] - this.eye.x, p[i + 1] - this.eye.z); if (!(d >= best[k]?.[0])) best[k] = [d, i]
      if (k === 'beach' && d < 420 && !(this.waves.get(place(p[i], p[i + 1], 0))! > now)) { const at = place(p[i], p[i + 1], 0), first = !this.waves.has(at); this.waves.set(at, now + (first ? 5 * chance(p[i], 1) : 6 + 5 * this.dice())); if (!first) this.play(this.dice() < .5 ? 'wave1' : 'wave2', p[i] + 30 * (this.dice() - .5), .6, p[i + 1] + 30 * (this.dice() - .5), -10 + 12 * Math.log10(Math.max(w.wind, 1)), 0, { near: 9, rate: .85 + .3 * this.dice() }) } }
    const loop = (k: string, name: Name, at: number, near: number, more = 1.2, cut = 0) => { const b = best[k]; if (!b || at < 20) return; const i = b[1], o = this.add(place(p[i], p[i + 1], 1), this.no(name), at, p[i], (this.ctx.groundAt(p[i], p[i + 1]) ?? this.ground) + more, p[i + 1], near); if (o >= 0) { this.list[o + SEED] = chance(p[i], p[i + 1]); if (cut) this.list[o + CUT] = Math.min(this.list[o + CUT], cut) } }
    loop('shore', 'lap', 54 + 8 * Math.log10(Math.max(w.wind, 1)), 5, .2); if (w.warm > 2) loop('fountain', 'fountain', 62, 3)
    loop('playground', 'children', 48 + 10 * busy('leisure', h) * dry - (h < 8.5 || h > 20 ? 60 : 0), 9); const recess = h > 10.25 && h < 10.6 || h > 12 && h < 12.8 || h > 14.9 && h < 15.4; loop('schoolyard', 'children', recess ? 56 + 8 * dry : 0, 14)
    const cafe = h > 6.5 && h < 18.5 ? 50 : 0, bar = h > 11 || h < 1.5 ? 44 + 10 * busy('evening', h) : 0; if (this.inside && Math.min(best.cafe?.[0] ?? 99, best.bar?.[0] ?? 99) < 16) this.bed(7, this.no('cafe'), Math.max(cafe, bar) - 3, 0); else { loop('cafe', 'cafe', cafe, 2, 1.5, 2600); loop('bar', 'cafe', bar, 2, 1.5, 2200) }
    if (this.dens < .5 && h > 6 && h < 23 && this.dice() < dt / 900) { const b = this.dice() * TAU, r = 50 + 170 * this.dice(); this.play(this.dice() < .6 ? 'dog1' : 'dog2', this.eye.x + Math.cos(b) * r, this.ground + 1, this.eye.z + Math.sin(b) * r, -16, 0, { rate: .85 + .3 * this.dice() }) } // a dog in some garden
    const s = day.u.uDayTime.value % 3600, g = a.gates; for (let i = 0; i < g.length; i += 18) for (let k = 2; k < 18; k += 2) if (g[i + k] >= 0 && s >= g[i + k] && s < g[i + k + 1]) this.add(place(g[i], g[i + 1], 2), machine['rail bell'], 78, g[i], (this.ctx.groundAt(g[i], g[i + 1]) ?? this.ground) + 3.5, g[i + 1], 2)
  }
  /** What the clock strikes: the horns at Canada Place at noon, the gun at nine in the evening; also when someone sets the clock to it. */
  private clock() { const h = day.hour, was = this.hour; if (h === was || !this.shots.sec[this.no('gun')] || !this.shots.sec[this.no('oCanada')]) return; this.hour = h; const strikes = (t: number) => h >= t && h < t + .04 && !(was >= t && was < t + .04); if (strikes(12)) this.play('oCanada', ...NOON, -18, 0, { near: 25, first: 20 }); if (strikes(21)) this.play('gun', ...GUN, -22, 0, { near: 25, first: 20 }) }
  /** One's own steps: as long as those of the people around (the picture does not sway, so there is nothing else to match). */
  private steps(dt: number) { if (!walker.on) { this.foot = 0; return } const v = Math.hypot(this.go.x, this.go.z), half = stride(v, .92) / 2; this.own += v * dt; if (v < .3) { this.own = half * .8; return } if (this.own > half) { this.own %= half; this.foot ^= 1; const s = this.foot ? .12 : -.12; this.tread(this.eye.x + this.side.x * s, this.eye.y - 1.6, this.eye.z + this.side.z * s, (v > 2.6 ? 2 : 0) - 9) } }
}
