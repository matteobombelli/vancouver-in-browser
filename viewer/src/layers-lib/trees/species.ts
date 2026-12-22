// What each kind of tree looks like. The order is that of KINDS in pipeline/trees/kinds.py; a record's kind byte is FIRST + the place in it.
import { DataTexture, FloatType, NearestFilter, RGBAFormat } from 'three'

export const FIRST = 8
/** Shapes: a mesh for each, near and middle, in geometry.ts. The last two are groups of trees for the far view. */
export const FORMS = ['round', 'dome', 'vase', 'oval', 'column', 'airy', 'tall', 'fir', 'cedar', 'spire', 'pine', 'flame', 'palm', 'shrub', 'grove', 'firs'] as const
export type Form = typeof FORMS[number]
/** Tiles of leaf.webp, in the order of pipeline/trees/atlas.py */
export const LEAF = ['maple', 'maple_far', 'leaf', 'leaf_far', 'small', 'linden', 'ash', 'chestnut', 'oak', 'willow', 'fir', 'hemlock', 'cedar', 'pine', 'laurel', 'floor', 'palm'] as const
export const BARK = ['furrowed', 'cherry', 'cedar', 'fir', 'plane', 'smooth', 'birch', 'dead'] as const
/** which of the shared pictures (core/surfaces.ts) each is made of; the lines of cherry and birch and the plates of the plane are drawn over it */
export const BARKS = { furrowed: 'bark_cedar', cherry: 'bark_smooth', cedar: 'bark_cedar', fir: 'bark_fir', plane: 'bark_smooth', smooth: 'bark_smooth', birch: 'bark_smooth', dead: 'bark_cedar' } as const
type Leaf = typeof LEAF[number]; type Bark = typeof BARK[number]; type RGB = [number, number, number]
/** leaf: tile close to, tile for large sprays. dark, light: the greens a crown is made of (linear). turn: its autumn colour, and the share of trees that show some
 *  of it in late September. thick: how fast the sun is lost on its way through the crown, per metre. */
