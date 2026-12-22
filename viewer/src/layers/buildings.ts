import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { facadeMaterial, prepareFacade } from '../layers-lib/facade'
const make: LayerFactory = ctx => {
  const mat = facadeMaterial(), s = streamTiles(ctx, 'buildings', m => (prepareFacade(m.geometry), mat))
  return { name: 'buildings', update: s.update, busy: s.busy }
}
export default make
