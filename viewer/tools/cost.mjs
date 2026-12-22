// What does a change cost per frame? Two pages, timed in turns so a busy machine hits both alike. About 15 s.
// usage: node viewer/tools/cost.mjs [--without cars]   everything vs everything minus these layers
//        node viewer/tools/cost.mjs --base [--only terrain,streets]   working copy vs the frozen version on port 5198 (same layers in both)
//        [--at E,N,height,heading,pitch] [--size 2560x1440] [--hour 21]
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { readdirSync } from 'node:fs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }, base = a.includes('--base'), [w, h] = opt('size', '2560x1440').split('x').map(Number)
const names = d => readdirSync(new URL(d, import.meta.url)).filter(f => f.endsWith('.ts')).map(f => f.slice(0, -3)).filter(n => !['hud', 'perf'].includes(n))
const all = opt('only')?.split(',') ?? names('../src/layers/'), cut = (opt('without') ?? '').split(',')
const url = (port, only) => `http://localhost:${port}/?at=${opt('at', '491120,5459050,45,135,-12')}&only=${only}${opt('hour') ? '&hour=' + opt('hour') : ''}`
const pair = base ? [url(5198, all), url(5199, all)] : [url(5199, all.filter(n => !cut.includes(n))), url(5199, all)]
const b = (await turn(true), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })), errs = []
try {
  const pages = []; for (const u of pair) { // one after the other: a page left in the background stops drawing
    const p = await b.newPage({ viewport: { width: w, height: h } }); p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs.push(m.text())); p.on('pageerror', e => errs.push(String(e)))
    await p.routeWebSocket(/./, () => {}); await p.goto(u); await p.waitForFunction('window.van', null, { timeout: 15000 })
    for (let i = 0, ok = 0; i < 80 && ok < 4; i++) { ok = await p.evaluate('van.idle()') ? ok + 1 : 0; await p.waitForTimeout(150) }
    await p.evaluate(`(()=>{const r=van.ctx.renderer,g=r.getContext(),x=new Uint8Array(4);r.setAnimationLoop(null);const f=()=>{van.frame(performance.now());g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,x)};window.batch=()=>{for(const t=performance.now();performance.now()-t<120;)f();const t=performance.now();for(let i=0;i<15;i++)f();return(performance.now()-t)/15}})()`)
    pages.push(p)
  }
  const ms = [[], []]; for (let i = 0; i < 14; i++) for (const k of i % 2 ? [1, 0] : [0, 1]) ms[k].push(await pages[k].evaluate('batch()'))
  const best = ms.map(m => Math.min(...m)), mid = ms.map(m => m.sort((x, y) => x - y)[7]), info = await Promise.all(pages.map(p => p.evaluate('van.info()')))
  console.log(JSON.stringify({ before_ms: +best[0].toFixed(2), after_ms: +best[1].toFixed(2), added_ms: +(best[1] - best[0]).toFixed(2), added_ms_median: +(mid[1] - mid[0]).toFixed(2), calls: info.map(i => i.calls), mtris: info.map(i => +(i.tris / 1e6).toFixed(2)), errors: errs.slice(0, 6) }))
} finally { await b.close() }
