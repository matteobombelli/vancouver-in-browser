import { BORN, FRESH, LOOK, MOVE, MORE, POSE, SEED, SLOTS, STEP, WHAT, WRAP } from '../state'
import { busy, signal, type Rhythm } from '../../../core/pace'
import { CAR, chance, FOLK, parts, ROWS, Slots, type Part, type World } from './world'
import { Around, onLane, unbarred, meets, CROSSING, FIELDS, P, PATH, PIER, BEACH, SEAWALL, SQUARE, SIDEWALK, STAIRS, TRAIL, Ways, sharp, sortOf } from './walkers-net'
import { begin, Crowd, other, OUT, SIDE, solve, wall } from './walkers-steer'
import { act, body, CHILD, GEARS, HOUND, party, pastime, SKY, type Party } from './walkers-who'
/** The people and their dogs.
 *
 *  FOR WHOEVER DRAWS THEM (layers/people.ts says the same from the other side): X, Z = the point between the feet, Y = the ground under them, YAW = where the chest faces, SPEED = metres a second along YAW, WAY = metres covered,
 *  PITCH = how the ground climbs along YAW. SEATED: SPEED = 0 and PITCH .25 to 1.2 = height of the seat, Y = the seat's SURFACE; act, Y and PITCH change in one step, X and Z glide to the seat within half a second.
 *  Sitting on the ground and lying: Y = the ground. A dog's MORE = its owner's slot, the owner's MORE = 'dog on leash'.
 *
 *  Everyone belongs to a party (most of one). Its first member, the lead, plans the way a few stretches ahead along the shortest path to one of some two dozen places people are going to (Around.far); the others follow the same list
 *  beside him. Having walked long enough, a party goes in at a door on its way, sits down, or waits for a bus: seen from outside, that was where it was going all along.
 *
 *  Rain and snow (Now): fewer people (`dryer`), benches and parks empty (`share`), umbrellas come out one after another (`brollies`), some wait at a shop front (`halt`). Vehicles on or before crossings (`w.cars`): nobody steps out before one that can't stop or while one stands right across (`bold`), one walks round those that stand from a few steps before the crossing until a few after it (`round`), who waits at the kerb steps back from their sides (`flank`), and nobody stays on a crossing without getting on (`getOn`): every wait of a person ends by the clock, never by something that somebody else must do first, or the two wait for each other for ever. */
