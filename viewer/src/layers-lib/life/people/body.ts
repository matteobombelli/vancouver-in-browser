import { BUILDS, J, M, type Build } from './frame'
import { bell, clamp, curve, even, mix, noise, sgn, step, type Point, type Press, type Sheet } from './loft'
/** Clothed bodies: trunks, sleeves, trouser legs, skirts, bare limbs, hands and shoes, each for all six builds. The metres are those of the build at its own height. */
const TAU = Math.PI * 2, PI = Math.PI
const trunk = (b: Build, h: number, c: 1 | 2 | 3 | 0) => { let k = TABLES.get(b); if (!k) TABLES.set(b, k = b.trunk.map((r, i) => [i, ...r])); return curve(k, h, c + 1) }, TABLES = new Map<Build, number[][]>()
/** Bone of the trunk at height y. */
const spine = (b: Build, y: number, o: Point) => {
  const at = (j: number, y0: number, r: number) => { o.j = j; o.w = step(y0 - r, y0 + r, y) }
  if (y < (b.waist + b.chest) / 2) at(J.spine, b.waist, .09 * b.tall / 1.76); else if (y < (b.chest + b.neck) / 2) at(J.chest, b.chest, .08 * b.tall / 1.76); else if (y < (b.neck + b.head) / 2) at(J.neck, b.neck, .03); else at(J.head, b.head, .03)
}
interface Top { /** ease of the sleeve that goes with it: where they meet they flow into one another */ arm?: number; /** landmark the hem hangs at, and where the collar ends */ lo: number; hi: number; ease: (h: number) => number; /** 0 = clings, 1 = hangs straight */ loose: number; /** size of folds, m */ fold: number; m: number; quilt?: number; rib?: number; collar?: number }
const lay = (o: Top): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], s = B.tall / 1.76, t = (a - .5) * TAU, c = Math.cos(t), S = Math.sin(t), inside = b < .03, h = inside ? o.lo + .12 : b > .97 ? o.hi - .5 * (b - .97) / .03 : mix(o.lo, o.hi, (b - .03) / .94), low = clamp((5 - h) / 4)
  let w = trunk(B, h, 1), f = trunk(B, h, c > 0 ? 2 : 3), y = trunk(B, h, 0); const e = (o.ease(h) - (inside ? .012 : 0) - (b > .97 ? .009 : 0)) * s
  if (h < 5) { const k = o.loose * step(5, 3.8, h); w = mix(w, Math.max(w, mix(trunk(B, 5, 1), trunk(B, 1, 1), low) * .985), k); f = mix(f, Math.max(f, mix(trunk(B, 5, c > 0 ? 2 : 3), trunk(B, 1, c > 0 ? 2 : 3), low) * (c > 0 ? 1 : .95)), k) }
  if (c < 0) f += .008 * s * step(8.1, 8.9, h)
  const n = curve([[0, 2.3], [3, 2.45], [6, 2.7], [7, 2.5], [8, 2.1], [9, 2]], h)
  let x = sgn(S, 2 / n) * (w + e), z = -sgn(c, 2 / n) * (f + e)
  // chest: two soft forms, bridged by cloth and hanging straight below
  const by = trunk(B, 5, 0) - .012 * s, bx = w * .47, dy = y - by
  if (c > 0 && B.bust) { const v = dy > 0 ? bell(dy / (.062 * s)) : mix(bell(dy / (.058 * s)), bell(dy / (.19 * s)), o.loose * .8); z -= .034 * s * B.bust * v * mix(Math.max(bell((x - bx) / (.06 * s)), bell((x + bx) / (.06 * s))), bell(x / (w * .95)) * .94, .3 + .45 * o.loose) }
  else if (c > 0 && l < 2) z -= .007 * bell(dy / .06) * Math.max(bell((x - bx) / .07), bell((x + bx) / .07))
  if (c < 0) z += (.008 * bell((y - trunk(B, 5.8, 0)) / (.07 * s)) * Math.max(bell((x - w * .5) / (.05 * s)), bell((x + w * .5) / (.05 * s))) - .007 * bell(x / (.022 * s)) * step(1, 2.5, h) * step(8, 6, h) * (1 - o.loose * .6)) * s
  // the neck of a garment dips in front
  y -= step(7.6, 9.2, h) * (c * .017 - .002) * s; z -= step(8, 9.5, h) * .004 * s
  if (o.fold && !inside && b < .97) { const q = o.fold * s * step(8.2, 6.5, h), g = noise(S * 1.3 + 7, h * 1.1 + c * 1.7, c * 1.5) + .6 * noise(S * 2.6 + 3, h * 2.6 + S, c * 2.6 + 9); x += S * g * q; z -= c * g * q; if (o.rib !== undefined) { const r = bell((h - o.rib - .55) / .45) * .009 * s; x += S * r; z -= c * r } }
  if (o.quilt) { const r = Math.abs(Math.sin(y / s / o.quilt * PI)) ** .5 * .012 * s * step(9.6, 8.4, h) * (b > .04 ? 1 : 0); x += S * r; z -= c * r }
  p.x = x; p.y = y; p.z = z + .004 * step(8, 10, h) * s; p.u = a - .5; p.v = h; p.m = o.m; const near = o.arm && Math.abs(S) > .3 ? step(4.9, 5.7, h) * step(9, 8.4, h) : 0
  if (near) meet(B, near, S > 0 ? 1 : -1, true, () => o.arm! * s, k => o.ease(k) * s, p)
  if (h < 1.5 && Math.abs(c) > .02) { p.j = c > 0 ? J.skirtF : J.skirtB; p.w = step(1.7, .2, h) * .75 * Math.abs(c) } else spine(B, trunk(B, h, 0), p)
  if (l) { const k = BUILDS[0]; if (h >= 1.5) spine(k, trunk(k, h, 0), p) }
  if (near && h < 7.95) { if (!l) held = pull(B, p) * step(4.9, 5.7, h) * step(7.95, 7.3, h); p.j = S > 0 ? J.armR : J.armL; p.w = held }
  p.ao = mix(1 - .45 * bell((Math.abs(t) - PI / 2) / .5) * step(3.2, 5.2, h), shade(B, p), near) * (inside ? .3 : 1) * (1 - .25 * step(8.6, 9.3, h) * (o.collar ? 0 : 1)) * (b > .985 ? .35 : 1)
}
let held = 0
/** How much a point of the shoulder follows the arm: next to nothing by the neck, half over the joint, all of it a hand's breadth down the arm. */
const pull = (B: Build, p: Point) => { const s = B.tall / 1.76, down = step(B.arm + .045 * s, B.arm - .15 * s, p.y); return step(B.armX - .08 * s, B.armX + .045 * s, Math.abs(p.x)) * mix(.42, 1, down) * (1 - .4 * step(.015, .07 * s, p.z) * (1 - down)) }
/** Dimmer into the armpit, the same for sleeve and trunk. */
const shade = (B: Build, p: Point) => { const s = B.tall / 1.76, x = Math.abs(p.x) - B.armX; return 1 - .45 * step(B.arm + .01 * s, B.arm - .13 * s, p.y) * step(.05 * s, -.02 * s, x) * step(-.1 * s, -.035 * s, x) }
// Distance to the trunk and to the arm, by a rough rule; both are put right by their slope in `meet`.
const SPAN = 96, rows = new Map<Build, Float32Array>(), row = (B: Build) => { let t = rows.get(B); if (!t) { rows.set(B, t = new Float32Array((SPAN + 1) * 5)); for (let i = 0; i <= SPAN; i++) { const y = mix(trunk(B, 3, 0), trunk(B, 9.6, 0), i / SPAN); let a = 3, b = 9.6; for (let k = 0; k < 18; k++) { const m = (a + b) / 2; if (trunk(B, m, 0) < y) a = m; else b = m } t.set([trunk(B, a, 1), trunk(B, a, 2), trunk(B, a, 3), curve([[3, 2.45], [6, 2.7], [7, 2.5], [8, 2.1], [9, 2]], a), a], i * 5) } } return t }
const toTrunk = (B: Build, ease: (h: number) => number, x: number, y: number, z: number) => { const t = row(B), y0 = trunk(B, 3, 0), u = clamp((y - y0) / (trunk(B, 9.6, 0) - y0) * SPAN, 0, SPAN - .001), i = Math.floor(u), f = u - i, g = (k: number) => t[i * 5 + k] + (t[i * 5 + 5 + k] - t[i * 5 + k]) * f, e = ease(g(4)), n = g(3); return Math.hypot(x, z) * (1 - (Math.abs(x / (g(0) + e)) ** n + Math.abs(z / (g(z < 0 ? 1 : 2) + e)) ** n) ** (-1 / n)) }
const toArm = (B: Build, ease: number, side: number, x: number, y: number, z: number) => { const s = B.tall / 1.76, up = Math.max(y - B.arm, 0), ry = armSkin(B, 0, 1) * .66 + ease * .7, k = Math.max((B.arm - y) / B.upper, 0), q = up / ry, dx = x * side - B.armX + .045 * s * Math.min(q, 1.3) ** 1.5, dz = z - .012, r = Math.hypot(dx, dz, up) || 1e-6; return r * (1 - 1 / (Math.hypot(dx / (armSkin(B, k, 1) + ease), dz / (armSkin(B, k, 2) + ease), q) || 1e-6)) }
/** Sleeve and trunk become one surface where they meet, as cloth does: both are drawn out to the same soft fillet, so there is no edge and the shading runs on. k: how much of it. */
function meet(B: Build, k: number, side: number, trunkOwn: boolean, armEase: () => number, trunkEase: (h: number) => number, p: Point) {
  const s = B.tall / 1.76, K = .05 * s, M_ = .02 * s, ea = armEase(), D = 1e-3, slope = (f: (x: number, y: number, z: number) => number, x: number, y: number, z: number) => { const v = f(x, y, z), a = (f(x + D, y, z) - v) / D, b = (f(x, y + D, z) - v) / D, c = (f(x, y, z + D) - v) / D, m = Math.max(Math.hypot(a, b, c), .2); return [v / m, a / m, b / m, c / m] }
  const T = (x: number, y: number, z: number) => toTrunk(B, trunkEase, x, y, z), A = (x: number, y: number, z: number) => toArm(B, ea, side, x, y, z), own = trunkOwn ? T : A, other = trunkOwn ? A : T; let { x, y, z } = p, zero = 0, goal = 0 // zero: folds, which die out towards the joint
  for (let i = 0; i < 3; i++) {
    const a = slope(own, x, y, z), b = slope(other, x, y, z); if (!i) { const u = -b[0]; if (u < -K || u > 2.2 * M_) return; zero = a[0] * step(.25 * K, K, -u); goal = u < 0 ? 0 : u < M_ ? -.0015 * u / M_ : -.0015 - (u - M_) / 1.2 / M_ * (2.2 * M_ - .0015) }
    const da = a[0] - zero, h = Math.max(K - Math.abs(da - b[0]), 0) / K, f = Math.min(da, b[0]) - h * h * K / 4, w = clamp(.5 + .5 * (da - b[0]) / K), n = [1, 2, 3].map(j => mix(a[j], b[j], w)), go = clamp((goal - f) / Math.max(n[0] ** 2 + n[1] ** 2 + n[2] ** 2, .3), -.03, .03); x += n[0] * go; y += n[1] * go; z += n[2] * go
  }
  p.x = mix(p.x, x, k); p.y = mix(p.y, y, k); p.z = mix(p.z, z, k)
}
const ks = (...k: number[][]) => (h: number) => curve(k, h)
const TOPS: Record<string, Top> = {
  tee: { lo: 1.05, hi: 9, ease: ks([0, .02], [1.5, .018], [3, .012], [6, .007], [8, .005], [9, .004]), loose: .75, fold: .005, m: M.torso, arm: .009 },
  fit: { lo: 1.35, hi: 9, ease: ks([0, .017], [1.8, .012], [3, .006], [6, .005], [9, .004]), loose: .15, fold: .0025, m: M.torso, arm: .0075 },
  sweater: { lo: 1.25, hi: 9.25, ease: ks([0, .012], [1.25, .011], [2, .024], [4, .02], [6, .014], [8, .01], [9.3, .01]), loose: .7, fold: .006, m: M.torso, rib: 1.25, arm: .014 },
  shell: { lo: .55, hi: 9.95, ease: ks([0, .036], [3, .032], [6, .022], [8, .015], [9, .016], [9.95, .022]), loose: .85, fold: .008, m: M.torso, collar: 1, arm: .019 },
  shirt: { lo: .85, hi: 9.6, ease: ks([0, .018], [3, .016], [6, .01], [8, .006], [9, .006], [9.6, .011]), loose: .7, fold: .005, m: M.torso, collar: 1, arm: .008 },
  vest: { lo: 1.3, hi: 9.95, ease: ks([1, .022], [2, .034], [5, .034], [6.5, .024], [8, .018], [9.95, .022]), loose: .8, fold: 0, m: M.vest, quilt: .062, collar: 1 },
  blazer: { lo: .3, hi: 9.15, ease: ks([0, .03], [1, .024], [3, .018], [5, .018], [7, .016], [8, .012], [9.2, .013]), loose: .4, fold: .003, m: M.torso, collar: 1, arm: .016 },
}
/** Half thickness of an arm at k = 0 shoulder, 1 elbow, 2 wrist: across, along the way it swings. */
const ARM = [[0, .05, .056], [.25, .048, .055], [.5, .044, .05], [.8, .038, .043], [1, .037, .041], [1.2, .039, .042], [1.5, .034, .037], [1.75, .027, .032], [1.92, .021, .029], [2.05, .0195, .029]]
const armSkin = (B: Build, k: number, c: 1 | 2) => curve(ARM, k, c) * mix(B.limb, Math.sqrt(B.limb) * (B.tall / 1.76) ** .4, step(1.2, 2, k))
/** Everything on an arm hangs on the same line: k = -1 top of the shoulder, 0, 1, 2 as above. */
function along(B: Build, side: number, k: number, p: Point, x: number, y: number, z: number) {
  const s = side > 0 ? 7 : 0, X = side * B.armX, Y = k < 0 ? B.arm : k < 1 ? B.arm - k * B.upper : B.arm - B.upper - (k - 1) * B.fore; p.x = X + side * x; p.y = Y + y; p.z = .012 + z
  if (k < .6) { p.j = J.armL + s; p.w = k < 0 ? mix(.05, .55, step(-1, 0, k)) : mix(.55, 1, step(0, .42, k)) } else if (k < 1.32) { p.j = J.foreL + s; p.w = step(.74, 1.26, k) } else if (k < 1.95) { p.j = J.lowL + s; p.w = step(1.32, 1.92, k) } else { p.j = J.handL + s; p.w = step(1.93, 2.1, k) }
}
interface Sleeve { /** ease of the trunk it is sewn to */ on: (h: number) => number; /** where it ends */ end: number; ease: (k: number) => number; fold: number; m: number; cuff?: number; quilt?: number }
let cuff = 0
const sleeve = (side: number, o: Sleeve): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], s = B.tall / 1.76, t = a * TAU, S = Math.sin(t), c = Math.cos(t), bare = b >= .96, k = bare ? o.end - .1 : b < .22 ? b / .22 - 1 : (b - .22) / .74 * o.end, e = o.ease(Math.max(k, 0)) * s * (bare ? .45 : 1)
  let rx = armSkin(B, Math.max(k, 0), 1) + e, rz = armSkin(B, Math.max(k, 0), 2) + e, y = 0
  let in_ = -.018 * s * step(.3, -.25, k) * Math.max(S, 0); if (k < 0) { const q = (k + 1) * PI / 2, f = Math.cos(q); y = f * (armSkin(B, 0, 1) * .66 + e * .7); rx *= Math.sin(q); rz *= Math.sin(q); in_ = in_ * Math.sin(q) - .045 * s * f ** 1.5 } // the cap leans to the neck, to go on from the slope of the shoulder
  if (!bare && o.fold) { const g = (noise(S * 1.4 + side * 5, k * 4.2 + c, c * 1.4) + .7 * noise(S * 2.4, k * 8 + S * side * 1.6, c * 2 + 4)) * o.fold * s * step(-.6, .3, k) * (1 + 1.2 * bell((k - 1) / .28) + (o.end > 1.5 ? 1.2 * bell((k - 1.85) / .15) : 0)); rx += g; rz += g }
  if (o.cuff && !bare) { const g = step(o.end - .13, o.end - .16, k); rx = mix(armSkin(B, k, 1) + o.cuff * s, rx, g); rz = mix(armSkin(B, k, 2) + o.cuff * s, rz, g) }
  const bend = k > 0 ? .005 * s * bell((k - 1) / .12) * Math.max(-c, 0) : 0
  along(B, side, Math.min(k, 1.99), p, S * rx + in_, y - Math.max(k - 1.99, 0) * B.fore, -c * rz + bend); if (k < .55 && !bare) meet(B, step(.55, .25, k), side, false, () => o.ease(0) * s, h => o.on(h) * s, p)
  if (k < .6) { if (!l) cuff = mix(pull(B, p), 1, step(.05 * Math.max(-c, 0), .5 + .1 * Math.max(-c, 0), k)); p.w = cuff } p.u = a - .5; p.v = k; p.m = o.m; p.ao = (bare ? .35 : 1) * mix(1 - .5 * step(.35, -.25, S) * step(1.3, .3, k), shade(B, p), step(.55, .2, k))
}
const bareArm = (side: number, from: number): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], t = a * TAU, S = Math.sin(t), c = Math.cos(t), k = mix(from, 1.96, b), g = BUILDS[l] === BUILDS[0] ? 1 : .5
  along(B, side, k, p, S * armSkin(B, k, 1), 0, -c * (armSkin(B, k, 2) + .003 * g * bell((k - .45) / .2) * (c > 0 ? 1 : 0)) + .006 * bell((k - 1) / .09) * Math.max(-c, 0) * B.tall / 1.76); p.u = a - .5; p.v = k; p.m = M.skin; p.ao = 1 - .3 * step(.2, -.4, S) * step(1, .3, k)
}
const PALM = [[0, 1], [.12, 1.06], [.3, 1.28], [.5, 1.36], [.6, 1.3], [1, 1.2]], FING = [.9, 1, .94, .76]
/** The hand hangs flat to the thigh: fingers side by side along z, index in front; it starts on the wrist's own ring, so there is no seam. */
const hand = (side: number, mitten = false): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], L = B.hand, c = a * 16, back = c < 8, r = back ? c / 8 : (16 - c) / 8, q = b < .5 ? b : (b - .5) * 2 // r: 0 = index edge, 1 = little finger
  const W0 = armSkin(B, 1.96 - Math.max(.07 - b, 0) * 2.4, 2), T0 = armSkin(B, 1.96 - Math.max(.07 - b, 0) * 2.4, 1), wide = L * .222, zr = r * 2 - 1, f = Math.min(Math.floor(r * 4), 3), in_ = r * 4 - f
  const lift = Math.sqrt(Math.max(1 - zr * zr, 0)); let x: number, y: number, z: number
  if (b < .5) { // wrist to knuckles
    const g = step(.05, .24, b), h = Math.max(.07 - b, 0) / .07 * .17; z = -Math.cos(r * PI) * -1 * W0 * curve(PALM, 0); const W = mix(W0, wide, step(.05, .34, b)); z = mix(-Math.cos(r * PI), zr, g * .5) * W; x = (back ? 1 : -1) * lift * mix(T0, L * (back ? .062 : .075), g); y = h ? h * B.fore : -(b - .07) / .43 * L * .49 - .0015 * lift
    if (!back) x += .006 * L / .19 * bell(zr / .6) * g // the hollow of the palm
    if (!back) x -= .012 * L / .19 * bell((b - .2) / .13) * bell((zr + .75) / .45) // ball of the thumb
  } else { // four fingers, touching
    const len = L * .51 * (mitten ? mix(.94, .8, step(.4, 1, r)) : FING[f]), v = q, round = 1 - (mitten ? 0 : .16) * Math.abs(in_ * 2 - 1) ** 3, slim = mix(1, .8, v), thick = L * .046 * mix(1.12, .8, v), tip = Math.sqrt(Math.max(1 - Math.max((v - .8) / .2, 0) ** 2, 0)), mid = ((f + .5) / 4 * 2 - 1) * wide * mix(1, .93, v)
    y = -L * .49 - v * len * round; const ring = Math.sqrt(Math.max(1 - (in_ * 2 - 1) ** 2, 0)); z = mitten ? zr * wide * mix(1, .84, v) : mid + (in_ * 2 - 1) * wide / 4 * slim * mix(.35, 1, tip); x = (back ? 1 : -1) * thick * (mitten ? lift : mix(ring, 1, .12)) * mix(.12, 1, tip)
    const j = step(.25, 0, v); x = mix(x, (back ? 1 : -1) * lift * L * (back ? .062 : .068) + (back ? 0 : .006 * L / .19 * bell(zr / .6)), j); z = mix(z, zr * wide, j) - v * v * .012 * L * (f - 1.2)
    x += (back ? .0025 : 0) * bell((v - .02) / .12) * ring + (back ? .0012 : 0) * bell((v - .47) / .06) * ring
  }
  const s7 = side > 0 ? 7 : 0, w0 = B.arm - B.upper - B.fore; p.x = side * (B.armX + x); p.y = w0 + y; p.z = .012 + z
  if (b < .28) { p.j = J.handL + s7; p.w = b < .07 ? 0 : step(-.05, .2, b) } else if (b < .73) { p.j = J.fingL + s7; p.w = step(.44, .6, b) } else { p.j = J.tipL + s7; p.w = step(.68, .82, b) }
  p.u = zr * (back ? 1 : -1) + (back ? 0 : 4); p.v = b; p.m = M.hand; const gap = b > .5 && !mitten ? step(.36, .5, Math.abs(in_ - .5)) * step(.5, .62, b) * (r > .03 && r < .97 ? 1 : 0) : 0; p.ao = 1 - .5 * gap - (back ? 0 : .12)
}
const thumb = (side: number): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], L = B.hand, t = a * TAU, w0 = B.arm - B.upper - B.fore, r = L * curve([[0, .052], [.3, .062], [.55, .05], [.75, .052], [.92, .04], [1, .002]], b), v = Math.min(b * 1.02, 1)
  p.x = side * (B.armX - L * (.035 + .05 * step(0, .5, b)) + Math.sin(t) * r * .92); p.y = w0 - L * (.1 + v * .4) - Math.max(b - .9, 0) * .05; p.z = .012 - L * (.11 + .135 * Math.sin(Math.min(v * 1.25, 1) * PI / 2)) - Math.cos(t) * r; p.j = J.thumbL + (side > 0 ? 7 : 0); p.w = step(-.1, .35, b); p.u = Math.sin(t); p.v = 2 + b; p.m = M.hand; p.ao = 1 - .2 * step(.5, 0, b)
}
/** Half widths of a leg: q = 0 crotch, 1 knee, 2 ankle; across, front, back. */
const LEG = [[0, .078, .088, .1], [.35, .078, .084, .084], [.6, .07, .077, .071], [.85, .059, .064, .06], [1, .055, .062, .055], [1.12, .054, .054, .062], [1.3, .056, .047, .073], [1.5, .05, .043, .066], [1.75, .037, .037, .05], [1.9, .034, .036, .045], [2, .036, .042, .047], [2.15, .037, .05, .046]]
const legSkin = (B: Build, q: number, c: 1 | 2 | 3) => curve(LEG, q, c) * mix(B.limb, B.calf, step(.7, 1.2, q))
interface Legs { /** where it ends below, and begins above (landmark) */ end: number; from: number; ease: (q: number) => number; /** least half width of the tube */ tube: (q: number) => number; fold: number; m: number; flare?: number }
/** From the belt down each leg is one tube: up there it wraps half the hips and meets the other half at the middle seam, as trousers do. */
const legs = (side: number, o: Legs): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], s = B.tall / 1.76, g = a * TAU, under = b >= .97, q = under ? o.end - .04 : mix(-o.from, o.end, b / .97), S = Math.sin(g), c = Math.cos(g), h = Math.max(-q, 0), e = o.ease(q) * s
  const D = (): [number, number] => { // half the hips
    const deg = ((a * 360 + 45) % 360 + 360) % 360, tuck = .009 * s * step(.9, 1.7, h), w = trunk(B, h, 1) + e - tuck, f = trunk(B, h, 2) + e * .8 - tuck, k = trunk(B, h, 3) + e - tuck
    if (deg <= 270) { const t = deg / 270 * PI, C = Math.cos(t), n = 2 / 2.35, cheek = C < 0 ? .009 * s * bell((h - .5) / .6) * bell((Math.sin(t) - .62) / .38) : 0; return [sgn(Math.sin(t), n) * w - .003, -sgn(C, n) * (C > 0 ? f : k + cheek)] }
    return [-.004 - .006 * s * Math.sin((deg - 270) / 90 * PI), mix(k, -f, (deg - 270) / 90)]
  }
  const y = q < 0 ? trunk(B, h, 0) : q < 1 ? mix(B.trunk[0][0], B.knee, q) : mix(B.knee, B.ankle, q - 1), tb = o.tube(q) * s, hip = step(.38, 0, q), W0 = trunk(B, 0, 1), rx = Math.max(mix(legSkin(B, Math.max(q, 0), 1), W0 / 2 - .003, hip) + e, tb), rf = Math.max(mix(legSkin(B, Math.max(q, 0), 2), trunk(B, 0, 2), hip) + e, tb * 1.02), rb = Math.max(mix(legSkin(B, Math.max(q, 0), 3), trunk(B, 0, 3), hip) + e, tb * 1.06), cx = mix(B.hipX, W0 / 2 + .003, hip)
  let x = cx + S * rx, z = -c * (c > 0 ? rf : rb); const t = step(-.95, .16, q); if (t < 1) { const d = D(); x = mix(d[0], x, t); z = mix(d[1], z, t) }
  if (o.flare && q > .2) { const k = o.flare * step(.2, o.end, q) * s; x += S * k; z -= c * k }
  if (o.fold && !under) { const k = (noise(S * 1.2 + side * 3, q * 3.4 + c * .8, c * 1.2 + 2) * .8 + .8 * noise(S * 1.8, q * 9 + S * 1.5, c * 1.8 + 6) * (bell((q - 1) / .16) + 1.3 * bell((q - 1.9) / .17) + .6 * bell(q / .22))) * o.fold * s * step(-1.6, -.4, q); x += S * k; z -= c * k }
  if (under) { x = mix(x, cx, .18); z *= .82 }
  p.x = side * x; p.y = y; p.z = z + (q > 1 ? .004 * s : 0); p.u = a > .5 ? a - 1 : a; p.v = q; p.m = o.m
  const s4 = side > 0 ? 4 : 0, B0 = BUILDS[0], y0 = q < 0 ? trunk(B0, h, 0) : q < 1 ? mix(B0.trunk[0][0], B0.knee, q) : mix(B0.knee, B0.ankle, q - 1)
  if (q < .68) { const in_ = step(-.2, -.95, S) * step(.5, -.05, q), hang = step(B0.hip + .085, B0.hip - .15, y0); p.j = J.thighL + s4; p.w = hang * mix(1, .5, in_) } else { p.j = J.shinL + s4; p.w = step(B0.knee + .085, B0.knee - .085, y0) }
  p.ao = (under ? .3 : 1) * (1 - .4 * step(-.1, -.9, S) * step(1.3, -.2, q)) * (1 - .15 * bell((q - .05) / .2) * (c < 0 ? 1 : 0))
}
const LEGS: Record<string, Legs> = {
  jeans: { end: 2.1, from: 2.4, ease: ks([-2.4, .005], [0, .008], [.5, .01], [2, .012]), tube: ks([-2, 0], [.3, .05], [.7, .071], [1, .068], [1.4, .066], [2.1, .066]), fold: .005, m: M.leg },
  slim: { end: 2.04, from: 2.4, ease: ks([-2.4, .004], [0, .005], [1, .006], [2, .008]), tube: ks([0, 0], [1, .06], [1.4, .056], [2.1, .05]), fold: .0035, m: M.leg },
  wide: { end: 2.13, from: 2.7, ease: ks([-2.7, .006], [0, .014], [1, .02]), tube: ks([-1, 0], [.3, .09], [1, .09], [2.1, .092]), fold: .007, m: M.leg },
  leggings: { end: 1.94, from: 2.7, ease: ks([-2.7, .002], [2, .002]), tube: () => 0, fold: .0012, m: M.leg },
  shorts: { end: .8, from: 2.4, ease: ks([-2.4, .006], [0, .014], [.8, .02]), tube: ks([-1, 0], [.3, .09], [.8, .088]), fold: .006, m: M.leg, flare: .012 },
}
const shank = (side: number, from: number, sock: number): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], g = a * TAU, S = Math.sin(g), c = Math.cos(g), q = mix(from, 2.12, b), y = q < 1 ? mix(B.trunk[0][0], B.knee, q) : mix(B.knee, B.ankle, q - 1), s = B.tall / 1.76, e = q > sock ? .003 * s : 0
  p.x = side * (B.hipX + S * (legSkin(B, q, 1) + e) + (S < 0 ? -1 : 1) * .003 * s * bell((q - 1.99) / .035)); p.z = -c * ((c > 0 ? legSkin(B, q, 2) : legSkin(B, q, 3)) + e) - .004 * s * bell((q - .98) / .08) * Math.max(c, 0); p.y = y; p.u = a > .5 ? a - 1 : a; p.v = q; p.m = M.shank
  const s4 = side > 0 ? 4 : 0, B0 = BUILDS[0], y0 = q < 1 ? mix(B0.trunk[0][0], B0.knee, q) : mix(B0.knee, B0.ankle, q - 1); if (q < .68) { p.j = J.thighL + s4; p.w = 1 } else if (q < 1.6) { p.j = J.shinL + s4; p.w = step(B0.knee + .085, B0.knee - .085, y0) } else { p.j = J.footL + s4; p.w = step(1.9, 2.12, q) }
  p.ao = mix(.45, 1, step(from, from + .5, q)) * (1 - .2 * step(0, -1, S))
}
/** Hangs from the waist round both legs. */
const skirt = (hem: number, full: number): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], s = B.tall / 1.76, t = (a - .5) * TAU, c = Math.cos(t), S = Math.sin(t), under = b >= .97, k = under ? .97 : b / .97, q = mix(-2.9, hem, k), h = Math.max(-q, 0), y = q < 0 ? trunk(B, h, 0) : q < 1 ? mix(B.trunk[0][0], B.knee, q) : mix(B.knee, B.ankle, q - 1)
  const d = Math.max(q + 1, 0), w = q < -1 ? trunk(B, h, 1) : trunk(B, 1, 1), f = q < -1 ? trunk(B, h, c > 0 ? 2 : 3) : trunk(B, 1, c > 0 ? 2 : 3), r = (q < -.8 ? .0015 : mix(.0015, .008, step(-.8, .2, q))) * s + full * d * s, pl = full * .32 * d * s * Math.cos(t * 7 + 2 * noise(S, 3, c)) * .6
  const e = r + pl - (under ? .012 : 0); p.x = sgn(S, .87) * (w + e * .8); p.y = y; p.z = -sgn(c, .87) * (f + e); p.j = J.skirtF; p.w = .5 + .5 * sgn(c, .7); p.u = a - .5; p.v = q; p.m = M.skirt; p.ao = under ? .3 : 1
}
const shoe = (side: number, kind: 0 | 1): Sheet => (a, b, l, p) => {
  const B = BUILDS[l], L = B.foot * 1.045, t = a * TAU, S = Math.sin(t), c = Math.cos(t), v = b, z = L * (.235 - v), f = v, end = Math.sqrt(Math.max(1 - (Math.max(Math.abs(f - .5) - .37, 0) / .13) ** 2.2, 0))
  const wide = L * curve([[0, .112], [.15, .122], [.4, .132], [.68, .178], [.85, .158], [1, .11]], f) * mix(.25, 1, end), top = L * (kind ? curve([[0, .5], [.2, .52], [.34, .46], [.45, .33], [.62, .225], [.8, .185], [1, .13]], f) : curve([[0, .29], [.1, .3], [.27, .33], [.4, .325], [.55, .25], [.72, .195], [.88, .175], [1, .12]], f)) * mix(.3, 1, end), sole = L * (kind ? .075 : .1)
  const y = c > 0 ? sole + (top - sole) * c ** .8 : sole * (1 - (-c) ** .35), x = sgn(S, .75) * wide * (c > 0 ? mix(1, kind ? .62 : .72, c * c * (1 - .5 * step(.5, 1, f))) : 1) + (S < 0 ? .004 : .002) * step(.5, .9, f)
  const shut = step(0, .012, Math.min(v, 1 - v)); /* closed at heel and toe */ p.x = side * (B.hipX + x * shut - L * .03 * step(.6, 1, f)); p.y = mix(sole * .7, Math.max(y, 0), shut) + L * .035 * step(.8, 1.05, f) ** 2; p.z = z; const s4 = side > 0 ? 4 : 0
  p.j = (f > .5 ? J.toeL : J.footL) + s4; p.w = f > .5 ? step(B.ball / L + .235 - .06, B.ball / L + .235 + .06, f) : 1; p.u = f; p.v = p.y / L; p.m = M.shoe; p.ao = c < 0 ? .5 : 1
  if (l) p.v = Math.max(y, 0) / L
}
export function bodies(press: Press) {
  const r16 = even(16), r8 = even(8), side = [0, 18, 34, 46, 56, 65, 74, 83, 92, 104, 122, 148, 180], r24 = [...side.slice(1).reverse().map(d => .5 - d / 360), ...side.map(d => .5 + d / 360)] /* closer together at the arms */, L = { layers: 6 }, E = 1e-6
  for (const [k, t] of Object.entries(TOPS)) {
    const out = { ...L, breaks: [.03, .97] }, f = lay(t), span = (hs: number[]) => [0, .03 - E, ...hs.map(h => clamp(.03 + (h - t.lo) / (t.hi - t.lo) * .94, .03 + E, .97 - E)), .97 + E, 1]
    const many = [...even(6, t.lo, 5.2), 5.8, 6.4, 7, 7.5, 8, 8.5, 9].filter(h => h < t.hi - .1).concat(t.hi); while ((many.length + 3) % 4) many.splice(1, 0, (many[0] + many[1]) / 2); many.sort((a, b) => a - b)
    press.loft(k + ':0', r24, t.quilt ? [0, .03 - E, ...even(16, .03 + E, .97 - E), .97 + E, 1] : span(many), f, out)
    press.loft(k + ':1', r8, span([t.lo, 2.4, 4, 5.4, 6.7, 7.6, t.hi]).slice(1, -1), f, out)
  }
  const SLEEVES: Record<string, Sleeve> = {
    short: { on: ks([6, .007], [8, .005], [9, .004]), end: .68, ease: ks([0, .008], [.35, .011], [.68, .02]), fold: .003, m: M.sleeve }, long: { on: ks([6, .009], [8, .006]), end: 1.95, ease: ks([0, .0075], [.5, .0085], [1, .009], [1.6, .008], [1.95, .006]), fold: .003, m: M.sleeve },
    loose: { on: ks([6, .014], [8, .01]), end: 1.97, ease: ks([0, .014], [.5, .018], [1, .02], [1.6, .022], [1.95, .02]), fold: .006, m: M.sleeve, cuff: .007 }, coat: { on: ks([6, .022], [8, .015], [9, .016]), end: 1.98, ease: ks([0, .019], [.5, .02], [1, .021], [1.6, .022], [1.95, .02]), fold: .006, m: M.sleeve }, suit: { on: ks([5, .018], [7, .016], [8, .012]), end: 1.93, ease: ks([0, .016], [.3, .014], [1, .013], [1.95, .013]), fold: .002, m: M.sleeve },
  }
  for (const [side, n] of [[-1, 'L'], [1, 'R']] as const) {
    for (const [k, o] of Object.entries(SLEEVES)) {
      const f = sleeve(side, o), at = (k: number) => k < 0 ? (k + 1) * .22 : .22 + k / o.end * .74, bs = (ks: number[]) => [...ks.map(k => Math.min(at(k), .96 - E)), .96 + E, 1], opt = { ...L, breaks: [.96] }
      press.loft(`${k}${n}:0`, r16, bs(o.end < 1 ? [-1, -.55, -.2, .08, .28, .46, o.end] : [-1, -.55, -.2, .08, .28, .48, .7, .85, 1, 1.15, 1.32, 1.5, 1.66, 1.8, o.end]), f, opt)
      press.loft(`${k}${n}:1`, r8, (o.end < 1 ? [-1, -.4, 0, .35, o.end] : [-1, -.3, .2, 1, o.end]).map(k => Math.min(at(k), .96 - E)), f, opt)
    }
    press.loft(`arm${n}:0`, r8, [.5, .62, .75, .88, 1, 1.12, 1.25, 1.45, 1.62, 1.78, 1.9, 1.95, 1.96].map(k => (k - .5) / 1.46), bareArm(side, .5), L)
    press.loft(`arm${n}:1`, r8, [.5, .85, 1.15, 1.5, 1.96].map(k => (k - .5) / 1.46), bareArm(side, .5), L)
    press.loft(`hand${n}:0`, r16, [0, .07, .22, .4, .56, .66, .76, .91, 1], hand(side), L); press.loft(`hand${n}:0`, r8, [0, .3, .6, .88, 1], thumb(side), L)
    press.loft(`hand${n}:1`, r8, [0, .07, .4, .72, 1], hand(side, true), L)
    for (const [k, o] of Object.entries(LEGS)) {
      const f = legs(side, o), at = (q: number) => clamp((q + o.from) / (o.end + o.from) * .97, 0, .97 - E), opt = { ...L, breaks: [.97] }, tail = [.97 + E, 1]
      const fine = o.end < 1 ? [-o.from, -1.7, -1.1, -.6, -.2, .1, .4, .6, .7, .78, o.end] : [-o.from, -1.8, -1.3, -.85, -.5, -.2, .05, .25, .45, .65, .82, .94, 1.05, 1.18, 1.34, 1.52, 1.7, 1.84, 1.95, 2.02, o.end], F = fine.filter((q, i) => i === fine.length - 1 || q < o.end - .02); while ((F.length + 1) % 4) F.splice(8, 0, (F[7] + F[8]) / 2)
      press.loft(`${k}${n}:0`, r16, [...F.map(at), ...tail], f, opt); press.loft(`${k}${n}:1`, r8, (o.end < 1 ? [-o.from, -.8, -.1, .3, o.end] : [-o.from, -.7, .15, .98, o.end]).map(at), f, opt)
    }
    press.loft(`ankle${n}:0`, r8, even(4), shank(side, 1.86, 1.8), L); press.loft(`ankle${n}:1`, r8, even(4), shank(side, 1.86, 1.8), L); press.loft(`shank${n}:0`, r8, [.3, .6, .8, .92, 1.02, 1.12, 1.25, 1.42, 1.6, 1.78, 1.9, 2, 2.12].map(q => (q - .3) / 1.82), shank(side, .3, 1.8), L); press.loft(`shank${n}:1`, r8, [.3, .85, 1.1, 1.5, 2.12].map(q => (q - .3) / 1.82), shank(side, .3, 1.8), L)
    for (const [k, i] of [['sneaker', 0], ['boot', 1]] as const) { press.loft(`${k}${n}:0`, r16, [0, .03, .12, .28, .42, .56, .72, .92, 1], shoe(side, i), L); press.loft(`${k}${n}:1`, r8, [0, .06, .45, .85, 1], shoe(side, i), L) }
  }
  for (const [k, hem, full] of [['skirt', 1.12, .015], ['pencil', .98, .004], ['dress', 1.25, .021]] as const) { const at = (q: number) => clamp((q + 2.9) / (hem + 2.9) * .97, 0, .97 - E), opt = { ...L, breaks: [.97] }, knee = (k: number) => mix(.7, hem, k) /* closer together where it bends when they sit */; press.loft(`${k}:0`, even(24), [-2.9, -2, -1.2, -.5, 0, .4, .7, knee(.3), knee(.55), knee(.8), hem].map(at).concat(.97 + E, 1), skirt(hem, full), opt); press.loft(`${k}:1`, r8, [-2.9, -1.2, -.4, .2, .7, knee(.3), knee(.55), knee(.8), hem].map(at), skirt(hem, full), opt) }
}
// ---- what hangs on the trunk itself
/** Half depth of the trunk at sideways place x. */
const deep = (B: Build, h: number, x: number, c: 2 | 3) => { const w = trunk(B, h, 1), n = 2.4; return trunk(B, h, c) * Math.max(1 - Math.abs(x / w) ** n, 0) ** (1 / n) }
const onChest = (B: Build, h: number, p: Point) => { p.j = h > 5.4 ? J.chest : J.spine; p.w = h > 5.4 ? 1 : step(1.8, 3.8, h) }
/** The hood lies round the back of the neck like a scarf, thick behind. */
const hood: Sheet = (a, b, l, p) => { const B = BUILDS[l], s = B.tall / 1.76, g = (b - .5) * 2, t = PI - g * 2.25, k = Math.cos(g * PI / 2) ** .8, f = a * TAU, r = .003 + .035 * k, h = 8.5, w = trunk(B, h, 1) + .02 * s, d = trunk(B, h, Math.cos(t) > 0 ? 2 : 3) + .02 * s, out = Math.cos(f) * r * (1 + .25 * k), up = Math.sin(f) * r * (1.15 + .7 * k), S = Math.sin(t), C = Math.cos(t)
  p.x = S * (w + (out + .012 * k) * s); p.z = -C * (d + (out + .014 * k) * s); p.y = trunk(B, 8.9, 0) + (up - .018 * k - .008 - .02 * (1 - k)) * s - C * .012 * s; p.j = J.chest; p.w = 1; p.u = .3; p.v = 6; p.m = M.hood; p.ao = 1 - .45 * step(.2, 1, Math.sin(f)) * step(0, -1, Math.cos(f)) }
