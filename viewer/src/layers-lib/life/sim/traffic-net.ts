import { NONE, key, type Tile, type World } from './world'
/** The lanes of all loaded tiles as one set of plain arrays, with what the driving needs to know worked out beforehand. A lane's number here changes when tiles come or go: `moved` tells the new one. */
export const G_SIDE = 2.2 // m/s2 sideways that drivers put up with in a curve
const CELL = 100, CELLS = 128 // squares by which lanes are found; the grid wraps round
export interface Route { ref: string; to: string; trolley: boolean; long: boolean; /** buses an hour in each hour of an ordinary weekday, from TransLink's timetable */ hour?: number[]; /** older tiles: minutes between two buses when most run */ every?: number }
/** One tile on its own: done once, when it comes. */
interface Own { n: number; points: number; x: Float32Array; z: Float32Array; y: Float32Array; tx: Float32Array; tz: Float32Array; s: Float32Array; v2: Float32Array; k: Float32Array; len: Float32Array }
const own = new WeakMap<Tile, Own>(), NOTHING = new Uint32Array(0)
const get = (t: Tile, k: string): ArrayLike<number> & { length: number } => t.t[k]?.data ?? NOTHING
function* prepare(t: Tile): Generator<number, Own> {
  const first = get(t, 'first'), xz = get(t, 'xz'), h = get(t, 'y'), n = first.length - 1, m = first[n] ?? 0, f = () => new Float32Array(m), o: Own = { n, points: m, x: f(), z: f(), y: f(), tx: f(), tz: f(), s: f(), v2: f(), k: f(), len: new Float32Array(n) }
  for (let i = 0; i < m; i++) { o.x[i] = t.x + xz[i * 2] / 20; o.z[i] = t.z + xz[i * 2 + 1] / 20; o.y[i] = h[i] / 40 - 50 }
  for (let l = 0; l < n; l++) {
    if ((l & 255) === 255) yield 1; const a = first[l], b = first[l + 1]
    for (let i = a + 1; i < b; i++) o.s[i] = o.s[i - 1] + Math.max(Math.hypot(o.x[i] - o.x[i - 1], o.z[i] - o.z[i - 1]), 1e-3)
    o.len[l] = b > a ? o.s[b - 1] : 0
    for (let i = a + 1; i < b - 1; i++) { // a little smoother than measured, over 2.5 m each way: the ends stay
      const w = Math.min(2.5, o.s[i], o.s[b - 1] - o.s[i]) + 1e-3; let sum = 0, all = 0; for (let j = i; j >= a && o.s[i] - o.s[j] < w; j--) { const q = w - o.s[i] + o.s[j]; sum += q * h[j]; all += q } for (let j = i + 1; j < b && o.s[j] - o.s[i] < w; j++) { const q = w - o.s[j] + o.s[i]; sum += q * h[j]; all += q }
      o.y[i] = sum / all / 40 - 50
    }
    // direction at each point: that of the two pieces, the longer one counts more (a straight runs into its curve without a bulge)
    for (let i = a; i < b; i++) {
      let dx = 0, dz = 0; if (i > a) { dx += o.x[i] - o.x[i - 1]; dz += o.z[i] - o.z[i - 1] } if (i < b - 1) { dx += o.x[i + 1] - o.x[i]; dz += o.z[i + 1] - o.z[i] }
      const u = Math.hypot(dx, dz) || 1; o.tx[i] = dx / u; o.tz[i] = dz / u
    }
    if (b - a > 2) for (const [e, q] of [[a, a + 1], [b - 1, b - 2]]) { // at the ends the curve goes on as it was: twice the piece less the direction within
      const d = e < q ? 1 : -1, l1 = Math.hypot(o.x[q] - o.x[e], o.z[q] - o.z[e]) || 1, px = d * (o.x[q] - o.x[e]) / l1, pz = d * (o.z[q] - o.z[e]) / l1, x = 2 * px - o.tx[q], z = 2 * pz - o.tz[q], u = Math.hypot(x, z) || 1
      if (l1 < 8 && px * o.tx[q] + pz * o.tz[q] > .9) { o.tx[e] = x / u; o.tz[e] = z / u }
    }
    // how sharp it bends, over 5 m, and how fast one may be there and still slow down in time for what comes
    const turn = (s: number, from: number) => { let i = Math.min(from, b - 2); while (i > a && o.s[i] > s) i--; while (i < b - 2 && o.s[i + 1] < s) i++; return Math.atan2(o.z[i + 1] - o.z[i], o.x[i + 1] - o.x[i]) }
    for (let i = b - 1; i >= a; i--) {
      if (b - a > 2) { let d = turn(o.s[i] + 2.5, i) - turn(o.s[i] - 2.5, i); d = Math.atan2(Math.sin(d), Math.cos(d)); o.k[i] = d / 5 }
      o.v2[i] = Math.min(G_SIDE / Math.max(Math.abs(o.k[i]), .002), i < b - 1 ? o.v2[i + 1] + 3.2 * (o.s[i + 1] - o.s[i]) : 1e9)
    }
  }
  return o
}
export class Roads {
  n = 0; tiles: { t: Tile; base: number; n: number }[] = []; /** by number, which stays the same for good */ routes: Route[] = [{ ref: '', to: 'Not in service', trolley: false, long: false }]; private routeNo = new Map<string, number>()
  constructor(/** the net until now: this one takes its place */ private was?: Roads) { if (was) { this.routes = was.routes; this.routeNo = was.routeNo } }
  // a lane
  first = new Uint32Array(1); len = new Float32Array(0); kind = new Uint8Array(0); allow = new Uint8Array(0); /** m/s */ speed = new Float32Array(0); /** m */ width = new Float32Array(0); left = new Int32Array(0); right = new Int32Array(0); against = new Int32Array(0)
  next0 = new Uint32Array(1); next = new Int32Array(0); share = new Uint8Array(0); pred0 = new Uint32Array(1); pred = new Int32Array(0); end = new Uint8Array(0); turn = new Uint8Array(0); sig = new Uint8Array(0); /** an hour, at the busiest */ flow = new Float32Array(0)
  foe0 = new Uint32Array(1); foe = new Int32Array(0); /** 1 I give way, 0 whoever is first, -1 the other gives way, 9 not looked at yet */ rank = new Int8Array(0); /** the two stretches where bodies could touch: mine from, to, theirs from, to */ zone = new Float32Array(0); /** they end on the same lane */ joins = new Uint8Array(0); private yields = new Uint8Array(0)
  /** metres from the start within which it is still close to the others that begin with it; -1 = not looked at yet */ split = new Float32Array(0); private oppo = new Int32Array(0); private pinched = new Float32Array(0); private holds = new Float32Array(0)
  /** metres until it has led into nothing, 1e6 = it leads on */ blind = new Float32Array(0)
  bus0 = new Uint32Array(1); busRoute = new Int32Array(0); busNext = new Int32Array(0); /** metres since the route came into the loaded land */ busWay = new Float32Array(0); /** which part of the line's buses comes this way, 0..1 */ busPart = new Float32Array(0); /** the tile's own note of the line: how often it runs differs from tile to tile */ busNote = new Int32Array(0); notes: Route[] = []; /** the row that leads to it, or -1 */ busFrom = new Int32Array(0)
  stop0 = new Uint32Array(1); stopAt = new Float32Array(0); stopKerb = new Float32Array(0); stopKey = new Float64Array(0); stopFor0 = new Uint32Array(1); stopFor = new Int32Array(0)
  // the railways' level crossings: rail0 lists for each lane which ones it runs over, and where
  rail0 = new Uint32Array(1); rail = new Int32Array(0); railAt = new Float32Array(0); rails?: World['rails']; /** those that lie on lanes we have */ gates: number[] = []
  /** Which lanes run over the tracks: the one through the crossing's point, and all beside it that run the same way or against it. */
  tracks(w: World) {
    const q = (this.rails = w.rails)?.gate, rows: [number, number, number][] = []; this.gates.length = 0
    if (q) for (let i = 0; i < q.length; i += 2) {
      const x = q[i] / 100, z = q[i + 1] / 100, near: number[] = []; if (!this.tiles.some(t => Math.abs(x - t.t.x) < 760 && Math.abs(z - t.t.z) < 760)) continue; let main = -1, best = 5
      for (const l of this.round(x, z)) if (this.near(l, x, z) < 9) { if (this.nd < best && this.kind[l] !== 5) { best = this.nd; main = near.length } near.push(l, this.ns) }
      if (main < 0) continue; this.at(near[main], near[main + 1]); const { dx, dz, py } = this; this.gates.push(i / 2)
      for (let k = 0; k < near.length; k += 2) { this.at(near[k], near[k + 1]); if (Math.abs(dx * this.dx + dz * this.dz) > .75 && Math.abs(py - this.py) < 2.5 && Math.abs((x - this.px) * this.dx + (z - this.pz) * this.dz) < 1) rows.push([near[k], near[k + 1], i / 2]) }
    }
    rows.sort((a, b) => a[0] - b[0] || a[1] - b[1]); this.rail0 = new Uint32Array(this.n + 1); this.rail = Int32Array.from(rows, r => r[2]); this.railAt = Float32Array.from(rows, r => r[1]); rows.forEach((r, i) => this.rail0[r[0] + 1] = i + 1); for (let l = 0; l < this.n; l++) this.rail0[l + 1] = Math.max(this.rail0[l + 1], this.rail0[l])
  }
  // a crossing of people: over0 lists for each lane which ones lie on it, and where
  over0 = new Uint32Array(1); over = new Int32Array(0); overAt = new Float32Array(0); /** and how far along the crossing */ overOn = new Float32Array(0); /** m */ crossLen = new Float32Array(0); crossKey = new Float64Array(0); crossGuard = new Uint8Array(0); crossX = new Float32Array(0); crossZ = new Float32Array(0); crossing = new Map<number, number>()
  // a point
  x = new Float32Array(0); z = new Float32Array(0); y = new Float32Array(0); tx = new Float32Array(0); tz = new Float32Array(0); s = new Float32Array(0); v2 = new Float32Array(0); k = new Float32Array(0)
  // where lanes are, by their middle
  cellHead = new Int32Array(CELLS * CELLS); cellNext = new Int32Array(0); midX = new Float32Array(0); midZ = new Float32Array(0); longest = 0
  static cell(x: number, z: number) { return (Math.floor(x / CELL) & CELLS - 1) + (Math.floor(z / CELL) & CELLS - 1) * CELLS }
  /** Old lane numbers -> new ones after a rebuild; -1 = gone. */
  moved: (lane: number) => number = l => l
  /** The last rebuild as pieces: [first lane before, first lane now, how many]. */ kept: [number, number, number][] = [];
  /** Puts the tiles together, a little at a time: every yield says how long the next piece takes, in milliseconds or so. */
  *build(w: World): Generator<number, void> {
    const before = this.was?.tiles ?? [], tiles = w.roads.tiles.filter(t => t !== undefined), base = new Map<Tile, number>(); let L = 0, P = 0, N = 0, F = 0; for (const t of tiles) if (!own.has(t)) own.set(t, yield* prepare(t))
    this.tiles = tiles.map(t => { const o = own.get(t)!; base.set(t, L); const r = { t, base: L, n: o.n }; L += o.n; P += o.points; N += get(t, 'next').length; F += get(t, 'foe').length; return r })
    this.kept = before.flatMap(b => { const n = base.get(b.t); return n === undefined ? [] : [[b.base, n, b.n] as [number, number, number]] }); this.moved = l => { if (l >= 0) for (const [a, b, n] of this.kept) if (l >= a && l < a + n) return l - a + b; return -1 }
    this.n = L; const f = (n: number) => new Float32Array(n), u1 = (n: number) => new Uint8Array(n), i4 = (n: number) => new Int32Array(n), u4 = (n: number) => new Uint32Array(n)
    this.first = u4(L + 1); this.len = f(L); this.kind = u1(L); this.allow = u1(L); this.speed = f(L); this.width = f(L); this.left = i4(L); this.right = i4(L); this.against = i4(L); this.next0 = u4(L + 1); this.next = i4(N); this.share = u1(N); this.end = u1(L); this.turn = u1(L); this.sig = u1(L * 3); this.flow = f(L)
    for (const k of ['x', 'z', 'y', 'tx', 'tz', 's', 'v2', 'k'] as const) { const a = this[k] = f(P); let at = 0; for (const { t } of this.tiles) { const o = own.get(t)!; a.set(o[k], at); at += o.points } } yield 5
    const bus: number[][] = [], notes = this.notes, stops: number[][] = [], serve: number[][] = [], foe0 = u4(L + 1), foes: number[] = [], yields: number[] = [], tileNo = new Map<string, [number, number, ArrayLike<number>]>(), routeNo = this.routeNo
    for (const { t, base: b, n } of this.tiles) tileNo.set(t.name, [b, n, get(t, 'first')])
    /** refs of a file -> lane numbers here */
    const resolver = (t: Tile) => { const from = [t.name, ...(t.note?.near ?? [])].map((n: string) => tileNo.get(n)); return (ref: number) => { if (ref === NONE) return -1; const b = from[ref >>> 24], l = ref & 0xffffff; return !b || l >= b[1] || b[2][l + 1] - b[2][l] < 2 ? -1 : b[0] + l } } // a lane of one point is none
    let pAt = 0, nAt = 0
    for (const { t, base: b, n } of this.tiles) {
      const o = own.get(t)!, to = resolver(t), g = (k: string) => get(t, k), first = g('first'), next0 = g('next0'), next = g('next'), share = g('share'), left = g('left'), right = g('right'), against = g('against'), speed = g('speed'), width = g('width'), flow = g('flow'), f0 = g('foe0'), foe = g('foe'), give = g('foe_first')
      this.len.set(o.len, b); this.kind.set(g('kind'), b); this.allow.set(g('allow'), b); this.end.set(g('end'), b); this.turn.set(g('turn'), b); this.sig.set(g('sig'), b * 3); this.share.set(share, nAt)
      for (let l = 0; l < n; l++) {
        if (!(l & 511)) yield 1; const i = b + l; this.first[i] = pAt + first[l]; this.next0[i] = nAt + next0[l]; this.left[i] = to(left[l]); this.right[i] = to(right[l]); this.against[i] = to(against[l]); this.speed[i] = Math.max(speed[l], 5) / 3.6; this.width[i] = width[l] / 10; this.flow[i] = flow[l] * 10
        foe0[i] = foes.length; if (f0.length) for (let q = f0[l]; q < f0[l + 1]; q++) { const x = to(foe[q]); if (x >= 0 && x !== i) { foes.push(x); yields.push(give[q]) } }
      }
      for (let q = 0; q < next.length; q++) this.next[nAt + q] = to(next[q])
      pAt += o.points; nAt += next.length
      const names = (t.note?.routes ?? []) as Route[], num = names.map(r => { const k = `${r.ref} ${r.to}`; let i = routeNo.get(k); if (i === undefined) { routeNo.set(k, i = this.routes.length); this.routes.push(r) } return i })
      const rows = g('bus'); for (let q = 0; q + 2 < rows.length; q += 3) { const next = to(rows[q + 2]); if (num[rows[q + 1]] !== undefined) bus.push([b + rows[q], num[rows[q + 1]], next, notes.length + rows[q + 1]]) } notes.push(...names)
      const st = g('stop'), wide = t.t.stop?.wide ?? 5, s0 = g('stop_for0'), who = g('stop_for'); for (let q = 0; q * wide < st.length; q++) { const l = [] as number[]; if (s0.length) for (let e = s0[q]; e < s0[q + 1]; e++) if (num[who[e]] !== undefined) l.push(num[who[e]]); stops.push([b + st[q * wide], st[q * wide + 1] / 10, wide > 4 ? st[q * wide + 4] / 10 : 0, key(t.no, q), stops.length]); serve.push(l) }
    }
    this.first[L] = P; this.next0[L] = N; foe0[L] = foes.length
    yield 5; for (const { base: b, n } of this.tiles) for (let l = b; l < b + n; l++) for (let q = this.next0[l], e = this.first[l + 1] - 1; q < (l + 1 < L ? this.next0[l + 1] : N); q++) { const m = this.next[q]; if (m >= 0 && (m < b || m >= b + n) && !(Math.hypot(this.x[this.first[m]] - this.x[e], this.z[this.first[m]] - this.z[e]) <= 3)) this.next[q] = -1 } // files of different builds side by side: their lanes don't meet
    for (let l = 0; l < L; l++) { let on = 0, off = 0; for (let q = this.next0[l]; q < this.next0[l + 1]; q++) { const m = this.next[q]; if (m >= 0) if (this.kind[m] === 1 && this.end[m] === 5) { this.next[q] = -1; off++ } else on++ } if (off && !on) this.end[l] = 5 } // ways into nothing
    for (let l = 0; l < L; l++) if (this.turn[l] === 2) { const a = this.first[l]; let b = this.first[l + 1] - 1; while (b > a + 1 && this.s[b - 1] > 25) b--; if (this.tx[a] * this.tx[b] + this.tz[a] * this.tz[b] > .82) this.turn[l] = 0 } // no turn on red where the way only bears right, or goes straight over the junction first
    yield 4 // who leads to whom
    this.pred0 = u4(L + 1); this.pred = i4(N); const c = this.pred0; for (let q = 0; q < N; q++) if (this.next[q] >= 0) c[this.next[q] + 1]++; for (let l = 0; l < L; l++) c[l + 1] += c[l]; const fill = c.slice(); for (let l = 0; l < L; l++) for (let q = this.next0[l]; q < this.next0[l + 1]; q++) if (this.next[q] >= 0) this.pred[fill[this.next[q]]++] = l
    // lanes that run together without the file saying who gives way: the first to come goes first
    const more = new Map<number, number[]>()
    yield 4; for (let l = 0; l < L; l++) if (c[l + 1] - c[l] > 1) for (let a = c[l]; a < c[l + 1]; a++) for (let b = c[l]; b < c[l + 1]; b++) if (a !== b) { const p = this.pred[a], q = this.pred[b]; let known = false; for (let i = foe0[p]; i < foe0[p + 1] && !known; i++) known = foes[i] === q; for (let i = foe0[q]; i < foe0[q + 1] && !known; i++) known = foes[i] === p; if (!known) { let m = more.get(p); if (!m) more.set(p, m = []); m.push(q) } }
    // a conflict that only one of the two lanes names: the other one has to know of it too, or he never looks
    for (let l = 0; l < L; l++) { if (!(l & 4095)) yield 1; for (let i = foe0[l]; i < foe0[l + 1]; i++) { const f = foes[i]; let back = false; for (let j = foe0[f]; j < foe0[f + 1] && !back; j++) back = foes[j] === l; if (!back) { let m = more.get(f); if (!m) more.set(f, m = []); if (!m.includes(l)) m.push(l) } } }
    yield 4; let extra = 0; for (const m of more.values()) extra += m.length
    F = foes.length + extra; this.foe0 = u4(L + 1); this.foe = i4(F); this.yields = u1(F); let at = 0
    for (let l = 0; l < L; l++) { this.foe0[l] = at; for (let i = foe0[l]; i < foe0[l + 1]; i++) { this.foe[at] = foes[i]; this.yields[at++] = yields[i] } const m = more.get(l); if (m) for (const q of m) this.foe[at++] = q } this.foe0[L] = at
    this.rank = new Int8Array(F).fill(9); this.zone = f(F * 4); this.joins = u1(F); this.split = f(L).fill(-1); this.oppo = i4(L).fill(-2); this.pinched = f(L).fill(-1); this.holds = f(L).fill(-1)
    // where both directions share one lane, more than so many an hour can't get through in turns; the same for what leads only there
    const NARROWS = 110; for (let l = 0; l < L; l++) if (this.against[l] >= 0) { this.flow[l] = Math.min(this.flow[l], NARROWS); for (let i = this.pred0[l], p = 0; i < this.pred0[l + 1]; i++) if (this.kind[p = this.pred[i]] !== 1 && this.next0[p + 1] - this.next0[p] === 1) this.flow[p] = Math.min(this.flow[p], NARROWS) }
    yield 4 // buses
    const B = bus.length; bus.sort((a, b) => a[0] - b[0]); this.bus0 = u4(L + 1); this.busRoute = i4(B); this.busNext = i4(B); this.busNote = i4(B); this.busWay = f(B); this.busPart = f(B); this.busFrom = i4(B).fill(-1)
    bus.forEach((r, i) => { this.bus0[r[0] + 1] = i + 1; this.busRoute[i] = r[1]; this.busNext[i] = r[2]; this.busNote[i] = r[3] }); for (let l = 0; l < L; l++) this.bus0[l + 1] = Math.max(this.bus0[l + 1], this.bus0[l])
    // along every line from where it begins: how far, and which part of its buses comes that way. Where its ways part the busier one is named first
    const fed = u1(B), after = (i: number) => { const m = this.busNext[i], l: number[] = []; if (m >= 0) for (let j = this.bus0[m]; j < this.bus0[m + 1]; j++) if (this.busRoute[j] === this.busRoute[i]) l.push(j); return l }, line: number[] = [], follow = bus.map((_, i) => after(i)); follow.forEach((a, i) => { for (const j of a) { if (this.busFrom[j] < 0) this.busFrom[j] = i; fed[j]++ } }); yield 4
    const seen = u1(B); for (let i = 0; i < B; i++) if (!fed[i]) { this.busPart[i] = seen[i] = 1; line.push(i) }
    for (let at = 0, look = 0; ; at++) { if (at >= line.length) { while (look < B && (seen[look] !== 2)) look++; if (look >= B) break; seen[look] = 1; line.push(look++) } // a loop
      const i = line[at], a = follow[i]; a.forEach((j, k) => { this.busWay[j] = Math.max(this.busWay[j], this.busWay[i] + this.len[bus[i][0]]); if (seen[j] !== 1) { this.busPart[j] = Math.min(1, this.busPart[j] + this.busPart[i] * (a.length < 2 ? 1 : k ? .35 / (a.length - 1) : .65)); seen[j] = --fed[j] ? 2 : 1; if (!fed[j]) line.push(j) } }) }
    yield 4
    stops.sort((a, b) => a[0] - b[0] || a[1] - b[1]); this.stop0 = u4(L + 1); this.stopAt = f(stops.length); this.stopKerb = f(stops.length); this.berths = f(stops.length).fill(-1); this.stopKey = new Float64Array(stops.length); this.stopFor0 = u4(stops.length + 1); this.stopFor = Int32Array.from(stops.flatMap(s => serve[s[4]]))
    stops.forEach((s, i) => { this.stop0[s[0] + 1] = i + 1; this.stopAt[i] = s[1]; this.stopKerb[i] = s[2]; this.stopKey[i] = s[3]; this.stopFor0[i + 1] = this.stopFor0[i] + serve[s[4]].length }); for (let l = 0; l < L; l++) this.stop0[l + 1] = Math.max(this.stop0[l + 1], this.stop0[l])
    // the grid
    this.cellHead.fill(-1); this.cellNext = i4(L); this.midX = f(L); this.midZ = f(L); this.longest = 0
    for (let l = 0; l < L; l++) { this.at(l, this.len[l] / 2); this.midX[l] = this.px; this.midZ[l] = this.pz; const q = Roads.cell(this.px, this.pz); this.cellNext[l] = this.cellHead[q]; this.cellHead[q] = l; this.longest = Math.max(this.longest, this.len[l]) }
    yield 5; const boxes = i4(L * 4), much = this.cell0 = u4(CELLS * CELLS + 1); for (let l = 0, o = 0; l < L; l++, o += 4) { let a = 1e9, b = -1e9, c = 1e9, d = -1e9; for (let i = this.first[l]; i < this.first[l + 1]; i++) { const x = this.x[i], z = this.z[i]; if (x < a) a = x; if (x > b) b = x; if (z < c) c = z; if (z > d) d = z } boxes[o] = Math.floor((a - 7) / CELL); boxes[o + 1] = Math.floor((b + 7) / CELL); boxes[o + 2] = Math.floor((c - 7) / CELL); boxes[o + 3] = Math.floor((d + 7) / CELL); for (let i = boxes[o]; i <= boxes[o + 1]; i++) for (let j = boxes[o + 2]; j <= boxes[o + 3]; j++) much[(i & CELLS - 1) + (j & CELLS - 1) * CELLS + 1]++ }
    for (let q = 0; q < CELLS * CELLS; q++) much[q + 1] += much[q]; this.cells = i4(much[CELLS * CELLS]); const put = much.slice(); for (let l = 0, o = 0; l < L; l++, o += 4) for (let i = boxes[o]; i <= boxes[o + 1]; i++) for (let j = boxes[o + 2]; j <= boxes[o + 3]; j++) this.cells[put[(i & CELLS - 1) + (j & CELLS - 1) * CELLS]++] = l
    yield 4
    // ways that can only end in nothing, and how soon
    this.blind = f(L).fill(1e6); const to = new Uint16Array(L), ends: number[] = []; for (let l = 0; l < L; l++) { for (let q = this.next0[l]; q < this.next0[l + 1]; q++) if (this.next[q] >= 0) to[l]++; if (this.end[l] === 5) { this.blind[l] = this.len[l]; ends.push(l) } }
    for (const l of ends) for (let q = this.pred0[l]; q < this.pred0[l + 1]; q++) { const b = this.pred[q]; if (to[b] && !--to[b] && this.blind[b] > 1e5) { this.blind[b] = this.blind[l] + this.len[b]; ends.push(b) } }
    // a cycle lane without a light of its own beside a lane that has one obeys that one
    for (let l = 0; l < L; l++) if (this.kind[l] === 5 && this.end[l] !== 1 && this.end[l] !== 5) { const e = this.first[l + 1] - 1, x = this.x[e], z = this.z[e]; for (const o of this.round(x, z)) if (this.end[o] === 1 && this.kind[o] !== 1) { const g = this.first[o + 1] - 1, dx = x - this.x[g], dz = z - this.z[g]; if (Math.hypot(dx, dz) < 6 && Math.abs(dx * this.tx[g] + dz * this.tz[g]) < 3 && this.tx[e] * this.tx[g] + this.tz[e] * this.tz[g] > .8) { this.end[l] = 1; for (let k = 0; k < 3; k++) this.sig[l * 3 + k] = this.sig[o * 3 + k]; break } } }
    yield* this.people(w); yield 2; this.tracks(w); this.was = undefined; yield 5
  }
  /** What the net until now has worked out about lanes that are still here. */
  inherit(o: Roads) {
    for (const [a, b, n] of this.kept) for (let k = 0, l = a, m = b; k < n; k++, l++, m++) {
      const p = o.foe0[l], q = this.foe0[m], c = this.foe0[m + 1] - q; if (c && o.foe0[l + 1] - p === c) for (let i = 0; i < c; i++) if (o.rank[p + i] !== 9) { this.rank[q + i] = o.rank[p + i]; this.joins[q + i] = o.joins[p + i]; for (let e = 0; e < 4; e++) this.zone[(q + i) * 4 + e] = o.zone[(p + i) * 4 + e] }
      if (o.split[l] >= 0 && o.pred0[l + 1] - o.pred0[l] === this.pred0[m + 1] - this.pred0[m]) this.split[m] = o.split[l]; if (o.oppo[l] >= 0) { this.oppo[m] = this.moved(o.oppo[l]); if (this.oppo[m] < 0) this.oppo[m] = -2; else this.pinched[m] = o.pinched[l] } this.holds[m] = o.holds[l]
      const s = o.stop0[l], t = this.stop0[m], e = this.stop0[m + 1] - t; if (e && o.stop0[l + 1] - s === e) for (let i = 0; i < e; i++) this.berths[t + i] = o.berths[s + i]
    }
  }
  /** Crossings of the walks tiles that are here, on the lanes that are here. */
  *people(w: World): Generator<number, void> {
    const rows: [number, number, number, number][] = [], keys: number[] = [], long: number[] = [], guard: number[] = [], ids = new Map<number, number>(), base = new Map(this.tiles.map(t => [t.t.name, t.base]))
    for (const t of w.walks.tiles) if (t) {
      const from = [t.name, ...(t.note?.near ?? [])].map((n: string) => base.get(n) ?? -1), o0 = get(t, 'over0'), over = get(t, 'over'), at = get(t, 'over_at'), kind = get(t, 'kind'), g = get(t, 'guard'), first = get(t, 'first'), xz = get(t, 'xz')
      for (let r = 0; r < kind.length; r++) if (kind[r] === 3 && o0.length) { const id = keys.length; keys.push(key(t.no, r)); let m = 0; for (let i = first[r] + 1; i < first[r + 1]; i++) m += Math.hypot(xz[i * 2] - xz[i * 2 - 2], xz[i * 2 + 1] - xz[i * 2 - 1]) / 20; long.push(m); guard.push(g[r] ?? 0); ids.set(keys[id], id); for (let i = o0[r]; i < o0[r + 1]; i++) { const b = from[over[i] >>> 24], l = b === undefined || b < 0 ? -1 : b + (over[i] & 0xffffff); if (over[i] !== NONE && l >= 0 && l < this.n) rows.push([l, at[i * 2] / 10, id, at[i * 2 + 1] / 10]) } }
      yield 4
    }
    rows.sort((a, b) => a[0] - b[0] || a[1] - b[1]); yield 4
    this.crossing = ids; this.over0 = new Uint32Array(this.n + 1); this.over = Int32Array.from(rows, r => r[2]); this.overAt = Float32Array.from(rows, r => r[1]); this.overOn = Float32Array.from(rows, r => r[3]); this.crossLen = Float32Array.from(long); this.crossKey = Float64Array.from(keys); this.crossGuard = Uint8Array.from(guard); this.crossX = new Float32Array(keys.length); this.crossZ = new Float32Array(keys.length)
    rows.forEach((r, i) => { this.over0[r[0] + 1] = i + 1; this.at(r[0], r[1]); this.crossX[r[2]] = this.px; this.crossZ[r[2]] = this.pz }); for (let l = 0; l < this.n; l++) this.over0[l + 1] = Math.max(this.over0[l + 1], this.over0[l])
  }
  /** The row that says how a route goes on from a lane, or -1. */
  busRow(lane: number, route: number) { if (lane >= 0) for (let i = this.bus0[lane]; i < this.bus0[lane + 1]; i++) if (this.busRoute[i] === route) return i; return -1 }
  // what at() found
  px = 0; pz = 0; py = 0; dx = 0; dz = 0; bend = 0
  /** The place s metres along a lane: a smooth curve through its points. Before and after it the lane goes on straight. Returns the point before it, a hint for the next call. */
  at(l: number, s: number, hint = -1) {
    const a = this.first[l], b = this.first[l + 1] - 2, S = this.s; if (b < a) { this.px = this.x[a] ?? 0; this.pz = this.z[a] ?? 0; this.py = this.y[a] ?? 0; this.dx = 0; this.dz = -1; this.bend = 0; return a }
    let i = hint >= a && hint <= b ? hint : a; while (i < b && S[i + 1] < s) i++; while (i > a && S[i] > s) i--
    const j = i + 1, d = S[j] - S[i], t = (s - S[i]) / d, X = this.x, Z = this.z, TX = this.tx, TZ = this.tz
    if (t < 0 || t > 1) { const e = t < 0 ? i : j, o = t < 0 ? s : s - S[j]; this.dx = TX[e]; this.dz = TZ[e]; this.px = X[e] + TX[e] * o; this.pz = Z[e] + TZ[e] * o; this.py = this.y[e]; this.bend = 0; return i }
    const u = t * t, c = u * t, h1 = 3 * u - 2 * c, h0 = 1 - h1, g0 = (c - 2 * u + t) * d, g1 = (c - u) * d; this.px = X[i] * h0 + X[j] * h1 + TX[i] * g0 + TX[j] * g1; this.pz = Z[i] * h0 + Z[j] * h1 + TZ[i] * g0 + TZ[j] * g1
    const dx = TX[i] + (TX[j] - TX[i]) * t, dz = TZ[i] + (TZ[j] - TZ[i]) * t, q = 1 / Math.sqrt(dx * dx + dz * dz); this.dx = dx * q; this.dz = dz * q; this.py = this.y[i] + (this.y[j] - this.y[i]) * t; this.bend = this.k[i] + (this.k[j] - this.k[i]) * t
    return i
  }
  // what near() found
  ns = 0; /** metres to the right of the lane */ nside = 0; nd = 0
  /** The place on a lane that is closest to x, z. */
  near(l: number, x: number, z: number) {
    let best = 1e9; const X = this.x, Z = this.z
    for (let i = this.first[l], e = this.first[l + 1] - 1; i < e; i++) {
      const ax = X[i], az = Z[i], ux = X[i + 1] - ax, uz = Z[i + 1] - az, q = ux * ux + uz * uz || 1e-6, t = Math.max(0, Math.min(1, ((x - ax) * ux + (z - az) * uz) / q)), dx = x - ax - ux * t, dz = z - az - uz * t, d = dx * dx + dz * dz
      if (d < best) { best = d; this.ns = this.s[i] + t * (this.s[i + 1] - this.s[i]); this.nside = (dz * ux - dx * uz) / Math.sqrt(q) }
    }
    return this.nd = Math.sqrt(best)
  }
  /** Works out where a way through a junction (lane l) comes close to its foe number i, and who gives way. */
  look(i: number, l: number) {
    const f = this.foe[i], Q = this.zone, e = this.first[l + 1] - 1, g = this.first[f + 1] - 1; this.joins[i] = +(Math.hypot(this.x[e] - this.x[g], this.z[e] - this.z[g]) < 1.5 && this.tx[e] * this.tx[g] + this.tz[e] * this.tz[g] > .5)
    if (e <= this.first[l] || g <= this.first[f]) { Q[i * 4] = Q[i * 4 + 2] = Infinity; this.rank[i] = 0; return }
    for (const [a, b, o] of [[l, f, 0], [f, l, 2]]) { const n = Math.ceil(this.len[a]); let from = Infinity, to = 0; for (let k = 0; k <= n; k++) {
      const s = this.len[a] * k / n; this.at(a, s); const dx = this.dx, dz = this.dz, k1 = Math.abs(this.bend); if (this.near(b, this.px, this.pz) > 2.5) continue
      const d = this.nd; this.at(b, this.ns); if (d > (k1 + Math.abs(this.bend) > .06 ? 2.4 : 2.1) && this.dx * dx + this.dz * dz < -.8) continue; from = Math.min(from, s); to = s // side by side the other way: they pass
    } Q[i * 4 + o] = from; Q[i * 4 + o + 1] = to } if (Q[i * 4 + 2] === Infinity) Q[i * 4] = Infinity
    let mine = this.yields[i], theirs = 0; for (let j = this.foe0[f]; j < this.foe0[f + 1]; j++) if (this.foe[j] === l) theirs = this.yields[j]
    this.rank[i] = mine === theirs ? 0 : mine ? 1 : -1
  }
  /** Metres from its start until a lane is clear of the others that begin at the same place. */
  apart(l: number) {
    if (this.split[l] >= 0) return this.split[l]; let far = 0
    for (let p = this.pred0[l]; p < this.pred0[l + 1]; p++) for (let q = this.next0[this.pred[p]]; q < this.next0[this.pred[p] + 1]; q++) { const o = this.next[q]; if (o < 0 || o === l) continue; let s = 0; for (; s < this.len[l]; s++) { this.at(l, s); if (this.near(o, this.px, this.pz) > 2.6) break } far = Math.max(far, s) }
    return this.split[l] = far
  }
  private cell0 = new Uint32Array(CELLS * CELLS + 1); private cells = new Int32Array(0); private squares: (Int32Array | undefined)[] = []
  /** All lanes that come within some 6 m of this place: those that run through its square of 100 m. */
  round(x: number, z: number) { const k = Roads.cell(x, z); return this.squares[k] ??= this.cells.subarray(this.cell0[k], this.cell0[k + 1]) }
  /** The cycle lane at this place that runs the same way, or -1; ns says where along it. */
  cycle(x: number, z: number, dx: number, dz: number) { for (const o of this.round(x, z)) if (this.kind[o] === 5 && this.near(o, x, z) < 2.4) { const s = this.ns; this.at(o, s); if (this.dx * dx + this.dz * dz > .8) { this.ns = s; return o } } return -1 }
  private berths = new Float32Array(0)
  /** How far to the right of lane l the middle of a bus stands at stop i: at the kerb, but not over a cycle lane that comes the other way. */
  berth(i: number, l: number, W: number) {
    if (this.berths[i] >= 0) return this.berths[i]; const kerb = this.stopKerb[i] || this.width[l] / 2; let to = Math.max(0, Math.min(4.2, kerb - W / 2 - .3)); this.at(l, this.stopAt[i]); const x = this.px, z = this.pz, dx = this.dx, dz = this.dz
    for (const o of this.round(x, z)) if (this.kind[o] === 5 && this.near(o, x, z) < kerb + 1) { const d = this.nd; this.at(o, this.ns); if (this.dx * dx + this.dz * dz < -.8 && (this.px - x) * -dz + (this.pz - z) * dx > 0) to = Math.min(to, Math.max(0, d - W / 2 - .5)) }
    return this.berths[i] = to
  }
  /** The lane of oncoming traffic beside this one, or -1. */
  opposite(l: number) {
    if (this.oppo[l] > -2) return this.oppo[l]
    this.at(l, this.len[l] / 2); const x = this.px, z = this.pz, dx = this.dx, dz = this.dz; let best = 5.5, who = -1
    for (const o of this.round(x, z)) if (this.kind[o] !== 1 && this.near(o, x, z) < best) { const d = this.nd, side = this.nside; this.at(o, this.ns); if (this.dx * dx + this.dz * dz < -.9 && side < 0) { best = d; who = o } }
    return this.oppo[l] = who
  }
  /** How close oncoming traffic passes on a short lane beside narrow pieces, m between the two lines; 9 = far enough. */
  pinch(l: number) {
    if (this.pinched[l] >= 0) return this.pinched[l]; let near = 9; const o = this.kind[l] === 1 || this.against[l] >= 0 ? -1 : this.opposite(l)
    if (o >= 0) for (let s = 0; s <= this.len[l]; s += 2) { this.at(l, s); near = Math.min(near, this.near(o, this.px, this.pz)) }
    return this.pinched[l] = near < 2.6 ? near : 9
  }
  /** Before a narrow piece (`against`): how far from its start one has to wait so that the other can come out past. */
  hold(l: number, before: number) {
    if (this.holds[l] >= 0) return this.holds[l]; const o = this.against[l]; let d = 0
    if (o >= 0) for (; d < Math.min(this.len[before], 14); d += .5) { this.at(before, this.len[before] - d); const x = this.px, z = this.pz; let near = this.near(o, x, z); for (let q = this.next0[o]; q < this.next0[o + 1]; q++) if (this.next[q] >= 0) near = Math.min(near, this.near(this.next[q], x, z)); if (near > 2) break }
    return this.holds[l] = d
  }
}
