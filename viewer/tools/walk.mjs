// Walks through the city in headless Chrome and checks that walls hold, bridges carry and the feet stay on the ground.
// usage: node viewer/tools/walk.mjs [--shots FOLDER] [--root FOLDER]    needs the dev server on 5199 (or --root)
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { serve } from './serve.mjs'
const a = process.argv.slice(2), opt = k => { const i = a.indexOf('--' + k); return i < 0 ? null : a[i + 1] }, own = opt('root') && await serve(opt('root')), base = own?.url ?? 'http://localhost:5199/'
// name, start (map metres, eye height, heading), seconds of walking ahead, what must hold afterwards
const WALKS = [
  ['into a wall', '491190,5458950,8,45,0', 8, 'held'],
  ['along a street', '495300,5456100,30,0,0', 6, 'moves'],
  ['over a bridge', '489926,5458032,80,64,-88', 6, 'bridge'],
  ['up a hill', '495652.7,5463850,161,0,0', 6, 'moves'],          // Moody Avenue, 11 %
  ['along Hastings in Burnaby', '499900,5458694,80,90,0', 6, 'moves'],
  ['along Marine Drive, West Vancouver', '488300,5463999,13,90,0', 6, 'moves'],
]
const b = (await turn(), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })); let bad = 0
try {
  const one = async ([name, at, seconds, must]) => {
    const p = await b.newPage({ viewport: { width: 800, height: 450 } }), errs = []; p.on('pageerror', e => errs.push(String(e))); await p.routeWebSocket(/./, () => {})
    await p.goto(`${base}?at=${at}&only=terrain,buildings,bridges,streets,landmarks,sky,fly,interiors`); await p.waitForFunction('window.van?.idle()', null, { timeout: 60000 })
    const res = await p.evaluate(async seconds => {
      const { van } = window, cam = van.ctx.camera, wait = ms => new Promise(r => setTimeout(r, ms)), { walker } = await import('/src/core/solid.ts')
      walker.toggle(); for (let i = 0; i < 60 && !walker.on; i++) await wait(100); await wait(800)
      const s = [cam.position.x, cam.position.y, cam.position.z], ms = [], on = walker.on; let worst = 0, len = 0, x = s[0], z = s[2], top = -1e9, low = 1e9
      const fly = van.layers.find(l => l.name === 'fly'), old = fly.update; fly.update = (dt, c) => { const t = performance.now(); old.call(fly, dt, c); ms.push(performance.now() - t) }
      dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyW' }))
      for (let i = 0; i < seconds * 10; i++) { await wait(100); const q = cam.position, g = van.ctx.groundAt(q.x, q.z); len += Math.hypot(q.x - x, q.z - z); x = q.x; z = q.z; if (g !== null) { worst = Math.max(worst, Math.abs(q.y - 1.7 - g)) } top = Math.max(top, q.y); low = Math.min(low, q.y) }
      dispatchEvent(new KeyboardEvent('keyup', { code: 'KeyW' })); ms.sort((a, b) => a - b)
      return { on, start: s.map(v => +v.toFixed(1)), walked: +len.toFixed(1), eye: [+low.toFixed(1), +top.toFixed(1)], offGround: +worst.toFixed(2), step_ms: +ms[ms.length >> 1].toFixed(2), worst_ms: +ms.at(-1).toFixed(1) }
    }, seconds)
    const ok = res.on && !errs.length && (must === 'held' || res.walked > seconds * 1.5) && (must !== 'bridge' || res.offGround > 5); bad += !ok
    console.log(ok ? 'ok ' : 'BAD', name.padEnd(16), JSON.stringify(res), errs.slice(0, 2).join(' '))
    if (opt('shots')) await p.screenshot({ path: `${opt('shots')}/${name.replaceAll(' ', '_')}.png` }); await p.close()
  }
  const only = opt('only'); if (only) WALKS.splice(0, 99, ...WALKS.filter(w => w[0].includes(only)))
  for (let i = 0; i < WALKS.length; i += 2) await Promise.all(WALKS.slice(i, i + 2).map(one))
} finally { await b.close(); await own?.close() }
process.exitCode = bad ? 1 : 0
