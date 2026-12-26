import { DepthTexture, Frustum, Matrix4, Mesh, NoBlending, OrthographicCamera, PlaneGeometry, Quaternion, Scene, ShaderMaterial, Vector3, WebGLRenderTarget } from 'three'
import { type Mark, mark } from './mark'
import type { Ctx } from './types'
/** Is a block hidden behind others? Down in a street most of the city is. Every few frames the depth of the finished picture is shrunk to about 160 x 90 squares, each with the farthest depth in it, and fetched without waiting for it;
 *  a box is hidden if in every square it covers something nearer stands before it.
 *  (It was a query to the graphics chip for each box: some 700 a frame. Firefox fetches each answer from another process and waits for it, .06 ms every time: 80 ms of every frame in a street.)
 *  hidden(ctx, key, box) asks about a box [x0, y0, z0, x1, y1, z1] that contains all that would be left out, and gives the last answer. Call it every frame, or whenever you choose what to draw; unknown or outside the picture = not hidden.
 *  What stands in the box may still cast a shadow into view, so keep drawing what is near the shadow camera. */
type Box = readonly number[]
interface Probe { box: Box; hides: boolean; /** the sides on which it reaches out of the picture it was looked up in: 1 left, 2 right, 4 below, 8 above */ out: number; asked: number }
const TOP = 120, KEEP = 40 // metres above the ground from which nothing is worth asking; an answer is forgotten when it was not wanted in so many frames
/** Is any of the box between the four sides of the picture? */
export const sees = (f: Frustum, b: Box) => { for (let i = 0; i < 4; i++) { const { normal: n, constant } = f.planes[i]; if (n.x * (n.x > 0 ? b[3] : b[0]) + n.y * (n.y > 0 ? b[4] : b[1]) + n.z * (n.z > 0 ? b[5] : b[2]) + constant < 0) return false } return true }
/** The sides of a picture a little larger than the real one, seen from up to `metres` away: the slack for lists that are not made anew in every frame. */
export function around(ctx: Ctx, f: Frustum, metres: number, wider = .95) {
  const c = ctx.camera, e = lens.copy(c.projectionMatrix).elements; e[0] *= wider; e[5] *= wider; f.setFromProjectionMatrix(lens.multiply(c.matrixWorldInverse), c.coordinateSystem, c.reversedDepth); for (const q of f.planes) q.constant += metres; return f
}
const lens = new Matrix4()
const probes = new Map<string, Probe>(); let frame = 0, clock = 0, last = -1, started = false, low = false, changes = 0; const eye = new Vector3(), view = new Frustum(), m = new Matrix4(), was = new Matrix4() // clock: frames in which anybody asked
/** Somebody wants to know: asked just now, or at any time since the camera came to within 5 m and 2.5 degrees of where it is: a layer that uses watch() asks again only when it has gone some way, and goes by the last answer until then. */
const live = (p: Probe) => p.asked >= Math.min(clock - 8, moved)
let moved = 0; const way: { clock: number; at: Vector3; turn: Quaternion }[] = [], NEAR = Math.cos(2.5 * Math.PI / 360), STEP = Math.cos(.5 * Math.PI / 360)
function walk({ position: p, quaternion: q }: Ctx['camera']) {
  const w = way[way.length - 1]; if (!w || w.at.distanceToSquared(p) > .25 || Math.abs(w.turn.dot(q)) < STEP) way.push({ clock, at: p.clone(), turn: q.clone() })
  while (way.length > 1 && (way[0].at.distanceToSquared(p) > 25 || Math.abs(way[0].turn.dot(q)) < NEAR)) way.shift()
  moved = way[0].clock
}
const hiding = { on: true }
/** Goes up whenever an answer changes. */
export const news = () => { land(); return changes }
/** For a layer that keeps a list of what is in view with some slack around it: true when the list is worth making anew. That is when the camera has gone `metres` or turned `degrees` since, or an answer of hidden() has changed (if `answers` count); or when it `must` be. */
export function watch(ctx: Ctx, metres: number, degrees: number, answers = true) {
  const at = new Vector3(1e9, 0, 0), turn = new Quaternion(), most = Math.cos(degrees * Math.PI / 360); let heard = -1, lens = 0
  return (must = false) => {
    const { position, quaternion, projectionMatrix: { elements: e } } = ctx.camera, n = answers ? news() : 0, zoom = e[0] * 64 + e[5]
    if (!must && n === heard && zoom === lens && at.distanceToSquared(position) < metres * metres && Math.abs(turn.dot(quaternion)) > most) return false
    heard = n; lens = zoom; at.copy(position); turn.copy(quaternion); return true
  }
}
/** Is the depth of this picture wanted? The painter asks too. Fetching it makes the page wait for the graphics process (.7 ms on an idle computer, 10 on a busy one): the longer that takes, the less often; and when nothing but a bus goes by, now and then will do. */
export const looks = () => started && low && hiding.on && !coming && performance.now() - taken > (stands && !swung && eye.distanceToSquared(from) < 1e-6 ? Math.min(Math.max(cost * 40, 60), 180) : Math.min(cost * 12, 100))
export function hidden(ctx: Ctx, key: string, box: Box): boolean {
  if (!started) start(ctx); land()
  if (!low || !hiding.on) return false
  if (last !== frame) { last = frame; clock++; const c = ctx.camera; m.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse); if (!m.equals(was)) { was.copy(m); walk(c) }; view.setFromProjectionMatrix(m, c.coordinateSystem, c.reversedDepth) }
  if (!sees(view, box)) return false
  let p = probes.get(key); if (!p) probes.set(key, p = { box, hides: false, out: 0, asked: -99 })
  if (!live(p)) { p.hides = covered(box, true); p.out = 0 } // it was out of the picture: that answer is stale
  else if (p.hides && p.out & swings(ctx)) p.hides = false // more of it has come into view, of which nothing is known
  p.box = box; p.asked = clock; return p.hides
}

