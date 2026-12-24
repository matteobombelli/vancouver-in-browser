import { DataArrayTexture, DataTexture, FloatType, LinearFilter, LinearMipmapLinearFilter, NearestFilter, RGBAFormat, SRGBColorSpace } from 'three'
/** The birds and other animals, one entry each, in the order of KINDS in pipeline/life/nature.py: how they are built, coloured and how they move. Metres, seconds; measures from handbooks, colours as seen on this coast in late September.
 *  A body is a row of 14 rings from the bill's (or nose's) tip to the tail's tip, each [forward, up, half width, half height] as the animal stands, feet at 0. From these the poses in flight and with the head down are worked out here; motion.ts mixes them. */
type Ring = [number, number, number, number]
/** Colours a texel: c = r g b (0-1, sRGB) and gloss; a = place along the body in rings, b = 0 on the back .. 1 on the belly. On a wing a = 0 at the shoulder .. 1 at its tip, b = 0 at the front edge .. 1 at the back. n = noise 0..1 */
type Coat = (page: 0 | 1 | 2 | 3, a: number, b: number, n: number) => void
interface Kind {
  name: string; rings: Ring[]; coats: Coat[]
  /** From the middle of the body to a wing's tip, spread; how far the front edge lies ahead of the shoulder and how deep the wing is, at 0, .25, .45 (the wrist), .75 and 1 of that; open slots between the last feathers 0..1; ring that the folded wings reach */
  wing?: { half: number; lead: number[]; deep: number[]; slots: number; to: number }
  /** place of the hip, half the distance of the feet, thickness, longest toe, colour; `hind` of a beast; trail: legs reach out behind in flight */
  leg: { x: number; y: number; gap: number; thick: number; toe: number; hex: number; hind?: number; trail?: number }
  /** beats a second, up and down (radians), share of the time gliding, angle of the wings then (at the shoulder, at the wrist), metres a second */
  flight?: { beat: number; up: number; down: number; glide: number; held: [number, number]; speed: number }
  /** pace, stride, seconds between two walks, jump of a hop (0 = walks), how far the head jerks, reach of a walk */
  walk: { pace: number; stride: number; every: number; hop: number; jerk: number; reach: number }
  /** head to the ground: length of a peck (s), share of the time, */ peck: [number, number]
  /** goes up by itself: times looked at an hour, chance each time, most rounds */ up: [number, number, number]
  /** how close one may come: it steps aside, it flies (m) */ shy: [number, number]
  eye: { at: number; side: number; size: number; hex: number }
  /** height of the water on it when it swims */ afloat: number
}
const c = new Float32Array(4)
const paint = (hex: number, k = 1, gloss = .3) => { if (k <= 0) return; k = Math.min(k, 1); c[0] += ((hex >> 16) / 255 - c[0]) * k; c[1] += ((hex >> 8 & 255) / 255 - c[1]) * k; c[2] += ((hex & 255) / 255 - c[2]) * k; c[3] += (gloss - c[3]) * k }
const shade = (k: number) => { c[0] *= k; c[1] *= k; c[2] *= k }
/** 0 below a, 1 above b */
const step = (a: number, b: number, x: number) => { const t = Math.min(Math.max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t) }
/** 1 between a and b, soft edges */
const from = (a: number, b: number, x: number, soft = .25) => step(a - soft, a + soft, x) * (1 - step(b - soft, b + soft, x))
/** Flight feathers: darker towards the back edge and the tip, each with a pale rim. The wing at rest shows them lengthwise. */
const feathers = (page: number, a: number, b: number, deep: number) => { const k = page === 3 ? b * 5 + a * 7 : a * 17, f = k - Math.floor(k); shade(1 - deep * step(.1, .9, f) * (page === 3 ? step(.25, .5, a) : step(.35, .55, b))) }

