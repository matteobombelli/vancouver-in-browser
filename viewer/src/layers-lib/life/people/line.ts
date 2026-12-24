import { day } from '../../../core/day'
import { Fleet } from '../host'
import { LOOK, MOVE, POSE, SLOTS, STEP, WRAP } from '../state'
import { ACT, GEAR } from './kinds'
/** For trying out the bodies without the simulation: ?people=line everyone in a row in front of the camera, =acts every act, =gear everything they carry, =dogs dogs and their owners, =crowd two hundred at random. More in the address: seed, n, v (m/s), yaw, x, y, z, act (several with commas: a new one every 3 s), gear, body, seat, wide, spin (rad/s), climb (PITCH), born (s from now). */
export function trial(mode: string, groundAt: (x: number, z: number) => number | null, eye: { x: number; y: number; z: number }) {
  const f = new Fleet(), q = new URLSearchParams(location.search), first = +(q.get('seed') ?? 1), look = new Float32Array(SLOTS * LOOK).fill(-1), n = q.has('n') && mode !== 'crowd' ? +q.get('n')! : mode === 'crowd' ? +(q.get('n') ?? 200) : mode === 'acts' ? ACT.length : mode === 'gear' ? GEAR.length : mode === 'dogs' ? 16 : 24
  const act = (s: string) => Math.max(ACT.indexOf(s as never), 0), x0 = +(q.get('x') ?? eye.x), z0 = +(q.get('z') ?? eye.z - 4), y0 = q.has('y') ? +q.get('y')! : undefined, pace = +(q.get('v') ?? 0), yaw = +(q.get('yaw') ?? 180) * Math.PI / 180, only = q.get('act')?.split(','), spin = +(q.get('spin') ?? 0), climb = +(q.get('climb') ?? 0), born = q.has('born') ? day.u.uDayTime.value + +q.get('born')! : -9, carry = q.get('gear')
  const dice = (i: number) => { const s = Math.sin(i * 127.1 + first * 11.7) * 43758.5453; return s - Math.floor(s) }, way = new Float32Array(SLOTS); let from = -1, t = 0
  for (let i = 0; i < n; i++) look.set(mode === 'dogs' ? [i % 2 ? 5 : i % 4 ? 1 : 0, (first * 977 + i * 7919) % 65536, i % 2 ? i - 1 : 9, -9] : [mode === 'line' && !q.has('body') ? i % 5 : mode === 'line' ? +q.get('body')! : mode === 'crowd' ? (dice(i) < .46 ? 0 : dice(i) < .9 ? 1 : dice(i) < .95 ? 2 : dice(i) < .98 ? 3 : 4) : i % 2, (first * 977 + i * 7919) % 65536, mode === 'gear' ? i : carry ? GEAR.indexOf(carry as never) : 0, born], i * LOOK)
  return { fleet: f, update() {
    const now = day.u.uDayTime.value; if (from < 0) from = now - STEP; let guard = 0
    while (now >= from + STEP && guard++ < 4) {
      from += STEP; t += STEP; const o = new Float32Array(SLOTS * MOVE)
      for (let i = 0; i < n; i++) {
        const a = mode === 'dogs' ? (i % 2 && !pace ? ACT.indexOf((['stand', 'sit', 'lie', 'crouch'] as const)[(i >> 1) % 4]) : 2) : mode === 'acts' ? i : only ? act(only[Math.floor(t / 3) % only.length]) : mode === 'gear' && t % 16 < 8 ? 2 : mode === 'gear' ? 0 : 2, seated = mode !== 'dogs' && ['sit', 'sit forward', 'type', 'swing'].includes(ACT[a]) || q.has('seat'), v = seated ? 0 : mode === 'crowd' ? (i % 4 ? 1.1 + dice(i + 900) * .5 : 0) : mode === 'gear' ? (a ? 0 : 1.3) : mode === 'dogs' ? pace : mode === 'acts' ? (a === 0 ? 1.35 : a === 1 ? 3 : 0) : pace, h = seated ? +(q.get('seat') ?? .45) : 0; way[i] = (way[i] + v * STEP) % WRAP
        let x = x0 + (i - (n - 1) / 2) * 1.1, z = z0, r = yaw + spin * t; if (mode === 'crowd') { const d = +(q.get('wide') ?? 18); r = dice(i + 50) * 7; const ox = (dice(i + 10) - .5) * 2 * d, oz = (dice(i + 20) - .5) * 2 * d; x = x0 + ((ox - Math.sin(r) * v * t + 99 * d) % (2 * d)) - d; z = z0 - d + ((oz - Math.cos(r) * v * t + 99 * d) % (2 * d)) - d }
        if (mode === 'dogs' && i % 2) { x -= .55; z += .5 } const y = y0 ?? groundAt(x, z) ?? eye.y - 1.65; o.set([x, y + h, z, r, seated ? h : climb, v, way[i], (t < .15 ? 1 : 0) + a * POSE], i * MOVE)
      }
      f.next(o.buffer, t < .15 ? look : undefined)
    }
    f.u.uLifeMix.value = Math.min((now - from) / STEP, 1)
  } }
}
