import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { facadeMaterial } from '../layers-lib/facade'
import { boxes } from '../layers-lib/boxes'
const make: LayerFactory = ctx => {
  const mat = facadeMaterial(), s = streamTiles(ctx, 'buildings', () => mat), far = boxes(ctx, s.tiles, facadeMaterial)
  return { name: 'buildings', update() { s.update(); far.update() }, busy: () => s.busy() || far.busy() }
}
export default make