const bird = (scale: number, rings: Ring[]): Ring[] => rings.map(r => r.map(v => v * scale) as Ring)
const CROW: Ring[] = [[.212, .288, .002, .003], [.190, .296, .007, .009], [.160, .302, .013, .016], [.136, .307, .024, .026], [.106, .302, .028, .030], [.086, .284, .029, .033], [.070, .261, .037, .041], [.051, .237, .049, .051], [.025, .211, .059, .058], [-.025, .178, .063, .060], [-.075, .151, .050, .048], [-.120, .131, .034, .030], [-.155, .118, .024, .012], [-.262, .080, .036, .004]]
const GULL: Ring[] = [[.302, .343, .003, .006], [.276, .352, .008, .012], [.246, .358, .013, .017], [.216, .365, .029, .032], [.178, .362, .035, .038], [.152, .342, .036, .040], [.132, .312, .043, .047], [.108, .280, .057, .060], [.070, .248, .075, .073], [-.010, .224, .081, .077], [-.090, .208, .066, .060], [-.155, .202, .044, .038], [-.200, .202, .030, .016], [-.310, .197, .038, .005]]
const PIGEON: Ring[] = [[.130, .221, .0015, .002], [.122, .226, .003, .004], [.112, .230, .006, .0075], [.098, .236, .015, .0175], [.080, .234, .018, .020], [.070, .218, .020, .023], [.064, .196, .027, .030], [.056, .172, .038, .040], [.036, .146, .049, .049], [-.012, .122, .052, .049], [-.055, .106, .041, .037], [-.088, .096, .028, .023], [-.110, .090, .022, .010], [-.200, .066, .029, .004]]
const GOOSE: Ring[] = [[.362, 0.677, .008, .007], [.335, 0.689, .012, .013], [.305, 0.701, .016, .020], [.270, 0.715, .029, .033], [.228, 0.709, .033, .037], [.208, 0.650, .026, .030], [.205, 0.570, .028, .031], [.203, 0.480, .040, .046], [.180, 0.380, .088, .092], [.040, 0.327, .128, .120], [-.120, 0.303, .113, .100], [-.240, 0.297, .070, .062], [-.310, 0.299, .042, .026], [-.430, 0.287, .054, .007]]
const DUCK: Ring[] = [[.247, .298, .012, .003], [.224, .302, .013, .006], [.194, .308, .011, .013], [.166, .318, .023, .027], [.132, .318, .027, .031], [.118, .290, .025, .027], [.112, .260, .031, .033], [.100, .230, .046, .047], [.070, .200, .071, .065], [-.010, .180, .086, .070], [-.100, .174, .075, .058], [-.170, .180, .048, .038], [-.210, .188, .034, .018], [-.290, .202, .030, .005]]
const CORMORANT: Ring[] = [[.224, .626, .003, .006], [.195, .636, .006, .007], [.155, .641, .011, .014], [.125, .646, .022, .025], [.090, .642, .026, .028], [.068, .600, .023, .025], [.062, .540, .025, .027], [.060, .470, .036, .040], [.045, .395, .067, .067], [.005, .290, .081, .079], [-.050, .200, .067, .063], [-.090, .140, .044, .040], [-.115, .110, .030, .018], [-.200, .020, .034, .006]]
const HERON: Ring[] = [[.405, 1.052, .003, .004], [.330, 1.064, .008, .010], [.258, 1.075, .013, .016], [.225, 1.082, .023, .025], [.180, 1.085, .025, .025], [.150, 1.030, .020, .022], [.168, .920, .021, .023], [.152, .800, .030, .036], [.100, .692, .062, .068], [.000, .622, .087, .087], [-.110, .567, .071, .067], [-.200, .522, .042, .036], [-.250, .497, .030, .015], [-.350, .442, .034, .006]]
const EAGLE: Ring[] = [[.160, .698, .005, .013], [.160, .722, .014, .019], [.135, .736, .020, .024], [.105, .746, .038, .039], [.060, .741, .046, .045], [.040, .706, .048, .049], [.032, .661, .058, .060], [.028, .611, .082, .082], [.015, .541, .106, .102], [-.025, .421, .112, .107], [-.075, .311, .086, .081], [-.115, .236, .055, .048], [-.145, .191, .048, .022], [-.235, .040, .066, .008]]
const SQUIRREL: Ring[] = [[.135, .075, .004, .004], [.125, .080, .010, .010], [.105, .090, .017, .018], [.085, .095, .020, .021], [.062, .088, .020, .022], [.035, .078, .026, .032], [-.005, .075, .030, .036], [-.045, .075, .034, .040], [-.080, .072, .034, .040], [-.110, .062, .022, .026], [-.125, .060, .014, .014], [-.165, .100, .030, .022], [-.172, .172, .034, .024], [-.205, .228, .014, .010]]
const RACCOON: Ring[] = [[.330, .150, .008, .008], [.305, .162, .022, .022], [.270, .185, .048, .040], [.230, .198, .064, .053], [.185, .200, .060, .060], [.120, .205, .080, .085], [.030, .217, .097, .102], [-.070, .227, .107, .112], [-.160, .217, .102, .107], [-.225, .192, .070, .075], [-.260, .175, .042, .042], [-.330, .150, .045, .045], [-.420, .125, .042, .042], [-.500, .110, .012, .012]]
const COYOTE: Ring[] = [[.620, .600, .012, .012], [.550, .615, .025, .026], [.470, .640, .045, .045], [.420, .660, .056, .058], [.350, .630, .058, .070], [.220, .530, .080, .125], [.080, .490, .090, .135], [-.100, .490, .080, .115], [-.240, .500, .078, .110], [-.320, .490, .055, .075], [-.360, .460, .035, .038], [-.430, .370, .055, .055], [-.480, .270, .055, .052], [-.510, .170, .015, .015]]
const SEAL: Ring[] = [[.165, .120, .014, .014], [.148, .126, .036, .032], [.112, .142, .064, .055], [.060, .155, .086, .080], [.000, .140, .097, .095], [-.070, .085, .112, .110], [-.160, .000, .140, .130], [-.300, -.060, .170, .140], [-.500, -.080, .190, .150], [-.700, -.100, .180, .140], [-.900, -.150, .130, .100], [-1.050, -.200, .080, .060], [-1.150, -.220, .060, .040], [-1.300, -.240, .100, .010]]

