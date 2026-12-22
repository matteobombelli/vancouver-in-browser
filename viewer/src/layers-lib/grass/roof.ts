// The Convention Centre's living roof: its height and colour, read once from the landmark model the viewer already downloads.
import { Box3, Mesh, Vector3 } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'

const BIN = 4
/** At world x, z: roof height and sRGB colour of the meadow, or null off it (gravel paths and roof edges are not meadow). */
export type Roof = { box: Box3; at(x: number, z: number): { y: number; r: number; g: number; b: number } | null }
export async function loadRoof(url: string): Promise<Roof> {
  const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(url), tri: number[][] = [], bins = new Map<string, number[]>(), box = new Box3()
  gltf.scene.updateMatrixWorld(true)
  gltf.scene.traverse(o => {
    const m = o as Mesh; if (!m.isMesh) return
    if ((m.material as any).name === 'roof') {
      const g = m.geometry, p = g.getAttribute('position'), c = g.getAttribute('color'), v = new Vector3(), ix = g.index!
      for (let i = 0; i < ix.count; i += 3) {
        const t: number[] = []
        for (let k = 0; k < 3; k++) { const j = ix.getX(i + k); v.fromBufferAttribute(p, j).applyMatrix4(m.matrixWorld); box.expandByPoint(v); t.push(v.x, v.y, v.z, c.getX(j), c.getY(j), c.getZ(j)) }
        const n = tri.push(t) - 1
        for (let bx = Math.floor(Math.min(t[0], t[6], t[12]) / BIN); bx <= Math.max(t[0], t[6], t[12]) / BIN; bx++)
          for (let bz = Math.floor(Math.min(t[2], t[8], t[14]) / BIN); bz <= Math.max(t[2], t[8], t[14]) / BIN; bz++) { const key = bx + ',' + bz; bins.get(key)?.push(n) ?? bins.set(key, [n]) }
      }
    }
    m.geometry.dispose()
  })
  const srgb = (l: number) => Math.round(255 * Math.max(l, 0) ** (1 / 2.2))
  return {
    box,
    at(x, z) {
      let best: ReturnType<Roof['at']> = null, top = -1e9, meadow = false
      for (const n of bins.get(Math.floor(x / BIN) + ',' + Math.floor(z / BIN)) ?? []) {
        const t = tri[n], d = (t[8] - t[14]) * (t[0] - t[12]) + (t[12] - t[6]) * (t[2] - t[14]); if (Math.abs(d) < 1e-8) continue
        const u = ((t[8] - t[14]) * (x - t[12]) + (t[12] - t[6]) * (z - t[14])) / d, v = ((t[14] - t[2]) * (x - t[12]) + (t[0] - t[12]) * (z - t[14])) / d, w = 1 - u - v
        if (u < -1e-4 || v < -1e-4 || w < -1e-4) continue
        const mix = (i: number) => u * t[i] + v * t[i + 6] + w * t[i + 12], y = mix(1); if (y <= top) continue
        const r = mix(3), g = mix(4), b = mix(5); top = y; meadow = b < g * .6
        best = { y, r: srgb(r), g: srgb(g), b: srgb(b) }
      }
      return meadow ? best : null
    },
  }
}
