import { TilesRenderer } from '3d-tiles-renderer'
import { GLTFExtensionsPlugin } from '3d-tiles-renderer/plugins'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { Mesh, type Material } from 'three'
import type { Ctx } from './types'
import { share } from './day'
const all: TilesRenderer[] = [], prepared = new Set<string>()
/** Stream /tiles/<name>/tileset.json. `material` replaces the material of every mesh in it; `uri` ends in <lod>/<tile name>.glb. The tile's own materials are disposed with it, so dispose per-tile textures on 'dispose-model'. Cache and queues are shared by all layers. */
export function streamTiles(ctx: Ctx, name: string, material: (m: Mesh, uri: string) => Material, errorTarget = 6, prime = false) {
  // prime: for a layer first seen in mid-flight (it has no far version). One of its tiles is fetched at the start, so core/warm.ts can get its shader ready; not for materials that load textures per tile.
  let priming = prime
  const primer = (tile: any): string | undefined => tile?.content?.uri ?? tile?.children?.map(primer).find(Boolean)
  const fetchOne = async () => {
    const uri = primer(t.root)?.replace(/^.*\/tiles\/[^/]+\//, ''); if (!uri) return
    const { scene } = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(`/tiles/${name}/${uri}`)
    const found: Mesh[] = []; scene.traverse(o => { if ((o as Mesh).isMesh) found.push(o as Mesh) })
    for (const o of found) { (o.material as Material).dispose(); o.material = share(material(o, uri)); o.receiveShadow = true; o.visible = false; o.userData.prime = true; ctx.scene.add(o) }
  }
  const t = new TilesRenderer(`/tiles/${name}/tileset.json`)
  t.registerPlugin(new GLTFExtensionsPlugin({ meshoptDecoder: MeshoptDecoder }))
  if (!all[0]) { t.lruCache.minBytesSize = .7 * 2 ** 30; t.lruCache.maxBytesSize = .9 * 2 ** 30 } // shapes and ground pictures, all layers together
  if (all[0]) { t.lruCache = all[0].lruCache; t.downloadQueue = all[0].downloadQueue; t.parseQueue = all[0].parseQueue }
  all.push(t); t.setCamera(ctx.camera); t.setResolutionFromRenderer(ctx.camera, ctx.renderer)
  t.addEventListener('load-model', (e: any) => e.scene.traverse((o: any) => { if (o.isMesh) { o.material.dispose?.(); o.material = share(material(o, e.tile.content.uri)); o.receiveShadow = true; prepare(o) } }))
  // the first mesh of each kind of material stays hidden until its shader is built in the background; otherwise the flight stalls for 150 ms
  const prepare = (o: Mesh) => {
    const m = o.material as Material, key = `${name}|${m.type}|${m.customProgramCacheKey()}`; if (prepared.has(key)) return
    prepared.add(key); m.visible = false; ctx.renderer.compileAsync(o, ctx.camera, ctx.scene).catch(() => {}).then(() => { m.visible = true })
  }
  t.addEventListener('load-error', (e: any) => console.error('tile failed', name, e.url, e.error))
  let begun = 0 // loadProgress reads 1 before anything was asked for: ready only a few updates after the tile list arrived (or failed)
  for (const ev of ['load-root-tileset', 'load-error'] as const) t.addEventListener(ev, () => { if (!begun && priming) fetchOne().catch(e => console.error('priming failed', name, e)).finally(() => { priming = false }); begun ||= 1 })
  ctx.scene.add(t.group)
  // detail changes at the same distance on every screen: 1 m of error = 130 m at the usual 6 px of a 900-line screen. A sharper screen must not load the city twice as far out.
  return { tiles: t, update() { t.setResolutionFromRenderer(ctx.camera, ctx.renderer); t.errorTarget = errorTarget * ctx.renderer.domElement.height / 900; t.update(); if (begun && begun < 4) begun++ }, busy: () => priming || begun < 4 || t.loadProgress < 1 }
}
