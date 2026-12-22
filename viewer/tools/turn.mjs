// Test browsers share one graphics chip: at most two at a time, or one alone for measuring.
// usage, before chromium.launch: import { turn } from './turn.mjs'; const done = await turn(); ... await b.close(); done()       timing: await turn(true)
// A turn also ends when the process ends, however it ends.
import { mkdirSync, openSync, writeSync, closeSync, readFileSync, unlinkSync } from 'node:fs'
const DIR = new URL('../../data/work/tmp/', import.meta.url).pathname, N = 2
const take = f => {
  try { const d = openSync(f, 'wx'); writeSync(d, String(process.pid)); closeSync(d); return true } catch { /* taken */ }
  let pid = 0; try { pid = +readFileSync(f, 'utf8') } catch { return false }
  if (pid) try { process.kill(pid, 0); return false } catch (e) { if (e.code === 'EPERM') return false }
  else return false                       // just being written
  try { unlinkSync(f) } catch { /* someone else was quicker */ } return false
}
let held = null
/** One turn per process: asking again gives the same one. */
export function turn(alone = false) { return held ??= wait(alone) }
async function wait(alone) {
  mkdirSync(DIR, { recursive: true }); const mine = [], free = () => { held = null; for (const f of mine.splice(0)) try { unlinkSync(f) } catch { /* gone */ } }, t = Date.now(); let said = false
  process.on('exit', free); for (const s of ['SIGINT', 'SIGTERM']) process.once(s, () => { free(); process.exit(1) })
  for (;;) {
    // whoever wants all turns first takes the gate, so new ones queue behind it; and two of those can't block each other
    const gate = `${DIR}chrome.gate`; if (mine.includes(gate) || take(gate)) {
      if (!mine.includes(gate)) mine.push(gate)
      for (let i = 0; i < N; i++) { const f = `${DIR}chrome${i}`; if ((alone || mine.length < 2) && !mine.includes(f) && take(f)) mine.push(f) }
      if (mine.length > (alone ? N : 1)) { unlinkSync(gate); mine.splice(mine.indexOf(gate), 1); return free }
    }
    if (Date.now() - t > 20000 && !said) { said = true; console.error('(waiting for a turn with the test browser)') }
    await new Promise(r => setTimeout(r, 250 + Math.random() * 200))
  }
}
