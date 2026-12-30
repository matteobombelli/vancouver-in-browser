import { CYCLE, signal } from '../../../core/pace'
import { BITS, BORN, BRAKE, DOORS, FRESH, LEFT, LOOK, MORE, MOVE, PARKED, PITCH, RIGHT, SEED, SLOTS, SPEED, WAY, WHAT, WRAP, X, Y, YAW, Z } from '../state'
import { KIND, KINDS } from '../vehicles/kinds'
import { CAR, FOLK, Slots, chance, parts, type Part, type World } from './world'
import { Roads } from './traffic-net'
import { Crowd } from './traffic-crowd'
/** Vehicles and bicycles. Each one follows the lanes of its `path`; ten times a second it works out how fast it may go from what lies ahead: who drives in front, bends, signals, signs, others' right of way, people, stops (decide), then all move at once (move).
 *  The lanes: traffic-net.ts. Who is about, where they come from and where they go: traffic-crowd.ts. */
const NEXT = 5 // ways through junctions that a vehicle announces itself for
export const PATH = 16, NOW = 4 // lanes a vehicle knows: 4 it has left, the one its front is on, 11 to come; -1 = not known
const FAR = 1e6, B = 1.7 // m/s2 of ordinary braking
const WORK = 5 // ms a step for putting a new net together
/** how quickly an axle finds back to the road, per metre */ const SOFT = .55
/** Why someone will stop: 0 not at all */ const LIGHT = 1, SIGN = 2, YIELD = 3, BOX = 4, PEOPLE = 5, NARROW = 6, HALT = 7
export class Sim {
  roads = new Roads(); slots = new Slots(SLOTS); live = new Int32Array(SLOTS); n = 0; clock = 0; /** the signals' time */ time = 0; look = new Float32Array(SLOTS * LOOK); news = true; signs?: string[]
  // one of each per vehicle
  path = new Int32Array(SLOTS * PATH).fill(-1); kind = new Int16Array(SLOTS); /** second part, or -1 */ tail = new Int32Array(SLOTS).fill(-1); route = new Int32Array(SLOTS).fill(-1)
  /** metres of its front along its lane */ s = new Float32Array(SLOTS); v = new Float32Array(SLOTS); a = new Float32Array(SLOTS); /** metres in all, second part included */ len = new Float32Array(SLOTS); wide = new Float32Array(SLOTS); /** on two wheels, pedalling */ thin = new Uint8Array(SLOTS); base = new Float32Array(SLOTS)
  /** character: speed against the limit, seconds kept to the one in front, m/s2, metres kept when standing, s until it reacts to green */ keen = new Float32Array(SLOTS); gap = new Float32Array(SLOTS); quick = new Float32Array(SLOTS); room = new Float32Array(SLOTS); slow = new Float32Array(SLOTS)
  /** metres right of the lane's middle */ side = new Float32Array(SLOTS); /** the part of it that a change of lane still has to undo: at first, metres done, metres in all; the lane it left, and how far ahead of that lane's count it is */ cut = new Float32Array(SLOTS); cutAt = new Float32Array(SLOTS); cutLen = new Float32Array(SLOTS); /** and in height */ cutY = new Float32Array(SLOTS); private rise = new Float32Array(SLOTS); old = new Int32Array(SLOTS).fill(-1); oldBy = new Float32Array(SLOTS); changed = new Float32Array(SLOTS)
  /** the part of it that is on purpose: now, change a metre, wanted */ lean = new Float32Array(SLOTS); leanV = new Float32Array(SLOTS); leanTo = new Float32Array(SLOTS)
  /** where it will stop: metres ahead, and why */ halt = new Float32Array(SLOTS).fill(FAR); why = new Uint8Array(SLOTS); /** for whom it waits, or -1 */ by = new Int32Array(SLOTS).fill(-1); /** until when it goes first because all wait for each other in a ring */ bold = new Float64Array(SLOTS); /** until when it squeezes past in a narrow street, because the two would stand there for good */ squeeze = new Float64Array(SLOTS); /** the lane at whose end it has made its full stop, and when */ stopped = new Int32Array(SLOTS).fill(-1); since = new Float64Array(SLOTS)
  /** the next NEXT ways through junctions and the next narrow piece: lane, metres to it */ jn = new Int32Array(SLOTS * NEXT).fill(-1); jd = new Float32Array(SLOTS * NEXT); nn = new Int32Array(SLOTS).fill(-1); nd = new Float32Array(SLOTS)
  /** who is in front, and how far */ lead = new Int32Array(SLOTS).fill(-1); leadGap = new Float32Array(SLOTS); /** s it has been standing */ still = new Float32Array(SLOTS)
  /** buses and vans: where along its lane a van will stop (-1 = nowhere), until when it stands, the stop it did last, when it wants to pull out */ errand = new Float32Array(SLOTS).fill(-1); stay = new Float64Array(SLOTS); done = new Int32Array(SLOTS).fill(-1); out = new Float64Array(SLOTS)
  /** a long one that stands at the kerb: how far right its rear end is by now */ private hang = new Float32Array(SLOTS).fill(9)
  bits = new Uint8Array(SLOTS); way = new Float32Array(SLOTS); seg = new Int32Array(SLOTS)
  // where the axles are (second parts: the joint and their axle)
  fx = new Float64Array(SLOTS); fz = new Float64Array(SLOTS); fy = new Float32Array(SLOTS); rx = new Float64Array(SLOTS); rz = new Float64Array(SLOTS); ry = new Float32Array(SLOTS)
  // who is on which lane, rearmost first: entries from[lane] to from[lane] + many[lane]
  many = new Uint16Array(0); from = new Int32Array(0); private used = new Int32Array(SLOTS * 4); private uses = 0
  who = new Int32Array(SLOTS * 4); front = new Float32Array(SLOTS * 4); rear = new Float32Array(SLOTS * 4); off = new Float32Array(SLOTS * 4); entries = 0; private q = [new Int32Array(SLOTS * 4), new Int32Array(SLOTS * 4), new Float32Array(SLOTS * 4), new Float32Array(SLOTS * 4), new Float32Array(SLOTS * 4)] as const
  // who is coming to which junction lane or narrow lane
  private coming = new Int32Array(0); private comingN = new Int32Array(SLOTS * NEXT); private narrow = new Int32Array(0); private narrowN = new Int32Array(SLOTS); private heads = new Int32Array(SLOTS * 6); private nHeads = 0
  /** metres of vehicles on their way through a junction into this lane */ private bound = new Float32Array(0); private bounds = new Int32Array(SLOTS); private nBounds = 0
  // signals, once a step and lane: 0 green, 1 amber, 2 red; s until it changes; s since green began
  private lit = new Uint8Array(0); private litAt = new Int32Array(0); private litLeft = new Float32Array(0); private litSince = new Float32Array(0); tick = 0
  /** where people are on each crossing (World.on), and where they were in the last second or so: two lots, and when the later one began */ private folk = new Int32Array(0); private trod = new Int32Array(0); private folkAt = new Float64Array(0); /** the sidewalk (its key) before which it has stopped on its way out of a lane */ private peeked = new Float64Array(SLOTS).fill(-1); private peekedAt = new Float64Array(SLOTS); private folks: number[] = []; /** the user on foot: metres along a lane, 0 = not there */ private foot = new Float32Array(0); private feet: number[] = []; private footWas = [0, 0]
  /** s until someone reaches a crossing */ private eta = new Float32Array(0); private etas = new Int32Array(4096); private nEtas = 0; /** until when people let a vehicle over that has waited long for them */ private let = new Float64Array(0); private lets: number[] = []
  /** the weather: speed against a dry day, distance kept, grip */ private brisk = 1; private apart = 1; private grip = 1
  /** level crossings that are closed */ private shut = new Uint8Array(0); /** the one with blue lights on, or -1 */ call = -1; /** how fast it may pass a red light */ private capped = FAR
  crowd: Crowd
  constructor(public w: World) { for (let i = 0; i < SLOTS; i++) this.look[i * LOOK + WHAT] = -1; this.crowd = new Crowd(this) }
  /** a new net in the making, beside the one that is driven on; undefined net = only the crossings are new */ private making?: { net?: Roads; work: Generator<number, void> }; private made = -1; /** ms that its next piece takes */ private owed = 0
  /** Tiles came or went. The new net is put together over the next steps, WORK pieces each. False = one is still in the making. */
  begin() { if (this.making) return false; const v = this.w.roads.version; if (v === this.made) this.making = { work: this.roads.people(this.w) }; else { this.made = v; const net = new Roads(this.roads); this.making = { net, work: net.build(this.w) } } return true }
  private advance() { const m = this.making; if (!m) return; const all = this.crowd.empty ? WORK * 2 : WORK; for (let k = all; k > 0 && (k === all || this.owed <= k);) { k -= this.owed; const { done, value } = m.work.next(); if (!done) this.owed = value; else { this.owed = 0; this.making = undefined; if (m.net) this.renew(m.net); else this.crossed(); return } } }
  /** More land is about to be there. */ get growing() { return !!this.making }
  /** The people's crossings are new. */
  private crossed() {
    const n = this.roads.crossKey.length; this.folk = new Int32Array(n); this.trod = new Int32Array(n * 2); this.folkAt = new Float64Array(n).fill(-99); this.folks.length = 0; this.eta = new Float32Array(n).fill(FAR); this.nEtas = 0; this.let = new Float64Array(n); this.lets.length = 0
  }
  /** The new net takes the place of the old one: all lane numbers are new. */
  private renew(net: Roads) {
    const was = this.roads, R = this.roads = net; R.inherit(was); this.many = new Uint16Array(R.n); this.from = new Int32Array(R.n); this.coming = new Int32Array(R.n).fill(-1); this.narrow = new Int32Array(R.n).fill(-1); this.bound = new Float32Array(R.n); this.lit = new Uint8Array(R.n); this.litAt = new Int32Array(R.n).fill(-1); this.litLeft = new Float32Array(R.n); this.litSince = new Float32Array(R.n); this.foot = new Float32Array(R.n).fill(-1); this.beg = new Int32Array(R.n); this.begAt = new Float32Array(R.n); this.begTill = new Float32Array(R.n); this.mate = new Int32Array(R.n).fill(-1); this.mates = 0; this.uses = this.nHeads = this.nBounds = 0; this.feet.length = 0; this.crossed()
    for (let i = this.n - 1; i >= 0; i--) { const v = this.live[i], p = v * PATH, d = this.done[v] < 0 ? -1 : was.stopKey[this.done[v]]; for (let k = 0; k < PATH; k++) this.path[p + k] = R.moved(this.path[p + k]); this.old[v] = R.moved(this.old[v]); this.eager[v] = -1; this.rolls[v] = R.moved(this.rolls[v]); this.slipTo[v] = R.moved(this.slipTo[v]); this.stopped[v] = R.moved(this.stopped[v]); this.jn.fill(-1, v * NEXT, v * NEXT + NEXT); this.nn[v] = R.moved(this.nn[v]); this.seg[v] = -1; this.done[v] = d < 0 ? -1 : R.stopKey.indexOf(d)
      if (this.path[p + NOW] < 0) this.remove(i); else for (let k = NOW + 1, cut = false; k < PATH; k++) if (cut ||= this.path[p + k] < 0) this.path[p + k] = -1 }
    this.crowd.rebuilt()
  }
  /** The town is ready: everyone in it can be seen from now on. */
  show() { for (let i = 0; i < this.n; i++) { const v = this.live[i], t = this.tail[v]; this.look[v * LOOK + WHAT] = this.kind[v]; if (t >= 0) this.look[t * LOOK + WHAT] = this.kind[t] } this.news = true }
  /** Takes away live[i]. */
  remove(i: number) { const v = this.live[i]; if (v === this.call) this.call = -1; this.live[i] = this.live[--this.n]; const b = this.w.bus; if (this.done[v] >= 0 && b.size) for (const [k, q] of b) if (q.slot === v) b.delete(k); this.free(v); if (this.tail[v] >= 0) this.free(this.tail[v]); this.tail[v] = -1 }
  private free(v: number) { this.look[v * LOOK + WHAT] = -1; this.slots.give(v); this.news = true }
  /** Puts a new vehicle with its front s metres along a lane. Returns its slot or -1. */
  add(kind: number, lane: number, s: number, v: number, seed: number, route = -1) {
    const K = KINDS[kind], i = this.slots.take(); if (i < 0) return -1; let t = -1; if (K.tail) { t = this.slots.take(); if (t < 0) { this.slots.give(i); return -1 } }
    const r = (n: number) => chance(seed * 31 + n), bell = (n: number) => (r(n) + r(n + 50) + r(n + 100)) / 1.5 - 1, p = i * PATH, bike = K.on === 8, big = K.on === 2 || K.on === 4, T = K.tail ? KINDS[K.tail] : undefined
    this.live[this.n++] = i; this.kind[i] = kind; this.tail[i] = t; this.route[i] = route; this.path.fill(-1, p, p + PATH); this.path[p + NOW] = lane; for (let k = NOW, l = lane; k > 0; k--) { const R = this.roads; if (R.pred0[l + 1] === R.pred0[l]) break; l = this.path[p + k - 1] = R.pred[R.pred0[l]] }
    this.s[i] = s; this.v[i] = v; this.a[i] = 0; this.len[i] = K.L + (T ? K.joint![0] - K.L / 2 + K.joint![1] + T.L / 2 : 0); this.wide[i] = K.W; this.thin[i] = +bike; this.base[i] = K.front + K.rear
    // people drive 3 to 12 % over the limit in town; a few keep to it or stay below
    this.keen[i] = bike ? 1 : big ? .98 + .04 * bell(1) : 1.04 + .09 * bell(1); this.gap[i] = bike ? .9 : (big ? 1.5 : 1.15) + .3 * bell(2); this.quick[i] = K.quick * (1 + .15 * bell(3)); this.room[i] = bike ? .8 : 2 + .6 * bell(4); this.slow[i] = .7 + .5 * bell(5)
    this.side[i] = this.cut[i] = this.lean[i] = this.leanV[i] = this.leanTo[i] = 0; this.cutLen[i] = this.rise[i] = 0; this.old[i] = this.eager[i] = this.rolls[i] = this.slipTo[i] = -1; this.changed[i] = this.clock - 5 * r(6); this.halt[i] = FAR; this.why[i] = 0; this.by[i] = -1; this.bold[i] = this.squeeze[i] = 0; this.stopped[i] = -1; this.nn[i] = -1; this.jn.fill(-1, i * NEXT, i * NEXT + NEXT); this.lead[i] = -1; this.still[i] = 0; this.errand[i] = -1; this.stay[i] = 0; this.done[i] = -1; this.out[i] = 0; this.hang[i] = 9; this.peeked[i] = -1; this.peekedAt[i] = -9; this.push[i] = -99; this.bits[i] = FRESH; this.way[i] = r(7) * 900; this.seg[i] = -1
    if (bike) { this.keen[i] = (kind === KIND['e-bike'] || kind === KIND['road bike'] ? 6.6 : kind === KIND.scooter ? 6 : 5) * (1 + .15 * bell(1)); this.lean[i] = this.leanTo[i] = this.bikeSide(lane) }
    this.side[i] = this.lean[i]; const o = i * LOOK; this.look[o + WHAT] = this.crowd.empty ? -1 : kind /* nobody sees them while the town is made ready */; this.look[o + SEED] = Math.floor(r(8) * 65536); this.look[o + MORE] = Math.max(route, 0); this.look[o + BORN] = this.w.now.time; this.news = true
    this.axles(i, true)
    if (T) { const q = t * LOOK; this.kind[t] = K.tail!; this.look[q + WHAT] = this.crowd.empty ? -1 : K.tail!; this.look[q + SEED] = this.look[o + SEED]; this.look[q + MORE] = i; this.look[q + BORN] = this.w.now.time; this.way[t] = this.way[i]; this.back(i, this.s[i] - K.L / 2 - K.joint![0] - K.joint![1] - T.rear); this.rx[t] = this.roads.px + this.side[i] * -this.roads.dz; this.rz[t] = this.roads.pz + this.side[i] * this.roads.dx; this.pull(i, t) }
    return i
  }
  /** Where someone on a bicycle keeps to: the right edge, or the middle of a lane of their own. */
  bikeSide(l: number) { const R = this.roads; return R.kind[l] === 5 || R.kind[l] === 1 && R.width[l] < 2.4 ? 0 : Math.max(0, Math.min(R.width[l] / 2 - .55, R.kind[l] !== 1 ? 1.7 : R.turn[l] ? .4 : 1.1)) }
  /** Sets roads.px... to the place s metres along the vehicle's lane; below 0 it goes back over the lanes it came by. */
  back(v: number, s: number) { const R = this.roads; let k = v * PATH + NOW, n = NOW; while (s < 0 && n > 0 && this.path[k - 1] >= 0) { k--; n--; s += R.len[this.path[k]] } return R.at(this.path[k], s, n === NOW ? this.seg[v] : -1) }
  /** Puts the front axle on its line and lets the rear axle follow it, as wheels do. It has gone ds metres: no axle rises or falls faster than on the steepest street, whatever the data say. */
  axles(v: number, fresh = false, ds = 0) {
    const R = this.roads, K = KINDS[this.kind[v]], s = this.s[v] - (K.L / 2 - K.front), W = this.base[v], g = this.back(v, s); if (s >= 0) this.seg[v] = g
    const o = this.side[v], y = R.py + this.rise[v]; let hx = R.dx, hz = R.dz; if (!fresh) { const ux = (this.fx[v] - this.rx[v]) / W, uz = (this.fz[v] - this.rz[v]) / W; if (ux * hx + uz * hz < .7) { hx = ux; hz = uz } } // no lane turns that sharply: a fault in the data
    let x = R.px - o * hz, z = R.pz + o * hx; if (!fresh) { const ax = x - this.fx[v], az = z - this.fz[v], d = Math.sqrt(ax * ax + az * az), most = 1.3 * ds + .02; if (d > most) { x = this.fx[v] + ax * most / d; z = this.fz[v] + az * most / d } } this.fx[v] = x; this.fz[v] = z
    if (fresh) { this.back(v, s - W); this.rx[v] = R.px - o * R.dz; this.rz[v] = R.pz + o * R.dx; this.ry[v] = this.ty[v * 2 + 1] = R.py; this.fy[v] = this.ty[v * 2] = y; this.tilt[v * 2] = this.tilt[v * 2 + 1] = (y - R.py) / W; return }
    let dx = this.rx[v] - x, dz = this.rz[v] - z, d = Math.sqrt(dx * dx + dz * dz) || 1; this.rx[v] = x + dx * W / d; this.rz[v] = z + dz * W / d; if (!fresh) { if (s >= W) R.at(this.path[v * PATH + NOW], s - W, this.seg[v]); else this.back(v, s - W); if (ds > .001) { const e = Math.exp(-SOFT * ds); this.fy[v] = this.ride(v * 2, this.fy[v], y, ds, e); this.ry[v] = this.ride(v * 2 + 1, this.ry[v], R.py + this.rise[v], ds, e) } }
  }
  /** the road under each axle at the last step, and how steeply the axle rose */ private ty = new Float32Array(SLOTS * 2); private tilt = new Float32Array(SLOTS * 2)
  /** The height of an axle that was at y, when the road below it is now at `to`: along even slopes it keeps to the road, kinks and steps in the data are rounded off over a few metres. */
  private ride(a: number, y: number, to: number, ds: number, fade: number) {
    const steep = Math.max(-.25, Math.min(.25, (to - this.ty[a]) / ds)), e = y - to + steep * ds, v = this.tilt[a] - steep, c = v + SOFT * e; this.ty[a] = to; this.tilt[a] = steep + (v - SOFT * c * ds) * fade; return to + (e + c * ds) * fade
  }
  /** The second part of a long bus or truck follows the joint. */
  private pull(v: number, t: number, ds = 9) {
    const K = KINDS[this.kind[v]], T = KINDS[this.kind[t]], W = this.base[v], dx = (this.fx[v] - this.rx[v]) / W, dz = (this.fz[v] - this.rz[v]) / W, j = K.rear - K.joint![0], x = this.rx[v] + dx * j, z = this.rz[v] + dz * j, L = K.joint![1] + T.rear
    const ex = this.rx[t] - x, ez = this.rz[t] - z, d = Math.sqrt(ex * ex + ez * ez) || 1; this.fx[t] = x; this.fz[t] = z; this.rx[t] = x + ex * L / d; this.rz[t] = z + ez * L / d
    this.fy[t] = this.ry[v] + (this.fy[v] - this.ry[v]) * j / W; this.back(v, this.s[v] - K.L / 2 - K.joint![0] - L); const c = .24 * ds + .001, b = this.ry[t]; this.ry[t] = ds > 8 ? this.roads.py : Math.max(b - c, Math.min(b + c, this.roads.py))
  }
  // ---------------------------------------------------------------- one step
  step(dt: number) {
    this.clock += dt; this.time = this.w.now.time; this.advance(); if (!this.roads.n) return
    const { rain = 0, snow = 0, wet = 0 } = this.w.now, e = this.tick ? .01 : 1, white = Math.min(1, snow * 2); this.brisk += (1 - Math.max(.1 * wet + .05 * Math.min(1, rain * 1.5), .35 * white) - this.brisk) * e; this.apart += (1 + .33 * Math.max(wet, white) - this.apart) * e; this.grip += (1 - Math.max(.25 * wet, .5 * white) - this.grip) * e
    const R = this.roads, w = this.w; if (w.rails !== R.rails) R.tracks(w); if (w.rails) { const { shut0, shut } = w.rails, t = this.time % 3600; if (this.shut.length < shut0.length) this.shut = new Uint8Array(shut0.length); for (const g of R.gates) { let c = 0; for (let k = shut0[g]; k < shut0[g + 1]; k++) if (t >= shut[k * 2] && t < shut[k * 2 + 1]) c = 1; this.shut[g] = c } }
    this.crowd.step(dt); if (this.crowd.empty) { this.w.nCars = 0; this.w.gap.clear(); return } this.go(dt); this.tell(); this.cars()
  }
  private near = new Int32Array(SLOTS)
  /** squares of 16 m with somebody on the carriageway in or beside them */ private walked = new Uint8Array(65536); private walkedAt: number[] = []
  /** For the walkers: who is on a crossing or about to be, or within 15 m of somebody on the carriageway. */
  private cars() {
    const R = this.roads, w = this.w, path = this.path, near = this.near, [ex, , ez] = w.now.eye, over = (l: number, a: number, b: number) => { for (let c = R.over0[l]; c < R.over0[l + 1]; c++) if (R.overAt[c] > a && R.overAt[c] < b) return true; return false }; let n = 0
    const F = w.folk, sq = (x: number, z: number) => (Math.floor(x / 16) & 255) + (Math.floor(z / 16) & 255) * 256, walked = this.walked, beside = (v: number) => { const x = (this.fx[v] + this.rx[v]) / 2, z = (this.fz[v] + this.rz[v]) / 2; if (!walked[sq(x, z)]) return false; const r = (15 + this.len[v] / 2) ** 2; for (let i = 0; i < w.nFolk * FOLK; i += FOLK) if ((F[i] - x) ** 2 + (F[i + 1] - z) ** 2 < r) return true; return false }
    for (const c of this.walkedAt) walked[c] = 0; this.walkedAt.length = 0; for (let i = 0; i < w.nFolk * FOLK; i += FOLK) for (let a = -16; a <= 16; a += 16) for (let b = -16; b <= 16; b += 16) { const c = sq(F[i] + a, F[i + 1] + b); if (!walked[c]) { walked[c] = 1; this.walkedAt.push(c) } }
    for (let i = 0; i < this.n; i++) {
      const v = this.live[i], p = v * PATH + NOW, s = this.s[v], a = s - this.len[v] - 1.8, b = s + 7.8; let hit = over(path[p], a, b) || this.walkedAt.length > 0 && beside(v)
      for (let k = p, d = 0; !hit && k > p - NOW && a + d < 0 && path[k - 1] >= 0;) { d += R.len[path[--k]]; hit = over(path[k], a + d, b + d) }
      for (let k = p, d = R.len[path[p]]; !hit && b > d && k < p + 4 && path[k + 1] >= 0; d += R.len[path[k]]) hit = over(path[++k], a - d, b - d)
      if (hit) near[n++] = v
    }
    let far = 1e9; const most = w.cars.length / CAR, d2 = (v: number) => (this.fx[v] - ex) ** 2 + (this.fz[v] - ez) ** 2, size = (v: number) => this.tail[v] >= 0 ? 2 : 1, all = () => { let k = 0; for (let i = 0; i < n; i++) if (d2(near[i]) < far) k += size(near[i]); return k }
    if (all() > most) for (far = 1300 * 1300; all() > most;) far *= .8 // the nearest
    w.nCars = 0; const put = (v: number, x: number, z: number, dx: number, dz: number, u: number) => { const K = KINDS[this.kind[v]], o = w.nCars++ * CAR, c = w.cars; c[o] = x + dx * K.rear; c[o + 1] = z + dz * K.rear; c[o + 2] = Math.atan2(-dx, -dz); c[o + 3] = K.L / 2; c[o + 4] = K.W / 2; c[o + 5] = u }
    for (let i = 0; i < n; i++) { const v = near[i]; if (d2(v) >= far) continue; for (let q = v; q >= 0; q = q === v ? this.tail[v] : -1) { const dx = this.fx[q] - this.rx[q], dz = this.fz[q] - this.rz[q], d = Math.sqrt(dx * dx + dz * dz) || 1; put(q, this.rx[q], this.rz[q], dx / d, dz / d, this.v[v]) } }
  }
  /** One step of everyone's driving. Those over 600 m away think every second time only; they move every time. */
  go(dt: number) {
    this.tick++; this.sort(); this.people(); const [x, , z] = this.w.now.eye; for (let i = 0; i < this.n; i++) { const v = this.live[i], a = this.fx[v] - x, b = this.fz[v] - z, far = a * a + b * b > 360000 && !(this.bits[v] & FRESH); if (!far) this.decide(v, dt); else if ((this.tick + v & 1) === 0) this.decide(v, dt * 2) }
    for (let i = this.n - 1; i >= 0; i--) this.move(i, dt)
  }
  /** Lists who is on each lane, from the rear, and who is coming to each junction. A vehicle counts on every lane that some of it is on. */
  private sort() {
    const R = this.roads, [eLane, eWho, eFront, eRear, eOff] = this.q, many = this.many, from = this.from; let E = 0, used = 0
    for (let i = 0; i < this.uses; i++) many[this.used[i]] = 0
    for (let i = 0; i < this.nHeads; i++) { const l = this.heads[i]; if (l >= 0) this.coming[l] = -1; else this.narrow[~l] = -1 } this.nHeads = 0
    for (let i = 0; i < this.nBounds; i++) this.bound[this.bounds[i]] = 0; this.nBounds = 0
    const put = (l: number, v: number, f: number, r: number, o: number) => { if (E >= eLane.length) return; if (!many[l]++) this.used[used++] = l; eLane[E] = l; eWho[E] = v; eFront[E] = f; eRear[E] = r; eOff[E++] = o }
    for (let i = 0; i < this.n; i++) {
      const v = this.live[i], L = this.len[v]; let k = v * PATH + NOW, s = this.s[v], l = this.path[k], o = Math.min(this.side[v], this.hang[v]); const lane = l, low = k - NOW
      if (this.old[v] >= 0) { // changing lanes: it counts in both until it is over
        const f = s - this.oldBy[v]; put(this.old[v], v, f, f - L, this.lean[v] - this.cut[v] * (1 - this.curve(this.cutAt[v] - L * .8, v))); o = this.lean[v]
      }
      if (o < -.6 && this.old[v] < 0 && R.left[l] >= 0 && R.kind[l] !== 1) { const n = R.left[l], q = s + R.len[n] - R.len[l]; put(n, v, q, q - L, o + (R.width[l] + R.width[n]) / 2) } // leans over into the lane beside
      if (this.hang[v] < 9 && this.side[v] > 1.2) { const c = this.cycleAt(v); if (c >= 0) { const K = KINDS[this.kind[v]], f = R.ns + K.L / 2 - K.front; put(c, v, f, f - L, 0) } } // a bus across the cycle lane
      put(l, v, s, s - L, o); while (s - L < 0 && k > low && this.path[k - 1] >= 0) { l = this.path[--k]; s += R.len[l]; put(l, v, s, s - L, o) }
      if (R.kind[lane] === 1) { let x = v * PATH + NOW + 1, e = this.path[x]; while (e >= 0 && R.kind[e] === 1) e = this.path[++x]; if (e >= 0) { if (!this.bound[e]) this.bounds[this.nBounds++] = e; this.bound[e] += L + 2 } }
      for (let c = v * NEXT; c < v * NEXT + NEXT; c++) { const j = this.jn[c]; if (j < 0) break; if (this.coming[j] < 0) this.heads[this.nHeads++] = j; this.comingN[c] = this.coming[j]; this.coming[j] = c }
      const n = this.nn[v]; if (n >= 0) { if (this.narrow[n] < 0) this.heads[this.nHeads++] = ~n; this.narrowN[v] = this.narrow[n]; this.narrow[n] = v }
    }
    this.uses = used; let at = 0; for (let i = 0; i < used; i++) { const l = this.used[i]; from[l] = at; at += many[l]; many[l] = 0 }
    const { who, front, rear, off } = this
    for (let e = 0; e < E; e++) { const l = eLane[e], f = eFront[e], a = from[l]; let i = a + many[l]++; while (i > a && front[i - 1] > f) { who[i] = who[i - 1]; front[i] = front[i - 1]; rear[i] = rear[i - 1]; off[i] = off[i - 1]; i-- } who[i] = eWho[e]; front[i] = f; rear[i] = eRear[e]; off[i] = eOff[e] }
    this.entries = E
  }
  private cycleAt(v: number) { const W = this.base[v]; return this.roads.cycle(this.fx[v], this.fz[v], (this.fx[v] - this.rx[v]) / W, (this.fz[v] - this.rz[v]) / W) }
  /** Is a bicycle beside this bus, or about to be? */
  private pedals(v: number) { const R = this.roads, c = this.cycleAt(v); if (c < 0) return false; const s = R.ns; for (let e = this.from[c], z = e + this.many[c]; e < z; e++) if (this.who[e] !== v && this.rear[e] < s + 4 && this.front[e] > s - this.len[v] - 2 - 2 * this.v[this.who[e]]) return true; return false }
  /** people who walk on the carriageway, by lane: the first on each, and for each one metres along, to the right, m/s along, the next one */ private mate = new Int32Array(0); private mateS = new Float32Array(1024); private mateO = new Float32Array(1024); private mateV = new Float32Array(1024); private mateN = new Int32Array(1024); private mated = new Int32Array(1024); private mates = 0
  private mingle() {
    const w = this.w, R = this.roads, F = w.folk; for (let i = 0; i < this.mates; i++) this.mate[this.mated[i]] = -1; let n = 0
    for (let i = 0; i < w.nFolk * FOLK; i += FOLK) { const x = F[i], z = F[i + 1], from = n; let low = 1e9
      for (const l of R.round(x, z)) { if (n > 1015 || R.near(l, x, z) > Math.min(R.width[l] / 2 + 1.2, 3.2)) continue; const s = R.ns, o = R.nside; if (s <= 0 || s >= R.len[l]) continue; R.at(l, s); if (R.py > low + 2.5) continue; if (R.py < low - 2.5) while (n > from) this.mate[this.mated[--n]] = this.mateN[n] // not on the bridge above
        low = Math.min(low, R.py); this.mateS[n] = s; this.mateO[n] = o; this.mateV[n] = F[i + 2] * R.dx + F[i + 3] * R.dz; this.mateN[n] = this.mate[l]; this.mated[n] = l; this.mate[l] = n++ } }
    this.mates = n
  }
  /** since when it pushes past: nobody stands for more than 4 s because of someone on foot */ private push = new Float64Array(SLOTS).fill(-99); private cap = 0
  /** Those who walk on lane l, `dist` metres ahead: past them slowly where there is a metre to spare, or behind them at their pace. Returns how far to lean over; `cap` is how fast. */
  private among(v: number, l: number, dist: number, k: number, W: number, lean: number, bike: boolean) {
    const R = this.roads, L = this.len[v], on = (this.still[v] > 4 ? this.push[v] = this.clock : this.push[v]) > this.clock - 6, spare = on ? .2 : bike ? .5 : 1, slow = on ? 1.2 : bike ? 3.3 : 3, edge = Math.max(0, R.width[l] / 2 - W / 2 - .1), left = Math.max(edge, bike ? 0 : R.kind[l] === 3 ? 1.4 : .6); this.cap = 99
    for (let e = this.mate[l]; e >= 0; e = this.mateN[e]) {
      const d = dist + this.mateS[e], o = this.mateO[e]; if (d < -L - .6) continue; const now = Math.abs(o - (k ? this.lean[v] : this.side[v])) - W / 2 - .3; if (now > 1.9) continue
      const by = W / 2 + 1.35, goal = o > this.side[v] ? Math.max(-left, Math.min(edge, o - by)) : Math.min(edge, Math.max(-left, o + by)), free = Math.abs(o - goal) - W / 2 - .3; if (d < 22 && now < 1.05) lean = goal
      if (d < .4) { this.cap = Math.min(this.cap, now > .7 ? slow : 1); continue } // beside it
      if (free >= spare && (now >= spare - .1 || d > 4)) this.cap = Math.min(this.cap, Math.sqrt(slow * slow + 2.2 * Math.max(d - 2, 0)))
      else { const pace = Math.max(this.mateV[e], on ? .8 : 0); this.cap = Math.min(this.cap, pace + Math.sqrt(2 * Math.max(d - 2.4, 0))); if (d < 3 && pace < .3) this.stop(Math.max(d - 2, 0), PEOPLE) }
    }
    return lean
  }
  /** Where people are on the road: crossings, and the user on foot. */
  private people() {
    const w = this.w, R = this.roads; for (const c of this.folks) this.folk[c] = 0; this.folks.length = 0
    for (const [k, n] of w.on) if (n) { const c = R.crossing.get(k), T = this.trod; if (c !== undefined) { const age = this.clock - this.folkAt[c]; if (age > .8) { T[c * 2 + 1] = age > 1.6 ? 0 : T[c * 2]; T[c * 2] = 0; this.folkAt[c] = this.clock } T[c * 2] |= n; this.folk[c] = n; this.folks.push(c) } }
    this.mingle(); for (const l of this.feet) this.foot[l] = -1; this.feet.length = 0; if (!w.now.foot) return
    const [x, , z] = w.now.eye, vx = (x - this.footWas[0]) * 7, vz = (z - this.footWas[1]) * 7, near = Math.hypot(vx, vz) < 6, y = w.now.eye[1] - 1.7; this.footWas[0] = x; this.footWas[1] = z
    for (const l of R.round(x, z)) for (let ahead = 0; ahead < (near ? 3 : 1); ahead++) { // where the user is, and will be in .7 and 1.4 s
      if (R.near(l, x + vx * ahead, z + vz * ahead) > 1.9 + (R.kind[l] === 1 ? .3 : 0)) continue; const s = R.ns; R.at(l, s); if (Math.abs(R.py - y) > 2.5) continue; if (this.foot[l] < 0) this.feet.push(l); this.foot[l] = this.foot[l] < 0 ? Math.max(s, 0) : Math.min(this.foot[l], s) }
  }
  /** Is somebody on crossing entry c where a vehicle `half` metres wide to each side drives over it, or was there within the last second? */
  private trodden(c: number, half: number, lately = false) {
    const R = this.roads, x = R.over[c]; let n = this.folk[x]; if (lately) { const age = this.clock - this.folkAt[x]; if (age < 1.6) n |= this.trod[x * 2] | (age < .8 ? this.trod[x * 2 + 1] : 0) } return n !== 0 && (n & parts(R.crossLen[x], R.overOn[c] - half, R.overOn[c] + half)) !== 0
  }
  private light(l: number) {
    if (this.litAt[l] !== this.tick) { const g = this.roads.sig, axes = Math.max(g[l * 3 + 2], 1), s = signal(this.time, g[l * 3], g[l * 3 + 1], axes); this.litAt[l] = this.tick; this.lit[l] = s.light === 'green' ? 0 : s.light === 'amber' ? 1 : 2; this.litLeft[l] = s.left; this.litSince[l] = CYCLE / axes - 5 - s.left }
    return this.lit[l]
  }
  /** Seconds to cover d metres from speed v, speeding up to top. */
  private takes(v: number, d: number, top: number) { if (d <= 0) return 0; const a = 1.7, e = v * v + 2 * a * d; if (e < top * top) return (Math.sqrt(e) - v) / a; const t = Math.max(top, v); return v >= top ? d / t : (top - v) / a + (d - (top * top - v * v) / (2 * a)) / top }
  /** Will o stop within d metres, and does it show? */
  private halts(o: number, d: number) { const h = this.halt[o], u = this.v[o]; return h < d && (u < 3 || u * u > 1.2 * h) }
  /** Seconds until o has gone d metres; never if it will stop before. */
  private gone(o: number, d: number, top: number) { return this.halt[o] < d - .3 ? 99 : this.takes(this.v[o], d, Math.max(this.v[o], top)) }
  /** The speed at which v will take the way m through a junction. */
  private pace(v: number, m: number, lead: number, gap: number) { const R = this.roads; return this.held(Math.min(Math.sqrt(R.v2[R.first[m]] * (KINDS[this.kind[v]].on === 1 ? 1 : .62) * this.grip) + .4, (this.thin[v] ? 1 : R.speed[m]) * this.keen[v] * this.brisk), lead, gap) }
  /** The speed one gets to behind someone who is gap metres ahead. */
  private held(top: number, lead: number, gap: number) { return lead < 0 ? top : Math.min(top, Math.max(this.v[lead] + Math.max(gap - 4, 0) / 3, 1.5)) }
  /** Follow o, gap metres ahead: the Intelligent Driver Model without its free-road half, softened where someone has just cut in: as long as he does nothing sudden there is no need to brake hard (Treiber and Kesting's ACC model). */
  private follow(v: number, gap: number, o: number) {
    const u = this.v[v], w = this.v[o], q = this.quick[v], s = this.room[v] + Math.max(0, u * this.gap[v] * this.apart + u * (u - w) / (2 * Math.sqrt(q * 2))), g = Math.max(gap, .1), z = s / g, idm = q * (1 - z * z); if (idm > -1) return idm
    const al = Math.min(this.a[o], q), calm = w * (u - w) <= -2 * g * al ? u * u * al / (w * w - 2 * g * al || .01) : al - (u > w ? (u - w) * (u - w) / (2 * g) : 0); return idm >= calm ? idm : .02 * idm + .98 * (calm + 2 * Math.tanh((idm - calm) / 2))
  }
  // what decide() has found so far
  /** crossings ahead: metres to the place to wait before them; lies at the way into a junction with signals */ private crossD = new Float32Array(12); private crossIn = new Uint8Array(12); /** and how long it is */ private crossL = new Float32Array(12)
  private acc = 0; /** behind whom it falls in where two lanes join */ private after = -1; private stopIn = FAR; private stopWhy = 0; private stopBy = -1; /** whom clash() and narrows() have found */ private met = -1
  private stop(d: number, why: number, by = -1) { if (d < 0) d = 0; if (d < this.stopIn) { this.stopIn = d; this.stopWhy = why; this.stopBy = by } }
  private decide(v: number, dt: number) {
    const R = this.roads, path = this.path, p = v * PATH + NOW, K = this.kind[v], on = KINDS[K].on, bike = on === 8, u = this.v[v], s0 = this.s[v], L = this.len[v], W = this.wide[v], keen = this.keen[v] * this.brisk, bus = this.route[v]
    const berth = W / 2 + (L > 7 ? 1.5 : 1.1) /* to people on a crossing */, reach = 14 + u * 3 + u * u / 3, lateral = (bike ? 1.1 : on === 1 ? 1 : .62) * this.grip, side = this.side[v]
    this.acc = 9; this.after = -1; this.stopIn = FAR; this.stopWhy = 0; this.stopBy = -1; let nj = v * NEXT; const mj = nj + NEXT; for (let c = nj; c < mj; c++) this.jn[c] = -1; this.nn[v] = -1; let nc = 0, top = 99, lead = -1, leadGap = FAR, dist = -s0, l = path[p], lean = bike ? this.bikeSide(l) : 0, signalSide = 0
    if (bike && lean > .3 && path[p + 1] >= 0 && R.turn[path[p + 1]] === 1 && R.len[l] - s0 < 35) { let free = true; for (let e = this.from[l], z = e + this.many[l]; e < z; e++) if (this.who[e] !== v && !this.thin[this.who[e]] && this.rear[e] < s0 + 1 && this.front[e] > s0 - 4 - 1.5 * this.v[this.who[e]]) free = false; if (free || side < .6) lean = 0 } // to turn left it takes the middle of the lane in time
    const lo = Math.min(side, this.lean[v]), hi = Math.max(side, this.lean[v]), was = this.old[v]; if (was >= 0) { // while it changes lanes, who is in front on the old one still counts
      const s = s0 - this.oldBy[v], o = side - this.cut[v]; for (let e = this.from[was], z = e + this.many[was]; e < z; e++) if (this.who[e] !== v && this.front[e] > s && Math.abs(this.off[e] - o) < (W + this.wide[this.who[e]]) / 2 + .2) { this.acc = this.follow(v, this.rear[e] - s, this.who[e]); break }
    }
    if (this.stay[v] > this.clock) this.stop(0, HALT)
    if (this.eager[v] === l) if (was >= 0) this.eager[v] = -1; else { this.stop(Math.max(R.len[l] - 11 - s0, u * u / 5), HALT); signalSide = path[p + 1] >= 0 && this.toward(l, path[p + 1]) > 0 ? RIGHT : LEFT } // a bus that has not found a gap yet
    if (this.errand[v] >= 0) { const d = this.errand[v] - s0; lean = Math.max(0, R.width[l] / 2 - W / 2 - .2); this.stop(Math.max(d, 0), HALT); if (u < .1 && d < 1) { this.stay[v] = this.clock + 15 + 45 * chance(v * 31 + this.tick); this.errand[v] = -1; this.leanTo[v] = lean } }
    if (this.begTill[l] > this.clock && this.beg[l] !== v && u < 9) { const d = this.begAt[l] - s0 - 1; if (d > 0 && d < 30 && u * u < 3 * d) this.stop(d, HALT, this.beg[l]); else if (u < .3 && d > -2 && this.begAt[l] > R.len[l] - 1) this.stop(0, HALT, this.beg[l]) }
    const calls = this.call >= 0 && !bike, room = calls && v !== this.call ? this.heed(v) : 0; this.capped = FAR
    let easy = false; if (room && R.kind[l] !== 1 && R.right[l] < 0 && R.against[l] < 0 && this.stay[v] < this.clock && (R.left[l] >= 0 ? path[this.call * PATH + NOW] !== l : R.opposite(l) >= 0)) { // over to the right; where there is one lane each way, stop there. On wider roads its own lane keeps going and clears when it can
      lean = Math.max(0, R.width[l] / 2 - W / 2 - .15); signalSide = RIGHT; if (R.left[l] >= 0 || room > 2) easy = true; else if (lean > .25 && u * u / 4 + 1 < R.len[l] - s0) this.stop(u < 1 ? 0 : u * u / 4, HALT) }
    for (let k = 0; k < PATH - NOW; k++) {
      const len = R.len[l], tight = k < 2 && dist < 12 ? R.pinch(l) : 9, limit = bike ? keen : tight < 2.4 ? Math.min(R.speed[l] * keen, 8.5) : R.speed[l] * keen, foes = R.foe0[l] !== R.foe0[l + 1]
      if (tight < 9 && !bike) lean = Math.max(lean, Math.min(.45, (.65 + W - tight) / 2)) // close to those who come the other way
      // how fast may one go here, and at the start of what comes
      if (!k) { const a = R.first[l], b = R.first[l + 1] - 2; let i = this.seg[v]; if (i < a || i > b) i = a; while (i < b && R.s[i + 1] < s0) i++; const t = Math.min(1, Math.max(0, (s0 - R.s[i]) / (R.s[i + 1] - R.s[i]))); top = Math.min(limit, Math.sqrt((R.v2[i] + (R.v2[i + 1] - R.v2[i]) * t) * lateral)) }
      else { const v2 = Math.min(limit * limit, R.v2[R.first[l]] * lateral) + 2 * 1.5 * dist; if (v2 < top * top) top = Math.sqrt(v2) }
      // who is in front
      const ahead = lead
      if (lead < 0) {
        const n = this.many[l], a = this.from[l]; let last = 0
        for (let e = a; e < a + n; e++) {
          if (lead >= 0 && (this.front[e] > last || this.rear[e] + dist >= leadGap)) { if (this.front[e] > last) break; continue }
          const o = this.who[e]; if (o === v || this.front[e] + dist < 0 && this.rear[e] + dist < .01) continue
          if (!k && this.slipTo[v] === l && this.rear[e] < s0 && this.front[e] < s0 + 1) continue // he stands at the bar beside the bus and lets it go: his nose may be a little further ahead
          if (this.front[e] < s0 && !k) { if (this.thin[o] && !bike && this.front[e] > s0 - L - 2.5 && this.off[e] > side) lean = Math.min(lean, Math.max(this.off[e] - (W + this.wide[o]) / 2 - .95, -1.4)); continue } // not back in front of a bicycle yet
          const gap = this.rear[e] + dist; if (!k && this.front[e] === s0 && o > v) continue
          const f = this.off[e], beside = this.old[o] >= 0 && gap > 0 && this.changed[o] > this.clock - 9 ? 0 /* he is coming over */ : k ? Math.abs(f - this.lean[v]) : Math.max(0, f - hi, lo - f), touch = (W + this.wide[o]) / 2, thin = this.thin[o] === 1
          if (beside > touch + (thin && !bike ? this.v[o] > 1 ? .85 : .5 : .35)) { if (thin && !bike && gap < 3) lean = Math.min(lean, this.aside(l, e, W, touch, true)); continue }
          if ((bike || thin) && gap < 1 && beside > touch - .3) { this.acc = Math.min(this.acc, beside < touch ? -2.6 : u > 2 ? -1.2 : .3); continue } // a bicycle and a car side by side: fall back gently
          if (gap < .5 && beside > touch + .2) { if (f > side) lean = Math.min(lean, this.aside(l, e, W, touch, thin)); continue } // side by side already
          if (!bike && gap > -2 && (thin || this.side[o] > .5 && this.v[o] < 1 || v === this.call && this.side[o] > .2 && this.v[o] < 3) && (beside > touch + .3 && gap < u * 1.4 || this.canPass(v, l, dist, gap, o, e, touch))) { lean = Math.min(lean, this.aside(l, e, W, touch, thin)); const more = touch + .35 - beside; if (more <= 0 || gap - (k && R.kind[path[p]] === 1 ? dist : 0) > (1.2 + 1.5 * more) * Math.max(2.5, u / 1.25)) continue }
          if (lead < 0) last = this.front[e] + 20; lead = o; leadGap = gap // someone longer beside him may reach further back
        }
        // someone from the same lane who has turned off but is not clear of it yet
        if (ahead < 0 && path[p + k - 1] >= 0) { const f = path[p + k - 1]; if (R.next0[f + 1] - R.next0[f] > 1 && dist + R.apart(l) > 0) { const near = R.apart(l) + (W > 2.05 ? 1.5 : 0); for (let q = R.next0[f]; q < R.next0[f + 1]; q++) { const x = R.next[q]; if (x < 0 || x === l || !this.many[x]) continue; for (let e = this.from[x], end = e + this.many[x]; e < end; e++) { const o = this.who[e], r = this.rear[e] + dist; if (o !== v && this.rear[e] < near + (bike !== (this.thin[o] === 1) ? 1.5 : 0) && this.front[e] + dist > 0 && (r < leadGap)) { lead = o; leadGap = r } } } } }
        if (lead >= 0) { this.acc = Math.min(this.acc, this.follow(v, leadGap, lead)); const h = this.halt[lead]; if (h < 40 && this.v[lead] < 1) this.stop(leadGap + h, this.why[lead], lead) }
      }
      // people on the crossings, and the user
      if (!k && !bike && s0 < L) { const b = path[p - 1]; if (b >= 0) for (let c = R.over0[b]; c < R.over0[b + 1]; c++) if (s0 + R.len[b] - R.overAt[c] < L + 1 && this.trodden(c, berth)) top = Math.min(top, 1.3) } // the rear still on one
      for (let c = R.over0[l]; c < R.over0[l + 1]; c++) { const d = dist + R.overAt[c] - 3.1, x = R.over[c]; if (d < -1.5) { if (d > -5 - L * .5 && this.trodden(c, berth)) top = Math.min(top, bike ? 1.4 : .9); continue } // on it already: at walking pace, they go round
         if (nc < 12) { this.crossD[nc] = d; this.crossL[nc] = 5; this.crossIn[nc++] = +(R.crossGuard[x] === 1 && R.kind[l] === 1 && R.overAt[c] < R.len[l] / 3) } if (this.trodden(c, berth, k > 0 && R.kind[l] === 1 && R.turn[l] > 0 && this.still[v] < 20)) { this.stop(Math.max(d, 0), PEOPLE); if (!bike && this.still[v] > 15 && d < 1.5 && R.crossGuard[x] !== 1) { if (!this.let[x]) this.lets.push(x); this.let[x] = this.clock + 6 } } if (bike && R.crossGuard[x] === 2 && R.kind[l] !== 0) top = Math.min(top, Math.sqrt(4 + 2.4 * Math.max(d, 0))) /* a bicycle does not stop to look, but rolls so slowly over the sidewalk that it still can */; if (R.crossGuard[x] === 2 && !bike && d > -.5 && this.peeked[v] !== R.crossKey[x] && !(d < 4 && this.clock - this.peekedAt[v] < 5) && R.kind[l] !== 0) { this.stop(Math.max(d, 0), SIGN); if (u < .1 && d < 1.2) { this.peeked[v] = R.crossKey[x]; this.peekedAt[v] = this.clock } } if (R.crossGuard[x] !== 1) this.arrive(x, d + 3.1, u) }
      if (this.mate[l] >= 0) { lean = this.among(v, l, dist, k, W, lean, bike); top = Math.min(top, this.cap) }
      if (this.foot[l] >= 0) { const d = dist + this.foot[l] - 4; if (d > (u < 1.5 ? -4 - L : -4)) this.stop(Math.max(d, 0), PEOPLE) } // beside a standing car too: it waits
      // the tracks: nobody stands on them, nobody drives onto them once the bells ring
      for (let c = R.rail0[l]; c < R.rail0[l + 1]; c++) { const d = dist + R.railAt[c] - 6; if (d < -1) continue; if (this.shut[R.rail[c]] && u * u < 9 * Math.max(d, 0) + 1) this.stop(Math.max(d, 0), LIGHT); if (nc < 12) { this.crossD[nc] = d; this.crossL[nc] = 12; this.crossIn[nc++] = 0 } }
      if (bus > 0) for (let t = R.right[l], c = 0; t >= 0 && c < 2; t = R.right[t], c++) for (let i = R.stop0[t]; i < R.stop0[t + 1]; i++) { const d = dist + R.stopAt[i] + len - R.len[t]; if (d > 0 && d < 90 && i !== this.done[v] && this.serves(i, bus)) top = Math.min(top, 2 + Math.sqrt(2.4 * d)) } // slowly towards a stop that is a lane or two further right
      // a bus stop of ours
      if (bus >= 0) for (let i = R.stop0[l]; i < R.stop0[l + 1]; i++) { let d = dist + R.stopAt[i] + .9; if (d < (k || this.clock - this.changed[v] > 8 ? -3 : -15) || i === this.done[v] || !this.serves(i, bus)) continue; if (d < -3) d = u * u / 3 /* it could not get to the kerb any sooner */; if (d < 38 && R.right[l] < 0) { lean = R.berth(i, l, W); signalSide = RIGHT; const edge = Math.max(0, R.width[l] / 2 - W / 2); if (lean > edge + .3 && side < edge + .3 && this.pedals(v)) lean = edge } this.stop(Math.max(d, 0), HALT)
        const behind = lead >= 0 && this.v[lead] < .3 && leadGap < 4 && d < 16 && this.stay[lead] > this.clock; if (u < .15 && (d < .8 || behind)) this.open(v, i); break }
      if (foes) { if (k && nj < mj) { this.jn[nj] = l; this.jd[nj++] = dist } if (dist < this.stopIn) this.clash(v, l, dist, k, u, lead, leadGap) }
      dist += len; if (dist > reach || dist > this.stopIn) break
      const n = path[p + k + 1]; if (n < 0) { if (dist < 150) this.crowd.plan(v); if (R.end[l] === 5) this.stop(Math.max(dist - 1, 0), HALT); break }
      this.gate(v, l, n, dist, k, u, L)
      if (!this.leads(l, n)) { if (bus > 0 && !k) { this.open_[v] = +(this.stopIn >= dist); this.stop(Math.max(dist - .9, 0), HALT) } const m = R.next[R.next0[l]]; if (nj < mj && m >= 0 && R.kind[m] === 1) { this.jn[nj] = m; this.jd[nj] = dist } break } // it has to change lanes first
      if (R.kind[n] === 1 && R.turn[n] && dist < 12 + u * 2.6) signalSide ||= R.turn[n] === 2 ? RIGHT : LEFT
      l = n
    }
    if (easy) top = Math.min(top, 6); if (v === this.call) top = Math.min(top, this.capped)
    // nobody stops on a crossing: without room behind it one waits before it. Only who gives way in the middle of a junction, on his own green, may have his back on the one he came over
    if (nc) { let to = this.stopWhy === SIGN || this.stopWhy === HALT && this.stopBy < 0 ? FAR : this.stopIn /* a stop sign or a bus stop close behind it: there is no other place */, by = this.stopBy; if (lead >= 0 && this.v[lead] < 4 && this.a[lead] < .3) { const g = leadGap - this.room[v] + this.v[lead] * this.v[lead] / 3; if (g < to) { to = g; by = lead } }
      while (nc--) { const d = this.crossD[nc]; if (d > 0 && to > d + 1.2 && to < d + this.crossL[nc] + L && u * u < 9 * d + 1 && !(this.crossIn[nc] && this.stopWhy === YIELD)) { this.stop(to = d, BOX, by) } } }
    l = path[p]; if (R.kind[l] === 1) { if (R.turn[l]) signalSide = R.turn[l] === 2 ? RIGHT : LEFT; const wb = this.tail[v] >= 0 ? this.base[v] * 1.3 : this.base[v]; if (wb > 2.2) { R.at(l, s0 + 1.5, this.seg[v]); lean = Math.max(-1.1, Math.min(1.1, -Math.sign(R.bend) * wb * wb * Math.abs(R.bend) / 4)) } }
    if (this.stay[v] <= this.clock && this.out[v]) { // a bus that wants to go on
      signalSide = LEFT; if (this.canGo(v, l)) this.out[v] = 0; else this.stop(0, HALT)
    }
    if (this.stay[v] > this.clock) { lean = this.leanTo[v]; if (on !== 4) signalSide = LEFT | RIGHT }
    const ends = !bike && bus <= 0 && R.end[l] === 5 && path[p + 1] < 0 && R.len[l] - s0 < 40 && v !== this.call; if (ends) { lean = Math.max(lean, R.width[l] / 2 - W / 2 - .15); signalSide = u < .1 ? 0 : RIGHT } // home: to the kerb at the end of the street, and all lights off
    if (this.old[v] >= 0) signalSide = this.cut[v] > 0 ? LEFT : RIGHT; if (lean < -.3 && !bike) lean = this.oncoming(v, l, lean, W, u); this.leanTo[v] = lean
    if ((this.tick + v & 7) === 0 && this.still[v] > 4) this.ring(v)
    if ((this.tick + v & 7) === 0 && !bike) this.change(v, l, lead, leadGap, top)
    // speed: the free road, the one in front, the place to stop at
    const q = this.quick[v], r = u / Math.max(top, .1), free = u <= top ? q * (1 - r * r * r * r) : Math.max(-2.2, (top - u) / .8); let acc = Math.min(free, this.acc)
    const stop = this.stopIn; if (stop < FAR) { const need = u * u / (2 * Math.max(stop, .08)); const brake = B * (.4 + .6 * this.grip); if (need > brake * (this.a[v] < -.6 ? .8 : 1)) acc = Math.min(acc, -Math.min(need, 2.2 + .8 * u)); // at walking pace a hand's breadth too far is better than a jolt
      else acc = Math.min(acc, (Math.sqrt(2 * brake * stop) - u) / .5) }
    this.halt[v] = stop; this.why[v] = this.stopWhy; this.by[v] = this.stopBy >= 0 ? this.stopBy : lead >= 0 ? lead : this.after; this.lead[v] = lead; this.leadGap[v] = leadGap
    const a = this.a[v]; acc = Math.max(-7.5, Math.min(acc, a + 3 * dt)); if (acc < a - 5 * dt && acc > -3.2) acc = Math.max(acc, a - 5 * dt); else if (acc < a - 25 * dt) acc = a - 25 * dt; this.a[v] = acc
    this.bits[v] = this.bits[v] & (DOORS | FRESH) | signalSide | (ends && this.still[v] > 3 ? PARKED : acc < -.7 || u < .1 && (stop < 1 || leadGap < 6) ? BRAKE : 0)
  }
  /** Someone with blue lights comes: 2 from behind, 1 from ahead: over to the right and stop; 3 it is close ahead: roll on slowly, so that it has the middle of the road. Once it is stuck itself, all go on, or nobody would. */
  private heed(v: number) {
    const c = this.call, x = this.fx[v] - this.fx[c], z = this.fz[v] - this.fz[c]; if (x * x + z * z > 8100 || this.still[c] > 5 || Math.abs(this.fy[v] - this.fy[c]) > 3) return 0
    const W = this.base[c], w = this.base[v], hx = (this.fx[c] - this.rx[c]) / W, hz = (this.fz[c] - this.rz[c]) / W, same = (hx * (this.fx[v] - this.rx[v]) + hz * (this.fz[v] - this.rz[v])) / w, on = x * hx + z * hz, side = z * hx - x * hz
    return same > .8 && on > 0 && Math.abs(side) < 9 ? 2 : same < -.8 && on > 0 && side < 0 && side > -8 ? on > 45 ? 1 : 3 : 0
  }
  /** Does way n cross the one that the one with blue lights is about to take? */
  private meets(n: number) { const R = this.roads; for (let c = this.call * NEXT, z = c + NEXT; c < z && this.jn[c] >= 0; c++) if (this.jd[c] < 60) for (let q = R.foe0[n]; q < R.foe0[n + 1]; q++) if (R.foe[q] === this.jn[c]) return true; return false }
  private serves(i: number, r: number) { const R = this.roads; for (let q = R.stopFor0[i]; q < R.stopFor0[i + 1]; q++) if (R.stopFor[q] === r) return true; return false }
  /** The end of lane l, d metres ahead, where the way goes on into n: signals, signs, room behind the junction, narrow pieces. */
  private gate(v: number, l: number, n: number, d: number, k: number, u: number, L: number) {
    const R = this.roads, end = R.end[l], line = Math.max(d - .5 - this.slow[v] * .8, 0), turn = R.kind[n] === 1 ? R.turn[n] : 0
    if (v === this.call) { if (end === 2 || end === 4 || (end === 1 || end === 7 && R.sig[l * 3 + 2] > 1) && this.light(l) === 2) this.capped = Math.min(this.capped, Math.sqrt(5 + 3 * Math.max(d - 2, 0))) } // walking pace over the bar
    else {
    if (this.call >= 0 && R.kind[n] === 1 && u * u < 7 * line + 1 && this.meets(n)) this.stop(line, YIELD, this.call)
    if (end === 1 || end === 7 && R.sig[l * 3 + 2] > 1) {
      const c = this.light(l)
      if (!c && this.stopped[v] === l) this.stopped[v] = -1
      if (c === 2 && !(turn === 2 && this.stopped[v] === l)) { if (u * u < 16 * d + 1) this.stop(line, LIGHT); if (turn === 2 && u < .1 && line < 1.2) { this.stopped[v] = l; this.since[v] = this.clock } }
      else if (c === 1) {
        if (turn && turn < 3 && this.still[v] > 20 && d < 3 && this.litLeft[l] > .5 + Math.sqrt(1.4 * d + 1)) this.stopped[v] = -2 - l // who has waited long goes when the people are over
        if (this.stopped[v] !== -2 - l && (u * this.litLeft[l] * .8 < d + 1 || u < 4 && this.litLeft[l] < 1.4) && u * u / (2 * Math.max(line, .5)) < 4.2) this.stop(line, LIGHT) }
      else if (!c && u < .1 && this.litSince[l] < this.slow[v]) this.stop(line, LIGHT)
    } else if ((end === 2 || end === 4) && this.stopped[v] !== l) { this.stop(line, SIGN); if (u < .1 && line < 1.2 + this.thin[v]) { this.stopped[v] = l; this.since[v] = this.clock } } }
    let x = NOW + k + 1, q = n; const path = this.path, p = v * PATH
    if (R.kind[n] === 1 && R.kind[l] !== 1) { // never drive into a junction that one can't leave again
      let on = d; while (q >= 0 && R.kind[q] === 1 && x < PATH - 1) { on += R.len[q]; q = path[p + ++x] } if (q < 0 || R.kind[q] === 1) return
      if (this.stopIn >= d && (this.still[v] < 90 || x < PATH - 1 && path[p + x + 1] >= 0 && R.against[path[p + x + 1]] >= 0)) { let free = R.len[q], quick = 0, by = -1; const c = this.many[q]; if (c) { const a = this.from[q]; let i = a; while (i < a + c && (this.who[i] === v || this.off[i] - (this.wide[v] + this.wide[this.who[i]]) / 2 > .35)) i++; if (i < a + c) { by = this.who[i]; free = Math.min(free, this.rear[i]); quick = this.v[by]; quick = Math.min(quick * (this.a[by] > -.7 ? 3 : quick / 5), this.halt[by]) } else quick = 9 } else quick = 25
        if (free + quick - this.bound[q] < L + 1.5 && (c || R.len[q] >= L + 2) && u * u < 8 * Math.max(line, .1)) this.stop(line, BOX, by) }
      if (R.against[q] < 0 && x < PATH - 1 && this.tight(q, path[p + x + 1], L)) { on += R.len[q]; q = path[p + ++x] } // no room to wait behind the junction
      if (R.against[q] >= 0 && this.narrows(v, q, x, on, L, path[p + x - 1], line)) this.stop(line, NARROW, this.met)
    } else if (R.against[n] >= 0 && R.against[l] < 0) { const to = Math.max(d - R.hold(n, l) - .3, 0); if (this.narrows(v, n, x, k || R.kind[l] !== 1 && !this.tight(l, n, L) ? d : -1, L, -1, to)) this.stop(to, NARROW, this.met) }
  }
  /** Lane q is a place to wait before the narrow piece n, but too short for L metres. */
  private tight(q: number, n: number, L: number) { const R = this.roads; return n >= 0 && R.kind[q] !== 1 && R.against[n] >= 0 && R.len[q] - R.hold(n, q) < L + 1 }
  /** Narrow pieces that begin d metres ahead (below 0: I can no longer wait anywhere before them) with lane n (number x on the path): is someone coming the other way, or there first, or is there no room behind them? by: the place to wait before them, if I can't use it; to: metres to where I would wait. */
  /** it can't go through as long as others are in there or there is no room behind: then let the others come */ private full: boolean[] = new Array(SLOTS).fill(false)
  private narrows(v: number, n: number, x: number, d: number, L: number, by: number, to: number) {
    const R = this.roads, P = v * PATH; this.full[v] = false; if (this.squeeze[v] > this.clock) return false; const rolls = this.v[v] ** 2 > 6 * to + .5; if (this.nn[v] < 0) { this.nn[v] = n; this.nd[v] = rolls ? -1 : d } const due = (d: number, v: number) => d / Math.max(this.v[v], 2) - Math.min(this.still[v], 60) / 2 /* who has waited long goes before who has just come */, mine = d < 0 ? d - 99 : due(d, v), first = R.against[n], bold = this.bold[v] > this.clock || rolls, clear = by >= 0 && R.kind[by] !== 1 ? Math.min(R.hold(n, by) + 1, R.len[by] - 2) : this.still[v] > 3 ? d < 0 ? -1.2 : -.4 : .3
    for (let q = R.next0[first]; q < R.next0[first + 1]; q++) { const o = R.next[q]; if (o >= 0 && R.kind[o] !== 1 && this.many[o]) { const e = this.from[o]; if (this.who[e] !== v && this.rear[e] < (bold ? .3 : clear)) { this.met = this.who[e]; return this.full[v] = true } } } // hardly out yet
    let ahead = L // those who go through before me need a place behind it too
    for (let q = n; q >= 0; q = x < PATH - 1 ? this.path[P + ++x] : -1) {
      for (let e = this.from[q], z = e + this.many[q]; e < z; e++) if (this.who[e] !== v) ahead += this.front[e] - this.rear[e] + 1.5
      const o = R.against[q]; if (o < 0) { if (R.kind[q] === 1 && d >= 0 && R.len[n] < 30 && x < PATH - 1 && this.path[P + x + 1] >= 0 && R.against[this.path[P + x + 1]] >= 0) continue /* a short piece, a junction and the next piece are one */; if (R.kind[q] !== 1 && x < PATH - 1 && this.tight(q, this.path[P + x + 1], L)) continue; if (!rolls && ahead > L && R.kind[q] !== 1 && ahead > R.len[q] - .9 && (R.end[q] || x < PATH - 1 && this.path[P + x + 1] >= 0 && R.against[this.path[P + x + 1]] >= 0)) { this.met = this.many[q] ? this.who[this.from[q]] : this.who[this.from[n]]; if (this.met >= 0) return this.full[v] = true } if (!this.many[q]) return false; const e = this.from[q], w = this.met = this.who[e]; return !rolls && w !== v && this.rear[e] < L + 1 && this.v[w] < 2 && (this.full[v] = true) }
      for (let e = this.from[o], z = e + this.many[o]; e < z; e++) if (this.who[e] !== v && this.front[e] > .3) { this.met = this.who[e]; return this.full[v] = true }
      if (!bold) for (let c = this.narrow[o]; c >= 0; c = this.narrowN[c]) { if (c === v || this.halt[c] < this.nd[c] - .1 && this.why[c] !== NARROW || this.v[c] < .3 && (this.full[c] || this.lead[c] >= 0 && this.by[c] === this.lead[c] && this.v[this.lead[c]] < .3)) continue; const u = this.v[c], t = this.nd[c] < 0 ? this.nd[c] - 99 : due(this.nd[c], c); if (t < mine || t === mine && c < v || u * u > 6 * this.nd[c]) { this.met = c; return true } }
    }
    return false
  }
  /** Others' ways through a junction that touch mine: lane m, which begins d metres ahead (below 0: I am in it). Finds where I have to wait for someone. */
  private clash(v: number, m: number, d: number, k: number, u: number, lead: number, leadGap: number) {
    const R = this.roads, Q = R.zone, L = this.len[v], wide = this.tail[v] >= 0 ? 2.5 : this.wide[v] > 2.3 ? 1.5 : 0, from = k ? this.path[v * PATH + NOW + k - 1] : -1, end = from >= 0 ? R.end[from] : 0, signalled = end === 1 || end === 7, onRed = signalled && k > 0 && v !== this.call && this.light(from) === 2; if (onRed && this.stopped[v] !== from) return
    const top = this.pace(v, m, lead, leadGap), wait = d <= 0 ? 0 : this.still[v] > 25 ? .3 : .8, ticket = k && (end === 2 || end === 4) && this.stopped[v] === from ? this.since[v] : 0, line = Math.max(d - .5 - this.slow[v] * .8, 0), inside = d <= 0
    const bold = this.bold[v] > this.clock; let soft = FAR, hard = FAR, softBy = -1, hardBy = -1, left = false // where to wait for someone who is coming, for someone who is there
    for (let i = R.foe0[m]; i < R.foe0[m + 1]; i++) {
      const f = R.foe[i], n = this.many[f], c0 = this.coming[f]; if (!n && c0 < 0) continue; if (R.rank[i] === 9) R.look(i, m)
      const m0 = Q[i * 4], m1 = Q[i * 4 + 1], f0 = Q[i * 4 + 2], f1 = Q[i * 4 + 3], start = d + m0 - .7 - wide, out = d + m1 + L, join = R.joins[i] === 1; if (m0 === Infinity || out < 0) continue
      const rank = onRed ? 1 : R.rank[i], tIn = this.takes(u, start, top), tOut = this.takes(u, out, top); let block = 0, by = -1; const late = n > 0 && signalled && !onRed && !inside && this.over(f)
      for (let e = this.from[f], z = e + n; e < z && block < 2; e++) {
        const o = this.who[e], front = this.front[e], fat = this.tail[o] >= 0 ? 2.5 : this.wide[o] > 2.3 ? 1.2 : 0; if (o === v || this.rear[e] > f1 + .3 + fat || bold && this.v[o] < 2 && !(front > f0 && this.body(o, m))) continue; if (late && front > 1) { left = true; block = 1; by = o; break } /* from the last green, not out yet: let it clear the junction, or four of them end up nose to flank in the middle */ const seen = block; const there = front > f0 + (this.v[o] < .5 ? .4 : -.6), topF = this.pace(o, f, this.lead[o], this.leadGap[o]), t = this.takes(this.v[o], f0 - front, topF), waits = !there && this.halts(o, Math.max(f0 - front - .2, this.v[o] < .5 ? .6 : 0)), extra = join ? Math.max(0, this.v[o] - top) * (inside ? .2 : .5) : 0
        if (join) { // we end on the same lane: whoever is nearer to it goes ahead, the other falls in behind
          const mine = d + R.len[m], theirs = R.len[f] - front
          if (theirs < mine || theirs === mine && o < v) { if (start > -.5 && !there && (waits || rank < 0) || this.v[o] < .3 && this.by[o] === v && this.why[o] === YIELD && !this.body(o, m)) continue /* it waits for us */; const gap = mine - theirs - this.len[o]; if (!(u > 1.2 && u * u > 5 * Math.max(start, .1)) && (start > 0 && tIn < this.gone(o, f0 + 2 - this.rear[e], topF) + .4 || rank > 0 && !inside && gap < 4)) block = there ? 2 : 1; else { const a = this.follow(v, Math.max(gap, .3), o); if (a < this.acc) { this.acc = a; this.after = o } } if (block > seen) by = o; continue }
        }
        if (start < -1 || waits) continue
        if (there) { if (tIn < this.gone(o, f1 + .5 + fat - this.rear[e], topF) + .3 || u * u > 5 * Math.max(start, .1)) block = 2 }
        else if (rank > 0 || rank === 0 && signalled && !inside ? t < tOut + wait + extra : t < tIn + this.first(o, v) && tIn < this.gone(o, f1 + .5 - this.rear[e], topF) + .3 || t < tOut && this.v[o] * this.v[o] / 7 > f0 - front) block = 1
        if (block > seen) by = o
      }
      if (!block && start > -1 && (rank >= 0 || ticket)) for (let c = c0; c >= 0; c = this.comingN[c]) {
        const o = c / NEXT | 0, theirs = this.jd[c]; if (o === v) continue
        if (ticket && !bold && this.stopped[o] >= 0 && this.stopped[o] === this.path[o * PATH + NOW] && rank < 1) { if (this.since[o] < this.since[v] && (this.why[o] === YIELD || this.why[o] === 0 || this.why[o] === SIGN) && this.still[v] < 40) { block = 1; by = o; break } continue }
        if (rank < 0 || bold && this.v[o] < 3 || this.halts(o, theirs + f0 - .2)) continue
        const vo = this.v[o], t = this.takes(vo, theirs + f0, Math.max(vo, this.pace(o, f, -1, 0))); if (rank > 0 || u < 1 && vo > 3 ? t < tOut + wait + (join ? Math.max(0, vo - top) * (inside ? .2 : .5) : 0) : t < tIn + this.first(o, v) && t < tOut + 1) { block = 1; by = o; break }
      }
      if (!block) continue
      // where to wait: at the bar, or, turning left on green, in the middle
      if (!inside && (left || !(signalled && !onRed && R.turn[m] === 1 && m0 > 4 && !this.many[m])) && (u < 1.5 || u * u < (left ? 6 : 10) * line)) { this.stop(line, YIELD, by); return }
      if (u > 1.2 && u * u > (block > 1 ? Math.max(18 * start, 13 * start + 13) : 7 * start + 7)) continue // too late to stop, even with the nose a little too far in
      if (block > 1) { if (start < hard) { hard = start; hardBy = by } } else if (start < soft) { soft = start; softBy = by }
    }
    let at = Math.min(soft, hard), across = false; if (at === FAR) return; let by = soft < hard ? softBy : hardBy
    // not where it would stand in others' way meanwhile: further back, or, if it is there already, it goes on
    for (let again = true; again;) { again = across = false; for (let i = R.foe0[m]; i < R.foe0[m + 1]; i++) {
      const f = R.foe[i]; if (R.rank[i] === 9) R.look(i, m); if (R.rank[i] < 0 || Q[i * 4] === Infinity || !this.many[f] && this.coming[f] < 0) continue; const a = d + Q[i * 4] - .7 - wide; if (a >= at || d + Q[i * 4 + 1] + L < at) continue
      const p = R.pred0[f] < R.pred0[f + 1] ? R.pred[R.pred0[f]] : -1; if (p >= 0 && R.end[p] === 1 && this.light(p) === 2) continue; if (a < -1) across = u > 1.2; else if (a < -.4) continue; else { at = a; again = true }
    } }
    if (across && soft < hard) { at = hard; by = hardBy } if (at < FAR) this.stop(inside || at > d + 2 ? at : line, YIELD, by)
  }
  /** Is the light that leads to way f red by now? Who is still on it came with the last green. */
  private over(f: number) { const R = this.roads, p = R.pred0[f] < R.pred0[f + 1] ? R.pred[R.pred0[f]] : -1; return p >= 0 && (R.end[p] === 1 || R.end[p] === 7 && R.sig[p * 3 + 2] > 1) && this.light(p) === 2 }
  /** s that count for o against v where nobody has the right of way: the faster one goes first if it is close */
  private first(o: number, v: number) { return this.v[o] > this.v[v] || this.v[o] === this.v[v] && o < v ? .6 : -.6 }
  /** Is o's body really on lane m? */
  private body(o: number, m: number) { const R = this.roads; return R.near(m, this.fx[o], this.fz[o]) < 2 || R.near(m, this.rx[o], this.rz[o]) < 2 || R.near(m, (this.fx[o] + this.rx[o]) / 2, (this.fz[o] + this.rz[o]) / 2) < 2 }
  /** If everyone waits for someone and the last one for the first, one of them has to begin. */
  private ring(v: number) { if (this.full[v] && this.still[v] > 70 && this.still[v] % 70 < 1 && this.crowd.detour(v)) { this.full[v] = false; return } /* the street it wants to go into never empties */ let o = this.by[v]; for (let i = 0; i < 12 && o >= 0 && o !== v; i++) { if (this.bold[o] > this.clock || this.still[o] < 2) return; o = this.by[o] } if (o !== v) return; if (this.why[v] === NARROW && this.still[v] > 25) { if (this.crowd.detour(v)) return; if (this.still[v] > 45) this.squeeze[v] = this.clock + 10 } this.bold[v] = this.clock + 8 }
  /** Where to drive to pass entry e of lane l: 1.2 m from a bicycle, less (but .9) where that would lead far over the middle of the road. */
  private aside(l: number, e: number, W: number, touch: number, thin: boolean) { const at = this.off[e] - touch, most = W / 2 - this.roads.width[l] / 2 - .3; return thin ? Math.max(at - 1.2, Math.min(at - .9, most)) : at - .5 }
  /** Room to pull out round someone slow or standing at the right edge (entry e of lane l, gap metres ahead)? */
  private canPass(v: number, l: number, dist: number, gap: number, o: number, e: number, touch: number) {
    const R = this.roads, thin = this.thin[o] === 1, to = this.aside(l, e, this.wide[v], touch, thin), over = -to + this.wide[v] / 2 - R.width[l] / 2; if (R.kind[l] === 1 || to < -3) return false
    const u = this.v[v], end = dist + R.len[l] - gap; if (thin && this.v[o] > .5 && (end - 8 < (gap + this.len[v] + 4) * Math.max(u, 5) / Math.max(Math.max(u, 5) - this.v[o], 1) || gap > 0 && this.halt[v] < gap + this.len[v] + 15 + u * 3)) return false // not done before the junction, or about to stop oneself
    const next = this.path[v * PATH + NOW + 1]; if (next >= 0 && R.kind[next] === 1 && R.turn[next] === 2 && end < 45) return false // about to turn right across it
    if (over < .15) return true; if (over > 2.4 || R.end[l] && end < 24) return false
    const s = -dist, n = R.left[l]; if (n >= 0) { const by = R.len[n] - R.len[l]; for (let q = this.from[n], z = q + this.many[n]; q < z; q++) if (this.who[q] !== v && this.rear[q] - by < s + 25 && this.front[q] - by > s - this.len[v] - 6 - Math.max(0, this.v[this.who[q]] - u) * 4) return false; return true }
    const b = R.opposite(l); if (b < 0 || end < 25) return false; const need = (gap + this.len[o] + this.len[v] + 14) * (1 + 11 / Math.max(u, 5)), at = R.len[b] - s
    for (let q = this.from[b], z = q + this.many[b]; q < z; q++) if (this.front[q] > at - (v === this.call && this.v[this.who[q]] < 2 ? gap + this.len[o] + this.len[v] + 12 : need) && this.rear[q] < at + 8) return false
    return need < at || at > 60
  }
  /** How far one may lean to the left with someone beside or coming the other way. */
  private oncoming(v: number, l: number, lean: number, W: number, u: number) {
    const R = this.roads, n = R.left[l], most = Math.max(lean, Math.min(0, W / 2 - R.width[l] / 2 + .1)); if (R.kind[l] === 1) return Math.max(lean, -.5); if (R.end[l] && R.len[l] - this.s[v] < 22) return most
    if (n >= 0) { const s = this.s[v] + R.len[n] - R.len[l]; for (let e = this.from[n], z = e + this.many[n]; e < z; e++) if (this.who[e] !== v && this.front[e] > s - this.len[v] - 1 && this.rear[e] < s + 1) return most; return lean }
    const b = R.opposite(l); if (b < 0) return lean; const at = R.len[b] - this.s[v]
    for (let e = this.from[b], z = e + this.many[b]; e < z; e++) if (this.front[e] > at - 12 - 4 * u && this.rear[e] < at + this.len[v]) return most
    return lean
  }
  /** Says that vehicle v reaches crossing c in d metres, for the people who wait there. */
  private arrive(c: number, d: number, u: number) { if (this.stopIn < d - 1 || d < 0) return; const t = d / Math.max(u, .6); if (t > 20 || t >= this.eta[c]) return; if (this.eta[c] === FAR && this.nEtas < this.etas.length) this.etas[this.nEtas++] = c; this.eta[c] = t }
  // ---------------------------------------------------------------- buses
  private open(v: number, i: number) {
    const R = this.roads, w = this.w; this.done[v] = i; this.stay[v] = this.clock + 12 + 13 * chance(v * 977 + this.tick); this.out[v] = 1; this.bits[v] |= DOORS
    const W = this.base[v], dx = (this.fx[v] - this.rx[v]) / W, dz = (this.fz[v] - this.rz[v]) / W, K = KINDS[this.kind[v]], f = K.L / 2 - K.front - .9, x = this.fx[v] + dx * f - dz * (K.W / 2 + .15), z = this.fz[v] + dz * f + dx * (K.W / 2 + .15)
    w.bus.set(R.stopKey[i], { slot: v, x, y: this.fy[v], z, yaw: Math.atan2(-dx, -dz), long: this.tail[v] >= 0, since: this.time })
  }
  /** Doors shut: is there a gap to pull out into? After a while the others let it out, as the law says. */
  private canGo(v: number, l: number) {
    if (this.bits[v] & DOORS) { this.bits[v] &= ~DOORS; for (const [k, q] of this.w.bus) if (q.slot === v) this.w.bus.delete(k); this.out[v] = this.clock }
    if (this.clock - this.out[v] < 1.6) return false
    const R = this.roads, s = this.s[v] - this.len[v], pushy = this.clock - this.out[v] > 5, over = this.lean[v] > .5
    for (let e = this.from[l], z = e + this.many[l]; e < z; e++) { const o = this.who[e]; if (o === v || this.front[e] > this.s[v] + 1) continue; const g = s - this.front[e], u = this.v[o]; if (g > 0 && (!over || u < .3)) continue; if (g > -5 && u < .1 && this.clock - this.out[v] > 12) continue /* it stands half beside the bus's tail and waits for the bus: only the bus can end that */; if (g > 0 ? g < 2 + u * (pushy ? 1.4 : 3) : u > .5 || over && Math.abs(this.off[e]) < 1.5) return false }
    if (s < 0 && over) { const b = this.path[v * PATH + NOW - 1]; if (b >= 0 && this.many[b]) { const e = this.from[b] + this.many[b] - 1, o = this.who[e]; if (o !== v && R.len[b] - this.front[e] < this.v[o] * 2) return false } }
    return true
  }
  // ---------------------------------------------------------------- lanes
  /** Which way to lane n: 0 straight from l, -1 from the lane left of it, 1 from the right one, 9 not at all. */
  toward(l: number, n: number) { const R = this.roads; if (this.leads(l, n)) return 0; if (R.left[l] >= 0 && this.leads(R.left[l], n)) return -1; if (R.right[l] >= 0 && this.leads(R.right[l], n)) return 1; const a = R.left[l] < 0 ? -1 : R.left[R.left[l]], b = R.right[l] < 0 ? -1 : R.right[R.right[l]]; return a >= 0 && this.leads(a, n) ? -1 : b >= 0 && this.leads(b, n) ? 1 : 9 }
  leads(l: number, n: number) { const R = this.roads; for (let q = R.next0[l]; q < R.next0[l + 1]; q++) if (R.next[q] === n) return true; return false }
  /** Is there a stop of this bus on lane t, up to 130 m beyond s? */
  stopOn(v: number, t: number, s: number, far = 130) { const R = this.roads; for (let i = R.stop0[t]; i < R.stop0[t + 1]; i++) if (R.stopAt[i] > s - 1 && R.stopAt[i] < s + far && i !== this.done[v] && this.serves(i, this.route[v])) return true; return false }
  /** Has to change lanes for its turn, or would like to because the one in front is slow? */
  private change(v: number, l: number, lead: number, gap: number, top: number) {
    if (this.old[v] >= 0 || this.stay[v] > this.clock || this.out[v]) return; const R = this.roads, p = v * PATH + NOW, n = this.path[p + 1], left = R.len[l] - this.s[v], u = this.v[v]; if (n < 0 && this.route[v] <= 0 || R.kind[l] === 1) return
    if (this.route[v] > 0) { // its stop is on the kerb lane: over there in time, and stay there until it is done
      if (this.stopOn(v, l, this.s[v])) { this.eager[v] = -1 /* it looked for a gap before the stop came into sight */; return }
      let x = n, m = p + 1; while (x >= 0 && R.kind[x] === 1 && m < p + 5) x = this.path[++m]
      if (R.right[l] >= 0 && x >= 0 && x !== n && R.right[x] >= 0 && left < 130 && this.stopOn(v, R.right[x], 0, 70) && this.shift(v, l, R.right[l], 1, left, true)) { this.path.fill(-1, p + 1, p + PATH - NOW); this.crowd.plan(v); return } // or soon after the next junction
      for (let t = R.right[l], k = 0; t >= 0 && k < 2; t = R.right[t], k++) if (this.stopOn(v, t, this.s[v] + R.len[t] - R.len[l] + 6)) { if (this.shift(v, l, R.right[l], 1, left, true)) { this.path.fill(-1, p + 1, p + PATH - NOW); this.crowd.plan(v) } return }
    }
    if (n < 0) return; const must = this.toward(l, n); if (must === 9) { this.crowd.reroute(v); return }
    if (must) { const bus = this.route[v] > 0, t = must < 0 ? R.left[l] : R.right[l]; if (bus && (left < 9 || this.rolls[v] === l || this.still[v] > 12 && left < 14) && this.leads(t, n)) { this.slip(v, l, t, left); return } if (bus ? left < 9 || this.still[v] > 40 : left < 12 + 4 * u && !(u < 3 && left > 12 && this.still[v] < 6)) { this.crowd.reroute(v); return }
      if (left < (bus ? 170 : 110) && !this.shift(v, l, t, must, left, true) && bus) { this.eager[v] = l; if (left < 70 && t >= 0) { R.near(t, this.rx[v], this.rz[v]); this.beg[t] = v; this.begAt[t] = R.ns - 3; this.begTill[t] = this.clock + 1 } } return }
    if (this.call >= 0 && v !== this.call && R.right[l] >= 0 && R.allow[R.right[l]] & KINDS[this.kind[v]].on && this.route[v] < 0 && left > 40 && this.heed(v) > 1) { const t = R.right[l]; for (let q = R.next0[t]; q < R.next0[t + 1]; q++) if (R.next[q] >= 0 && !R.turn[R.next[q]] && this.shift(v, l, t, 1, left, true)) { this.path[p + 1] = R.next[q]; this.path.fill(-1, p + 2, p + PATH - NOW); this.crowd.plan(v); return } }
    if (lead < 0 || left < 60 || this.route[v] >= 0 || this.clock - this.changed[v] < (v === this.call ? 3 : 9) || gap > 12 + u * 2.2) return
    const slow = this.v[lead], stands = this.stay[lead] > this.clock || KINDS[this.kind[lead]].on === 8; if (slow > top * .78 && !stands || this.halt[lead] < 60 && !stands) return
    const turn = R.kind[n] === 1 ? R.turn[n] : 0; if (turn) return
    for (const d of [-1, 1]) { const t = d < 0 ? R.left[l] : R.right[l]; if (t < 0 || !(R.allow[t] & KINDS[this.kind[v]].on)) continue; let go = -1; for (let q = R.next0[t]; q < R.next0[t + 1]; q++) if (R.next[q] >= 0 && (R.kind[R.next[q]] !== 1 || !R.turn[R.next[q]])) go = R.next[q]; if (go >= 0 && this.shift(v, l, t, d, left, false, slow)) { this.path[p + 1] = go; this.path.fill(-1, p + 2, p + PATH - NOW); this.crowd.plan(v); return } }
  }
  /** a bus at the bar of a lane that its line does not go on from (its stop is at the end of a lane that only turns right): the lane on which it no longer tries to move over before the bar; is the way over the junction free (light, room behind it; looking for others too cost more than it gave: 62 jams for 20)? The lane beside from which it then went straight on, and the metres until those who let it go may follow */ private rolls = new Int32Array(SLOTS).fill(-1); private open_ = new Uint8Array(SLOTS); private slipTo = new Int32Array(SLOTS).fill(-1); private slipLeft = new Float32Array(SLOTS)
  /** Those on lane t stay at the bar for a second and let v go first. */
  private hush(v: number, t: number) { this.beg[t] = v; this.begAt[t] = this.roads.len[t] - .5; this.begTill[t] = this.clock + .9 }
  /** From the bar of lane l straight on over the junction, by the way of lane t beside it, as soon as nobody there is in the way. */
  private slip(v: number, l: number, t: number, left: number) {
    const R = this.roads, K = KINDS[this.kind[v]]; this.rolls[v] = l; if (this.eager[v] === l) this.eager[v] = -1; if (left > 2.5 || !this.open_[v] || this.v[v] > 1 || R.against[t] >= 0) return // not there yet, a red light, no room behind the junction
    if (R.near(t, this.fx[v], this.fz[v]) > 6 || R.ns < .5) return; const L = this.len[v], end = R.len[t], s = Math.min(R.ns + K.L / 2 - K.front, end - .05), off = R.nside
    for (let e = this.from[t], z = e + this.many[t]; e < z; e++) if (this.who[e] !== v && this.rear[e] <= s + 1.5 && this.front[e] > s + .8) return /* half over the bar: he goes first, and is not told to wait, or each would wait for the other */
    this.hush(v, t)
    for (let e = this.from[t], z = e + this.many[t]; e < z; e++) { const o = this.who[e], u = this.v[o]; if (o === v || this.rear[e] > s + 1.5) continue; if (u > .3 && s - L - this.front[e] < 2 + u * 3) return /* still rolling up beside it */ }
    if (end < 60) for (let q = R.pred0[t]; q < R.pred0[t + 1]; q++) { const b = R.pred[q], c = this.many[b]; if (c) { const e = this.from[b] + c - 1, o = this.who[e], u = this.v[o]; if (o !== v && u > 2 && s - L + R.len[b] - this.front[e] < 2 + u * 3) return } }
    this.old[v] = l; this.oldBy[v] = s - this.s[v]; this.cut[v] = off - this.lean[v]; const y = this.fy[v]; R.at(t, R.ns); this.cutY[v] = this.rise[v] = y - R.py; this.cutAt[v] = 0; this.cutLen[v] = 16; this.path[v * PATH + NOW] = t; this.s[v] = s; this.seg[v] = -1; this.changed[v] = this.clock; if (this.stopped[v] === l) this.stopped[v] = t; this.slipTo[v] = t; this.slipLeft[v] = L + 3
  }
  /** the lane on which a bus looks for a gap beside it; on the other side: which bus, where its back is, until when */ private eager = new Int32Array(SLOTS).fill(-1); private beg = new Int32Array(0); private begAt = new Float32Array(0); private begTill = new Float32Array(0)
  /** who has moved over in this very step: lane, metres */ private overs: number[] = []; private overAtTick = -1
  /** Moves over into lane t if there is room there. */
  private shift(v: number, l: number, t: number, d: number, left: number, must: boolean, slow = 0) {
    if (t < 0) return false; const R = this.roads, K = KINDS[this.kind[v]], u = this.v[v], over = K.L / 2 - K.front; const bus = must && this.route[v] > 0; if (u < .8 && !bus || this.s[v] < over + 1) return false; if (R.near(t, this.fx[v], this.fz[v]) > 6 || R.ns < .5) return false
    const s = R.ns + over, off = R.nside, rear = s - this.len[v]; if (s > R.len[t] - (bus ? 9 : this.len[v] > 11 ? 45 : 6)) return false; let near = FAR
    if (this.overAtTick !== this.tick) { this.overAtTick = this.tick; this.overs.length = 0 } for (let i = 0; i < this.overs.length; i += 2) if (this.overs[i] === t && Math.abs(this.overs[i + 1] - s) < 30) return false
    for (let e = this.from[t], z = e + this.many[t]; e < z; e++) { const o = this.who[e]; if (o === v) continue; const vo = this.v[o]
      if (this.front[e] >= s) { const g = this.rear[e] - s; if (g < 1.5 + u * (must ? .4 : .7) + Math.max(0, u * u - vo * vo) / 4) return false; if (!must && g < 30 && vo < slow + 1.5) return false }
      else { const g = rear - this.front[e]; near = Math.min(near, g); if (g < 1.5 + vo * (must ? .4 : .7) + Math.max(0, vo * vo - u * u) / 4) return false } }
    if (near === FAR && rear < 30) for (let q = R.pred0[t]; q < R.pred0[t + 1]; q++) { const b = R.pred[q], c = this.many[b]; if (c) { const e = this.from[b] + c - 1, vo = this.v[this.who[e]]; if (this.who[e] !== v && rear + R.len[b] - this.front[e] < 2 + vo * .7 + Math.max(0, vo * vo - u * u) / 4) return false } }
    this.overs.push(t, s)
    this.old[v] = l; this.oldBy[v] = s - this.s[v]; this.cut[v] = off - this.lean[v]; const y = this.fy[v]; R.at(t, R.ns); this.cutY[v] = this.rise[v] = y - R.py; this.cutAt[v] = 0; this.cutLen[v] = Math.min(Math.max(16, Math.min(50, u * 3.4)), Math.max(R.len[t] - s - 2, bus ? 14 : 5)); this.path[v * PATH + NOW] = t; this.s[v] = s; this.seg[v] = -1; this.changed[v] = this.clock; if (this.stopped[v] === l) this.stopped[v] = -1
    return true
  }
  // ---------------------------------------------------------------- moving
  /** What is left to go sideways of a change of lane, 1 to 0, after so many metres. */
  private curve(d: number, v: number) { const t = Math.max(0, Math.min(1, d / this.cutLen[v])); return 1 - t * t * t * (10 + t * (6 * t - 15)) }
  private move(i: number, dt: number) {
    const R = this.roads, v = this.live[i], p = v * PATH + NOW, was = this.v[v]; let u = Math.max(0, was + this.a[v] * dt); if (u < .06 && this.a[v] < .3) u = 0; if (!u && was < .3) this.a[v] = Math.max(this.a[v], -.5)
    const ds = u * dt; this.v[v] = u; this.s[v] += ds; this.way[v] = (this.way[v] + ds) % WRAP; this.still[v] = u < .2 ? this.still[v] + dt : 0; for (let c = v * NEXT; c < v * NEXT + NEXT; c++) this.jd[c] -= ds; if (this.nn[v] >= 0) this.nd[v] -= ds; if (this.halt[v] < FAR) this.halt[v] = Math.max(0, this.halt[v] - ds)
    // to the side: a change of lane runs along an S, the rest is steered gently
    if (ds > 0) {
      const w = Math.min(.4, 1.25 / Math.max(u, .5)), x = this.lean[v] - this.leanTo[v], e = Math.exp(-w * ds), c = this.leanV[v] + w * x; this.leanV[v] = (this.leanV[v] - w * c * ds) * e; this.lean[v] = this.leanTo[v] + (x + c * ds) * e
      if (this.old[v] >= 0) { this.cutAt[v] += ds; const f = this.curve(this.cutAt[v], v); this.side[v] = this.lean[v] + this.cut[v] * f; this.rise[v] = this.cutY[v] * f; if (this.cutAt[v] > this.cutLen[v] + this.len[v] * .6) this.old[v] = -1 } else this.side[v] = this.lean[v]
    }
    while (this.s[v] >= R.len[this.path[p]]) { // over the end: the next lane
      const n = this.path[p + 1]; if (n < 0 || !this.leads(this.path[p], n)) { this.crowd.reroute(v, true); if (this.path[p + 1] < 0 || !this.leads(this.path[p], this.path[p + 1])) { this.crowd.left(i); return } }
      if (!this.thin[v]) this.crowd.enters(n); const gone = R.len[this.path[p]]; this.s[v] -= gone; this.path.copyWithin(p - NOW, p - NOW + 1, p - NOW + PATH); this.path[p + PATH - NOW - 1] = -1; this.seg[v] = this.stopped[v] = -1; if (this.jn[v * NEXT] === this.path[p]) { for (let c = v * NEXT; c < v * NEXT + NEXT - 1; c++) { this.jn[c] = this.jn[c + 1]; this.jd[c] = this.jd[c + 1] } this.jn[v * NEXT + NEXT - 1] = -1 } this.nn[v] = -1; if (this.old[v] >= 0) { if (this.slipTo[v] >= 0) this.oldBy[v] -= gone /* its rear is still on the lane it stood on */; else { this.old[v] = -1; this.lean[v] = this.side[v]; this.leanV[v] = 0; this.rise[v] = 0 } } this.crowd.plan(v)
    }
    if (this.slipTo[v] >= 0) if ((this.slipLeft[v] -= ds) > 0) this.hush(v, this.slipTo[v]); else this.slipTo[v] = -1
    if (ds > 0) { this.axles(v, false, ds); const t = this.tail[v]; if (t >= 0) this.pull(v, t, ds); if (this.len[v] > 7) if (this.side[v] > .6 || this.hang[v] < 9) { const e = t < 0 ? v : t, T = KINDS[this.kind[e]], W = t < 0 ? this.base[v] : KINDS[this.kind[v]].joint![1] + T.rear, h = (T.L / 2 - T.rear) / W; R.near(this.path[p], this.rx[e] - (this.fx[e] - this.rx[e]) * h, this.rz[e] - (this.fz[e] - this.rz[e]) * h); this.hang[v] = this.side[v] > .6 || R.nside > .6 ? R.nside : 9 } }
  }
  /** For the walkers: seconds until someone comes; below 0: let him go, he has waited long enough. */
  private tell() { const g = this.w.gap, R = this.roads; g.clear(); for (let i = 0; i < this.nEtas; i++) { const c = this.etas[i]; g.set(R.crossKey[c], this.eta[c]); this.eta[c] = FAR } this.nEtas = 0; for (let i = this.lets.length; i--;) { const c = this.lets[i]; if (this.let[c] > this.clock) g.set(R.crossKey[c], -1); else { this.let[c] = 0; this.lets.splice(i, 1) } } }
  write(m: Float32Array) {
    if (this.crowd.empty) return
    for (let i = 0; i < this.n; i++) { const v = this.live[i]; this.put(m, v, KINDS[this.kind[v]].rear, this.base[v], this.v[v], this.way[v], this.bits[v]); const t = this.tail[v]; if (t >= 0) { const T = KINDS[this.kind[t]]; this.put(m, t, T.rear, KINDS[this.kind[v]].joint![1] + T.rear, this.v[v], this.way[v], this.bits[v]) } this.bits[v] &= ~FRESH }
  }
  private put(m: Float32Array, v: number, rear: number, W: number, speed: number, way: number, bits: number) {
    const dx = (this.fx[v] - this.rx[v]) / W, dz = (this.fz[v] - this.rz[v]) / W, dy = (this.fy[v] - this.ry[v]) / W, o = v * MOVE; m[o + X] = this.rx[v] + dx * rear; m[o + Y] = this.ry[v] + dy * rear; m[o + Z] = this.rz[v] + dz * rear; m[o + YAW] = Math.atan2(-dx, -dz); m[o + PITCH] = Math.asin(Math.max(-.4, Math.min(.4, dy))); m[o + SPEED] = speed; m[o + WAY] = way; m[o + BITS] = bits
  }
}
export function traffic(w: World): Part & { signs?: string[]; sim: Sim } {
  const sim = new Sim(w); let dirty = false
  return { sim, look: sim.look, get news() { return sim.news }, set news(x) { sim.news = x }, get count() { return sim.slots.count }, get signs() { return sim.signs }, set signs(x) { sim.signs = x }, changed() { dirty = true }, step(dt) { if (dirty && sim.begin()) dirty = false; sim.step(dt) }, write(out) { sim.write(out) } }
}

