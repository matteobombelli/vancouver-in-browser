import { CityMap, type Job } from './map'
import { bake, NAMES, SHOTS, type Shot } from './shots'
/** Off the main thread: makes the sounds, one after the other, and hands each straight to the mixer; and keeps the map of what can be heard around. */
const map = new CityMap(), post = postMessage as (m: unknown, give?: Transferable[]) => void
const FIRST = ['cuckoo', 'peep', 'melody', 'tick', 'four', 'six', 'sixHard', 'hard1', 'hard2', 'hard3', 'murmur', 'rainHard'] // what one hears at once in a street
onmessage = async ({ data, ports }: MessageEvent<Job | { type: 'make' }>) => {
  if (data.type === 'fixed') map.fixed(data.sound, data.note.places, data.rides)
  else if (data.type === 'tile') map.tile(data.layer, data.name, data.data)
  else if (data.type === 'around') { const a = map.around(data.x, data.z); post({ around: a }, [a.crossings.buffer, a.places.buffer, a.ways.buffer, a.tops.buffer, a.gates.buffer]) }
  else {
    const out = ports[0], rank = (n: string) => { const i = FIRST.indexOf(n); return i < 0 ? 99 : i }, all = NAMES.map((n, i) => [n, i] as const).sort((a, b) => rank(a[0]) - rank(b[0])), round = NAMES.map(n => !!(SHOTS[n] as Shot).round)
    out.postMessage({ names: NAMES, round }); post({ names: NAMES, at: NAMES.map(n => SHOTS[n].at), round })
    for (const [n, i] of all) { const w = bake(n); post({ made: i, sec: w.length / 24000 }); out.postMessage({ waves: [[i, w]] }, [w.buffer]); await new Promise(r => setTimeout(r, 4)) }
  }
}