const N = SLOTS, FREE = 0, WALK = 1, /** straight to a point off the ways */ LEG = 2, STAY = 3, DOG = 4
const /** what a leg ends with */ IN = 1, JOIN = 2, TAKE = 3, BOARD = 4, HALT = 5, /** why someone stays */ PLACE = 1, PAUSE = 2, VIEW = 3, /** goals */ DOOR = 1, SPOT = 2
const /** crossing pieces shorter than this are bits of a longer one: their signal says nothing */ STUB = 2, REACH = 450, NEAR = 250, MOST = 1500, RING = 16, ROW_ = ROWS - 1, BLOCK = 64, BLOCKS = 17, RHYTHM: Rhythm[] = ['walk', 'leisure', 'evening']
const A = { walk: act('walk'), run: act('run'), stand: act('stand'), phone: act('phone'), talk: act('talk'), listen: act('listen'), sit: act('sit'), push: act('push'), lead: act('lead dog'), look: act('point'), sniff: act('crouch'), lie: act('lie'), carry: act('carry'), lean: act('lean') }, /** nobody does this with a bag or cup */ LIVELY = [act('throw'), act('kick'), act('jump'), act('swing'), act('dance'), act('stretch')]
/** Where people wait at one end of a crossing: places in rows behind the kerb. */
interface Kerb { way: Int32Array; x: Float32Array; y: Float32Array; z: Float32Array; yaw: number; who: Int32Array; /** how many wait */ n: number }
interface Stop { tile: number; spots: number[]; x: number; z: number }
export interface Walkers extends Part { /** for the checks: what each slot is doing */ see(i: number): { mode: number; why: number; way: number; dir: number; u: number; o: number; lead: number; hold: number; x: number; z: number; /** the stretches planned from here on */ plan: string }; ways: (Ways | undefined)[]; wanted(): number; crossings: { tile: number; row: number; slot: number; walk: boolean; guard: number }[] }
const turnTo = (a: number, b: number) => { let d = (b - a) % (2 * Math.PI); if (d > Math.PI) d -= 2 * Math.PI; else if (d < -Math.PI) d += 2 * Math.PI; return d }
const clamp = (v: number, a: number, b: number) => v < a ? a : v > b ? b : v
/** ms a step may take for filling a place with people and for warming it up: the rest comes with the next step. The checks take them away (run.ts), or no two runs would be the same. */
export const SPARE = { fill: 5, warm: 9 }
export function walkers(w: World): Walkers {
  const look = new Float32Array(N * LOOK); for (let i = 0; i < N; i++) look[i * LOOK + WHAT] = -1
  const slots = new Slots(N), f = () => new Float32Array(N + 1), b = () => new Uint8Array(N + 1), n4 = () => new Int32Array(N + 1)
  const mode = b(), why = b(), x = f(), y = f(), z = f(), yaw = f(), vx = f(), vz = f(), speed = f(), way = f(), climb = f(), pace = f(), rad = f(), what = b(), more = b(), fresh = b(), seed = n4()
  // the party: its lead's slot, one's number in it; the lead's: how many, the planned stretches (a ring), the field it follows, metres to go before a goal is wanted, the goal and in which stretch of the ring it lies
  const lead = n4(), rank = b(), size = b(), ringW = new Int32Array(N * RING), ringD = new Int8Array(N * RING), planned = n4(), field = b(), sort = b(), trip = f(), goal = b(), goalAt = n4(), dog = n4().fill(-1), blind = b(), /** no room to walk side by side */ file = b()
  // where on the way: number in the ring, metres along it in one's own direction, metres to the right of its line, point of the line (to search from), one's favourite line across the band 0 left .. 1 right
  const at = n4(), u = f(), o = f(), seg = n4(), line_ = f(), aim = n4(), aimU = f(), /** tile of the spot or door one is going to or at */ aimT = n4()
  const tx = f(), ty = f(), tz = f(), y0 = f(), d0 = f(), timer = f(), face = f(), pose = b(), seat = f(), stuck = f(), hold = n4(), place = n4(), react = f(), /** where one wants to go, without jumps */ goX = f(), goZ = f(), /** how many come towards one */ facing = b(), /** 1 = waits on the crossing beside a vehicle, not before it: it may drive on */ aside = b(), /** for how many seconds one has kept to the very edge of a back lane because a vehicle comes */ yields = new Float32Array(N), /** 1 = at a crossing with a vehicle a few steps away: the dog keeps to heel */ nigh = b()
  const ways: (Ways | undefined)[] = [], around = new Around(ways, w.walks), crowd = new Crowd(N + 1), kerbs: (Kerb | undefined)[] = [], kerbOf = new Map<number, number>(), stops: Stop[] = [], buses = new Map<number, { stop: number; off: number; next: number; back: number; on: number }>()
  let want = new Float32Array(0), full: Uint8Array[] = [], dirty = true, step = 0, bx = 1e9, bz = 1e9, wantAll = 0, wantHour = -1, wantRange = 1, /** 0 dry .. 1 rain or snow; 0 .. 1 a downpour */ fall = 0, pour = 0, wantFall = 0, /** crossings whose places to wait are worked out, while starting */ sorted = 0, scale = 1, time = 0, hour = 12, dt = .1, userX = 0, userZ = 0, lastX = 1e9, lastZ = 1e9, /** a start or a jump, spread over some fifteen steps: 1 waits for tiles, 2 works out the ways to the goals, 3 puts people where one looks, 4 lets them live 24 s unseen; 0 = all is well */ stage = 1, warm = 0, /** there are stretches still to fill */ unfilled = true
  const wantB = new Float32Array(BLOCKS * BLOCKS), haveB = new Float32Array(BLOCKS * BLOCKS), excess = new Float32Array(BLOCKS * BLOCKS), blockOf: { list: Int32Array; from: Int32Array } = { list: new Int32Array(0), from: new Int32Array(BLOCKS * BLOCKS + 1) }
  let spotT = new Int32Array(0), spotI = new Int32Array(0), spotTurn = 0, state = 20261224
  const rand = () => { state ^= state << 13; state ^= state >>> 17; state ^= state << 5; return (state >>> 0) / 4294967296 }
  const crossings: Walkers['crossings'] = []
  const self: Walkers = { look, news: true, count: 0, ways, crossings, wanted: () => wantAll, changed() { dirty = true }, step: tick, write, see: i => { const l = lead[i], r = l * RING + (at[i] & RING - 1); return { mode: mode[i], why: why[i], way: ringW[r], dir: ringD[r], u: u[i], o: o[i], lead: l, hold: hold[i], x: x[i], z: z[i], plan: Array.from({ length: clamp(planned[l] - at[i], 0, RING) }, (_, k) => (ringW[l * RING + (at[i] + k & RING - 1)] & ROW_) * ringD[l * RING + (at[i] + k & RING - 1)]).join(' ') + (goal[l] ? ` goal ${goal[l]}` : '') } } }

  // ---------------------------------------------------------------- how far, how visible
  const far = (px: number, py: number, pz: number) => { const [ex, ey, ez] = w.now.eye, a = px - ex, c = py - ey, d = pz - ez; return Math.sqrt(a * a + c * c + d * d) }
  /** Could it be seen from the camera (walls apart), closer than NEAR? */
  const open = (px: number, py: number, pz: number) => { const e = w.now.eye, g = w.now.gaze, a = px - e[0], c = py + 1 - e[1], d = pz - e[2], l = Math.sqrt(a * a + c * c + d * d); return l < NEAR + 5 && (l < 25 || a * g[0] + c * g[1] + d * g[2] > .3 * l) }

  // ---------------------------------------------------------------- coming and going
  function put(px: number, py: number, pz: number, a: number, kind: number, g: number, born: number) {
    const i = slots.take(); if (i < 0) return -1
    x[i] = px; y[i] = py; z[i] = pz; yaw[i] = a; vx[i] = vz[i] = speed[i] = way[i] = climb[i] = stuck[i] = timer[i] = react[i] = seat[i] = o[i] = u[i] = goX[i] = goZ[i] = 0; fresh[i] = 1; what[i] = kind; more[i] = g; seed[i] = rand() * 65536 | 0; rad[i] = .3; line_[i] = .5
    mode[i] = STAY; why[i] = 0; lead[i] = i; rank[i] = 0; size[i] = 1; goal[i] = 0; dog[i] = -1; hold[i] = 0; aim[i] = -1; at[i] = planned[i] = 0; blind[i] = 0; pose[i] = A.stand
    const k = i * LOOK; look[k + WHAT] = stage ? -1 : kind; look[k + SEED] = seed[i]; look[k + MORE] = g; look[k + BORN] = born; self.news = true; return i
  }
  /** Out of the world; a party goes on without its lead. */
  function gone(i: number) {
    if (hold[i]) unhold(i)
    if (aim[i] >= 0 && (mode[i] === STAY && why[i] === PLACE || mode[i] === LEG && why[i] === TAKE || goal[lead[i]] === SPOT)) { const W = ways[aimT[i]]; if (W && W.taken[aim[i]] === i) W.taken[aim[i]] = -1 }
    if (dog[i] >= 0) { const d = dog[i]; dog[i] = -1; free(d) }
    if (lead[i] === i && size[i] > 1) { let l = -1, r = 0; for (let j = 0; j < slots.top; j++) if (j !== i && mode[j] && mode[j] !== DOG && lead[j] === i) { if (l < 0) { l = j; heir(i, l) } lead[j] = l; rank[j] = r++ } if (l >= 0) size[l] = r }
    else if (lead[i] !== i) apart(i)
    free(i)
  }
  const free = (i: number) => { mode[i] = FREE; look[i * LOOK + WHAT] = -1; self.news = true; slots.give(i) }
  /** l takes over the plan of i. */
  function heir(i: number, l: number) { for (let k = 0; k < RING; k++) { ringW[l * RING + k] = ringW[i * RING + k]; ringD[l * RING + k] = ringD[i * RING + k] } planned[l] = planned[i]; field[l] = field[i]; sort[l] = sort[i]; trip[l] = trip[i]; goal[l] = goal[i]; goalAt[l] = goalAt[i]; blind[l] = blind[i]; size[l] = 1 }
  /** Goes on alone. */
  function apart(i: number) { const l = lead[i]; if (l === i) return; heir(l, i); lead[i] = i; size[l]--; let r = 1; for (let j = 0; j < slots.top; j++) if (j !== l && mode[j] && mode[j] !== DOG && lead[j] === l) rank[j] = r++; rank[i] = 0 }
  /** A new party on stretch `row`, s metres along in direction d, or inside door / spot; `born`: city time, long ago for those that have been here all the time. -> its lead, -1 = no room */
  function come(W: Ways, row: number, s: number, d: number, born: number, from: number, who?: Party) {
    const kind = W.kind[row], c = W.crowd[row] / 5, p = who ?? party(rand, kind, c, hour, from >= 0 && W.doorKind[from] === 0); if (slots.count + p.who.length + +p.dog >= N - 8) return -1; let l = -1
    const L = W.local[row], jog = p.who[0].pace > 2.1; if (L >= 0 && kind !== PIER && kind !== BEACH) { const e = 2 * L + (d > 0 ? 1 : 0), { adj0 } = around; const A = around.far[0], B = around.far[7]; if (adj0[e] === adj0[e + 1] && adj0[e ^ 1] !== adj0[(e ^ 1) + 1] || Math.min(A[e], B[e]) > 9e8 && Math.min(A[e ^ 1], B[e ^ 1]) < 9e8) d = -d } // not towards a dead end
    for (let k = 0; k < p.who.length; k++) {
      const q = p.who[k]; let px: number, py: number, pz: number, a: number
      if (from >= 0) { // through a door, one after another
        W.where(row, W.doorAt[from]); const hx = W.doorX[from] - P.x, hz = W.doorZ[from] - P.z, h = Math.sqrt(hx * hx + hz * hz) || 1, back = .7 + .8 * k; px = W.doorX[from] + hx / h * back; pz = W.doorZ[from] + hz / h * back; py = W.doorY[from]; a = Math.atan2(hx, hz)
      } else {
        const wide = W.right[row] - W.left[row], v1 = line(W, row, d), v = W.road[row] ? -W.left[row] > W.right[row] === d > 0 ? .07 : .93 : v1, off = d > 0 ? W.left[row] + v * wide : W.right[row] - v * wide, side = k === 0 ? 0 : k === 1 ? .72 : k === 2 ? 0 : .72, S = clamp(s - (k > 1 ? 1 : 0) * d, .1, W.len[row] - .1)
        W.room(row, S, S); const oo = clamp(off + side * d, P.l, P.r); W.beside(row, S, oo); px = P.x; pz = P.z; py = P.y; put0 = P.seg; a = Math.atan2(-P.hx * d, -P.hz * d)
        if (!clear(px, pz, .75)) { if (k) continue; return -1 }
      }
      const i = put(px, py, pz, a, q.what, q.gear, born); if (i < 0) break
      pace[i] = q.pace; rad[i] = q.r; if (l < 0) { l = i; size[i] = 0; sort[i] = p.sort; line_[i] = v0; field[i] = p.sort === 0 ? rand() * 14 | 0 : p.sort === 1 ? 14 + (rand() * 6 | 0) : 20 + (rand() * 6 | 0); trip[i] = jog ? 600 + 1500 * rand() : 60 + 420 * rand() * rand() + (sort[i] === 1 ? 300 : 0) }
      lead[i] = l; rank[i] = size[l]++; line_[i] = line_[l]; at[i] = 0; u[i] = d > 0 ? s : W.len[row] - s
      if (from >= 0) { mode[i] = LEG; why[i] = JOIN; join(i, W, row, W.doorAt[from], d) } else { mode[i] = WALK; seg[i] = put0; vx[i] = -Math.sin(a) * q.pace; vz[i] = -Math.cos(a) * q.pace; speed[i] = q.pace; way[i] = rand() * 8; locate(i, W, row, d) }
      note(px, pz)
    }
    if (l < 0) return -1
    for (let j = 0, m = 9; j < p.who.length; j++) m = Math.min(m, pace[l] = Math.min(pace[l], m, p.who[j].pace))
    ringW[l * RING] = W.tile.no * ROWS + row; ringD[l * RING] = d; planned[l] = 1; if (L >= 0) better(l, L, d)
    if (p.dog) { const a = yaw[l], g = put(x[l] - Math.cos(a) * .6 - Math.sin(a) * .3, y[l], z[l] + Math.sin(a) * .6 - Math.cos(a) * .3, a, HOUND, 0, born); if (g >= 0) { mode[g] = DOG; lead[g] = l; dog[l] = g; rad[g] = .2; pace[g] = 1.3; look[g * LOOK + MORE] = l } }
    return l
  }
  let v0 = .5, put0 = -1
  /** The line across the band that someone likes: to the right where it is busy, anywhere where it is not. */
  function line(W: Ways, row: number, _d: number) { const full = Math.min(W.crowd[row] / 5 * busy(RHYTHM[W.rhythm[row]] ?? 'walk', hour) / 40, 1); return v0 = full * (.52 + .46 * rand()) + (1 - full) * (.25 + .7 * rand()) }
  // those just put down, so that nobody is put on top of another before the crowd is sorted again
  const newX: number[] = [], newZ: number[] = [], note = (a: number, c: number) => { newX.push(a); newZ.push(c) }
  function clear(px: number, pz: number, r: number) {
    for (let k = newX.length - 1; k >= 0; k--) { const a = newX[k] - px, c = newZ[k] - pz; if (a * a + c * c < r * r) return false }
    const c = crowd.of(px, pz); for (let j = -SIDE; j <= SIDE; j += SIDE) for (let k = crowd.start[c + j - 1], e = crowd.start[c + j + 2]; k < e; k++) { const a = crowd.x[k] - px, q = crowd.z[k] - pz; if (a * a + q * q < r * r) return false }
    return true
  }
  const alone = (i: number) => { const c = crowd.of(x[i], z[i]); for (let j = -SIDE; j <= SIDE; j += SIDE) for (let k = crowd.start[c + j - 1], e = crowd.start[c + j + 2]; k < e; k++) { const a = crowd.x[k] - x[i], q = crowd.z[k] - z[i], o = crowd.id[k]; if (a * a + q * q < 1.4 && (o === N || lead[o] !== lead[i])) return false } return true }
  /** Leg from where one is to the way beside s, a step on in direction d. */
  function join(i: number, W: Ways, row: number, s: number, d: number) {
    const t = clamp(s + d * (.3 + .4 * rand()), .05, W.len[row] - .05), k = rank[i], v = line_[i]; W.room(row, t, t + d); const l = P.l, r = P.r, wide = r - l, off = clamp((d > 0 ? l + v * wide : r - v * wide) + (k === 1 || k === 3 ? .72 * d : 0), l, r); W.beside(row, t, off); leg(i, P.x, P.y, P.z, JOIN); u[i] = d > 0 ? t : W.len[row] - t; seg[i] = P.seg
  }
  function leg(i: number, px: number, py: number, pz: number, then: number) { mode[i] = LEG; why[i] = then; tx[i] = px; ty[i] = py; tz[i] = pz; y0[i] = y[i]; const a = px - x[i], c = pz - z[i]; d0[i] = Math.sqrt(a * a + c * c) + .01; timer[i] = 0; seat[i] = 0; pose[i] = A.stand }

  // ---------------------------------------------------------------- choosing the way
  /** Turns the field over until one leads on from here. */
  function better(l: number, L: number, d: number) {
    const lo = sort[l] === 0 ? 0 : sort[l] === 1 ? 14 : 20, n = sort[l] === 0 ? 14 : 6, e = 2 * L + (d > 0 ? 1 : 0); let best = -1, c = 1e8
    for (let k = 0; k < n; k++) { const g = lo + k, D = around.far[g]; if (!D || around.root[g] === L) continue; const v = D[e], t = Math.abs(v - 260) * (.5 + rand()) + (v > D[e ^ 1] + 5 ? 400 : 0) + bends(D, e); if (v < 1e8 && t < c) { c = t; best = g } }
    if (best >= 0) field[l] = best
  }
  /** What the sharp turns on the next few stretches count for. */
  function bends(D: Float32Array, e: number) {
    const { adj0, adj, hx, hz } = around; let sum = 0; for (let n = 0; n < 4; n++) { let q = -1, c = 1e8; for (let a = adj0[e]; a < adj0[e + 1]; a++) { const u = adj[a], v = D[u ^ 1] + around.cost[0][u >> 1]; if (u >> 1 !== e >> 1 && v < c) { c = v; q = u } } if (q < 0) break; sum += sharp(hx[e] * hx[q] + hz[e] * hz[q]) * 2; e = q ^ 1 }
    return sum
  }
  /** Adds a stretch to the plan. -> false at a dead end */
  function further(l: number) {
    const k = l * RING + (planned[l] - 1 & RING - 1), v = ringW[k], d = ringD[k], W = ways[v >>> 22]; if (!W) return false; const L = W.local[v & ROW_]; if (L < 0) return false
    const e = 2 * L + (d > 0 ? 1 : 0), { adj0, adj } = around; if (around.root[field[l]] === L || around.far[field[l]][e] > around.far[field[l]][e ^ 1] + 5) better(l, L, d) // there, or people have thought of another goal and it lies behind
    const D = around.far[field[l]], root = around.root[field[l]], cost = around.cost[sort[l]]; let best = -1, least = 1e30
    for (let a = adj0[e]; a < adj0[e + 1]; a++) {
      const q = adj[a], j = q >> 1; if (j === L) continue; if (cost[j] > 9e7) continue
      let c = cost[j] * (.85 + .3 * chance(seed[l] * 7919 + around.tile[j] * 65537 + around.row[j])) + (j === root ? 0 : Math.min(D[q ^ 1], 1e6)); if (c >= 1e6) c = 1e6 + 1e4 * rand() / (around.dense[j] + .05)
      const id = around.tile[j] * ROWS + around.row[j]; for (let m = Math.max(planned[l] - 9, 0); m < planned[l]; m++) if (ringW[l * RING + (m & RING - 1)] === id) c += 150
      c += sharp(around.hx[e] * around.hx[q] + around.hz[e] * around.hz[q]) // nearly back where one came from
      if (around.kind[j] === CROSSING) { const X = ways[around.tile[j]]!, r = around.row[j]; if (closed(X, r) || w.nCars && bold(X, r) === 2) c += 80 /* closed or blocked just now */; else if (X.guard[r] === 1 && left(X, r) > 0) c -= 14; else { const K = kerbs[kerbOf.get((X.tile.no * ROWS + r) * 2 + (q & 1)) ?? -1]; if (K && K.n > 6 && K.n > K.who.length * .8) c += 60 /* no room left to wait there */ } }
      if (c < least) { least = c; best = q }
    }
    if (best < 0) return false
    const j = best >> 1, m = l * RING + (planned[l]++ & RING - 1); ringW[m] = around.tile[j] * ROWS + around.row[j]; ringD[m] = best & 1 ? -1 : 1; if (!goal[l]) consider(l, planned[l] - 1); return true
  }
  /** Is there anything on the stretch just planned that this party wants? */
  function consider(l: number, k: number) {
    const v = ringW[l * RING + (k & RING - 1)], d = ringD[l * RING + (k & RING - 1)], W = ways[v >>> 22]!, r = v & ROW_, L = W.local[r], kind = W.kind[r]; if (kind === CROSSING || L < 0) return
    const more = excess[block(around.x[L], around.z[L])], tired = trip[l] < 0, len = W.len[r], jog = pace[l] > 2.1, from = k === at[l] ? u[l] + 3 : 1
    // a place to sit, a bus to catch
    const s0 = W.spot0[r], s1 = W.spot0[r + 1]
    if (s1 > s0 && !jog && !(sort[l] === 2 && kind !== SIDEWALK) && more < 3) for (let t = 0; t < 3; t++) {
      const s = W.spots[s0 + (rand() * (s1 - s0) | 0)], su = d > 0 ? W.spotAt[s] : len - W.spotAt[s]; if (W.taken[s] >= 0 || W.spotUse[s] > 1 || su < from || !filled(W, s) || rand() > (tired ? .9 : .4)) continue
      // room for all of them?
      const m = size[l]; let got = 0; for (let q = s0; q < s1 && got < m; q++) { const e = W.spots[q], a = W.spotX[e] - W.spotX[s], c = W.spotZ[e] - W.spotZ[s]; if (W.taken[e] < 0 && W.spotUse[e] === W.spotUse[s] && a * a + c * c < 9 && (d > 0 ? W.spotAt[e] : len - W.spotAt[e]) > from) picks[got++] = e }
      if (got < m) continue
      got = 0; for (let j = 0; j < slots.top; j++) if (mode[j] && mode[j] !== DOG && lead[j] === l) { const e = picks[got++]; if (e === undefined || got > m) break; aim[j] = e; aimT[j] = W.tile.no; aimU[j] = d > 0 ? W.spotAt[e] : len - W.spotAt[e]; W.taken[e] = j }
      goal[l] = SPOT; goalAt[l] = k; return
    }
    const a = W.door0[r], z1 = W.door0[r + 1]
    if (z1 > a && rand() < (tired ? .5 + .2 * more : .012 + .25 * more) * (jog && !tired ? .2 : 1)) { const e = W.doors[a + (rand() * (z1 - a) | 0)], du = d > 0 ? W.doorAt[e] : len - W.doorAt[e]; if (du > from && (more > 1 || fits(W.doorKind[e], false)) && unbarred(W, r, e, false, w.roads)) enter(l, k, W, e, du) }
  }
  const picks: number[] = [0, 0, 0, 0]
  function enter(l: number, k: number, W: Ways, e: number, du: number) { goal[l] = DOOR; goalAt[l] = k; for (let j = 0; j < slots.top; j++) if (mode[j] && mode[j] !== DOG && lead[j] === l) { aim[j] = e; aimT[j] = W.tile.no; aimU[j] = du } }
  /** Back the way one came: only where the way ends. */
  function back(l: number) {
    const k = l * RING + (at[l] & RING - 1), v = ringW[k], d = -ringD[k], W = ways[v >>> 22]; if (!W) return; for (let j = 0; j < slots.top; j++) if (mode[j] && mode[j] !== DOG && lead[j] === l && j !== l && at[j] !== at[l]) apart(j)
    for (let j = 0; j < slots.top; j++) if (mode[j] && mode[j] !== DOG && lead[j] === l) { at[j] = 0; u[j] = W.len[v & ROW_] - u[j]; o[j] = -o[j]; if (mode[j] === STAY && why[j] !== PLACE) mode[j] = WALK; if (hold[j]) unhold(j) }
    ringW[l * RING] = v; ringD[l * RING] = d; planned[l] = 1; goal[l] = blind[l] = 0; const L = W.local[v & ROW_]; if (L >= 0) better(l, L, d)
  }

  /** Does one use a door of that kind (0 shop, 1 main door, 2 home) at this hour? */
  const fits = (k: number, out: boolean) => rand() < (k === 0 ? hour > 9 && hour < 21 ? 1 : hour > 7 && hour < 23.5 ? .3 : .04 : k === 1 ? .5 : (out ? hour > 6.5 && hour < 10 : hour > 16 && hour < 22) ? .9 : .35)

  // ---------------------------------------------------------------- crossings
  /** At a signal: s left in which one may cross, if people may start now; else 0. The other traffic gets green a second after. */
  function left(W: Ways, r: number) { const s = signal(time, W.sig[3 * r], W.sig[3 * r + 1], W.sig[3 * r + 2]); return s.walk ? s.left + 4 : 0 }
  /** s until the traffic one crosses gets green, whatever the hand shows. */
  function until(W: Ways, r: number) { const s = signal(time, W.sig[3 * r], W.sig[3 * r + 1], W.sig[3 * r + 2]); return s.light === 'green' ? s.left + 4 : s.light === 'amber' ? s.left + 1 : 0 }
  /** May i start over the crossing (number q in the plan) whose kerb is `dist` metres ahead? Crossings that follow one another without a stop between are one. */
  function may(i: number, q: number, dist: number) {
    const l = lead[i], v = pace[l]; across = false
    for (let len = dist; q < planned[l]; q++) {
      const c = ringW[l * RING + (q & RING - 1)], W = ways[c >>> 22]!, r = c & ROW_, g = W.guard[r]; if (W.kind[r] !== CROSSING) break; if (W.len[r] < STUB) continue; const from = len; len += W.len[r]; if (clearing.size && closed(W, r)) { across = true; return false } if (w.nCars) { const no = bold(W, r); if (no === 1 || no && !(g === 2 && W.len[r] < 9 && react[i] > 5) /* at a lane mouth one goes the long way round after a while; elsewhere two crowds would meet in the gap between two vehicles and never get out */) { across = no === 2; return false } }
      if (g === 1) { if (left(W, r) <= len / (v * 1.25)) return false; continue }
      const gap = w.gap.get(W.tile.no * ROWS + r); if (gap !== undefined && gap < 0) { across = true; return false } /* a vehicle that has waited long: it goes first */ if (gap !== undefined && (g === 0 ? gap <= Math.max(6, len / v + 1) : gap <= 3.5 + from / v)) return false
    }
    return true
  }
  /** In a back lane: does a vehicle come towards this person, from before or behind? */
  function comes(i: number) { const C = w.cars; for (let k = 0, n = w.nCars * CAR; k < n; k += CAR) if (C[k + 5] > .4) { const dx = x[i] - C[k], dz = z[i] - C[k + 1], s = Math.sin(C[k + 2]), c = Math.cos(C[k + 2]), a = -dx * s - dz * c, b = dx * c - dz * s; if (a > -C[k + 3] - .5 && a < C[k + 3] + 15 && Math.abs(b) < C[k + 4] + 1.8) return true } return false }
  /** Somebody on a roadway, for those who drive: the nearest to the eye first. */
  function street(i: number) {
    if (dt !== STEP) return; const F = w.folk, q = far2(x[i], z[i]); let k = Math.min(nFolk, MANY - 1); if (nFolk === MANY && folkD[k] <= q) return
    for (; k > 0 && folkD[k - 1] > q; k--) { folkD[k] = folkD[k - 1]; for (let j = 0; j < FOLK; j++) F[k * FOLK + j] = F[(k - 1) * FOLK + j] } folkD[k] = q; k *= FOLK; F[k] = x[i]; F[k + 1] = z[i]; F[k + 2] = vx[i]; F[k + 3] = vz[i]; if (nFolk < MANY) nFolk++
  }
  const MANY = w.folk.length / FOLK, folkD = new Float32Array(MANY); let nFolk = 0
  /** may() said no because a vehicle stands across the crossing. The traffic must not hear of those who wait for that, or the vehicle would wait for them and they for it */ let across = false
  /** 1 = a vehicle drives over this crossing or is too close to it to stop, 2 = one stands across it, with more than 2 m to walk round either end, 0 = the way is free. */
  function bold(W: Ways, r: number) {
    let no = 0; const C = w.cars, a = W.first[r], b = W.first[r + 1] - 1, ax = W.x[a], az = W.z[a], bx = W.x[b] - ax, bz = W.z[b] - az, L = Math.sqrt(bx * bx + bz * bz) || 1
    for (let k = 0, n = w.nCars * CAR; k < n; k += CAR) {
      const v = C[k + 5], dx = ax - C[k], dz = az - C[k + 1]; if (dx * dx + dz * dz > 2500) continue
      const fx = -Math.sin(C[k + 2]), fz = -Math.cos(C[k + 2]), den = fx * bz - fz * bx; if (Math.abs(den) < .3 * L) continue
      const s = (dx * bz - dz * bx) / den, t = (dx * fz - dz * fx) / den; if (t < -.08 || t > 1.08) continue // s: metres from its middle to the line of the crossing
      if (v < .4) { if (Math.abs(s) < C[k + 3] - 2) return 2; continue }
      const front = s - C[k + 3] - 1.3; if (front < Math.min(v * v / 6 + .3, 6) /* farther off `gap` knows better: it may stop or turn off */ && s + C[k + 3] + 1.3 > 0) no = 1
    }
    return no
  }
  /** Crossings that are being cleared -> step in which that began */ const clearing = new Map<number, number>(), /** how many are stuck on a crossing */ jam = new Map<number, number>(), /** step in which one was sent off a crossing */ sent = new Int32Array(N).fill(-999), /** where one was when one had last got a metre on, */ markX = f(), markZ = f(), /** and for how many seconds one has not since */ idle = f(), /** s one has waited at the kerb because may() said `across` */ shut = f()
  /** Nobody stays on a crossing without getting on, or people and vehicles wait for each other for ever: who has not got a metre on in 10 s turns round. Where more than 2 have not in 8 s (two crowds in the gap between two vehicles) the crossing is cleared: each goes to the nearer kerb, so that nobody comes towards anybody any more, and for 15 s nobody steps onto it (`may`): time for half a crossing and for the vehicles to set off. That ends by the clock, not when the crossing is empty: with the corner full of people who wait for it, the last ones never get off. */
  const closed = (W: Ways, r: number) => step - (clearing.get(W.tile.no * ROWS + r) ?? -999) < 150
  function getOn(i: number, W: Ways, r: number) {
    const a = x[i] - markX[i], c = z[i] - markZ[i]; if (hold[i] || a * a + c * c > 1) { markX[i] = x[i]; markZ[i] = z[i]; idle[i] = 0 } else idle[i] += dt
    const k = W.tile.no * ROWS + r, l = lead[i], half = W.len[r] / 2, open = !closed(W, r); if (idle[i] > 8) jam.set(k, (jam.get(k) ?? 0) + 1)
    if (!open && step - sent[i] > 300) { sent[i] = step; idle[i] = stuck[i] = 0; if (u[i] > half || l !== i && at[l] === at[i] && u[l] <= half /* the lead turns them all */) return } else if (idle[i] > 10) idle[i] = stuck[i] = 0; else return
    if (l !== i) apart(i); else if (size[i] > 1 && !open) for (let j = 0; j < slots.top; j++) if (j !== i && mode[j] && mode[j] !== DOG && lead[j] === i && at[j] === at[i] && u[j] > half) apart(j)
    back(i)
  }
  const GO = { x: 0, z: 0 }, /** sides of vehicles close by: direction to them, how fast one may go there */ SIDES = new Float32Array(9); let sides = 0
  /** On a crossing, and a few steps before and behind it, among vehicles: goes round one that stands in the way (changes GO), waits if that is too far. -> how far outside the crossing one may step */
  function round(i: number, v: number) {
    const C = w.cars, X = x[i], Z = z[i], ux = GO.x / v, uz = GO.z / v, most = 3 + 1.5 * Math.min(Math.max(stuck[i], idle[i]), 6) /* a car that waits for me while I wait for it: then the long way round */; let loose = 0, before = false; sides = 0
    for (let k = 0, n = w.nCars * CAR; k < n; k += CAR) {
      const dx = X - C[k], dz = Z - C[k + 1], L = C[k + 3], B = C[k + 4]; if (dx * dx + dz * dz > (L + 4) * (L + 4)) continue; nigh[i] = 1
      const fx = -Math.sin(C[k + 2]), fz = -Math.cos(C[k + 2]), a = dx * fx + dz * fz, b = -dx * fz + dz * fx, ua = ux * fx + uz * fz, ub = -ux * fz + uz * fx
      const ea = Math.max(Math.abs(a) - L, 0) * Math.sign(-a), eb = Math.max(Math.abs(b) - B, 0) * Math.sign(-b), e = Math.sqrt(ea * ea + eb * eb)
      if (e > .01 && e < 2 && sides < 3) { SIDES[3 * sides] = (ea * fx - eb * fz) / e; SIDES[3 * sides + 1] = (ea * fz + eb * fx) / e; SIDES[3 * sides++ + 2] = clamp((e - .3) * 2.5, -.6, 3) }
      if (e < .8) loose = most
      if (a > L - .2 && a < L + 5 && Math.abs(b) < B + .45) before = true
      if (Math.abs(ub) < .2 || b * ub > 0 || Math.abs(b) > B + 3) continue // walks along it or away from it
      const side = b > 0 ? 1 : -1, t = Math.max((Math.abs(b) - B - .4) / Math.abs(ub), 0), hit = a + ua * t, deep = a + ua * (t + 2 * B / Math.abs(ub)), ahead = Math.max(C[k + 5], 0) * 1.5, F = L + .45 + ahead, R = -L - .45; if (Math.min(hit, deep) > F || Math.max(hit, deep) < R) continue
      let to = F - a < a - R ? F : R; if (ahead > .6) to = R; const far = Math.abs(to - a); if (far > most || ahead > .6 && far > 1.5) { if (Math.abs(b) < B + 1.2) GO.x = GO.z = 0; else { GO.x *= .5; GO.z *= .5 } continue }
      loose = most; const pa = to + (to > 0 ? .1 : -.1), past = to > 0 ? a > to - .15 : a < to + .15, pb = past ? -side * (B + .6) /* along its end to the other side */ : Math.abs(b) < B + .4 ? b : side * (B + .42), ga = pa - a, gb = pb - b, g = Math.sqrt(ga * ga + gb * gb) || 1; GO.x = (ga * fx - gb * fz) / g * v; GO.z = (ga * fz + gb * fx) / g * v
    }
    aside[i] = loose && !before && stuck[i] > 4 ? 1 : 0; return loose
  }
  /** The sides of vehicles beside somebody who waits at the kerb (the back of a long one that turns sweeps over it) or beside a dog, into SIDES; `off` = metres to keep. */
  function flank(X: number, Z: number, off: number) {
    const C = w.cars; sides = 0; for (let k = 0, n = w.nCars * CAR; k < n && sides < 3; k += CAR) {
      const dx = X - C[k], dz = Z - C[k + 1], L = C[k + 3], B = C[k + 4]; if (dx * dx + dz * dz > (L + 2) * (L + 2)) continue; const fx = -Math.sin(C[k + 2]), fz = -Math.cos(C[k + 2]), a = dx * fx + dz * fz, b = -dx * fz + dz * fx
      const ea = Math.max(Math.abs(a) - L, 0) * Math.sign(-a), eb = Math.max(Math.abs(b) - B, 0) * Math.sign(-b), e = Math.sqrt(ea * ea + eb * eb); if (e > .01 && e < 1.5) { SIDES[3 * sides] = (ea * fx - eb * fz) / e; SIDES[3 * sides + 1] = (ea * fz + eb * fx) / e; SIDES[3 * sides++ + 2] = clamp((e - off) * 3, -.6, 4) }
    }
  }
  /** In a back lane: sideways out of the way of a vehicle (changes GO), never to a halt, so that nobody waits for the other; (ex, ez) points to the edge one keeps to. -> how far outside the band one may step */
  function dodge(i: number, ex: number, ez: number) {
    const C = w.cars; let loose = 0; sides = 0
    for (let k = 0, n = w.nCars * CAR; k < n; k += CAR) {
      const dx = x[i] - C[k], dz = z[i] - C[k + 1], L = C[k + 3], B = C[k + 4]; if (dx * dx + dz * dz > (L + 6) * (L + 6)) continue
      const fx = -Math.sin(C[k + 2]), fz = -Math.cos(C[k + 2]), a = dx * fx + dz * fz, b = -dx * fz + dz * fx, most = C[k + 5] > .3 ? 5 : 2.5; if (a > L + most || a < -L - (C[k + 5] > .3 ? .3 : 2.5) || Math.abs(b) > B + 1) continue
      const e = Math.abs(b) - B, side = Math.abs(b) > .3 ? Math.sign(b) : -ex * fz + ez * fx > 0 ? 1 : -1; if (e < .45) { const v = Math.min((.45 - e) * 2, 1) * side; GO.x -= fz * v; GO.z += fx * v; loose = Math.min(.45 - e, .8) }
      if (Math.abs(a) < L + .3 && e > 0 && sides < 3) { SIDES[3 * sides] = fz * side; SIDES[3 * sides + 1] = -fx * side; SIDES[3 * sides++ + 2] = clamp((e - .3) * 2.5, -.6, 3) }
    }
    return loose
  }
  /** The places to wait at end e (0 start, 1 end) of a crossing: number in `kerbs`. */
  function kerb(W: Ways, r: number, e: number) {
    const id = (W.tile.no * ROWS + r) * 2 + e, old = kerbOf.get(id); if (old !== undefined) return old
    const w0: number[] = [], xs: number[] = [], ys: number[] = [], zs: number[] = [], s: [number, number][] = []; W.where(r, e ? W.len[r] : 0); const kx = P.x, ky = P.y, kz = P.z, hx = e ? -P.hx : P.hx, hz = e ? -P.hz : P.hz
    // along the ways that lead here, 8 m back; a lane on the left stays free for those who come across
    const seen: number[] = [], from = (T: Ways, row: number, end0: number, gone: number) => {
      for (let j = T.link0[2 * row + end0]; j < T.link0[2 * row + end0 + 1]; j++) {
        const to = w.walks.to(T.tile, T.link[j]); if (to < 0) continue; const V = ways[Math.floor(to / ROWS)], q = to % ROWS >> 1, end = to & 1; if (!V || q >= V.n || V.kind[q] === CROSSING || !meets(T, row, end0, V, q, end) || seen.includes(to - end)) continue; seen.push(to - end)
        for (let a = gone ? .35 : .5; a < Math.min(V.len[q], 13 - gone); a += .8) { const S = end ? V.len[q] - a : a; V.where(q, S); const l = P.l, m = P.r, thin = m - l < 1.8 && a + gone > 1; if (!thin && a + gone > 8) continue; const n = thin ? 0 : Math.max(Math.floor((m - l) / .8), 0); for (let k = 0; k <= n; k++) { const t = thin ? end ? m : l /* on a narrow sidewalk one behind the other, at the right, so that others get past */ : l + (m - l - n * .8) / 2 + k * .8 + (chance(id * 31 + k * 7 + a * 100) - .5) * .12; V.beside(q, S - (chance(id + k * 13 + a * 50) - .5) * .2, clamp(t, l, m)); if (onRoad(V, q, P.x, P.z) || onRoad(W, r, P.x, P.z, true)) continue; const dx = P.x - kx, dz = P.z - kz, side = dz * hx - dx * hz; if (side > -1.3 && side < -.3) continue; let near = false; for (let c = 0; c < xs.length && !near; c++) near = (xs[c] - P.x) ** 2 + (zs[c] - P.z) ** 2 < .4; if (near) continue; s.push([Math.sqrt(dx * dx + dz * dz) + .001 * s.length, w0.length]); w0.push(V.tile.no * ROWS + q); xs.push(P.x); ys.push(P.y); zs.push(P.z) } }
        if (gone + V.len[q] < 12) from(V, q, 1 - end, gone + V.len[q])
      }
    }
    from(W, r, e, 0)
    for (const sweep of [.9, .4, 0]) { const dry = s.filter(([, k]) => !onLane(xs[k], ky, zs[k], w.roads, sweep)); if (dry.length > (sweep ? 3 : 1)) { s.splice(0, s.length, ...dry); break } } // not where a bicycle path cuts through, and out of the reach of a bus that swings round the corner
    s.sort((a, b) => a[0] - b[0]); const pick = (v: number[]) => Float32Array.from(s, ([, k]) => v[k]), n = kerbs.length; kerbs.push({ way: Int32Array.from(s, ([, k]) => w0[k]), x: pick(xs), y: pick(ys), z: pick(zs), yaw: Math.atan2(-hx, -hz), who: new Int32Array(s.length).fill(-1), n: 0 }); kerbOf.set(id, n); return n
  }
  /** Is that point on a crossing that joins stretch q (or on q itself)? */
  function onRoad(W: Ways, q: number, px: number, pz: number, own = false) {
    for (let e = 0; e < 2; e++) for (let j = own ? 0 : W.link0[2 * q + e], n = own ? 1 - e : W.link0[2 * q + e + 1]; j < n; j++) {
      let V: Ways | undefined = W, r = q; if (!own) { const to = w.walks.to(W.tile, W.link[j]); if (to < 0) continue; V = ways[Math.floor(to / ROWS)]; r = to % ROWS >> 1 } if (!V || r >= V.n || V.kind[r] !== CROSSING || V.len[r] < 1) continue
      const a = V.first[r], b = V.first[r + 1] - 1, dx = V.x[b] - V.x[a], dz = V.z[b] - V.z[a], L = Math.sqrt(dx * dx + dz * dz) || 1, t = ((px - V.x[a]) * dx + (pz - V.z[a]) * dz) / L, o = ((pz - V.z[a]) * dx - (px - V.x[a]) * dz) / L
      if (t > .15 && t < L - .15 && o > V.left[r] - .1 && o < V.right[r] + .1) return true
    }
    return false
  }
  /** Takes a place at the kerb: the nearest one that lies on one's own way. */
  function hang(i: number, W: Ways, r: number, d: number, cross: number) {
    const id = kerb(W, r, d > 0 ? 0 : 1), K = kerbs[id]!, l = lead[i]; hold[i] = id + 1; place[i] = -1; react[i] = 0
    const far0 = (x[i] - K.x[0]) ** 2 + (z[i] - K.z[0]) ** 2; for (let k = 0; k < K.who.length; k++) if (K.who[k] < 0) { if (Math.sqrt((K.x[k] - K.x[0]) ** 2 + (K.z[k] - K.z[0]) ** 2) > Math.sqrt(far0) + .8) break; let mine = false; for (let q = at[i]; q < cross && !mine; q++) mine = ringW[l * RING + (q & RING - 1)] === K.way[k]; if (mine) { place[i] = k; K.who[k] = i; K.n++; break } }
    if (place[i] >= 0) { tx[i] = K.x[place[i]]; tz[i] = K.z[place[i]] } else { point(i, 1.2, 0); const no = onLane(P.x, y[i], P.z, w.roads, .4); tx[i] = no ? x[i] : P.x; tz[i] = no ? z[i] : P.z /* moves up a little: others come behind */ } face[i] = K.yaw + (chance(seed[i] + 5) - .5) * .5
  }
  function unhold(i: number) { const K = kerbs[hold[i] - 1]; if (K && place[i] >= 0 && K.who[place[i]] === i) { K.who[place[i]] = -1; K.n-- } hold[i] = 0; place[i] = -1 }

  // ---------------------------------------------------------------- one step of one person
  /** Where on stretch `row` the body is: u, o, seg, and P at that place. */
  function locate(i: number, W: Ways, row: number, d: number) {
    const a = W.first[row], e = W.first[row + 1] - 2; let j = seg[i]; if (j < a || j > e) j = d > 0 ? a : e
    for (let k = 0; k < 6; k++) { if (j < e && (x[i] - W.x[j + 1]) * W.nz[j + 1] - (z[i] - W.z[j + 1]) * W.nx[j + 1] > 0) j++; else if (j > a && (x[i] - W.x[j]) * W.nz[j] - (z[i] - W.z[j]) * W.nx[j] < 0) j--; else break }
    const D = W.at[j + 1] - W.at[j], hx = (W.x[j + 1] - W.x[j]) / D, hz = (W.z[j + 1] - W.z[j]) / D, dx = x[i] - W.x[j], dz = z[i] - W.z[j], f = (dx * hx + dz * hz) / D, g = clamp(f, 0, 1), s = W.at[j] + D * (j === a || j === e ? f : g)
    seg[i] = j; u[i] = d > 0 ? s : W.len[row] - s; o[i] = d * (dz * hx - dx * hz); P.hx = hx * d; P.hz = hz * d; P.y = W.y[j] + (W.y[j + 1] - W.y[j]) * g; P.up = (W.y[j + 1] - W.y[j]) / D * d; const l = W.l[j] + (W.l[j + 1] - W.l[j]) * g, r = W.r[j] + (W.r[j + 1] - W.r[j]) * g; if (d > 0) { P.l = l; P.r = r } else { P.l = -r; P.r = -l }
  }
  let /** stretch of the plan in which point() ended, */ aimed = 0, /** and whether the plan ends there */ clipped = false
  /** The point `ahead` metres on along the way (into P), on one's own line. */
  function point(i: number, ahead: number, extra: number) {
    const l = lead[i], R = l * RING; let q = at[i], s = u[i] + ahead, v = ringW[R + (q & RING - 1)], W = ways[v >>> 22]!, r = v & ROW_; const last = goal[l] ? goalAt[l] : planned[l] - 1
    while (s > W.len[r] && q < last) { s -= W.len[r]; q++; v = ringW[R + (q & RING - 1)]; W = ways[v >>> 22]!; r = v & ROW_ }
    const d = ringD[R + (q & RING - 1)], len = W.len[r]; aimed = q; clipped = false; if (goal[l] && q === goalAt[l] && s > aimU[i]) { s = aimU[i]; clipped = true } if (s > len) { s = len; clipped = true }
    const S = d > 0 ? s : len - s, hint = q === at[i] ? seg[i] : -1; W.room(r, S, clamp(S + 2.4 * d, 0, len), hint); let a = P.l, b = P.r; if (d < 0) { a = -P.r; b = -P.l }
    const L = d > 0 ? W.left[r] : -W.right[r], T = d > 0 ? W.right[r] : -W.left[r]; const own = clamp(line_[i] + .05 * Math.sin(time * .13 + seed[i]), 0, 1); const lane = yields[i] > 0; let off = W.road[r] ? -L > T ? L + (lane ? -.15 : .45 * own) : T - (lane ? -.15 : .45 * own) : L + (T - L) * own, k = size[l], g = 0 // among cars: at the edge, where there is more room
    if (k > 1) { const wide = b - a > 1.1 && !yields[i] ? 1 : 0, m = rank[i]; file[i] = 1 - wide; g = wide && (m === 1 || m === 3) ? .72 : wide && k === 3 && m === 2 && b - a > 1.6 ? -.72 : 0; off = clamp(off, a + (k === 3 && b - a > 1.6 ? .72 : 0), Math.max(b - wide * .72, a)) }
    if (stuck[i] > 1) off *= 1 - Math.min((stuck[i] - 1) / 3, 1) // the line itself can always be walked
    const turn = .3 + .6 * ahead; off = clamp(clamp(off + g + extra, o[i] - turn, o[i] + turn), a, b); W.beside(r, S, off * d, hint); P.hx *= d; P.hz *= d // across the band no faster than 30 degrees off the way
  }
  function person(i: number) {
    const m = mode[i], l = lead[i], X = x[i], Z = z[i]; let px = 0, pz = 0, max = 0, free = false
    if (m === STAY) { stay(i); return }
    let W: Ways | undefined, r = 0, d = 1, /** on a crossing or a few steps from it, where vehicles may stand */ by = false, /** near the end of one, where the back of what turns sweeps over the kerb */ corner = false
    if (m === WALK) {
      const R = l * RING; let v = ringW[R + (at[i] & RING - 1)]; W = ways[v >>> 22]; if (!W) { gone(i); return } r = v & ROW_; d = ringD[R + (at[i] & RING - 1)]
      if (planned[l] - at[i] > RING - 2) { apart(i); return }
      let rest = W.len[r] - u[i]
      // the lead plans ahead
      if (l === i && !goal[l]) { let have = rest; for (let q = at[i] + 1; q < planned[l]; q++) { const c = ringW[R + (q & RING - 1)]; have += ways[c >>> 22]!.len[c & ROW_] } while ((have < 10 || isCross(ringW[R + (planned[l] - 1 & RING - 1)])) && planned[l] - at[i] < 10) { if (!further(l)) { blind[l] = 1; break } blind[l] = 0; const c = ringW[R + (planned[l] - 1 & RING - 1)]; have += ways[c >>> 22]!.len[c & ROW_]; if (goal[l]) break } }
      let v_ = pace[l] * clamp(1 - 2.2 * Math.abs(climb[i]) * (climb[i] > 0 ? 1 : .4), .5, 1); if (fall && v_ < 2) v_ *= 1 + (SKY.snow ? -.07 : .1) * fall; if (W.kind[r] === STAIRS) v_ = Math.min(v_, .75); if (W.road[r] === 1) { street(i); if (w.nCars && comes(i)) { yields[i] += dt; if (yields[i] < 8) v_ *= .7 /* who is not passed by then walks on as before */ } else yields[i] = 0 } else yields[i] = 0
      // together: the lead waits for stragglers, the others keep up
      if (size[l] > 1 && l !== i) { let lag = u[l] - u[i]; for (let q = at[i]; q < at[l]; q++) { const c = ringW[R + (q & RING - 1)]; lag += ways[c >>> 22]!.len[c & ROW_] } for (let q = at[l]; q < at[i]; q++) { const c = ringW[R + (q & RING - 1)]; lag -= ways[c >>> 22]!.len[c & ROW_] } if (mode[l] === WALK) { if (lag > 14) { apart(i); return } lag -= file[i] ? .9 * rank[i] : rank[i] > 1 && size[l] !== 3 ? 1 : 0; if (lag > behind[l]) behind[l] = lag; v_ = clamp(Math.max(speed[l], hold[l] ? .8 : 0) + .9 * lag, 0, Math.min(v_ * 1.45, 3.7)) } else if (mode[l] === STAY) v_ = clamp(.9 * (lag - (file[i] ? .9 * rank[i] : .15)), 0, v_) }
      else if (size[l] > 1 && W.kind[r] !== CROSSING) v_ *= clamp(1.5 - behind[l] * .35, .15, 1)
      if (dog[i] >= 0) { const e = dog[i], a = x[e] - X, c = z[e] - Z, q = Math.sqrt(a * a + c * c); if (q > 1.35) v_ *= clamp(1 - (q - 1.35) * 2, .1, 1) }
      if (rest < 3.5 && (step + i) % 3 === 0 && at[i] < planned[l] - 1 && short(i)) { v = ringW[R + (at[i] & RING - 1)]; W = ways[v >>> 22]!; r = v & ROW_; d = ringD[R + (at[i] & RING - 1)]; locate(i, W, r, d); rest = W.len[r] - u[i] }
      // no one runs round a corner at full speed
      if (v_ > 1.9 && (l === i || speed[i] > 1.9)) { const { hx, hz } = P; point(i, 1.6 * v_, 0); const t = P.hx * hx + P.hz * hz; if (t < .85) v_ = Math.min(v_, t < -.3 ? 1 : t < .3 ? 1.25 : 1.9) }
      // now and then someone stops: a message on the phone, a shop window
      if (rest > 4 && u[i] > 3 && size[i] === 1 && l === i && !goal[l] && !hold[i] && dog[i] < 0 && v_ < 1.9 && sort[l] !== 2 && speed[i] > .7 && rand() < dt / (fall > .3 && more[i] !== GEARS.brolly ? 90 : 220) && halt(i, W, r, d)) return
      // is there a crossing ahead, and may one go?
      let cross = -1, dist = rest; for (let q = at[i] + 1; q < planned[l] && dist < 9; q++) { const c = ringW[R + (q & RING - 1)], V = ways[c >>> 22]!; if (V.kind[c & ROW_] === CROSSING) { cross = q; v = c; break } dist += V.len[c & ROW_] }
      let stops = false
      if (cross >= 0 && !(goal[l] && goalAt[l] < cross)) {
        const V = ways[v >>> 22]!, c = v & ROW_, D = ringD[R + (cross & RING - 1)]; across = false; const go = dist > 5 && !hold[i] && l !== i || may(i, cross, Math.max(dist, 0) + (l === i ? Math.max(behind[l], 0) * .7 : 0))
        const off = W.kind[r] !== CROSSING || W.len[r] < 1 || rest < .15 /* nobody waits for the next crossing on the roadway of this one */; stops = !go; if (!hold[i] && !go && off && (dist < 4.5 || kerbs[kerb(V, c, D > 0 ? 0 : 1)]!.n > 5)) hang(i, V, c, D, cross)
        else if (hold[i]) { react[i] += dt; shut[i] = across ? shut[i] + dt : 0; if (go) { if (timer[i] <= 0) timer[i] = .2 + chance(seed[i] + step) * 1.1 + Math.max(dist, 0) * .15; else if ((timer[i] -= dt) <= 0) { timer[i] = 0; unhold(i) } } else timer[i] = 0
          if (hold[i] && place[i] < 0 && (step + i) % 13 === 0) { const so = react[i]; unhold(i); hang(i, V, c, D, cross); react[i] = so }
          if (hold[i] && l === i && (react[i] > (V.guard[c] === 1 ? 80 : 45) || shut[i] > 15 /* else the corner fills up as far as the next crossing, and the vehicle may wait for just those people */)) { shut[i] = 0; unhold(i); planned[l] = cross; goal[l] = 0; if (!elsewhere(l)) { planned[l] = cross + 1; react[i] = 0 } } }
        if (!across && (!hold[i] && dist < 1.6 || hold[i] && V.guard[c] > 1)) { const L = V.len[c], a = hold[i] ? L : ahead(i, V.guard[c]) - Math.max(dist, 0); people(V, c, D > 0 ? 0 : L - a, D > 0 ? a : L) }
      } else if (hold[i]) unhold(i)
      if (w.nCars) by = W.kind[r] === CROSSING || !W.road[r] && (cross >= 0 && dist < 2.5 && !hold[i] || u[i] < 2 && at[i] > 0 && isCross(ringW[R + (at[i] - 1 & RING - 1)])) // who only looks up on the crossing is too fast by then to miss a car that stands a step from the kerb
      if (w.nCars && W.kind[r] !== CROSSING) corner = cross >= 0 && dist < 8 || u[i] < 8 && at[i] > 0 && isCross(ringW[R + (at[i] - 1 & RING - 1)])
      if (W.kind[r] !== CROSSING || !w.nCars) aside[i] = 0
      if (W.kind[r] === CROSSING) { if (!aside[i] && !hold[i] /* who waits at its end for the next one is over it */) { const s = d > 0 ? u[i] : W.len[r] - u[i], a = ahead(i, W.guard[r]); people(W, r, s - (d > 0 ? .5 : a), s + (d > 0 ? a : .5)) } if (W.guard[r] === 1) { let more = rest; for (let q = at[i] + 1; q < planned[l]; q++) { const c = ringW[R + (q & RING - 1)]; if (!isCross(c)) break; more += ways[c >>> 22]!.len[c & ROW_] } const t = until(W, r), need = W.len[r] < STUB ? 0 : more / Math.max(t, .5); if (need > v_ * .95) v_ = Math.min(need * 1.1, Math.max(2.3, v_)) } else if (l === i) v_ = Math.max(v_ * 1.12, sort[l] === 2 ? 1.2 : 1.45) /* briskly */ }
      if (hold[i]) { if (stuck[i] > 1.5 || react[i] > 5 && react[i] < 5.2) { tx[i] = X; tz[i] = Z; stuck[i] = 0 } /* somebody is in the way: here will do */ const a = tx[i] - X, c = tz[i] - Z, q = Math.sqrt(a * a + c * c); v_ = q < .12 ? 0 : Math.min(v_, q * 1.6 + .05); if (q > .02) { px = a / q * v_; pz = c / q * v_ } }
      else {
        // the goal beside the way
        if (goal[l] && at[i] === goalAt[l] && u[i] > aimU[i] - .5) { arrive(i, W, r, d); return }
        const reach = .55 + .75 * Math.max(speed[i], .4) + Math.min(stuck[i] * 1.5, 3); point(i, reach, 0); let a = P.x - X, c = P.z - Z, q = Math.sqrt(a * a + c * c) || 1
        if (clipped && q < .6) { if (goal[l]) arrive(i, W, r, d); else if (blind[l]) { if (l === i) { end(i, W, r); return } else { mode[i] = STAY; why[i] = VIEW; face[i] = yaw[i]; timer[i] = 60; pose[i] = A.stand } } if (mode[i] !== WALK) return }
        if (aimed > at[i] && q < reach * .5 && !(stops && isCross(ringW[R + (at[i] + 1 & RING - 1)]))) { onward(i); W = ways[ringW[R + (at[i] & RING - 1)] >>> 22]!; r = ringW[R + (at[i] & RING - 1)] & ROW_; d = ringD[R + (at[i] & RING - 1)]; locate(i, W, r, d); point(i, reach, 0); a = P.x - X; c = P.z - Z; q = Math.sqrt(a * a + c * c) || 1 }
        // inside a tight bend that point may lie beside or behind: then one further on
        for (let far = reach + .6; !clipped && far < 6 && (q < reach * .55 || a * P.hx + c * P.hz < 0); far += .6) { point(i, far, 0); a = P.x - X; c = P.z - Z; q = Math.sqrt(a * a + c * c) || 1 }
        px = a / q * v_; pz = c / q * v_; if (goX[i] || goZ[i]) { px = goX[i] + (px - goX[i]) * .4; pz = goZ[i] + (pz - goZ[i]) * .4 } goX[i] = px; goZ[i] = pz
      }
      max = Math.min(Math.max(v_, .5) * 1.25, 3.8)
    } else { // straight to a point
      const a = tx[i] - X, c = tz[i] - Z, q = Math.sqrt(a * a + c * c); timer[i] += dt; if (q < (why[i] === JOIN ? .35 : .16) || timer[i] > 25 && q < 1.2 || timer[i] > 60) { landed(i); return }
      const v_ = Math.min(Math.min(pace[l], 1.25), why[i] === JOIN ? 9 : q * 1.7 + .15); px = a / q * v_; pz = c / q * v_; max = 1.4; free = true
    }
    // the others
    let cx = X, cz = Z, wish = Math.sqrt(px * px + pz * pz); let wx = px, wz = pz, loose = 0; const waits = hold[i] > 0 && wish < .7; const tight = stuck[i] > 1.2 ? .68 : 1, vx0 = vx[i], vz0 = vz[i]
    let room = 9, shx = 0, shz = 0 // apart, if someone is far too close
    const kerbed = W !== undefined && hold[i] > 0 && at[i] < planned[l] - 1 && isCross(ringW[l * RING + (at[i] + 1 & RING - 1)])
    if (W) locate(i, W, r, d)
    sides = nigh[i] = 0; if (w.nCars && W) if (by) { GO.x = px; GO.z = pz; loose = round(i, Math.max(wish, .05)); if (W.kind[r] !== CROSSING) loose = Math.min(loose, .3) /* not over the corner and the next crossing */; wx = px = GO.x; wz = pz = GO.z } else if (W.road[r] === 1) { GO.x = px; GO.z = pz; loose = dodge(i, -P.l > P.r ? P.hz : -P.hz, -P.l > P.r ? -P.hx : P.hx); px = GO.x; pz = GO.z } else if (hold[i] || corner) { flank(X, Z, .4); if (sides) loose = .4 }
    if ((step + i & 1) && far2(X, Z) > 170 * 170 && !hold[i] && !sides) { px = vx0; pz = vz0 }
    else {
      begin()
      const hx = P.hx, hz = P.hz; if (!free && W) { let L = P.l, T = P.r; const S = d > 0 ? u[i] : W.len[r] - u[i]; W.room(r, clamp(S, 0, W.len[r]), clamp(S + d * .9, 0, W.len[r]), seg[i]); if (d > 0) { L = Math.max(L, P.l); T = Math.min(T, P.r) } else { L = Math.max(L, -P.r); T = Math.min(T, -P.l) } if (L > T) L = T = (L + T) / 2; room = T - L; if (tight < 1) { L -= .06; T += .06 } L -= loose; T += loose; if (W.kind[r] === CROSSING) { L -= .4; T += .4 } if (facing[i] > (W.kind[r] === CROSSING ? 1 : 2) && T - L > 1.6) L = Math.min(L + (T - L) * .45, Math.max(o[i], L)) /* two streams: each to its right, nobody overtakes on the other's side */; wall(-hz, hx, clamp((T - o[i]) * 2.5, -.5, 3)); wall(hz, -hx, clamp((o[i] - L) * 2.5, -.5, 3)); if (hold[i] && kerbed) wall(hx, hz, clamp((W.len[r] - u[i] - .3) * 2.5, -.4, 3)) }
      for (let k = 0; k < sides; k++) wall(SIDES[3 * k], SIDES[3 * k + 1], SIDES[3 * k + 2])
      // the nearest eight within five metres, those ahead first
      let n = 0; const c = crowd.of(X, Z), ux = wish > .05 ? px / wish : 0, uz = wish > .05 ? pz / wish : 0
      for (let j = -SIDE; j <= SIDE; j += SIDE) for (let k = crowd.start[c + j - 1], e = crowd.start[c + j + 2]; k < e; k++) {
        const a = crowd.x[k] - X, b = crowd.z[k] - Z, q = a * a + b * b; if (q > 25 || q < 1e-8) continue; const ahead = a * ux + b * uz; if (ahead < -.2 && q > .6) continue
        const key = q * (ahead > 0 ? 1 : 1.6); if (n === 8 && key >= keys[7]) continue; if (crowd.id[k] === i) continue; let t = n < 8 ? n++ : 7; while (t > 0 && keys[t - 1] > key) { keys[t] = keys[t - 1]; near[t] = near[t - 1]; t-- } keys[t] = key; near[t] = k
      }
      let come = 0
      for (let t = 0; t < n; t++) {
        const k = near[t], j = crowd.id[k]; const own = j < N && mode[j] === DOG && lead[j] === i; const a = crowd.x[k] - X, b = crowd.z[k] - Z, ox = crowd.vx[k], oz = crowd.vz[k], still = ox * ox + oz * oz < .01, dogs = j < N && mode[j] === DOG, mate = j < N && lead[j] === l, q = Math.sqrt(a * a + b * b); if (waits && still && q > .45) continue
        if (q < .46 && !dogs) { const s = Math.min((.46 - q) * .5, .05) / q; shx -= a * s; shz -= b * s }
        let R = mate ? stuck[i] > 1 ? .38 : .55 : (rad[i] + crowd.r[k]) * tight; if (!mate && still && R < .62) R -= .08; else if (!mate && n < 4 && tight === 1) R += .1; if (room < .8 && !dogs) R = Math.min(R, Math.max(room + .05, .4)); if (j === N) R = .8; if (own) R = .4
        other(a, b, vx0, vz0, ox, oz, R, own ? .3 : still || ox * ux + oz * uz > .2 && a * ux + b * uz > .2 ? 1 : .5) // who walks ahead has no eyes in the back
        // two who come towards each other each keep to their right, early
        if (!still && !mate && wish > .3 && a * ux + b * uz > 0 && ox * ux + oz * uz < -.3) { come++; const side = a * -uz + b * ux; if (Math.abs(side) < .75) { const s = .32 * (1 - q / 5.5) * (side < .25 ? 1 : -.6); px += -uz * s; pz += ux * s } }
      }
      facing[i] = come; if (!solve(px, pz, max) && tight === 1 && wish > .3) stuck[i] += dt * .3; px = OUT.x; pz = OUT.z; if (waits && px * px + pz * pz < .0064) px = pz = 0
    }
    // no jerks: legs can only do so much
    let ax = px - vx0, az = pz - vz0; const q = Math.sqrt(ax * ax + az * az), most = (px * px + pz * pz < vx0 * vx0 + vz0 * vz0 ? 4.5 : 3) * dt; if (q > most) { ax *= most / q; az *= most / q } let nx = vx0 + ax, nz = vz0 + az, v = Math.sqrt(nx * nx + nz * nz)
    // the chest turns to where one walks; whoever has to turn far does it nearly on the spot
    if (waits) { turn(i, face[i], 2); if (v < .03) nx = nz = 0 }
    else if (v > .45 || wish > .2) { const slow = v < .45, balked = slow && stuck[i] > .4, t = turnTo(yaw[i], slow ? Math.atan2(-wx, -wz) : Math.atan2(-nx, -nz)), most = (balked ? .5 : slow ? 2.2 : 3.3) * dt; yaw[i] += clamp(t * Math.min(5 * dt, 1), -most, most); const c = v > .05 ? -(nx * Math.sin(yaw[i]) + nz * Math.cos(yaw[i])) / v : 1; if (c < .75) { const s = clamp(.25 + c, .12, 1); nx *= s; nz *= s } }
    else if (v < .03) nx = nz = 0
    vx[i] = nx; vz[i] = nz; cx = X + nx * dt; cz = Z + nz * dt; const fx = -Math.sin(yaw[i]), fz = -Math.cos(yaw[i]); let fwd = nx * fx + nz * fz
    if (wish > .3 && nx * wx + nz * wz < .15 * wish) stuck[i] += dt; else if (stuck[i] > 0) stuck[i] = Math.max(stuck[i] - dt * .5, 0)
    for (let k = 0; k < sides; k++) if (SIDES[3 * k + 2] < .25) { const s = Math.max(shx * SIDES[3 * k] + shz * SIDES[3 * k + 1], 0); shx -= s * SIDES[3 * k]; shz -= s * SIDES[3 * k + 1] } // nobody is pushed into a vehicle
    x[i] = cx + shx; z[i] = cz + shz
    if (free) { const a = tx[i] - cx, c = tz[i] - cz; y[i] = ty[i] + (y0[i] - ty[i]) * Math.min(Math.sqrt(a * a + c * c) / d0[i], 1); climb[i] = 0 }
    else if (W) {
      locate(i, W, r, d); const e = W.len[r] - u[i]
      if (e < 1.2 + Math.abs(o[i]) && at[i] < planned[l] - 1 && !kerbed && !(goal[l] && goalAt[l] === at[i])) { // over the corner's bisector: on to the next stretch
        const K = l * RING + (at[i] + 1 & RING - 1), c = ringW[K], V = ways[c >>> 22]!, D = ringD[K]; const ex = P.hx, ez = P.hz, first = V.first[c & ROW_], lastP = V.first[(c & ROW_) + 1] - 1, A0 = D > 0 ? first : lastP, B0 = D > 0 ? first + 1 : lastP - 1; let gx = V.x[B0] - V.x[A0], gz = V.z[B0] - V.z[A0]; const g = Math.sqrt(gx * gx + gz * gz) || 1; gx = gx / g + ex; gz = gz / g + ez; if (gx * gx + gz * gz < .1) { gx = ex; gz = ez }
        if ((cx - V.x[A0]) * gx + (cz - V.z[A0]) * gz > 0) { onward(i); W = V; r = c & ROW_; d = D; locate(i, W, r, d) }
      }
      // back inside the walkway, gently
      const slack = loose || (W.kind[r] === CROSSING ? .4 : tight < 1 ? .06 : 0), over = o[i] - P.r - slack, under = P.l - slack - o[i]; if (over > 0 || under > 0) { let s = over > 0 ? -Math.min(over, .07) : Math.min(under, .07); for (let k = 0; k < sides; k++) if (SIDES[3 * k + 2] < .25 && (SIDES[3 * k + 1] * P.hx - SIDES[3 * k] * P.hz) * s > 0) s = 0 /* but not into a vehicle */; x[i] += -P.hz * s; z[i] += P.hx * s; o[i] += s; fwd += (-P.hz * s * fx + P.hx * s * fz) / dt }
      y[i] = P.y; climb[i] = Math.atan(P.up * (P.hx * fx + P.hz * fz))
      if (stuck[i] > 9 && l === i && !hold[i] && W.kind[r] !== CROSSING) { if (size[l] === 1 || stuck[i] > 14) { stuck[i] = 0; back(i) } }
      if (W.kind[r] === CROSSING) getOn(i, W, r); else idle[i] = 0
    }
    if (fwd < 0) fwd = 0; speed[i] = fwd; way[i] = (way[i] + fwd * dt) % WRAP
  }
  /** On to the next stretch of the plan. */
  function onward(i: number) {
    const l = lead[i], was = ringW[l * RING + (at[i] & RING - 1)], c = ringW[l * RING + (++at[i] & RING - 1)], V = ways[c >>> 22]!, r = c & ROW_; if (l === i) trip[i] -= ways[was >>> 22]!.len[was & ROW_]; seg[i] = -1; if (hold[i] && V.kind[r] === CROSSING) unhold(i); if (V.kind[r] === CROSSING) react[i] = 0
    if (V.kind[r] === CROSSING && V.len[r] > .5) crossings.push({ tile: c >>> 22, row: r, slot: i, walk: V.guard[r] !== 1 || left(V, r) > 0, guard: V.guard[r] })
  }
  /** Who already stands on a later stretch of the plan goes on from there: nobody walks to the tip of a corner that the map drew and back. */
  function short(i: number) {
    const l = lead[i], R = l * RING; let to = at[i], sum = 0; for (let q = at[i] + 1; q < planned[l] && q <= at[i] + 4 && sum < 7 && !(goal[l] && q > goalAt[l]); q++) { const c = ringW[R + (q & RING - 1)]; if (isCross(c)) break; to = q; sum += ways[c >>> 22]!.len[c & ROW_] }
    for (let q = to; q > at[i]; q--) {
      const c = ringW[R + (q & RING - 1)], V = ways[c >>> 22]!, r = c & ROW_, d = ringD[R + (q & RING - 1)], a = V.first[r], e = V.first[r + 1] - 1, D = d > 0 ? 1 : -1
      for (let j = d > 0 ? a : e, n = 0; n < 6 && (d > 0 ? j < e : j > a); j += D, n++) {
        const k = j + D, L = Math.abs(V.at[k] - V.at[j]), hx = (V.x[k] - V.x[j]) / L, hz = (V.z[k] - V.z[j]) / L, dx = x[i] - V.x[j], dz = z[i] - V.z[j], t = dx * hx + dz * hz; if (t < (n ? 0 : .25) || t > L) continue
        const f = t / L, w0 = d * (dz * hx - dx * hz); if (w0 < V.l[j] + (V.l[k] - V.l[j]) * f || w0 > V.r[j] + (V.r[k] - V.r[j]) * f || Math.abs(V.y[j] + (V.y[k] - V.y[j]) * f - y[i]) > .25) continue
        at[i] = q; seg[i] = Math.min(j, k); return true
      }
    }
    return false
  }
  const isCross = (c: number) => ways[c >>> 22]!.kind[c & ROW_] === CROSSING
  const near = new Int32Array(8), keys = new Float32Array(8), behind = new Float32Array(N + 1), far2 = (a: number, c: number) => { const e = w.now.eye, p = a - e[0], q = c - e[2]; return p * p + q * q }
  const turn = (i: number, to: number, rate: number) => { const t = turnTo(yaw[i], to), m = rate * dt; yaw[i] += clamp(t, -m, m); return Math.abs(t) }
  /** Another way than the one just taken back. */
  function elsewhere(l: number) { const n = planned[l], k = l * RING + (n - 1 & RING - 1), W = ways[ringW[k] >>> 22]!, L = W.local[ringW[k] & ROW_]; if (L < 0) return false; better(l, L, ringD[k]); const skip = ringW[l * RING + (n & RING - 1)]; if (!further(l)) return false; if (ringW[l * RING + (n & RING - 1)] === skip) return false; return true }
  /** At the door, the bench or the stop: leaves the way. */
  function arrive(i: number, W: Ways, row: number, d: number) {
    const l = lead[i], T = ways[aimT[i]]; if (!T || aim[i] < 0) { goal[l] = 0; return }
    if (goal[l] === DOOR) { const e = aim[i]; T.where(row, T.doorAt[e]); const hx = T.doorX[e] - P.x, hz = T.doorZ[e] - P.z, h = Math.sqrt(hx * hx + hz * hz) || 1; leg(i, T.doorX[e] + hx / h * .8, T.doorY[e], T.doorZ[e] + hz / h * .8, IN) }
    else { const s = aim[i], q = T.spotSeat[s] ? .5 : 0; leg(i, T.spotX[s] - Math.sin(T.spotYaw[s]) * q, T.spotY[s], T.spotZ[s] - Math.cos(T.spotYaw[s]) * q, TAKE) }
    void W; void d
  }
  /** Steps aside and stops for a little while, where there is room for it: a shop window, else the phone. */
  function halt(i: number, W: Ways, r: number, d: number) {
    const S = clamp((d > 0 ? u[i] : W.len[r] - u[i]) + 1.8 * d, .3, W.len[r] - .3); W.room(r, S - .6, S + .6); if (W.kind[r] === CROSSING || W.kind[r] === STAIRS || W.road[r] || P.r - P.l < 2.2) return false
    const dry = fall > .3 && more[i] !== GEARS.brolly; if (dry ? W.side[r] === 0 : fall > .3) return false
    const shop = !dry && W.side[r] !== 0 && W.door0[r + 1] > W.door0[r] && W.doorKind[W.doors[W.door0[r]]] === 0 && hour > 8 && hour < 23 && rand() < .55, side = dry || shop || W.side[r] && rand() < .7 ? W.side[r] : d, off = side > 0 ? P.r : P.l; W.beside(r, S, off); if (!clear(P.x, P.z, .8)) return false
    const px = P.x, pz = P.z, py = P.y, out = Math.atan2(P.hz * side, -P.hx * side); leg(i, px, py, pz, HALT); face[i] = shop ? out + (rand() - .5) * .5 : out + Math.PI + (rand() - .5) * (dry ? .7 : 1.6); aimU[i] = dry ? 15 + 40 * rand() : shop ? 5 + 14 * rand() : 6 + 22 * rand(); react[i] = shop || dry && rand() < .5 ? A.stand : A.phone // in the rain: under the awning, back to the wall
    return true
  }
  /** The end of a leg. */
  function landed(i: number) {
    const l = lead[i], t = why[i]
    if (t === IN || t === BOARD) { gone(i); return }
    if (t === HALT) { mode[i] = STAY; why[i] = PAUSE; timer[i] = aimU[i]; pose[i] = react[i]; react[i] = stuck[i] = 0; vx[i] = vz[i] = speed[i] = climb[i] = 0; return }
    if (t === JOIN) { mode[i] = WALK; stuck[i] = 0; const v = ringW[l * RING + (at[i] & RING - 1)], W = ways[v >>> 22]; if (W) locate(i, W, v & ROW_, ringD[l * RING + (at[i] & RING - 1)]); return }
    sit(i, false)
  }
  /** Settles at the spot one has reached. `now` = has been there all the time. */
  function sit(i: number, now: boolean) {
    const W = ways[aimT[i]], s = aim[i]; if (!W) { gone(i); return } mode[i] = STAY; why[i] = PLACE; vx[i] = vz[i] = speed[i] = climb[i] = 0; face[i] = W.spotYaw[s]; tx[i] = W.spotX[s]; tz[i] = W.spotZ[s]; ty[i] = W.spotY[s]; timer[i] = (W.spotUse[s] === 1 ? 420 : W.spotAct[s] === A.lie ? 1500 : 240) * (.4 + 1.2 * rand()); seat[i] = 0; react[i] = 0
    pose[i] = A.stand; if (now) { x[i] = tx[i]; z[i] = tz[i]; yaw[i] = face[i]; settle(i, W, s) }
  }
  function settle(i: number, W: Ways, s: number) { seat[i] = W.spotSeat[s] / 100; y[i] = W.spotY[s] + seat[i]; let a = W.spotAct[s]; if (W.spotUse[s] !== 3 && more[i] !== GEARS.stroller) a = pastime(rand, a, hour); if (more[i] && LIVELY.includes(a)) a = A.stand; pose[i] = a; react[i] = 1 }
  function stay(i: number) {
    vx[i] = vz[i] = speed[i] = 0; timer[i] -= dt; const l = lead[i]
    if (why[i] === PLACE) {
      const W = ways[aimT[i]], s = aim[i]; if (!W) { gone(i); return }
      if (!react[i]) { if (turn(i, face[i], 2.6) < .12) settle(i, W, s); return } // turns its back to the seat first
      const a = tx[i] - x[i], c = tz[i] - z[i], q = Math.sqrt(a * a + c * c); if (q > .005) { const v = Math.min(q, 1.2 * dt); x[i] += a / q * v; z[i] += c / q * v }
      if (seat[i] === 0 && w.now.foot && !W.spotGroup[s] && far2(x[i], z[i]) < 6) turn(i, Math.atan2(x[i] - w.now.eye[0], z[i] - w.now.eye[2]), 1.5); else turn(i, face[i], 1.5)
      if (W.spotGroup[s] && (pose[i] === A.talk || pose[i] === A.listen)) pose[i] = chance(W.spotGroup[s] * 97 + Math.floor(time / 4.5)) * 4 + i & 3 ? A.listen : A.talk
      if ((timer[i] < 0 || !filled(W, s) && rand() < dt / 20) && l === i) { if (W.spotFree[s] !== 2) leave(i); else if (!open(x[i], y[i], z[i])) { W.taken[s] = -1; gone(i) } /* plays or works beyond a lane: doesn't walk over it */ }
      return
    }
    turn(i, face[i], 2.2); if (l !== i) { if (mode[l] === WALK) { mode[i] = WALK; timer[i] = 0 } return }
    if (timer[i] < 0) { timer[i] = 0; if (why[i] === VIEW) back(i); else { mode[i] = WALK; const v = ringW[l * RING + (at[i] & RING - 1)], W = ways[v >>> 22]; if (W) locate(i, W, v & ROW_, ringD[l * RING + (at[i] & RING - 1)]) } }
  }
  /** Gets up and walks off, and all who came along. */
  function leave(l: number) {
    const W = ways[aimT[l]], s0 = aim[l]; if (!W) return; const row = W.spotWay[s0], L = W.local[row]; if (L < 0) { gone(l); return } const d = rand() < .5 ? 1 : -1; ringW[l * RING] = W.tile.no * ROWS + row; ringD[l * RING] = d; planned[l] = 1; goal[l] = blind[l] = 0; if (trip[l] < 60) trip[l] = 60 + 300 * rand(); line_[l] = .3 + .6 * rand(); better(l, L, d)
    for (let j = 0; j < slots.top; j++) if (mode[j] && mode[j] !== DOG && lead[j] === l) {
      const s = aim[j]; if (s >= 0 && W.taken[s] === j) W.taken[s] = -1; if (j !== l && (mode[j] !== STAY || why[j] !== PLACE || W.spotWay[s] !== row)) { aim[j] = -1; if (mode[j] === STAY) { gone(j); j = -1; continue } apart(j); if (mode[j] === LEG) { const e = W.spotWay[s]; ringW[j * RING] = W.tile.no * ROWS + e; ringD[j * RING] = 1; planned[j] = 1; at[j] = 0; goal[j] = 0; join(j, W, e, W.spotAt[s], 1) } else goal[j] = 0; continue }
      at[j] = 0; line_[j] = line_[l]; if (seat[j] > 0) { y[j] = W.spotY[s]; seat[j] = 0 } aim[j] = -1; join(j, W, row, W.spotAt[s], d)
    }
  }
  /** Where the way ends: a look round, then back. */
  function end(i: number, W: Ways, r: number) {
    const k = W.kind[r]; if (far(x[i], y[i], z[i]) > REACH - 30) { gone(i); return } if (!alone(i)) { back(i); return } mode[i] = STAY; why[i] = VIEW; face[i] = yaw[i]; pose[i] = rand() < .3 ? A.phone : A.stand; timer[i] = pace[i] > 2.1 ? .1 : k === PIER || k === BEACH || k === SEAWALL ? 8 + 35 * rand() : k === PATH || k === SQUARE || k === TRAIL ? 1 + 6 * rand() : .5
  }
  /** The dog: ahead or at the left of its owner, never further than the leash; now and then it stops and sniffs. */
  function hound(g: number) {
    const i = lead[g], X = x[g], Z = z[g], ox = x[i], oz = z[i]; const ax = ox - X, az = oz - Z, q = Math.sqrt(ax * ax + az * az); let px = 0, pz = 0, still = false
    if (mode[i] === WALK && !hold[i]) { point(i, .75 + .35 * Math.sin(time * .31 + seed[g]), -.62); px = P.x; pz = P.z } else { const a = yaw[i], b = hold[i] ? .3 : .65, c = hold[i] ? -.62 : .15; /* at the kerb: behind him, not beside him on the road */ px = ox - Math.cos(a) * b - Math.sin(a) * c; pz = oz + Math.sin(a) * b - Math.cos(a) * c; still = speed[i] < .1 }
    const heel = nigh[i] && mode[i] === WALK && !hold[i]; if (heel) { px = ox + Math.sin(yaw[i]) * .85; pz = oz + Math.cos(yaw[i]) * .85 } // close behind him among vehicles
    const late = q > 1.55; if (late) { px = ox; pz = oz } // left behind: straight to its owner
    if (timer[g] > 0) { timer[g] -= dt; if (q > 1.5 || q < .55 && speed[i] > .2) timer[g] = 0; pose[g] = A.sniff } else if (mode[i] === WALK && !hold[i] && speed[i] > .5 && speed[i] < 2 && rand() < dt / 22) timer[g] = 1 + 1.6 * rand()
    let dx = px - X, dz = pz - Z; const e = Math.sqrt(dx * dx + dz * dz), v = timer[g] > 0 ? 0 : still && e < .3 ? 0 : Math.min(e * 2.2 + (still ? 0 : speed[i] * .3), Math.max(2.6, speed[i] * 1.3)); let nx = e > 1e-3 ? dx / e * v : 0, nz = e > 1e-3 ? dz / e * v : 0
    begin(); if (heel) { flank(X, Z, .25); for (let k = 0; k < sides; k++) wall(SIDES[3 * k], SIDES[3 * k + 1], SIDES[3 * k + 2]) } const c = crowd.of(X, Z); let n = 0; for (let j = -SIDE; j <= SIDE && n < 4; j += SIDE) for (let k = crowd.start[c + j - 1], t = crowd.start[c + j + 2]; k < t && n < 4; k++) { const a = crowd.x[k] - X, b = crowd.z[k] - Z, r = a * a + b * b; if (r > 4 || r < 1e-8 || crowd.id[k] === g || late && crowd.id[k] === i) continue; other(a, b, vx[g], vz[g], crowd.vx[k], crowd.vz[k], crowd.id[k] === i ? .5 : late ? .28 : .55, 1); n++ }
    if (v > 0) { solve(nx, nz, 3.6); nx = OUT.x; nz = OUT.z } const bx = nx - vx[g], bz = nz - vz[g], m = Math.sqrt(bx * bx + bz * bz), most = 7 * dt, s = m > most ? most / m : 1; nx = vx[g] + bx * s; nz = vz[g] + bz * s
    const sp = Math.sqrt(nx * nx + nz * nz); if (sp > .15) { const t = turnTo(yaw[g], Math.atan2(-nx, -nz)); yaw[g] += clamp(t * .5, -3.3 * dt, 3.3 * dt); const k = Math.cos(t); if (k < .6) { const s = clamp(.3 + k, .15, 1); nx *= s; nz *= s } } else if (sp < .05) nx = nz = 0
    vx[g] = nx; vz[g] = nz; x[g] = X + nx * dt; z[g] = Z + nz * dt; const fx = -Math.sin(yaw[g]), fz = -Math.cos(yaw[g]), fwd = Math.max(nx * fx + nz * fz, 0); speed[g] = fwd; way[g] = (way[g] + fwd * dt) % WRAP
    if (mode[i] === WALK && !heel) { const R = lead[i] * RING + (at[i] & RING - 1), W = ways[ringW[R] >>> 22], r = ringW[R] & ROW_; if (W && W.kind[r] !== CROSSING && W.guard[r] === 0) { locate(i, W, r, ringD[R]); const b = o[i] + (z[g] - oz) * P.hx - (x[g] - ox) * P.hz, s = clamp(clamp(b, P.l - .2, P.r + .2) - b, -.06, .06); x[g] -= P.hz * s; z[g] += P.hx * s } } // it keeps to the walkway too
    if (timer[g] <= 0) pose[g] = still && why[i] === PLACE && mode[i] === STAY ? seed[g] & 1 ? A.lie : A.sit : A.stand
    // the ground: its owner's, along the slope
    y[g] = (mode[i] === STAY ? y[i] - seat[i] : y[i]) + (climb[i] ? Math.tan(climb[i]) * ((x[g] - ox) * -Math.sin(yaw[i]) + (z[g] - oz) * -Math.cos(yaw[i])) : 0); climb[g] = climb[i] * Math.cos(yaw[g] - yaw[i]); if (q > 1.98) { const k = 1.98 / q; x[g] = ox - ax * k; z[g] = oz - az * k; vx[g] = vx[i]; vz[g] = vz[i]; speed[g] = Math.min(fwd, speed[i]) }
  }

  // ---------------------------------------------------------------- how many
  const block = (a: number, c: number) => clamp(Math.floor((a - bx) / BLOCK + BLOCKS / 2), 0, BLOCKS - 1) + BLOCKS * clamp(Math.floor((c - bz) / BLOCK + BLOCKS / 2), 0, BLOCKS - 1)
  /** How likely a spot is taken, and whether it is so for these minutes: the same answer until its time is up, so nobody has to keep books. */
  const share = (W: Ways, s: number) => { const h = busy(RHYTHM[W.spotRhythm[s]] ?? 'walk', hour), a = W.spotAct[s], t = W.spotUse[s]; return (t === 1 ? 1 : t === 3 ? 1 - .5 * fall : 1 - .97 * fall) * (t === 3 ? hour > 7.5 && hour < 17 ? .75 : hour > 11 && hour < 22 && W.spotRhythm[s] === 2 ? .5 : 0 : t === 2 ? hour > 8 && hour < 20 ? .55 * h : 0 : t === 1 ? .5 * busy('bus', hour) * (.4 + .9 * Math.min(W.crowd[W.spotWay[s]] / 250, 1)) : a === A.lie ? hour > 11 && hour < 19 ? .5 * h : 0 : .6 * h) * Math.min(scale * 1.2, 1) }
  /** step in which a bus last stood at the stop with this group */ const served = new Map<number, number>()
  function filled(W: Ways, s: number) { let p = share(W, s); if (W.spotBars[s]) p *= .15; if (p <= .004) return false; const g = W.spotGroup[s]; if (W.spotUse[s] === 1) { const t = served.get(W.tile.no * ROWS + g); if (t !== undefined) p *= Math.min((step - t) / 4000, 1) } const id = W.tile.no * 131071 + (g && W.spotUse[s] !== 1 ? 65536 * 7 + g : s), long = 200 + 400 * chance(id), t = Math.floor(time / long + chance(id + 9)); if (chance(id * 3 + t * 7919) > p) return false; return (!g || W.spotUse[s] === 1 || chance(s * 17 + 3) < .85) && (unbarred(W, W.spotWay[s], s, true, w.roads) || W.spotUse[s] > 1) }
  /** What rain and snow leave of the people on a kind of way: a quarter fewer on the streets, nearly half in a downpour; parks and beaches empty, but for those who run or have a dog. */
  const dryer = (k: number) => 1 - fall * (k === BEACH ? .97 : k === PIER ? .85 : k === PATH || k === TRAIL || k === SEAWALL ? .6 : k === SQUARE ? .5 : .25) - (k < PATH || k === CROSSING ? .2 * pour : 0)
  function wants() {
    const n = around.n; want = new Float32Array(n); wantB.fill(0); let sum = 0, close = 0, seats = 0; const reach = REACH * (.6 + .4 * w.now.range)
    for (let k = 0; k < spotT.length; k++) { const W = ways[spotT[k]]; if (W && far(W.spotX[spotI[k]], W.spotY[spotI[k]], W.spotZ[spotI[k]]) < reach) seats += share(W, spotI[k]) }
    for (let i = 0; i < n; i++) { const W = ways[around.tile[i]]!, d = far(around.x[i], around.y[i], around.z[i]); if (d > reach + around.len[i] / 2) continue; const q = around.lone[i] ? 0 : dryer(W.kind[around.row[i]]) * around.dense[i] * around.len[i] * busy(RHYTHM[W.rhythm[around.row[i]]] ?? 'walk', hour) * w.now.range * (d < 150 ? 1 : 1 - .5 * (d - 150) / 300); want[i] = q; sum += q; if (d < 120) close += q }
    const most = MOST * w.now.range; let k = 1, c = 1; if (sum + seats > most) { const a = Math.max(most - seats - close, 0); k = Math.max(a / Math.max(sum - close, 1), .25); if (close + (sum - close) * k + seats > most) { c = Math.max((most - seats) / (close + (sum - close) * k), .2) } } scale = c
    wantAll = seats; for (let i = 0; i < n; i++) if (want[i]) { want[i] *= c * (far(around.x[i], around.y[i], around.z[i]) < 120 ? 1 : k); wantAll += want[i]; wantB[block(around.x[i], around.z[i])] += want[i] } wantHour = hour; wantRange = w.now.range; wantFall = fall + pour
  }
  /** fields without a goal */ const todo: number[] = [], queue: number[] = []; let key = new Float32Array(0)
  function rebuild() {
    const [ex, , ez] = w.now.eye; bx = ex; bz = ez; const was = around.build(ex, ez, REACH + 80); const T: number[] = [], S: number[] = []
    // spots near the camera, stops
    stops.length = 0; const byStop = new Map<number, Stop>()
    for (let i = 0; i < around.n; i++) { const W = ways[around.tile[i]]!, r = around.row[i]; if (was[i] < 0) full[around.tile[i]][r] = 0; for (let k = W.spot0[r]; k < W.spot0[r + 1]; k++) { const s = W.spots[k]; T.push(W.tile.no); S.push(s); if (W.spotUse[s] === 1) { const id = W.tile.no * ROWS + (W.spotGroup[s] || 100000 + s); let q = byStop.get(id); if (!q) { byStop.set(id, q = { tile: W.tile.no, spots: [], x: W.spotX[s], z: W.spotZ[s] }); stops.push(q) } q.spots.push(s) } } }
    for (const q of stops) { q.spots.sort((a, b) => a - b); const W = ways[q.tile]!; q.x = W.spotX[q.spots[0]]; q.z = W.spotZ[q.spots[0]] } for (const v of buses.values()) v.stop = -1
    spotT = Int32Array.from(T); spotI = Int32Array.from(S); wants()
    todo.length = 0; for (let g = 0; g < FIELDS; g++) if (around.root[g] < 0) todo.push(g)
    // stretches by block, to pick one from
    const n = around.n, B = new Int32Array(n), from = blockOf.from.fill(0); for (let i = 0; i < n; i++) from[(B[i] = block(around.x[i], around.z[i])) + 1]++; for (let i = 0; i < BLOCKS * BLOCKS; i++) from[i + 1] += from[i]; const next = from.slice(); blockOf.list = new Int32Array(n); for (let i = 0; i < n; i++) blockOf.list[next[B[i]]++] = i
  }
  /** Can the camera see some of this stretch (near enough to tell people)? */
  function glimpse(i: number) { const W = ways[around.tile[i]]!, r = around.row[i], L = W.len[r], n = Math.ceil(L / 15); for (let k = 0; k <= n; k++) { W.where(r, L * k / n); if (open(P.x, P.y, P.z)) return true } return false }
  /** Puts people on the stretches that have come within reach, as if they had been there all along: what one sees and what is near first, about `most` people or 5 ms a call. -> is there more to do? */
  function fill(most: number, seen: boolean) {
    const reach = REACH * (.6 + .4 * w.now.range); newX.length = newZ.length = queue.length = 0; if (key.length < around.n) key = new Float32Array(around.n + 500)
    for (let i = 0; i < around.n; i++) {
      const F = full[around.tile[i]], r = around.row[i], d = far(around.x[i], around.y[i], around.z[i]) - around.len[i] / 2; if (F[r]) { if (d > reach + 60) F[r] = 0; continue } if (d > reach) continue
      const g = d < NEAR && glimpse(i); if (seen && !g) continue; key[i] = d + (g ? 0 : 200); queue.push(i)
    }
    if (!queue.length) return false; queue.sort((a, b) => key[a] - key[b]); crowd.sort(w.now.eye[0], w.now.eye[2], slots.top, mode, x, z, vx, vz, rad); const until = slots.count + most, stop = performance.now() + SPARE.fill
    for (const i of queue) {
      if (slots.count >= until || performance.now() > stop) return true // the rest comes with the next step
      const r = around.row[i], W = ways[around.tile[i]]!, L = W.len[r]; full[around.tile[i]][r] = 1; if (W.kind[r] !== CROSSING && L > 1 && !around.lone[i]) for (let n = want[i] + rand(), k = 0; n >= 1 && k < 400; k++) { const s = rand() * L; W.where(r, s); if (far(P.x, P.y, P.z) > reach) { n--; continue } const f0 = rand() * 14 | 0, D = around.far[f0], e = D[2 * i] < D[2 * i + 1] ? -1 : D[2 * i] > D[2 * i + 1] ? 1 : rand() < .5 ? 1 : -1, l = come(W, r, s, e, time, -1); if (l >= 0) { field[l] = sort[l] ? field[l] : f0; trip[l] *= rand(); n -= size[l] } else n -= .5 }
      for (let k = W.spot0[r]; k < W.spot0[r + 1]; k++) { const s = W.spots[k]; if (W.taken[s] < 0 && filled(W, s)) occupy(W, s, time) }
    }
    return false
  }
  /** Someone who is at a spot already. */
  function occupy(W: Ways, s: number, born: number) {
    if (slots.count >= N - 8 || !clear(W.spotX[s], W.spotZ[s], .45)) return; const p = party(rand, SQUARE, W.crowd[W.spotWay[s]] / 5, hour, false), q = p.who[0]; let kind = q.what, g = q.gear; if (W.spotUse[s] === 2) { kind = CHILD; g = 0 } else if (kind === CHILD) kind = body('woman'); if (W.spotUse[s] === 3 || g === GEARS.dog || g === GEARS.stroller || g === GEARS.chair || g === GEARS.walker || g === GEARS.ears && W.spotGroup[s] || LIVELY.includes(W.spotAct[s])) g = 0
    const i = put(W.spotX[s], W.spotY[s], W.spotZ[s], W.spotYaw[s], kind, g, born); if (i < 0) return; pace[i] = Math.min(q.pace, 1.6); rad[i] = .3; W.taken[s] = i; aim[i] = s; aimT[i] = W.tile.no; size[i] = 1; sort[i] = 0; field[i] = rand() * 14 | 0; trip[i] = 0; line_[i] = .3 + .6 * rand(); sit(i, true); timer[i] *= rand(); note(x[i], z[i])
  }
  /** Twice a second: how many there are against how many there should be; who comes out of a door, who has to go. */
  function tend(span: number) {
    haveB.fill(0); const reach = REACH * (.6 + .4 * w.now.range)
    for (let i = 0; i < slots.top; i++) if (mode[i] && mode[i] !== DOG) { const d = far(x[i], y[i], z[i]); if (d > reach + 25) { gone(i); continue } if (!(mode[i] === STAY && why[i] === PLACE)) { let a = x[i], c = z[i]; if (mode[i] === WALK) { const v = ringW[lead[i] * RING + (at[i] & RING - 1)], W = ways[v >>> 22], L = W ? W.local[v & ROW_] : -1; if (L >= 0) { a = around.x[L]; c = around.z[L] } } haveB[block(a, c)]++ } }
    newX.length = newZ.length = 0
    for (let c = 0; c < BLOCKS; c++) for (let a = 0; a < BLOCKS; a++) {
      const B = c * BLOCKS + a; let q = 0, h = 0; for (let j = Math.max(c - 1, 0); j <= Math.min(c + 1, BLOCKS - 1); j++) for (let i = Math.max(a - 1, 0); i <= Math.min(a + 1, BLOCKS - 1); i++) { q += wantB[j * BLOCKS + i]; h += haveB[j * BLOCKS + i] }
      const over = haveB[B] - wantB[B]; excess[B] = h > q * 1.1 + .7 && over > 0 ? Math.min((h - q) / (q + 1) + over / (wantB[B] + 2), 4) : 0
      if (!wantB[B] || q - h < .7 || over > .3) continue
      const from = blockOf.from[B], n = blockOf.from[B + 1] - from; let need = Math.min(Math.max(-over, (q - h) / 9) * span / 9, 6); if (!n) continue
      for (need += rand(); need >= 1; need--) for (let t = 0; t < 10; t++) {
        const L = blockOf.list[from + (rand() * n | 0)], W = ways[around.tile[L]]!, r = around.row[L]; if (W.kind[r] === CROSSING || around.lone[L] || rand() * .3 > around.dense[L] * 3 + .02) continue
        const doors = W.door0[r + 1] - W.door0[r], d = rand() < .5 ? 1 : -1
        if (doors) { const e = W.doors[W.door0[r] + (rand() * doors | 0)]; if (fits(W.doorKind[e], true) && unbarred(W, r, e, false, w.roads) && clear(W.doorX[e], W.doorZ[e], 1.2) && come(W, r, W.doorAt[e], d, time, e) >= 0) break }
        else { const s = rand() * W.len[r]; W.where(r, s); const D = far(P.x, P.y, P.z); if (!open(P.x, P.y, P.z) && D > 45 && D < reach && come(W, r, s, d, time, -1) >= 0) break }
      }
    }
    // too many where nobody looks: some are no longer there
    for (let k = 0; k < 40; k++) { const i = rand() * slots.top | 0; if (!mode[i] || mode[i] === DOG || mode[i] === STAY || size[lead[i]] > 1) continue; const B = block(x[i], z[i]); if (excess[B] > .3 && rand() < .5 * excess[B] && !open(x[i], y[i], z[i]) && far(x[i], y[i], z[i]) > 60) gone(i) }
    // places that should be taken and are not: straight away where nobody looks (nearby, those who pass see to it)
    for (let k = 0, m = Math.min(spotT.length, 60); k < m; k++) { spotTurn = (spotTurn + 1) % spotT.length; const W = ways[spotT[spotTurn]], s = spotI[spotTurn]; if (W && W.taken[s] < 0 && filled(W, s) && !open(W.spotX[s], W.spotY[s], W.spotZ[s])) { const d = far(W.spotX[s], W.spotY[s], W.spotZ[s]); if (d < reach && d > 45) occupy(W, s, time) } }
  }
  /** It begins to rain: about half of those with nothing in their hands get out an umbrella, one after another within a minute or so. */
  function brollies(span: number) {
    for (let i = 0; i < slots.top; i++) if (mode[i] && mode[i] !== DOG) {
      if (more[i] === GEARS.brolly) { rad[i] = fall > .15 ? .45 : .3; continue }
      if (fall < .15 || more[i] || rank[i] === 1 || what[i] === CHILD || pace[i] > 2.1 || mode[i] === STAY && seat[i] > 0 || seed[i] % 100 > (SKY.snow ? 20 : 50) || rand() > span / 40) continue
      more[i] = GEARS.brolly; look[i * LOOK + MORE] = more[i]; rad[i] = .45; self.news = true
    }
  }
  /** Buses at stops: some get off, those who wait get on one after another. */
  function ride() {
    for (const k of buses.keys()) if (!w.bus.has(k)) buses.delete(k)
    for (const [k, B] of w.bus) {
      let q = buses.get(k); if (!q || q.stop < 0) { let best = -1, c = 625; for (let s = 0; s < stops.length; s++) { const a = stops[s].x - B.x, d = stops[s].z - B.z, e = a * a + d * d, off = a * Math.cos(B.yaw) - d * Math.sin(B.yaw) /* to the right of its door */; if (e < c && off > -1 && off < 9) /* nobody runs to it from over the road */ { c = e; best = s } } if (q) q.stop = best; else buses.set(k, q = { stop: best, off: Math.round(rand() * rand() * 7 * busy('bus', hour) * (B.long ? 1.6 : 1)), next: 0, back: 0, on: 0 }) }
      if (q.stop < 0 || far(B.x, B.y, B.z) > REACH - 20) continue; { const S = stops[q.stop], W = ways[S.tile]; if (!W) continue; served.set(S.tile * ROWS + W.spotGroup[S.spots[0]], step) } q.next -= dt; q.back -= dt
      const S = stops[q.stop], W = ways[S.tile]!, sx = -Math.sin(B.yaw), sz = -Math.cos(B.yaw), lx = -Math.cos(B.yaw), lz = Math.sin(B.yaw) // ahead, left of the bus
      if (q.off > 0 && q.back <= 0) { // out by the back door, five metres behind the front one, while others get in at the front
        q.off--; q.back = .9 + .7 * rand(); const px = B.x - sx * 5.6 + lx * .7, pz = B.z - sz * 5.6 + lz * .7; if (!clear(px, pz, .7)) continue; const row = W.spotWay[S.spots[0]], p = party(rand, SIDEWALK, 30, hour, false); p.who.length = 1; if (p.dog || p.who[0].pace > 2) continue
        const l = put(px, B.y + .15, pz, Math.atan2(lx, lz), p.who[0].what === CHILD ? body('woman') : p.who[0].what, p.who[0].gear, time); if (l < 0) continue; pace[l] = p.who[0].pace; rad[l] = p.who[0].r; sort[l] = p.sort; const d = rand() < .5 ? 1 : -1; field[l] = p.sort === 2 ? 20 : rand() * 14 | 0; trip[l] = 80 + 300 * rand(); line_[l] = .3 + .6 * rand(); ringW[l * RING] = W.tile.no * ROWS + row; ringD[l * RING] = d; planned[l] = 1
        W.where(row, W.spotAt[S.spots[0]]); const a = px - P.x, c = pz - P.z; join(l, W, row, clamp(W.spotAt[S.spots[0]] + a * P.hx + c * P.hz, 0, W.len[row]), d); if (W.local[row] >= 0) better(l, W.local[row], d); continue
      }
      if (q.next <= 0) for (const s of S.spots) { const i = W.taken[s]; if (i < 0 || mode[i] !== STAY || why[i] !== PLACE || !react[i]) continue; if (q.on++ > 25) break; const l = lead[i]; if (l !== i || size[i] > 1) { for (let j = 0; j < slots.top; j++) if (mode[j] && lead[j] === i && j !== i && mode[j] !== DOG) apart(j); if (l !== i) apart(i) } W.taken[s] = -1; aim[i] = -1; if (seat[i]) { y[i] = W.spotY[s]; seat[i] = 0 } leg(i, B.x + lx * .9, B.y + .15, B.z + lz * .9, BOARD); q.next = 1.3 + .9 * rand(); break }
    }
    // the bus has gone: whoever was on the way to it waits on, unless they are in the door already
    if (step % 5 === 0) for (let i = 0; i < slots.top; i++) if (mode[i] === LEG && why[i] === BOARD) { let there = false; for (const B of w.bus.values()) { const a = B.x - tx[i], c = B.z - tz[i]; if (a * a + c * c < 2) { there = true; break } } if (!there) { const a = tx[i] - x[i], c = tz[i] - z[i]; if (a * a + c * c < 1.2) gone(i); else again(i) } }
  }
  /** Back to a place at the stop. */
  function again(i: number) { for (const S of stops) { const W = ways[S.tile]!; const a = S.x - x[i], c = S.z - z[i]; if (a * a + c * c > 900) continue; for (const s of S.spots) if (W.taken[s] < 0) { W.taken[s] = i; aim[i] = s; aimT[i] = S.tile; goal[i] = SPOT; const q = W.spotSeat[s] ? .5 : 0; leg(i, W.spotX[s] - Math.sin(W.spotYaw[s]) * q, W.spotY[s], W.spotZ[s] - Math.cos(W.spotYaw[s]) * q, TAKE); return } } }
  const counted = new Map<number, number>()
  /** Somebody is on crossing r, or will be soon, from a to b metres after its start. */
  const people = (W: Ways, r: number, a: number, b: number) => { const k = W.tile.no * ROWS + r; counted.set(k, (counted.get(k) ?? 0) | parts(W.len[r], a, b)) }
  /** How far ahead of somebody on a crossing drivers leave free: what he walks while a car sets off and gets over it; more where no light tells them that people cross */
  const ahead = (i: number, guard: number) => .8 + (guard === 1 ? 3.4 : 4.5) * Math.max(speed[i], .7)

  // ---------------------------------------------------------------- the step
  /** Tiles that went, and one that came. -> are there more? */
  function sync() {
    const T = w.walks.tiles; let lost = false, one = false, rest = false
    for (let n = 0; n < Math.max(T.length, ways.length); n++) { const t = T[n], W = ways[n]; if (W && W.tile !== t) { for (let i = 0; i < slots.top; i++) if (mode[i] && mode[i] !== DOG) { const l = lead[i]; let mine = aim[i] >= 0 && aimT[i] === n; for (let k = Math.max(planned[l] - RING, 0); k < planned[l] && !mine; k++) mine = ringW[l * RING + (k & RING - 1)] >>> 22 === n; if (mine) gone(i) } ways[n] = undefined; lost = true } if (t && !ways[n]) { if (one) { rest = true; continue } one = true; ways[n] = new Ways(t); full[n] = new Uint8Array(ways[n]!.n) } }
    if (lost) { kerbs.length = 0; kerbOf.clear(); hold.fill(0) } else { /* kerbs at the edge of a tile that has just come: work them out again when nobody uses them */ for (const [id, k] of kerbOf) if (kerbs[k]!.who.every(v => v < 0)) { kerbOf.delete(id); kerbs[k] = undefined } }
    return rest
  }
  function tick(span: number) {
    const now = w.now, e = now.eye, rain = now.rain ?? 0, snow = now.snow ?? 0; fall = SKY.fall = Math.min(Math.max(rain / .12, snow / .12), 1); pour = clamp((rain - .3) / .5, 0, 1); SKY.snow = snow > rain ? 1 : 0; hour = now.hour; time = now.time; dt = span; crossings.length = 0
    if (Math.abs(e[0] - lastX) + Math.abs(e[2] - lastZ) > 400) { stage = 1; bx = 1e9; for (let i = 0; i < slots.top; i++) if (mode[i] && mode[i] !== DOG) gone(i); for (const F of full) F?.fill(0); self.count = 0; w.nFolk = 0; w.on.clear(); counted.clear(); clearing.clear() } lastX = e[0]; lastZ = e[2]
    // no step does more than one of the big things
    if (dirty && stage < 3) { dirty = sync(); bx = 1e9; if (stage) { stage = 1; return } }
    else if (stage < 3 && (e[0] - bx) ** 2 + (e[2] - bz) ** 2 > 60 * 60) { rebuild(); unfilled = true; if (stage) { stage = around.n ? 2 : 1; return } }
    else if (todo.length) for (let k = 0; k < (stage ? 5 : 2) && todo.length; k++) around.field(want, rand, todo.shift()!)
    else if (stage === 2) stage = 3
    else if (!stage && step % 50 === 0 && (Math.abs(hour - wantHour) > .04 || Math.abs(fall + pour - wantFall) > .05 || now.range !== wantRange || step % 200 === 0)) wants()
    if (stage === 3) { if (!fill(150, true)) { stage = 4; warm = 50; sorted = 0 } return }
    if (stage === 4) {
      const stop = performance.now() + SPARE.warm; for (; sorted < around.n && performance.now() < stop; sorted++) if (around.kind[sorted] === CROSSING) { const W = ways[around.tile[sorted]]!, r = around.row[sorted]; kerb(W, r, 0); kerb(W, r, 1) } if (sorted < around.n) return // the places to wait first
      for (let k = Math.max(4, 5000 / (slots.count + 1) | 0); k > 0 && warm > 0 && performance.now() < stop; k--) { warm--; dt = .3; time = ((now.time - warm * .3) % 3600 + 3600) % 3600; go() } dt = span; time = now.time; if (warm > 0) return
      stage = 0; for (let i = 0; i < slots.top; i++) if (mode[i]) { fresh[i] = 1; look[i * LOOK + WHAT] = what[i]; look[i * LOOK + BORN] = time } self.news = true; self.count = slots.count; step++; return
    }
    if (stage) { step++; return }
    self.count = slots.count; if (unfilled || step % 5 === 0) unfilled = fill(150, false)
    if (around.n) { if (step % 4 === 1 && !todo.length) around.field(want, rand); if (step % 5 === 0) tend(5 * span); if (step % 10 === 7) brollies(10 * span) }
    if (w.bus.size || buses.size) ride()
    go(); self.count = slots.count
    // tell the traffic
    w.nFolk = nFolk; nFolk = 0
    for (const k of w.on.keys()) if (!counted.has(k)) w.on.delete(k); for (const [k, n] of counted) w.on.set(k, n); counted.clear()
  }
  function go() {
    step++; const e = w.now.eye; if (w.now.foot) { mode[N] = WALK; x[N] = e[0]; z[N] = e[2]; const a = (e[0] - userX) / dt, c = (e[2] - userZ) / dt, k = a * a + c * c < 36 ? 1 : 0; vx[N] = a * k; vz[N] = c * k; rad[N] = .45 } else mode[N] = FREE; userX = e[0]; userZ = e[2]
    crowd.sort(e[0], e[2], N + 1, mode, x, z, vx, vz, rad)
    for (let i = 0, n = slots.top; i < n; i++) if (mode[i] === DOG) hound(i); else if (mode[i]) { if (lead[i] === i) behind[i] *= .5; person(i) }
    for (const [k, n] of jam) if (n > 2 && !clearing.has(k)) clearing.set(k, step); jam.clear(); for (const [k, s] of clearing) if (step - s > 450) clearing.delete(k)
  }
  function write(out: Float32Array) {
    for (let i = 0, n = slots.top; i < n; i++) if (mode[i]) {
      const k = i * MOVE, still = speed[i] < .03; let a = pose[i]; if (mode[i] === WALK || mode[i] === LEG) a = more[i] === GEARS.stroller ? A.push : more[i] === GEARS.dog ? A.lead : still ? hold[i] ? waiting(i) : A.stand : speed[i] > 2.1 ? A.run : A.walk; else if (mode[i] === DOG && !still) a = speed[i] > 2.1 ? A.run : A.walk
      out[k] = x[i]; out[k + 1] = y[i]; out[k + 2] = z[i]; out[k + 3] = yaw[i] = turnTo(0, yaw[i]); out[k + 4] = seat[i] > 0 ? seat[i] : still ? clamp(climb[i], -.24, .24) : climb[i]; out[k + 5] = still ? 0 : speed[i]; out[k + 6] = way[i]; out[k + 7] = (fresh[i] ? FRESH : 0) + a * POSE; fresh[i] = 0
    }
  }
  /** At the kerb: most just stand, some look at their phone; those who came together talk. */
  function waiting(i: number) { const l = lead[i]; if (size[l] > 1) return (Math.floor(time / 4 + seed[l]) + rank[i]) % size[l] ? A.listen : A.talk; return seed[i] % 5 === 0 ? A.phone : A.stand }
  return self
}
