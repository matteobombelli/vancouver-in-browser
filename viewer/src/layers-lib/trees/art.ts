// The pictures of leaves (pipeline/trees/atlas.py) as a texture array; also used by the undergrowth. Loaded once. Bark comes from core/surfaces.ts.
import { DataArrayTexture, LinearFilter, LinearMipmapLinearFilter, RGBAFormat } from 'three'
async function load() {
  const h: { size: number; across: number; leaf: string[] } = await fetch('/tiles/trees_art/art.json').then(r => r.json()), worker = new Worker(new URL('./art.worker.ts', import.meta.url), { type: 'module' })
  const data = await new Promise<Uint8Array<ArrayBuffer>>((ok, no) => { worker.onmessage = e => ok(e.data); worker.onerror = no; worker.postMessage({ url: new URL('/tiles/trees_art/leaf.webp', location.href).href, count: h.leaf.length, size: h.size, across: h.across }) }); worker.terminate()
  const t = new DataArrayTexture(data, h.size, h.size, h.leaf.length); t.format = RGBAFormat; t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true
  return t
}
let asked: ReturnType<typeof load> | undefined
export const art = () => asked ??= load()
