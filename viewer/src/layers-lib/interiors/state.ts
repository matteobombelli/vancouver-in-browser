import { Vector4 } from 'three'
/** Shared by layers/interiors.ts (writes) and layers/shops.ts (reads): the painted doors whose real room is open. x, y, z in the world, w = how far the change has got (0..1), plus 2 for a shop's door, whose number over the door goes with it. */
export const ROOMS = 32
export const openDoors = { value: Array.from({ length: ROOMS }, () => new Vector4(0, -1e4, 0, 0)) }
/** GLSL: the same speckle for everything that crosses over from painted to real, so each pixel changes hands once. */
export const SPECKLE = 'float speckle(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }'
