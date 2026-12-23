import { DoubleSide, MeshStandardMaterial } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { paving } from '../layers-lib/ground/paving'
/** Raised decks and footbridges as far as their width can be seen (a coarse copy from 700 m), and railway track within 450 m: pipeline/bridges/pack.py. */
const make: LayerFactory = ctx => {
  // shadows from both sides: the parapets and sides are single faces
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: .92, shadowSide: DoubleSide }); paving(mat, false)
  const s = streamTiles(ctx, 'bridges', m => { m.castShadow = true; return mat })
  return { name: 'bridges', busy: s.busy, update: s.update }
}
export default make
