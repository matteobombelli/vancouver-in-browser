import { DoubleSide, MeshStandardMaterial } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
/** Raised decks and footbridges as far as their width can be seen; railway track (a child of each leaf) only within RANGE. */
const RANGE = 450, ERROR = 4 // ERROR: geometricError of a leaf that has track, in the tileset
const make: LayerFactory = ctx => {
  // shadows from both sides: the parapets and sides are single faces
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: .92, shadowSide: DoubleSide })
  const s = streamTiles(ctx, 'bridges', m => { m.castShadow = true; return mat }, ERROR * 900 / (2 * Math.tan(ctx.camera.fov * Math.PI / 360)) / RANGE)
  s.tiles.group.name = 'bridges'
  return {
    name: 'bridges', busy: s.busy,
    update: s.update,
  }
}
export default make
