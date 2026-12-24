// What does a view download, per layer and level? `mirror` = asked for by the small city in the window panes (layers-lib/sky/city.ts); `again` = a file that had come before (from the browser's cache, once online); `zipped` = MB as tools/publish.mjs stores them. usage: node viewer/tools/requests.mjs [E,N,height,heading,pitch] [WxH] [folder to serve, e.g. data/work/P1/base]
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { serve } from './serve.mjs'
import { gzipSync } from 'node:zlib'
const zipped = (u, d) => { if (!/\.(glb|bin|json|js|wasm)$/.test(u)) return d.length; const n = gzipSync(d, { level: 9 }).length; return n < d.length * .9 ? n : d.length }
const [at = '491250,5460700,520,180,-24', size = '1600x900', root] = process.argv.slice(2), own = root && await serve(root), [width, height] = size.split('x').map(Number)
const b = (await turn(), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })), sum = {}
try {
  const p = await b.newPage({ viewport: { width, height } }); await p.routeWebSocket(/./, () => {})
  const cdp = await p.context().newCDPSession(p), mirror = new Set(), had = new Set(); await cdp.send('Network.enable'); await cdp.send('Debugger.enable'); await cdp.send('Debugger.setAsyncCallStackDepth', { maxDepth: 12 })
  cdp.on('Network.requestWillBeSent', e => { for (let t = e.initiator.stack; t; t = t.parent) if (t.callFrames.some(f => f.url.includes('sky/city'))) return mirror.add(new URL(e.request.url).pathname) })
  const jobs = []; p.on('requestfinished', r => jobs.push(r.response().then(async s => { if (!s) return; const u = new URL(r.url()).pathname; if (!u.startsWith('/tiles/')) return; const k = u.split('/').slice(2, u.split('/').length > 4 ? 4 : 3).join('/'), d = await s.body().catch(() => Buffer.alloc(0)), n = d.length; const e = sum[k] ??= [0, 0, 0, 0, 0]; e[0]++; if (had.has(u)) e[3] += n; else { had.add(u); e[1] += n; e[4] += zipped(u, d); if (mirror.has(u)) e[2] += n } }).catch(() => {})))
  await p.goto(`${own?.url ?? 'http://localhost:5199/'}?at=${at}`); await p.waitForFunction('window.van', null, { timeout: 60000 })
  for (let i = 0, ok = 0; i < 200 && ok < 6; i++) { ok = await p.evaluate('van.idle()') ? ok + 1 : 0; await p.waitForTimeout(150) }
  for (let n = -1, still = 0; still < 6;) { still = jobs.length === n ? still + 1 : 0; n = jobs.length; await p.waitForTimeout(500) } // the panes' small city and the materials come after the view itself: count until nothing has come for 3 s
  await Promise.all(jobs); const info = await p.evaluate('van.info()')
  const rows = Object.entries(sum).sort((x, y) => y[1][1] - x[1][1]); console.log('layer'.padEnd(24), 'files', '      MB', '  mirror', '   again', '  zipped'); for (const [k, [n, s, m, d, z]] of rows) if (s + d > 2e4) console.log(k.padEnd(24), String(n).padStart(5), ...[s, m, d, z].map(x => (x / 1e6).toFixed(2).padStart(8)))
  console.log('all'.padEnd(24), String(rows.reduce((a, r) => a + r[1][0], 0)).padStart(5), ...[1, 2, 3, 4].map(i => (rows.reduce((a, r) => a + r[1][i], 0) / 1e6).toFixed(2).padStart(8)), JSON.stringify(info).slice(0, 200))
} finally { await b.close(); await own?.close() }