const collar: Sheet = (a, b, l, p) => { const B = BUILDS[l], s = B.tall / 1.76, t = mix(-PI + .03, PI - .03, a) + PI, C = Math.cos(t), S = Math.sin(t), front = Math.max(C, 0) ** 6, e = (.012 + .02 * b + .006 * front * b) * s, h = mix(9.85, 8.95, b)
  p.x = S * (trunk(B, h, 1) + e) + (S < 0 ? -1 : 1) * front * .012 * b * s; p.z = -C * (trunk(B, h, C > 0 ? 2 : 3) + e); p.y = mix(trunk(B, 9.7, 0), trunk(B, 9, 0) - .012 * s, b) - C * .017 * s - front * b * .026 * s; p.j = J.neck; p.w = step(1, 0, b) * .5; p.u = a; p.v = b; p.m = M.collar; p.ao = 1 }
const pack: Sheet = (a, b, l, p) => { const B = BUILDS[l], s = Math.min(B.tall / 1.76, .95), t = a * TAU, v = (b - .5) * PI, q = Math.abs(Math.cos(v)) ** .42, e = .45, y = Math.sin(v); p.x = sgn(Math.sin(t), e) * .148 * s * q * (1 - .1 * y); p.z = trunk(B, 5.5, 3) + (.082 + .085 * -sgn(Math.cos(t), e) * q * (1 - .22 * y) + .012 * bell((y + .45) / .3) * step(0, -1, Math.cos(t))) * s; p.y = trunk(B, 5.1, 0) + sgn(y, .5) * .215 * s; p.j = J.chest; p.w = 1; p.u = p.x; p.v = y; p.m = M.gear; p.ao = 1 - .35 * step(.2, 1, Math.cos(t)) }
/** Bands of webbing: b along, a across and round. x0 = sideways place, from the chest over the shoulder to the back. */
const strap = (side: number): Sheet => (a, b, l, p) => { const B = BUILDS[l], s = B.tall / 1.76, x = side * trunk(B, 7, 1) * mix(.66, .5, step(0, .6, b)), top = 8.15, front = b < .56, k = front ? b / .56 : (1 - b) / .44, h = front ? mix(3.9, top, k ** .8) : mix(6.2, top, k ** .8), arch = step(.62, 1, k), wide = (a * 2 - 1) * .021 * s, thick = -.003 * s * (a * 2 - 1) ** 4, z = (front ? -1 : 1) * deep(B, h, x, front ? 2 : 3) * (1 - arch * .0); p.x = x + wide * side; p.y = trunk(B, Math.min(h, 7.7), 0) + (.006 + .012 * arch) * s + thick * arch; p.z = (z + (front ? -1 : 1) * .004 * s) * (1 - .55 * step(.86, 1, k)) + (front ? -1 : 1) * thick * (1 - arch); onChest(B, h, p); p.u = a; p.v = b; p.m = M.strap; p.ao = 1; p.z -= front ? .02 * s * B.bust * bell((h - 5) / 1.2) : 0 }
const sling: Sheet = (a, b, l, p) => { const B = BUILDS[l], s = B.tall / 1.76, t = b * TAU, S = Math.sin(t), C = Math.cos(t), h = 4.75 + 3.2 * S + (a * 2 - 1) * .2, e = .003 * s - .002 * s * (a * 2 - 1) ** 4, w = trunk(B, h, 1), n = 2 / 2.4; p.x = sgn(S, n) * (w + e); p.z = -sgn(C, n) * (trunk(B, h, C > 0 ? 2 : 3) + e) - (C > 0 ? .032 * s * B.bust * bell((h - 5) / .9) * Math.abs(C) : 0); p.y = trunk(B, h, 0) + (h > 7 ? .008 * s : 0); onChest(B, h, p); if (h < 1.9) { p.j = J.pelvis; p.w = 1 } p.u = a; p.v = b; p.m = M.strap; p.ao = 1 }
const bag: Sheet = (a, b, l, p) => { const B = BUILDS[l], t = a * TAU, v = (b - .5) * PI, q = Math.abs(Math.cos(v)) ** .4, s = B.tall / 1.76; p.x = -(trunk(B, 1.2, 1) + (.062 + .045 * sgn(Math.cos(t), .5) * q) * s); p.y = trunk(B, .9, 0) + sgn(Math.sin(v), .5) * .12 * s; p.z = .02 + sgn(Math.sin(t), .4) * .165 * s * q; p.j = J.pelvis; p.w = 1; p.u = p.z; p.v = Math.sin(v); p.m = M.gear; p.ao = 1 }
export function carried(press: Press) {
  const onBody = (p: Point): [number, number, number] => [p.x, Math.max(p.y - 1.3, 0) * 4, p.z], L = { layers: 6 }, two = (n: string, u: number, f: Sheet, bs = even(8), rough = even(4), out?: (p: Point) => [number, number, number]) => { press.loft(n + ':0', even(u), bs, f, { ...L, out }); press.loft(n + ':1', even(8), rough, f, { ...L, out }) }
  two('hood', 16, hood); two('collar', 24, collar, even(4), undefined, p => [p.x, 0, p.z]); two('backpack', 16, pack, [0, .05, .12, .3, .5, .7, .88, .95, 1], [0, .12, .5, .88, 1]); for (const q of [-1, 1]) two('straps', 8, strap(q), even(12), undefined, onBody); two('bagstrap', 8, sling, even(24), even(8), onBody); two('shoulderbag', 16, bag, [0, .05, .12, .3, .5, .7, .88, .95, 1], [0, .12, .5, .88, 1])
}
/** Rough stand-ins for far away. */
export const far = { top: lay({ ...TOPS.shirt, fold: 0 }), sleeve: (s: number) => sleeve(s, { on: ks([6, .01], [8, .006]), end: 1.97, ease: ks([0, .01], [2, .012]), fold: 0, m: M.sleeve }), leg: (s: number) => legs(s, { ...LEGS.jeans, fold: 0 }), shank: (s: number) => shank(s, .3, 1.8), skirt: skirt(1.12, .016), shoe: (s: number) => shoe(s, 0) }
