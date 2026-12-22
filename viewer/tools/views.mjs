// How long does a frame take in the views that are hard on the machine? One page, camera moved from view to view; about 40 s.
// usage: node viewer/tools/views.mjs [--only a,b] [--without a,b] [--size 1600x900] [--hour 21] [--views harbour,street]
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { readdirSync } from 'node:fs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }, [width, height] = opt('size', '1600x900').split('x').map(Number)
const all = readdirSync(new URL('../src/layers/', import.meta.url)).filter(f => f.endsWith('.ts')).map(f => f.slice(0, -3)).filter(n => !['hud', 'perf'].includes(n)), cut = opt('without', '').split(',')
const VIEWS = { harbour: [491250, 5460700, 520, 180, -24], towers: [491250, 5459250, 90, 150, -8], street: [491120, 5459050, 45, 135, -12], creek: [491600, 5458300, 60, 330, -10], place: [492000, 5459800, 80, 215, -8], spit: [485000, 5456600, 90, 100, -14], south: [492700, 5450000, 900, 0, -22], commercial: [494900, 5456400, 110, 15, -22], houses: [494000, 5453000, 95, 300, -10], whole: [484500, 5455500, 1600, 95, -22] }
const want = opt('views')?.split(',') ?? Object.keys(VIEWS), b = (await turn(true), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })), errs = []
try {
  const p = await b.newPage({ viewport: { width, height } }); p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs.push(m.text())); p.on('pageerror', e => errs.push(String(e))); await p.routeWebSocket(/./, () => {})
  await p.goto(`http://localhost:5199/?at=${VIEWS[want[0]]}&only=${(opt('only')?.split(',') ?? all).filter(n => !cut.includes(n))}${opt('hour') ? '&hour=' + opt('hour') : ''}`); await p.waitForFunction('window.van', null, { timeout: 20000 })
  console.log('view'.padEnd(12) + ['ms', 'calls', 'Mtris', 'wait s'].map(s => s.padStart(8)).join(''))
  for (const v of want) {
    const [e, n, h, hd, pt] = VIEWS[v], t = Date.now(); await p.evaluate(([e, n, h, hd, pt]) => { const c = van.ctx.camera; c.position.set(e - 491000, h, 5456000 - n); c.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ') }, VIEWS[v])
    await p.waitForTimeout(400); for (let i = 0, ok = 0; i < 80 && ok < 4; i++) { ok = await p.evaluate('van.idle()') ? ok + 1 : 0; await p.waitForTimeout(120) }
    const wait = (Date.now() - t) / 1000
    const r = await p.evaluate(() => { const r = van.ctx.renderer, g = r.getContext(), x = new Uint8Array(4), f = () => { van.frame(performance.now()); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, x) }; const ms = []; for (let i = 0; i < 5; i++) f(); for (let k = 0; k < 8; k++) { const t = performance.now(); for (let i = 0; i < 6; i++) f(); ms.push((performance.now() - t) / 6) } return { ms: Math.min(...ms), ...van.info() } })
    console.log(v.padEnd(12) + [r.ms.toFixed(1), r.calls, (r.tris / 1e6).toFixed(2), wait.toFixed(1)].map(s => String(s).padStart(8)).join(''))
  }
  console.log('errors', JSON.stringify([...new Set(errs)].slice(0, 5)))
} finally { await b.close() }
