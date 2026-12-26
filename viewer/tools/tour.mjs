// Pictures of many views in one browser, much faster than shot.mjs for each: only the first view has to build the shaders. Also a sheet with all of them (sheet.html, sheet.png).
// usage: node viewer/tools/tour.mjs OUT_DIR NAME=E,N,height,heading,pitch[@hour[@weather]] ... [--url http://localhost:5200/] [--size 1280x720] [--wait 25] [--ui]      height below 10 = above the ground (or the sea). Walls are not drawn from behind: a camera inside a building sees its roof edges float
import { launch } from './browser.mjs'
import { turn } from './turn.mjs'
import { mkdirSync, writeFileSync } from 'node:fs'; import { pathToFileURL } from 'node:url'; import { resolve } from 'node:path'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a.splice(i, 2)[1] }, ui = a.includes('--ui') && a.splice(a.indexOf('--ui'), 1)
const url = opt('url', process.env.VAN_URL ?? 'http://localhost:5199/'), [width, height] = opt('size', '1280x720').split('x').map(Number), most = +opt('wait', 25), [dir, ...views] = a; mkdirSync(dir, { recursive: true })
const b = (await turn(), await launch()), p = await b.newPage({ viewport: { width, height } }), done = []; let errs = []
p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs.push(m.text().split('\n')[0])); p.on('pageerror', e => errs.push(String(e))); await p.routeWebSocket(/./, () => {})
await p.goto(`${url}?shade=on&at=${views[0].split('=')[1].split('@')[0]}`, { waitUntil: 'commit', timeout: 120000 }); await p.waitForFunction('window.van', null, { timeout: 120000 }); if (!ui) await p.addStyleTag({ content: '#ui { display: none }' })
for (const [i, v] of views.entries()) {
  const [name, what] = v.split('='), [at, hour = '15', kind = 'fair'] = what.split('@'), t = Date.now(), [E, N, h, turned, up = 0] = at.split(',').map(Number); errs = []
  const go = () => p.evaluate(([x, z, h, a, b, hour, kind]) => { const v = window.van, q = v.ctx.camera; v.weather.set(kind, true); v.day.hour = hour; q.position.set(x, h < 10 ? Math.max(v.ctx.groundAt(x, z) ?? 60, .5) + h : h, z); q.rotation.set(b, -a, 0, 'YXZ') }, [E - 491000, 5456000 - N, h, turned * Math.PI / 180, up * Math.PI / 180, +hour, kind])
  await go(); await p.waitForTimeout(2500); if (h < 10) await go(); let n = 0, was = -1; while (n < 4 && Date.now() - t < 1000 * (i ? most : most + 90)) { await p.waitForTimeout(400); const now = await p.evaluate('van.idle() ? van.built.missed : -1').catch(() => -1); n = now >= 0 && now === was ? n + 1 : 0; was = now }          // missed: draws left out because their shader isn't built yet (core/gate.ts)
  if (h < 10) await go(); await p.waitForTimeout(800); await p.screenshot({ path: `${dir}/${name}.png`, timeout: 60000 }); done.push(name)
  console.log(name, n < 4 ? 'NOT COMPLETE' : 'complete', `${((Date.now() - t) / 1000).toFixed(0)} s`, JSON.stringify(await p.evaluate('van.info()')), [...new Set(errs)].slice(0, 6).map(e => e.slice(0, 160)).join(' | '))
}
writeFileSync(`${dir}/sheet.html`, `<body style="margin:0;background:#222;color:#fff;font:14px sans-serif;display:grid;grid-template-columns:repeat(${done.length > 3 ? 2 : 1},1fr);gap:4px">${done.map(n => `<figure style="margin:0;position:relative"><img src="${n}.png" style="width:100%;display:block"><figcaption style="position:absolute;left:6px;top:4px;text-shadow:0 0 3px #000">${n}</figcaption></figure>`).join('')}`)
await p.setViewportSize({ width: 1600, height: 900 }); await p.goto(pathToFileURL(resolve(dir, 'sheet.html')).href); await p.screenshot({ path: `${dir}/sheet.png`, fullPage: true, timeout: 60000 }); await b.close()