const gull = (page: number, a: number, b: number, n: number) => {
  paint(0xf0f0ec, 1, .15)
  if (page === 0) { paint(0x9d9384, from(3.6, 6.6, a, .8) * step(.55, .85, n) * (1 - b) * .55); paint(0x8d969f, from(7.5, 11.3, a, .4) * (1 - step(.36, .46, b)), .2); paint(0xe6b531, 1 - step(1.9, 2.1, a), .6); paint(0xc8352a, from(.55, 1.05, a, .12) * step(.55, .7, b), .6) }
  else if (page === 2) paint(0xcfd4d8, step(.55, 1, b) * .7)
  else { paint(0x8a939c, 1 - step(.86, .92, b) * (page === 3 ? 1 - a : 1), .2); feathers(page, a, b, .14); paint(0x737b83, step(.72, .86, a), .2); paint(0xf0f0ec, step(.95, .97, a) + from(.86, .9, a, .015) * step(.4, .7, b)) }
}
const younggull = (page: number, a: number, b: number, n: number) => {
  paint(0x9c9080, 1, .12); paint(0x6f6457, step(.45, .75, n) * .75); paint(0xd6cdbd, step(.7, .95, 1 - n) * .8); if (page === 0) { paint(0xb8ad9d, (1 - step(5, 7, a)) * .5); paint(0x2a2623, 1 - step(1.9, 2.1, a), .5); paint(0x6a5f54, step(11.8, 12.4, a) * .7) } else { feathers(page, a, b, .25); paint(0x6d645a, step(.7, .9, a) * .8) }
}
const pigeon = (body: number, wing: number, bars: number, check: number, tail: number): Coat => (page, a, b, n) => {
  if (page === 0) { paint(body, 1, .2); paint(0x454c58, (1 - step(4.6, 5.2, a)) * (body === 0xe6e4de ? 0 : .85)); paint(0x3f6d58, from(5, 6.6, a, .4) * (.55 + .45 * Math.sin(b * 9)) * .9, .75); paint(0x6d4668, from(5.6, 7.4, a, .5) * (.5 - .5 * Math.sin(b * 9)) * .85, .75); paint(0xdcdfe0, from(10.2, 11.4, a, .3) * (1 - step(.4, .6, b)) * .8); paint(tail, step(11.6, 12, a)); paint(0x23262c, step(12.62, 12.72, a) * .9); paint(0x2b2a2c, 1 - step(1.8, 2, a), .4); paint(0xe8e6e2, from(1.75, 2.35, a, .15) * (1 - step(.4, .6, b))) }
  else if (page === 2) { paint(0xdadcde, 1, .1); paint(0x9aa0a6, step(.6, 1, b) * .8) }
  else {
    paint(wing, 1, .2); if (check) paint(0x34383f, step(.45, .55, n) * check)
    if (page === 3) for (const m of [.42, .62]) paint(0x24272d, bars * from(m, m + .085, a + b * .16, .015) * (1 - step(.86, .95, b))); else for (const m of [.5, .78]) paint(0x24272d, bars * from(m, m + .12, b, .02) * (1 - step(.42, .5, a)))
    paint(0x4b515a, step(.7, .85, a) * .8); feathers(page, a, b, .18)
  }
}
const goose = (page: number, a: number, b: number, n: number) => {
  if (page === 0) {
    paint(0x7a6a57, 1, .1); paint(0xb8aa94, from(7.2, 9, a, .5) * step(.35, .7, b)); paint(0x9c8d78, step(.45, .6, b) * .7); paint(0xc4b8a4, .45 * step(.55, .9, .5 + .5 * Math.sin(a * 21)) * step(7.6, 8.4, a) * (1 - step(10.8, 11.2, a)))
    paint(0xeeece6, step(10.5, 11, a) * step(.45, .6, b)); paint(0xeeece6, from(11.3, 12, a, .2) * .95); paint(0x1b1a1a, step(12, 12.2, a)); paint(0x191919, 1 - step(7.05, 7.3, a), .35); paint(0xf2f1ec, from(3.35, 4.35, a, .15) * step(.42, .52, b))
  } else if (page === 2) { paint(0x7d746a, 1, .1); paint(0x4a443f, step(.45, .8, b)) } else { paint(0x584b3b, 1, .1); paint(0x93866f, .4 * step(.55, .9, Math.sin((page === 3 ? a * 13 + b * 1.5 : b * 6) * 6.28) * .5 + .5)); paint(0x3f3730, step(.66, .8, a)); feathers(page, a, b, .25) }
  shade(.94 + .12 * n)
}
const drake = (page: number, a: number, b: number, n: number) => {
  if (page === 0) { paint(0xbdbbb5, 1, .15); paint(0x8b8378, from(7.8, 10.4, a, .5) * (1 - step(.25, .4, b))); paint(0x5a2f22, 1 - step(8, 8.4, a), .25); paint(0xefeeea, from(5.85, 6.25, a, .12)); paint(0x0f4d36, 1 - step(5.75, 5.9, a), .8); paint(0xb8a53a, 1 - step(1.85, 2.05, a), .5); paint(0x17181a, from(10.6, 12, a, .15)); paint(0xe9e7e1, step(12.05, 12.3, a)); shade(.93 + .14 * n) }
  else if (page === 2) { paint(0xdfddd7, 1, .1); paint(0xa09a91, step(.6, 1, b)) } else { paint(0x8a8379, 1, .15); feathers(page, a, b, .2); const s = page === 3 ? from(.5, .74, a, .02) * from(.2, .42, b, .04) : from(.6, .84, b, .02) * from(.12, .45, a, .02); paint(0xeceae4, (page === 3 ? from(.46, .78, a, .02) * from(.2, .42, b, .04) : from(.53, .93, b, .02) * from(.12, .45, a, .02))); paint(0x26367c, s, .8); paint(0x5b544c, step(.7, .85, a)) }
}
const hen = (page: number, a: number, b: number, n: number) => {
  paint(0x8d7352, 1, .1); paint(0x4c3a29, step(.42, .7, n) * .85); paint(0xc3aa82, step(.75, .95, 1 - n) * .7); if (page === 0) { paint(0xbfa784, from(2, 6, a, .5) * step(.3, .6, b) * .75); paint(0x46382b, from(2.3, 4.4, a, .3) * from(.25, .36, b, .05)); paint(0xb5762f, 1 - step(1.85, 2.05, a), .4); paint(0xa8906a, step(11.6, 12.4, a) * .7) }
  else if (page === 2) paint(0xd9d2c5, .8); else { feathers(page, a, b, .25); paint(0x26367c, page === 3 ? from(.52, .72, a, .02) * from(.22, .4, b, .04) : from(.6, .84, b, .02) * from(.12, .45, a, .02), .8); paint(0x574838, step(.7, .85, a)) }
}
export const KINDS: Kind[] = [
  { name: 'crow', rings: CROW, coats: [(page, a, b) => { paint(0x101116, 1, .32); if (page === 0) paint(0x0e0e11, 1 - step(1.8, 2.2, a), .5); else { feathers(page, a, b, .35); if (page !== 2) paint(0x20233a, .4 * (1 - b), .45) } }],
    wing: { half: .45, lead: [0, .018, .036, .006, -.05], deep: [.165, .175, .165, .135, .06], slots: .8, to: 12.75 }, leg: { x: -.03, y: .13, gap: .03, thick: .0042, toe: .042, hex: 0x1a1a1c }, flight: { beat: 3.9, up: .72, down: .5, glide: .12, held: [.12, -.05], speed: 10 },
    walk: { pace: .42, stride: .2, every: 6, hop: 0, jerk: .012, reach: 1.5 }, peck: [.55, .3], up: [20, .42, 2], shy: [3.2, 2.4], eye: { at: 3.15, side: .4, size: .0045, hex: 0x0a0908 }, afloat: 0 },
  { name: 'gull', rings: GULL, coats: [gull, gull, younggull], wing: { half: .68, lead: [0, .045, .07, -.005, -.14], deep: [.165, .165, .14, .09, .012], slots: 0, to: 13.35 }, leg: { x: -.005, y: .16, gap: .035, thick: .0055, toe: .055, hex: 0xd39a94 },
    flight: { beat: 2.7, up: .62, down: .42, glide: .55, held: [.2, -.2], speed: 9 }, walk: { pace: .4, stride: .24, every: 9, hop: 0, jerk: .012, reach: 1 }, peck: [.5, .1], up: [16, .35, 2], shy: [3.4, 2.4], eye: { at: 3.1, side: .38, size: .0055, hex: 0x2a221a }, afloat: .155 },
  { name: 'pigeon', rings: PIGEON, coats: [pigeon(0x8b929b, 0xa9afb5, 1, 0, 0x7f868f), pigeon(0x7f868f, 0x8d949c, .8, .75, 0x757c85), pigeon(0x3e434c, 0x3a3f47, 0, 0, 0x34383f), pigeon(0xe6e4de, 0xa98f80, .2, 0, 0xe0ded8)],
    wing: { half: .33, lead: [0, .02, .034, -.002, -.07], deep: [.115, .118, .105, .07, .01], slots: 0, to: 12.7 }, leg: { x: -.004, y: .085, gap: .022, thick: .0036, toe: .028, hex: 0xb0453b }, flight: { beat: 6.2, up: .95, down: .6, glide: .12, held: [.35, -.05], speed: 12 },
    walk: { pace: .36, stride: .13, every: 4, hop: 0, jerk: .016, reach: 1.2 }, peck: [.32, .5], up: [15, .4, 3], shy: [1.9, 1.25], eye: { at: 3.15, side: .4, size: .0032, hex: 0xb85a20 }, afloat: 0 },
  { name: 'goose', rings: GOOSE, coats: [goose], wing: { half: .8, lead: [0, .05, .075, .005, -.13], deep: [.27, .26, .225, .15, .035], slots: .2, to: 12.6 }, leg: { x: -.02, y: .225, gap: .07, thick: .0115, toe: .1, hex: 0x1d1c1b },
    flight: { beat: 3.6, up: .5, down: .42, glide: 0, held: [.05, -.05], speed: 15 }, walk: { pace: .32, stride: .36, every: 15, hop: 0, jerk: .02, reach: 1 }, peck: [5, .62], up: [6, .1, 1], shy: [2.6, 1.1], eye: { at: 3.05, side: .36, size: .0062, hex: 0x120e0b }, afloat: .25 },
  { name: 'mallard', rings: DUCK, coats: [drake], wing: { half: .45, lead: [0, .022, .036, -.004, -.075], deep: [.13, .128, .112, .072, .012], slots: 0, to: 11.9 }, leg: { x: -.02, y: .13, gap: .04, thick: .0055, toe: .05, hex: 0xd9772a },
    flight: { beat: 8, up: .62, down: .5, glide: .03, held: [.1, -.1], speed: 14 }, walk: { pace: .35, stride: .2, every: 8, hop: 0, jerk: .01, reach: 1 }, peck: [2.6, .3], up: [8, .12, 1], shy: [2.8, 1.8], eye: { at: 3.1, side: .38, size: .0045, hex: 0x120d08 }, afloat: .142 },
  { name: 'hen', rings: DUCK, coats: [hen], wing: { half: .44, lead: [0, .022, .036, -.004, -.075], deep: [.13, .128, .112, .072, .012], slots: 0, to: 11.9 }, leg: { x: -.02, y: .13, gap: .04, thick: .0055, toe: .05, hex: 0xc97a3a },
    flight: { beat: 8, up: .62, down: .5, glide: .03, held: [.1, -.1], speed: 14 }, walk: { pace: .35, stride: .2, every: 8, hop: 0, jerk: .01, reach: 1 }, peck: [2.6, .3], up: [8, .12, 1], shy: [2.8, 1.8], eye: { at: 3.1, side: .38, size: .0045, hex: 0x120d08 }, afloat: .142 },
  { name: 'cormorant', rings: CORMORANT, coats: [(page, a, b, n) => { paint(0x23221f, 1, .4); if (page === 0) { paint(0x8b8578, 1 - step(1.7, 2, a), .3); paint(0xdb8a28, from(1.6, 3.1, a, .2) * step(.45, .6, b), .4) } else { paint(0x3a3528, .5 * step(.4, .8, n), .5); feathers(page, a, b, .4) } }],
    wing: { half: .65, lead: [0, .03, .05, .002, -.09], deep: [.19, .185, .165, .115, .035], slots: .2, to: 11.7 }, leg: { x: -.03, y: .15, gap: .04, thick: .008, toe: .07, hex: 0x1b1a19 }, flight: { beat: 4.6, up: .42, down: .4, glide: .06, held: [.05, -.05], speed: 15 },
    walk: { pace: .2, stride: .2, every: 30, hop: 0, jerk: 0, reach: .2 }, peck: [.6, .02], up: [6, .2, 1], shy: [0, 4], eye: { at: 3, side: .4, size: .0045, hex: 0x1f7a66 }, afloat: .34 },
  { name: 'heron', rings: HERON, coats: [(page, a, b, n) => { paint(0x55616d, 1, .12); if (page === 0) { paint(0xa8a7a2, step(.6, .85, b) * step(7.4, 8.4, a) * .5); paint(0x85796f, from(4.6, 7.4, a, .4) * .9); paint(0xdcdad4, from(5, 7.6, a, .4) * step(.78, .92, b)); paint(0x2c2d30, from(5.2, 7.8, a, .3) * step(.8, .95, b) * step(.45, .7, n)); paint(0xf1f0ec, 1 - step(4.4, 4.9, a)); paint(0x1d1e21, from(2.7, 4.6, a, .2) * from(.14, .36, b, .05)); paint(0xcfa23a, 1 - step(1.9, 2.1, a), .4) } else { paint(0x262c35, page === 3 ? step(.6, .9, a) + step(.75, .95, 1 - b) * .4 : step(.42, .55, b) + step(.6, .75, a)); feathers(page, a, b, .2) } }],
    wing: { half: .94, lead: [0, .05, .07, .02, -.08], deep: [.32, .32, .29, .22, .08], slots: .5, to: 12.5 }, leg: { x: -.03, y: .56, gap: .035, thick: .0075, toe: .1, hex: 0x6f6650, trail: 1 }, flight: { beat: 2.1, up: .5, down: .5, glide: .1, held: [.12, -.18], speed: 9 },
    walk: { pace: .2, stride: .5, every: 40, hop: 0, jerk: 0, reach: .1 }, peck: [.8, .06], up: [6, .22, 1], shy: [0, 7], eye: { at: 3, side: .4, size: .0065, hex: 0xe2c04a }, afloat: 0 },
  { name: 'eagle', rings: EAGLE, coats: [(page, a, b, n) => { paint(0x3d2c20, 1, .15); paint(0x57412f, step(.5, .8, n) * .5); if (page === 0) { paint(0xf0eee6, 1 - step(5.7, 6.1, a)); paint(0xf0eee6, step(11.7, 12, a)); paint(0xe9b32c, 1 - step(1.95, 2.15, a), .5) } else feathers(page, a, b, .4) }],
    wing: { half: 1.05, lead: [0, .05, .075, .06, 0], deep: [.36, .37, .35, .3, .2], slots: 1, to: 12.4 }, leg: { x: -.06, y: .25, gap: .06, thick: .014, toe: .09, hex: 0xddaa2a }, flight: { beat: 2.4, up: .42, down: .38, glide: .95, held: [.03, .02], speed: 11 },
    walk: { pace: .2, stride: .3, every: 40, hop: 0, jerk: 0, reach: .1 }, peck: [.8, .02], up: [6, .1, 1], shy: [0, 20], eye: { at: 3, side: .38, size: .008, hex: 0xe8d27a }, afloat: 0 },
  { name: 'hawk', rings: bird(.6, EAGLE), coats: [(page, a, b, n) => { paint(0x6a4f38, 1, .12); paint(0x47331f, step(.5, .8, n) * .6); if (page === 0) { paint(0xe6dccb, step(.5, .62, b) * step(6, 7, a)); paint(0x5d432c, from(9, 10, a, .3) * step(.5, .62, b) * step(.4, .7, n)); paint(0xb8623a, step(11.6, 12, a)); paint(0x2c2622, 1 - step(1.7, 2, a), .4) } else if (page === 2) { paint(0xddd3c2, .9); paint(0x5b4632, step(.86, .95, b) + step(.9, 1, a) + (1 - step(.06, .14, b)) * (1 - step(.45, .6, a))); shade(1 - .18 * step(.4, .7, Math.sin(b * 40) * .5 + .5) * step(.4, .5, b)) } else feathers(page, a, b, .35) }],
    wing: { half: .62, lead: [0, .03, .045, .03, -.01], deep: [.235, .24, .22, .18, .1], slots: .8, to: 12.5 }, leg: { x: -.035, y: .15, gap: .035, thick: .008, toe: .05, hex: 0xd9b13a }, flight: { beat: 3, up: .42, down: .38, glide: .93, held: [.13, .02], speed: 9.5 },
    walk: { pace: .2, stride: .3, every: 40, hop: 0, jerk: 0, reach: .1 }, peck: [.8, .02], up: [6, .1, 1], shy: [0, 20], eye: { at: 3, side: .38, size: .005, hex: 0x5a3a1c }, afloat: 0 },
  { name: 'starling', rings: bird(.47, CROW).map((r, i) => i === 13 ? [-.098, .042, .015, .002] : r) as Ring[], coats: [(page, a, b, n) => { paint(0x23242b, 1, .6); paint(0x2c4a45, .4 * step(.4, .9, Math.sin(a * 3) * .5 + .5), .75); if (page === 0) { paint(0xcfc4a6, step(.66, .74, n) * step(3, 4, a) * .85); paint(0x3a3631, 1 - step(1.8, 2.1, a)) } else { paint(0x5a4d3d, .5 * step(.55, .8, b)); feathers(page, a, b, .35) } }],
    wing: { half: .19, lead: [0, .009, .014, -.006, -.042], deep: [.076, .074, .062, .037, .005], slots: 0, to: 12.4 }, leg: { x: -.014, y: .061, gap: .013, thick: .0022, toe: .02, hex: 0x8a4a35 }, flight: { beat: 9, up: .8, down: .55, glide: .3, held: [.1, -.1], speed: 13 },
    walk: { pace: .4, stride: .09, every: 3, hop: 0, jerk: .004, reach: .8 }, peck: [.3, .55], up: [30, .5, 1], shy: [3, 3], eye: { at: 3.15, side: .4, size: .0022, hex: 0x0b0a09 }, afloat: 0 },
  { name: 'sparrow', rings: bird(.33, CROW).map((r, i) => i < 3 ? [[.0595, .054, .047][i], r[1] - .002, r[2] * 1.2, r[3] * 1.2] : i < 6 ? [r[0], r[1] - .004, r[2] * 1.25, r[3] * 1.25] : r) as Ring[], coats: [(page, a, b, n) => { paint(0x8a6440, 1, .1); paint(0x33261c, step(.55, .72, n) * .8); if (page === 0) { paint(0xb9b1a5, step(.42, .58, b)); paint(0x7f7c78, (1 - step(4.4, 5, a)) * (1 - step(.2, .3, b))); paint(0x2b2521, from(2.2, 7, a, .4) * step(.8, .9, b)); paint(0x3a3430, 1 - step(1.8, 2.1, a)) } else if (page === 2) paint(0xb8afa2, .85); else { feathers(page, a, b, .3); paint(0xe6dfd2, page === 3 ? from(.24, .29, a, .015) : from(.42, .5, b, .02) * (1 - step(.45, .5, a))) } }],
    wing: { half: .118, lead: [0, .006, .008, -.002, -.02], deep: [.055, .053, .046, .031, .009], slots: 0, to: 12.2 }, leg: { x: -.01, y: .043, gap: .01, thick: .0016, toe: .013, hex: 0x9a7160 }, flight: { beat: 11, up: .9, down: .6, glide: .35, held: [-.5, -.5], speed: 8 },
    walk: { pace: .5, stride: .08, every: 2, hop: .03, jerk: 0, reach: .5 }, peck: [.25, .5], up: [40, .5, 1], shy: [2.2, 2.6], eye: { at: 3.15, side: .4, size: .0017, hex: 0x0b0a09 }, afloat: 0 },
  { name: 'swallow', rings: bird(.36, CROW).map((r, i) => i < 3 ? [[.062, .058, .053][i], r[1], r[2], r[3]] : i === 13 ? [-.112, .029, .014, .001] : r) as Ring[], coats: [(page, a, b) => { paint(0x1f2c4f, 1, .4); if (page === 0) { paint(0xd9b48f, step(.5, .62, b)); paint(0x9a4a2c, (1 - step(5.4, 6, a)) * step(.45, .6, b)); paint(0x201f22, 1 - step(1.8, 2.1, a)) } else if (page === 2) { paint(0xcdb79c, 1 - step(.4, .55, b)); paint(0x3a3d45, step(.4, .55, b)) } }],
    wing: { half: .165, lead: [0, .01, .012, -.012, -.065], deep: [.046, .044, .037, .022, .003], slots: 0, to: 13.2 }, leg: { x: -.01, y: .045, gap: .008, thick: .001, toe: .006, hex: 0x2a2522 }, flight: { beat: 5.2, up: .8, down: .6, glide: .4, held: [.05, -.25], speed: 9.5 },
    walk: { pace: .1, stride: .05, every: 9, hop: 0, jerk: 0, reach: .1 }, peck: [.3, 0], up: [10, 0, 1], shy: [0, 3], eye: { at: 3.15, side: .4, size: .0016, hex: 0x0b0a09 }, afloat: 0 },
  { name: 'snowgoose', rings: bird(.82, GOOSE), coats: [(page, a, b, n) => { paint(0xf3f2ee, 1, .12); if (page === 0) { paint(0xd98a86, 1 - step(1.9, 2.1, a), .4); paint(0xc9a678, (1 - step(4, 5.4, a)) * step(2, 2.4, a) * .3 * n) } else { paint(0x1c1b1c, step(.68, .74, a)); feathers(page, a, b, .1) } }],
    wing: { half: .72, lead: [0, .045, .065, 0, -.115], deep: [.23, .225, .195, .13, .03], slots: .2, to: 12.8 }, leg: { x: -.016, y: .185, gap: .055, thick: .0095, toe: .08, hex: 0xc9736c }, flight: { beat: 3.9, up: .5, down: .42, glide: 0, held: [.05, -.05], speed: 15 },
    walk: { pace: .32, stride: .3, every: 13, hop: 0, jerk: .018, reach: .9 }, peck: [4, .65], up: [6, .25, 2], shy: [8, 9], eye: { at: 3.05, side: .36, size: .005, hex: 0x120e0b }, afloat: .205 },
  { name: 'seal', rings: SEAL, coats: [(page, a, b, n) => { paint(0x77736b, 1, .75); paint(0x3a3834, step(.5, .72, n) * .75, .8); paint(0xa39e93, step(.5, .8, b) * .6, .7); if (page === 0) { paint(0x1d1b1a, 1 - step(.3, .7, a), .8); paint(0xb1aca0, from(.6, 1.5, a, .3) * step(.4, .6, b) * .6) } }],
    leg: { x: 0, y: 0, gap: 0, thick: 0, toe: 0, hex: 0 }, walk: { pace: .2, stride: 1, every: 30, hop: 0, jerk: 0, reach: 3 }, peck: [1, 0], up: [10, 0, 1], shy: [0, 0], eye: { at: 2.35, side: .36, size: .017, hex: 0x0b0a0a }, afloat: 0 },
  { name: 'squirrel', rings: SQUIRREL, coats: [(page, a, b, n) => { paint(0x807a70, 1, .05); paint(0x5a5248, step(.4, .8, n) * .6); if (page === 0) { paint(0xeae6dc, step(.68, .8, b) * (1 - step(9.5, 10.2, a))); paint(0x8a6a48, (1 - step(3.4, 5, a)) * .35); paint(0xb5b0a6, step(10.4, 11, a) * step(.45, .75, 1 - n) * .7) } }, (_p, _a, _b, n) => { paint(0x1d1917, 1, .15); paint(0x33291f, step(.55, .85, n) * .6) }],
    leg: { x: .03, y: .06, gap: .02, thick: .0065, toe: .014, hex: 0x5a5148, hind: -.075 }, walk: { pace: 1.9, stride: .3, every: 3.2, hop: .045, jerk: 0, reach: 3 }, peck: [1.4, .35], up: [10, 0, 1], shy: [4.5, 0], eye: { at: 2.45, side: .36, size: .0042, hex: 0x0a0808 }, afloat: 0 },
  { name: 'raccoon', rings: RACCOON, coats: [(page, a, b, n) => { paint(0x77716a, 1, .05); paint(0x3c3731, step(.42, .75, n) * .7); if (page === 0) { paint(0xddd7cb, from(1.1, 3.9, a, .2) * .85); paint(0x191614, from(1.95, 3, a, .16) * from(.28, .56, b, .05)); paint(0x1b1817, 1 - step(.4, .8, a), .6); paint(0x1f1b18, step(10.2, 10.4, a) * step(.1, .4, Math.sin(a * 11))) } }],
    leg: { x: .12, y: .17, gap: .06, thick: .021, toe: .045, hex: 0x2c2723, hind: -.17 }, walk: { pace: .75, stride: .42, every: 9, hop: 0, jerk: 0, reach: 3 }, peck: [1.2, .3], up: [10, 0, 1], shy: [0, 0], eye: { at: 2.35, side: .36, size: .009, hex: 0x0a0808 }, afloat: 0 },
  { name: 'coyote', rings: COYOTE, coats: [(page, a, b, n) => { paint(0x9d8a6d, 1, .05); paint(0x55493c, step(.45, .8, n) * .7 * (1 - b)); if (page === 0) { paint(0xe3dac8, step(.6, .82, b) * .85); paint(0xa8743f, (1 - step(3.2, 4, a)) * (1 - b) * .7); paint(0x191614, 1 - step(.3, .6, a), .6); paint(0x231d19, step(12.3, 12.8, a)) } }],
    leg: { x: .21, y: .46, gap: .07, thick: .024, toe: .07, hex: 0xa88a62, hind: -.25 }, walk: { pace: 1.9, stride: .95, every: 9, hop: 0, jerk: 0, reach: 3 }, peck: [1.2, .3], up: [10, 0, 1], shy: [0, 0], eye: { at: 2.4, side: .34, size: .0095, hex: 0xb98a34 }, afloat: 0 },
]
export const RINGS = 14, ROWS = 4, WIDE = 48, HIGH = 24
const BOW = 8 // the ring round which neck and head go down

