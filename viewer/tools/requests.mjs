// What does a view download, per layer and level? usage: node viewer/tools/requests.mjs [E,N,height,heading,pitch] [WxH] [folder to serve, e.g. data/work/P1/base]
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { serve } from './serve.mjs'
const [at = '491250,5460700,520,180,-24', size = '1600x900', root] = process.argv.slice(2), own = root && await serve(root), [width, height] = size.split('x').map(Number)
const b = (await turn(), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })), sum = {}
try {
  const p = await b.newPage({ viewport: { width, height } }); await p.routeWebSocket(/./, () => {})
  const jobs = []; p.on('requestfinished', r => jobs.push(r.response().then(async s => { const u = new URL(r.url()).pathname; if (!u.startsWith('/tiles/')) return; const k = u.split('/').slice(2, u.split('/').length > 4 ? 4 : 3).join('/'), n = (await s.body().catch(() => [])).length; const e = sum[k] ??= [0, 0]; e[0]++; e[1] += n })))
  await p.goto(`${own?.url ?? 'http://localhost:5199/'}?at=${at}`); await p.waitForFunction('window.van', null, { timeout: 60000 })
  for (let i = 0, ok = 0; i < 200 && ok < 6; i++) { ok = await p.evaluate('van.idle()') ? ok + 1 : 0; await p.waitForTimeout(150) }
  await Promise.all(jobs); const info = await p.evaluate('van.info()')
  const rows = Object.entries(sum).sort((x, y) => y[1][1] - x[1][1]); for (const [k, [n, s]] of rows) if (s > 2e4) console.log(k.padEnd(24), String(n).padStart(5), (s / 1e6).toFixed(2).padStart(8), 'MB')
  console.log('all'.padEnd(24), String(rows.reduce((a, r) => a + r[1][0], 0)).padStart(5), (rows.reduce((a, r) => a + r[1][1], 0) / 1e6).toFixed(2).padStart(8), 'MB', JSON.stringify(info).slice(0, 200))
} finally { await b.close(); await own?.close() }
