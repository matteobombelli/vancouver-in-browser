import { ORIGIN, type Ctx } from '../../core/types'
import type { Around, Job } from './map'
import { Scene, type Shots } from './scene'
import type { Heard } from './voice'
import mixer from './worklet?worker&url'
/** Joins the three: the scene here, the worker that makes sounds and knows the map, the mixer in the audio thread. */
const STEP = .05, REACH = { walks: 300, b: 750, far: 750 } // s between two looks; metres within which a tile is wanted
type Tile = { layer: 'walks' | 'b' | 'far'; name: string; url: string; x: number; z: number; half: number; asked: number }
export class Player {
  scene: Scene | undefined; /** for tests: every block as it is sent */ tap?: (block: Float64Array, room: [number, number, number], at: number) => void; heard: Heard | undefined; ms = 0
  private volume = 0; private risen = 0; private left = 0; private sleeps = 0; private tiles: Tile[] = []; private at = [1e9, 1e9]; private room = ''; private last = 0
  static async make(ctx: Ctx) {
    const audio = new AudioContext({ sampleRate: 48000, latencyHint: 'balanced' }); await audio.audioWorklet.addModule(mixer)
    const node = new AudioWorkletNode(audio, 'city', { numberOfInputs: 0, outputChannelCount: [2] }); node.connect(audio.destination); return new Player(ctx, audio, node)
  }
  private worker = new Worker(new URL('./ears.worker.ts', import.meta.url), { type: 'module' })
  constructor(private ctx: Ctx, readonly audio: AudioContext, private node: AudioWorkletNode) {
    const line = new MessageChannel(), shots: Shots = { names: [], at: [], sec: [] }; node.port.postMessage({ port: line.port2 }, [line.port2]); node.port.onmessage = ({ data }) => { this.heard = data }; node.onprocessorerror = () => console.error('sound: the mixer stopped')
    this.worker.onmessage = ({ data }: MessageEvent<{ names: string[]; at: number[] } | { made: number; sec: number } | { around: Around }>) => { if ('names' in data) { shots.names = data.names; shots.at = data.at; this.scene = new Scene(this.ctx, shots) } else if ('made' in data) shots.sec[data.made] = data.sec; else if (this.scene) this.scene.around = data.around }
    this.worker.onerror = e => console.error('sound worker', e.message, e.filename, e.lineno); this.worker.postMessage({ type: 'make' }, [line.port1])
    document.addEventListener('visibilitychange', () => this.rest()); this.map().catch(e => console.error('sound map', e))
  }
  private say(j: Job, give: ArrayBuffer[] = []) { this.worker.postMessage(j, give) }
  private async map() {
    const get = async (u: string) => { const r = await fetch(u); if (!r.ok || r.headers.get('content-type')?.includes('html')) throw new Error(`${u} ${r.status}`); return r }, base = `${import.meta.env.BASE_URL}tiles/`
    const [note, sound, rides, walks, built] = await Promise.all([get(`${base}sound/index.json`).then(r => r.json()), get(`${base}sound/all.bin`).then(r => r.arrayBuffer()), get(`${base}rides/all.bin`).then(r => r.arrayBuffer()).catch(() => null), get(`${base}walks/index.json`).then(r => r.json()).catch(() => ({ tiles: {} })), get(`${base}buildings/index.json`).then(r => r.json())])
    this.say({ type: 'fixed', sound, note: note.tiles.all, rides }, rides ? [sound, rides] : [sound])
    const list = (layer: Tile['layer'], path: string, size: number, names: string[]) => { for (const name of names) { const [e, n] = name.split('_').map(Number); this.tiles.push({ layer, name, url: `${base}${path}/${name}.bin`, x: e - ORIGIN.e + size / 2, z: ORIGIN.n - n - size / 2, half: size / 2, asked: -1 }) } }
    list('walks', 'walks', 1500, Object.keys(walks.tiles)); list('b', 'buildings/b', 1500, Object.keys(built.tiles)); list('far', 'buildings/far', built.block, Object.keys(built.far)); this.at[0] = 1e9
  }
  private async near(x: number, z: number) {
    const want = this.tiles.filter(t => t.asked < 0 && Math.hypot(Math.max(Math.abs(t.x - x) - t.half, 0), Math.max(Math.abs(t.z - z) - t.half, 0)) < REACH[t.layer]); for (const t of this.tiles) if (t.asked >= 0 && Math.max(Math.abs(t.x - x), Math.abs(t.z - z)) > t.half + 2500) t.asked = -1 // the worker forgets the oldest: ask again when one comes back
    this.say({ type: 'around', x, z }); await Promise.all(want.map(async t => { t.asked = 1; const r = await fetch(t.url); if (!r.ok) return; const data = await r.arrayBuffer(); this.say({ type: 'tile', layer: t.layer, name: t.name, data }, [data]) })).catch(e => console.error('sound tile', e)); if (want.length) this.say({ type: 'around', x, z })
  }
  /** The middle of the slider is what mixer.ts is made for, its end is 10 dB louder; a new visitor starts 3 dB below the middle (button.ts). */ loud(v: number) { this.volume = (v * 2) ** 1.66; this.rest() }
  /** Asleep when hidden, and half a second after it was turned off. */
  private rest() { clearTimeout(this.sleeps); if (document.hidden) this.audio.suspend(); else if (this.volume) this.audio.resume(); else { this.node.port.postMessage({ room: [0, 20, 0] }); this.room = ''; this.sleeps = window.setTimeout(() => this.audio.suspend(), 500) } }
  update(dt: number) {
    this.last += dt; if (!this.scene || !this.volume || this.audio.state !== 'running' || (this.left -= dt) > 0) return
    const t = performance.now(), { x, z } = this.ctx.camera.position, since = this.last; this.left = Math.max(this.left + STEP, 0); this.last = 0; if (this.tiles.length && Math.hypot(x - this.at[0], z - this.at[1]) > 48) { this.at = [x, z]; this.near(x, z) }
    this.risen = Math.min(this.risen + since / 6, 1) // it comes up over six seconds, never with a start
    const now = this.audio.currentTime, late = Math.min(this.audio.outputLatency || .02, .2), block = this.scene.tick(Math.max(since, .001), now, late), room: [number, number, number] = [this.volume * this.risen ** 2, this.scene.wide, this.scene.back], key = room.map(v => v.toFixed(3)).join()
    this.node.port.postMessage({ voices: block }); if (key !== this.room) { this.room = key; this.node.port.postMessage({ room }) } this.tap?.(block, room, now); this.ms += performance.now() - t
  }
}
