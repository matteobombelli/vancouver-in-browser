import { J, M } from './frame'
import { bell, clamp, curve, even, mix, noise, sgn, step, type Press, type Sheet } from './loft'
/** Heads: ten faces to mix in pairs, and all that sits on them: hair, beards, hats, scarves, glasses. Metres for a head 23.5 cm tall; 0, 0, 0 = the joint under the skull, eyes at EYE above it. */
const PI = Math.PI, RAD = PI / 180
export const EYE = .08
/** Heights from here on are measured from the eyes. Height, half width, depth in front, depth behind (of the skull; the neck is apart). */
const SKULL = [[-.135, .024, .062, .05], [-.118, .038, .0775, .055], [-.104, .048, .084, .06], [-.088, .0555, .0855, .064], [-.07, .061, .087, .072], [-.05, .0655, .0875, .08], [-.03, .07, .087, .089], [-.012, .0728, .0868, .095], [.004, .0745, .0885, .098], [.02, .0762, .0925, .1], [.04, .0772, .0905, .0985], [.06, .0745, .0835, .0935], [.08, .066, .069, .0815], [.095, .056, .056, .068], [.106, .042, .041, .052], [.1125, .025, .024, .031], [.1155, 0, 0, 0]]
interface Face { wide: number; jaw: number; chin: number; /** how far it stands out */ nose: number; /** width of the nostrils, and of the tip */ wing: number; tip: number; bridge: number; hook: number; /** short and turned up, or long */ up: number; brow: number; cheek: number; lips: number; deep: number; long: number; neck: number }
// four men, four women, a child, an old face
const FACES = `wide jaw chin nose wing tip bridge hook up brow cheek lips deep long neck
1 1.06 1.1 1 1 1 1 .1 0 1 .5 .8 1 1.02 1.02|1.04 1.15 .9 .84 1.32 1.4 .5 0 .35 .7 1 1.35 .75 .97 1.08|.955 .95 1.05 1.2 .95 .8 1.35 1.1 -.6 1.1 0 .65 1.2 1.05 .97|1.035 1.02 .7 .84 1.05 1.2 .7 -.3 .9 .5 1 1 .8 .97 1.02
.97 .88 .85 .82 .86 .85 .85 -.1 .3 .15 .7 1 .85 .98 .82|1.02 .94 .75 .7 1.18 1.25 .4 -.1 .5 .05 1.35 1.3 .6 .95 .84|.945 .86 .95 1 .88 .85 1.2 .7 -.4 .25 .2 .85 1 1.035 .8|1 .82 .6 .74 .95 1.1 .65 -.6 1.15 .05 1.15 1.1 .7 .95 .82
1.02 .84 .5 .5 .88 1.1 .3 -.6 .9 -.15 1.35 .95 .4 .9 .72|.98 1.02 1 1.1 1.15 1.3 1 .6 -.7 .8 -.5 .5 1.25 1.02 .92`.split('\n').flatMap((l, i, [head]) => i ? l.split('|').map(f => Object.fromEntries(f.split(' ').map((x, k) => [head.split(' ')[k], +x])) as unknown as Face) : [])
export const HEADS = FACES.length
/** Edge of the jaw, by angle from the front. */
const JAW = [[0, -.1185], [20, -.1175], [40, -.111], [60, -.0985], [80, -.08], [100, -.064], [125, -.06], [180, -.062]]
const ring = (Y: number, deg: number, f: Face, e = 0): [number, number] => {
  const t = deg * RAD, c = Math.cos(t), s = Math.sin(t), low = step(.02, -.09, Y), w = curve(SKULL, Y, 1) * f.wide * mix(1, f.jaw, low) + e, n = 2 / curve([[-.12, 2], [-.06, 2.15], [.02, 2.25], [.06, 2.15], [.1, 2]], Y)
  return [sgn(s, n) * w, -sgn(c, n) * ((c > 0 ? curve(SKULL, Y, 2) * mix(1, .985, f.wide - 1) : curve(SKULL, Y, 3)) + e)]
}
const NOSE = [[-.066, 0], [-.061, .0016], [-.0565, .0062], [-.0525, .0122], [-.049, .0163], [-.0455, .0182], [-.0415, .0183], [-.034, .0156], [-.02, .0102], [-.008, .0062], [.002, .0042], [.012, .0022], [.022, 0]], NOSEW = [[-.062, .0085], [-.052, .0105], [-.046, .0112], [-.034, .0086], [-.018, .0078], [0, .008], [.015, .011]]
/** The paint's heights are the same for every face; how much higher each lies on the head: the nose is no longer than it should be, the lip below it no shorter. */
const RISE = [[-.1185, .002], [-.1045, .0045], [-.0915, .006], [-.0757, .0068], [-.066, .0085], [-.0565, .0098], [-.045, .0066], [-.03, .0028], [-.012, .0004], [0, 0]], rise = (v: number, f: Face) => curve(RISE, v) + .0042 * f.up * bell((v + .054) / .013)
/** Corners of the mouth above its middle: friendly at rest. */ export const SMILE = .0034
/** How far the features stand out in front of the skull at X, Y. */
export function relief(X: number, Y: number, f: Face) {
  const x = Math.abs(X), g = (y: number, sy: number, x0 = 0, sx = 1) => bell((Y - y) / sy) * bell((x - x0) / sx)
  let r = .0036 * f.brow * bell((Y - .0125 - .0045 * bell((x - .034) / .016)) / .008) * step(.004, .018, x) * step(.064, .036, x) + .001 * f.brow * g(.014, .008, 0, .012)
  r -= .0088 * mix(.72, 1.1, f.deep * .7) * bell((x - .0305) / .0175) * bell((Y + .001) / .0125) + .0035 * g(.001, .01, .0165, .006) // sockets, deepest at the inner corners
  r += .0076 * g(-.0005, .0076, .0312, .0122) - .0012 * g(-.0125, .004, .031, .016) // the ball under its lids, and the hollow below
  const tip = bell((Y + .0455) / .0095), nw = curve(NOSEW, Y) * mix(mix(1, f.wing, .4), f.tip, tip * .8), nh = curve(NOSE, Y) * mix(f.nose, 1, .1) + (.0042 * (f.bridge - 1) + .0022 * f.hook) * bell((Y + .014) / .014) + .0014 * f.up * bell((Y + .047) / .006)
  const across = tip * .45 * bell(x / (nw * .92)) + (1 - tip * .45) / (1 + (x / nw) ** 2.6), wx = .0128 * f.wing; r += nh * across + .0088 * mix(f.nose, 1, .5) * bell((x - wx) / .0048) * bell((Y + .0515) / .0068) - .0014 * bell((x - wx - .0072) / .003) * bell((Y + .053) / .007) - .001 * bell((x - wx + .0045) / .002) * bell((Y + .05) / .006) // the wings, and the crease behind them
  r += .0042 * f.cheek * g(-.024, .015, .044, .017) + .002 * g(-.03, .02, .03, .02) - .0025 * (1.4 - f.cheek) * g(-.058, .018, .05, .014)
  const fold = .017 + .013 * clamp((-.05 - Y) / .024); r -= .0011 * bell((x - fold) / .0035) * step(-.044, -.052, Y) * step(-.08, -.07, Y) // from the nose to the corners of the mouth
  const Y0 = Y; Y -= SMILE * Math.min((x / .027) ** 2, 1.6); r += .0045 * g(-.072, .017, 0, .028); const lw = Math.max(1 - (x / .0275) ** 2, 0) ** .7, bow = .0012 * bell((x - .0055) / .004) - .0006 * bell(x / .003)
  r += lw * f.lips * (.0032 * bell((Y + .0702 - bow) / .0044) + .004 * bell((Y + .0812) / .0055)) - .0026 * bell((Y + .0757) / .0018) * (1 - (x / .029) ** 4 > 0 ? 1 - (x / .029) ** 4 : 0) - .0009 * g(-.0757, .004, .0295, .004); Y = Y0
  r -= .0009 * g(-.0628, .004, 0, .0032) + .0034 * g(-.0915, .005, 0, .019); r += .0052 * f.chin * g(-.1065, .0095, 0, .0165)
  return r
}
const NECK = (f: Face) => ({ w: .055 * f.neck, front: .049 * f.neck, back: .052 * f.neck })
/** Lateral place on the face, going on evenly round the side of the head. The paint uses it, the same for every face. */
/** From behind the jaw round the back the skull runs down into the neck without a ledge. */
const nape = (d: number, Y: number) => { const k = step(98, 124, d); return step(80, 106, d) * step(mix(-.02, -.005, k), mix(-.064, -.05, k), Y) }
const place = (deg: number) => { const d = Math.abs(deg), x = d < 55 ? .0755 * Math.sin(d * RAD) ** .94 : .0755 * Math.sin(55 * RAD) ** .94 + (d - 55) * .00105; return Math.sign(deg) * x }
const bone = (Y: number, p: { j: number; w: number }) => { if (Y > -.13) { p.j = J.head; p.w = step(-.125, -.085, Y) } else { p.j = J.neck; p.w = step(-.215, -.16, Y) } }
const LONG = (f: Face, Y: number) => Y * (Y < .01 ? f.long : 1)
/** A point of the head proper: k in rows of HEIGHTS. Returns x, height, z and the height the paint goes by. */
const skull = (deg: number, k: number, l: number): [number, number, number, number] => {
  const f = FACES[l], d = Math.abs(deg), jaw = curve(JAW, d), i = Math.min(Math.floor(k), HEIGHTS.length - 2), v0 = mix(HEIGHTS[i], HEIGHTS[i + 1], k - i), v = v0 + SMILE * Math.min((place(deg) / .027) ** 2, 1.6) * step(-.055, -.068, v0) * step(-.1045, -.09, v0) /* rows of corners follow the mouth */; let Y = v
  const front = step(75, 50, d); if (Y < -.05) Y = -.05 - (-.05 - Y) / (.1185 - .05) * (-.05 - jaw); Y += rise(v, f) * step(95, 50, d)
  let [x, z] = ring(Y, deg, f); if (front) z -= relief(place(deg), v, f) * front
  x += Math.sign(deg) * .012 * (f.jaw - .94) * step(35, 60, d) * step(125, 95, d) * bell((v + .085) / .026)
  const N = NECK(f), back = nape(d, Y); if (back) { const t = deg * RAD; x = mix(x, Math.sin(t) * N.w * 1.02, back); z = mix(z, .01 - Math.cos(t) * N.back * 1.05, back * step(-.01, -.06, Y)) }
  return [x, Y, z, v]
}
const head: Sheet = (a, b, l, p) => {
  const f = FACES[l], deg = (a - .5) * 360, d = Math.abs(deg), rows = HEIGHTS.length - 1; let [x, Y, z, v] = skull(deg, Math.min(b / .84, 1) * rows, l), in_ = 0
  if (b > .84) { // under the chin and down the neck
    const k = (b - .84) / .16, t = deg * RAD, c = Math.cos(t), N = NECK(f), y0 = Y, u = Math.min(k / .4, 1), Yn = mix(Y - .013 * step(95, 45, d) - .035 * step(84, 108, d), -.215, Math.max(k - .4, 0) / .6), nx = Math.sin(t) * N.w * mix(1, 1.08, step(.55, 1, k)), nz = .01 + .004 * k - c * (c > 0 ? N.front : N.back) * mix(1, 1.08, step(.6, 1, k)) - (l < 4 ? .004 : .0015) * bell(deg / 14) * bell((Yn + .142) / .012), r = Math.sin(u * PI / 2) ** .9
    x = mix(x, nx, r); z = mix(z, nz, r); Y = Math.min(u < 1 ? mix(y0, Yn, 1 - Math.cos(u * PI / 2)) : Yn, y0); v = -.1185 - k * .1; in_ = step(0, .25, k) * step(106, 84, d)
  }
  p.x = x; p.z = z; p.u = place(deg); p.v = v; p.y = LONG(f, Y) + EYE; p.m = M.face; bone(Math.max(v, -.215), p)
  const eye = bell((Math.abs(p.u) - .0195) / .009) * bell((v + .001) / .008); p.ao = (1 - .3 * eye) * mix(1 - .3 * bell((v + .0595) / .0035) * bell(p.u / .012), .62, in_) * (1 - .2 * step(60, 90, d) * step(-.0, -.05, v))
}
const HEIGHTS = [.1155, .112, .104, .091, .076, .06, .05, .04, .026, .017, .009, .003, -.003, -.009, -.018, -.028, -.035, -.04, -.044, -.0475, -.051, -.0545, -.058, -.0615, -.066, -.0712, -.0757, -.08, -.086, -.0935, -.0995, -.106, -.1125, -.1185]
/** Where the parting runs, m to the side. */ export const PART = .026
const COLS = [0, 3.8, 7.4, 11, 14.5, 19, 25.5, 34, 43, 54, 67, 81, 97, 115, 136, 158, 180]
const all = (c: number[]) => [...c.slice(1).reverse().map(d => .5 - d / 360), ...c.map(d => .5 + d / 360)]
const ear = (side: number): Sheet => (a, b, l, p) => { // a shell with a rolled rim, tilted back and standing off a little
  const f = FACES[l], t = a * PI * 2, r = b < .28 ? mix(.93, 1.02, b / .28) : b < .5 ? mix(1.02, .8, (b - .28) / .22) : mix(.8, 0, (b - .5) / .5), s = Math.sin(t), c = Math.cos(t), up = c * (c > 0 ? .0275 : .026) * r, wide = s * (.0145 + .003 * c) * r
  const out = b < .28 ? mix(-.002, .0085, b / .28) : b < .5 ? .0085 + .0012 * Math.sin((b - .28) / .22 * PI) - .004 * (b - .28) / .22 : mix(.0055, .0042, step(.5, .75, b)), back = wide + up * .22, x0 = Math.max(ring(-.02, 97, f)[0] - .0035, ring(-.0145 + up, 97, f)[0] - .002)
  p.x = side * (x0 + out * (.8 + .3 * step(-.012, .02, wide)) + .003 * step(0, .017, wide) - .003 * step(0, -.02, up)); p.y = LONG(f, -.0145 + up - wide * .1) + EYE; p.z = .0105 + back; p.j = J.head; p.w = 1; p.u = .09; p.v = -.02; p.m = M.skin; p.ao = b > .5 ? mix(.85, .5, step(.5, .8, b)) : .95
}
// ---- hair and hats: shells that follow the skull at a distance, down to a line of their own
/** Way along the skull from the crown down to height Y, m; and back. */
const way = (Y: number) => Y > .02 ? Math.acos(clamp((Y - .02) / .0955)) * .085 : .1535 - Y, down = (s: number) => s < .1335 ? .02 + .0955 * Math.cos(s / .085) : .1535 - s
interface Shell { m: number; /** lower edge by angle */ line: number[][]; /** distance from the skull: angle, share of the way down, height, metres left to the edge */ off: (deg: number, b: number, Y: number, left: number) => number; /** more: moves the point */ more?: (deg: number, left: number, q: { x: number; y: number; z: number }) => void; /** how far locks stand out or lie low, against the thickness */ tufts?: number; lump?: number; loose?: number; /** how the paint lets it flow: 0 from the crown, 1 from a parting, 2 back to a knot */ flow?: number }
const HAIRLINE = [[0, .07], [18, .069], [32, .064], [42, .055], [50, .037], [57, .019], [63, -.003], [67, -.02], [77, -.021], [83, .004], [90, .018], [98, .022], [110, .014], [120, -.012], [132, -.046], [150, -.066], [180, -.072]], SOFT = [[0, .068], [18, .066], [34, .06], [46, .045], [56, .026], [64, .006], [72, -.004], [80, .004], [88, .016], [98, .021], [112, .012], [122, -.018], [135, -.05], [155, -.072], [180, -.076]]
/** Locks of hair, longer than wide: -1..1 */
const locks = (deg: number, s: number) => { const c = Math.cos(deg * RAD), q = Math.sin(deg * RAD); return .62 * noise(c * 3.4 + 5, q * 3.4, s * 13) + .42 * noise(c * 9.7, q * 9.7 + 5, s * 22) }
const shell = (o: Shell): Sheet => (a, b, l, p) => {
  const f = FACES[l], deg = (a - .5) * 360, d = Math.abs(deg), in_ = b > .955, k = in_ ? 1 : b / .955, all = way(curve(o.line, d)), s = k * all, Y = down(s), N = NECK(f), t = deg * RAD; let e = in_ ? -.003 : o.off(deg, k, Y, all - s), [x, z] = ring(Y, deg, f), y = Y
  const back = nape(d, Y); if (back) { x = mix(x, Math.sin(t) * N.w * 1.02, back); z = mix(z, .01 - Math.cos(t) * N.back * 1.05, back * step(-.01, -.06, Y)) }
  let nx = x / .076 ** 2, ny = Math.max(Y - .035, 0) / .078 ** 2, nz = z / .094 ** 2; const m = Math.hypot(nx, ny, nz) || 1; nx /= m; ny /= m; nz /= m
  if (e > 0) e *= 1 + (o.lump ? o.lump * noise(x * 46 + 5, Y * 46, z * 46) + o.lump * .6 * noise(x * 95, Y * 95 + 9, z * 95) : 0) + (o.tufts ?? 0) * locks(deg, s) * step(0, .03, s); x += nx * e; y += ny * e; z += nz * e
  const q = { x, y, z }; if (!in_) o.more?.(deg, all - s, q); p.x = q.x; p.y = LONG(f, q.y) + EYE; p.z = q.z; bone(Math.max(q.y, -.2), p); p.u = deg / 360 + 2 * (o.flow ?? 0); p.v = in_ ? 1.02 : k; p.m = o.m; p.ao = in_ ? .4 : mix(.72, 1, step(0, .02, all - s))
  if (o.loose !== undefined) { p.j = J.head; p.w = 1 }
}
const thick = (top: number, side: number, back = side) => (deg: number, b: number, Y: number, left: number) => { const d = Math.abs(deg); return .0015 + mix(mix(side, back, step(90, 150, d)), top, step(.015, .085, Y)) * mix(mix(.4, .15, step(62, 45, d)), 1, step(0, mix(.03, .02, step(62, 40, d)), left)) }
/** Long hair: from the crown past the ears to `len` below the eyes, open in front of the face. */
const long = (len: number, wave: number, body: number, fringe = 0): Sheet => (a, b, l, p) => {
  const f = FACES[l], d0 = (a - .5) * 360, d = Math.abs(d0), in_ = b > .965, k = in_ ? 1 : b / .965, front = step(68, 56, d), all = way(mix(-len + .024 * locks(d0, 9), curve(SOFT, d) - fringe * mix(1, .8, d / 50) + (fringe ? .005 * noise(d0 * .12, 3, 1) : 0), front)), s = k * all, left = all - s, Y = down(s), hang = 1 - front
  const deg = d0 - Math.sign(d0) * 7 * step(-.03, -.12, Y) * step(125, 75, d) * hang, t = deg * RAD; let [x, z] = ring(Math.max(Y, -.025), deg, f); const m = Math.hypot(x, z) || 1, up = Math.max(Y - .04, 0) / .075
  const e = in_ ? -.004 : body * (1.05 - .1 * step(.02, .08, s) + .38 * locks(deg, s) * step(.01, .05, s)) * (fringe ? 1 : 1 - .6 * bell((x - PART) / .008) * step(.03, -.02, z) * step(.03, .07, Y)) * mix(mix(1, mix(fringe ? .55 : .12, 1, step(0, .028, left)), front), mix(.35, 1, step(57, 78, d)), hang * step(.05, .0, Y)) * mix(1, .4, step(.055, 0, left) * hang) + .002 + (Y < -.02 ? wave * Math.sin(Y * 95 + deg * .09 + Math.sin(deg * .21) * 2) : 0)
  x *= curve([[-.23, 1.05], [-.18, 1], [-.12, .9], [-.06, .955], [-.02, 1]], Y) + e / m; z *= (z > 0 ? curve([[-.23, 1], [-.18, .96], [-.12, .86], [-.06, .93], [-.02, 1]], Y) : 1) + e / m; const y = Y + e * up, low = step(-.02, -.17, Y); z += (.012 * low + .02 * step(-.09, -.17, Y)) * step(75, 125, d) - .02 * step(-.1, -.2, Y) * step(100, 65, d); x += Math.sin(t) * .017 * step(-.08, -.19, Y) // over the collar, onto the shoulders and the back
  p.x = x; p.y = LONG(f, y) + EYE; p.z = z; if (Y > -.1) { p.j = J.head; p.w = step(-.1, .02, Y) * .999 } else { p.j = J.neck; p.w = step(-.21, -.1, Y) } p.u = d0 / 360 + (fringe ? 0 : 2); p.v = in_ ? 1.02 : k; p.m = M.hair; p.ao = in_ ? .3 : (1 - .3 * step(-.05, -.14, Y) * step(75, 58, d)) * mix(.75, 1, step(0, .02, left))
}
const tail: Sheet = (a, b, l, p) => { const f = FACES[l], t = a * PI * 2, z = .1 + .045 * Math.sin(Math.min(b * 1.9, 1) * PI / 2) - .035 * step(.4, 1, b), y = .045 - .012 * b - .2 * Math.max(b - .12, 0) ** 1.15, r = curve([[0, .009], [.1, .013], [.3, .022], [.6, .02], [.85, .013], [1, .002]], b) * (1 + .12 * Math.sin(t * 5)); p.x = Math.cos(t) * r * 1.15; p.y = LONG(f, y) + Math.sin(t) * r * (b < .2 ? 1 : .5) + EYE; p.z = z + Math.sin(t) * r * (b < .2 ? .3 : .9); p.j = J.head; p.w = mix(1, .55, step(.2, 1, b)); p.u = a - .5; p.v = .3 + b * .4; p.m = b < .1 ? M.dark : M.hair; p.ao = 1 }
const bun = (y: number, z: number, r: number): Sheet => (a, b, l, p) => { const t = a * PI * 2, h = b * PI, g = r * (1 + .07 * Math.sin(t * 3 + b * 9)); p.x = Math.cos(t) * Math.sin(h) * g; p.y = LONG(FACES[l], y) + EYE + Math.sin(t) * Math.sin(h) * g; p.z = z + -Math.cos(h) * g * .85; p.j = J.head; p.w = 1; p.u = a * .5; p.v = .4 + .3 * b; p.m = M.hair; p.ao = mix(.6, 1, step(.1, .5, b)) }
const beard = (e: number, len: number): Sheet => (a, b, l, p) => {
  const f = FACES[l], deg = (a - .5) * 156, d = Math.abs(deg), top = curve([[0, -.0605], [14, -.061], [24, -.066], [36, -.07], [52, -.055], [66, -.03], [78, -.012]], d), jaw = curve(JAW, d), edge = b < .04 || b > .96, v = mix(top, -.126, b), X = place(deg)
  let Y = (v < -.05 ? -.05 - (-.05 - Math.max(v, -.1185)) / .0685 * (-.05 - jaw) : v) + rise(v, f) * step(95, 50, d); const [x, z0] = ring(Y, deg, f), mouth = bell(X / .021) ** .5 * bell((v + .0757) / .0088), under = step(-.112, -.126, v), rim = step(0, .1, b) * step(78, 68, d), E = edge || d > 77 ? -.003 : e * mix(.4, 1, step(-.06, -.105, v)) * rim * (1 - 1.5 * step(.35, .7, mouth)) + .001 + .0025 * rim * step(.35, .1, mouth), m = Math.hypot(x, z0)
  const z = z0 - relief(X, v, f) * step(75, 50, d); Y -= len * step(-.09, -.12, v) * step(60, 20, d); p.x = x * (1 + E / m) * mix(1, .8, under); p.z = (z - E * Math.cos(deg * RAD)) * mix(1, .8, under) ; p.y = LONG(f, Y - under * .004) + EYE + (E > 0 ? noise(X * 260, v * 200, 3) * e * .2 : 0); bone(Math.max(v, -.1185), p); p.u = deg / 360; p.v = b < .06 ? 1 : .5; p.m = M.hair; p.ao = mix(1, .6, under)
}
/** Headscarf: round the face, over the ears, closed under the chin and laid on the shoulders. */
const scarf = (up = 0): Sheet => (a, b, l, p) => { // up = 1: the hood of a jacket, looser and open to the cheeks
  const f = FACES[l], in_ = a < .02 || a > .98, k = b, Y = k < .3 ? .1155 - (1 - Math.sqrt(1 - (k / .3 * .82) ** 2)) / (1 - Math.sqrt(1 - .82 ** 2)) * (.1155 - .066) : mix(.066, -.232, (k - .3) / .7), o = 1 - ((Y + .022 + .004 * up) / (.088 + .008 * up)) ** 2, open = o > 0 ? (57 + 9 * up) * Math.sqrt(o) : 0, u = clamp((a - .02) / .96), deg0 = mix(open, 360 - open, u), deg = deg0 > 180 ? deg0 - 360 : deg0 || .001, d = Math.abs(deg), t = deg * RAD
  const at = Math.max(Y, -.1), [rx, rz] = ring(at, deg, f), low = step(-.075, -.15, Y), w = mix(.066 + .012 * up, .125 + .01 * up, step(-.125, -.232, Y)), fr = mix(.075 + .012 * up, .098 + .01 * up, step(-.13, -.232, Y)), ba = mix(.085 + .014 * up, .102 + .012 * up, step(-.13, -.232, Y)), c = Math.cos(t), s = Math.sin(t), m = Math.hypot(rx, rz) || 1, edge = step(24, 6, Math.abs(d - open)) * (open > 4 ? 1 : 0), e = (in_ ? -.002 : .008 + .005 * step(.02, -.05, Y) + .003 * edge + up * (.014 + .006 * step(.03, -.06, Y) + .003 * edge)) + .0028 * Math.sin(Y * 70 + d * .055) * step(.03, -.05, Y)
  p.x = mix(rx * (1 + e / m), s * (w + e * .4), low); p.z = mix(rz * (1 + e / m) - (d < 60 && Y < -.05 ? relief(place(deg), Math.max(Y, -.1185), f) * .6 : 0) - up * .014 * edge, .006 - c * (c > 0 ? fr : ba), low); p.y = LONG(f, Y) + EYE + e * Math.max(Y - .04, 0) / .075 - low * .02 * (c * .5 + .5) * step(-.17, -.23, Y); if (Y > -.1) { p.j = J.head; p.w = step(-.1, .0, Y) * .999 } else { p.j = J.neck; p.w = step(-.2, -.1, Y) } p.u = up ? .3 + (a - .5) * .15 : a - .5; p.v = up ? 7 + b : b; p.m = up ? M.hood : M.wrap; p.ao = in_ ? .5 : 1 - .3 * bell((Y + .125) / .02) * step(70, 20, d)
}
const brim = (reach: number, wide: number, y: number, m: number): Sheet => (a, b, l, p) => { const f = FACES[l], deg = mix(-wide, wide, a > .5 ? 2 - a * 2 : a * 2), low = a > .5, t = deg * RAD, [x, z] = ring(y, deg, f, .011), out = Math.cos(deg / wide * PI / 2) ** .6 * reach * b; p.x = x * (1 + b * .04); p.z = z - out; p.y = LONG(f, y) + EYE - .012 * b * b - .016 * (x / .07) ** 2 * b - (low ? .0022 : 0); p.j = J.head; p.w = 1; p.u = Math.sin(t); p.v = b; p.m = m; p.ao = low ? .5 : 1 }
const glasses = (m: number): Sheet => (a, b, l, p) => { // two rims, the bridge and the arms: rows 0-1 left, 2-3 right, 3-4 bridge and arms
  const row = Math.round(b * 4), side = row < 2 ? -1 : 1, t = a * PI * 2, inner = row === 1 || row === 3, r = inner ? 1 : 1.13, f = FACES[l], cx = .0325, X = side * cx + Math.sin(t) * .0225 * r, Y = -.0025 + sgn(Math.cos(t), .8) * .0185 * r; p.j = J.head; p.w = 1; p.u = 0; p.v = 0; p.m = row === 0 || row === 2 ? m : M.cut; p.ao = 1
  p.x = X * f.wide; p.y = LONG(f, Y) + EYE; p.z = -.1075 + (X / .055) ** 2 * .011 - .002 * (f.brow) }
