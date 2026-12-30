// Does the city on the web work? A first visit with an empty profile, then some places and a night, then a second visit. About a minute.
// usage: node viewer/tools/visit.mjs [URL=https://apps.matteob.dev/projects/vancouver-in-browser/] [--browser firefox|edge] [--out FOLDER for pictures]      says: seconds until the city is there and complete, megabytes, files that failed, errors
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'; import { join, resolve } from 'node:path'; import os from 'node:os'
import { chromium } from 'playwright-core'
import { firefox } from './firefox.mjs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }, url = a.find(x => /^http/.test(x)) ?? 'https://apps.matteob.dev/projects/vancouver-in-browser/', which = opt('browser', 'firefox'), out = resolve(opt('out', 'data/work/tmp/visit')), width = 1920, height = 1080
const profile = join(os.tmpdir(), `van-visit-${which}-${process.pid}`), rest = ms => new Promise(r => setTimeout(r, ms)); mkdirSync(out, { recursive: true })
const BEFORE = `performance.setResourceTimingBufferSize(20000); window.__t = {}; const see = setInterval(() => { const v = window.van; if (!v) return; if (v.front ? v.front.lifted : v.usable()) __t.there ??= performance.now(); if (v.idle()) { __t.complete ??= performance.now(); clearInterval(see) } }, 50)`
async function open() {
  if (which === 'firefox') return firefox({ profile, width, height, before: BEFORE, window: true })
  const c = await chromium.launchPersistentContext(profile, { channel: 'msedge', headless: false, viewport: { width, height }, args: ['--window-position=-9000,0', `--window-size=${width},${height}`, '--disable-features=CalculateNativeWinOcclusion', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows'] }), p = c.pages()[0] ?? await c.newPage(), logs = []
  p.on('console', m => logs.push([m.type(), m.text()])); p.on('pageerror', e => logs.push(['error', String(e)])); await p.addInitScript(BEFORE)
  return { logs, goto: u => p.goto(u, { waitUntil: 'commit' }), eval: (f, ...x) => p.evaluate(`(${f})(...${JSON.stringify(x)})`), shot: f => p.screenshot({ path: f }), close: () => c.close() }
}
const TALLY = `() => { const r = performance.getEntriesByType('resource'), n = performance.getEntriesByType('navigation')[0]; return { there_s: +(__t.there / 1000).toFixed(1), complete_s: +(__t.complete / 1000).toFixed(1), files: r.length, from_network: r.filter(x => x.transferSize > 0).length, MB: +(r.reduce((s, x) => s + x.transferSize, 0) / 1e6).toFixed(1), failed: r.filter(x => x.responseStatus >= 400).map(x => x.responseStatus + ' ' + x.name), elsewhere: r.filter(x => !x.name.startsWith(new URL('.', location.href).href) && !/^(blob|data):/.test(x.name)).map(x => x.name), protocol: n.nextHopProtocol } }`
const GO = `async (e, n, up, hd, pt, hour) => { const v = van, wait = ms => new Promise(q => setTimeout(q, ms)), x = e - 491000, z = 5456000 - n; v.day.hour = hour; const t0 = performance.now(); for (let i = 0; i < 2; i++) { v.ctx.camera.position.set(x, up < 10 ? (v.ctx.groundAt(x, z) ?? 0) + up : up, z); v.ctx.camera.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ'); const t = performance.now(); await wait(800); while (!v.idle() && performance.now() - t < 12000) await wait(100) } return +((performance.now() - t0) / 1000).toFixed(1) }`
const PLACES = { harbour: [491250, 5460700, 520, 180, -24, 15], street: [491120, 5459050, 45, 135, -12, 15], eye: [492385, 5456300, 1.7, 180, 3, 15], region: [491000, 5452000, 2500, 0, -30, 12], night: [491250, 5459250, 90, 150, -8, 22] }
const say = { url, browser: which }
try {
  for (const k of ['first', 'second']) {
    const b = await open(); await b.goto(url); const t = Date.now(); while (Date.now() - t < 100000 && !(await b.eval('() => !!window.__t?.complete').catch(() => false))) await rest(200)
    say[k] = await b.eval(TALLY); await b.shot(join(out, `${which}-${k}.png`))
    if (k === 'first') { say.places_s = {}; for (const [p, at] of Object.entries(PLACES)) { say.places_s[p] = await b.eval(GO, ...at); await b.shot(join(out, `${which}-${p}.png`)) } const all = await b.eval(TALLY); say.after_places = { files: all.files, MB: all.MB, failed: all.failed, elsewhere: all.elsewhere } }
    say[k].errors = b.logs.filter(l => l[0] === 'error' || /WebGL(?!.*GPU stall)/.test(l[1])).map(l => l[1].slice(0, 300)); await b.close()
  }
} finally { rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 400 }) }
writeFileSync(join(out, `${which}.json`), JSON.stringify(say, null, 1)); console.log(JSON.stringify(say, null, 1))
