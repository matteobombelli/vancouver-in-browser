import { busy } from '../../../core/pace'
import { DOORS, type Now } from '../state'
import { KIND, KINDS } from '../vehicles/kinds'
import { chance } from './world'
import { NOW, PATH, type Sim } from './traffic'
import { Roads } from './traffic-net'
/** Who is about: how many vehicles belong on each lane at this hour, where new ones come in, which way each one goes, and who leaves. All of it invented from the lanes' `flow`; bus routes and how many buses an hour are real, their minutes are not. */
const REACH = 1300, MOST = 2400, BUS_PACE = 3 // m from the camera; vehicles; m/s of a bus with its stops: where along its way one stands by now
const SETTLE = 14, NEAR = 420, PUTS = 90 // s that the streets within so many metres have been running before anyone sees them; tries to put somebody down, a step
const SLOWER = 1.15 // they are longer on their way than the lanes' speeds say
const LANES = 2 ** 24
const CORE = { x: 150, z: -3000, r: 1700 } // downtown: more taxis and rented bicycles
const DRIVEN = KINDS.map((k, i) => ({ i, on: k.on, share: k.share })).filter(k => k.share > 0), CYCLES = [['city bike', 34], ['road bike', 14], ['e-bike', 24], ['cargo bike', 4], ['scooter', 9], ['share bike', 6]].map(([n, w]) => [KIND[n], w] as [number, number])
export class Crowd {
  /** vehicles and bicycles that belong on each lane at the busiest hour */ private cars = new Float32Array(0); private bikes = new Float32Array(0); /** lanes in the simulated area, and their list */ on = new Uint8Array(0); private list: number[] = []
  /** lanes by which one comes in, and when the next one is due (in expected vehicles) */ private rim: number[] = []; private due = new Float32Array(0); private busRim: number[] = []; private busTurn = new Float64Array(0); private busDue = new Uint8Array(0)
  /** vehicles that have come onto each lane lately (each counts less and less, over ten minutes), and when that was summed up; NaN = as many as should have */ private into = new Float32Array(0); private intoAt = new Float64Array(0)
  /** lanes that wait for their first vehicles, the farthest first: metres * 2^24 + lane */ private todo = new Float64Array(0); private rest = 0; /** s by which the streets that are made ready are behind the time, -1 = not begun */ private lag = -1; /** the lanes have new numbers */ private fresh = false
  private at = { x: 1e9, z: 1e9, hour: -1, range: 1, sky: 0 }; private seed = 1; private filling = false; /** twice the braking times the metres left before a turn that is chosen late */ private hurry = 0; private traffic = 1; private bike = 1; private busNow = 1; /** bicycles there are, and the most there may be: a tenth of the traffic, or what the cycle lanes carry when the streets are empty */ private pedals = 0; private pedalsMost = 0; private sumBikes = 0; /** and cars that belong in the area */ private sumCars = 0; /** nobody is about yet, or the camera has jumped: the town is being made ready */ empty = true
  constructor(private s: Sim) {}
  private r() { return chance(this.seed = this.seed * 48271 % 2147483647) }
  rebuilt() {
    const R = this.s.roads, L = R.n, on = new Uint8Array(L), due = new Float32Array(L).fill(NaN), into = new Float32Array(L).fill(NaN), at = new Float64Array(L); for (const [a, b, n] of R.kept) { into.set(this.into.subarray(a, a + n), b); at.set(this.intoAt.subarray(a, a + n), b); on.set(this.on.subarray(a, a + n), b); due.set(this.due.subarray(a, a + n), b) } this.on = on; this.due = due; this.into = into; this.intoAt = at
    this.cars = new Float32Array(L); this.bikes = new Float32Array(L)
    for (let l = 0; l < L; l++) { // flow and mean speed give the number on a lane
      const k = R.kind[l], a = R.allow[l], pace = R.speed[l] * (R.end[l] === 1 ? .5 : R.end[l] === 2 || R.end[l] === 4 ? .65 : k === 1 ? .7 : .85)
      if (a & 3 && R.end[l] !== 5) this.cars[l] = R.flow[l] / 3600 / pace * R.len[l]; if ((a & 8 || k === 5) && R.blind[l] > 150) this.bikes[l] = (k === 5 ? 90 : k === 0 && R.flow[l] < 500 ? 7 : k === 0 ? 0 : 1) / 3600 / 4.8 * R.len[l]
    }
    this.busTurn = new Float64Array(R.busRoute.length); this.busDue = new Uint8Array(R.busRoute.length); this.fresh = true; const still = (a: number[]) => a.map(R.moved).filter(l => l >= 0); this.list = still(this.list); this.rim = still(this.rim); this.busRim.length = 0; this.todo = Float64Array.from(this.todo.subarray(0, this.rest), q => { const l = R.moved(q % LANES); return l < 0 ? -1 : q - q % LANES + l }).filter(q => q >= 0); this.rest = this.todo.length;
    this.s.signs = R.routes.map(r => `${r.ref} ${r.to}`.trim())
  }
  step(dt: number) {
    const s = this.s, now = s.w.now, a = this.at, d = Math.hypot(now.eye[0] - a.x, now.eye[2] - a.z); if (a.x < 1e8 && d > 700) { while (s.n) s.remove(s.n - 1); this.on.fill(0); this.rest = 0; this.empty = true; this.lag = -1; a.x = 1e9 }
    if (this.empty) { this.ready(now, dt); return }
    if (this.fresh) { this.fresh = false; a.hour = -1 } else if (d > 40 || Math.abs(now.hour - a.hour) > .1 || now.range !== a.range || Math.abs((now.rain ?? 0) + (now.snow ?? 0) * 3 - a.sky) > .05) this.area(now)
    for (let u = PUTS; u > 0 && this.rest; ) u -= this.fill(); this.find(); this.come(dt); this.tidy(); this.alarm(dt)
  }
  /** Fills the streets round the camera and lets them run for SETTLE seconds, some of it every step. What lies further off gets its traffic afterwards, the nearest first. */
  private ready(now: Now, dt: number) {
    const s = this.s; if (this.lag < 0 || this.fresh) { this.fresh = false; this.area(now); if (this.lag < 0) this.lag = SETTLE; return } this.lag += dt; let u = PUTS * 2; s.time = now.time - this.lag
    while (u > 0 && this.rest && this.todo[this.rest - 1] < NEAR * LANES) u -= this.fill(); if (u <= 0) return
    this.find(); for (; u > 0 && this.lag > 0; u -= 5 + s.n / 13) { this.lag -= .2; s.time = now.time - this.lag; s.clock += .2; s.go(.2) }
    s.time = now.time; if (this.lag <= 0 && !s.growing) { this.empty = false; s.show() }
  }
  /** Which lanes count now, and how many belong there. Lanes that are new get their vehicles at once, as if they had been driving for a while. */
  private area(now: Now) {
    const R = this.s.roads, at = this.at, [x, , z] = now.eye; at.x = x; at.z = z; at.hour = now.hour; at.range = now.range; const rain = Math.min(1, (now.rain ?? 0) * 3), snow = Math.min(1, (now.snow ?? 0) * 2); at.sky = (now.rain ?? 0) + (now.snow ?? 0) * 3; this.traffic = busy('traffic', now.hour) * (1 - .3 * snow); this.bike = busy('bike', now.hour) * (1 - Math.max(.67 * rain, .9 * snow)); this.busNow = busy('bus', now.hour)
    const far = REACH * Math.min(1, Math.sqrt(Math.max(now.range, .2))), bins = new Float32Array(Math.ceil(far / 50) + 1), found: number[] = [], C = Math.ceil(far / 100) + 1
    for (let a = -C; a <= C; a++) for (let b = -C; b <= C; b++) for (let l = R.cellHead[Roads.cell(x + a * 100, z + b * 100)]; l >= 0; l = R.cellNext[l]) { const d = Math.hypot(R.midX[l] - x, R.midZ[l] - z); if (d < far) { found.push(l); bins[Math.floor(d / 50)] += this.want(l) } }
    let reach = 0; for (let i = 0, sum = 0; i < bins.length; i++) { sum += bins[i]; if (sum > MOST * Math.min(1, now.range)) break; reach = (i + 1) * 50 }
    let cars = 0, bikes = 0; for (const l of found) if (Math.hypot(R.midX[l] - x, R.midZ[l] - z) < reach) { cars += this.cars[l] * this.traffic; bikes += this.bikes[l] * this.bike } this.sumBikes = bikes; this.sumCars = cars * SLOWER; this.pedalsMost = Math.min(bikes, Math.max(cars * .11, 30 * this.bike))
    const was = this.on, on = this.on = new Uint8Array(R.n), fresh: number[] = []; this.list.length = 0
    for (const l of found) if (Math.hypot(R.midX[l] - x, R.midZ[l] - z) < reach + (was[l] ? 60 : 0)) { on[l] = 1; this.list.push(l); if (!was[l]) fresh.push(l) }
    const s = this.s; for (let i = s.n - 1; i >= 0; i--) if (!on[s.path[s.live[i] * PATH + NOW]]) s.remove(i)
    this.rim.length = this.busRim.length = 0
    for (const l of this.list) {
      let fed = false, any = false; for (let q = R.pred0[l]; q < R.pred0[l + 1]; q++) { any = true; fed ||= this.feeds(R.pred[q]) }
      if (!fed && (any || R.left[l] < 0 && R.right[l] < 0) && R.kind[l] !== 1) { this.rim.push(l); if (this.due[l] !== this.due[l]) this.due[l] = -Math.log(1 - this.r() * .999) }
      for (let i = R.bus0[l]; i < R.bus0[l + 1]; i++) if (R.busFrom[i] < 0 || !on[this.laneOf(R.busFrom[i])]) { let j = i, m = l; while (R.kind[m] === 1 && j >= 0) { m = R.busNext[j]; j = R.busRow(m, R.busRoute[i]) } if (j >= 0 && on[m]) { this.busRim.push(j); this.busTurn[j] = this.passed(j) } } // never in a junction
    }
    const more: number[] = []; for (let i = 0; i < this.rest; i++) { const l = this.todo[i] % LANES; if (on[l]) more.push(l) } const [gx, , gz] = now.gaze
    for (const l of fresh) more.push(l); this.todo = Float64Array.from(more, l => { const dx = R.midX[l] - x, dz = R.midZ[l] - z, d = Math.hypot(dx, dz); return Math.floor(d < NEAR || dx * gx + dz * gz > .5 * d * Math.hypot(gx, gz) ? d : d + NEAR) * LANES + l }).sort().reverse(); this.rest = more.length
  }
  /** Can someone who is in the area come from lane l? A way through a junction leads on only what comes into it. */
  private feeds(l: number, deep = 0): boolean { const R = this.s.roads; if (!this.on[l]) return false; if (R.kind[l] !== 1 || deep > 4) return true; for (let q = R.pred0[l]; q < R.pred0[l + 1]; q++) if (this.feeds(R.pred[q], deep + 1)) return true; return false }
  private want(l: number) { return this.cars[l] * this.traffic + this.bikes[l] * this.bike }
  /** Is this place out of sight of the camera, so that something may appear or go? */
  hidden(x: number, z: number) { const { eye, gaze } = this.s.w.now, dx = x - eye[0], dz = z - eye[2], d = Math.hypot(dx, dz); return d > 262 || d > 25 && dx * gaze[0] + dz * gaze[2] < .3 * d * Math.hypot(gaze[0], gaze[2]) }
  // ---------------------------------------------------------------- coming in
  private pick(l: number) {
    const R = this.s.roads, h = this.at.hour, core = Math.hypot(R.midX[l] - CORE.x, R.midZ[l] - CORE.z) < CORE.r, back = R.kind[l] === 3, big = R.kind[l] === 2 || R.flow[l] >= 500
    const w = (k: typeof DRIVEN[number]) => { if (!(k.on & R.allow[l])) return 0; const i = k.i; let f = k.share; if (k.on === 2) f *= h > 6 && h < 18 ? 1.3 : .35; if (i === KIND.taxi) f *= core ? 2.2 : .4; if (i === KIND.garbage) f = h > 6 && h < 12 && (back || !big) ? 2 : 0; if (i === KIND.tractor) f *= big && !core ? 1.5 : 0; if (i === KIND.delivery && back) f *= 6; return f }
    let sum = 0; for (const k of DRIVEN) sum += w(k); if (!sum) return -1; let x = this.r() * sum; for (const k of DRIVEN) if ((x -= w(k)) < 0) return k.i; return DRIVEN[0].i
  }
  private pickBike() { const core = Math.hypot(this.at.x - CORE.x, this.at.z - CORE.z) < CORE.r + 1500; let x = this.r() * 97; for (const [k, w] of CYCLES) if ((x -= k === KIND['share bike'] && core ? w * 3 : w) < 0) return k; return CYCLES[0][0] }
  /** A new one with its front at s, if it fits between those who are there. v < 0: as fast as is right there. */
  private put(kind: number, l: number, s: number, v = -1, route = -1) {
    const S = this.s, R = S.roads; if (kind < 0 || S.n >= MOST + 200 || R.against[l] >= 0 || R.len[l] < 1) return -1; const K = KINDS[kind], T = K.tail ? KINDS[K.tail] : undefined, L = K.L + (T ? 9 : 0); if (s > R.len[l] || R.kind[l] !== 5 && K.on !== 8 && R.width[l] < K.W - .1) return -1
    let ahead = R.len[l] - s, speed = R.speed[l] * .95; if (!R.end[l]) { const n = R.next0[l] < R.next0[l + 1] ? R.next[R.next0[l]] : -1; ahead += n >= 0 && R.end[n] ? Math.min(R.len[n], 40) : 40 }
    for (let i = 0; i < S.n; i++) { const o = S.live[i]; const q = o * PATH + NOW; if (S.path[q] !== l) { if (s < L + 3 && S.path[q - 1] === l) return -1; if (!this.filling) for (let k = 1, d = R.len[S.path[q]] - S.s[o]; k < 4 && S.path[q + k] >= 0; d += R.len[S.path[q + k++]]) if (S.path[q + k] === l) { if (d + s - L < 5 + 3 * S.v[o]) return -1; break } continue } const g = S.s[o] - s; if (g > 0) { const free = g - S.len[o]; if (free < 2.5) return -1; if (free < ahead) { ahead = free + S.v[o] * 1.5; speed = Math.min(speed, S.v[o] + 3) } } else if (-g < L + 2 + S.v[o] * (this.filling ? .5 : 1.5)) return -1 }
    R.at(l, s); if (!this.empty && !this.hidden(R.px, R.pz) || !this.clear(l, s, L)) return -1; for (let c = R.rail0[l]; c < R.rail0[l + 1]; c++) if (R.railAt[c] > s - L - 4 && R.railAt[c] < s + 4) return -1
    speed = Math.min(speed, Math.sqrt(2 * 1.2 * Math.max(ahead - 3, 0))); R.at(l, s); const f = R.first[l + 1] - 1; for (let i = R.first[l]; i <= f; i++) if (R.s[i] >= s) { speed = Math.min(speed, Math.sqrt(R.v2[i] * .8)); break }
    if (!this.filling && (!R.end[l] || R.end[l] === 3 || R.end[l] === 7)) speed = Math.min(speed, (R.len[l] - s) / 4) // others at the junction must see it coming
    if (route >= 0) for (let q = R.stop0[l]; q < R.stop0[l + 1]; q++) if (R.stopAt[q] > s - 3) { speed = Math.min(speed, Math.sqrt(2 * Math.max(R.stopAt[q] - s, 0))); break }
    if (K.on === 8) speed = Math.min(speed, 4.5); const i = S.add(kind, l, s, v < 0 ? speed : v, Math.floor(this.r() * 1e6), route); if (i >= 0) this.plan(i); return i
  }
  /** Nobody close by on other lanes: near its ends a lane lies close to others. */
  private clear(l: number, s: number, L: number) {
    const S = this.s, R = S.roads; if (this.filling && this.empty) { if (R.kind[l] === 1) return false; if (s < L + 1 && R.len[l] > L + 4) return false; return true }
    R.at(l, s - L / 2); const x = R.px, z = R.pz; for (let i = 0; i < S.n; i++) { const o = S.live[i], dx = S.fx[o] - x, dz = S.fz[o] - z; if (dx * dx + dz * dz < (L / 2 + 5) ** 2 && S.path[o * PATH + NOW] !== l && Math.abs(dx * R.dx + dz * R.dz) < L / 2 + 5 && Math.abs(dx * R.dz - dz * R.dx) < 2.4) return false } return true
  }
  /** Vehicles for a lane that has just come into the area: queues where the light is red, others spread out. */
  private fill() {
    const S = this.s, R = S.roads, l = this.todo[--this.rest] % LANES, len = R.len[l]; if (!this.on[l] || !this.empty && !this.hidden(R.midX[l], R.midZ[l])) return .05; this.filling = true; const n0 = S.n; this.buses(l); if (R.kind[l] !== 1 && len >= 8) this.spread(l, len); this.filling = false; return .1 + 1.5 * (S.n - n0)
  }
  private spread(l: number, len: number) {
    const S = this.s, R = S.roads
    const end = R.end[l]; let n = this.cars[l] * this.traffic - (this.empty ? 0 : S.many[l]), k = Math.floor(n + this.r()), s = len - 1; for (let c = R.over0[l]; c < R.over0[l + 1]; c++) if (R.overAt[c] > len - 9) { s = Math.min(s, R.overAt[c] - 3.1); break } if (s < 6) return // nobody begins on a crossing
    if (end === 1) { // a queue as long as the red has lasted
      const rate = R.flow[l] * this.traffic / 3600, axes = Math.max(R.sig[l * 3 + 2], 1), slot = 60 / axes, t = (((S.time + R.sig[l * 3] - R.sig[l * 3 + 1] * slot) % 60) + 60) % 60, q = Math.min(Math.floor(rate * (t > slot - 4 ? t - slot + 4 : Math.max(0, 60 - slot - t * 3)) + this.r()), Math.floor(len * .8 / 7.5)); for (let i = 0; i < q; i++) { const v = this.put(this.pick(l), l, s, 0); if (v < 0) break; s -= S.len[v] + 2.4 } k -= q }
    for (let tries = k * 3; k > 0 && tries > 0; tries--) if (this.put(this.pick(l), l, 1 + this.r() * Math.max(s - 6, 0)) >= 0) k--
    n = this.bikes[l] * this.bike * Math.min(1, this.pedalsMost / Math.max(this.sumBikes, .1)); for (k = Math.floor(n + this.r()); k > 0; k--) this.put(this.pickBike(), l, 2 + this.r() * (len - 4))
  }
  private come(dt: number) {
    const S = this.s, R = S.roads; for (const l of this.rim) {
      if (S.n >= MOST) break; const rate = R.flow[l] * this.traffic / 3600 * (R.allow[l] & 3 ? 1 : 0), bikes = this.bikes[l] / Math.max(R.len[l], 1) * 4.8 * this.bike; if ((this.due[l] -= (rate + bikes) * dt) > 0) continue
      if (!this.hidden(R.midX[l], R.midZ[l])) continue; const bike = this.r() * (rate + bikes) < bikes; if (bike && this.pedals >= this.pedalsMost) { this.due[l] = 1; continue } if (this.put(bike ? this.pickBike() : this.pick(l), l, Math.min(bike ? 2 : 8, R.len[l] * .7)) >= 0) this.due[l] = Math.min(4, -Math.log(1 - this.r() * .999)); else this.due[l] = .3 * this.r()
    }
    for (const i of this.busRim) { const l = this.laneOf(i), t = this.passed(i); if (t !== this.busTurn[i]) { this.busTurn[i] = t; if (this.here(i, t)) this.busDue[i] = 1 } if (this.busDue[i] && this.hidden(R.midX[l], R.midZ[l]) && this.put(this.busKind(R.busRoute[i]), l, Math.min(13, R.len[l] * .8), -1, R.busRoute[i]) >= 0) this.busDue[i] = 0 }
  }
  /** s until the next one with blue lights */ private quiet = 90
  /** Now and then police, an ambulance or a fire engine on call comes through: every five minutes or so downtown, rarer elsewhere. */
  private alarm(dt: number) {
    const S = this.s, R = S.roads; if (S.call >= 0 || (this.quiet -= dt) > 0 || !this.rim.length) return; this.quiet = 2; const l = this.rim[Math.floor(this.r() * this.rim.length)]; if (R.flow[l] < 250 || R.kind[l] === 3 || !this.hidden(R.midX[l], R.midZ[l])) return
    const x = this.r(), i = this.put(KIND[x < .45 ? 'ambulance' : x < .8 ? 'police' : 'fire engine'], l, Math.min(11, R.len[l] * .7)); if (i < 0) return
    S.call = i; S.keen[i] = 1.4; S.room[i] = 7 /* to swing out */; S.quick[i] *= 1.3; S.bits[i] |= DOORS; this.quiet = (Math.hypot(this.at.x - CORE.x, this.at.z - CORE.z) < CORE.r + 800 ? 200 : 700) * (.4 - Math.log(1 - this.r() * .98)) / (.4 + .6 * this.traffic)
  }
  private laneOf(i: number) { const b = this.s.roads.bus0; let a = 0, z = b.length - 1; while (a < z) { const m = a + z >> 1; if (b[m + 1] > i) z = m; else a = m + 1 } return a }
  /** Seconds between two buses of the line of bus row i at this hour, 0 = none runs: the timetable, and the only place that says how often they come. */
  private every(i: number) {
    const R = this.s.roads, { hour, every, ref } = R.notes[R.busNote[i]], h = this.at.hour; if (hour) { const n = hour[Math.floor(h) % 24]; return n ? 3600 / n : 0 }
    return !every || ref[0] === 'N' !== (h >= 1.5 && h < 5) ? 0 : every * 60 / Math.max(this.busNow, .2)
  }
  /** By how much of the interval bus k of a line is late, or early: up to a tenth, so that intervals differ by a fifth. */
  private late(r: number, k: number) { return .2 * (chance(r * 977 + k * 7919) - .5) }
  /** Does bus k of a line come by row i, where its ways have parted? */
  private here(i: number, k: number) { const p = this.s.roads.busPart[i]; return p > .99 || chance(this.s.roads.busRoute[i] * 31 + k * 613) < p }
  /** How many of its line have passed the beginning of bus row i by now. */
  private passed(i: number) { const R = this.s.roads, r = R.busRoute[i], T = this.every(i); if (!T) return 0; const x = (this.s.clock - R.busWay[i] / BUS_PACE) / T + chance(r * 977), k = Math.floor(x + .1); return x - k >= this.late(r, k) ? k : k - 1 }
  /** Buses that are on lane l by now. Where one does not fit (junctions, queues) it goes to `lost`, and then a little further along its way. */
  private buses(l: number) {
    const R = this.s.roads, S = this.s; for (let i = R.bus0[l]; i < R.bus0[l + 1]; i++) { const r = R.busRoute[i], T = this.every(i); if (!T) continue; const x = (S.clock - R.busWay[i] / BUS_PACE) / T + chance(r * 977)
      for (let k = Math.floor(x) + 1; ; k--) { const at = (x - k - this.late(r, k)) * T * BUS_PACE; if (at >= R.len[l]) break; if (at >= 0 && this.here(i, k) && (R.kind[l] === 1 || this.put(this.busKind(r), l, Math.max(at, 1), -1, r) < 0)) this.lost.push(i) } }
  }
  private lost: number[] = []
  private find() {
    const R = this.s.roads; for (let i of this.lost) { const r = R.busRoute[i]; for (let n = 0, done = false; i >= 0 && n < 9 && !done; n++) { const l = this.laneOf(i); if (R.kind[l] !== 1 && this.on[l] && (this.empty || this.hidden(R.midX[l], R.midZ[l]))) for (let s = Math.min(20, R.len[l] * .9); s < R.len[l] && !done; s += 9) done = this.put(this.busKind(r), l, s, -1, r) >= 0; i = R.busRow(R.busNext[i], r) } } this.lost.length = 0
  }
  private busKind(r: number) { const q = this.s.roads.routes[r]; return KIND[q.long ? q.trolley ? 'long trolley' : 'long bus' : q.trolley ? 'trolley' : 'bus'] }
  /** A little of the housekeeping every step: lanes out of sight get or lose one; who stands at the end of a road out of sight has parked; vans make their stops. */
  private tidy() {
    const S = this.s, R = S.roads, list = this.list; if (!list.length) return; this.pedals = 0; for (let i = 0; i < S.n; i++) this.pedals += S.thin[S.live[i]]; const cars = S.n - this.pedals, few = cars < this.sumCars * .97
    for (let k = 0; k < 40; k++) { const l = list[Math.floor(this.r() * list.length)]; if (R.kind[l] === 1 || R.len[l] < 25 || !this.hidden(R.midX[l], R.midZ[l])) continue; const n = S.many[l]
      if ((few || R.flow[l] >= 250 && S.n < MOST) && this.cars[l] * this.traffic > n + this.r() && this.lately(l) < R.flow[l] * this.traffic / 6) { if (this.put(this.pick(l), l, 8 + this.r() * (R.len[l] - 16)) >= 0) this.enters(l) } else if (this.pedals < this.pedalsMost && this.bikes[l] * this.bike > n + this.r()) this.put(this.pickBike(), l, 3 + this.r() * (R.len[l] - 6)) }
    for (let k = 0; k < 12 && S.n; k++) { const i = Math.floor(this.r() * S.n), v = S.live[i], l = S.path[v * PATH + NOW], K = S.kind[v]
      if (this.hidden(S.fx[v], S.fz[v])) { if (v === S.call && S.still[v] < 60) continue; const parked = S.path[v * PATH + NOW + 1] < 0 && S.still[v] > 1 && S.route[v] < 0 && R.len[l] - S.s[v] < 30, stuck = S.still[v] > 100 && S.stay[v] < S.clock, many = S.thin[v] ? this.pedals > this.pedalsMost * 1.08 && (R.kind[l] !== 5 || this.r() < .3) : S.route[v] < 0 && (S.many[l] > 2 + 2.2 * this.want(l) || cars > this.sumCars * 1.06 && S.many[l] > this.want(l) + this.r() || R.kind[l] !== 1 && R.flow[l] < 250 && this.lately(l) > R.flow[l] * this.traffic / 6 * 1.1 + .5) && this.r() < .4 /* has found a place to park */; if (parked || stuck || many || S.thin[v] && S.still[v] > 25 && R.end[l] === 5 || S.route[v] < 0 && S.n > MOST * 1.05 && this.r() < .3) { S.remove(i); continue } }
      if ((K === KIND.delivery || K === KIND.garbage) && R.kind[l] === 3 && S.errand[v] < 0 && S.stay[v] < S.clock - 12 && R.len[l] - S.s[v] > 40 && R.against[l] < 0 && this.r() < .5) S.errand[v] = S.s[v] + 15 + S.v[v] * S.v[v] / 2.5 }
  }
  /** Its way has come to an end: live[i] is out of the area, or at the end of what is loaded. */
  left(i: number) { this.s.remove(i) }
  // ---------------------------------------------------------------- the way
  /** Forgets the way ahead and looks for another from the lane it is on. `over`: it is at the very end, so a bus whose line does not go on from here has lost it. */
  reroute(v: number, over = false) { const p = v * PATH + NOW, S = this.s; this.hurry = 5 * Math.max(S.roads.len[S.path[p]] - S.s[v], .1); S.path.fill(-1, p + 1, p + PATH - NOW); if (S.route[v] >= 0 && S.roads.kind[S.path[p]] !== 1 && (over || S.roads.busRow(S.path[p], S.route[v]) < 0)) this.idle(v); this.plan(v, false); this.hurry = 0 }
  /** Stands at the end of its lane and can't get into the narrow street behind the junction, because who comes out of it wants to go where this one stands: takes another way out of the junction. */
  detour(v: number) {
    const S = this.s, R = S.roads, p = v * PATH + NOW, l = S.path[p], was = S.path[p + 1]; if (S.route[v] >= 0 || v === S.call || R.kind[l] === 1 || was < 0) return false; let best = .02, to = -1
    for (let q = R.next0[l]; q < R.next0[l + 1]; q++) if (R.next[q] >= 0 && R.next[q] !== was) { const w = this.weigh(v, q); if (w > best) { best = w; to = R.next[q] } }
    if (to < 0) return false; S.path.fill(-1, p + 1, p + PATH - NOW); S.path[p + 1] = to; this.plan(v, false); return true
  }
  /** "Not in service" from now on. */
  private idle(v: number) { const S = this.s; S.route[v] = -1; S.look[v * 4 + 2] = 0; S.news = true }
  /** Decides on the lanes to come, some 150 m ahead. */
  plan(v: number, over = true) {
    const S = this.s, R = S.roads, path = S.path, p = v * PATH + NOW; let k = 0, d = -S.s[v]; while (k < PATH - NOW - 1 && path[p + k + 1] >= 0) d += R.len[path[p + k++]]
    for (; k < PATH - NOW - 1; k++) { const l = path[p + k]; d += R.len[l]; if (d > 170 && R.against[l] < 0) return; const n = this.next(v, l, over && R.kind[l] !== 1 && (k ? R.len[l] : R.len[l] - S.s[v]) > (S.route[v] > 0 ? k ? 24 : 13 : 45)); if (n < 0) return; path[p + k + 1] = n }
  }
  /** A car or truck has come onto lane l. */
  enters(l: number) { this.into[l] = this.lately(l) + 1; this.intoAt[l] = this.s.clock }
  private lately(l: number) { const n = this.into[l]; return n === n ? n * Math.exp((this.intoAt[l] - this.s.clock) / 600) : this.s.roads.flow[l] * this.traffic / 6 }
  private weigh(v: number, q: number) {
    const S = this.s, R = S.roads, n = R.next[q]; if (n < 0) return 0; if (this.hurry && R.v2[R.first[n]] + this.hurry < S.v[v] * S.v[v]) return .00001 // too fast by now for that turn
    const K = KINDS[S.kind[v]]; let x = n; for (let i = 0; i < 3 && R.kind[x] === 1; i++) { let y = -1; for (let j = R.next0[x]; j < R.next0[x + 1]; j++) if (R.next[j] >= 0) y = R.next[j]; if (y < 0) break; x = y }
    if (!(R.allow[x] & K.on) || !(R.allow[n] & K.on)) return .0001; let w = R.share[q] + 1
    if (R.end[x] === 5 && R.kind[x] === 1) return .0001 // leads nowhere
    if (K.on === 8 && R.blind[n] < 150) return .001
    if (K.on === 8) return R.kind[x] === 5 || R.kind[n] === 5 ? 900 : w * (R.flow[x] >= 500 ? .03 : R.flow[x] > 300 ? .3 : 1)
    if (R.turn[n] && K.L > 8) w *= K.tail ? .15 : .5; if (K.L > 8 && R.against[x] >= 0) w *= K.L > 10 ? .02 : .2; if (R.turn[n] === 3) w *= K.L > 5.5 ? 0 : .3; if (R.end[x] === 5) w *= this.hidden(R.midX[x], R.midZ[x]) ? .7 : .004 /* it would stand at the end for all to see */
    if (v === S.call) { const e = R.first[x + 1] - 1, { x: a, z: b } = this.at; w *= (Math.hypot(R.x[e] - a, R.z[e] - b) < Math.hypot(S.fx[v] - a, S.fz[v] - b) ? 5 : 1) * (R.flow[x] > 250 ? 3 : 1) }
    return w * Math.max(.03, Math.min(4, (R.flow[x] * this.traffic / 6 + .3) / (this.lately(x) + .3))) * Math.max(.25, Math.min(1.5, (this.cars[x] * this.traffic + 1.5) / (S.many[x] + 1))) // so that every street gets the traffic that belongs there
  }
  /** Does lane n, or the one that a way n through a junction leads to, lie beside line r or on it? */
  private along(n: number, r: number) { const R = this.s.roads; for (let k = 0; k < 4 && R.kind[n] === 1; k++) { if (R.busRow(n, r) >= 0) return true; let m = -1; for (let q = R.next0[n]; q < R.next0[n + 1]; q++) if (R.next[q] >= 0) m = R.next[q]; if (m < 0) return false; n = m } for (const side of [R.left, R.right]) for (let l = n, k = 0; l >= 0 && k < 3; l = side[l], k++) if (R.busRow(l, r) >= 0) return true; return false }
  /** Where the lane behind the junction is so short that the line can't change to the one beside there: the way from here that leads straight to that one, if there is one. */
  private early(l: number, n: number, r: number) {
    const R = this.s.roads, lands = (n: number) => { for (let k = 0; k < 6 && n >= 0 && R.kind[n] === 1; k++) { let m = -1; for (let q = R.next0[n]; q < R.next0[n + 1]; q++) if (R.next[q] >= 0) m = R.next[q]; n = m } return n }
    const m = lands(n); if (R.kind[n] !== 1 || m < 0 || R.len[m] > 75) return n; let t = m; for (let k = 0; k < 3; k++) { const i = R.busRow(t, r), x = i < 0 ? -1 : R.busNext[i]; if (x < 0 || x !== R.left[t] && x !== R.right[t]) break; t = x } if (t === m) return n
    for (const c of [l, R.left[l], R.right[l]]) if (c >= 0) for (let q = R.next0[c]; q < R.next0[c + 1]; q++) if (R.next[q] >= 0 && lands(R.next[q]) === t) return R.next[q]
    return n
  }
  /** The lane after l; `over`: it may also be one that is reached from the lane beside. */
  private next(v: number, l: number, over: boolean) {
    const S = this.s, R = S.roads, r = S.route[v]
    if (r >= 0) {
      let i = R.busRow(l, r), c = l, bar = -1; if (i >= 0 && over) for (let j = i + 1; j < R.bus0[l + 1]; j++) if (R.busRoute[j] === r && this.r() < .35) i = j // its ways part here
      for (let k = 0; k < 4 && i >= 0; k++) { const n = R.busNext[i]; if (n < 0 || n !== R.left[c] && n !== R.right[c]) { if (n < 0 && l === S.path[v * PATH + NOW] && !S.stopOn(v, l, S.s[v], 999)) { this.idle(v); return this.draw(v, l) } /* the end of the line */ if (n < 0 || over || c === l) return n < 0 ? n : this.early(l, n, r); bar = n; break } c = n; i = R.busRow(n, r) } // where the line goes on in the lane beside: what comes after that; it changes lanes in time
      for (let q = R.next0[l]; q < R.next0[l + 1]; q++) if (R.next[q] >= 0 && this.along(R.next[q], r)) return R.next[q] // it is in the lane beside its line, at a stop: straight on there
      if (R.kind[l] === 1) { for (let q = R.next0[l]; q < R.next0[l + 1]; q++) if (R.next[q] >= 0) return R.next[q]; return -1 }
      if (bar >= 0) return bar // too late to move over: from the bar straight on by the way of the lane beside (Sim.slip)
      for (const b of [R.left[l], R.right[l]]) if (b >= 0 && over && (i = R.busRow(b, r)) >= 0) return R.busNext[i]; this.idle(v)
    }
    if (over && KINDS[S.kind[v]].on !== 8) for (const b of [R.left[l], R.right[l]]) if (b >= 0 && R.allow[b] & KINDS[S.kind[v]].on) { // a turning pocket takes its share; else now and then someone turns from the lane beside
      const pocket = R.pred0[b + 1] === R.pred0[b], w = pocket ? Math.min(.8, R.flow[b] / Math.max(R.flow[l], 1)) : .07; if (this.r() < w && S.many[b] * 7 < R.len[b]) { const n = this.draw(v, b); if (n >= 0 && (pocket || R.kind[n] === 1 && R.turn[n])) return n } }
    return this.draw(v, l)
  }
  private draw(v: number, l: number) { const R = this.s.roads; let sum = 0; for (let q = R.next0[l]; q < R.next0[l + 1]; q++) sum += this.weigh(v, q); if (!sum) return -1; let x = this.r() * sum; for (let q = R.next0[l]; q < R.next0[l + 1]; q++) if ((x -= this.weigh(v, q)) < 0) return R.next[q]; return -1 }
}
