// Where the sun is over Vancouver on 22 September, and what the sky and the lights look like at each sun height.
import { Color, MathUtils, SRGBColorSpace, Vector3 } from 'three'
const D = Math.PI / 180, LAT = 49.28 * D, DEC = .2 * D
// solar noon on the PDT clock: 12 h + (123.12 - 105) degrees west of the zone meridian - 7 min equation of time
const NOON = 13.086

/** Sets `out` to the unit vector towards the sun (+x east, +z south) and returns its height in degrees. */
export function sunAt(hour: number, out: Vector3) {
  const H = (hour - NOON) * 15 * D, c = Math.cos(DEC)
  const up = Math.sin(LAT) * Math.sin(DEC) + Math.cos(LAT) * c * Math.cos(H)
  out.set(-c * Math.sin(H), up, -(Math.cos(LAT) * Math.sin(DEC) - Math.sin(LAT) * c * Math.cos(H))).normalize()
  return Math.asin(up) / D
}
/** Towards a point `az` degrees clockwise from north, `el` degrees up. */
export const aim = (az: number, el: number, out: Vector3) =>
  out.set(Math.sin(az * D) * Math.cos(el * D), Math.sin(el * D), -Math.cos(az * D) * Math.cos(el * D))
/** The moon is invented: it rises in the east-south-east and crosses the south during the night. */
export function moonAt(hour: number, out: Vector3) {
  const t = ((hour - 19 + 24) % 24) / 12
  return aim(105 + 150 * t, 17 + 20 * Math.sin(Math.PI * Math.min(t, 1)), out)
}

// sun height, then: zenith, horizon, glow (the horizon under the sun), glow amount, halo, sun colour, sun strength, hemisphere sky, ground, strength
// sky colours are display (sRGB) values
type Row = [number, number, number, number, number, number, number, number, number, number, number]
const ROWS: Row[] = [
  [-18, 0x070b17, 0x131c30, 0x131c30, 0,   0,   0xff6a28, 0,   0x6c7699, 0x46423f, .7],
  [-9,  0x0e1a3a, 0x25355a, 0x4a3a58, .5,  0,   0xff6a28, 0,   0x707ca4, 0x4a4444, .74],
  [-5,  0x1c3262, 0x52648e, 0xc4694c, .85, .25, 0xff6a28, 0,   0x7e8bb4, 0x544a48, .95],
  [-1.5,0x30528a, 0x8690aa, 0xf88c4c, .95, .8,  0xff6e2c, 0,   0x95a0cc, 0x6c5a52, 1.2],
  [0,   0x375c92, 0x949db1, 0xff9c52, .95, 1,   0xff762e, 0,   0x969fc6, 0x766056, 1.6],
  [2,   0x3d649c, 0xa4aaba, 0xffae62, .9,  1,   0xff8a3c, 6,   0x8a92b0, 0x8a7054, 1.8],
  [6,   0x4672aa, 0xb3bfcd, 0xffc884, .75, 1,   0xffa95c, 9.2, 0x74809c, 0xa08664, 1.6],
  [12,  0x4b7ab5, 0xbacbda, 0xf4dcb8, .4,  1,   0xffc88c, 9.8, 0x747a94, 0xae9274, 1.2],
  [25,  0x4a7fbe, 0xbdd0e0, 0xd8dee0, 0,   1,   0xffe0ba, 9.4, 0x727791, 0xb29a80, .94],
  [34,  0x467cbe, 0xbdd0e0, 0xd8dee0, 0,   1,   0xffead0, 9,  0x727791, 0xb29b84, .88],
  [41,  0x447abd, 0xbdd1e3, 0xd8dee0, 0,   1,   0xffeedc, 8.8, 0x727791, 0xb29b84, .88],
]
/** The sky is drawn darker than it is beside a sunlit wall; mirrors, windows and water show it this many times brighter by day. */
export const bright = (night: number) => 1.5 - .5 * night
const rgb = (hex: number) => new Vector3((hex >> 16) / 255, (hex >> 8 & 255) / 255, (hex & 255) / 255)
const SKY = ROWS.map(r => [rgb(r[1]), rgb(r[2]), rgb(r[3])])
const other = new Color()
export const look = {
  zenith: new Vector3(), horizon: new Vector3(), glow: new Vector3(), glowAmount: 0, halo: 0,
  sun: new Color(), sunStrength: 0, hemiSky: new Color(), hemiGround: new Color(), hemiStrength: 0, /** share of the sun or moon that cloud and fog take */ lost: 0, /** how closed the ceiling is */ over: 0,
}
/** Fills `look` for a sun height in degrees. */
export function lookAt(el: number) {
  let i = 0; look.lost = look.over = 0
  while (i < ROWS.length - 2 && el > ROWS[i + 1][0]) i++
  const a = ROWS[i], b = ROWS[i + 1], t = MathUtils.clamp((el - a[0]) / (b[0] - a[0]), 0, 1), n = (k: number) => a[k] + (b[k] - a[k]) * t
  look.zenith.lerpVectors(SKY[i][0], SKY[i + 1][0], t); look.horizon.lerpVectors(SKY[i][1], SKY[i + 1][1], t); look.glow.lerpVectors(SKY[i][2], SKY[i + 1][2], t)
  look.glowAmount = n(4); look.halo = n(5); look.sunStrength = n(7); look.hemiStrength = n(10)
  look.sun.setHex(a[6]).lerp(other.setHex(b[6]), t)
  look.hemiSky.setHex(a[8]).lerp(other.setHex(b[8]), t); look.hemiGround.setHex(a[9]).lerp(other.setHex(b[9]), t)
}
/** Cloud over what lookAt() has set: `over` 0..1 = how closed the ceiling is, `thick` 0..1 = how much rain or snow it holds, `veil` 0..1 = share of the sun that fog takes on its way down here.
 *  white 0..1 = snow on the ground, which throws the light back up.
 *  The sun goes, and a softer, cooler light comes from everywhere instead. */
