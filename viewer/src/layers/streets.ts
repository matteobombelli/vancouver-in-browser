import { MeshStandardMaterial } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { paving } from '../layers-lib/ground/paving'
/** Raised sidewalks and grass strips, kerbs, park drives, paths, steps and road paint near the camera. Leaves load within RANGE and dither in from 400 m to 250 m. */
const RANGE = 500, ERROR = 4 // ERROR: geometricError of each leaf's parent in the tileset
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: 1, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 })
  paving(mat, true)
  // drawn before the terrain, which then skips the pixels under a sidewalk instead of working out their detail for nothing
  const s = streamTiles(ctx, 'streets', mesh => { mesh.renderOrder = -1; return mat }, ERROR * 900 / (2 * Math.tan(ctx.camera.fov * Math.PI / 360)) / RANGE, true) // this target means "refine within RANGE metres"
  s.tiles.group.name = 'streets'
  return { name: 'streets', busy: s.busy, update: s.update }
}
export default make
