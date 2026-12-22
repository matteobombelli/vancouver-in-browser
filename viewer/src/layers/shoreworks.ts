import { MeshStandardMaterial } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: .92 }), s = streamTiles(ctx, 'shoreworks', () => mat)
  return { name: 'shoreworks', update: s.update, busy: s.busy }
}
export default make
