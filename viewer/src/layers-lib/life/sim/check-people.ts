import { BITS, BORN, FRESH, LOOK, MOVE, PITCH, POSE, SEED, SLOTS, SPEED, STEP, WAY, WHAT, WRAP, X, Y, YAW, Z } from '../state'
import { busy, signal, type Rhythm } from '../../../core/pace'
import { ACT } from '../people/kinds'
import { Faults, Near, type Check, type Frame } from './run'
import { CAR, type World } from './world'
/** People: goes by the states handed to the page and the tiles' own geometry, never by what walkers.ts thinks it is doing. */
const SQ = 8, DOG = 5, RHYTHM: Rhythm[] = ['walk', 'leisure', 'evening'], sq = (x: number, z: number) => Math.floor(x / SQ) * 100003 + Math.floor(z / SQ), wrap = (d: number) => ((d + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI
interface Seg { ax: number; az: number; dx: number; dz: number; L: number; ay: number; ey: number; l0: number; l1: number; r0: number; r1: number; first: boolean; last: boolean; road: boolean; kind: number; guard: number; sig: number[]; id: number; at: number; long: number }
interface Point { x: number; z: number; /** where it leaves the walkway */ fx: number; fz: number; dead?: boolean }
export class CheckPeople implements Check {
  f = new Faults('jumps', 'into each other', 'outside the band', 'beside the map\'s kerb', 'on the road', 'its walkway lies on the road', 'against the hand', 'waits on the roadway', 'off the ground', 'turns too fast', 'spins', 'stands for nothing', 'turns back', 'appears in view', 'vanishes in view', 'feet slide', 'through the user'); near = new Near(); n = 0; /** until then people may come up anywhere */ calm = 0; pairs = new Map<number, number>()
  segs = new Map<number, Seg[]>(); doors = new Map<number, Point[]>(); spots = new Map<number, Point[]>(); ends = new Map<number, Point[]>(); lanes = new Map<number, Seg[]>(); version = -1
  was = new Float32Array(SLOTS * 2).fill(-1); stillX = new Float32Array(SLOTS); stillZ = new Float32Array(SLOTS); stillT = new Float32Array(SLOTS); waited = new Float32Array(SLOTS); spun = new Float32Array(SLOTS); trail = new Float32Array(SLOTS * 24); wayX = new Float32Array(SLOTS); wayZ = new Float32Array(SLOTS); crossing = new Int32Array(SLOTS).fill(-1); said = new Map<string, number>(); slid = new Float32Array(SLOTS); outside = new Uint8Array(SLOTS); lost = new Uint8Array(SLOTS); /** when last seen off every crossing */ entered = new Float32Array(SLOTS)
  sums = { have: 0, want: 0, haveNear: 0, wantNear: 0, steps: 0, walk: 0, sit: 0, stand: 0, dogs: 0, run: 0, crossed: 0, minUser: 99 }; eyeX = 1e9; eyeZ = 1e9
  /** the same slot is told of once in 20 s */
  tell(what: string, f: Frame, i: number, more = '') { const k = what + i, t = this.said.get(k); if (t !== undefined && f.t - t < 20) return; this.said.set(k, f.t); const m = f.is[1], a = i * MOVE; this.f.add(what, f, m[a + X], m[a + Z], `slot ${i} ${ACT[m[a + BITS] / POSE & 31]} ${more}`) }
  index(f: Frame) {
    const v = f.w.walks.version * 1000 + f.w.roads.version; if (v === this.version) return; this.version = v; for (const m of [this.segs, this.doors, this.spots, this.ends, this.lanes]) m.clear()
    const into = <T>(m: Map<number, T[]>, x: number, z: number, t: T) => { const k = sq(x, z), l = m.get(k); if (l) l.push(t); else m.set(k, [t]) }, spread = (m: Map<number, Seg[]>, s: Seg, room: number) => { const x0 = Math.min(s.ax, s.ax + s.dx * s.L) - room, x1 = Math.max(s.ax, s.ax + s.dx * s.L) + room, z0 = Math.min(s.az, s.az + s.dz * s.L) - room, z1 = Math.max(s.az, s.az + s.dz * s.L) + room; for (let x = Math.floor(x0 / SQ); x <= Math.floor(x1 / SQ); x++) for (let z = Math.floor(z0 / SQ); z <= Math.floor(z1 / SQ); z++) into(m, x * SQ + 1, z * SQ + 1, s) }
    const lines = (net: 'walks' | 'roads', g: (w: number) => Seg, room: (w: number, i: number) => [number, number], m: Map<number, Seg[]>) => { for (const t of f.w[net].tiles) if (t) { const first = t.t.first.data, q = t.t.xz.data, h = t.t.y.data; cur = t; for (let w = 0; w < first.length - 1; w++) { const base = g(w); let at = 0, long = 0; for (let i = first[w]; i < first[w + 1] - 1; i++) long += Math.hypot(q[2 * i + 2] - q[2 * i], q[2 * i + 3] - q[2 * i + 1]) / 20; for (let i = first[w]; i < first[w + 1] - 1; i++) { const ax = t.x + q[2 * i] * .05, az = t.z + q[2 * i + 1] * .05, dx = t.x + q[2 * i + 2] * .05 - ax, dz = t.z + q[2 * i + 3] * .05 - az, L = Math.hypot(dx, dz) || 1e-3, [l0, r0] = room(w, i), [l1, r1] = room(w, i + 1); spread(m, { ...base, ax, az, dx: dx / L, dz: dz / L, L, ay: h[i] * .025 - 50, ey: h[i + 1] * .025 - 50, l0, l1, r0, r1, first: i === first[w], last: i === first[w + 1] - 2, at, long }, Math.max(-l0, r0, -l1, r1, 0) + .5); at += L } } } }
    let cur = f.w.walks.tiles.find(t => t)!; const blank = { ax: 0, az: 0, dx: 0, dz: 0, L: 0, ay: 0, ey: 0, l0: 0, l1: 0, r0: 0, r1: 0, first: false, last: false, road: false, at: 0, long: 0 }
    lines('walks', w => ({ ...blank, road: !!cur.t.road?.data[w], kind: cur.t.kind.data[w], guard: cur.t.guard.data[w], sig: [0, 1, 2].map(k => cur.t.sig.data[3 * w + k]), id: cur.no * 4194304 + w }), (_, i) => [cur.t.band.data[2 * i] * .1, cur.t.band.data[2 * i + 1] * .1], this.segs)
    lines('roads', w => ({ ...blank, kind: cur.t.kind.data[w], guard: 0, sig: [], id: w }), w => [-cur.t.width.data[w] / 20, cur.t.width.data[w] / 20], this.lanes)
    for (const t of f.w.walks.tiles) if (t) {
      const first = t.t.first.data, q = t.t.xz.data, point = (w: number, s: number): [number, number] => { for (let i = first[w]; i < first[w + 1] - 1; i++) { const x = q[2 * i] * .05, z = q[2 * i + 1] * .05, dx = q[2 * i + 2] * .05 - x, dz = q[2 * i + 3] * .05 - z, L = Math.hypot(dx, dz) || 1e-3; if (s <= L || i === first[w + 1] - 2) { const g = Math.min(s / L, 1); return [t.x + x + dx * g, t.z + z + dz * g] } s -= L } return [0, 0] }
      for (const [k, m] of [['door', this.doors], ['spot', this.spots]] as const) { const d = t.t[k]?.data, p = t.t[k + '_xz']?.data; if (d) for (let i = 0; i < d.length / 2; i++) { const x = t.x + p[2 * i] * .05, z = t.z + p[2 * i + 1] * .05, [fx, fz] = point(d[2 * i], d[2 * i + 1] * .1), e = { x, z, fx, fz }; for (let a = 0, n = Math.ceil(Math.hypot(fx - x, fz - z) / SQ) + 1, done = new Set<number>(); a <= n; a++) { const u = x + (fx - x) * a / n, v = z + (fz - z) * a / n, c = sq(u, v); if (!done.has(c)) { done.add(c); into(m, u, v, e) } } } }
      const l0 = t.t.link0.data; for (let w = 0; w < first.length - 1; w++) for (let e = 0; e < 2; e++) { const i = e ? first[w + 1] - 1 : first[w], x = t.x + q[2 * i] * .05, z = t.z + q[2 * i + 1] * .05; into(this.ends, x, z, { x, z, fx: x, fz: z, dead: l0[2 * w + e] === l0[2 * w + e + 1] }) }
    }
  }
  /** the best of the squares round a place */
  least<T>(m: Map<number, T[]>, x: number, z: number, g: (t: T) => number) { let b = 1e9; for (let a = -SQ; a <= SQ; a += SQ) for (let c = -SQ; c <= SQ; c += SQ) for (const t of m.get(sq(x + a, z + c)) ?? []) b = Math.min(b, g(t)); return b }
  toLine = (x: number, z: number) => (p: Point) => { const dx = p.fx - p.x, dz = p.fz - p.z, q = dx * dx + dz * dz || 1, f = Math.max(-3.4 / Math.sqrt(q), Math.min(1, ((x - p.x) * dx + (z - p.z) * dz) / q)); return Math.hypot(x - p.x - dx * f, z - p.z - dz * f) }
  step(f: Frame) {
    const m = f.is[1], o = f.was[1], look = f.look[1], now = f.w.now, [ex, ey, ez] = now.eye, [gx, gy, gz] = now.gaze, s = this.sums, n = this.n++, near = (list: Point[] | undefined, x: number, z: number, r: number) => list?.some(p => Math.hypot(p.x - x, p.z - z) < r)
    const tiles = Math.floor(this.version / 1000); this.index(f); void near; const fresh = Math.floor(this.version / 1000) !== tiles || Math.hypot(ex - this.eyeX, ez - this.eyeZ) > 60 // a tile has come, or the camera has jumped: nobody was here before
    const bus = (x: number, z: number) => { for (const b of f.w.bus.values()) if (Math.hypot(b.x - x, b.z - z) < 9) return true; return false }, seen = (x: number, y: number, z: number) => { const a = x - ex, b = y + 1 - ey, c = z - ez, d = Math.hypot(a, b, c); return d < 250 && (a * gx + b * gy + c * gz) / d > .5 }
    this.eyeX = ex; this.eyeZ = ez; if (fresh || !n) this.calm = f.t + 4 /* the simulation fills the place over a second or two, so that no step is long */; if (fresh) this.was.fill(-1)
    let have = 0, close = 0
    for (let i = 0; i < SLOTS; i++) {
      const a = i * MOVE, k = i * LOOK, id = look[k + SEED] + look[k + BORN] * 65537, there = look[k + WHAT] >= 0, was = this.was[2 * i] >= 0, same = there && was && this.was[2 * i + 1] === Math.fround(id), x = m[a + X], z = m[a + Z], y = m[a + Y]
      if (n && was && !same) { const X0 = o[a + X], Z0 = o[a + Z]; if (this.was[2 * i] !== DOG && seen(X0, o[a + Y], Z0) && this.least(this.doors, X0, Z0, p => Math.hypot(p.x - X0, p.z - Z0)) > 3 && !bus(X0, Z0)) this.f.add('vanishes in view', f, X0, Z0, `slot ${i}`) }
      if (f.t > this.calm && there && !same && look[k + WHAT] !== DOG && seen(x, y, z) && this.least(this.doors, x, z, p => Math.hypot(p.x - x, p.z - z)) > 4.5 && !bus(x, z)) this.tell('appears in view', f, i, `${Math.hypot(x - ex, z - ez).toFixed(0)} m away`)
      this.was[2 * i] = there ? look[k + WHAT] : -1; this.was[2 * i + 1] = id; if (!there) continue
      const dog = look[k + WHAT] === DOG, bits = m[a + BITS], pitch = m[a + PITCH], v = m[a + SPEED], seated = v === 0 && pitch > .245, act = ACT[bits / POSE & 31]
      if (n && same && !(bits & FRESH)) {
        const d = Math.hypot(x - o[a + X], z - o[a + Z]), turn = Math.abs(wrap(m[a + YAW] - o[a + YAW])); if (d > (dog ? .6 : .4)) this.tell('jumps', f, i, d.toFixed(2) + ' m'); if (turn / STEP > 3.6) this.tell('turns too fast', f, i, (turn / STEP * 57.3).toFixed(0) + ' deg/s')
        let on = m[a + WAY] - o[a + WAY]; if (on < -WRAP / 2) on += WRAP; this.slid[i] = this.slid[i] * .9 + Math.abs(d - on); if (this.slid[i] > .45 && !(o[a + SPEED] === 0 && (seated || v === 0))) { this.tell('feet slide', f, i, `${d.toFixed(2)} m, legs ${on.toFixed(2)} m`); this.slid[i] = 0 }
        this.spun[i] = this.spun[i] * .99 + Math.abs(wrap(m[a + YAW] - o[a + YAW])); if (this.spun[i] > 11 && !dog) { this.tell('spins', f, i); this.spun[i] = 0 }
      } else { this.stillT[i] = f.t; this.stillX[i] = x; this.stillZ[i] = z; this.slid[i] = this.spun[i] = 0; this.crossing[i] = -1; this.outside[i] = 0; this.trail.fill(NaN, i * 24, i * 24 + 24); if (!n || !same) this.lost[i] = 0 }
      if (dog) { s.dogs++; continue }
      const de = Math.hypot(x - ex, y - ey, z - ez); if (de < 450) have++; if (de < 120) close++; if (v > 2.1) s.run++; else if (v > .1) s.walk++; else if (seated || act === 'sit on ground' || act === 'lie') s.sit++; else s.stand++
      if (now.foot) { const d = Math.hypot(x - ex, z - ez); s.minUser = Math.min(s.minUser, d); if (d < .4) this.tell('through the user', f, i) }
      if (Math.hypot(x - this.stillX[i], z - this.stillZ[i]) > .3) { this.stillX[i] = x; this.stillZ[i] = z; this.stillT[i] = f.t }
      if ((n + i) % 5 === 0) {
        // where is this on the walkways?
        let best = 1e9, out = 1e9, ground = 1e9, cross: Seg | undefined, along = 0, side_ = false, loose = false /* also on a crossing without a signal, that starts at the same corner */; const sigs: number[][] = [], list = this.segs.get(sq(x, z)) ?? []
        for (const g of list) {
          const px = x - g.ax, pz = z - g.az, t = px * g.dx + pz * g.dz, r = pz * g.dx - px * g.dz, c = Math.max(0, Math.min(1, t / g.L)), more = g.kind === 3 ? .4 : 0 /* the map says 2.4 m for every crossing; where many meet they use its edges */, l = g.l0 + (g.l1 - g.l0) * c - more, R = g.r0 + (g.r1 - g.r0) * c + more, side = Math.max(l - r, r - R, 0), past = Math.max(-t, t - g.L, 0), e = past > 0 ? (past < Math.max(-l, R) + .3 && Math.hypot(past, r) < Math.max(-l, R, .3) + .3 ? 0 : Math.hypot(past, side)) : side
          const up = Math.abs(g.ay + (g.ey - g.ay) * c - y), E = e + (up > 2.5 ? 1 : 0) /* under or over a bridge: only if nothing else is near */; if (E < best - 1e-4 || E < best + .02 && up < ground) { best = E; out = e; ground = up }
          if (g.kind !== 3 && past < .3 && side < .1) side_ = true
          if (g.kind === 3 && past < .3 && side < .1) { cross = g; along = g.at + t; if (g.guard === 1) sigs.push(g.sig); else loose = true }
        }
        const onLeg = Math.min(this.least(this.doors, x, z, this.toLine(x, z)), this.least(this.spots, x, z, this.toLine(x, z)))
        if (out > .25 && onLeg > 1.3 && !bus(x, z) && !(out < 3 && this.byCar(f, x, z))) { if (++this.outside[i] > 1) this.tell(out < 1 && list.some(g => g.kind === 3 && (Math.hypot(x - g.ax, z - g.az) < 3 && g.at < .1 || Math.hypot(x - g.ax - g.dx * g.L, z - g.az - g.dz * g.L) < 3 && g.at + g.L > g.long - .1)) ? 'beside the map\'s kerb' /* narrower there than any lowered kerb is: the simulation takes 1.8 m */ : 'outside the band', f, i, out < 1e8 ? out.toFixed(2) + ' m' : 'far') } else this.outside[i] = 0
        if (out < .1 && onLeg > 1.2 && ground > .2 && !seated) this.tell('off the ground', f, i, ground.toFixed(2) + ' m')
        // on a crossing, and since when?
        const inside = cross && !side_ && along > 1 && along < cross.long - 1 // a corner of one's own sidewalk may touch the first metre
        if (inside) { if (this.crossing[i] !== cross!.id) { if (n > 20 && this.crossing[i] === -1 && this.lost[i]) { s.crossed++; if (cross!.guard === 1) { let ok = false; for (let t = f.t; t > this.entered[i] - 1.2; t -= .3) ok ||= sigs.some(g => signal(now.time - f.t + t, g[0], g[1], g[2]).walk); if (!ok && !loose && v > 0) this.tell('against the hand', f, i, `sig ${cross!.sig}`) } } this.crossing[i] = cross!.id } }
        else if (side_ && !cross) { this.crossing[i] = -1; this.entered[i] = f.t }
        if (inside && !(cross!.guard === 2) && f.t - this.stillT[i] > 4 && this.waited[i] !== this.stillT[i] && !this.byCar(f, x, z)) { this.waited[i] = this.stillT[i]; this.tell('waits on the roadway', f, i) }
        this.lost[i] = 1
        if (!cross && !(out < .3 && list.some(g => g.road)) && !this.byCar(f, x, z)) for (const g of this.lanes.get(sq(x, z)) ?? []) { if (g.kind > 2) continue; const px = x - g.ax, pz = z - g.az, t = px * g.dx + pz * g.dz, up = Math.abs(g.ay + (g.ey - g.ay) * Math.max(0, Math.min(1, t / g.L)) - y), r = Math.abs(pz * g.dx - px * g.dz); if (up < 2 /* not under or over a bridge */ && t > 0 && t < g.L && r < g.r0 - .35 && !bus(x, z)) { this.tell(out < .1 ? 'its walkway lies on the road' : 'on the road', f, i, `${out < 1e8 ? out.toFixed(2) : 'far'} m outside the walkway`); break } }
        // standing for nothing
        if (f.t - this.stillT[i] > 60 && !seated && this.least(this.spots, x, z, p => Math.hypot(p.x - x, p.z - z)) > .8 && !(f.t - this.stillT[i] < 90 && list.some(g => g.kind === 3) )) { this.tell('stands for nothing', f, i); this.stillT[i] = f.t }
      }
      // turning back: treads the same ground again within 12 s, having been more than 3 m away, though no end, door or spot is near
      if ((n + i) % 10 === 0) {
        const j = i * 24, w = this.trail; w.copyWithin(j, j + 2, j + 24); w[j + 22] = x; w[j + 23] = z; let far = 0
        for (let k = 20; k >= 0; k -= 2) { if (Number.isNaN(w[j + k])) break; const d = Math.hypot(w[j + k] - x, w[j + k + 1] - z); far = Math.max(far, d); if (d > .6 || far < 3) continue; if (this.least(this.ends, x, z, p => p.dead ? Math.hypot(p.x - x, p.z - z) : 1e9) > 12 && Math.min(this.least(this.doors, x, z, this.toLine(x, z)), this.least(this.spots, x, z, this.toLine(x, z))) > 2) { this.tell('turns back', f, i); w.fill(NaN, j, j + 22) } break }
      }
    }
    if (n % 5 === 0) { this.near.fill(m, look); for (let i = 0; i < SLOTS; i++) if (look[i * LOOK + WHAT] >= 0) { const a = i * MOVE; this.near.each(m[a + X], m[a + Z], j => { if (j > i && Math.abs(m[a + Y] - m[j * MOVE + Y]) < 1.5 && Math.hypot(m[a + X] - m[j * MOVE + X], m[a + Z] - m[j * MOVE + Z]) < (look[i * LOOK + WHAT] === DOG || look[j * LOOK + WHAT] === DOG ? .22 : .35)) { const k = i * SLOTS + j, t = this.pairs.get(k); this.pairs.set(k, f.t); if (t === undefined || f.t - t > 10) this.f.add('into each other', f, m[a + X], m[a + Z], `slots ${i} ${j}, ${Math.hypot(m[a + X] - m[j * MOVE + X], m[a + Z] - m[j * MOVE + Z]).toFixed(2)} m, ${ACT[m[a + BITS] / POSE & 31]} ${ACT[m[j * MOVE + BITS] / POSE & 31]}`) } }) } }
    if (n % 50 === 0) { // how many there should be, by the table alone (without those who sit and stand at spots)
      let want = 0, wantNear = 0; for (const t of f.w.walks.tiles) if (t) { const first = t.t.first.data, q = t.t.xz.data, h = t.t.y.data, c = t.t.crowd.data, y = t.t.rhythm.data; for (let w = 0; w < first.length - 1; w++) for (let i = first[w]; i < first[w + 1] - 1; i++) { const L = Math.hypot(q[2 * i + 2] - q[2 * i], q[2 * i + 3] - q[2 * i + 1]) * .05, d = Math.hypot(t.x + q[2 * i] * .05 - ex, h[i] * .025 - 50 - ey, t.z + q[2 * i + 1] * .05 - ez), p = L * c[w] / 500 * busy(RHYTHM[y[w]], now.hour); if (d < 450) want += p; if (d < 120) wantNear += p } }
      s.want += want; s.wantNear += wantNear; s.have += have; s.haveNear += close; s.steps++
    }
  }
  /** Is a vehicle on or before a crossing here? One walks round it. */
  private byCar(f: { w: World }, x: number, z: number) { const C = f.w.cars; for (let k = 0; k < f.w.nCars * CAR; k += CAR) { const dx = x - C[k], dz = z - C[k + 1], s = Math.sin(C[k + 2]), c = Math.cos(C[k + 2]); if (Math.hypot(Math.max(Math.abs(dx * s + dz * c) - C[k + 3], 0), Math.max(Math.abs(dx * c - dz * s) - C[k + 4], 0)) < 1.2) return true } return false }
  report() { const s = this.sums, k = s.steps || 1, all = s.walk + s.run + s.sit + s.stand || 1, p = (v: number) => Math.round(v / all * 100) + ' %'; return { ...this.f.n, 'crowd within 120 m': `${Math.round(s.haveNear / k)} (the table asks for ${Math.round(s.wantNear / k)} on foot)`, 'crowd within 450 m': `${Math.round(s.have / k)} (${Math.round(s.want / k)})`, 'what they do': `walk ${p(s.walk)}, run ${p(s.run)}, stand ${p(s.stand)}, sit or lie ${p(s.sit)}; ${Math.round(s.dogs / this.n)} dogs; ${s.crossed} crossings`, ...(s.minUser < 90 ? { 'nearest to the user': s.minUser.toFixed(2) + ' m' } : {}), where: this.f.where.join('\n') } }
}