/** Body stretched out level, as in flight; of a beast that sits up: the squirrel on its haunches. */
function stretched(k: Kind): Ring[] {
  if (k.name === 'squirrel') return ([[.062, .150], [.055, .158], [.038, .172], [.020, .178], [.004, .164], [-.002, .134], [-.008, .100], [-.014, .066], [-.018, .040], [-.045, .026], [-.060, .026], [-.088, .062], [-.086, .142], [-.118, .196]] as const).map(([x, y], i) => [x, y, k.rings[i][2], k.rings[i][3]])
  if (!k.wing) return k.rings
  const r = k.rings, mid = r[9][1], out: Ring[] = r.map(q => [...q]), heron = k.name === 'heron'; let x = r[9][0]
  for (let i = 8; i >= 0; i--) { x += Math.hypot(r[i][0] - r[i + 1][0], r[i][1] - r[i + 1][1]) * (i < 8 && i > 3 ? heron ? .3 : k.name === 'goose' || k.name === 'snowgoose' || k.name === 'cormorant' ? .92 : .7 : 1); out[i][0] = x; out[i][1] = mid + (heron ? [.02, .025, .03, .035, .035, .0, -.035, -.03, 0][i] : (i < 7 ? .06 : .02) * r[9][3]) }
  x = r[9][0]; for (let i = 10; i < 14; i++) { x -= Math.hypot(r[i][0] - r[i - 1][0], r[i][1] - r[i - 1][1]); out[i][0] = x; out[i][1] = mid + .12 * r[9][3] * (i - 9) / 2 }
  out[13][2] = r[13][2] * (k.wing.slots > .7 ? 2.2 : 1.6); return out
}
/** Head at the ground: the body tips, the neck bends down until the bill touches. */
function bowed(k: Kind): Ring[] {
  const r = k.rings, turn = (p: number[], o: number[], a: number) => [o[0] + (p[0] - o[0]) * Math.cos(a) - (p[1] - o[1]) * Math.sin(a), o[1] + (p[0] - o[0]) * Math.sin(a) + (p[1] - o[1]) * Math.cos(a)]
  const at = (neck: number) => { const tip = -(k.wing ? k.name === 'heron' || k.name.endsWith('goose') ? .22 : .5 : .12), hip = r[10], q = r.map((p, i) => i <= 12 || k.wing ? turn(p, hip, tip) : [p[0], p[1]]), o = q[BOW]; for (let i = 0; i < BOW; i++) q[i] = turn(q[i], o, neck * (i < 6 ? 1 : (BOW - i) / 3)); const nape = q[4]; for (let i = 0; i < 4; i++) q[i] = turn(q[i], nape, -1.25 - tip - neck); return q } // the bill points down and a little forward
  let lo = -2.6, hi = 0; for (let n = 0; n < 24; n++) { const m = (lo + hi) / 2; if (at(m)[0][1] < .006) lo = m; else hi = m }
  return at(hi).map((p, i) => [p[0], p[1], r[i][2], r[i][3]])
}
const lin = (v: number) => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, rgb = (hex: number) => [lin((hex >> 16) / 255), lin((hex >> 8 & 255) / 255), lin((hex & 255) / 255)]
/** Beats, steps ... so many an hour, whole: the clock wraps after one. */
export const hourly = (seconds: number) => Math.max(1, Math.round(3600 / seconds))
/** First page of each kind's coats, and how many coats. */
export const COATS = KINDS.map((_, i) => ({ first: KINDS.slice(0, i).reduce((n, k) => n + k.coats.length, 0), many: KINDS[i].coats.length }))
/** Everything the shader wants to know of a kind: ROWS rows of RINGS texels. 0 standing, 1 stretched, 2 head down, 3 numbers (see NUMBERS in motion.ts). */
export function builds() {
  const d = new Float32Array(RINGS * ROWS * KINDS.length * 4), put = (k: number, row: number, i: number, v: number[]) => d.set(v, ((k * ROWS + row) * RINGS + i) * 4)
  KINDS.forEach((k, n) => {
    const w = k.wing, f = k.flight, l = k.leg, a = stretched(k), b = bowed(k); for (let i = 0; i < RINGS; i++) { put(n, 0, i, k.rings[i]); put(n, 1, i, a[i]); put(n, 2, i, b[i]) }
    if (w) for (let i = 0; i < 5; i++) put(n, 3, i, [w.lead[i], w.deep[i], w.half, w.to])
    put(n, 3, 5, [l.x, l.y, l.gap, l.thick]); put(n, 3, 6, [...rgb(l.hex), l.toe]); put(n, 3, 7, [l.hind ?? 0, l.trail ?? 0, w?.slots ?? 0, k.afloat])
    put(n, 3, 8, f ? [hourly(1 / f.beat), f.up, f.down, f.glide] : [1, 0, 0, 0]); put(n, 3, 9, [f?.held[0] ?? 0, f?.held[1] ?? 0, f?.speed ?? 5, k.walk.jerk]); put(n, 3, 10, [k.walk.pace, k.walk.stride, hourly(k.walk.every), k.walk.hop])
    put(n, 3, 11, [k.peck[0], k.peck[1], k.walk.reach, k.shy[0]]); put(n, 3, 12, [k.eye.at, k.eye.side, k.eye.size, k.up[0]]); put(n, 3, 13, [...rgb(k.eye.hex), k.up[1] + 2 * k.up[2]])
  })
  const t = new DataTexture(d, RINGS, ROWS * KINDS.length, RGBAFormat, FloatType); t.minFilter = t.magFilter = NearestFilter; t.needsUpdate = true; return t
}
/** Feather by feather colour: four pages a coat (body, wing from above, from below, folded). Painted here, not an image. */
export function coats() {
  const all = KINDS.flatMap(k => k.coats), d = new Uint8Array(WIDE * HIGH * 4 * all.length * 4), noise = new Float32Array(WIDE * HIGH); let s = 7; for (let i = 0; i < noise.length; i++) { s = Math.imul(s, 48271) >>> 1; noise[i] = (s & 0xffff) / 65535 }
  let o = 0
  for (const coat of all) for (const page of [0, 1, 2, 3] as const) for (let y = 0; y < HIGH; y++) for (let x = 0; x < WIDE; x++) {
    const u = x / (WIDE - 1), v = y / (HIGH - 1); c.fill(0); coat(page, page ? u : u * (RINGS - 1), v, (noise[y * WIDE + x] + noise[y * WIDE + (x + 1) % WIDE]) / 2)
    for (let i = 0; i < 4; i++) d[o++] = Math.min(Math.max(c[i], 0), 1) * 255
  }
  const t = new DataArrayTexture(d, WIDE, HIGH, all.length * 4); t.format = RGBAFormat; t.colorSpace = SRGBColorSpace; t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t
}
/** How much each minds rain, wind and fog: 1 = none is about in a downpour. */
export const MINDS: Record<string, number> = { crow: .4, gull: .75, pigeon: .7, eagle: 1, hawk: 1, starling: 1, sparrow: 1, swallow: 1, squirrel: 1, raccoon: .5, coyote: .3 }
