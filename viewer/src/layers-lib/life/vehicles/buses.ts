import { across, along, AMBER, bigWheels, BONE, curve, GLASS, GLOSS, HEAD, HUB, OPEN, PAINT, PLATE, SALOON, SIGN, slab, TAIL, TRIM, type B, type P } from './build'
import { van, vanFront } from './works'
/** City buses: low floor, big windows, white or grey with a blue foot and a yellow line. Sizes, axles and joints as in kinds.ts. Where their insides are, for the windows (place.ts, paint.ts): SALOONS. */
const BLUE = 0x163c82, YELLOW = 0xe4b22a, FRAME = 0x141517, R = .49, ARCH = .09
export interface Saloon { /** the room inside: front, back, floor, ceiling, half its width */ z0: number; z1: number; floor: number; top: number; hw: number }
interface Shell { z0: number; z1: number; W: number; H: number; foot: number; belt: number; head: number; front?: boolean; rear?: boolean; axles: number[]; /** where each door starts */ doors: number[]; r: number; livery: boolean }
const DOOR = 1.26
/** The body: cross-sections along its length, rounded at the shoulders, with windows between black posts. */
function shell(b: B, s: Shell, fine: number) {
  const { z0, z1, W, H, foot, belt, head, axles, r } = s, hw = W / 2, a0 = z0 + (s.front ? .5 : .22), a1 = z1 - (s.rear ? .55 : .22), ra = r + ARCH
  const n = Math.max(1, Math.round((a1 - a0) / 1.45)), step = (a1 - a0) / n, windows: [number, number][] = Array.from({ length: n }, (_, i) => [a0 + i * step + .035, a0 + (i + 1) * step - .035])
  const profile: [number, number][] = [[foot, hw * .97], [.62, hw], [.93, hw], [1, hw], [belt, hw], [head, hw * .985], [head + .17, hw * .965], [H - .22, hw * .86], [H - .1, hw * .7], [H - .06, 0]], half = (y: number) => curve(profile, y)
  const rake = (y: number) => s.front ? Math.max(0, y - 1) * .07 : 0
  const zs = [z0, z0 + .16, z1 - .16, z1, ...windows.flat(), ...axles.flatMap(a => [[-1, -.6, 0, .6, 1], [-1, -.85, -.5, 0, .5, .85, 1], [-1, -.95, -.8, -.5, -.18, .18, .5, .8, .95, 1]][fine].map(u => a + u * ra))].filter(z => z >= z0 && z <= z1).sort((a, c) => a - c), list = zs.filter((z, i) => !i || z - zs[i - 1] > .02)
  const station = (z: number) => {
    let yb = foot; for (const a of axles) { const u = (z - a) / ra; if (Math.abs(u) <= 1.001) yb = Math.max(foot, r + ra * Math.sqrt(Math.max(0, 1 - u * u))) }
    const end = z === z0 || z === z1 ? .94 : 1; return [[foot, 0], ...profile].map(([y, x], j) => { const Y = j === 1 ? yb : j > 1 ? Math.max(y, yb + j * .004) : y; return [x * (j > 1 && j < 10 ? end : 1), Y, z + (z === z0 ? rake(Y) : z < z0 + .2 ? rake(Y) * .9 : 0)] as P })
  }
  const st = list.map(station), flip = (p: P): P => [-p[0], p[1], p[2]], ring = [[0, 1, 2, 3, 4, 5, 6, 8, 10], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]][fine], rises = (y: number) => s.livery ? y : -1
  for (let i = 0; i + 1 < st.length; i++) for (let k = 0; k + 1 < ring.length; k++) {
    const j = ring[k], z = (list[i] + list[i + 1]) / 2, A = st[i], C = st[i + 1], N = ring[k + 1], win = windows.some(([u, v]) => z > u && z < v)
    for (const side of [1, -1]) {
      const door = side > 0 && s.doors.some(d => z > d - .05 && z < d + DOOR + .05)
      const [K, hex] = j === 0 ? [TRIM, FRAME] : j < 3 && rises(1) > 0 ? [GLOSS, BLUE] : j === 3 && s.livery ? [GLOSS, YELLOW] : j === 5 && z > a0 - .03 && z < a1 + .03 ? win && !door ? [SALOON] : [TRIM, FRAME] : j === 6 && z > a0 - .03 && z < a1 + .03 ? [TRIM, FRAME] : [PAINT]
      const q = [A[j], A[N], C[N], C[j]]; if (side > 0) b.quad(q[0], q[1], q[2], q[3], K as number, hex); else b.quad(flip(q[0]), flip(q[3]), flip(q[2]), flip(q[1]), K as number, hex)
    }
  }
  /** A bulging face at one end, in rows; `paint` says what each field is, by how far out (0..1) and how high it lies. */
  const face = (z: number, out: number, rows: number[], paint: (u: number, y: number) => [number, number?], bulge: number) => {
    const us = [-1, -.93, -.6, -.2, .2, .6, .93, 1], at = (u: number, y: number): P => [u * half(y) * .94, y, z + (out < 0 ? rake(y) : 0) + out * bulge * (1 - u ** 4) * Math.min(1, (H - y) * 2)]
    for (let i = 0; i + 1 < rows.length; i++) for (let k = 0; k + 1 < us.length; k++) { const u = (us[k] + us[k + 1]) / 2, [K, hex] = paint(Math.abs(u), (rows[i] + rows[i + 1]) / 2), q = [at(us[k], rows[i]), at(us[k + 1], rows[i]), at(us[k + 1], rows[i + 1]), at(us[k], rows[i + 1])]; if (out > 0) b.quad(q[0], q[1], q[2], q[3], K, hex); else b.quad(q[1], q[0], q[3], q[2], K, hex) }
    return at
  }
  if (s.front) {
    const top = H - .06, at = face(z0, -1, [foot, .5, .93, 1.06, 1.7, head + .02, head + .1, head + .46, top], (u, y) => y < .5 ? [TRIM, 0x222428] : y < .93 ? s.livery ? [GLOSS, BLUE] : [PAINT] : y < 1.06 ? [PAINT] : y < head + .02 ? u < .93 ? [SALOON] : [TRIM, FRAME] : y < head + .46 ? u < .93 ? [TRIM, FRAME] : [PAINT] : [PAINT], .13)
    const Z = (u: number, y: number) => at(u, y)[2] - .015, panel = (k: number, x0: number, x1: number, y0: number, y1: number, hex?: number, which = 0) => { const h = half(y0) * .94; b.label([x1, y0, Z(x1 / h, y0)], [x0, y0, Z(x0 / h, y0)], [x0, y1, Z(x0 / h, y1)], [x1, y1, Z(x1 / h, y1)], k, which, hex) }
    b.quad([.82, head + .12, Z(0, head + .12) - .01], [-.82, head + .12, Z(0, head + .12) - .01], [-.82, head + .42, Z(0, head + .42) - .01], [.82, head + .42, Z(0, head + .42) - .01], TRIM, 0x08090a); b.label([.78, head + .16, Z(0, head + .16) - .02], [-.78, head + .16, Z(0, head + .16) - .02], [-.78, head + .36, Z(0, head + .36) - .02], [.78, head + .36, Z(0, head + .36) - .02], SIGN, 0)
    for (const e of [-1, 1]) {
      panel(HEAD, Math.min(e * .68, e * .98), Math.max(e * .68, e * .98), .66, .82); panel(AMBER, Math.min(e * 1.0, e * 1.1), Math.max(e * 1.0, e * 1.1), .66, .82)
      if (fine) { const x = e * (hw + .16); b.tube([e * hw * .9, head + .1, z0 + .2], [x, head - .1, z0 - .12], .02, .02, 4, TRIM, FRAME); b.box(TRIM, x - .1, x + .1, head - .55, head - .12, z0 - .18, z0 - .1); b.now.bone = e < 0 ? BONE.wiper : BONE.wiper2; b.tube([e * .1, 1.08, Z(.1, 1.08) - .02], [e * .62, 1.55, Z(.6, 1.55) - .02], .012, .008, 3, TRIM, FRAME); b.now.bone = 0 }
    }
    if (fine && s.livery) for (const y of [.6, .95]) { b.tube([-.8, y, z0 - .3], [.8, y, z0 - .3], .018, .018, 5, HUB, 0x9da3a7); if (y > .8) for (const x of [-.8, -.27, .27, .8]) b.tube([x, .6, z0 - .3], [x, y, z0 - .3], .015, .015, 4, HUB, 0x9da3a7) } // the bicycle rack, folded up
  }
  if (s.rear) {
    const top = H - .06, at = face(z1, 1, [foot, .55, .93, 1.0, 1.75, 2.35, head + .1, head + .42, top], (u, y) => y < .55 ? [TRIM, 0x222428] : y < .93 ? s.livery ? [GLOSS, BLUE] : [PAINT] : y < 1 && s.livery ? [GLOSS, YELLOW] : y > 1 && y < 1.75 && u < .7 ? [TRIM, 0x2b2e31] : y > 1.75 && y < 2.35 && u < .8 ? [GLASS] : [PAINT], .05), Z = at(0, 1.5)[2] + .012
    for (const e of [-1, 1]) { across(b, TAIL, e * (hw - .24) - .07, e * (hw - .24) + .07, 1.12, 1.5, Z, 1); across(b, AMBER, e * (hw - .24) - .07, e * (hw - .24) + .07, 1.54, 1.68, Z, 1); across(b, HEAD, e * (hw - .24) - .07, e * (hw - .24) + .07, .98, 1.08, Z, 1, 0, 0x85898c) }
    if (fine) for (let i = 0; i < 6; i++) across(b, HUB, -.72, .72, 1.08 + i * .1, 1.1 + i * .1, Z, 1, 0, 0x4a4e52); across(b, PLATE, -.16, .16, .7, .82, Z, 1); across(b, TRIM, -.4, .4, head + .1, head + .38, Z, 1, 0, 0x08090a); across(b, SIGN, -.27, .27, head + .14, head + .34, Z + .008, 1, 1) // its own number alone
  }
  // doors: the opening shows the inside; before it two leaves that slide apart
  for (const d of s.doors) {
    const x = hw + .004; along(b, OPEN, x, d, d + DOOR, foot + .06, head); for (const [u, bone] of [[0, BONE.fore], [DOOR / 2, BONE.aft]] as const) {
      b.now.bone = bone; const w = DOOR / 2, X = x + .024, y0 = foot + .05, y1 = head + .01, f = .055; along(b, SALOON, X, d + u + f, d + u + w - f, y0 + .12, y1 - f)
      for (const [a, c, p, q] of [[0, f, y0, y1], [w - f, w, y0, y1], [f, w - f, y0, y0 + .12], [f, w - f, y1 - f, y1]]) along(b, TRIM, X, d + u + a, d + u + c, p, q, 0, FRAME); if (fine > 1) for (const e of [0, w]) b.quad([X, y0, d + u + e], [X, y1, d + u + e], [X - .04, y1, d + u + e], [X - .04, y0, d + u + e], TRIM, FRAME)
    }
    b.now.bone = 0
  }
}
const side = (b: B, W: number, z: number, y: number) => { along(b, TRIM, W / 2 + .012, z, z + 1.32, y, y + .24, 0, 0x08090a); along(b, SIGN, W / 2 + .018, z + .03, z + 1.29, y + .04, y + .2, 0) }
/** What stands on the roof: air conditioning, tanks. */
const pack = (b: B, z0: number, z1: number, H: number, up: number, hw = .92) => slab(b, [[z0, H - .1], [z0 + .12, H + up], [z1 - .12, H + up], [z1, H - .1]], hw, .07, PAINT)
/** Two poles from the roof to the wires 5.5 m up, leaning back. */
function poles(b: B, z: number, H: number, fine: number) {
  slab(b, [[z - .7, H], [z + .5, H], [z + .4, H + .16], [z - .6, H + .16]], .6, .03, TRIM, 0x34373a)
  for (const s of [-1, 1]) { const foot: P = [s * .22, H + .2, z], tip: P = [s * .3, 5.46, z + 5.75]; b.tube(foot, tip, .038, .022, fine > 1 ? 6 : 4, TRIM, 0x2a2c2f); b.box(TRIM, s * .22 - .07, s * .22 + .07, H + .1, H + .3, z - .3, z + .12); b.box(HUB, tip[0] - .02, tip[0] + .02, tip[1] - .02, tip[1] + .05, tip[2] - .07, tip[2] + .07, 0x8d7440); if (fine) b.tube([s * .1, H + .02, 5.6 + z - .5], [tip[0], tip[1] - .05, tip[2] - .1], .006, .006, 3, TRIM, FRAME) }
}
/** Folds of the bellows: x, y round the section, z = 0 at the front section's end to 1 at the back one's; the bone stretches them between the two. */
function bellows(b: B, fine: number) {
  const n = [4, 9, 15][fine], hw = 1.24, line: [number, number][] = [[hw * .9, .42], [hw, .6], [hw, 2.6], [hw * .88, 2.86], [hw * .6, 2.94], [-hw * .6, 2.94], [-hw * .88, 2.86], [-hw, 2.6], [-hw, .6], [-hw * .9, .42]]; b.now.bone = BONE.bellows
  for (let i = 0; i < n; i++) for (let j = 0; j + 1 < line.length; j++) { const k = (e: number) => fine ? e % 2 ? 1 : .945 : 1, at = (p: [number, number], e: number): P => [p[0] * k(e), (p[1] - 1.6) * k(e) + 1.6, e / n]; b.quad(at(line[j], i), at(line[j + 1], i), at(line[j + 1], i + 1), at(line[j], i + 1), TRIM, i % 2 ? 0x2c2e31 : 0x1a1b1d) }
  b.now.bone = 0
}
const H = 3.02, SHELL = { W: 2.6, H, foot: .32, belt: 1.12, head: 2.42, r: R, livery: true }
export const SALOONS: Record<string, Saloon> = {
  ...Object.fromEntries(['bus', 'trolley'].map(k => [k, { z0: -6.05, z1: 5.7, floor: .38, top: 2.62, hw: 1.24 }])), ...Object.fromEntries(['long bus', 'long trolley'].map(k => [k, { z0: -5.25, z1: 5.3, floor: .38, top: 2.62, hw: 1.24 }])), ...Object.fromEntries(['long bus tail', 'long trolley tail'].map(k => [k, { z0: -3.3, z1: 2.9, floor: .38, top: 2.62, hw: 1.24 }])),
  shuttle: { z0: -1.5, z1: 3.7, floor: .62, top: 2.6, hw: 1.08 },
}
export function buses(b: B, name: string, fine: number) {
  const wires = name.includes('trolley')
  if (name === 'shuttle') {
    const L = 7.6, h = L / 2, d = van(L, 2.1, [-2.4, 1.9]); vanFront(b, d, -1.5, fine)
    shell(b, { z0: -1.62, z1: h, W: 2.3, H: 2.86, foot: .42, belt: 1.32, head: 2.3, axles: [1.9], doors: [-1.4], r: .38, livery: true }, fine)
    slab(b, [[-1.6, 2.2], [-1.6, 2.8], [-2.0, 2.78], [-2.55, 2.42], [-2.5, 2.3]], 1.06, .08, PAINT); b.quad([.72, 2.36, -2.62], [-.72, 2.36, -2.62], [-.72, 2.6, -2.5], [.72, 2.6, -2.5], TRIM, 0x08090a); b.label([.66, 2.4, -2.62], [-.66, 2.4, -2.62], [-.66, 2.56, -2.54], [.66, 2.56, -2.54], SIGN, 0)
    side(b, 2.3, .3, 2.02); across(b, SIGN, -.27, .27, 2.46, 2.62, h + .08, 1, 1); pack(b, .6, 2.4, 2.8, .16, .75); bigWheels(b, [-2.4], [1.9], 1.12, .38, fine, undefined, .24); return
  }
  if (name.endsWith('tail')) {
    shell(b, { ...SHELL, z0: -3.3, z1: 3.3, rear: true, axles: [.1], doors: [1.05] }, fine); bellows(b, fine); pack(b, -2.7, -.9, H, .15); if (wires) poles(b, -2.2, H + .16, fine); pack(b, .4, 2.7, H, .13); bigWheels(b, [], [.1], 1.3, R, fine)
  } else {
    const long = name.startsWith('long'), h = long ? 5.3 : 6.1, axles = long ? [-2.6, 2.6] : [-3.7, 2.7]
    shell(b, { ...SHELL, z0: -h + .12, z1: long ? h : h - .06, front: true, rear: !long, axles, doors: long ? [-h + .36, -.75] : [-h + .36, .35] }, fine)
    pack(b, -h + 1.1, -h + 3.4, H, .13); pack(b, long ? .6 : 2.6, long ? 3.9 : 5.0, H, .15); if (wires && !long) poles(b, .4, H + .06, fine)
    side(b, 2.6, -h + 2.55, 2.14); bigWheels(b, [axles[0]], [axles[1]], 1.3, R, fine)
  }
}
export const isBus = (name: string) => name in SALOONS
