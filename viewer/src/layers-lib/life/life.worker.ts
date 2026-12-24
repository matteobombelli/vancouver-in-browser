import { STEP, type Order, type State } from './state'
import { World } from './sim/world'
import { traffic } from './sim/traffic'
import { walkers } from './sim/walkers'
/** The simulation's thread: takes tiles and steps in the order they come, answers each step with one state. */
const w = new World(), parts = [traffic(w), walkers(w)] as const, send = postMessage as (m: State, move: Transferable[]) => void
onmessage = ({ data: o }: MessageEvent<Order>) => {
  if (o.type === 'step') {
    const t0 = performance.now(); w.now = o.now
    for (const p of parts) p.step(STEP)
    parts.forEach((p, i) => p.write(new Float32Array(o.moves[i])))
    const s: State = { type: 'state', moves: [o.moves[0], o.moves[1]], counts: [parts[0].count, parts[1].count], ms: 0 }
    if (parts.some(p => p.news)) { s.looks = [parts[0].look.slice(), parts[1].look.slice()]; for (const p of parts) p.news = false }
    if (parts[0].signs) { s.signs = parts[0].signs; parts[0].signs = undefined }
    s.ms = performance.now() - t0; send(s, [...o.moves, ...(s.looks?.map(l => l.buffer) ?? [])]); return
  }
  if (o.type === 'rails') w.rails = { gate: o.gate, shut0: o.shut0, shut: o.shut }
  else if (o.type === 'tile') w[o.layer].add(o.name, o.x, o.z, o.note, o.data); else w[o.layer].drop(o.name)
  for (const p of parts) p.changed()
}
