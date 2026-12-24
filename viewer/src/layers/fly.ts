import { Raycaster, Vector2, Vector3 } from 'three'
import type { Material, Mesh } from 'three'
import type { LayerFactory } from '../core/types'
import { ORIGIN } from '../core/types'
import { floorAt, walker } from '../core/solid'
import { land } from '../core/tileset'
import { EYE, walk } from '../layers-lib/walk'

const TOP = 6000, BEYOND = 5000 /* metres past the edge of the land we have */, DAMP = 12, LIMIT = 89 * Math.PI / 180
// code -> [right, up, forward]
const MOVE: Record<string, [number, number, number]> = {
  KeyW: [0, 0, 1], ArrowUp: [0, 0, 1], KeyS: [0, 0, -1], ArrowDown: [0, 0, -1],
  KeyA: [-1, 0, 0], ArrowLeft: [-1, 0, 0], KeyD: [1, 0, 0], ArrowRight: [1, 0, 0],
  KeyE: [0, 1, 0], Space: [0, 1, 0], KeyQ: [0, -1, 0], KeyC: [0, -1, 0],
}
const clamp = (v: number, a: number, b: number) => Math.min(Math.max(v, a), b)

const make: LayerFactory = ctx => {
  const { camera: cam, canvas } = ctx, keys = new Set<string>(), pointers = new Map<number, { x: number, y: number }>()
  const vel = new Vector3(), want = new Vector3(), v = new Vector3(), anchor = new Vector3(), ray = new Raycaster()
  let ground = 0, knownX = 0, knownZ = 0, sampleIn = 0, zoom = 0, anchorAt = -1e9, anchorX = 0, anchorY = 0, twoFingers = false, edge: number[] | undefined
  cam.rotation.reorder('YXZ')

  // ---- on foot (F): the same keys, but on the ground and stopped by walls
  const foot = walk(ctx), stride = { x: 0, z: 0 }, lastAt = new Vector3(), calm = matchMedia('(prefers-reduced-motion: reduce)')
  let descent: { from: Vector3, to: Vector3, tilt: number, t: number } | null = null, jump = false, pending = new URLSearchParams(location.search).has('walk') ? 2.5 : 0
  const start = () => {
    vel.set(0, 0, 0); zoom = 0
    if (cam.position.y - ground < 3) { foot.begin(); lastAt.copy(cam.position); return }
    const b = canvas.getBoundingClientRect(); pick(b.left + b.width / 2, b.top + b.height / 2)
    const far = Math.hypot(anchor.x - cam.position.x, anchor.z - cam.position.z) > 900, to = far ? foot.land(cam.position.x, ground, cam.position.z) : foot.land(anchor.x, anchor.y, anchor.z)
    descent = { from: cam.position.clone(), to: new Vector3(to.x, to.y, to.z), tilt: cam.rotation.x, t: calm.matches ? 1 : 0 }
  }
  const stop = () => { descent = null; if (walker.on) foot.end() }
  walker.toggle = () => { if (walker.on || descent) stop(); else start() }
  const descend = (dt: number) => {
    const d = descent!; d.t = Math.min(d.t + dt / 1.6, 1); const k = d.t * d.t * (3 - 2 * d.t)
    cam.position.lerpVectors(d.from, d.to, k); cam.rotation.x = d.tilt * (1 - k)
    if (d.t === 1) { descent = null; foot.begin(); lastAt.copy(cam.position) }
  }
  const onFoot = (dt: number) => {
    if (lastAt.distanceToSquared(cam.position) > 1) return stop()          // something else moved the camera (a flight to a sight): let it
    let r = 0, f = 0; for (const c of keys) { const m = MOVE[c]; if (m) { r += m[0]; f += m[2] } }
    const run = keys.has('ShiftLeft') || keys.has('ShiftRight'), slow = keys.has('AltLeft') || keys.has('ControlLeft'), q = Math.hypot(r, f) || 1, pace = (run ? 8 : slow ? 1.2 : 3) / q, cs = Math.cos(cam.rotation.y), sn = Math.sin(cam.rotation.y)
    want.set((r * cs - f * sn) * pace, 0, (-r * sn - f * cs) * pace)
    vel.lerp(want, 1 - Math.exp(-14 * dt))
    foot.step(dt, vel.x * dt + stride.x, vel.z * dt + stride.z, jump); jump = false; stride.x = stride.z = 0
    lastAt.copy(cam.position)
  }
  /** Finger or wheel: metres to the right and ahead. */
  const nudge = (right: number, ahead: number) => { const cs = Math.cos(cam.rotation.y), sn = Math.sin(cam.rotation.y); stride.x += right * cs - ahead * sn; stride.z += -right * sn - ahead * cs }

  const limit = () => {
    const p = cam.position; edge ??= land()
    if (edge) { p.x = clamp(p.x, edge[0] - BEYOND, edge[2] + BEYOND); p.z = clamp(p.z, edge[1] - BEYOND, edge[3] + BEYOND) }
    p.y = clamp(p.y, ground + EYE, Math.max(TOP, ground + EYE))
  }
  /** The world point under a screen position: what is drawn there, else the ground plane, else a point ahead. */
  const pick = (x: number, y: number) => {
    const b = canvas.getBoundingClientRect(), h = Math.max(cam.position.y - ground, 10)
    cam.updateMatrixWorld()
    ray.camera = cam
    ray.setFromCamera(new Vector2((x - b.left) / b.width * 2 - 1, 1 - (y - b.top) / b.height * 2), cam)
    // a mesh that writes no depth is a backdrop (the sky dome), not something to fly toward
    const hit = ray.intersectObjects(ctx.scene.children, true).find(h => (h.object as Mesh<any, Material>).material?.depthWrite !== false)?.distance
    const flat = ray.ray.direction.y < -.01 ? (ground - cam.position.y) / ray.ray.direction.y : Infinity
    ray.ray.at(clamp(hit ?? Math.min(flat, h * 5), 1, 8000), anchor)
  }
  /** l > 0 goes toward the anchor by the fraction 1 - e^-l of what is left, l < 0 backs away. */
  const dolly = (l: number) => {
    v.subVectors(anchor, cam.position)
    const d = v.length(), step = Math.min(Math.max(d, 8) * (1 - Math.exp(-l)), Math.max(d - 2, 0))
    if (d > .01) cam.position.addScaledVector(v, step / d)
    limit()
  }

  const typing = (t: EventTarget | null) => t instanceof HTMLElement && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))
  const release = () => { keys.clear(); pointers.clear(); twoFingers = false }
  addEventListener('blur', release)
  addEventListener('keydown', e => {
    if (e.metaKey) return keys.clear() // macOS sends no keyup while Cmd is held
    if (typing(e.target)) return
    if (e.code === 'KeyF' && !e.repeat && !e.ctrlKey && !e.altKey) return walker.toggle!()
    if (walker.on && e.code === 'Space' && !e.repeat) jump = true
    if (MOVE[e.code]) e.preventDefault()
    else if (/^(Shift|Control|Alt)/.test(e.code)) { if (e.code.startsWith('Alt')) e.preventDefault() }
    else return
    keys.add(e.code)
  })
  addEventListener('keyup', e => { keys.delete(e.code) })

  canvas.style.touchAction = 'none'
  canvas.addEventListener('contextmenu', e => e.preventDefault())
  canvas.addEventListener('pointerdown', e => {
    if (e.pointerType === 'mouse' && e.button !== 0) return
    canvas.focus()
    try { canvas.setPointerCapture(e.pointerId) } catch { /* synthetic event */ }
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY })
    zoom = 0
    if (pointers.size === 2) {
      twoFingers = true
      const [a, b] = [...pointers.values()]
      pick((a.x + b.x) / 2, (a.y + b.y) / 2)
    }
  })
  const lift = (e: PointerEvent) => { pointers.delete(e.pointerId); if (!pointers.size) twoFingers = false }
  canvas.addEventListener('pointerup', lift)
  canvas.addEventListener('pointercancel', lift)
  canvas.addEventListener('lostpointercapture', lift)
  canvas.addEventListener('pointermove', e => {
    const p = pointers.get(e.pointerId)
    if (!p) return
    const dx = e.clientX - p.x, dy = e.clientY - p.y
    // radians per pixel at the screen centre: the world follows the finger
    const k = 2 * Math.tan(cam.fov * Math.PI / 360) / canvas.clientHeight
    if (!twoFingers) {
      cam.rotation.y += dx * k
      cam.rotation.x = clamp(cam.rotation.x + dy * k, -LIMIT, LIMIT)
      p.x = e.clientX; p.y = e.clientY
    } else if (pointers.size === 2) {
      const [a, b] = [...pointers.values()], x0 = (a.x + b.x) / 2, y0 = (a.y + b.y) / 2, d0 = Math.hypot(a.x - b.x, a.y - b.y)
      p.x = e.clientX; p.y = e.clientY
      if (walker.on) return nudge(((a.x + b.x) / 2 - x0) * -.02, ((a.y + b.y) / 2 - y0) * .02)
      const x1 = (a.x + b.x) / 2, y1 = (a.y + b.y) / 2, d1 = Math.hypot(a.x - b.x, a.y - b.y), m = k * cam.position.distanceTo(anchor)
      cam.position.addScaledVector(v.set(1, 0, 0).applyQuaternion(cam.quaternion), -(x1 - x0) * m)
      cam.position.addScaledVector(v.set(0, 1, 0).applyQuaternion(cam.quaternion), (y1 - y0) * m)
      if (d0 > 0 && d1 > 0) dolly(Math.log(d1 / d0))
      limit()
    }
  })
  canvas.addEventListener('wheel', e => {
    e.preventDefault()
    const px = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? innerHeight : 1)
    if (walker.on) return nudge(0, clamp(-px, -100, 100) * .008)
    // one pick per gesture; a trackpad pinch arrives as a ctrl+wheel with tiny deltas
    if (e.timeStamp - anchorAt > 250 || Math.hypot(e.clientX - anchorX, e.clientY - anchorY) > 6) { pick(e.clientX, e.clientY); anchorX = e.clientX; anchorY = e.clientY; zoom = 0 }
    anchorAt = e.timeStamp
    zoom -= clamp(px * (e.ctrlKey && !keys.has('ControlLeft') ? 10 : 1), -300, 300) * .0015
  }, { passive: false })

  const pose = () => {
    const p = cam.position, hd = ((-cam.rotation.y * 180 / Math.PI) % 360 + 360) % 360
    return [p.x + ORIGIN.e, ORIGIN.n - p.z, p.y, hd, cam.rotation.x * 180 / Math.PI].map(n => +n.toFixed(1)).join(',')
  }
  let last = pose(), written = last, still = 0, sinceWrite = 1

  return {
    name: 'fly',
    update(dt) {
      const { x, y, z } = cam.position, jumped = Math.hypot(x - knownX, z - knownZ) > 200
      if ((sampleIn -= dt) <= 0 || jumped) {
        sampleIn = .1; const g = floorAt(x, y, z) ?? ctx.groundAt(x, z)
        if (g != null) { ground = g; knownX = x; knownZ = z } else if (jumped) ground = Math.min(ground, y - EYE)          // nothing loaded here yet: the hill we came from must not lift the camera
      }
      // an address saved on foot: go on walking there, once bridges and walls have had a moment to load
      if (pending && ctx.groundAt(cam.position.x, cam.position.z) !== null && (pending = Math.max(pending - dt, 0)) === 0) { vel.set(0, 0, 0); foot.begin(); lastAt.copy(cam.position) }
      if (descent) descend(dt); else if (walker.on) onFoot(dt); else airborne(dt)

      const near = walker.on ? .1 : clamp(Math.round((cam.position.y - ground) / 10) / 10, .5, 5)
      if (near !== cam.near) { cam.near = near; cam.updateProjectionMatrix() }
      cam.updateMatrixWorld()

      const now = pose()
      still = now === last && !keys.size && !pointers.size ? still + dt : 0
      last = now
      sinceWrite += dt
      if (still > .4 && sinceWrite >= 1 && now !== written) {
        written = now; sinceWrite = 0
        const rest = location.search.slice(1).split('&').filter(s => s && !s.startsWith('at=') && s !== 'walk')
        history.replaceState(history.state, '', `?${[...rest, 'at=' + now, ...(walker.on ? ['walk'] : [])].join('&')}${location.hash}`)
      }
    },
  }
  function airborne(dt: number) {
      const height = cam.position.y - ground
      let r = 0, u = 0, f = 0
      for (const c of keys) { const m = MOVE[c]; if (m) { r += m[0]; u += m[1]; f += m[2] } }
      want.set(r, 0, -f).applyQuaternion(cam.quaternion)
      want.y += u
      if (want.lengthSq() > 1e-6) {
        const has = (k: string) => keys.has(k + 'Left') || keys.has(k + 'Right')
        want.setLength(clamp(.8 * height, 6, 900) * (has('Shift') ? 4 : 1) * (has('Control') || has('Alt') ? .25 : 1))
      } else want.set(0, 0, 0)
      // exact solution of v' = DAMP (want - v), so the distance does not depend on the frame rate
      const decay = Math.exp(-DAMP * dt)
      v.subVectors(vel, want)
      cam.position.addScaledVector(want, dt).addScaledVector(v, (1 - decay) / DAMP)
      vel.copy(want).addScaledVector(v, decay)
      if (!want.lengthSq() && vel.length() < .02 * clamp(.8 * height, 6, 900)) vel.set(0, 0, 0)
      if (zoom) {
        const l = Math.abs(zoom) < .002 ? zoom : zoom * (1 - Math.exp(-14 * dt))
        zoom -= l
        dolly(l)
        sampleIn = Math.min(sampleIn, .1)
      }
      limit()
  }
}
export default make
