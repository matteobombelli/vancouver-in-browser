import { TilesRenderer } from '3d-tiles-renderer'
import { GLTFExtensionsPlugin } from '3d-tiles-renderer/plugins'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { Mesh, type Material } from 'three'
import type { Ctx } from './types'
import { share } from './day'
const all: TilesRenderer[] = [], prepared = new Set<string>()
/** Stream /tiles/<name>/tileset.json. `material` replaces the material of every mesh in it; `uri` ends in <lod>/<tile name>.glb. The tile's own materials are disposed with it, so dispose per-tile textures on 'dispose-model'. Cache and queues are shared by all layers. */
export function streamTiles(ctx: Ctx, name: string, material: (m: Mesh, uri: string) => Material, errorTarget = 6) {
  const t = new TilesRenderer(`/tiles/${name}/tileset.json`)
  t.registerPlugin(new GLTFExtensionsPlugin({ meshoptDecoder: MeshoptDecoder }))
  if (all[0]) { t.lruCache = all[0].lruCache; t.downloadQueue = all[0].downloadQueue; t.parseQueue = all[0].parseQueue }
  all.push(t); t.errorTarget = errorTarget; t.setCamera(ctx.camera); t.setResolutionFromRenderer(ctx.camera, ctx.renderer)
  t.addEventListener('load-model', (e: any) => e.scene.traverse((o: any) => { if (o.isMesh) { o.material.dispose?.(); o.material = share(material(o, e.tile.content.uri)); o.receiveShadow = true; prepare(o) } }))
  // the first mesh of each kind of material stays hidden until its shader is built in the background; otherwise the flight stalls for 150 ms
  const prepare = (o: Mesh) => {
    const m = o.material as Material, key = `${name}|${m.type}|${m.customProgramCacheKey()}`; if (prepared.has(key)) return
    prepared.add(key); m.visible = false; ctx.renderer.compileAsync(o, ctx.camera, ctx.scene).catch(() => {}).then(() => { m.visible = true })
  }
  t.addEventListener('load-error', (e: any) => console.error('tile failed', name, e.url, e.error))
  let begun = 0 // loadProgress reads 1 before anything was asked for: ready only a few updates after the tile list arrived (or failed)
  for (const ev of ['load-root-tileset', 'load-error'] as const) t.addEventListener(ev, () => { begun ||= 1 })
  ctx.scene.add(t.group)
  return { tiles: t, update() { t.setResolutionFromRenderer(ctx.camera, ctx.renderer); t.update(); if (begun && begun < 4) begun++ }, busy: () => begun < 4 || t.loadProgress < 1 }
}
