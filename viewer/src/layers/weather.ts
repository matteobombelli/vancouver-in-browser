import { SRGBColorSpace, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { day } from '../core/day'
import { quality } from '../core/quality'
import { weather } from '../core/weather'
import { life } from '../layers-lib/life/host'
import { LOOK, MOVE, SLOTS, WHAT } from '../layers-lib/life/state'
import { BOX, DROPS, fall, PACES, SPLASH, SPLASHES } from '../layers-lib/weather/fall'
// Rain, snow and splashes round the camera. Sky, haze and light are in layers/sky.ts; wet and white ground in core/day.ts and layers-lib/weather/wet.ts. In fair weather nothing here is drawn or worked out.
const make: LayerFactory = ctx => {
  const { drops, splashes, own } = fall(), was = new Vector3(NaN), go = new Vector3(), v = new Vector3(), tint = { r: 0, g: 0, b: 0 }, gone = PACES.map(() => new Vector3()); let version = -1
  ctx.scene.add(drops, splashes)
  /** the six nearest headlights in front of the camera light the rain before them */
  function beams(eye: Vector3) {
    const f = life().vehicles; if (f.version === version) return; version = f.version
    const near: [number, number][] = []; for (let i = 0; i < SLOTS; i++) if (f.look[i * LOOK + WHAT] >= 0) { const k = i * MOVE, d = Math.hypot(f.move[k] - eye.x, f.move[k + 2] - eye.z); if (d < 45 && Math.abs(f.move[k + 1] - eye.y) < 20) near.push([d, k]) }
    near.sort((a, b) => a[0] - b[0]); own.uBeams.value.forEach((b, i) => { const k = near[i]?.[1]; if (k === undefined) b.set(0, -1e4, 0, 0); else { const yaw = f.move[k + 3]; b.set(f.move[k] - Math.sin(yaw) * 2, f.move[k + 1] + .7, f.move[k + 2] - Math.cos(yaw) * 2, yaw) } })
  }
  return {
    name: 'weather',
    update(dt, camera) {
      const n = weather.now, falls = n.rain + n.snow, eye = camera.position
      if (falls < .002) { drops.visible = splashes.visible = false; was.x = NaN; return }
      if (!(dt > 0)) dt = 1e-3
      if (!(eye.distanceTo(was) < 400 * dt + 1)) was.copy(eye); go.lerp(v.subVectors(eye, was).divideScalar(dt), 1 - Math.exp(-dt * 25)); was.copy(eye); own.uGo.value.copy(go)
      const snow = n.snow / falls, w = weather.u.uWind.value, gust = 1 + .22 * Math.sin(day.u.uDayTime.value * .7) + .12 * Math.sin(day.u.uDayTime.value * 1.9), side = (snow > .5 ? .95 : .8) * gust, down = snow > .5 ? 1.25 : 6 + 1.6 * Math.min(Math.sqrt(n.rain), 1)
      PACES.forEach((k, i) => {
        const f = own.uFall.value[i].set(w.x * side, -down * k, w.y * side), g = gone[i].addScaledVector(f, dt)
        BOX.forEach((b, s) => { const m = (a: number) => ((a % b) + b) % b; own.uGone.value[s * PACES.length + i].set(m(g.x - eye.x), m(g.y - eye.y), m(g.z - eye.z)) })
      })
      own.uFlakes.value = snow; ctx.scene.fog!.color.getRGB(tint, SRGBColorSpace); own.uAir_.value.set(tint.r, tint.g, tint.b); own.uMid.value.set(eye.x % SPLASH, eye.z % SPLASH)
      own.uPixel.value = 2 / (camera.projectionMatrix.elements[5] * ctx.canvas.height); const high = eye.y - (ctx.groundAt(eye.x, eye.z) ?? 0); own.uKnown.value = high < 140 ? 1 : 0; own.uSee.value = Math.min(falls * 40, 1)
      const much = Math.min(snow > .5 ? .35 + n.snow : .18 + .82 * Math.sqrt(n.rain), 1) * Math.min(falls * 25, 1) * quality.range
      drops.geometry.instanceCount = Math.round(DROPS * much); drops.visible = true
      splashes.geometry.instanceCount = Math.round(SPLASHES * Math.min(Math.sqrt(n.rain) * 1.1, 1) * quality.range); splashes.visible = n.rain > .01 && high < 14
      if (day.u.uDayNight.value > .1) beams(eye)
    },
  }
}
export default make
