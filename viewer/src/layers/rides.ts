import { BatchedMesh, BufferAttribute, BufferGeometry, Color, DynamicDrawUsage, Frustum, InstancedBufferAttribute, InstancedBufferGeometry, Matrix4, Mesh, Points, Sphere, Vector2, Vector3, Vector4 } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import type { LayerFactory } from '../core/types'
import { day } from '../core/day'
import { quality } from '../core/quality'
import { heard, type Voice } from '../core/heard'
import { moving } from '../core/shade'
import { weather } from '../core/weather'
import { doorsOf, IDS, now, place, share_, timetable, under, when, type Body, type Note, type Run, type Spot, type Trip } from '../layers-lib/life/rides/course'
import { bodies, flats, gloom, glows, shades, STEPS } from '../layers-lib/life/rides/draw'
import { folk } from '../layers-lib/life/rides/folk'
import { Kit, PART } from '../layers-lib/life/rides/kit'
import { CRAFT, SHAPES, type Lamp } from '../layers-lib/life/rides/shapes'
import { table } from '../layers-lib/life/table'
import { life } from '../layers-lib/life/host'
/** All that runs on a fixed course (pipeline/life/rides.py): SkyTrain, trains, ferries, boats, seaplanes, airliners. Where each is follows from the clock alone; nothing is simulated. One batch of bodies, one mesh of wakes and soft shade, one of lamps.
 *  Weather: lamps by day in rain, fog and low sight; seaplanes stay at their dock when one sees less than 3 km; few pleasure boats in rain, and yachts motor when the wind is not the one their courses were laid for. What can be heard is told to core/heard.ts (voices, below). */
