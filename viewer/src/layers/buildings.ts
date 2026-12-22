import type { Mesh } from 'three'
import type { LayerFactory } from '../core/types'
import { share } from '../core/day'
import { ready } from '../core/fade'
import { streamTiles } from '../core/tileset'
import { facadeMaterial } from '../layers-lib/facade'
import { boxes } from '../layers-lib/boxes'
/** Real shapes near by (0/, trim/) wear the full facade; blocks and boxes from 900 m on wear one without what is under a pixel there. */
const make: LayerFactory = ctx => {
  const mat = facadeMaterial(), plain = share(facadeMaterial(true)), s = streamTiles(ctx, 'buildings', (_, uri) => /^[12]\//.test(uri) ? plain : mat), far = boxes(ctx, s.tiles, () => facadeMaterial(true)); let first = true
  s.tiles.addEventListener('load-model', ({ scene }: { scene: Mesh }) => { if (first) scene.traverse(o => { if (first && (o as Mesh).isMesh) { first = false; ready(ctx, o as Mesh, plain) } }) })
  return { name: 'buildings', update() { s.update(); far.update() }, busy: () => s.busy() || far.busy() }
}
export default make
