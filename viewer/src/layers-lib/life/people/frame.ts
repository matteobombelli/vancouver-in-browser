/** The skeleton, and the builds every body is mixed from. No three.js here: the sculpting runs in a worker, the shaders get the same numbers as constants. */
/** Bones. A vertex names one joint and says how far it follows that joint's bone rather than the bone's parent (0..1). Everyone hangs straight down at rest, palms to the thighs, facing -z; left is -x. */
export const J = {
  root: 0, pelvis: 1, spine: 2, chest: 3, neck: 4, head: 5, thighL: 6, shinL: 7, footL: 8, toeL: 9, thighR: 10, shinR: 11, footR: 12, toeR: 13,
  armL: 14, foreL: 15, lowL: 16, handL: 17, fingL: 18, tipL: 19, thumbL: 20, armR: 21, foreR: 22, lowR: 23, handR: 24, fingR: 25, tipR: 26, thumbR: 27,
  /** cloth that hangs over both legs: follows the foremost and the hindmost thigh; the shader treats it apart */ skirtF: 28, skirtB: 29, /** things they have with them */ gearA: 30, gearB: 31,
} as const
export const BONES = 32, PARENT = [0, 0, 1, 2, 3, 4, 1, 6, 7, 8, 1, 10, 11, 12, 3, 14, 15, 16, 17, 18, 17, 3, 21, 22, 23, 24, 25, 24, 1, 1, 0, 0]
/** Dogs use the same places for other bones. */
export const D = { root: 0, rump: 1, chest: 2, neck: 3, head: 4, jaw: 5, tail: 6, tip: 7, armL: 8, foreL: 9, pawL: 10, armR: 11, foreR: 12, pawR: 13, thighL: 14, shinL: 15, hockL: 16, thighR: 17, shinR: 18, hockR: 19 } as const
export const DOG_PARENT = [0, 0, 1, 2, 3, 4, 1, 6, 2, 8, 9, 2, 11, 12, 1, 14, 15, 1, 17, 18]
/** One build. All in metres at its own full height `tall`. The torso is known by its cross-sections at eleven landmarks, so that clothes fit every build. */
export interface Build {
  tall: number; hipX: number; hip: number; knee: number; ankle: number; ball: number; waist: number; chest: number; neck: number; head: number; headZ: number
  armX: number; arm: number; upper: number; fore: number; hand: number; foot: number; /** thickness of arms and legs against a slim man's */ limb: number; calf: number; bust: number
  /** 0 crotch, 1 hips, 2 belt, 3 waist, 4 ribs, 5 chest, 6 armpits, 7 shoulders, 8 slope to the neck, 9 neck, 10 under the jaw: height, half width, depth in front, depth behind */ trunk: [number, number, number, number][]
}
const T = (s: string) => s.split('|').map(r => r.trim().split(/\s+/).map(Number) as [number, number, number, number])
const man: Build = { tall: 1.76, hipX: .088, hip: .925, knee: .49, ankle: .085, ball: .128, waist: 1.06, chest: 1.2, neck: 1.475, head: 1.565, headZ: .012, armX: .178, arm: 1.398, upper: .292, fore: .252, hand: .19, foot: .275, limb: 1, calf: 1, bust: 0,
  trunk: T('.8 .158 .088 .108|.89 .174 .098 .128|.99 .166 .103 .108|1.08 .156 .106 .095|1.19 .161 .112 .1|1.285 .17 .119 .11|1.355 .175 .108 .118|1.425 .167 .076 .1|1.462 .112 .05 .083|1.49 .069 .046 .07|1.535 .06 .047 .066') }
const manFat: Build = { ...man, limb: 1.24, calf: 1.16, armX: .19, trunk: T('.8 .182 .106 .124|.89 .202 .132 .15|.99 .205 .172 .132|1.08 .2 .186 .118|1.19 .194 .168 .118|1.285 .192 .148 .126|1.355 .192 .122 .132|1.425 .177 .084 .11|1.462 .122 .057 .093|1.49 .08 .056 .08|1.535 .071 .058 .074') }
const woman: Build = { tall: 1.64, hipX: .084, hip: .865, knee: .457, ankle: .079, ball: .112, waist: .99, chest: 1.105, neck: 1.372, head: 1.455, headZ: .01, armX: .156, arm: 1.297, upper: .27, fore: .232, hand: .172, foot: .24, limb: .87, calf: .9, bust: 1,
  trunk: T('.745 .156 .08 .108|.83 .177 .092 .13|.925 .161 .094 .108|1.01 .131 .09 .085|1.1 .137 .094 .088|1.185 .146 .1 .096|1.25 .15 .091 .102|1.32 .145 .066 .087|1.354 .097 .044 .071|1.38 .058 .04 .059|1.425 .05 .041 .056') }