const lens = (side: number): Sheet => (a, b, l, p) => { const t = a * PI * 2, r = 1 - b, f = FACES[l], X = side * .0325 + Math.sin(t) * .0226 * r, Y = -.0025 + sgn(Math.cos(t), .8) * .0186 * r; p.x = X * f.wide; p.y = LONG(f, Y) + EYE; p.z = -.1072 + (X / .055) ** 2 * .011 - .002 * f.brow; p.j = J.head; p.w = 1; p.u = Math.sin(t) * r; p.v = Math.cos(t) * r; p.m = M.lens; p.ao = 1 }
/** The arms, and the bridge between the rims: rows 0-1 left arm, 3-4 bridge, 6-7 right arm. */
const temple = (m: number): Sheet => (a, b, l, p) => { const f = FACES[l], i = Math.round(b * 8), k = i - 4, s = Math.sign(k), t = a * PI * 2, bridge = Math.abs(k) < 2, w = .0755 * f.wide
  const X = bridge ? k * .0105 : s * [.0555 * f.wide, w + .003, w + .004][Math.abs(k) - 2], z = bridge ? -.108 - .002 * f.brow - (k ? 0 : .001) : [-.0965, -.055, .006][Math.abs(k) - 2], y = bridge ? .0035 + (k ? 0 : .002) : [.004, .004, .001][Math.abs(k) - 2]
  p.x = X + (bridge ? 0 : Math.sin(t) * .0009); p.y = LONG(f, y) + EYE + Math.cos(t) * (bridge ? .0012 : .0018); p.z = z + (bridge ? Math.sin(t) * .0012 : 0); p.j = J.head; p.w = 1; p.u = 0; p.v = 0; p.m = i === 2 || i === 5 ? M.cut : m; p.ao = 1 }
