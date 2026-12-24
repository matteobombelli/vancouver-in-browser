import { weather } from '../../core/weather'
import { DataTexture, FloatType, NearestFilter, RGBAFormat, Vector3, type Camera } from 'three'
import { ORIGIN } from '../../core/types'
import { day } from '../../core/day'
import { quality } from '../../core/quality'
import { walker } from '../../core/solid'
import { seen } from '../../core/tileset'
import { LOOK, MOVE, ROW, SLOTS, STEP, WHAT, type Order, type State } from './state'
/** Runs the simulation and keeps its last two states in textures; the vertex shader moves everything smoothly from one to the other (POSE). */
const REACH = { roads: 1600, walks: 700 } // metres from the camera within which tiles are kept
const page = (texels: number) => { const t = new DataTexture(new Float32Array(SLOTS * texels * 4), ROW * texels, SLOTS / ROW, RGBAFormat, FloatType); t.minFilter = t.magFilter = NearestFilter; t.generateMipmaps = false; t.needsUpdate = true; return t }
export class Fleet {
  private was = page(MOVE / 4); private is = page(MOVE / 4); private how = page(LOOK / 4)
  /** For every material that uses POSE. */ readonly u = { uLifeWas: { value: this.was }, uLifeIs: { value: this.is }, uLifeLook: { value: this.how }, uLifeMix: { value: 0 } }
  /** The newest state, MOVE numbers a slot, and each slot's looks: read them to decide what is drawn how finely. */ move = this.is.image.data as unknown as Float32Array; look = this.how.image.data as unknown as Float32Array
  /** Grows with every state (10 a second): sort the slots into lists then, not every frame. */ version = 0
  constructor() { for (let i = 0; i < SLOTS; i++) this.look[i * LOOK + WHAT] = -1 }
  next(b: ArrayBuffer, look?: Float32Array) {
    [this.was, this.is] = [this.is, this.was]; (this.is.image.data as unknown as Float32Array).set(new Float32Array(b)); this.is.needsUpdate = true
    this.move = this.is.image.data as unknown as Float32Array; this.u.uLifeWas.value = this.was; this.u.uLifeIs.value = this.is
    if (look) { this.look.set(look); this.how.needsUpdate = true }
    this.version++
  }
}
/** GLSL for a vertex shader; give it fleet.u. `pose(slot)` sets the rest; then world = lifeTurn * own + lifeAt, normals: lifeTurn * normal. Things face -z, stand on y = 0. */
export const POSE = /* glsl */`
uniform highp sampler2D uLifeWas, uLifeIs, uLifeLook; uniform float uLifeMix;
vec3 lifeAt; mat3 lifeTurn; vec4 lifeLook; /* what, seed, more, born */ float lifeSpeed, lifeWay, lifeYawing; /* rad/s */ int lifeBits;
void pose(int slot) {
  ivec2 at = ivec2((slot & ${ROW - 1}) * 2, slot / ${ROW}), then = at + ivec2(1, 0);
  vec4 a = texelFetch(uLifeWas, at, 0), b = texelFetch(uLifeIs, at, 0), c = texelFetch(uLifeWas, then, 0), d = texelFetch(uLifeIs, then, 0);
  lifeLook = texelFetch(uLifeLook, ivec2(slot & ${ROW - 1}, slot / ${ROW}), 0); lifeBits = int(d.w + .5); if ((lifeBits & 1) == 1) { a = b; c = d; }
  float turn = mod(b.w - a.w + 3.14159265, 6.2831853) - 3.14159265, yaw = a.w + turn * uLifeMix, pitch = mix(c.x, d.x, uLifeMix), on = d.z - c.z; if (on < -512.) on += 1024.;
  lifeAt = mix(a.xyz, b.xyz, uLifeMix); lifeSpeed = mix(c.y, d.y, uLifeMix); lifeWay = c.z + on * uLifeMix; lifeYawing = turn / ${STEP.toFixed(2)};
  float s = sin(yaw), k = cos(yaw), p = sin(pitch), q = cos(pitch); lifeTurn = mat3(k, 0., -s, s * p, q, k * p, s * q, -p, k * q);
}
`
interface Host { vehicles: Fleet; people: Fleet; /** route signs, by the number in MORE */ signs: string[]; counts: number[]; /** ms the last step took in the worker */ ms: number; busy(): boolean; /** the railways' level crossings, once (sim/world.ts, `rails`) */ rails(gate: Int32Array, shut0: Uint32Array, shut: Uint16Array): void; /** Call it every frame from every layer; only the first call of a frame counts. */ update(dt: number, camera: Camera): void }
let host: Host | undefined
export function life(): Host {
  if (host) return host
  const worker = new Worker(new URL('./life.worker.ts', import.meta.url), { type: 'module' }), say = (o: Order, give: Transferable[] = []) => worker.postMessage(o, give)
  type Near = { layer: 'roads' | 'walks'; name: string; x: number; z: number; note: any; state: 'away' | 'coming' | 'here' }
  const all: Near[] = [], gaze = new Vector3(), spare: ArrayBuffer[][] = [0, 1, 2].map(() => [0, 1].map(() => new ArrayBuffer(SLOTS * MOVE * 4)))
  let ready: State | undefined, asked = false, clock = 0, from = 0, coming = 1, started = false, shown = 0, full = 3 /* so many states must have been shown before all that came is alive */, frame = -1
  const h: Host = host = {
    vehicles: new Fleet(), people: new Fleet(), signs: [], counts: [0, 0], ms: 0, rails: (gate, shut0, shut) => say({ type: 'rails', gate, shut0, shut }), busy: () => coming > 0 || started && shown < full,
    update(dt, camera) {
      if (frame === (frame = day.u.uDayTime.value) && dt) return
      if (!started) return
      const p = camera.position
      for (const t of all) {
        const d = Math.hypot(Math.max(Math.abs(t.x - p.x) - 750, 0), Math.max(Math.abs(t.z - p.z) - 750, 0)), reach = REACH[t.layer]
        if (t.state === 'away' && d < reach) {
          t.state = 'coming'; coming++
          fetch(`/tiles/${t.layer}/${t.name}.bin`).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.arrayBuffer() })
            .then(data => { t.state = 'here'; say({ type: 'tile', layer: t.layer, name: t.name, x: t.x, z: t.z, note: t.note, data }, [data]); full = shown + 9 }).catch(e => console.error('life tile failed', t.layer, t.name, e)).finally(() => coming--)
        } else if (t.state === 'here' && d > reach + 600) { t.state = 'away'; say({ type: 'drop', layer: t.layer, name: t.name }) }
      }
      clock += dt
      if (ready && clock >= from + STEP) { // the state to come has been reached: the next one takes its place
        const s = ready; ready = undefined; from = clock > from + 3 * STEP ? clock : from + STEP; shown++
        h.vehicles.next(s.moves[0], s.looks?.[0]); h.people.next(s.moves[1], s.looks?.[1]); if (s.signs) h.signs = s.signs; h.counts = s.counts; h.ms = s.ms; spare.push([...s.moves])
      }
      h.vehicles.u.uLifeMix.value = h.people.u.uLifeMix.value = Math.min((clock - from) / STEP, 1)
      if (!asked && !ready && spare.length) {
        const moves = spare.pop()!; asked = true; camera.getWorldDirection(gaze)
        say({ type: 'step', moves, now: { time: (day.u.uDayTime.value + Math.max(from + 2 * STEP - clock, 0)) % 3600, hour: day.hour, night: day.u.uDayNight.value, eye: [p.x, p.y, p.z], gaze: [gaze.x, gaze.y, gaze.z], range: quality.range, foot: walker.on, rain: weather.now.rain, snow: weather.now.snow, wet: weather.wet, warm: weather.now.warm } }, moves)
      }
    },
  }
  worker.onmessage = ({ data }: MessageEvent<State>) => { ready = data; asked = false }
  worker.onerror = e => console.error('life worker', e.message, e.filename, e.lineno)
  // the view itself comes first
  Promise.race([seen, new Promise(r => setTimeout(r, 6000))]).then(() => Promise.all((['roads', 'walks'] as const).map(async layer => {
    const r = await fetch(`/tiles/${layer}/index.json`); if (!r.ok || !r.headers.get('content-type')?.includes('json')) return
    for (const [name, note] of Object.entries((await r.json()).tiles as Record<string, any>)) { const [e, n] = name.split('_').map(Number); all.push({ layer, name, x: e - ORIGIN.e + 750, z: ORIGIN.n - n - 750, note, state: 'away' }) }
  }))).catch(e => console.error('life', e)).finally(() => { started = true; coming-- })
  return h
}