const womanFat: Build = { ...woman, limb: 1.14, calf: 1.12, armX: .168, bust: 1.35, trunk: T('.745 .186 .104 .13|.83 .22 .124 .164|.925 .21 .15 .142|1.01 .184 .146 .114|1.1 .174 .136 .112|1.185 .173 .13 .116|1.25 .17 .108 .12|1.32 .155 .074 .098|1.354 .106 .05 .08|1.38 .066 .048 .067|1.425 .058 .049 .064') }
const child: Build = { tall: 1.2, hipX: .058, hip: .6, knee: .315, ankle: .06, ball: .085, waist: .7, chest: .79, neck: .985, head: 1.045, headZ: .008, armX: .108, arm: .93, upper: .19, fore: .162, hand: .128, foot: .185, limb: .64, calf: .64, bust: 0,
  trunk: T('.525 .1 .066 .078|.585 .111 .075 .09|.655 .104 .08 .076|.725 .1 .08 .065|.8 .104 .08 .068|.86 .11 .08 .074|.905 .113 .073 .077|.95 .106 .051 .063|.974 .067 .035 .051|.992 .044 .032 .043|1.02 .039 .033 .042') }
const childFat: Build = { ...child, limb: .78, calf: .76, armX: .114, trunk: T('.525 .116 .08 .092|.585 .13 .096 .106|.655 .127 .108 .092|.725 .123 .112 .08|.8 .122 .106 .08|.86 .124 .098 .083|.905 .122 .086 .085|.95 .112 .056 .07|.974 .072 .038 .056|.992 .049 .036 .048|1.02 .044 .038 .047') }
/** Mixed in pairs: slim (below 0) to heavy (1). */
export const BUILDS = [man, manFat, woman, womanFat, child, childFat]
/** Where the joints are at rest. */
export function joints(b: Build): [number, number, number][] {
  const o: [number, number, number][] = Array.from({ length: BONES }, () => [0, 0, 0]), z = .012
  o[J.pelvis] = o[J.skirtF] = o[J.skirtB] = [0, b.hip, 0]; o[J.spine] = [0, b.waist, z]; o[J.chest] = [0, b.chest, z]; o[J.neck] = [0, b.neck, z + .004]; o[J.head] = [0, b.head, b.headZ]
  for (const [s, leg, arm] of [[-1, J.thighL, J.armL], [1, J.thighR, J.armR]]) {
    o[leg] = [s * b.hipX, b.hip, 0]; o[leg + 1] = [s * b.hipX, b.knee, 0]; o[leg + 2] = [s * b.hipX, b.ankle, 0]; o[leg + 3] = [s * b.hipX, b.ankle * .22, -b.ball]
    const e = b.arm - b.upper, w = e - b.fore, x = s * b.armX; o[arm] = [x, b.arm, z]; o[arm + 1] = [x, e, z]; o[arm + 2] = o[arm + 3] = [x, w, z]
    o[arm + 4] = [x, w - b.hand * .49, z]; o[arm + 5] = [x, w - b.hand * .73, z]; o[arm + 6] = [x - s * b.hand * .04, w - b.hand * .14, z - b.hand * .13]
  }
  return o
}
/** What a piece of surface is made of; the shader paints by it (skin.ts). CUT is never drawn: it joins separate things in one sheet. */
export const M = { face: 0, skin: 1, hand: 2, hair: 3, torso: 4, sleeve: 5, leg: 6, skirt: 7, shank: 8, shoe: 9, hat: 10, gear: 11, dark: 12, metal: 13, pale: 14, screen: 15, wheel: 16, wood: 17, fur: 18, nose: 19, collar: 20, hood: 21, vest: 22, wrap: 23, brim: 24, curls: 25, lens: 26, cup: 27, scalp: 28, board: 29, strap: 30, cut: 31, canopy: 32 } as const
