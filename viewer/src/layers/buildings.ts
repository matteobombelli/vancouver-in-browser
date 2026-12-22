import { MeshStandardMaterial } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: .85 }), s = streamTiles(ctx, 'buildings', () => mat)
  return { name: 'buildings', update: s.update, busy: s.busy }
}
export default make