interface Kind { form: Form; leaf: [Leaf, Leaf]; dark: RGB; light: RGB; turn: RGB; odds: number; bark: Bark; wood: RGB; thick: number }
const YELLOW: RGB = [.25, .19, .026], RUST: RGB = [.17, .082, .022], RED: RGB = [.21, .035, .018]
const grey: RGB = [.105, .092, .075], brown: RGB = [.085, .062, .044]
const k = (form: Form, leaf: [Leaf, Leaf], dark: RGB, light: RGB, turn: RGB, odds: number, bark: Bark, wood: RGB, thick = .2): Kind => ({ form, leaf, dark, light, turn, odds, bark, wood, thick })
const M: [Leaf, Leaf] = ['maple', 'maple_far'], L: [Leaf, Leaf] = ['leaf', 'leaf_far'], S: [Leaf, Leaf] = ['leaf_far', 'small']
const one = (l: Leaf): [Leaf, Leaf] => [l, l]
export const KINDS: Kind[] = [
  k('round', M, [.026, .062, .011], [0.063, 0.109, 0.020], YELLOW, .16, 'furrowed', grey, .24),              // maple
  k('tall', M, [.032, .070, .011], [0.078, 0.122, 0.021], YELLOW, .22, 'furrowed', [.085, .082, .055], .17),   // bigleaf
  k('oval', M, [.030, .066, .014], [0.067, 0.103, 0.023], RED, .30, 'smooth', grey, .2),                       // red maple
  k('column', L, [.026, .062, .012], [0.059, 0.100, 0.021], YELLOW, .12, 'smooth', grey, .26),                 // columnar
  k('dome', one('chestnut'), [.026, .058, .010], [0.061, 0.094, 0.019], RUST, .35, 'furrowed', grey, .26),     // chestnut
  k('vase', L, [.030, .062, .013], [0.070, 0.103, 0.023], RUST, .28, 'cherry', [.088, .058, .046], .2),        // cherry
  k('vase', S, [.030, .014, .016], [0.063, 0.023, 0.027], RED, .1, 'cherry', [.06, .046, .042], .24),          // plum
  k('airy', S, [.045, .082, .015], [0.095, 0.131, 0.027], YELLOW, .30, 'birch', [.42, .40, .36], .12),         // birch
  k('dome', M, [.036, .074, .014], [0.082, 0.122, 0.027], RUST, .15, 'plane', [.20, .185, .14], .17),          // plane
  k('dome', one('oak'), [.024, .056, .011], [0.057, 0.094, 0.019], RUST, .10, 'furrowed', [.095, .085, .07], .24), // oak
  k('airy', one('ash'), [.038, .076, .015], [0.082, 0.124, 0.025], YELLOW, .28, 'furrowed', grey, .13),        // ash
  k('oval', one('linden'), [.030, .068, .012], [0.070, 0.113, 0.021], YELLOW, .20, 'furrowed', grey, .25),     // linden
  k('oval', S, [.026, .060, .012], [0.061, 0.099, 0.021], YELLOW, .16, 'smooth', [.13, .125, .115], .25),      // beech
  k('vase', L, [.030, .064, .014], [0.070, 0.108, 0.026], RUST, .20, 'smooth', grey, .2),                      // small
  k('vase', M, [.034, .058, .013], [0.076, 0.096, 0.023], RED, .40, 'smooth', [.10, .092, .078], .18),         // japanese maple
  k('vase', S, [.026, .060, .012], [0.059, 0.097, 0.021], YELLOW, .16, 'furrowed', grey, .2),                  // elm
  k('tall', L, [.036, .076, .016], [0.080, 0.122, 0.029], YELLOW, .20, 'furrowed', [.13, .125, .11], .15),     // poplar
  k('oval', M, [.030, .068, .014], [0.070, 0.110, 0.025], RED, .25, 'furrowed', grey, .2),                     // sweetgum
  k('airy', one('willow'), [.050, .088, .024], [0.100, 0.135, 0.042], YELLOW, .12, 'furrowed', brown, .13),    // willow
  k('fir', one('fir'), [0.016, 0.037, 0.018], [0.043, 0.075, 0.029], YELLOW, 0, 'fir', [.078, .058, .044], .16),  // fir
  k('cedar', one('cedar'), [0.020, 0.042, 0.014], [0.053, 0.082, 0.024], YELLOW, 0, 'cedar', [.115, .068, .046], .2), // cedar
  k('spire', one('hemlock'), [0.019, 0.044, 0.017], [0.053, 0.087, 0.029], YELLOW, 0, 'fir', [.075, .060, .048], .16), // hemlock
  k('spire', one('fir'), [0.017, 0.042, 0.026], [0.045, 0.080, 0.048], YELLOW, 0, 'fir', [.085, .066, .054], .2), // spruce
  k('pine', one('pine'), [0.026, 0.051, 0.020], [0.068, 0.100, 0.038], YELLOW, 0, 'fir', [.105, .066, .046], .14),  // pine
  k('flame', one('cedar'), [0.020, 0.046, 0.016], [0.057, 0.091, 0.028], YELLOW, 0, 'cedar', [.10, .066, .048], .4), // cypress
  k('spire', one('cedar'), [0.024, 0.048, 0.022], [0.062, 0.096, 0.040], YELLOW, 0, 'cedar', [.15, .075, .045], .24), // sequoia
  k('pine', one('fir'), [0.014, 0.037, 0.018], [0.037, 0.066, 0.027], YELLOW, 0, 'smooth', grey, .14),            // puzzle
  k('palm', one('palm'), [.028, .058, .016], [.066, .108, .026], YELLOW, 0, 'dead', brown, .1),             // palm
  k('shrub', one('laurel'), [.018, .046, .010], [0.048, 0.085, 0.019], YELLOW, 0, 'smooth', brown, .5),        // laurel
  k('shrub', one('laurel'), [.018, .040, .013], [0.042, 0.070, 0.023], YELLOW, 0, 'smooth', brown, .5),        // rhododendron
]
/** Files made before this list know seven kinds. */
const OLD = [11, 19, 0, 10, 5, 3, 24]
export const kindOf = (byte: number) => byte < FIRST ? OLD[byte] ?? 0 : Math.min(byte - FIRST, KINDS.length - 1)
export const FORM_OF = Uint8Array.from(KINDS, q => FORMS.indexOf(q.form))
/** The table above for the shaders: four texels a kind. */
export function kindTexture() {
  const d = new Float32Array(KINDS.length * 16)
  KINDS.forEach((q, i) => d.set([...q.dark, LEAF.indexOf(q.leaf[0]), ...q.light, LEAF.indexOf(q.leaf[1]), ...q.turn, q.odds, ...q.wood, BARK.indexOf(q.bark) + Math.min(q.thick, .99)], i * 16))
  const t = new DataTexture(d, 4, KINDS.length, RGBAFormat, FloatType); t.minFilter = t.magFilter = NearestFilter; t.needsUpdate = true
  return t
}
