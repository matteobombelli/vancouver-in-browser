import type { Column } from '../table'
/** A small made-up town in the format of tiles/roads (docs/LIFE.md), for tests: 3 x 3 junctions with signals, stop signs, an all-way stop, a narrow street, bicycles and two bus routes.
 *  Two places as the real town has them: at the middle junction, coming from the west, the kerb lane only turns right, and line 9 has a stop at its very end although it goes straight on (its row leads to the lane beside, as pipeline/life/buses.py writes it);
 *  and a back lane comes out over the northern sidewalk of the wide street at x = LANE (toy-walks.ts makes that piece of the sidewalk a crossing). */
const TYPE = new Map<Function, string>([[Int8Array, 'i1'], [Uint8Array, 'u1'], [Int16Array, 'i2'], [Uint16Array, 'u2'], [Int32Array, 'i4'], [Uint32Array, 'u4'], [Float32Array, 'f4']])
/** The same file as pipeline/life/table.py writes: name -> [array, items a row]. */
export function pack(arrays: Record<string, [Column, number]>): ArrayBuffer {
  const head: Record<string, unknown> = {}; let at = 0
  for (const [k, [a, wide]] of Object.entries(arrays)) { head[k] = [TYPE.get(a.constructor), wide, at, a.length / wide]; at += Math.ceil(a.byteLength / 8) * 8 }
  let h = JSON.stringify(head); h += ' '.repeat((8 - h.length % 8) % 8)
  const b = new ArrayBuffer(8 + h.length + at), v = new DataView(b), u = new Uint8Array(b); v.setUint32(0, 0x4546494c, true); v.setUint32(4, h.length, true); u.set(new TextEncoder().encode(h), 8)
  at = 8 + h.length; for (const [a] of Object.values(arrays)) { u.set(new Uint8Array(a.buffer, a.byteOffset, a.byteLength), at); at += Math.ceil(a.byteLength / 8) * 8 }
  return b
}
type P = [number, number]
interface Lane { pts: P[]; kind: number; allow: number; speed: number; width: number; left: number; right: number; against: number; next: [number, number][]; end: number; sig: number[]; turn: number; foes: [number, number, number, number][]; flow: number }
/** where the back lane comes out */ export const LANE = 75
const NONE = 0xffffffff, W = 3.3, AT = [-150, 0, 150], EDGE = 320
const long = (p: P[]) => { let d = 0; for (let i = 1; i < p.length; i++) d += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return d }
/** Where two lines cross: metres along each. */
function cross(a: P[], b: P[]): [number, number] | undefined {
  for (let i = 1, da = 0; i < a.length; i++) {
    const ax = a[i][0] - a[i - 1][0], az = a[i][1] - a[i - 1][1], la = Math.hypot(ax, az)
    for (let j = 1, db = 0; j < b.length; j++) {
      const bx = b[j][0] - b[j - 1][0], bz = b[j][1] - b[j - 1][1], lb = Math.hypot(bx, bz), k = ax * bz - az * bx, ox = b[j - 1][0] - a[i - 1][0], oz = b[j - 1][1] - a[i - 1][1]
      const s = (ox * bz - oz * bx) / k, t = (ox * az - oz * ax) / k; if (s >= 0 && s <= 1 && t >= 0 && t <= 1) return [da + s * la, db + t * lb]
      db += lb
    }
    da += la
  }
}
export function toy(): { data: ArrayBuffer; note: any } {
  const lanes: Lane[] = [], narrow: [number, number][] = [], inn: Record<string, number[]> = {}, out: Record<string, number[]> = {}
  /** the i-th street along x (axis 0) or z (axis 1) */
  const street = (axis: number, i: number) => i === 1 ? { n: 2, speed: 50, flow: 70, narrow: false } : axis === 1 && i === 2 ? { n: 1, speed: 30, flow: 4, narrow: true } : { n: 1, speed: 40, flow: 20, narrow: false }
  const add = (l: Partial<Lane>) => lanes.push({ pts: [], kind: 0, allow: 15, speed: 50, width: 33, left: -1, right: -1, against: -1, next: [], end: 0, sig: [0, 0, 1], turn: 0, foes: [], flow: 0, ...l }) - 1
  for (const axis of [0, 1]) for (let i = 0; i < 3; i++) for (const way of [1, -1]) {
    const s = street(axis, i), rx = axis ? -way : 0, rz = axis ? 0 : way, order = way > 0 ? [0, 1, 2] : [2, 1, 0], bar = (k: number) => street(1 - axis, order[k]).n * W + 4.5, name = (j: number) => `${axis}${i}${way}${j}`
    for (let k = -1; k < 3; k++) {
      const from = k < 0 ? -EDGE : way * AT[order[k]] + bar(k), to = k === 2 ? EDGE : way * AT[order[k + 1]] - bar(k + 1), at = (m: number, off: number): P => axis ? [AT[i] + rx * off, m * way] : [m * way, AT[i] + rz * off]
      const lane = (a: number, b: number, off: number, more: Partial<Lane> = {}) => { const n = Math.ceil((b - a) / 25); return add({ pts: Array.from({ length: n + 1 }, (_, t) => at(a + (b - a) * t / n, off)), speed: s.speed, flow: s.flow, ...more }) }
      let first: number[], last: number[]
      if (s.narrow) { // mouth, the part where both ways share the middle, mouth
        const a = lane(from, from + 12, 1.6), b = lane(from + 22, to - 22, 0), c = lane(to - 12, to, 1.6); lanes[a].pts.push(lanes[b].pts[0]); lanes[c].pts.unshift(lanes[b].pts.at(-1)!)
        lanes[a].next = [[b, 255]]; lanes[b].next = [[c, 255]]; for (const [o, m] of narrow) if (Math.abs(m - way * (from + to) / 2) < 1) { lanes[o].against = b; lanes[b].against = o } narrow.push([b, way * (from + to) / 2]); first = [a]; last = [c]
      } else { first = last = Array.from({ length: s.n }, (_, q) => lane(from, to, W * (q + .5))); first.forEach((id, q) => { lanes[id].left = first[q - 1] ?? -1; lanes[id].right = first[q + 1] ?? -1 }) }
      if (!axis && i === 1 && way < 0 && order[k] === 2) { // this street runs west here: a piece before the back lane, one past its mouth, one behind it
        const line = (a: number, b: number, z: number): P[] => { const n = Math.ceil((a - b) / 25); return Array.from({ length: n + 1 }, (_, t) => [a + (b - a) * t / n, z]) }, bend = (a: P, c: P, b: P): P[] => Array.from({ length: 9 }, (_, n) => { const f = n / 8, g = 1 - f; return [0, 1].map(v => g * g * a[v] + 2 * f * g * c[v] + f * f * b[v]) as P })
        const near = first.map(l => { const o = lanes[l], z = o.pts[0][1], end = o.pts.at(-1)![0], go = add({ pts: line(LANE + 9, LANE - 9, z), kind: 1, speed: s.speed, flow: s.flow }), on = add({ pts: line(LANE - 9, end, z), speed: s.speed, flow: s.flow }); o.pts = line(o.pts[0][0], LANE + 9, z); o.next = [[go, 255]]; lanes[go].next = [[on, 255]]; return { l, go, on } })
        near.forEach((o, q) => { lanes[o.on].left = near[q - 1]?.on ?? -1; lanes[o.on].right = near[q + 1]?.on ?? -1 }); const kerb = near[1], z = lanes[kerb.l].pts[0][1], alley = { kind: 3, allow: 11, speed: 20, width: 30, flow: 6 }
        const down = add({ ...alley, pts: [[LANE - 1.6, -90], [LANE - 1.6, -50], [LANE - 1.6, -20], [LANE - 1.6, -7]], end: 3 }), up = add({ ...alley, pts: [[LANE + 1.6, -7], [LANE + 1.6, -20], [LANE + 1.6, -50], [LANE + 1.6, -90]], end: 6 }), turn = { kind: 1, turn: 2, speed: 15, flow: 6 }
        const a = add({ ...turn, pts: bend([LANE - 1.6, -7], [LANE - 1.6, z], [LANE - 9, z]), next: [[kerb.on, 255]] }), b = add({ ...turn, pts: bend([LANE + 9, z], [LANE + 1.6, z], [LANE + 1.6, -7]), next: [[up, 255]] })
        lanes[down].next = [[a, 255]]; lanes[kerb.l].next = [[kerb.go, 225], [b, 30]]; lanes[a].foes.push([kerb.go, 0, 0, 1]); lanes[kerb.go].foes.push([a, 0, 0, 0]); last = near.map(o => o.on)
      }
      if (k >= 0) out[name(order[k])] = first; if (k < 2) inn[name(order[k + 1])] = last; else for (const id of last) lanes[id].end = 6
    }
  }
  for (let ix = 0; ix < 3; ix++) for (let iz = 0; iz < 3; iz++) {
    const big = [street(0, iz).n, street(1, ix).n], signal = big[0] + big[1] >= 3 && ix < 2, turns: { id: number; axis: number; way: number; turn: number; to: number }[] = []
    for (const axis of [0, 1]) for (const way of [1, -1]) {
      const i = axis ? ix : iz, j = axis ? iz : ix, ids = inn[`${axis}${i}${way}${j}`], right = axis ? -way : way
      ids.forEach((id, q) => {
        const l = lanes[id], a = l.pts.at(-1)!, p = l.pts.at(-2)!, u = Math.hypot(a[0] - p[0], a[1] - p[1]), dx = (a[0] - p[0]) / u, dz = (a[1] - p[1]) / u; l.end = signal ? 1 : big[0] === big[1] ? 4 : big[axis] < big[1 - axis] ? 2 : 0; if (signal) l.sig = [(ix * 13 + iz * 21) % 60, axis, 2]
        const go = (to: number, turn: number, share: number) => {
          const b = lanes[to].pts[0], t = Math.abs((b[0] - a[0]) * dx + (b[1] - a[1]) * dz), c = [a[0] + dx * t, a[1] + dz * t], pts = turn ? Array.from({ length: 11 }, (_, n) => { const f = n / 10, g = 1 - f; return [0, 1].map(v => g * g * a[v] + 2 * f * g * c[v] + f * f * b[v]) as P }) : [a, b]
          const id = add({ pts, kind: 1, turn, speed: turn ? 30 : l.speed, next: [[to, 255]], flow: l.flow }); l.next.push([id, share]); turns.push({ id, axis, way, turn, to })
        }
        const s = out[`${axis}${i}${way}${j}`]; if (axis || way < 0 || ix !== 1 || iz !== 1 || !q) go(s[Math.min(q, s.length - 1)], 0, 180); if (!q) go(out[`${1 - axis}${j}${-right}${i}`][0], 1, 35); if (q === ids.length - 1) go(out[`${1 - axis}${j}${right}${i}`].at(-1)!, 2, 40)
      })
    }
    for (const a of turns) for (const b of turns) if (a.axis !== b.axis || a.way !== b.way) {
      const pa = lanes[a.id].pts, pb = lanes[b.id].pts, x = a.to === b.to ? [long(pa), long(pb)] : cross(pa, pb); if (!x) continue
      const minor = (t: typeof a) => big[t.axis] < big[1 - t.axis], left = a.axis === b.axis && a.turn === 1 && b.turn !== 1
      lanes[a.id].foes.push([b.id, x[0], x[1], +(signal ? a.axis === b.axis ? left : a.turn === 2 : big[0] === big[1] ? false : minor(a) !== minor(b) ? minor(a) : left)])
    }
  }
  const buses: number[][] = [], stops: number[][] = [], serve: number[] = []
  const ride = (route: number, l: number) => { for (let inner = false; ;) {
    const o: Lane = lanes[l], on: number | undefined = o.kind === 1 ? o.next[0][0] : o.next.find(([t]) => !lanes[t].turn)?.[0], aside: number = o.kind === 0 && !inner && o.right >= 0 ? o.right /* over to the kerb lane, where the stops are */ : on === undefined && o.next.length ? o.left /* which goes no further here */ : -1
    if (o.kind === 0 && o.right < 0) stops.push([l, aside < 0 ? long(o.pts) * 6 : long(o.pts) * 10 - 10, 0, 0, 20, route]); inner = aside >= 0 && aside === o.left; const go: number | undefined = aside >= 0 ? aside : on; buses.push([l, route, go ?? NONE]); if (go === undefined) return; l = go
  } }
  ride(0, inn['0110'][1]); ride(1, inn['11-12'][1]); buses.sort((a, b) => a[0] - b[0]); stops.sort((a, b) => a[0] - b[0]); for (const s of stops) serve.push(s.pop()!)
  const ref = (i: number) => i < 0 ? NONE : i, u1 = (f: (l: Lane) => number): [Column, number] => [Uint8Array.from(lanes, f), 1], u4 = (f: (l: Lane) => number): [Column, number] => [Uint32Array.from(lanes, f), 1], from = (f: (l: Lane) => unknown[]): [Column, number] => { const o = new Uint32Array(lanes.length + 1); lanes.forEach((l, i) => o[i + 1] = o[i] + f(l).length); return [o, 1] }
  const pts = lanes.flatMap(l => l.pts), foes = lanes.flatMap(l => l.foes), nexts = lanes.flatMap(l => l.next)
  return { note: { near: [], routes: [{ ref: '9', to: 'Boundary', trolley: true, long: false, hour: Array(24).fill(40) }, { ref: '99', to: 'UBC B-Line', trolley: false, long: true, hour: Array(24).fill(20) }] }, data: pack({
    first: from(l => l.pts), xz: [Int16Array.from(pts.flat(), v => Math.round(v * 20)), 2], y: [Uint16Array.from(pts, p => Math.round((58 + 8 * Math.sin(p[0] / 90)) * 40)), 1],
    kind: u1(l => l.kind), allow: u1(l => l.allow), speed: u1(l => l.speed), width: u1(l => l.width), left: u4(l => ref(l.left)), right: u4(l => ref(l.right)), against: u4(l => ref(l.against)),
    next0: from(l => l.next), next: [Uint32Array.from(nexts, n => n[0]), 1], share: [Uint8Array.from(nexts, n => n[1]), 1], end: u1(l => l.end), sig: [Uint8Array.from(lanes.flatMap(l => l.sig)), 3], turn: u1(l => l.turn),
    foe0: from(l => l.foes), foe: [Uint32Array.from(foes, f => f[0]), 1], foe_first: [Uint8Array.from(foes, f => f[3]), 1], flow: u1(l => l.flow),
    bus: [Uint32Array.from(buses.flat()), 3], stop: [Uint32Array.from(stops.flat(), Math.round), 5], stop_for0: [Uint32Array.from({ length: serve.length + 1 }, (_, i) => i), 1], stop_for: [Uint8Array.from(serve), 1],
  }) }
}
