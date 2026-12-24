import { BufferAttribute, BufferGeometry, DataTexture, NearestFilter, RGBAIntegerFormat, UnsignedIntType } from 'three'
import { bikes, farBike, isBike, LIMBS, TWO } from './bikes'
import { across, along, BEACON, BOARD, BONE, builder, curve, GLASS, GLOSS, HEAD, PAINT, SALOON, SECOND, SIGN, TAIL, TRIM, type B, type P } from './build'
import { buses, isBus, SALOONS } from './buses'
import { BODY, farModel, model, SHAPE } from './cars'
import { KINDS } from './kinds'
import { isWork, works } from './works'
/** Every model of every kind at four grades of detail, cut into pieces of QUADS quads, in one picture. A vehicle is then a list of pieces, and all vehicles together are one instanced draw (place.ts).
 *  A corner: [x | y << 16, z | part << 16 | bone << 24, normal (octahedral, 16 bits each), red | green << 8 | blue << 16 | more << 24]. */
export const QUADS = 24, CORNERS = QUADS * 4, GRADES = 4, WIDE = CORNERS * 20, COLUMNS = 32
export interface Kit { corners: DataTexture; /** [first piece, number of pieces] of kind * GRADES + grade; grade 0 = at arm's length, 3 = far off */ pieces: Int32Array; /** row in `corners` from which on it holds what place.ts must know of each kind: COLUMNS texels a kind, floats */ joints: number; /** a piece with nothing in it */ blank: number; }
const f16 = (x: number) => Math.max(0, Math.min(65535, Math.round(x)))
/** The far shape of a car (cars.ts, farModel) stretched as the shader of the parked ones stretches it. */
function farCar(W: number, H: number, belt: number, L: number, cab: number[]): BufferGeometry {
  const g = farModel(), p = g.attributes.position, k = g.attributes.aPart
  for (let i = 0; i < p.count; i++) {
    const zi = p.getZ(i), yi = p.getY(i), t = [-.5, ...cab, .5], n = Math.min(4, Math.max(0, Math.floor(zi)))
    let z = t[n] + (t[n + 1] - t[n]) * (zi - n); if (k.getX(i) === TRIM) z = (zi < 2 ? -.31 : .31) + (zi - Math.floor(zi) - .5) * .17; if (zi > 4.99) z = .5 + (zi - 5) * .002; if (zi < 0) z = -.502
    p.setXYZ(i, p.getX(i) * W / 2, yi < 0 ? 0 : yi < 1 ? .28 + (belt - .28) * yi : belt + (H - belt) * (yi - 1), z * L)
  }
  return g
}
const wheelsFar = (b: B, hw: number, r: number, axles: number[]) => { for (const z of axles) for (const s of [-1, 1]) along(b, TRIM, s * (hw + .01), z - r * .8, z + r * .8, 0, r * 1.7) }
/** Cab, body behind it, wheels and lamps: few flat pieces for trucks far off. */
function farTruck(b: B, L: number, c: [z1: number, H: number, hw: number], y0: number, box: [z0: number, z1: number, H: number, hw: number], axles: number[], k: number, light = false, hex?: number) {
  const h = L / 2, top = (z0: number, z1: number, y0: number, H: number, hw: number, k: number, hex?: number) => { along(b, k, -hw, z0, z1, y0, H, 0, hex); along(b, k, hw, z0, z1, y0, H, 0, hex); across(b, k, -hw, hw, y0, H, z0, -1, 0, hex); across(b, k, -hw, hw, y0, H, z1, 1, 0, hex); b.quad([-hw, H, z0], [-hw, H, z1], [hw, H, z1], [hw, H, z0], k, hex) }
  if (c[1]) { top(-h, c[0], .5, c[1], c[2], PAINT); across(b, GLASS, -c[2] * .85, c[2] * .85, c[1] * .6, c[1] * .9, -h - .02, -1); for (const s of [-1, 1]) { along(b, GLASS, s * (c[2] + .01), -h + .4, -h + 1.4, c[1] * .6, c[1] * .9); across(b, HEAD, s * c[2] * .75 - .15, s * c[2] * .75 + .15, .85, 1.0, -h - .03, -1) } }
  top(box[0], box[1], y0, box[2], box[3], k, hex); for (const s of [-1, 1]) across(b, TAIL, s * box[3] * .8 - .13, s * box[3] * .8 + .13, .8, .98, h + .02, 1)
  wheelsFar(b, Math.max(c[2], box[3]), .48, axles); if (light) b.box(BEACON, -.7, .7, c[1] + .02, c[1] + .14, -h + .8, -h + 1)
}
function farBus(b: B, L: number, hw: number, H: number, axles: number[], front: boolean, rear: boolean, blue: boolean, packs: [number, number][], wires?: number) {
  const h = L / 2; for (const s of [-1, 1]) { const x = s * hw; along(b, blue ? GLOSS : PAINT, x, -h, h, .35, 1, 0, blue ? 0x163c82 : undefined); along(b, PAINT, x, -h, h, 1, H - .1); along(b, TRIM, x + s * .01, -h + .3, h - .3, 1.1, H - .36); along(b, SALOON, x + s * .025, -h + (front ? 1.4 : .4), h - .5, 1.16, 2.4); if (front) across(b, HEAD, s * .85 - .15, s * .85 + .15, .66, .82, -h - .02, -1); if (rear) across(b, TAIL, s * 1.05 - .08, s * 1.05 + .08, 1.1, 1.5, h + .02, 1) }
  b.quad([-hw, H - .1, -h], [-hw, H - .1, h], [hw, H - .1, h], [hw, H - .1, -h], PAINT); wheelsFar(b, hw, .5, axles)
  across(b, PAINT, -hw, hw, .35, H - .1, -h, -1); if (front) { across(b, SALOON, -hw * .92, hw * .92, 1.05, 2.45, -h - .015, -1); across(b, SIGN, -.78, .78, 2.55, 2.78, -h - .02, -1) } across(b, PAINT, -hw, hw, .35, H - .1, h, 1)
  for (const [z0, z1] of packs) { const y = H + .15; b.quad([-.85, y, z0], [-.85, y, z1], [.85, y, z1], [.85, y, z0], PAINT); for (const s of [-1, 1]) along(b, PAINT, s * .85, z0, z1, H - .1, y) }
  if (wires !== undefined) for (const s of [-1, 1]) b.quad([s * .3 - .03, H + .2, wires], [s * .3 + .03, H + .2, wires], [s * .3 + .03, 5.5, wires + 5], [s * .3 - .03, 5.5, wires + 5], TRIM)
}
function far(name: string): BufferGeometry {
  const b = builder(), k = KINDS.find(k => k.name === name)!, S = SHAPE[name === 'taxi' ? 'sedan' : name === 'police' ? 'suv' : name]
  if (isBike(name)) farBike(b, name)
  else if (name === 'delivery') return farCar(2.05, 2.75, 1.33, 6.2, [-.385, -.275, .48, .497])
  else if (name in BODY) return farCar(S.W, S.H, S.belt, S.L, S.cab)
  else if (name === 'taxi') b.box(BOARD, -.27, .27, 1.46, 1.6, -.06, .08); else if (name === 'police') b.box(BEACON, -.56, .56, 1.76, 1.86, -.17, .08)
  else if (name === 'ambulance') farTruck(b, k.L, [-1, 2.35, 1.02], .5, [-1, k.L / 2, 2.86, 1.1], [k.front * -1, k.rear], PAINT, true)
  else if (name === 'truck') farTruck(b, k.L, [-2.35, 2.62, 1.16], 1, [-2.2, 4.25, 3.4, 1.225], [-3, 2.2], SECOND)
  else if (name === 'garbage') farTruck(b, k.L, [-2.7, 2.75, 1.2], .9, [-2.45, 4.55, 3.5, 1.25], [-3.3, 2.3], SECOND)
  else if (name === 'concrete') farTruck(b, k.L, [-2.65, 2.68, 1.18], 1.1, [-2.3, 3.4, 3.4, .85], [-3.2, 2.4], GLOSS, false, 0xd8dadb)
  else if (name === 'fire engine') farTruck(b, k.L, [-1.4, 2.95, 1.22], .55, [-1.3, 4.75, 2.85, 1.24], [-3.2, 2.4], PAINT, true)
  else if (name === 'tractor') farTruck(b, k.L, [-1.4, 1.7, 1.02], .7, [-1.4, 1.0, 3.3, 1.2], [-2.1, 1.9], PAINT), across(b, GLASS, -1, 1, 1.8, 2.55, -1.42, -1), [-1, 1].forEach(s => along(b, GLASS, s * 1.215, -1.1, -.2, 1.72, 2.5))
  else if (name === 'trailer') farTruck(b, k.L, [0, 0, 0], 1.12, [-6.8, 6.8, 4, 1.275], [3.6, 4.8], SECOND)
  else if (name === 'shuttle') farBus(b, k.L, 1.15, 2.9, [-2.4, 1.9], true, true, true, [])
  else farBus(b, k.L, 1.3, 3.05, name.endsWith('tail') ? [.1] : [-k.front, k.rear], !name.endsWith('tail'), !name.startsWith('long') || name.endsWith('tail'), true, name.endsWith('tail') ? [[-2.7, -.9], [.4, 2.7]] : [[1.1 - k.L / 2, 3.4 - k.L / 2], name.startsWith('long') ? [.6, 3.9] : [2.6, 5]], !name.includes('trolley') ? undefined : name === 'trolley' ? .4 : name.endsWith('tail') ? -2.2 : undefined)
  if (name.startsWith('long') && name.endsWith('tail')) { b.now.bone = 21; for (const s of [-1, 1]) b.quad([s * 1.2, .5, 0], [s * 1.2, .5, 1], [s * 1.2, 2.9, 1], [s * 1.2, 2.9, 0], TRIM); b.quad([-1.2, 2.9, 0], [-1.2, 2.9, 1], [1.2, 2.9, 1], [1.2, 2.9, 0], TRIM); b.now.bone = 0 }
  if (name === 'taxi' || name === 'police') { const g = farCar(S.W, S.H, S.belt, S.L, S.cab), e = b.done(); return join([g, e]) }
  return b.done()
}
const join = (gs: BufferGeometry[]) => { const g = new BufferGeometry(); for (const k of ['position', 'normal', 'color', 'aPart']) { const all = gs.map(e => [...e.attributes[k].array]).flat(); g.setAttribute(k, new BufferAttribute(new Float32Array(all), gs[0].attributes[k].itemSize)) } return g }
/** Where the windscreen's wipers are: the ends about which they swing, which way is up the glass, how long. Read off the finest model. */
interface Wipers { a: P; b: P; up: [y: number, z: number]; long: number }
function wipers(g: BufferGeometry, L: number): Wipers | undefined {
  const P = g.attributes.position.array, N = g.attributes.normal.array, K = g.attributes.aPart.array, bone: number[] = g.userData.bone ?? [], own = [BONE.wiper, BONE.wiper2].map(b => bone.indexOf(b)), glass: number[] = []
  for (let i = 0; i < K.length; i++) if ((K[i] === GLASS || K[i] === SALOON) && N[i * 3 + 2] < -.3 && P[i * 3 + 2] < 3.2 - L / 2) glass.push(i * 3)
  if (!glass.length) return
  const y0 = Math.min(...glass.map(i => P[i + 1])), y1 = Math.max(...glass.map(i => P[i + 1])), z = (y: number) => Math.min(...glass.filter(i => Math.abs(P[i + 1] - y) < .06).map(i => P[i + 2])), z0 = z(y0), w = Math.max(...glass.map(i => P[i])), l = Math.hypot(y1 - y0, z(y1) - z0), up: [number, number] = [(y1 - y0) / l, (z(y1) - z0) / l]
  const at = (i: number): P => [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]]; return own[0] >= 0 ? { a: at(own[0]), b: at(own[1]), up, long: .56 } : { a: [-w * .85, y0 + .05 * up[0], z0 + .05 * up[1] - .015], b: [w * .03, y0 + .05 * up[0], z0 + .05 * up[1] - .015], up, long: Math.min(w * .82, l * .8, .95) }
}
function withWipers(g: BufferGeometry, { a, b: c, up: [y, z], long }: Wipers): BufferGeometry {
  const b = builder(); b.now.more = 1; [a, c].forEach((p, i) => { b.now.bone = i ? BONE.wiper2 : BONE.wiper; const at = (x: number, u: number): P => [p[0] + x, p[1] + u * y, p[2] + u * z]; b.quad(at(long * .15, -.016), at(long, -.012), at(long, .012), at(long * .15, .016), TRIM); b.quad(at(0, -.03), at(long * .6, 0), at(long * .6, .012), at(0, 0), TRIM) })
  const e = b.done(), n = g.attributes.aPart.count, all = join([g, e]), fill = (k: 'bone' | 'more') => { const o: number[] = g.userData[k] ?? []; return [...Array.from({ length: n }, (_, i) => o[i] ?? 0), ...e.userData[k]] }; all.userData = { bone: fill('bone'), more: fill('more') }; return all
}
const near = (name: string, fine: number) => { if (name in BODY) return model(name, fine); const b = builder(); if (isBike(name)) bikes(b, name, fine); else if (isBus(name)) buses(b, name, fine); else if (isWork(name)) works(b, name, fine); return b.done() }
/** Where lamps are: x, y in front; x, y behind; 0 = none. */
const LAMPS: Record<string, [number, number, number, number]> = { delivery: [.68, .76, .75, .85], ambulance: [.69, .84, .9, .88], truck: [.83, .94, 1.0, .8], garbage: [.87, .9, 1.0, 1.08], concrete: [.85, .92, 1.0, .92], 'fire engine': [.89, .88, 1.0, .78], tractor: [.78, 1.07, 0, 0], trailer: [0, 0, 1.05, .98], shuttle: [.7, .84, .9, 1.3], bus: [.83, .74, 1.06, 1.3], motorcycle: [0, .84, 0, .79] }
const DRIVER: Record<string, [number, number, number]> = { hatchback: [-.36, 1.2, .1], sedan: [-.37, 1.15, .06], suv: [-.38, 1.4, .14], van: [-.44, 1.66, -.98], pickup: [-.42, 1.6, -.52], delivery: [-.46, 1.95, -1.42], truck: [-.56, 2.02, -3.2], garbage: [-.58, 2.08, -3.5], concrete: [-.57, 2.06, -3.42], 'fire engine': [-.6, 2.12, -3.75], tractor: [-.56, 2.2, -.62], ambulance: [-.46, 1.7, -1.42], shuttle: [-.48, 1.7, -1.92] }
/** Builds the models, a few a call: next() until it is done, then its value is the kit. */
export function* kit(): Generator<void, Kit> {
  const parts: Uint32Array[] = [], pieces = new Int32Array(KINDS.length * GRADES * 2), table = new Float32Array(KINDS.length * COLUMNS * 4); let total = 0
  for (let k = 0; k < KINDS.length; k++) {
    let wipe: Wipers | undefined
    for (let grade = 0; grade < GRADES; grade++) {
      const name = KINDS[k].name; let g = grade === 3 ? far(name) : near(name, 2 - grade); if (!grade && !isBike(name)) wipe = wipers(g, KINDS[k].L); if (wipe && grade < 2 && !g.userData.bone?.includes(BONE.wiper)) g = withWipers(g, wipe)
      const P = g.attributes.position.array, N = g.attributes.normal.array, C = g.attributes.color.array, K = g.attributes.aPart.array, bone: number[] = g.userData.bone ?? [], more: number[] = g.userData.more ?? [], n = P.length / 9
      const word = new Uint32Array(n * 3 * 4), srgb = (x: number) => Math.round(255 * (x <= .0031308 ? x * 12.92 : 1.055 * x ** (1 / 2.4) - .055))
      for (let i = 0; i < n * 3; i++) {
        const x = N[i * 3], y = N[i * 3 + 1], z = N[i * 3 + 2], l = Math.abs(x) + Math.abs(y) + Math.abs(z) || 1; let u = x / l, v = y / l; if (z < 0) [u, v] = [(1 - Math.abs(v)) * (u < 0 ? -1 : 1), (1 - Math.abs(u)) * (v < 0 ? -1 : 1)]
        word[i * 4] = (f16((P[i * 3] + 16) * 2048) | f16((P[i * 3 + 1] + 2) * 4096) << 16) >>> 0; word[i * 4 + 1] = (f16((P[i * 3 + 2] + 16) * 2048) | K[i] << 16 | (bone[i] ?? 0) << 24) >>> 0
        word[i * 4 + 2] = (f16((u * .5 + .5) * 65535) | f16((v * .5 + .5) * 65535) << 16) >>> 0; word[i * 4 + 3] = (srgb(C[i * 3]) | srgb(C[i * 3 + 1]) << 8 | srgb(C[i * 3 + 2]) << 16 | (more[i] ?? 0) << 24) >>> 0
      }
      const same = (a: number, b: number) => word[a * 4] === word[b * 4] && word[a * 4 + 1] === word[b * 4 + 1] && word[a * 4 + 3] === word[b * 4 + 3] && N[a * 3] * N[b * 3] + N[a * 3 + 1] * N[b * 3 + 1] + N[a * 3 + 2] * N[b * 3 + 2] > .9998, spot = (a: number, b: number) => word[a * 4] === word[b * 4] && (word[a * 4 + 1] & 0xffff) === (word[b * 4 + 1] & 0xffff)
      const out: number[] = []; for (let t = 0; t < n; t++) { const a = t * 3; if (spot(a, a + 1) || spot(a + 1, a + 2) || spot(a, a + 2)) continue; if (t + 1 < n && same(a, a + 3) && same(a + 2, a + 4) && !spot(a + 4, a + 5) && !spot(a + 3, a + 5)) { out.push(a, a + 1, a + 2, a + 5); t++ } else out.push(a, a + 1, a + 2, a + 2) }
      const many = Math.ceil(out.length / CORNERS), to = new Uint32Array(many * CORNERS * 4); out.forEach((v, i) => { to.set(word.subarray(v * 4, v * 4 + 4), i * 4) })
      pieces[(k * GRADES + grade) * 2] = total / CORNERS; pieces[(k * GRADES + grade) * 2 + 1] = many; parts.push(to); total += many * CORNERS; yield
    }
    joints(k, table); if (wipe) { table.set([...wipe.a, wipe.up[0]], (k * COLUMNS + 22) * 4); table.set([...wipe.b, wipe.up[1]], (k * COLUMNS + 23) * 4) }
  }
  const rows = Math.ceil((total + CORNERS) / WIDE), corners = new Uint32Array(WIDE * (rows + 1) * 4); let at = 0; for (const p of parts) { corners.set(p, at); at += p.length }
  corners.set(new Uint32Array(table.buffer), rows * WIDE * 4); const c = new DataTexture(corners, WIDE, rows + 1, RGBAIntegerFormat, UnsignedIntType); c.internalFormat = 'RGBA32UI'
  c.minFilter = c.magFilter = NearestFilter; c.generateMipmaps = false; c.needsUpdate = true; return { corners: c, joints: rows, pieces, blank: total / CORNERS }
}
/** One kind's row for place.ts: what each column holds is said there. */
function joints(k: number, t: Float32Array) {
  const { name, L, W, front, rear } = KINDS[k], set = (c: number, ...v: number[]) => t.set(v, (k * COLUMNS + c) * 4), two = TWO[name], hw = W / 2, d = BODY[name === 'taxi' ? 'sedan' : name === 'police' ? 'suv' : name], bus = SALOONS[name]
  const seat = DRIVER[name === 'taxi' ? 'sedan' : name === 'police' ? 'suv' : name] ?? (bus && !name.endsWith('tail') ? [-.62, 1.74, bus.z0 + .75] : undefined)
  set(25, W, L, KINDS[k].H, two ? .4 : .62); set(0, two ? 1 : 0, seat ? 1 : 0, bus ? 1 : 0, d || name === 'taxi' ? 1 : 0)
  if (two) {
    set(3, 0, two.r[1], two.axles[1], two.r[1]); set(8, 0, two.r[0], two.axles[0], two.r[0]); set(7, two.steer[2], two.steer[0], two.steer[1]); set(10, two.crank[2], two.crank[0], two.crank[1]); set(13, LIMBS[0], two.hip[0], two.hip[1], LIMBS[1])
  } else {
    const heavy: Record<string, [number, number[]]> = { truck: [.48, [2.2]], garbage: [.5, [1.65, 2.95]], concrete: [.5, [1.75, 3.05]], 'fire engine': [.52, [2.4]], tractor: [.5, [1.25, 2.55]], trailer: [.5, [3.55, 4.85]], shuttle: [.38, [1.9]], delivery: [.36, [1.9]], ambulance: [.38, [1.9]] }, [r, back] = heavy[name] ?? [d ? d.r : .49, [rear]]
    set(1, -(hw - .15), r, -front, r); set(2, hw - .15, r, -front, r); back.forEach((z, i) => set(3 + i, 0, r, z, r))
  }
  if (name === 'concrete') set(24, 2.12, .35, .2); if (name.startsWith('long') && name.endsWith('tail')) set(21, 5.3, -3.3); set(19, .56)
  const l = LAMPS[name] ?? LAMPS[bus ? 'bus' : ''] ?? (two ? [0, 1.0, 0, .66] : undefined), taper = d ? 1 - (d.taper ?? .2) : 1
  if (l) { set(26, name.endsWith('tail') ? 0 : l[0], name.endsWith('tail') ? 0 : l[1], two && name !== 'motorcycle' ? two.axles[0] : -L / 2 - .06); set(27, l[2], name.startsWith('long') && !name.endsWith('tail') ? 0 : l[3], L / 2 + .06) }
  else if (d) { const y = curve(d.top, -.5) - .06, e = curve(d.top, .5) + (d.bed ? -.13 : .02); set(26, hw * taper * .68, y, -L / 2 - .07); set(27, hw * taper * .74, e, L / 2 + .07) }
  const blue: Record<string, [number, number, number, number]> = { police: [.4, 1.84, -.05, 0], ambulance: [.5, 2.46, -1.35, 0], 'fire engine': [.65, 3.06, -4, 0] }; if (blue[name]) set(28, ...blue[name])
  const door = d ? d.doors.map(f => f * L) : name === 'delivery' ? [-.35 * L, -.18 * L, .1 * L] : [99, 99, 99]; set(29, ...door)
  if (seat) set(30, ...seat); if (bus) { set(31, bus.z0, bus.z1, bus.floor, bus.top); set(9, bus.hw) }
}