// ---- the depth, small: W x H squares, 1 / metres in front of the eye, of the farthest thing in each; and the same for 4 x 4 of them ----
let W = 0, H = 0, wide = 1, high = 1 /* the same, not rounded up */, far = new Float32Array(0), CW = 0, CH = 0, coarse = new Float32Array(0), taken = -1e9
const at = new Matrix4(), from = new Vector3() // where that picture was taken: the lens, turned, and the eye
const gaze = new Quaternion(), swing = new Quaternion(), step = new Vector3(); let sticks = 0, swung = 0
/** The sides on which more has come into view since the last picture was taken: we have turned or moved that way. */
const swings = ({ camera: { quaternion, position } }: Ctx) => {
  swing.copy(gaze).conjugate(); step.copy(position).sub(from).applyQuaternion(swing); let { x, y, z, w } = swing.multiply(quaternion); if (w < 0) { x = -x; y = -y; z = -z }
  if (step.z > .5 || Math.abs(z) > .01) return swung = 15
  return swung = +(y > 5e-4 || step.x < -.5) | +(y < -5e-4 || step.x > .5) << 1 | +(x < -5e-4 || step.y < -.5) << 2 | +(x > 5e-4 || step.y > .5) << 3
}
const face = new Float64Array(9), back = new Float64Array(12) // planes of the box: 1 / distance along the way through a square = a + b * column + c * row
/** Is all of the box behind what was in the last picture? What lay outside of it is not known: then the rest decides (and `sticks` is set), or, if `all` is asked for, it is not hidden. */
function covered(b: Box, all = false): boolean {
  if (performance.now() - taken > 200) return false
  const x0 = b[0] - 1 - from.x, y0 = b[1] - 1 - from.y, z0 = b[2] - 1 - from.z, x1 = b[3] + 1 - from.x, y1 = b[4] + 1 - from.y, z1 = b[5] + 1 - from.z
  if (x0 < 2 && x1 > -2 && y0 < 2 && y1 > -2 && z0 < 2 && z1 > -2) return false // we stood in it
  // the squares it covers: from its corners, or, where some are behind the eye, from the points where its edges come out in front
  const e = at.elements; let l = 2, r = -2, u = 2, o = -2
  for (let i = 0; i < 8; i++) {
    const x = i & 1 ? x1 : x0, y = i & 2 ? y1 : y0, z = i & 4 ? z1 : z0, w = e[3] * x + e[7] * y + e[11] * z
    if (w > .5) { const X = (e[0] * x + e[4] * y + e[8] * z) / w, Y = (e[1] * x + e[5] * y + e[9] * z) / w; if (X < l) l = X; if (X > r) r = X; if (Y < u) u = Y; if (Y > o) o = Y; continue }
    for (let k = 1; k < 8; k <<= 1) {
      const j = i ^ k, a = j & 1 ? x1 : x0, c = j & 2 ? y1 : y0, d = j & 4 ? z1 : z0, v = e[3] * a + e[7] * c + e[11] * d; if (v <= .5) continue
      const t = (.5 - w) / (v - w), p = x + (a - x) * t, q = y + (c - y) * t, s = z + (d - z) * t, X = (e[0] * p + e[4] * q + e[8] * s) / .5, Y = (e[1] * p + e[5] * q + e[9] * s) / .5; if (X < l) l = X; if (X > r) r = X; if (Y < u) u = Y; if (Y > o) o = Y
    }
  }
  if (r <= -1 || l >= 1 || o <= -1 || u >= 1 || r < l) return false // it was not in that picture
  sticks = +(l < -1) | +(r > 1) << 1 | +(u < -1) << 2 | +(o > 1) << 3; if (all && sticks) return false
  const i0 = Math.max(Math.floor((l + 1) / 2 * wide), 0), i1 = Math.min(Math.floor((r + 1) / 2 * wide), W - 1), j0 = Math.max(Math.floor((u + 1) / 2 * high), 0), j1 = Math.min(Math.floor((o + 1) / 2 * high), H - 1)
  // The way through a point of the picture, per metre in front of the eye, is even across the picture; so 1 / distance to a plane is too. It enters the box at the last of the sides that face us, and leaves by the first of the others.
  const n = sides(x0, x1, y0, y1, z0, z1), F = n >> 4, B = n & 15
  for (let J = j0 >> 2; J <= j1 >> 2; J++) for (let I = i0 >> 2; I <= i1 >> 2; I++) {
    let v = 1e9; for (let k = 0; k < F; k += 3) { const q = face[k] + face[k + 1] * (I * 4 + 2) + face[k + 2] * (J * 4 + 2) + 2 * (Math.abs(face[k + 1]) + Math.abs(face[k + 2])); if (q < v) v = q }
    if (v * 1.001 <= coarse[J * CW + I]) continue
    const a1 = Math.min(I * 4 + 3, i1), b1 = Math.min(J * 4 + 3, j1)
    for (let j = Math.max(J * 4, j0); j <= b1; j++) for (let i = Math.max(I * 4, i0); i <= a1; i++) {
      let v = 1e9; for (let k = 0; k < F; k += 3) { const q = face[k] + face[k + 1] * (i + .5) + face[k + 2] * (j + .5) + .5 * (Math.abs(face[k + 1]) + Math.abs(face[k + 2])); if (q < v) v = q }
      if (v * 1.001 <= far[j * W + i]) continue
      let out = 0; for (let k = 0; k < B; k += 3) { const q = back[k] + back[k + 1] * (i + .5) + back[k + 2] * (j + .5) - .5 * (Math.abs(back[k + 1]) + Math.abs(back[k + 2])); if (q > out) out = q }
      if (v >= out) return false // else the way through this square misses the box: only its outline's frame is here
    }
  }
  return true
}
const ray = new Float64Array(9) // for x, y, z: the way through column 0 of row 0, and what one column and one row more add
function sides(x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) {
  let f = 0, b = 0; const put = (to: Float64Array, i: number, k: number, d: number) => { to[i] = ray[k] / d; to[i + 1] = ray[k + 1] / d; to[i + 2] = ray[k + 2] / d }
  for (let k = 0; k < 9; k += 3) { const lo = k ? k === 3 ? y0 : z0 : x0, hi = k ? k === 3 ? y1 : z1 : x1; if (lo > 0) { put(face, f, k, lo); put(back, b, k, hi); f += 3; b += 3 } else if (hi < 0) { put(face, f, k, hi); put(back, b, k, lo); f += 3; b += 3 } }
  return f << 4 | b
}