export function cloudOver(over: number, thick: number, veil: number, white = 0) {
  look.over = over; const lost = look.lost = 1 - (1 - MathUtils.smoothstep(over, 0, .85)) * (1 - veil), grey = .3 * look.horizon.x + .6 * look.horizon.y + .1 * look.horizon.z, mean = .3 * look.zenith.x + .6 * look.zenith.y + .1 * look.zenith.z
  const dim = (1 - .3 * thick) * (1 + .14 * (1 - thick) * MathUtils.clamp(look.sunStrength / 9, 0, 1)), low = MathUtils.lerp(grey, mean, .12) * dim, high = MathUtils.lerp(grey, mean, .3) * dim * (1 - .08 * thick), cool = Math.min(look.glowAmount, 1) * .07 // dusk under cloud is blue, not red
  look.horizon.lerp(tone.set(low * (.985 - cool), low * 1.0, low * (1.022 + cool)), over); look.zenith.lerp(tone.set(high * (.97 - cool), high * 1.0, high * (1.04 + cool)), over)
  look.glowAmount *= 1 - over; look.halo *= 1 - .92 * over; const sunny = look.sunStrength / 9; look.sunStrength *= 1 - lost
  // what the ground threw back was mostly the sun's
  const day = MathUtils.clamp(sunny, 0, 1), k = lost * (1 - .35 * thick * over)
  for (const c of [look.hemiSky, look.hemiGround]) { const l = .3 * c.r + .6 * c.g + .1 * c.b; c.lerp(other.setRGB(l * .97, l, l * 1.07), over * (1 - day) * .75) }
  look.hemiSky.lerp(other.setRGB(.62, .645, .68, SRGBColorSpace), lost * day); look.hemiGround.lerp(other.setRGB(.47, .46, .45, SRGBColorSpace), lost * day); look.hemiStrength *= 1 + (1.25 * k - .12 * lost + .22 * white) * day; look.hemiGround.lerp(other.setRGB(.86, .87, .9, SRGBColorSpace), .7 * white)
}
const tone = new Vector3()
/** A display colour as linear values. */
export function linear(display: Vector3, out: Vector3) {
  other.setRGB(display.x, display.y, display.z, SRGBColorSpace)
  return out.set(other.r, other.g, other.b)
}
