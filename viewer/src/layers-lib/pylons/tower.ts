/** What a tower is built of: straight bars, each drawn as a strip that turns to the eye (bars.ts). From the few numbers per tower that pipeline/pylons/pack.py stores. */
export interface Tower {
  kind: number; x: number; y: number; z: number; yaw: number; top: number; /** half width at the ground, at the waist; height of the waist */ foot: number; waist: number; neck: number
  /** ground under each leg or post, above y */ legs: number[]; posts: number[]; /** height above y, reach to the left and to the right */ arms: number[][]; seed: number; steel: boolean
}
export const LATTICE = 0, FRAME = 1, TUBE = 2, WOOD = 3, GANTRY = 4, MAST = 5, MONOPOLE = 6
/** When a bar is drawn: always; only near by; only far off, where it stands for the many thin ones it replaces. */
export const ALWAYS = 0, NEAR = 1, AFAR = 2
/** Colours, and how a bar is shaded: an angle iron, a round, a row of porcelain discs, a drum (short, with ends), a screen of thin bars. */
export const STEEL = 0, TIMBER = 1, PORCELAIN = 2, WHITE = 3, DARK = 4
export const ANGLE = 0, ROUND = 1, DISCS = 2, DRUM = 3, SCREEN = 4
/** from x, y, z, to x, y, z, width at from, at to, when, gone beyond so many metres, colour, shape (a screen: + how much of it is iron, 0..1 exclusive) */
export const SIZE = 12
type P = readonly [number, number, number] // to the right, up, along the line

