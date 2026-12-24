import { AMBER, BAG, BONE, CLOTH, HAIR, HEAD, HELMET, HUB, LEGS, PAINT, SKIN, slab, TAIL, TOP, TRIM, WEAR, type B, type P } from './build'
/** Everything on two wheels, with who rides it. The legs of cyclists are bent by place.ts, which knows where the pedals are; TWO gives it the joints. */
const METAL = 0x9da1a5, RUBBER = 0x151617, SHOE = 0x26272a
export interface Two { /** wheel radii, front and rear */ r: [number, number]; /** z of the axles */ axles: [number, number]; /** a point of the steering axis [y, z] and how far it leans back */ steer: [number, number, number]; /** bottom bracket [y, z] and length of the cranks */ crank: [number, number, number]; hip: [number, number]; pedals: boolean }
const THIGH = .445, SHIN = .435
const two = (r: number, axle: number, more: Partial<Two> = {}): Two => ({ r: [r, r], axles: [-axle, axle], steer: [.9, -axle + .15, .3], crank: [.28, .08, .17], hip: [.98, .25], pedals: true, ...more })
export const TWO: Record<string, Two> = {
  'city bike': two(.345, .52), 'road bike': two(.335, .5, { hip: [1.0, .23], crank: [.275, .06, .17] }), 'e-bike': two(.35, .55), 'share bike': two(.33, .52, { hip: [.97, .26] }),
  'cargo bike': two(.33, .7, { r: [.25, .33], axles: [-.9, .7], crank: [.28, .3, .17], hip: [.98, .46], steer: [.7, -.82, .3] }),
  scooter: two(.105, .45, { steer: [.8, -.4, .18], pedals: false }), motorcycle: two(.31, .7, { steer: [.8, -.5, .42], pedals: false }),
}
export const LIMBS = [THIGH, SHIN]
/** A spoked wheel: tyre, rim, a few spokes that catch the light. */
function hoop(b: B, r: number, z: number, fine: number, wide = .019) {
  const n = [10, 18, 30][fine], at = (i: number, rr: number, x: number): P => { const a = i / n * 2 * Math.PI; return [x, r + Math.sin(a) * rr, z + Math.cos(a) * rr] }
  for (let i = 0; i < n; i++) for (const [r0, x0, r1, x1, k, hex] of [[r, 0, r - wide, wide, TRIM, RUBBER], [r, 0, r - wide, -wide, TRIM, RUBBER], [r - wide, wide, r - wide * 2.3, wide * .5, HUB, METAL], [r - wide, -wide, r - wide * 2.3, -wide * .5, HUB, METAL]] as const) { if (fine < 1 && k === HUB) continue; b.quad(at(i, r0, x0), at(i + 1, r0, x0), at(i + 1, r1, x1), at(i, r1, x1), k, hex) }
  const s = [4, 10, 18][fine]; for (let i = 0; i < s; i++) { const a = i / s * Math.PI * 2 + .2, w = .0035 + (fine < 2 ? .003 : 0), c = Math.cos(a), t = Math.sin(a), R = r - wide * 2; b.quad([.018, r - c * w, z + t * w], [.004, r + t * R - c * w, z + c * R + t * w], [.004, r + t * R + c * w, z + c * R - t * w], [.018, r + c * w, z - t * w], HUB, 0x7d8184) }
  b.tube([-.03, r, z], [.03, r, z], .022, .022, fine ? 7 : 4, HUB, METAL)
}
/** Head, neck, hair, helmet. `tip` = how far the head leans forward. */
function head(b: B, y: number, z: number, fine: number, helmet: number, tip = 0) {
  const s = [6, 9, 14][fine], r = [3, 5, 8][fine]; b.tube([0, y - .2, z + .05], [0, y - .06, z + .01], .055, .05, s, SKIN); b.ball([0, y, z], [.076, .112, .096], s, r, SKIN, undefined, -1, 1, tip)
  if (fine > 1) { b.ball([0, y - .012, z - .098], [.014, .022, .02], 5, 3, SKIN); for (const e of [-1, 1]) { b.ball([e * .076, y - .005, z + .012], [.013, .03, .02], 5, 3, SKIN); b.ball([e * .03, y + .018, z - .083], [.012, .008, .01], 5, 3, CLOTH, 0x1c1a19) } }
  const wear = b.now.more; if (helmet !== 2) { b.now.more = helmet ? WEAR.bare : WEAR.always; b.ball([0, y + .016, z + .018], [.086, .117, .1], s, r, HAIR, undefined, -.15, 1, -.25) }
  b.now.more = WEAR.long; b.ball([0, y - .07, z + .07], [.066, .13, .05], s, r, HAIR)
  if (helmet) { b.now.more = helmet === 2 ? WEAR.always : WEAR.helmet; if (helmet === 2) { b.ball([0, y + .02, z], [.122, .148, .15], s, r, HELMET, undefined, -.95); b.ball([0, y + .02, z - .035], [.1, .06, .125], s, r, TRIM, 0x0d0e10) } else { b.ball([0, y + .035, z + .008], [.1, .115, .138], s, r, HELMET, undefined, -.08, 1, .12); if (fine) for (const e of [-1, 1]) { b.quad([e * .088, y + .04, z - .04], [e * .092, y + .04, z + .02], [e * .02, y - .118, z - .03], [e * .014, y - .118, z - .045], TRIM); if (fine > 1) for (const x of [.03, .068]) b.tube([e * x, y + .137 - x * .25, z - .07], [e * x * .9, y + .12 - x * .25, z + .09], .009, .009, 4, TRIM) } } }
  b.now.more = wear
}
/** Trunk and arms: hips and shoulders at [y, z], hands at [x, y, z]; `out` = how far the elbows stand out. */
function trunk(b: B, hip: [number, number], neck: [number, number], hand: P, fine: number, out = .1, wide = 1) {
  const s = [6, 9, 14][fine], n = [2, 4, 7][fine], at = (f: number): P => [0, hip[0] - .09 + (neck[0] - hip[0] + .13) * f, hip[1] + .02 + (neck[1] - hip[1]) * f + Math.sin(f * Math.PI) * .045], girth = [[0, .15, .11], [.18, .165, .125], [.42, .15, .115], [.7, .178, .125], [.88, .185, .105], [1, .07, .06]]
  const size = (f: number) => { let i = 1; while (i < girth.length - 1 && girth[i][0] < f) i++; const a = girth[i - 1], c = girth[i], k = (f - a[0]) / (c[0] - a[0]); return [a[1] + (c[1] - a[1]) * k, a[2] + (c[2] - a[2]) * k] }
  const dy = neck[0] - hip[0], dz = neck[1] - hip[1], l = Math.hypot(dy, dz), uy = dy / l, uz = dz / l, ring = (f: number, i: number) => { const a = i / s * 2 * Math.PI, [w, d] = size(f), c = at(f), x = Math.cos(a), t = Math.sin(a); return [[c[0] + x * w * wide, c[1] - t * d * uz, c[2] + t * d * uy], [x, -t * uz, t * uy]] as P[] }
  const fs = Array.from({ length: n + 1 }, (_, i) => i / n); if (fine) fs.splice(-1, 0, .94)
  for (let j = 0; j + 1 < fs.length; j++) for (let i = 0; i < s; i++) { const q = [ring(fs[j], i), ring(fs[j + 1], i), ring(fs[j + 1], i + 1), ring(fs[j], i + 1)]; b.smooth(q.map(e => e[0]), q.map(e => e[1]), fs[j] < .12 ? LEGS : TOP) }
  b.ball([0, hip[0] - .06, hip[1] + .02], [.155, .1, .13], s, fine ? 5 : 3, LEGS)
  for (const e of [-1, 1]) {
    const sh: P = [e * .175 * wide, neck[0] - .035, neck[1] + .02], h: P = [e * hand[0], hand[1], hand[2]], el: P = [e * (Math.max(.175, hand[0]) + out), (sh[1] + h[1]) / 2 - .07, (sh[2] + h[2]) / 2 + .05]; b.ball(sh, [.066, .07, .068], fine ? 8 : 5, fine ? 5 : 3, TOP)
    b.tube(sh, el, .054, .043, s, TOP); b.ball(el, [.043, .043, .043], fine ? 7 : 4, 3, TOP); b.tube(el, [h[0], h[1] + .015, h[2] + .03], .04, .027, s, TOP); b.ball(h, [.034, .032, .046], fine ? 8 : 4, 3, SKIN)
  }
}
/** Legs that pedal: thigh and shin hang from their joints along -y, the foot from its ankle. */
function pedalling(b: B, t: Two, fine: number) {
  const s = [5, 8, 13][fine]
  for (const [i, e] of [[0, -1], [1, 1]]) {
    b.now.bone = BONE.thigh + i; b.tube([e * .085, .03, 0], [e * .095, -THIGH, 0], .083, .054, s, LEGS); b.ball([e * .095, -THIGH, 0], [.054, .056, .056], s, 3, LEGS)
    b.now.bone = BONE.shin + i; b.tube([e * .095, 0, 0], [e * .105, -SHIN * .45, .012], .052, .05, s, LEGS); b.tube([e * .105, -SHIN * .45, .012], [e * .11, -SHIN + .02, 0], .05, .034, s, LEGS)
    b.now.bone = BONE.foot + i; b.ball([e * .115, -.045, -.055], [.043, .046, .135], s, fine ? 4 : 3, CLOTH, SHOE); b.tube([e * .11, .03, 0], [e * .112, -.03, .01], .034, .04, s, SKIN)
    b.now.bone = BONE.pedal + i; b.box(TRIM, e * .115 - .045, e * .115 + .045, -.012, .012, -.045, .045)
  }
  b.now.bone = BONE.crank; const [y, z, r] = t.crank; b.tube([.055, y, z], [.062, y, z], .095, .095, [6, 10, 20][fine], HUB, 0x55595d, true); for (const [e, d] of [[-1, -1], [1, 1]]) b.tube([e * .07, y, z], [e * .075, y + d * r, z], .013, .01, fine ? 6 : 4, HUB, METAL)
  b.now.bone = 0
}
/** Straight legs of someone who stands or sits still: hip, knee, ankle for each side. */
function legs(b: B, side: (e: number) => [P, P, P], fine: number, boot = SHOE) {
  const s = [5, 8, 13][fine]; for (const e of [-1, 1]) { const [h, k, a] = side(e); b.tube(h, k, .084, .056, s, LEGS); b.ball(k, [.056, .057, .057], s, 3, LEGS); b.tube(k, a, .054, .037, s, LEGS); b.ball([a[0], a[1] - .035, a[2] - .055], [.045, .05, .14], s, fine ? 4 : 3, CLOTH, boot) }
}
const lamps = (b: B, y: number, z: number, back: number, up: number) => { b.box(HEAD, -.025, .025, y - .025, y + .025, z - .045, z, 0xd9dee0); b.box(TAIL, -.022, .022, up - .025, up + .025, back, back + .025) }
/** What someone carries. */
function luggage(b: B, y: number, z: number, neck: [number, number], fine: number) {
  b.now.more = WEAR.bag; for (const e of [-1, 1]) slab2(b, e * .15, .055, [[z - .15, y - .36], [z + .15, y - .36], [z + .17, y], [z - .17, y]]); if (fine) { b.tube([-.06, y + .02, z - .2], [-.06, y + .02, z + .2], .006, .006, 3, TRIM); b.tube([.06, y + .02, z - .2], [.06, y + .02, z + .2], .006, .006, 3, TRIM) }
  b.now.more = WEAR.pack; b.ball([0, neck[0] - .2, neck[1] + .21], [.14, .21, .09], fine ? 9 : 5, fine ? 6 : 3, BAG, undefined, -1, 1, .35); b.now.more = 0
}
const slab2 = (b: B, x: number, hw: number, line: [number, number][]) => { const at = b.now.dx; b.now.dx = x; slab(b, line, hw, .015, BAG); b.now.dx = at }
const MAKE: Record<string, (b: B, t: Two, fine: number) => void> = {
  bicycle(b, t, fine) { // t.axles, the crank and the hip give its shape
    const s = fine > 1 ? 9 : fine ? 6 : 4, [f, r] = t.axles, bb: P = [0, t.crank[0], t.crank[1]], saddle: P = [0, t.hip[0] - .1, t.hip[1] + .03]
    const kind = b.now.name, road = kind === 'road bike', share = kind === 'share bike', cargo = kind === 'cargo bike', e = kind === 'e-bike', fat = share || e ? 1.5 : 1, R = .016 * fat
    const top: P = [0, road ? .86 : .92, (cargo ? -.12 : f + .15)], low: P = [0, top[1] - .17, top[2] - .045], seat: P = [0, .62, bb[2] + .13]
    b.now.bone = BONE.forkWheel; hoop(b, t.r[0], f, fine, road ? .014 : .021); b.now.bone = BONE.rear; hoop(b, t.r[1], r, fine, road ? .014 : .021); b.now.bone = 0
    const bar = (a: P, c: P, q = R, k = PAINT, hex?: number) => b.tube(a, c, q, q, s, k, hex)
    if (share || cargo) bar(low, [0, bb[1] + .04, bb[2] - .05], R * 1.7); else { bar(low, bb, R * 1.25); bar([0, top[1] - .03, top[2]], [0, road ? .82 : .74, seat[2] + (road ? .04 : .02)]) }
    bar(bb, seat, R * 1.1); bar(seat, saddle, .013, HUB, METAL); for (const x of [-.05, .05]) { bar([x, t.r[1], r], [x * .7, bb[1], bb[2] + .04], .009); if (fine) bar([x, t.r[1], r], [x * .4, .72, seat[2] + .02], .008) }
    b.ball(saddle, [.075, .035, .14], s + 2, fine ? 5 : 3, TRIM, RUBBER)
    if (cargo) { // a low box between the handlebars and the small front wheel
      bar(low, [0, .34, -.3], R * 1.6); bar([0, .34, -.3], [0, .3, -.62], R * 1.6); bar([0, .3, -.62], [0, .78, f + .13], R * 1.4); slab(b, [[-.86, .72], [-.74, .34], [-.24, .34], [-.2, .72]], .29, .012, HUB, 0x8a6b45); b.box(BAG, -.26, .26, .6, .8, -.76, -.28)
      b.tube([0, .78, f + .13], [0, .52, f + .06], .018, .018, s, TRIM)
    }
    if (e || share) { b.box(TRIM, -.045, .045, .4, .66, bb[2] - (share ? .02 : .3), bb[2] + (share ? .1 : -.12)); }
    if (!road) { b.now.bone = BONE.rear; b.now.bone = 0; const n = fine ? 7 : 3; for (let i = 0; i < n; i++) for (const [z, q, a0, bone] of [[r, t.r[1], .2, 0], [f, t.r[0], .5, BONE.fork]] as const) { b.now.bone = bone; const a = (k: number) => a0 + (Math.PI - .9) * k / n, p = (k: number, x: number): P => [x, q + Math.sin(a(k)) * (q + .025), z + Math.cos(a(k)) * (q + .025)]; b.quad(p(i, -.028), p(i, .028), p(i + 1, .028), p(i + 1, -.028), share ? PAINT : TRIM, share ? undefined : RUBBER) } b.now.bone = 0 }
    // fork, stem and handlebars turn together
    b.now.bone = BONE.fork; const axle: P = [0, t.r[0], f], head: P = cargo ? [0, .78, f + .13] : low
    for (const x of [-.045, .045]) { bar([x, axle[1], axle[2]], [x * .9, head[1] - .05, head[2] - .01], .011, PAINT) } if (!cargo) { bar(low, [0, top[1] + .1, top[2] + .03], .017, HUB, METAL) } else { b.now.bone = 0; bar([0, .92, top[2]], [0, 1.06, top[2] + .03], .017, HUB, METAL) }
    const hy = road ? .97 : 1.07, hz = top[2] + (road ? -.1 : .06), hand: P = road ? [.2, 1.0, top[2] - .16] : [.27, hy + .02, hz + .05]
    b.tube([-.2, hy, hz - .04], [.2, hy, hz - .04], .012, .012, s, TRIM); for (const x of [-1, 1]) { if (road) { b.tube([x * .2, hy, hz - .04], [x * .2, hy + .02, hz - .13], .015, .015, s, TRIM); if (fine) { b.tube([x * .2, hy + .02, hz - .13], [x * .2, hy - .09, hz - .12], .012, .012, s, TRIM); b.tube([x * .2, hy - .09, hz - .12], [x * .2, hy - .11, hz - .02], .012, .012, s, TRIM) } } else b.tube([x * .2, hy, hz - .04], [x * .3, hy + .01, hz + .05], .015, .015, s, TRIM) }
    if (share) { slab(b, [[hz - .34, hy - .1], [hz - .1, hy - .1], [hz - .1, hy - .34], [hz - .3, hy - .34]], .17, .01, TRIM, 0x2c3033) }
    lamps(b, hy - (share ? .22 : .06), hz - (share ? .35 : .1), r + t.r[1] * .7 - .02, .66); b.now.bone = 0; if (cargo || !road) b.box(TRIM, -.03, .03, .55, .6, r + .02, r + .1)
    const neck: [number, number] = road ? [1.36, -.16] : [1.47, t.hip[1] - .17], at = b.now.bone
    trunk(b, t.hip, neck, hand, fine, road ? .02 : .07); head2(b, neck, road ? .16 : .19, road ? -.13 : -.05, fine); luggage(b, .72, r + .02, neck, fine); b.now.bone = at; pedalling(b, t, fine)
  },
  scooter(b, _t, fine) {
    const s = fine > 1 ? 9 : fine ? 6 : 4; for (const [z, k] of [[-.45, BONE.forkWheel], [.45, BONE.rear]]) { b.now.bone = k; b.tube([-.025, .105, z], [.025, .105, z], .105, .105, [8, 14, 22][fine], TRIM, RUBBER, true); b.tube([-.028, .105, z], [.028, .105, z], .055, .055, s, HUB, 0x6f7377, true) } b.now.bone = 0
    b.box(PAINT, -.08, .08, .11, .16, -.33, .33); if (fine) b.box(TRIM, -.075, .075, .16, .165, -.3, .3); b.box(PAINT, -.05, .05, .15, .24, .32, .5)
    b.now.bone = BONE.fork; b.tube([0, .14, -.44], [0, 1.08, -.33], .024, .02, s, PAINT); b.tube([-.24, 1.1, -.33], [.24, 1.1, -.33], .015, .015, s, TRIM); for (const x of [-.045, .045]) b.tube([x, .105, -.45], [x, .26, -.42], .012, .012, 4, TRIM); lamps(b, 1.0, -.35, .5, .2); b.now.bone = 0
    legs(b, e => [[e * .085, .99, .02], [e * .1, .58, e < 0 ? -.06 : .06], [e * .06, .25, e < 0 ? -.12 : .16]], fine); trunk(b, [1.05, .03], [1.56, -.02], [.21, 1.12, -.31], fine, .05); head2(b, [1.56, -.02], .2, -.02, fine); luggage(b, -9, 0, [1.56, -.02], fine)
  },
  motorcycle(b, t, fine) {
    const s = fine > 1 ? 10 : fine ? 7 : 5, W = [8, 14, 22][fine]
    for (const [z, k] of [[-.7, BONE.forkWheel], [.7, BONE.rear]]) { b.now.bone = k; b.tube([-.06, .31, z], [.06, .31, z], .31, .31, W, TRIM, RUBBER, true); for (const x of [-.063, .063]) { b.tube([x, .31, z], [x * 1.05, .31, z], .2, .2, W, HUB, 0x5c6063, true); if (fine) for (let i = 0; i < 6; i++) { const a = i / 6 * 6.283; b.tube([x * 1.1, .31, z], [x * 1.1, .31 + Math.sin(a) * .19, z + Math.cos(a) * .19], .02, .014, 4, HUB, 0xb5b9bc) } } }
    b.now.bone = BONE.fork; for (const x of [-.1, .1]) b.tube([x, .31, -.7], [x * .9, .92, -.44], .025, .028, s, HUB, METAL); b.ball([0, .84, -.58], [.1, .1, .09], s, 4, TRIM, 0x202225); b.box(HEAD, -.07, .07, .78, .9, -.68, -.65); b.tube([-.36, .99, -.36], [.36, .99, -.36], .016, .016, s, TRIM); for (const x of [-1, 1]) { b.box(AMBER, x * .19 - .03, x * .19 + .03, .8, .85, -.6, -.55); if (fine) { b.tube([x * .28, 1.0, -.38], [x * .32, 1.13, -.4], .007, .007, 4, TRIM); b.ball([x * .33, 1.15, -.4], [.06, .035, .02], 7, 4, TRIM, 0x1b1d1f) } }
    b.now.bone = 0; b.ball([0, .82, -.12], [.155, .14, .29], s + 2, fine ? 7 : 4, PAINT); b.ball([0, .78, .38], [.14, .07, .36], s + 2, fine ? 5 : 3, TRIM, RUBBER); b.ball([0, .78, .74], [.09, .07, .18], s, 4, PAINT); slab(b, [[-.3, .3], [.22, .3], [.26, .62], [-.26, .66]], .16, .04, HUB, 0x54585b); for (const x of [-.13, .13]) b.tube([x * .6, .31, .7], [x * .8, .45, .05], .028, .032, s, TRIM); b.tube([.17, .3, .05], [.19, .36, .82], .045, .055, s, HUB, 0xb7bbbd, true)
    b.box(TAIL, -.075, .075, .76, .82, .9, .93); across2(b); for (const x of [-1, 1]) b.box(AMBER, x * .16 - .03, x * .16 + .03, .72, .76, .84, .88)
    legs(b, e => [[e * .1, .87, .2], [e * .21, .78, -.2], [e * .19, .38, .1]], fine, 0x17181a); trunk(b, [.9, .24], [1.38, .02], [.33, 1.0, -.34], fine, .08, 1.12); head(b, 1.53, -.06, fine, 2); void t
  },
}
const across2 = (b: B) => b.quad([-.09, .56, .93], [.09, .56, .93], [.09, .7, .91], [-.09, .7, .91], 5)
const head2 = (b: B, neck: [number, number], up: number, dz: number, fine: number) => head(b, neck[0] + up, neck[1] + dz, fine, 1, .1)
export function bikes(b: B, name: string, fine: number) { b.now.name = name; MAKE[name in MAKE ? name : 'bicycle'](b, TWO[name], fine); b.now.name = '' }
/** From afar: someone on two wheels, in a few flat pieces. */
export function farBike(b: B, name: string) {
  const t = TWO[name], still = !t.pedals, up = name === 'scooter' ? .13 : name === 'motorcycle' ? -.12 : 0
  for (const [z, r] of [[t.axles[0], t.r[0]], [t.axles[1], t.r[1]]]) { const at = (i: number): P => [0, r + Math.sin(i * Math.PI / 4) * r, z + Math.cos(i * Math.PI / 4) * r]; for (const q of [[0, 1, 2, 3], [0, 3, 4, 7], [4, 5, 6, 7]]) b.quad(at(q[0]), at(q[1]), at(q[2]), at(q[3]), TRIM, 0x2a2c2e) }
  if (name === 'motorcycle') b.box(PAINT, -.15, .15, .4, .85, -.45, .6); else b.quad([0, .25, t.axles[1]], [0, .3, t.axles[0]], [0, name === 'scooter' ? .4 : .85, t.axles[0] + .15], [0, .5, .1], PAINT)
  const hip = still ? name === 'scooter' ? .98 : .85 : t.hip[0], z = still ? .1 : t.hip[1]
  for (const e of [-1, 1]) b.quad([e * .11, hip - .75, z - .22], [e * .11, hip - .75, z - .02], [e * .13, hip, z + .08], [e * .13, hip, z - .2], LEGS)
  const a = (x: number, y: number, dz: number): P => [x, hip + y, z - .3 * y + dz]; for (const e of [-1, 1]) b.quad(a(e * .19, -.08, -.1), a(e * .19, -.08, .1), a(e * .2, .5, .1), a(e * .2, .5, -.1), TOP)
  for (const d of [-.1, .1]) b.quad(a(-.19, -.08, d), a(.19, -.08, d), a(.2, .5, d), a(-.2, .5, d), TOP); b.quad(a(-.2, .5, -.1), a(.2, .5, -.1), a(.2, .5, .1), a(-.2, .5, .1), TOP)
  const h = hip + .74 + Math.min(up, 0), hz = z - .27; b.box(name === 'motorcycle' ? HELMET : HAIR, -.09, .09, h - .1, h + .12, hz - .1, hz + .12)
}
export const isBike = (name: string) => name in TWO
