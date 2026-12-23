// One picture sheet of every "Go to" view, with console errors. usage: node viewer/tools/places.mjs OUT_DIR [hour] [only names matching this]   About 3 min for all.
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { readFileSync, mkdirSync } from 'node:fs'
const [dir, hour = '15.2'] = process.argv.slice(2), src = readFileSync(new URL('../src/layers-lib/hud/destinations.ts', import.meta.url), 'utf8'); mkdirSync(dir, { recursive: true })
const list = [...src.matchAll(/\[(['"])(.+?)\1, (\[.+?\]), (\[.+?\])\]/g)].map(m => [m[2], eval(m[3]), eval(m[4])]), errs = []
const b = (await turn(), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })), p = await b.newPage({ viewport: { width: 960, height: 540 } })
p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs.push(m.text())); p.on('pageerror', e => errs.push(String(e))); await p.routeWebSocket(/./, () => {})
await p.goto(`http://localhost:5199/?hour=${hour}`); await p.waitForFunction('window.van', null, { timeout: 20000 }); await p.addStyleTag({ content: '#ui { display: none }' })
const idle = async () => { for (let n = 0, i = 0; i < 60 && n < 3; i++) { n = await p.evaluate('van.idle()') ? n + 1 : 0; await p.waitForTimeout(120) } }; await idle()
for (const [i, [name, c, t]] of list.entries()) {
  if (!new RegExp(process.argv[4] ?? '.', 'i').test(name)) continue
  const d = t.map((v, k) => v - c[k]), hd = Math.atan2(d[0], d[1]), pt = Math.atan2(d[2], Math.hypot(d[0], d[1]))
  await p.evaluate(([x, y, z, hd, pt]) => { const q = van.ctx.camera; q.position.set(x, y, z); q.rotation.set(pt, -hd, 0, 'YXZ') }, [c[0] - 491000, c[2], 5456000 - c[1], hd, pt]); await p.waitForTimeout(500); await idle(); await p.waitForTimeout(700)
  await p.screenshot({ path: `${dir}/${String(i).padStart(2, '0')}.png` }); const n = errs.length; console.log(i, name, n > (globalThis.seen ?? 0) ? `| ${n - (globalThis.seen ?? 0)} NEW ERRORS` : ''); globalThis.seen = n
}
console.log('errors', [...new Set(errs)].map(e => e.split('\n')[0].slice(0, 200))); await b.close()