export function bars(t: Tower, out: { always: number[]; near: number[] }) {
  const cos = Math.cos(t.yaw), sin = Math.sin(t.yaw), reach = t.kind === WOOD ? 1300 : t.kind === GANTRY ? 2200 : t.kind === FRAME || t.kind === MONOPOLE ? 4200 : 5300
  const bar = (a: P, b: P, w0: number, w1 = w0, when = ALWAYS, colour = t.steel ? STEEL : TIMBER, shape = ANGLE, range = reach) => {
    (when === NEAR ? out.near : out.always).push(t.x + a[0] * cos + a[2] * sin, t.y + a[1], t.z + a[0] * sin - a[2] * cos, t.x + b[0] * cos + b[2] * sin, t.y + b[1], t.z + b[0] * sin - b[2] * cos, w0, w1, when, range, colour, shape) }
  const mix = (a: P, b: P, k: number): P => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k]
  /** the smallest bars, not to be told apart from further off */
  const tie = (a: P, b: P) => bar(a, b, .06, .06, NEAR, STEEL, ANGLE, 260)
  /** An arm that narrows to its tip: two level chords, two from above, and what ties them. */
  const arm = (reach: number, y: number, root: number, rise: number, screen = .62) => {
    const tip: P = [reach, y, 0], s = Math.sign(reach), n = Math.max(2, Math.round((Math.abs(reach) - root) / 1.3)), low = (w: number): P => [s * root, y, w * root], high = (w: number): P => [s * root, y + rise, w * root]
    for (const w of [-1, 1]) {
      bar(low(w), tip, .11, .09, NEAR); bar(high(w), tip, .11, .09, NEAR)
      for (let k = 0; k < n; k++) { tie(mix(low(w), tip, k / n), mix(high(w), tip, k / n)); tie(mix(high(w), tip, k / n), mix(low(w), tip, (k + 1) / n)); if (w > 0) tie(mix(low(-1), tip, k / n), mix(low(1), tip, (k + 1) / n)) }
    }
    bar([s * root, y + rise * .45, 0], [reach, y, 0], rise * .9 + .1, .2, AFAR, STEEL, SCREEN + screen)
  }
  if (t.kind === LATTICE || t.kind === MAST) {
    const half = (h: number) => t.waist + (t.foot - t.waist) * Math.max(0, 1 - h / Math.max(t.neck, 1)), corner = (i: number, h: number): P => { const w = half(h); return [i === 1 || i === 2 ? w : -w, h, i < 2 ? -w : w] }
    const thick = Math.min(.26, .1 + t.foot * .035), hs = [0]; while (hs[hs.length - 1] < t.top - .5) { const h = hs[hs.length - 1]; hs.push(h + Math.min(7.5, Math.max(1.5, 2 * half(h) * (hs.length === 1 ? 1.1 : .92)))) }
    const fit = t.top / hs[hs.length - 1]; for (let i = 0; i < hs.length; i++) hs[i] *= fit
    for (let i = 0; i < 4; i++) {
      const neck = Math.min(t.neck, t.top); bar([corner(i, 0)[0], t.legs[i] - .3, corner(i, 0)[2]], corner(i, neck), thick, thick * .8); if (neck < t.top) bar(corner(i, neck), corner(i, t.top), thick * .8, thick * .6)
      const j = (i + 1) % 4
      for (let k = 0; k + 1 < hs.length; k++) {
        const a = corner(i, hs[k]), b = corner(j, hs[k]), c = corner(i, hs[k + 1]), d = corner(j, hs[k + 1]), thin = Math.max(.055, thick * .42)
        if (!k) { const m = mix(c, d, .5); bar([a[0], t.legs[i], a[2]], m, thin * 1.2, thin * 1.2, NEAR); bar([b[0], t.legs[j], b[2]], m, thin * 1.2, thin * 1.2, NEAR); for (const [p, q] of [[a, c], [b, d]] as const) bar(mix(p, q, .5), mix(p, m, .5), thin * .8, thin * .8, NEAR) }
        else { bar(a, d, thin, thin, NEAR); bar(b, c, thin, thin, NEAR) }
        bar(c, d, thin, thin, NEAR)
      }
    }
    // from afar: the thin bars of all four sides as one screen, as dense as they are
    for (let k = 0, n = 6; k < n; k++) { const a = t.top * k / n, b = t.top * (k + 1) / n, w = half((a + b) / 2); bar([0, a, 0], [0, b, 0], 2.3 * half(a), 2.3 * half(b), AFAR, STEEL, SCREEN + Math.min(.75, .12 + thick * 4.2 / (2 * w))) }
    if (t.kind === LATTICE) for (const [y, l, r] of t.arms) { const b = half(y), rise = Math.min(1.5, Math.max(.5, t.top - y)); if (l > b + .3) arm(-l, y, b, rise); if (r > b + .3) arm(r, y, b, rise) }
  } else if (t.kind === FRAME) {
    const n = t.posts.length, bent = t.arms[0], w = t.steel ? .42 : .38, clear = n > 2 ? 5.8 : 5.4
    t.posts.forEach((p, i) => bar([p, t.legs[i] - .5, 0], [p, t.top, 0], w, w * .68, ALWAYS, undefined, ROUND))
    if (bent) {
      const [y, l, r] = bent; for (const s of [-.17, .17]) bar([-l, y, s], [r, y, s], .24, .24, s < 0 ? ALWAYS : NEAR)
      const low = Math.min(...t.legs.slice(0, n)); // braces between the posts, and struts under the ends of the arm
      for (let i = 0; i + 1 < n; i++) if (y - 2.4 - clear > low + 2) { bar([t.posts[i], y - 2.4, .16], [t.posts[i + 1], y - 2.4 - clear, .16], .14, .14, ALWAYS); bar([t.posts[i], y - 2.4 - clear, -.16], [t.posts[i + 1], y - 2.4, -.16], .14, .14, ALWAYS) }
      if (n === 2) for (const s of [0, 1]) { const p = t.posts[s], o = s ? 1 : -1; bar([p, y - 1.7, 0], [p + o * 1.7, y - .1, 0], .1, .1, NEAR) }
    }
  } else if (t.kind === TUBE) {
    const wide = .5 + t.top * .013; bar([0, t.legs[0] - .3, 0], [0, t.top, 0], wide, wide * .42, ALWAYS, STEEL, ROUND)
    for (const [y, l, r] of t.arms) for (const e of [-l, r]) if (e) bar([Math.sign(e) * .15, y - .45, 0], [e, y + .05, 0], .3, .13, ALWAYS, STEEL, ROUND)
  } else if (t.kind === WOOD) {
    bar([0, t.legs[0] - .5, 0], [0, t.top, 0], .42, .27, ALWAYS, undefined, ROUND)
  } else if (t.kind === GANTRY) {
    const [y, l, r] = t.arms[0]; const mast = (u: number, foot: number) => { for (const w of [-1, 1]) for (const v of [-.3, .3]) bar([u + v, foot - .3, w * 1.3], [u + v * .5, y, w * .35], .12, .1, v < 0 ? ALWAYS : NEAR)
      bar([u, y, 0], [u, t.top, 0], .16, .08); for (let k = 0; k < 6; k++) for (const w of [-1, 1]) { const h = (q: number) => foot + (y - foot) * q / 6, d = (q: number) => w * (1.3 - .95 * q / 6), e = k % 2 ? .3 : -.3; bar([u + e * (1 - k / 12), h(k), d(k)], [u - e * (1 - (k + 1) / 12), h(k + 1), d(k + 1)], .06, .06, NEAR) } }
    mast(-l, t.legs[0]); mast(r, t.legs[1]); const n = Math.max(4, Math.round((l + r) / 1.1))
    for (const w of [-.4, .4]) { bar([-l, y, w], [r, y, w], .11, .11, w < 0 ? ALWAYS : NEAR); bar([-l, y - .8, w], [r, y - .8, w], .11, .11, w > 0 ? ALWAYS : NEAR); for (let k = 0; k < n; k++) { const a = -l + (l + r) * k / n, b = -l + (l + r) * (k + 1) / n; bar([a, k % 2 ? y : y - .8, w], [b, k % 2 ? y - .8 : y, w], .055, .055, NEAR) } }
  } else { // MONOPOLE
    const wide = .4 + t.top * .014; bar([0, t.legs[0] - .3, 0], [0, t.top, 0], wide, wide * .5, ALWAYS, STEEL, ROUND)
  }
  if (t.kind === MAST || t.kind === MONOPOLE) { // antennas: arms[k] = height, how many upright panels round the mast, how many dishes
    for (const [y, panels, dishes] of t.arms) {
      const r = (t.kind === MAST ? t.waist * 1.3 : .35) + .45, turn = t.seed * .7
      for (let i = 0; i < panels; i++) { const a = turn + i / panels * Math.PI * 2, u = Math.cos(a) * r, w = Math.sin(a) * r; bar([u, y - 1.1, w], [u, y + 1, w], .3, .3, ALWAYS, WHITE, ROUND, 1600); bar([0, y + .6, 0], [u, y + .6, w], .07, .07, NEAR); bar([0, y - .7, 0], [u, y - .7, w], .07, .07, NEAR) }
      for (let i = 0; i < dishes; i++) { const a = turn + 1.1 + i * 2.2, u = Math.cos(a), w = Math.sin(a), q = r + .1, h = y - 2.4 - i * 2.1, d = 1.1 + .5 * ((t.seed >> i) & 1); bar([u * q, h, w * q], [u * (q + .55), h, w * (q + .55)], d, d, ALWAYS, WHITE, DRUM, 2600) }
    }
  }
}