export function heads(press: Press) {
  const L = { layers: HEADS }, E = 1e-6, c32 = all(COLS), c16 = even(16), c8 = even(8), n = HEIGHTS.length - 1, bs = HEIGHTS.map((_, i) => i / n * .84)
  press.loft('head:0', c32, [...bs, .905, .945, 1], head, { ...L, soft: .003 })
  press.loft('head:1', all([0, 28, 62, 105, 180]), [.06, .026, 0, -.03, -.048, -.066, -.1185].map(h => { let i = 0; while (HEIGHTS[i + 1] > h) i++; return (i + (HEIGHTS[i] - h) / (HEIGHTS[i] - HEIGHTS[i + 1])) / n * .84 }).concat(.93, 1), head, { ...L, soft: .02 })
  for (const s of [-1, 1]) press.loft('ears:0', c16, [0, .28, .5, .75, 1], ear(s), { ...L, out: p => [s, 0, 0] })
  const fine = [0, .06, .12, .18, .24, .3, .36, .43, .5, .58, .66, .74, .81, .88, .955 - E, .955 + E, 1], rough = [0, .25, .5, .8, .955 - E], locksAt = all([0, 9, 18, 27, 36, 45, 54, 61, 67, 77, 84, 98, 112, 124, 138, 158, 180]), put = (k: string, f: Sheet, many = locksAt) => { press.loft(k + ':0', many, fine, f, { ...L, breaks: [.955] }); press.loft(k + ':1', c8, rough, f, { ...L, breaks: [.955] }) }
  const curls = (deg: number, b: number, Y: number, left: number) => .003 + mix(.012, .02, step(0, .08, Y)) * mix(.45, 1, step(0, .025, left))
  put('crop', shell({ m: M.hair, line: HAIRLINE, off: thick(.009, .0035, .0045), tufts: .3 })); put('short', shell({ m: M.hair, line: HAIRLINE, off: thick(.019, .007, .009), tufts: .45, more: (d, left, q) => { const k = bell(d / 48) * bell((left - .02) / .02); q.y += .011 * k; q.z -= .003 * k } }))
  put('side', shell({ m: M.hair, line: SOFT, off: thick(.021, .011, .013), tufts: .4, flow: 1, more: (d, left, q) => { const k = bell((d + 12) / 36) * bell((left - .008) / .02), on = step(.05, -.03, q.z) * step(.03, .06, q.y); q.y -= .008 * k; q.z -= .007 * k; q.y -= on * (.008 * step(.02, .04, q.x) + .005 * bell((q.x - PART) / .008)) } }))
  put('pulled', shell({ m: M.hair, line: SOFT, off: thick(.009, .006, .007), tufts: .22, flow: 2 })); put('curly', shell({ m: M.curls, line: SOFT, off: curls, lump: .5 })); put('afro', shell({ m: M.curls, line: SOFT, off: (d, b, Y, left) => .006 + .044 * step(-.012, .055, left), lump: .16 }))
  for (const [k, f] of [['bob', long(.1, .001, .017, .03)], ['long', long(.205, .0016, .016)], ['wavy', long(.19, .0045, .021)]] as const) { press.loft(k + ':0', locksAt, [0, .05, .1, .16, .22, .28, .34, .41, .48, .55, .62, .69, .76, .83, .9, .965 - E, 1], f, { ...L, breaks: [.965] }); press.loft(k + ':1', all([0, 54, 66, 110, 180]), [0, .2, .42, .7, .965 - E], f, { ...L, breaks: [.965] }) }
  press.loft('tail:0', c8, [0, .06, .12, .2, .34, .5, .68, .85, 1], tail, L); press.loft('tail:1', c8, [0, .12, .4, .75, 1], tail, L); press.loft('bun:0', c8, even(8), bun(.052, .112, .031), L); press.loft('bun:1', c8, even(4), bun(.052, .112, .031), L); press.loft('topbun:0', c8, even(8), bun(.128, .03, .03), L); press.loft('topbun:1', c8, even(4), bun(.128, .03, .03), L)
  { const f = long(.19, .002, .004); press.loft('longunder:0', locksAt, [.42, .48, .54, .6, .66, .74, .84, .965 - E, 1], f, { ...L, breaks: [.965] }); press.loft('longunder:1', all([0, 54, 66, 110, 180]), [.4, .5, .65, .8, .965 - E], f, { ...L, breaks: [.965] }) }
  for (const [k, e, len] of [['stubby', .006, 0], ['beard', .014, .012], ['fullbeard', .022, .045]] as const) { press.loft(k + ':0', c16, [0, .039, .1, .2, .34, .5, .7, .9, 1], beard(e, len), { ...L, out: p => [p.x, 0, p.z] }); press.loft(k + ':1', c8, [0, .2, .5, .8, 1], beard(e, len), { ...L, out: p => [p.x, 0, p.z] }) }
  put('cap', shell({ m: M.hat, line: [[0, .048], [40, .044], [75, .026], [110, .018], [150, .004], [180, 0]], off: (d, b) => .009 + .009 * step(.6, 0, b) + .004 * step(70, 0, Math.abs(d)) * bell((b - .55) / .3), loose: 1 })); press.loft('cap:0', c16, even(4), brim(.068, 66, .048, M.brim), { ...L, out: p => [0, p.ao > .7 ? 1 : -1, 0] }); press.loft('cap:1', c8, even(4), brim(.068, 66, .048, M.brim), { ...L, out: p => [0, p.ao > .7 ? 1 : -1, 0] })
  put('beanie', shell({ m: M.hat, line: [[0, .04], [40, .035], [70, .008], [100, -.012], [140, -.028], [180, -.032]], off: (d, b) => .009 + .016 * step(.5, 0, b) + .0045 * step(.72, .76, b), loose: 1 }))
  put('turban', shell({ m: M.wrap, line: [[0, .05], [18, .04], [40, .026], [70, .008], [95, 0], [130, -.018], [180, -.03]], off: (d, b) => { const v = 9 * b + (d > 0 ? d : -d) * .035, r = Math.abs(Math.sin(v * PI / 1.6)); return .012 + .03 * Math.sin(Math.min(b * 1.35 + .25, 1) * PI) ** .7 + .004 * r }, loose: 1 }), c32)
  put('hardhat', shell({ m: M.gear, line: [[0, .044], [90, .024], [180, .012]], off: (d, b) => .02 + .012 * step(.7, 0, b) + .004 * bell(d / 9) * step(.95, .8, b), loose: 1 })); press.loft('hardhat:0', c16, even(4), brim(.05, 90, .044, M.gear), { ...L, out: p => [0, p.ao > .7 ? 1 : -1, 0] })
  put('bikehelmet', shell({ m: M.gear, line: [[0, .046], [60, .036], [100, .03], [140, .008], [180, 0]], off: (d, b) => .018 + .02 * step(.75, .1, b) - .009 * step(.2, .6, Math.abs(Math.sin(d * RAD * 3.5))) * step(.15, .35, b) * step(.95, .8, b), loose: 1 }), c32)
  { const f: Sheet = (a, b, l, p) => { const F = FACES[l], t = mix(-1.62, 1.62, b), g = a * PI * 2, w = .0765 * F.wide + .024, r = b < .08 || b > .92 ? .0 : .0065; p.x = Math.sin(t) * (w + Math.cos(g) * r) ; p.y = LONG(F, .0) + EYE - .012 + Math.cos(t) * (.151 + Math.cos(g) * r); p.z = .012 + Math.sin(g) * .014; p.j = J.head; p.w = 1; p.u = 0; p.v = 0; p.m = M.dark; p.ao = 1 }; press.loft('headphones:0', c8, [.0, .08, .09, .2, .32, .44, .56, .68, .8, .9, .91, .92, 1], f, L); press.loft('headphones:1', c8, [0, .2, .5, .8, 1], f, L)
    for (const s of [-1, 1]) { const cup: Sheet = (a, b, l, p) => { const g = a * PI * 2, r = [.026, .034, .034, .026, .001][Math.round(b * 4)], F = FACES[l]; p.x = s * (.0755 * F.wide + [.006, .01, .026, .032, .033][Math.round(b * 4)]); p.y = EYE - .02 + Math.cos(g) * r * 1.15; p.z = .012 + Math.sin(g) * r; p.j = J.head; p.w = 1; p.u = 0; p.v = 0; p.m = M.dark; p.ao = 1 }; for (const q of [0, 1]) press.loft('headphones:' + q, q ? c8 : c16, even(4), cup, { ...L, out: () => [s, 0, 0] }) } }
  for (const [k, up] of [['scarf', 0], ['hoodup', 1]] as const) { press.loft(k + ':0', [0, .02, .06, .12, .2, .28, .36, .44, .5, .56, .64, .72, .8, .88, .94, .98, 1], [0, .1, .2, .3, .38, .46, .54, .62, .7, .78, .86, .93, 1], scarf(up), { ...L, out: p => [p.x, Math.max(p.y - .12, 0), p.z] }); press.loft(k + ':1', c8, [0, .3, .5, .72, 1], scarf(up), { ...L, out: p => [p.x, Math.max(p.y - .12, 0), p.z] }) }
  for (const [k, m] of [['glasses', M.dark], ['wires', M.metal]] as const) { press.loft(k + ':0', c16, even(4), glasses(m), { ...L, out: () => [0, 0, -1] }); press.loft(k + ':0', c8, even(8), temple(m), { ...L, out: p => [p.x * 8, 0, -1] }) }
  for (const s of [-1, 1]) press.loft('shades:0', c16, even(4), lens(s), { ...L, out: () => [0, 0, -1] })
}
/** Head and hair in one for far away: b = 0 crown .. 1 neck. */
export const far = (longHair: boolean): Sheet => (a, b, l, p) => {
  const L = [0, 1, 4, 5, 8, 8][l], f = FACES[L], deg = (a - .5) * 360, d = Math.abs(deg), Y = curve([[0, .1155], [.25, .062], [.5, -.012], [.75, -.095], [1, -.19]], b), back = step(50, 80, d), N = NECK(f); let [x, z] = ring(Math.max(Y, -.07), deg, f, b < .3 ? .012 : .012 * back)
  if (b > .5) { const t = deg * RAD, k = step(.5, 1, b) * (longHair ? 1 - back * .75 : 1); x = mix(x, Math.sin(t) * N.w, k); z = mix(z, .015 - Math.cos(t) * N.back, k) } if (d < 30 && Y < 0 && Y > -.05) z -= .014
  p.x = x; p.y = LONG(f, Y) + EYE + (b < .05 ? .012 : 0); p.z = z; bone(Y, p); p.u = deg / 360; p.v = .5; p.m = b < .24 || d > 70 && (b < .7 || longHair) ? M.hair : M.skin; p.ao = 1
}