let coming: { sync: Mark; /** of the last frame sent, and when the picture was ready */ tail?: Mark; since: number; buffer: WebGLBuffer; w: number; h: number; wide: number; high: number } | undefined, landed = -1, land = () => {}, cost = .5 /* ms a fetch takes, about */, stands = false
function start(ctx: Ctx) {
  started = true; const { renderer, scene } = ctx, gl = renderer.getContext() as WebGL2RenderingContext, small = new WebGLRenderTarget(1, 1, { depthBuffer: false }), u = { uDepth: { value: null as DepthTexture | null }, uStep: { value: 16 }, uFar: { value: 0 } }
  const quad = new Mesh(new PlaneGeometry(2, 2), new ShaderMaterial({ uniforms: u, depthTest: false, depthWrite: false, blending: NoBlending, vertexShader: 'void main() { gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: `uniform highp sampler2D uDepth; uniform int uStep; uniform float uFar;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy) * uStep, most = textureSize(uDepth, 0) - 1; float f = 1. - uFar;
  for (int y = 0; y < uStep; y++) for (int x = 0; x < uStep; x++) { float d = texelFetch(uDepth, min(p + ivec2(x, y), most), 0).r; f = uFar > .5 ? max(f, d) : min(f, d); }
  uint b = floatBitsToUint(f); gl_FragColor = vec4(uvec4(b, b >> 8, b >> 16, b >> 24) & 255u) / 255.;
}` })), stage = new Scene(), flat = new OrthographicCamera(), then = { at: new Matrix4(), from: new Vector3(), lens: new Matrix4(), view: new Matrix4(), turned: false, ray: new Float64Array(9), gaze: new Quaternion(), time: 0 }, way = new Vector3(), unturn = new Quaternion(); let raw = new Float32Array(0)
  quad.frustumCulled = false; stage.add(quad); stage.matrixWorldAutoUpdate = false
  /** After the scene is drawn: shrink its depth, and have it sent. */
  const take = () => {
    const t = ctx.target; if (!t?.depthTexture || !t.resolveDepthBuffer || renderer.getRenderTarget() !== t) return
    const c = ctx.camera, step = Math.max(Math.ceil(t.width / 160), 4), w = Math.ceil(t.width / step), h = Math.ceil(t.height / step), reversed = renderer.state.buffers.depth.getReversed()
    if (small.width !== w || small.height !== h) small.setSize(w, h)
    u.uDepth.value = t.depthTexture; u.uStep.value = step; u.uFar.value = reversed ? 0 : 1; renderer.setRenderTarget(small); renderer.render(stage, flat)
    const buffer = gl.createBuffer()! /* a new one each time: Chrome complains when one is written again */; gl.bindBuffer(gl.PIXEL_PACK_BUFFER, buffer); gl.bufferData(gl.PIXEL_PACK_BUFFER, w * h * 4, gl.STREAM_READ); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, 0); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null)
    coming = { sync: mark(gl), since: 0, buffer, w, h, wide: t.width / step, high: t.height / step }; renderer.setRenderTarget(t)
    // everything seen from the eye: a point is then turned, not moved
    then.from.setFromMatrixPosition(c.matrixWorld); then.gaze.copy(c.quaternion); then.time = performance.now(); then.lens.copy(c.projectionMatrix); then.turned = reversed; then.view.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse); then.at.copy(c.matrixWorldInverse).setPosition(0, 0, 0).premultiply(c.projectionMatrix)
    const q = c.matrixWorld.elements, P = c.projectionMatrix.elements, sx = 2 * step / t.width / P[0], sy = 2 * step / t.height / P[5], ox = (-1 + P[8]) / P[0], oy = (-1 + P[9]) / P[5] // the way through (column, row), one metre ahead: right * (ox + sx * column) + up * (oy + sy * row) - backward
    for (let k = 0; k < 3; k++) { then.ray[k * 3] = q[k] * ox + q[4 + k] * oy - q[8 + k]; then.ray[k * 3 + 1] = q[k] * sx; then.ray[k * 3 + 2] = q[4 + k] * sy }
  }
  /** We have moved on since the picture was taken, and go on until the next one is here: what is near shifts against what is behind it, and uncovers some of that. So each square gets the farthest of what lies on the way that its own thing has come. */
  const drift = () => {
    const s = Math.max(performance.now() - then.time, 5), c = then.lens.elements; way.copy(ctx.camera.position).sub(from); if (way.lengthSq() < 1e-6) return
    if (way.lengthSq() > 900) { far.fill(0); return } // another place
    way.multiplyScalar(2 + Math.min(cost * 12, 100) / s).applyQuaternion(unturn.copy(gaze).conjugate()); if (raw.length !== far.length) raw = new Float32Array(far.length); raw.set(far)
    for (let j = 0, i = 0; j < H; j++) for (let x = 0; x < W; x++, i++) {
      const v = raw[i], sx = v * (-((x + .5) / wide * 2 - 1) * way.z - c[0] * way.x) * wide / 2, sy = v * (-((j + .5) / high * 2 - 1) * way.z - c[5] * way.y) * high / 2, long = Math.max(Math.abs(sx), Math.abs(sy)); if (long < .2) continue // in squares
      for (let k = 1, n = Math.min(Math.ceil(long), 24), least = v; k <= n; k++) { const q = raw[Math.min(Math.max(Math.round(j - sy / long * k), 0), H - 1) * W + Math.min(Math.max(Math.round(x - sx / long * k), 0), W - 1)]; if (q < least) far[i] = least = q }
    }
  }
  /** It has come: look at every box anew. */
  land = () => {
    if (landed === frame || !coming) return
    landed = frame; if (!coming.since) { if (!coming.sync.passed()) return; coming.since = performance.now() }
    if (coming.tail && !coming.tail.passed() && performance.now() - coming.since < Math.min(Math.max(cost * 20, 40), 150)) return // fetching waits for all that was sent before it: better when the graphics process has caught up
    coming.tail?.drop(); const { sync, buffer, w, h } = coming; ({ wide, high } = coming); coming = undefined
    if (far.length !== w * h) { far = new Float32Array(w * h); CW = Math.ceil(w / 4); CH = Math.ceil(h / 4); coarse = new Float32Array(CW * CH) } W = w; H = h
    const t0 = performance.now(); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, buffer); gl.getBufferSubData(gl.PIXEL_PACK_BUFFER, 0, far); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null); gl.deleteBuffer(buffer); sync.drop(); taken = performance.now(); cost += (taken - t0 - cost) * .2
    const e = then.lens.elements, k = (then.turned ? 1 : 2) / e[14], o = (e[10] - (then.turned ? 0 : 1)) / e[14]; for (let i = 0; i < far.length; i++) far[i] = far[i] * k + o
    at.copy(then.at); from.copy(then.from); gaze.copy(then.gaze); ray.set(then.ray); stands = then.view.equals(was); drift(); coarse.fill(1e9)
    for (let j = 0, i = 0; j < h; j++) for (let x = 0; x < w; x++, i++) { const c = (j >> 2) * CW + (x >> 2); if (far[i] < coarse[c]) coarse[c] = far[i] }
    const other = swings(ctx)
    for (const [key, p] of probes) { if (!live(p)) { if (clock - p.asked > KEEP) probes.delete(key); continue } const hides = covered(p.box) && !(sticks & other); p.out = sticks; if (hides !== p.hides) { p.hides = hides; changes++ } }
  }
  const after = scene.onAfterRender
  scene.onAfterRender = (r, s, camera, ...rest) => {
    after.call(scene, r, s, camera, ...rest); if (camera !== ctx.camera || r.getRenderTarget() !== (ctx.target ?? null)) return
    frame++; ctx.camera.getWorldPosition(eye); swings(ctx); if (frame % 20 === 1) { const now = eye.y - (ctx.groundAt(eye.x, eye.z) ?? 0) < TOP; if (now !== low) { low = now; changes++; if (!low) for (const p of probes.values()) p.hides = false } }
    if (looks()) take(); else if (coming) { coming.tail?.drop(); coming.tail = mark(gl) }
  }
}
/** For tests: nothing is hidden until asked anew; forget(false) = nothing at all, until forget(true). */
export const forget = (on = true) => { hiding.on = on; probes.clear(); changes++; taken = -1e9 }
