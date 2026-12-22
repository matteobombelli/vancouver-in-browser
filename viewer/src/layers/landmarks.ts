import { Mesh, MeshStandardMaterial } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
type Entry = { slug: string; x: number; z: number; size: number }
/** Hand-modelled landmarks: /tiles/landmarks/index.json lists them, each GLB is in world space and loads when it would be bigger than a few pixels. */
const make: LayerFactory = async ctx => {
  const list: Entry[] = await fetch('/tiles/landmarks/index.json').then(r => r.ok && r.headers.get('content-type')?.includes('json') ? r.json() : [])
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), state = new Map<string, Mesh | 'loading'>(); const glow: MeshStandardMaterial[] = []; let wait = 0, pending = 0
  return { name: 'landmarks', busy: () => pending > 0, update(dt) {
    if ((wait -= dt) > 0) return; wait = .25
    for (const m of glow) m.emissiveIntensity = .04 + .96 * day.u.uDayNight.value // lights are for the night
    for (const l of list) {
      const d = Math.hypot(ctx.camera.position.x - l.x, ctx.camera.position.z - l.z), near = d < l.size * 150, s = state.get(l.slug)
      if (!s && near) {
        state.set(l.slug, 'loading'); pending++
        loader.loadAsync(`/tiles/landmarks/${l.slug}.glb`).then(g => { g.scene.traverse(o => { const m = o as Mesh; if (m.isMesh) { m.castShadow = m.receiveShadow = true; (m.material as MeshStandardMaterial).vertexColors = !!m.geometry.getAttribute('color'); const mat = share(m.material as MeshStandardMaterial); if (mat.emissive.getHex()) glow.push(mat) } }); ctx.scene.add(g.scene); state.set(l.slug, g.scene as any) }).catch(e => console.error('landmark failed', l.slug, e)).finally(() => pending--)
      } else if (s && s !== 'loading') s.visible = near
    }
  } }
}
export default make
