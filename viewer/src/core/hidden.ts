import { BoxGeometry, DoubleSide, Frustum, Matrix4, Mesh, ShaderMaterial, Vector3, type WebGLProgram } from 'three'
import type { Ctx } from './types'
/** Is a block hidden behind others? Down in a street most of the city is. After the opaque scene the graphics chip is asked whether any pixel of each block's box would show; the answer comes a few frames later.
 *  hidden(ctx, key, box) asks about a box [x0, y0, z0, x1, y1, z1] that contains all that would be left out, and gives the last answer. Call it every frame, or whenever you choose what to draw; unknown or outside the picture = not hidden.
 *  What stands in the box may still cast a shadow into view, so keep drawing what is near the shadow camera. */
type Box = readonly number[]
interface Probe { box: Box; hides: boolean; query: WebGLQuery | null; asked: number; tested: number }
const TOP = 120, KEEP = 40 // metres above the ground from which nothing is worth asking; an answer is forgotten when it was not wanted in so many frames
/** Is any of the box between the four sides of the picture? */
export const sees = (f: Frustum, b: Box) => { for (let i = 0; i < 4; i++) { const { normal: n, constant } = f.planes[i]; if (n.x * (n.x > 0 ? b[3] : b[0]) + n.y * (n.y > 0 ? b[4] : b[1]) + n.z * (n.z > 0 ? b[5] : b[2]) + constant < 0) return false } return true }
const probes = new Map<string, Probe>(); let frame = 0, clock = 0, last = -1, started = false, low = false, changes = 0; const eye = new Vector3(), view = new Frustum(), m = new Matrix4(), was = new Matrix4() // clock: frames in which anybody asked
let moved = 0
/** Somebody wants to know: asked just now, or at any time since the camera last moved. */
const live = (p: Probe) => p.asked >= Math.min(clock - 2, moved)
const hiding = { on: true }
/** Goes up whenever an answer changes. */
export const news = () => changes
export function hidden(ctx: Ctx, key: string, box: Box): boolean {
  if (!started) start(ctx)
  if (!low || !hiding.on) return false
  if (last !== frame) { last = frame; clock++; const c = ctx.camera; m.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse); if (!m.equals(was)) { was.copy(m); moved = clock }; view.setFromProjectionMatrix(m, c.coordinateSystem, c.reversedDepth) }
  if (!sees(view, box)) return false
  let p = probes.get(key); if (!p) probes.set(key, p = { box, hides: false, query: null, asked: clock, tested: -99 })
  if (!live(p)) p.hides = false // it was out of the picture: that answer is stale
  p.box = box; p.asked = clock; return p.hides
}
function start(ctx: Ctx) {
  started = true; const gl = ctx.renderer.getContext() as WebGL2RenderingContext, spare: WebGLQuery[] = []
  const cube = new Mesh(new BoxGeometry(1, 1, 1).translate(.5, .5, .5), new ShaderMaterial({ uniforms: { uLow: { value: new Vector3() }, uSize: { value: new Vector3() } }, colorWrite: false, depthWrite: false, transparent: true, side: DoubleSide,
    vertexShader: 'uniform vec3 uLow, uSize; void main() { gl_Position = projectionMatrix * viewMatrix * vec4(uLow + position * uSize, 1.); }', fragmentShader: 'void main() { gl_FragColor = vec4(0.); }' }))
  cube.name = 'hidden'; cube.frustumCulled = false; cube.renderOrder = -1e6; cube.raycast = () => {}
  const answer = (key: string, p: Probe, hides: boolean) => { if (p.hides !== hides) { p.hides = hides; changes++ } if (!live(p) && clock - p.asked > KEEP) probes.delete(key) }
  cube.onAfterRender = (renderer, _s, camera) => {
    if (camera !== ctx.camera) return
    frame++; ctx.camera.getWorldPosition(eye); if (frame % 20 === 1) { const now = eye.y - (ctx.groundAt(eye.x, eye.z) ?? 0) < TOP; if (now !== low) { low = now; changes++; if (!low) for (const p of probes.values()) p.hides = false } }
    for (const [key, p] of probes) {
      if (p.query) { if (!gl.getQueryParameter(p.query, gl.QUERY_RESULT_AVAILABLE)) continue; const seen = gl.getQueryParameter(p.query, gl.QUERY_RESULT); spare.push(p.query); p.query = null; answer(key, p, !seen) } else if (!live(p) && clock - p.asked > KEEP) probes.delete(key)
    }
    if (!low) return
    const program = (renderer.properties.get(cube.material) as { currentProgram?: WebGLProgram }).currentProgram?.program; if (!program) return
    if (program !== built) { built = program; corner = gl.getUniformLocation(program as any, 'uLow'); size = gl.getUniformLocation(program as any, 'uSize') } // three builds it anew when the lights or the target change
    for (const [key, p] of probes) {
      if (p.query || !live(p) || !p.hides && frame - p.tested < 8) continue // what is hidden is asked about in every frame, what shows now and then
      const b = p.box; p.tested = frame
      if (eye.x > b[0] - 3 && eye.x < b[3] + 3 && eye.y > b[1] - 3 && eye.y < b[4] + 3 && eye.z > b[2] - 3 && eye.z < b[5] + 3) { answer(key, p, false); continue } // we stand in it
      gl.uniform3f(corner, b[0] - 1, b[1] - 1, b[2] - 1); gl.uniform3f(size, b[3] - b[0] + 2, b[4] - b[1] + 2, b[5] - b[2] + 2)
      gl.beginQuery(gl.ANY_SAMPLES_PASSED_CONSERVATIVE, p.query = spare.pop() ?? gl.createQuery()!); gl.drawElements(gl.TRIANGLES, 36, gl.UNSIGNED_SHORT, 0); gl.endQuery(gl.ANY_SAMPLES_PASSED_CONSERVATIVE)
    }
  }
  let built: unknown, corner: WebGLUniformLocation | null = null, size: WebGLUniformLocation | null = null
  ctx.scene.add(cube)
}
/** For tests: nothing is hidden until asked anew; forget(false) = nothing at all, until forget(true). */
export const forget = (on = true) => { hiding.on = on; probes.clear(); changes++ }
