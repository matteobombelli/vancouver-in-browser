import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { facadeMaterial } from '../layers-lib/facade'
const make: LayerFactory = ctx => {
  const mat = facadeMaterial(), s = streamTiles(ctx, 'buildings', () => mat)
  return { name: 'buildings', update: s.update, busy: s.busy }
}
export default make
