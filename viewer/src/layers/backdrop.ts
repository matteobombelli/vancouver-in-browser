import { Mesh, MeshStandardMaterial } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { LayerFactory } from '../core/types'
/** The far mountains and suburbs: one static mesh, loaded whole. Built by pipeline/backdrop. */
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ roughness: 1, vertexColors: true })
  // COLOR_0 holds sRGB bytes
  mat.onBeforeCompile = s => { s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>', 'diffuseColor.rgb *= pow(vColor.rgb, vec3(2.2));') }
  let busy = true
  new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync('/tiles/backdrop/backdrop.glb').then(g => {
    g.scene.traverse(o => { if (o instanceof Mesh) { o.material = mat; o.matrixAutoUpdate = true } })
    ctx.scene.add(g.scene); busy = false
  }, err => { busy = false; console.error('backdrop failed', err) })
  return { name: 'backdrop', busy: () => busy }
}
export default make
