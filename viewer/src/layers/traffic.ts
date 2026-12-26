import { BufferAttribute, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry, IntType, Mesh, PlaneGeometry, Vector3, type Material, type PerspectiveCamera } from 'three'
import type { LayerFactory } from '../core/types'
import { day } from '../core/day'
import { quality } from '../core/quality'
import { moving } from '../core/shade'
import { weather } from '../core/weather'
import { life } from '../layers-lib/life/host'
import { LOOK, MOVE, SLOTS, SPEED, WHAT, X, Y, Z } from '../layers-lib/life/state'
import { bodies, glows, patches, pools, screen, shades, sprays } from '../layers-lib/life/vehicles/draw'
import { skies } from '../layers-lib/life/vehicles/paint'
import { KINDS } from '../layers-lib/life/vehicles/kinds'
import { AHEAD, Looks, POOL, TEXELS } from '../layers-lib/life/vehicles/looks'
import { CORNERS, GRADES, kit, QUADS } from '../layers-lib/life/vehicles/pack'
import { signs } from '../layers-lib/life/vehicles/signs'
/** Everything that drives or cycles. The simulation (layers-lib/life) says where each is; here it is only decided, ten times a second, who is drawn and how finely. */
const GRADE = [14, 45, 120], FAR = 1700, PATCH = 500, SUN = 85, SPRAY = 250 // metres: where a coarser model takes over (those of the parked cars), and where bodies, soft patches, real shadows and spray end
const PIECES = 6500, SHADES = 2000 // most pieces of models at once
const make: LayerFactory = async ctx => {
  const h = life(), f = h.vehicles, looks = new Looks(), words = signs(), work = kit()
  let made = work.next(); for (let t = performance.now(); !made.done; made = work.next()) if (performance.now() - t > 5) { await new Promise(r => setTimeout(r)); t = performance.now() }
  const { corners, joints, pieces, blank } = made.value, u = { ...f.u, ...day.u, ...weather.u, ...skies, uLamps: { value: 0 }, uKit: { value: corners }, uJoints: { value: joints }, uLooks: { value: looks.texture }, uWords: { value: words.texture }, uReach: { value: FAR } }
  const list = (n: number, C: typeof Int32Array | typeof Int16Array) => { const a = new InstancedBufferAttribute(new C(n), 1); a.gpuType = IntType; a.setUsage(DynamicDrawUsage); return a }
  const mesh = (g: InstancedBufferGeometry, m: Material) => { const o = new Mesh(g, m); o.frustumCulled = false; g.instanceCount = 0; ctx.scene.add(o); return o }
  // one piece: QUADS quads, whose corners only know their number
  const piece = (a: InstancedBufferAttribute) => { const g = new InstancedBufferGeometry(), at = new Float32Array(CORNERS * 3), i: number[] = []; for (let c = 0; c < CORNERS; c++) at[c * 3] = c; for (let q = 0; q < QUADS; q++) i.push(...[0, 1, 2, 0, 2, 3].map(c => q * 4 + c)); g.setAttribute('position', new BufferAttribute(at, 3)); g.setAttribute('normal', new BufferAttribute(new Int8Array(CORNERS * 3), 3)) /* never read, but without it three shades flat */; g.setIndex(i); g.setAttribute('aPiece', a); return g }
  const some = list(PIECES, Int32Array), body = mesh(piece(some), bodies(u)); body.receiveShadow = true; body.renderOrder = -1 // first: what they hide of the road and the houses is then not drawn at all
  const cast = list(SHADES, Int32Array), depth = shades(u), shade = mesh(piece(cast), body.material as Material); shade.customDepthMaterial = depth; shade.layers.set(30); moving(shade) // seen by the sun only; the bodies' material is never drawn here, but with `depth` in its place that was built twice
  const near = list(SLOTS, Int16Array), plane = new PlaneGeometry(1, 1).rotateX(-Math.PI / 2), flat = new InstancedBufferGeometry(); flat.setAttribute('position', plane.attributes.position); flat.setIndex(plane.index); flat.setAttribute('aSlot', near); const patch = mesh(flat, patches(u)); patch.renderOrder = 1
  const all = list(SLOTS, Int16Array), dots = new InstancedBufferGeometry(), spots: number[] = [], tris: number[] = []; for (let i = 0; i < 10; i++) { for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) spots.push(x, y, i); tris.push(...[0, 1, 2, 0, 2, 3].map(c => i * 4 + c)) }
  dots.setAttribute('position', new BufferAttribute(new Float32Array(spots), 3)); dots.setIndex(tris); dots.setAttribute('aSlot', all); const glow = mesh(dots, glows(u)); glow.renderOrder = 10
  const lit = list(SLOTS, Int16Array), strip = new InstancedBufferGeometry(), rows: number[] = [], faces: number[] = []; for (const lamp of [-1, 1]) for (let r = 0; r <= AHEAD.length; r++) { const n = rows.length / 3; if (r) faces.push(n - 2, n - 1, n, n - 1, n + 1, n); rows.push(-1, r, lamp, 1, r, lamp) }
  strip.setAttribute('position', new BufferAttribute(new Float32Array(rows), 3)); strip.setIndex(faces); strip.setAttribute('aSlot', lit); const count = mesh(strip, pools(u, true)), pool = mesh(strip, pools(u, false)); count.renderOrder = 2; pool.renderOrder = 2.01
  const wakes = list(SLOTS, Int16Array), cloud = new InstancedBufferGeometry(), face = new PlaneGeometry(1, 1); cloud.setAttribute('position', face.attributes.position); cloud.setIndex(face.index); cloud.setAttribute('aSlot', wakes); const spray = mesh(cloud, sprays(u)); spray.renderOrder = 3
  const grade = new Uint8Array(SLOTS).fill(GRADES - 1), gaze = new Vector3(), looked = new Vector3(), stood = new Vector3(1e9, 0, 0)
  let version = -1, less = 1
  const send = (o: Mesh, a: InstancedBufferAttribute, n: number) => { (o.geometry as InstancedBufferGeometry).instanceCount = n; o.visible = n > 0; if (n) { a.clearUpdateRanges(); a.addUpdateRange(0, n); a.needsUpdate = true } }
  cast.array[0] = blank << 13; send(shade, cast, 1) // always one, empty or not: core/shade.ts builds the program when it first has something to draw, and that must be while loading
  function sort(p: Vector3) {
    const view = ctx.camera as PerspectiveCamera, wide = Math.cos(Math.min(Math.atan(Math.tan(view.fov * Math.PI / 360) * Math.hypot(1, view.aspect)) + .22, 3)) // corner to corner and a little more, so that turning the head shows nothing missing before the next look
    const { move, look } = f, a = some.array, c = cast.array; const night = day.u.uDayNight.value > .01, wet = weather.wet > .03; let n = 0, s = 1, b = 0, g = 0, l = 0, w = 0, blue = false
    for (let i = 0; i < SLOTS; i++) {
      const kind = look[i * LOOK + WHAT]; if (kind < 0) { grade[i] = GRADES - 1; continue }
      const o = i * MOVE, x = move[o + X] - p.x, y = move[o + Y] + 1 - p.y, z = move[o + Z] - p.z, d = Math.sqrt(x * x + y * y + z * z), L = KINDS[kind].L, big = (L > 7 ? 1.6 : 1) * quality.range * less
      if (d > FAR) { grade[i] = GRADES - 1; continue }
      // it must be a little nearer to be drawn finer than to stay so: nothing flickers between two models
      let k = grade[i]; while (k > 0 && d < GRADE[k - 1] * (k > 1 ? big : 1) * .97) k--; while (k < GRADES - 1 && d > GRADE[k] * (k ? big : 1) * 1.03) k++; grade[i] = k
      if (d < SUN) { const e = (kind * GRADES + (d < 40 ? 2 : 3)) * 2, bit = d < 40 ? 0 : 4096, from = pieces[e], to = from + pieces[e + 1]; if (s + to - from <= SHADES) for (let q = from; q < to; q++) c[s++] = i | bit | q << 13 }
      if (d > 30 && x * gaze.x + y * gaze.y + z * gaze.z < d * wide - L) continue
      const e = (kind * GRADES + k) * 2, from = pieces[e], to = from + pieces[e + 1], far = k === GRADES - 1 ? 4096 : 0; if (n + to - from <= PIECES) for (let q = from; q < to; q++) a[n++] = i | far | q << 13
      if (d < PATCH) near.array[b++] = i; if (night && d < POOL) lit.array[l++] = i; if (wet && d < SPRAY && L > 3 && move[o + SPEED] > 3.5) wakes.array[w++] = i; all.array[g++] = i; if (looks.data[i * TEXELS * 4 + 10] % 16 >= 8) blue = true
    }
    less = n > PIECES * .9 ? less * .93 : Math.min(1, less * 1.01); send(body, some, n); send(shade, cast, s); send(patch, near, b); send(glow, all, night || blue || u.uLamps.value > 0 ? g : 0); send(spray, wakes, w); send(pool, lit, l); count.visible = l > 0
  }
  return {
    name: 'traffic', busy: h.busy,
    update(dt, camera) {
      h.update(dt, camera); words.draw(h.signs); ctx.renderer.getDrawingBufferSize(screen); const { rain, snow, sight } = weather.now; u.uLamps.value = Math.max(0, Math.min(1, Math.max((rain - .02) / .02, (snow - .02) / .03, (1700 - sight) / 400))); const p = camera.position; (camera as PerspectiveCamera).getWorldDirection(gaze)
      if (f.version !== version) { version = f.version; looks.step(f, day.u.uDayTime.value, p, day.u.uDayNight.value > .01 ? ctx.groundAt : undefined) } else if (gaze.dot(looked) > .98 && p.distanceToSquared(stood) < 100) return
      looked.copy(gaze); stood.copy(p); sort(p)
    },
  }
}
export default make
