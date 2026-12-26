import { Frustum, Matrix4, Object3D, Sphere, type BatchedMesh, type BufferGeometry, type InstancedBufferGeometry, type InstancedMesh, type Material, type Mesh, type PerspectiveCamera, type Scene, type WebGLRenderer } from 'three'
import type { Ctx } from './types'
/** Meshes with the same material drawn in one go. three.js looks at some forty settings and a hundred uniforms for every mesh, though from one tile to the next nothing changes but its place and its triangles.
 *  So three.js draws the nearest of a bundle, and the others follow right behind it with only that.
 *  Whatever is out of the ordinary (it fades, it is new, its instances have changed) goes the usual way, and so do shadows and every picture but the main one. */
interface Bit { mesh: Mesh; root: Object3D; bundle: Bundle; base: Material; own?: Own; culled: boolean; how: number; far: number; vao?: WebGLVertexArrayObject | null; program?: unknown; type: number; bytes: number; shape?: BufferGeometry; places?: unknown; version: number; tints: number }
interface Bundle { bits: Set<Bit>; list: Bit[]; n: number }
/** The uniforms in which the materials of a bundle differ: numbers, vectors, or flat pictures */
type Own = Record<string, { value: any }>
const OUT = 0, ALONE = 1, FIRST = 2, AFTER = 3
const bundles = new Map<string, Bundle>(), bits = new Map<Object3D, Bit>(), view = new Frustum(), ball = new Sphere(), m = new Matrix4()
let open = false, main: Frustum | undefined, started = false
/** `like`: what the meshes of a bundle have in common if it is not the very same material: then these have userData.own, and are the same but for that. `root`: what is taken out of the scene when the mesh is not wanted. Call it once the material and the order are set. */
export function bundle(ctx: Ctx, mesh: Mesh, root: Object3D = mesh, like?: string) {
  start(ctx); const base = mesh.material as Material; if (base.transparent || bits.has(mesh)) return
  const key = [like ?? base.uuid, mesh.renderOrder, mesh.receiveShadow, base.side, (mesh as InstancedMesh).isInstancedMesh].join(), b = bundles.get(key) ?? { bits: new Set<Bit>(), list: [], n: 0 }; bundles.set(key, b)
  const bytes = mesh.geometry.index!.array.BYTES_PER_ELEMENT, real = mesh.intersectsFrustum, own = like ? base.userData.own as Own : undefined
  const bit: Bit = { mesh, root, bundle: b, base, own, culled: mesh.frustumCulled, how: OUT, far: 0, type: bytes === 4 ? 0x1405 : 0x1403 /* UNSIGNED_INT, UNSIGNED_SHORT */, bytes, version: -1, tints: -1 }; b.bits.add(bit); bits.set(mesh, bit)
  mesh.frustumCulled = true // so that three.js asks
  mesh.intersectsFrustum = f => open && f === main ? bit.how === ALONE || bit.how === FIRST : !bit.culled || real.call(mesh, f)
  mesh.onAfterRender = (r, s, camera) => { if (!open || camera !== ctx.camera) return; if (bit.how === FIRST) rest(r, s as Scene, ctx.camera, b); else if (bit.how === ALONE) learn(r, bit) }
}
/** Something in its geometry has changed: three.js has to send it. */
export function changed(mesh: Object3D) { const b = bits.get(mesh); if (b) b.vao = undefined }
/** Drawn into shadow maps alone: three.js need not even look at it for the picture. */
export function shadowOnly(ctx: Ctx, mesh: Mesh) { start(ctx); mesh.frustumCulled = true; mesh.intersectsFrustum = f => !open || f !== main }
export function unbundle(mesh: Object3D) { const b = bits.get(mesh); if (b) { b.bundle.bits.delete(b); bits.delete(mesh) } }
const of = (r: WebGLRenderer, x: object) => r.properties.get(x) as any
/** three.js has just drawn it: all that belongs to its shape is in the vertex array now in use. */
function learn(r: WebGLRenderer, b: Bit) {
  const gl = r.getContext() as WebGL2RenderingContext, o = b.mesh as InstancedMesh; b.vao = gl.getParameter(gl.VERTEX_ARRAY_BINDING); b.program = of(r, b.base).currentProgram; b.shape = o.geometry
  if (o.isInstancedMesh) { b.places = o.instanceMatrix; b.version = o.instanceMatrix.version; b.tints = o.instanceColor?.version ?? -1 }
}
/** Does it have to go the usual way? */
function apart(r: WebGLRenderer, b: Bit) {
  const o = b.mesh as InstancedMesh; if (!b.vao || o.userData.fade || o.material !== b.base || o.geometry !== b.shape) return true
  if (o.isInstancedMesh && (o.instanceMatrix !== b.places || o.instanceMatrix.version !== b.version || (o.instanceColor?.version ?? -1) !== b.tints)) return true
  for (const k in b.own) { const t = b.own[k].value; if (t?.isTexture && of(r, t).__version !== t.version) return true } // a picture that is not on the card yet
  return false
}
/** Who is in view, near before far. */
function gather(r: WebGLRenderer, camera: PerspectiveCamera) {
  view.setFromProjectionMatrix(m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse), camera.coordinateSystem, camera.reversedDepth); const e = m.elements
  for (const g of bundles.values()) {
    const list = g.list; let n = 0
    for (const b of g.bits) {
      b.how = OUT; const o = b.mesh; if (!o.visible || !b.root.parent?.visible) continue
      if (b.culled) { const s = o.geometry.boundingSphere ?? (o.geometry.computeBoundingSphere(), o.geometry.boundingSphere!); if (!view.intersectsSphere(ball.copy(s).applyMatrix4(o.matrixWorld))) continue; const c = ball.center; b.far = e[3] * c.x + e[7] * c.y + e[11] * c.z + e[15] }
      if (apart(r, b)) { b.how = ALONE; continue }
      b.how = AFTER; let i = n++; for (; i && list[i - 1].far > b.far; i--) list[i] = list[i - 1]; list[i] = b
    }
    g.n = n; if (n) list[0].how = FIRST; for (let i = n; i < list.length; i++) list.length = n
  }
}
function rest(r: WebGLRenderer, scene: Scene, camera: PerspectiveCamera, g: Bundle) {
  const gl = r.getContext() as WebGL2RenderingContext, [first] = g.list, program = of(r, first.base).currentProgram, u = program.getUniforms().map, { modelMatrix, modelViewMatrix, normalMatrix } = u; let place: ArrayLike<number> | undefined, others = false
  const owns = (own: Own) => { for (const k in own) { const v = own[k].value, to = u[k]; if (!to) continue; if (v?.isTexture) r.state.bindTexture(gl.TEXTURE_2D, of(r, v).__webglTexture, gl.TEXTURE0 + to.cache[0]); else to.setValue(gl, v) } }
  for (let i = 1; i < g.n; i++) {
    const b = g.list[i], o = b.mesh; if (b.program !== program) { others = true; continue }
    const e = o.matrixWorld.elements
    if (!place || e[0] !== place[0] || e[5] !== place[5] || e[10] !== place[10] || e[12] !== place[12] || e[13] !== place[13] || e[14] !== place[14] || e[1] !== place[1] || e[2] !== place[2] || e[6] !== place[6]) {
      place = e; o.modelViewMatrix.multiplyMatrices(camera.matrixWorldInverse, o.matrixWorld)
      modelMatrix?.setValue(gl, o.matrixWorld); modelViewMatrix?.setValue(gl, o.modelViewMatrix); if (normalMatrix) normalMatrix.setValue(gl, o.normalMatrix.getNormalMatrix(o.modelViewMatrix))
    }
    if (b.own) owns(b.own)
    const { drawRange, index } = o.geometry, n = Math.min(drawRange.count, index!.count - drawRange.start); if (n <= 0) continue
    gl.bindVertexArray(b.vao!)
    const many = (o as InstancedMesh).isInstancedMesh ? (o as InstancedMesh).count : (o.geometry as InstancedBufferGeometry).isInstancedBufferGeometry ? (o.geometry as InstancedBufferGeometry).instanceCount : 0
    if (many) { gl.drawElementsInstanced(gl.TRIANGLES, n, b.type, drawRange.start * b.bytes, many); r.info.update(n, gl.TRIANGLES, many) }
    else { gl.drawElements(gl.TRIANGLES, n, b.type, drawRange.start * b.bytes); r.info.update(n, gl.TRIANGLES, 1) }
  }
  gl.bindVertexArray(first.vao!); if (first.own) owns(first.own) // as three.js believes them to be
  if (others) for (let i = 1; i < g.n; i++) { // the shader has changed under it
    const b = g.list[i], o = b.mesh; if (b.program === program) continue
    o.modelViewMatrix.multiplyMatrices(camera.matrixWorldInverse, o.matrixWorld); o.normalMatrix.getNormalMatrix(o.modelViewMatrix); r.renderBufferDirect(camera, scene, o.geometry, b.base, o, null as any); b.vao = undefined
  }
}
/** For a BatchedMesh whose parts all stand where they were made: neighbours in the index are drawn as one part (Firefox has no WEBGL_multi_draw and makes a draw of each), and the list of who is drawn need not be sent, as they all have the same matrix. */
export function still(batch: BatchedMesh) {
  const b = batch as any, list = b._updateDrawParameters; let sent = false
  b._updateDrawParameters = function (...x: unknown[]) {
    const { version } = b._indirectTexture; list.apply(b, x); if (sent) b._indirectTexture.version = version; sent = true
    const from = b._multiDrawStarts, many = b._multiDrawCounts, bytes = b.geometry.index.array.BYTES_PER_ELEMENT; let n = 0
    for (let i = 0; i < b._multiDrawCount; i++) if (n && from[n - 1] + many[n - 1] * bytes === from[i]) many[n - 1] += many[i]; else { from[n] = from[i]; many[n++] = many[i] }
    b._multiDrawCount = n
  }
}
function start(ctx: Ctx) {
  if (started) return; started = true
  const { scene, renderer } = ctx, before = scene.onBeforeRender, after = scene.onAfterRender
  // the same frustum serves every main picture, and shadows have others: this object is there once, to be asked with it
  const ask = Object.assign(new Object3D(), { isLine: true, intersectsFrustum: (f: Frustum) => { main = f; return false } }); scene.add(ask)
  scene.onBeforeRender = (r, s, camera, to, ...more) => { before.call(scene, r, s, camera, to, ...more); open = !!main && camera === ctx.camera && to as unknown === (ctx.target ?? null) && !scene.overrideMaterial; if (open) gather(r, ctx.camera) }
  scene.onAfterRender = (...x) => { open = false; if (main) ask.removeFromParent(); after.apply(scene, x) }
  renderer.domElement.addEventListener('webglcontextrestored', () => { for (const b of bits.values()) b.vao = undefined })
}