const SLOTS = 640, FLATS = 320, LAMPS = 900, WIND = 295, REACH = 250, SUN = 170 // most bodies, flat strips, lamps at once; where the wind comes from (as in rides_water.py); drawn as far as so many times its length; metres within which it throws a real shadow
/** Colours, all invented: body and trim, by the first word of the kind's name. */
const PAINTS: Record<string, [number, number][]> = {
  v: [[0xdfe3e6, 0x1f4a86]], iii: [[0xd9dde0, 0x2a5a94]], i: [[0xe6e3da, 0x35527c]], can: [[0xd4dadf, 0x2f6f8f]], wce: [[0xe9e8e4, 0x5b3f86]], loco: [[0x7d1f1c, 0xd8d3c4], [0x23262a, 0xb5542a], [0x1f4a3a, 0xd9b44a]], hopper: [[0x8d8f8c, 0x73756f], [0x7a3f2c, 0x643223], [0xb9a66b, 0x9a8752], [0x4f6b5b, 0x3f5749]], tank: [[0x1d1f21, 0x1d1f21], [0xdad8d0, 0x6f7376], [0x1d1f21, 0x1d1f21]], box: [[0x6d3426, 0x552519], [0x2f4a63, 0x243a50], [0x8a6a35, 0x6d5226], [0x57605c, 0x424a47]], lumber: [[0x6a3527, 0], [0x31444f, 0]],
  seabus: [[0x1c3f8f, 0xe3b13a]], bowen: [[0xf0f1ef, 0x2f5f94]], ship: [[0xf0f1ef, 0x2f5f94]], taxi: [[0x2456a0, 0xe9e6dc], [0x1f6f63, 0xe9e6dc], [0x2456a0, 0xe9e6dc]], aqua: [[0xf0eee6, 0xd9552a], [0x2f6fa8, 0xe0b23c], [0xd84a3a, 0x3f8f6a], [0x4f4a8c, 0xe0b23c]], quay: [[0x1f7f8c, 0xf0eee6]], yacht: [[0xf3f2ec, 0], [0xf3f2ec, 0], [0x1f3355, 0], [0xf3f2ec, 0], [0x7a2028, 0], [0xf3f2ec, 0], [0x24473c, 0]], sloop: [[0xf3f2ec, 0x24508c], [0xf3f2ec, 0x7a2028], [0x1f3355, 0xd8d2c0], [0xf3f2ec, 0x2f6b55], [0xe9e2cf, 0x3a3f46]], motor: [[0xf4f3ee, 0x24508c], [0xf4f3ee, 0x2b2f33], [0xf4f3ee, 0x8c2b2b]], launch: [[0xf4f3ee, 0x8a2f2a], [0x20406b, 0xe9e2cf], [0xf4f3ee, 0x5a4632], [0x7c1f24, 0xe9e2cf], [0x2f4f46, 0xe9e2cf]], tender: [[0xb4b8bb, 0], [0x2e3338, 0], [0x8d9499, 0], [0xc2b9a4, 0]], tug: [[0x1f2b3a, 0xb5542a], [0x7a2420, 0xe0b23c], [0x23452f, 0xe9e6dc], [0x1d2f55, 0xc9502f]],
  eight: [[0xece9df, 0], [0x24508c, 0]], dragon: [[0x9c2a24, 0], [0x20603f, 0]], kayak: [[0xd8492a, 0], [0xe3b52f, 0], [0x2f7fb0, 0], [0x5a9a3c, 0]], board: [[0x4fb0b8, 0], [0xe8e4d6, 0], [0xe08a3a, 0]], pilot: [[0x24292f, 0xd9552a]], bulker: [[0x1f2a33, 0xe0b23c], [0x6a2420, 0xe9e6dc], [0x1f3f66, 0xe9e6dc], [0x2f5a4a, 0xe9e6dc], [0x33383c, 0xb5542a]],
  heli: [[0xe9ebec, 0x24508c]], narrow: [[0x16305e, 0], [0x0d7c86, 0], [0x9c2531, 0], [0x5a3480, 0], [0xd5641c, 0]], wide: [[0x9c2531, 0], [0x16305e, 0], [0xc79a2e, 0]], prop: [[0x0d7c86, 0], [0x1d6b45, 0]], float: [[0xe0a81e, 0], [0x182a4a, 0], [0x6e1f2c, 0]],
}
const paints = (kind: string) => PAINTS[kind.split('_')[0]] ?? [[0xf4f3ee, 0x8a8f94]] as [number, number][]
const ink = (hex: number) => { const c = new Color(hex); return Math.round(c.r * 255) * 65536 + Math.round(c.g * 255) * 256 + Math.round(c.b * 255) }
const RAIL = /^(v|iii|i|can|wce|loco|well|hopper|tank|box|lumber)(_|$)/, SMALL = /^(taxi|aqua|quay|yacht|sloop|motor|launch|tender|cruiser|kayak|board|eight|dragon|pilot|tug)$/, LIGHT = [[1, .96, .88], [1, .05, .03], [.1, 1, .35], [1, .95, .84], [1, .04, .02], [1, 1, 1], [1, .97, .9]]
/** What each run sounds like (core/heard.ts); those not named here are motor boats, null = nothing to hear. */
const VOICE: Record<string, string> = { kg: 'skytrain', ki: 'skytrain', pw: 'skytrain', bd: 'skytrain', mi: 'skytrain', yv: 'skytrain', br: 'skytrain', w: 'west coast express', f1a: 'freight', f1b: 'freight', f2: 'freight', f3: 'freight', f4: 'freight', SeaBus: 'seabus', 'Bowen Island ferry': 'ferry', 'Nanaimo ferry': 'ferry', yacht: 'yacht', tug: 'tug', 'tug and barge': 'tug', seaplane: 'seaplane', airliner: 'airliner', helicopter: 'helicopter' }, METRO = /^(skytrain|canada line)/, SILENT = /^(kayak|paddleboard|rowing eight|dragon boat)$/
const voice = (run: string) => VOICE[run] ?? VOICE[run.slice(0, 2)] ?? 'boat' // kga and kgb are trains of kg
const mixed = (n: number) => { const s = Math.sin(n * 91.7 + 3.1) * 43758.5; return s - Math.floor(s) }, ease = (x: number, a: number, b: number) => { const t = Math.min(Math.max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t) }
interface Kind { name: string; near: number; far: number; fine: number; id: number; lamps: Lamp[]; tall: number; wake: number; rail: boolean; craft: boolean; small: boolean; double: boolean; paint: [number, number][] }
/** tied: it goes no more, but lies at its dock while somebody looks */
interface State { phase: number; on: boolean[]; tied: boolean }
interface Mover { run: Run; copy: number; /** where it was looked at last */ hints: Int32Array; near: Uint8Array; own: number[]; ink: [number, number][]; reach: number; fast: number; rest: number; slept: number; walked: number; /** seconds into the trip at which a seaplane waits for better sight, else -1 */ held: number; voice: Voice; calls: number; polled: number }
const make: LayerFactory = async ctx => {
  const [index, file, craft] = await Promise.all([fetch('/tiles/rides/index.json').then(r => r.json()), fetch('/tiles/rides/all.bin').then(r => r.arrayBuffer()), new GLTFLoader().loadAsync('/tiles/planes/models.glb')])
  const note: Note = index.tiles.all, f = table(file); if (f.gate) life().rails(f.gate.data as Int32Array, f.shut0.data as Uint32Array, f.shut.data as Uint16Array) // cars wait at level crossings
  const runs = timetable(f, note), shapes: [BufferGeometry, BufferGeometry][] = [], kinds: (Kind | undefined)[] = [], used = new Set<number>(runs.flatMap(r => r.gang.map(b => b.kind))), still = f.still.data; for (let i = 0; i < still.length; i += 6) used.add(still[i])
  for (const [k, [name, long, wide]] of note.kinds.entries()) {
    if (!used.has(k)) { kinds.push(undefined); continue }
    const own = SHAPES[name], air = CRAFT[name], id = IDS.indexOf(name)
    if (own) shapes[k] = [true, false].map(fine => { const kit = new Kit(fine); own.build(kit, long, wide); return kit.done() }) as [BufferGeometry, BufferGeometry]
    else shapes[k] = ['near', 'far'].map(s => { const g = (craft.scene.getObjectByName(`${name}_${s}`) as Mesh).geometry, n = g.attributes.position.count, o = new BufferGeometry(); for (const [a, w, C, u] of [['position', 3, Float32Array, 1], ['normal', 3, Float32Array, 1], ['color', 4, Uint8Array, 255]] as const) { const from = g.attributes[a], to = new C(n * w); for (let i = 0; i < n; i++) for (let j = 0; j < w; j++) to[i * w + j] = Math.round(from.getComponent(i, j) * u * (u > 1 ? 1 : 1e5)) / (u > 1 ? 1 : 1e5); o.setAttribute(a, new BufferAttribute(to, w, u > 1)) } if (name === 'float' || name === 'prop') { const q = o.attributes.color.array; for (let i = 0; i < n * 4; i += 4) if (q[i] === 2 && q[i + 1] === 2 && q[i + 2] === 2 && !q[i + 3]) { q[i] = q[i + 1] = q[i + 2] = 8; q[i + 3] = PART.spin } } /* the blades are the black parts */ o.setIndex(Array.from(g.index!.array)); return o }) as [BufferGeometry, BufferGeometry]
    kinds.push({ name, near: 0, far: 0, fine: long * 8 + 45, id: id < 0 ? IDS.length - 1 : id, lamps: own ? own.lamps?.(long, wide) ?? [] : air.lamps, tall: own ? own.tall : air.tall, wake: own ? own.wake ?? 0 : name === 'float' ? .3 : 0, rail: RAIL.test(name), craft: !own || name === 'heli', small: SMALL.test(name), double: /^(seabus|bowen|ship)$/.test(name), paint: paints(name).map(([a, b]) => [ink(a), ink(b)]) })
    await new Promise(r => setTimeout(r)) // a breath between models
  }
  const all = shapes.flat(), batch = new BatchedMesh(SLOTS, all.reduce((n, g) => n + g.attributes.position.count, 0), all.reduce((n, g) => n + g.index!.count, 0), bodies(note.signs ?? [])); batch.name = 'rides'; batch.sortObjects = batch.frustumCulled = batch.perObjectFrustumCulled = false; batch.receiveShadow = true; batch.customDepthMaterial = shades()
  shapes.forEach((g, k) => { kinds[k]!.near = batch.addGeometry(g[0]); kinds[k]!.far = batch.addGeometry(g[1]) }); const first = kinds.find(k => k)!.far; for (let i = 0; i < SLOTS; i++) { batch.addInstance(first); batch.setColorAt(i, new Vector4()); batch.setVisibleAt(i, false) } all.forEach(g => g.dispose())
  // wakes and shade: strips of STEPS pieces, bent along four points
  const strip = new InstancedBufferGeometry(), at: number[] = [], tri: number[] = []; for (let i = 0; i <= STEPS; i++) { at.push(-1, 0, i / STEPS, 0, 0, i / STEPS, 1, 0, i / STEPS); if (i) for (const q of [0, 1]) { const a = i * 3 + q; tri.push(a - 3, a - 2, a, a - 2, a + 1, a) } } strip.setAttribute('position', new BufferAttribute(new Float32Array(at), 3)); strip.setAttribute('normal', new BufferAttribute(new Float32Array(at.length).fill(1), 3)); strip.setIndex(tri)
  const flat = ['aP', 'aQ', 'aW'].map(n => { const a = new InstancedBufferAttribute(new Float32Array(FLATS * 4), 4); a.setUsage(DynamicDrawUsage); strip.setAttribute(n, a); return a }), [P, Q, W] = flat.map(a => a.array), foam = new Mesh(strip, flats()); strip.instanceCount = 0; foam.frustumCulled = false; foam.receiveShadow = true; foam.renderOrder = 1; foam.name = 'wakes'
  const pixel = { value: .001 }, clear = { value: 16000 }, dots = new BufferGeometry(), lampAt = new BufferAttribute(new Float32Array(LAMPS * 3), 3).setUsage(DynamicDrawUsage), lampGlow = new BufferAttribute(new Float32Array(LAMPS * 4), 4).setUsage(DynamicDrawUsage); dots.setAttribute('position', lampAt); dots.setAttribute('aGlow', lampGlow); dots.setDrawRange(0, 0); const glow = new Points(dots, glows(pixel, clear)); glow.frustumCulled = false; glow.renderOrder = 10; glow.name = 'ride lamps'
  ctx.scene.add(batch, foam, glow)
  const movers: Mover[] = [], states = new Map<Run, State>()
  /** The three kinds of SkyTrain sound different: the first car says which it is. */
  const voiced = (run: Run) => { const car = kinds[run.gang[0].kind]!.name, kind = voice(run.name); return kind !== 'skytrain' ? kind : car.startsWith('i_') ? 'skytrain i' : car.startsWith('can') ? 'canada line' : kind }
  for (const [n, run] of runs.entries()) {
    const copies = Math.max(1, Math.ceil(run.trip.T / run.trip.every - 1e-6)), size = Math.max(...run.gang.map(b => b.long)), rail = kinds[run.gang[0].kind]!.rail; states.set(run, { phase: -1, on: Array(copies).fill(false), tied: false })
    for (let copy = 0; copy < copies; copy++) movers.push({ run, copy, hints: new Int32Array(run.gang.length * 2), near: new Uint8Array(run.gang.length), own: run.gang.map(b => Math.floor(mixed(n * 7 + Math.round(Math.abs(b.off) * (rail && run.trip.doors.length ? 1 : b.off < 0 ? 3 : 1))) * 255)), ink: run.gang.map((b, i) => { const p = kinds[b.kind]!.paint; return p[(kinds[b.kind]!.rail ? kinds[b.kind]!.name === 'loco' ? run.paint + run.name.length + n : Math.floor(mixed(n + i * 3.7) * 97) : run.paint) % p.length] }), reach: Math.min(REACH * size, 30000), fast: run.rhythm === 'flights' ? 145 : rail ? 24 : 14, rest: 0, slept: 0, walked: 0, held: -1, voice: { id: movers.length, kind: voiced(run), x: 0, y: 0, z: 0, speed: 0, effort: 0, call: 0, which: undefined }, calls: 0, polled: -9 })
  }
  // ships at anchor: they swing about their chains, a few degrees and back within the hour
  const berths = Array.from({ length: still.length / 6 }, (_, i) => { const o = i * 6, k = kinds[still[o]]!, a = still[o + 4] * Math.PI / 180, long = note.kinds[still[o]][1]; return { k, long, x: still[o + 1] / 100, y: still[o + 2] / 100, z: still[o + 3] / 100, fx: Math.sin(a), fz: -Math.cos(a), turn: a, ax: still[o + 1] / 100 + Math.sin(a) * (long / 2 + Math.min(60, long)), az: still[o + 3] / 100 - Math.cos(a) * (long / 2 + Math.min(60, long)), ink: k.paint[still[o + 5] % k.paint.length] } })
  const geo = new Int32Array(SLOTS).fill(first), seen = new Uint8Array(SLOTS), looks = new Float64Array(SLOTS * 4).fill(-1), m = new Matrix4(), e = m.elements, look = new Vector4(), view = new Frustum(), ball = new Sphere(), a: Spot = { x: 0, y: 0, z: 0, pitch: 0, bank: 0 }, b: Spot = { ...a }, c: Spot = { ...a }, screen = new Vector2(), eye = new Vector3(), last = new Vector3(1e9, 0, 0)
  /** Does this run go now? */
  const goes = (r: Run) => { const w = weather.now, wet = ease(w.rain, .02, .2), blind = 1 - ease(w.sight, 800, 2500); return r.name === 'seaplane' && w.sight < 3000 ? false : share_(r.rhythm, day.hour) * (r.rhythm === 'leisure' ? (1 - .82 * wet) * (1 - .8 * blind) * (1 - .9 * ease(w.snow, 0, .2)) : 1) > r.rank }
  const settle = (r: Run, s: State, copy: number) => { const on = goes(r); s.tied = !on && r.name === 'SeaBus' && !r.paint; s.on[copy] = on || s.tied } // the first SeaBus lies at Waterfront when none sails
  let furled = 0, swell = 1, lamp = 0, n = 0, was = 0, flatsN = 0, lampsN = 0, clock = 0, hour = -1, walked = 0, nearest = 1e9, night = 0, time = 0, off: (() => void) | undefined
  /** Writes one body: where, which way, how it leans, what it shows. */
  function body(k: Kind, wide: number, x: number, y: number, z: number, fx: number, fy: number, fz: number, bank: number, scale: number, d: number, fine: boolean, look3: number, lights: number, own: number, paint: [number, number], sign = 0, moored = false) {
    if (n >= SLOTS) return
    let rx = -fz, rz = fx; const l = Math.hypot(rx, rz) || 1; rx /= l; rz /= l; let ux = -rz * fy, uy = rz * fx - rx * fz, uz = rx * fy, sx = rx, sy = 0, sz = rz // right = ahead x up; up = right x ahead
    if (bank) { const cs = Math.cos(bank), sn = Math.sin(bank); sx = rx * cs - ux * sn; sy = -uy * sn; sz = rz * cs - uz * sn; ux = ux * cs + rx * sn; uy *= cs; uz = uz * cs + rz * sn }
    e[0] = sx * scale; e[1] = sy * scale; e[2] = sz * scale; e[4] = ux * scale; e[5] = uy * scale; e[6] = uz * scale; e[8] = -fx * scale; e[9] = -fy * scale; e[10] = -fz * scale; e[12] = x; e[13] = y; e[14] = z
    const i = n++, g = fine ? k.near : k.far, w = k.id + 32 * lights + 128 * own + 32768 * sign, o = i * 4; if (geo[i] !== g) { batch.setGeometryIdAt(i, g); geo[i] = g } if (!seen[i]) { batch.setVisibleAt(i, true); seen[i] = 1 } batch.setMatrixAt(i, m)
    if (looks[o] !== paint[0] || looks[o + 1] !== paint[1] || looks[o + 2] !== look3 || looks[o + 3] !== w) { looks[o] = paint[0]; looks[o + 1] = paint[1]; looks[o + 2] = look3; looks[o + 3] = w; batch.setColorAt(i, look.set(paint[0], paint[1], look3, w)) }
    if (d < nearest) nearest = d
    if (lamp > .01 || k.craft || lights) for (const q of k.lamps) {
      if (lampsN >= LAMPS) break; const [qx, qy, qz] = q.at, X = x + (sx * qx + ux * qy - fx * qz) * scale, Y = y + (sy * qx + uy * qy - fy * qz) * scale, Z = z + (sz * qx + uz * qy - fz * qz) * scale; let power = lamp, r = .3, kind = q.kind
      if (kind === 0 || kind === 6) { if (kind === 0 ? !lights : moored) continue; /* no landing light at the dock */ const face = ((eye.x - X) * fx + (eye.y - Y) * fy + (eye.z - Z) * fz) / (Math.hypot(eye.x - X, eye.y - Y, eye.z - Z) || 1); if (face <= 0) continue; r = kind ? .8 : lights === 2 ? .22 : .42; power = (kind ? 5 : lights === 2 ? 2 : 3.4) * (.12 + .88 * face * face) * (.25 + .75 * lamp); if (lights === 2) kind = 1 }
      else if (kind === 4 || kind === 5) { const s = (time * .9 + own * .0137 + (kind === 5 ? .5 : 0)) % 1; power = s < .07 || kind === 5 && s > .12 && s < .17 ? 5 * (.4 + .6 * lamp) : 0; r = .45 } else { power *= 1.8; r = .22 }
      if (power < .02) continue; const c = LIGHT[kind], j = lampsN++; lampAt.array[j * 3] = X; lampAt.array[j * 3 + 1] = Y; lampAt.array[j * 3 + 2] = Z; lampGlow.array.set([c[0] * power, c[1] * power, c[2] * power, r], j * 4)
    }
  }
  const lay = (x0: number, z0: number, x1: number, z1: number, x2: number, z2: number, x3: number, z3: number, y: number, w0: number, w1: number, strength: number) => { if (flatsN >= FLATS || Math.abs(strength) < .01) return; const o = flatsN++ * 4; P[o] = x0; P[o + 1] = z0; P[o + 2] = x1; P[o + 3] = z1; Q[o] = x2; Q[o + 1] = z2; Q[o + 2] = x3; Q[o + 3] = z3; W[o] = y; W[o + 1] = w0; W[o + 2] = w1; W[o + 3] = strength }
  const shade = (x0: number, y0: number, z0: number, x1: number, z1: number, wide: number, strength: number) => lay(x0, z0, x0 + (x1 - x0) / 3, z0 + (z1 - z0) / 3, x0 + (x1 - x0) * 2 / 3, z0 + (z1 - z0) * 2 / 3, x1, z1, y0, wide, wide, -strength)
  function go(q: Mover, state: State) {
    const { run } = q, { trip, gang } = run; let t = state.phase + q.copy * trip.every; if (q.held >= 0) t = q.held; if (t >= trip.T) { q.rest = 0; q.held = -1; return false }
    when(trip, t); if (q.held < 0 && run.name === 'seaplane' && now.v === 0 && weather.now.sight < 3000) q.held = t; const leg = now.leg, s = now.s, v = now.v, face = leg.face, C = leg.course; place(C, s, q.hints[0], a); const d = Math.hypot(a.x - eye.x, a.y - eye.y, a.z - eye.z), reach = Math.min(q.reach * Math.max(quality.range, .6), weather.now.sight * 1.6), // beyond that all is one grey
       spare = d - reach - run.half
    if (spare > 0) { q.rest = spare; q.slept = clock; q.walked = walked; return false }
    ball.center.set(a.x, a.y + 5, a.z); ball.radius = run.half + 25; if (d > SUN + run.half && !view.intersectsSphere(ball)) return false; if (!state.on[q.copy]) return true // waits until nobody looks, or its next departure
    let door = 0; for (const [t0, t1, side] of trip.doors) if (t > t0 && t < t1) { door = side * Math.min((t - t0) / 2.2, (t1 - t) / 2.2, 1); break }
    const speed = Math.abs(v), many = gang.length
    for (let i = 0; i < many; i++) {
      const g: Body = gang[i], k = kinds[g.kind]!, at = s + face * g.off; if (C.dark.length && under(C, at)) continue
      let scale = 1; if (!C.ring && !k.craft && (leg.open[0] && at < 26 || leg.open[1] && at > C.end - 26)) { scale = Math.min(leg.open[0] ? at / 26 : 1, leg.open[1] ? (C.end - at) / 26 : 1); if (scale < .02) continue }
      const r = g.long * (k.rail ? .36 : .3) * face; q.hints[i * 2] = place(C, at + r, q.hints[i * 2], a); q.hints[i * 2 + 1] = place(C, at - r, q.hints[i * 2 + 1], b)
      let x = (a.x + b.x) / 2, y = (a.y + b.y) / 2, z = (a.z + b.z) / 2, fx = a.x - b.x, fy = a.y - b.y, fz = a.z - b.z, l = Math.hypot(fx, fy, fz)
      if (!l) { place(C, at, q.hints[i * 2], b); fx = a.x - b.x; fy = a.y - b.y; fz = a.z - b.z; l = Math.hypot(fx, fy, fz) || 1 } // the course turns back on itself right here, so both ends lie on one spot: it faces the way it will leave
      fx /= l; fy /= l; fz /= l
      const far = Math.hypot(x - eye.x, y - eye.y, z - eye.z); if (far > reach) continue; if (far > reach * .88) scale *= (reach - far) / (reach * .12)
      let bank = 0, sail = 0, lights = 0, pitch = 0; const own = q.own[i]
      if (k.craft) { place(C, at, q.hints[i * 2], c); x = c.x; y = c.y; z = c.z; pitch = c.pitch * Math.PI / 180; bank = c.bank * Math.PI / 180; l = Math.hypot(fx, fz) || 1; fx /= l; fz /= l; fy = Math.tan(pitch) }
      else if (k.name === 'yacht') { const h = Math.atan2(fx, -fz) * 180 / Math.PI; let w = (WIND - h) % 360; if (w > 180) w -= 360; else if (w < -180) w += 360; const u = Math.abs(w), side = w > 0 ? -1 : 1; sail = side * Math.min(Math.max((u - 25) * .62, 0) + Math.min(u / 25, 1) * 8, 76) * Math.min((180 - u) / 14, 1) * Math.PI / 180 * (1 - furled) + 4 * Math.round(furled * 20); bank = side * .24 * Math.sin(u * Math.PI / 180) * Math.min(u / 25, 1) * (1 - furled) }
      if (k.small) { const p = own * .7, A = Math.min(.06 / Math.sqrt(g.long) * 2, .04) * swell, T = time * 2 * Math.PI / 3600; bank += A * Math.sin(T * 571 + p); pitch = A * .6 * Math.sin(T * 743 + p * 2) + (/^(motor|cruiser|pilot|launch|tender)$/.test(k.name) ? .06 * ease(speed, 3, 9) : 0); y += .04 * swell * Math.sin(T * 659 + p); fy = pitch } // a little swell
      l = Math.hypot(fx, fy, fz); fx /= l; fy /= l; fz /= l
      const turned = k.rail && g.off < -.1 && many > 1; if (k.rail && many > 1) lights = i ? i === many - 1 ? 2 : 0 : 1; if (turned) { fx = -fx; fy = -fy; fz = -fz }
      const fine = far < k.fine * quality.range * (q.near[i] ? 1.04 : .96); q.near[i] = fine ? 1 : 0; body(k, g.wide, x, y, z, fx, fy, fz, bank, scale, far, fine, k.rail ? door * (turned ? -1 : 1) : k.craft ? +(speed > .05 || k.name === 'heli') : door || sail, lights, own, q.ink[i], lights ? leg.sign : 0)
      if (k.rail) { if (far < 260) { const h = g.long / 2 - .3; l = Math.hypot(fx, fz) || 1; shade(x - fx / l * h, y - .16, z - fz / l * h, x + fx / l * h, z + fz / l * h, 1.75, .55 * (1 - ease(far, 180, 260))) } }
      else if (k.wake && (!k.craft || y < note.level + .3)) {
        if (far < 420) { const h = g.long / 2 + .4; l = Math.hypot(fx, fz) || 1; shade(x - fx / l * h, note.level + .012, z - fz / l * h, x + fx / l * h, z + fz / l * h, g.wide * .62, .4 * (1 - ease(far, 300, 420))) }
        const since = C.ring ? 1e9 : Math.abs(at - leg.s[0]) + g.long * .4, long = Math.min(speed * 9 + g.long * .3, since), power = Math.min(k.wake * 1.6, 1) * ease(v * face, .3, k.wake > .5 ? 4.5 : 2) * (1 - ease(far, reach * .5, reach * .85)) * (g.off < 0 && many > 1 ? .6 : 1)
        if (power > .02 && long > 1) { const h = q.hints[i * 2 + 1], o = at + face * g.long * .25, u = -face * long / 3; place(C, o, h, a); const x0 = a.x, z0 = a.z; place(C, o + u, h, a); const x1 = a.x, z1 = a.z; place(C, o + u * 2, h, a); const x2 = a.x, z2 = a.z; place(C, o + u * 3, h, a); const x3 = a.x, z3 = a.z, w = Math.min(g.wide, k.name === 'eight' ? .7 : 99) * .42; lay(x0, z0, (-5 * x0 + 18 * x1 - 9 * x2 + 2 * x3) / 6, (-5 * z0 + 18 * z1 - 9 * z2 + 2 * z3) / 6, (2 * x0 - 9 * x1 + 18 * x2 - 5 * x3) / 6, (2 * z0 - 9 * z1 + 18 * z2 - 5 * z3) / 6, x3, z3, note.level + .02, w, w + long * .17, power) }
      }
    }
    return true
  }
  // Heard: trains at whichever car is nearest, a freight train's engine as a second voice (which 'engine'). call goes up when doors are about to close ('doors'), and for a horn ('horn'): a freight train 15 s before a level crossing, but at most every 7 minutes (whistles are banned at most crossings here), ferries as they cast off.
  const list: Voice[] = [], engines = new Map<Mover, Voice>(), quiet = movers.filter(q => !SILENT.test(q.run.name)), harbour: Voice[] = berths.filter(s => s.long > 100).map((s, i) => ({ id: 5000 + i, kind: 'freighter', x: s.x, y: 8, z: s.z, speed: 0, effort: .1 })), gates = f.gate?.data ?? [], blasts = new Map<Trip, [number, string][]>()
  for (const { trip, name } of runs) if (!blasts.has(trip)) { // the moments of every call of a trip
    const l: [number, string][] = trip.doors.map(d => [d[1] - 3.2, 'doors']), kind = voice(name); blasts.set(trip, l)
    if (kind === 'seabus' || kind === 'ferry') for (const g of trip.legs) for (let i = 1; i < g.t.length; i++) if (g.v[i - 1] === 0 && Math.abs(g.s[i] - g.s[i - 1]) > 1) l.push([g.t[i - 1] + 1, 'horn'])
    if (kind === 'freight') { let last = -420; for (let t = 0; t < trip.T; t += 3) { when(trip, t + 15); const c = now.leg.course, front = now.s + now.leg.face * runs.find(r => r.trip === trip)!.half; if (t - last < 420 || front < 0 || front > c.end || under(c, front)) continue; place(c, front, 0, a); for (let i = 0; i < gates.length; i += 2) if (Math.hypot(gates[i] / 100 - a.x, gates[i + 1] / 100 - a.z) < 35) { l.push([t, 'horn']); last = t; break } } }
    l.sort((p, q) => p[0] - q[0])
  }
  heard('rides', () => {
    list.length = 0
    for (const q of quiet) {
      const s = states.get(q.run)!, { trip, gang } = q.run, v = q.voice, loud = v.kind === 'freight' || v.kind === 'ferry' || v.kind === 'seabus' || v.kind === 'airliner' ? 6000 : 1500; if (!s.on[q.copy] || q.rest > loud) continue
      const t = q.held >= 0 ? q.held : s.phase + q.copy * trip.every; if (t >= trip.T) continue
      when(trip, Math.min(t + .5, trip.T)); const later = Math.abs(now.v); when(trip, t); const leg = now.leg, at = now.s, speed = Math.abs(now.v), gain = (later - speed) * 2; let best = 1e9, d = 1e9; place(leg.course, at, q.hints[0], b); if (Math.hypot(b.x - eye.x, b.z - eye.z) > loud + q.run.half) continue
      for (const g of gang) { const o = at + leg.face * g.off; if (leg.course.dark.length && under(leg.course, o)) continue; place(leg.course, o, q.hints[0], a); d = Math.hypot(a.x - eye.x, a.y - eye.y, a.z - eye.z); if (d < best) { best = d; v.x = a.x; v.y = a.y; v.z = a.z } }
      if (best > loud) continue
      const past = blasts.get(trip)!; let count = 0; while (count < past.length && past[count][0] <= t) count++
      if (count > q.calls && clock - q.polled < 3) { v.call!++; v.which = past[count - 1][1] } q.calls = count; q.polled = clock; v.speed = speed
      if (v.kind === 'seaplane' || v.kind === 'airliner') { place(leg.course, at + 40, q.hints[0], a); place(leg.course, at, q.hints[0], b); const up = a.y - b.y, jet = v.kind === 'airliner'; if (speed === 0 && !jet) continue; v.effort = up > 1 ? .85 : gain > .8 ? 1 : jet && speed > 30 && gain < -1 ? .8 : up < -.5 ? .35 : speed > 30 ? .5 : .15 }
      else v.effort = v.kind === 'helicopter' ? speed < 20 ? .9 : .7 : METRO.test(v.kind) ? Math.min(Math.abs(gain), 1) : v.kind === 'freight' || v.kind === 'west coast express' ? Math.min(.25 + Math.abs(gain) * 3, 1) : v.kind === 'yacht' ? furled * .3 : Math.min((speed > .1 ? .3 : .12) + Math.abs(gain) * 4, 1)
      list.push(v)
      if (v.kind === 'freight') { let e = engines.get(q); if (!e) engines.set(q, e = { ...v, id: v.id + 2500, which: 'engine', call: 0 }); const o = at + leg.face * gang[0].off; if (leg.course.dark.length && under(leg.course, o)) continue; place(leg.course, o, q.hints[0], a); e.x = a.x; e.y = a.y + 2; e.z = a.z; e.speed = speed; e.effort = v.effort; if (Math.hypot(a.x - eye.x, a.z - eye.z) < 1500) list.push(e) }
    }
    for (const v of harbour) if (Math.hypot(v.x - eye.x, v.z - eye.z) < 1500) list.push(v)
    return list
  })
  const wait = f.way && folk(f, note, runs, r => r.gang.flatMap(b => doorsOf(kinds[b.kind]!.id).map(d => b.off + d)), goes, (r, t) => states.get(r)!.on[Math.floor(t / r.trip.every)]) // an older file has no ways: nobody waits
  return { name: 'rides', update(dt, camera) {
    clock += dt; time = day.u.uDayTime.value; night = day.u.uDayNight.value; const w = weather.now; gloom.value = Math.max(ease(w.rain, .02, .05), 1 - ease(w.sight, 1300, 1900), ease(w.snow, .02, .1)); lamp = Math.max(night, gloom.value * .55); clear.value = w.sight / 2.8; swell = 1 + Math.max(w.wind - 3, 0) * .22
    const turn = Math.abs(((w.from - WIND) % 360 + 540) % 360 - 180); furled = Math.min(1, Math.max(0, furled + (turn > 60 || w.wind < 1 ? 1 : -1) * (clock > dt ? dt / 40 : 1))); eye.copy(camera.position); walked += Math.min(eye.distanceTo(last), 1e6); last.copy(eye); ctx.renderer.getSize(screen); pixel.value = 2 * Math.tan(ctx.camera.fov * Math.PI / 360) / screen.y
    view.setFromProjectionMatrix(m.multiplyMatrices(ctx.camera.projectionMatrix, ctx.camera.matrixWorldInverse), ctx.camera.coordinateSystem, ctx.camera.reversedDepth); m.identity(); was = n; n = flatsN = lampsN = 0; nearest = 1e9; wait?.(time, clock, camera, view)
    let leapt = Math.abs((day.hour - hour + 36) % 24 - 12) > .05 /* set by hand; while the day runs by itself nothing comes or goes in view */; hour = day.hour; for (const [run, s] of states) { // who runs is only decided when it sets off, or while nobody sees it
      const every = run.trip.every, p = ((time - run.start) % every + every) % every, jump = p - s.phase, wraps = jump < -every / 2 && p < 5 && s.phase > every - 5; if (s.phase < 0 || leapt && !wraps || !wraps && (jump < -.001 || jump > 5)) { for (let i = 0; i < s.on.length; i++) settle(run, s, i); leapt = true } else if (wraps) { const on = goes(run); if (run.trip.T !== every) { s.on.pop(); s.on.unshift(on) } else if (on || !s.on[0]) { s.on[0] = on; s.tied = false } else s.tied = true } s.phase = p // one that is out at its dock stays there until nobody looks
    }
    if (leapt) for (const q of movers) { q.rest = 0; q.held = -1 } // the clock was set: nothing is where it was
    for (const q of movers) { if (q.rest > walked - q.walked + q.fast * (clock - q.slept)) continue; const s = states.get(q.run)!; if (s.tied) q.held = 0; if (!go(q, s)) { settle(q.run, s, q.copy); q.held = -1 } }
    for (const s of berths) { const a = s.turn + (s.k.craft ? 0 : .09) * Math.sin((time / 3600 + s.ax * .0137) * 2 * Math.PI), h = s.long / 2 + Math.min(60, s.long); s.fx = Math.sin(a); s.fz = -Math.cos(a); s.x = s.ax - s.fx * h; s.z = s.az - s.fz * h; const d = Math.hypot(s.x - eye.x, s.y - eye.y, s.z - eye.z); ball.center.set(s.x, 15, s.z); ball.radius = s.long * .6; if (!view.intersectsSphere(ball)) continue; body(s.k, 30, s.x, s.y, s.z, s.fx, 0, s.fz, 0, 1, d, d < s.k.fine, 0, 0, 77, s.ink, 0, true) }
    for (let i = n; i < was; i++) if (seen[i]) { batch.setVisibleAt(i, false); seen[i] = 0 }
    batch.visible = n > 0; foam.visible = flatsN > 0; strip.instanceCount = flatsN; for (const x of flat) { x.clearUpdateRanges(); x.addUpdateRange(0, flatsN * 4); x.needsUpdate = flatsN > 0 }
    glow.visible = lampsN > 0; dots.setDrawRange(0, lampsN); lampAt.clearUpdateRanges(); lampAt.addUpdateRange(0, lampsN * 3); lampGlow.clearUpdateRanges(); lampGlow.addUpdateRange(0, lampsN * 4); if (lampsN) lampAt.needsUpdate = lampGlow.needsUpdate = true
    if (nearest < SUN) off ??= moving(batch); else if (off) { off(); off = undefined } // real shadows only when something is close enough to throw one
  } }
}
export default make
