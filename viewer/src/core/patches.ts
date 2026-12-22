import { Frustum, Matrix4, type Mesh } from 'three'
import { sees } from './hidden'
/** A large mesh is drawn only as far as it is in view: viewer/tools/patches.mjs has sorted its triangles into patches (geometry.userData.patches), and one run of them, first to last patch in view, is drawn.
 *  Same picture, same number of draw calls, about a third fewer triangles. Shadows and picking still see all of it. */
const view = new Frustum(), m = new Matrix4()
export function patches(mesh: Mesh) {
  const g = mesh.geometry, list: number[][] | undefined = g.userData.patches; if (!list || Array.isArray(mesh.material)) return
  const end = g.index!.count, at = list.map(p => p[0]).concat(end), box = list.map(p => p.slice(1)); g.userData.patches = undefined
  mesh.onBeforeRender = (_r, _s, camera) => {
    view.setFromProjectionMatrix(m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse), camera.coordinateSystem, camera.reversedDepth)
    let a = 0, b = box.length - 1; while (a <= b && !sees(view, box[a])) a++; while (b > a && !sees(view, box[b])) b--
    g.setDrawRange(at[a], a > b ? 0 : at[b + 1] - at[a])
  }
  mesh.onAfterRender = () => g.setDrawRange(0, Infinity)
}
