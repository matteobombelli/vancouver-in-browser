import { MeshStandardMaterial, Raycaster, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ color: 0x8d9484, roughness: 1 }), s = streamTiles(ctx, 'terrain', () => mat)
  const ray = new Raycaster(), from = new Vector3(), down = new Vector3(0, -1, 0)
  ctx.groundAt = (x, z) => { ray.set(from.set(x, 3000, z), down); return ray.intersectObject(s.tiles.group, true)[0]?.point.y ?? null }
  return { name: 'terrain', update: s.update, busy: s.busy }
}
export default make
