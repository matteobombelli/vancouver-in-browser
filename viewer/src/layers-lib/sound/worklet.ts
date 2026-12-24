import { Mixer } from './mixer'
import type { Heard, Said } from './voice'
/** The mixer inside the browser's audio thread. */
declare const sampleRate: number, currentTime: number, registerProcessor: (name: string, c: unknown) => void
declare class AudioWorkletProcessor { port: MessagePort }
registerProcessor('city', class extends AudioWorkletProcessor {
  mixer = new Mixer(sampleRate); spent = 0; blocks = 0
  constructor() { super(); this.port.onmessage = ({ data }) => this.hear(data) }
  hear(d: Said | { names: string[]; round: boolean[] }) {
    const m = this.mixer
    if ('port' in d) d.port.onmessage = ({ data }) => this.hear(data); else if ('names' in d) m.know(d.names, d.round); else if ('waves' in d) for (const [n, w] of d.waves) m.add(n, w); else if ('voices' in d) m.say(d.voices); else [m.volume, m.wide, m.back] = d.room
  }
  process(_: unknown, [[l, r]]: Float32Array[][]) {
    const t = Date.now(); this.mixer.fill(l, r ?? l, currentTime); this.spent += Date.now() - t // whole milliseconds: only the sum over many blocks means something
    if (++this.blocks === 188) { const m = this.mixer; this.port.postMessage({ load: this.spent / (188 * 128 / sampleRate * 1000), ear: m.ear, peak: m.peak, voices: m.voices } satisfies Heard); this.spent = this.blocks = m.peak = 0 }
    return true
  }
})
