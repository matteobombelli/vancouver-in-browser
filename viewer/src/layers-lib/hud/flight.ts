import type { PerspectiveCamera } from 'three'
import { crest } from '../../core/tileset'

const CRUISE = 300 // clears the tallest tower downtown (tops out near 240 m)
const clamp = (v: number) => Math.min(Math.max(v, 0), 1)
const ease = (t: number) => { t = clamp(t); return t * t * t * (t * (t * 6 - 15) + 10) }

/** Up, across, down. `step` returns false once it has arrived. */
export function flight(cam: PerspectiveCamera, x: number, y: number, z: number, yaw: number, pitch: number) {
  const from = cam.position.clone(), yaw0 = cam.rotation.y, pitch0 = cam.rotation.x
  const turn = Math.atan2(Math.sin(yaw - yaw0), Math.cos(yaw - yaw0))
  const dist = Math.hypot(x - from.x, z - from.z), top = Math.max(from.y, y, dist > 30 ? Math.max(CRUISE + dist * .08, crest(from.x, from.z, x, z) + 200) : 0)
  const time = Math.min(2 + Math.hypot(dist, y - from.y) / 900, 7)   // slow enough for the streets on the way to appear
  let t = 0
  return (dt: number) => {
    t = Math.min(t + dt / time, 1)
    const across = ease((t - .2) / .6), all = ease(t)
    const height = t < .5 ? from.y + (top - from.y) * ease(t / .3) : top + (y - top) * ease((t - .7) / .3)
    cam.position.set(from.x + (x - from.x) * across, height, from.z + (z - from.z) * across)
    cam.rotation.set(pitch0 + (pitch - pitch0) * all, yaw0 + turn * all, 0, 'YXZ')
    cam.updateMatrixWorld()
    return t < 1
  }
}
