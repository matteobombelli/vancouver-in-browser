// Two copies of the viewer side by side at 13 poses (near, middle, far, night): what a frame costs in each, and how much the pictures differ. About 2 min.
// usage: node viewer/tools/versus.mjs OLD_FOLDER NEW_FOLDER OUT_DIR [only these poses] [WxH]     a folder like viewer/ or data/work/P1/base (index.html, src, public, node_modules)
// writes OUT_DIR/<pose>.png: old, new, and the difference x4. `differs` = share of pixels more than 24/255 apart in any colour
import { chromium } from 'playwright-core'; import { PNG } from 'pngjs'; import { mkdirSync, writeFileSync } from 'node:fs'
import { turn } from './turn.mjs'
import { serve, VIEWS } from './serve.mjs'
const [old, now, dir, only = '', size = '1600x900'] = process.argv.slice(2), [width, height] = size.split('x').map(Number); mkdirSync(dir, { recursive: true })
const POSES = { // height below 10 = above the ground there; the sixth number is the hour
  eye_downtown: [491120, 5459050, 1.7, 135, 3], eye_kits: [489300, 5457290, 1.7, 100, 2], eye_main: [492385, 5456300, 1.7, 180, 3], street: VIEWS.street, towers: VIEWS.towers, creek: VIEWS.creek, commercial: VIEWS.commercial,
  houses: VIEWS.houses, harbour: VIEWS.harbour, south: VIEWS.south, whole: VIEWS.whole, night_eye: [491000, 5458900, 1.7, 45, 5, 21], night_harbour: [...VIEWS.harbour, 21] }
const want = Object.entries(POSES).filter(([k]) => !only || only.split(',').some(o => k.includes(o))), errs = [[], []]
const servers = [await serve(old), await serve(now)], b = (await turn(true), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] }))
try {
  const pages = []
  for (const [i, s] of servers.entries()) { const p = await b.newPage({ viewport: { width, height } }); await p.routeWebSocket(/./, () => {}); p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs[i].push(m.text().slice(0, 300))); p.on('pageerror', e => errs[i].push(String(e))); await p.goto(`${s.url}?shade=on&at=${want[0][1].slice(0, 5)}`); await p.waitForFunction('window.van', null, { timeout: 60000 }); await p.addStyleTag({ content: '#ui { display: none }' }); pages.push(p) }
  console.log('pose'.padEnd(15) + ['old ms', 'new ms', 'calls', 'new', 'Mtris', 'new', 'differs', 'mean'].map(t => t.padStart(8)).join(''))
  for (const [name, [e, n, h, hd, pt, hour = 15.2]] of want) {
    const shots = []
    for (const p of pages) {
      await p.bringToFront(); await p.evaluate(() => { van.ctx.renderer.setAnimationLoop(van.frame) })
      await p.evaluate(async ([e, n, h, hd, pt, hour]) => { const c = van.ctx.camera, x = e - 491000, z = 5456000 - n; van.day.hour = hour; c.position.set(x, h < 10 ? 60 : h, z); c.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ'); for (let i = 0; h < 10 && i < 200; i++) { const g = van.ctx.groundAt(x, z); if (g !== null && i > 8) { c.position.y = g + h; if (i > 60) break } await new Promise(r => setTimeout(r, 50)) } }, [e, n, h, hd, pt, hour])
      await p.waitForTimeout(1000); for (let i = 0, ok = 0; i < 150 && ok < 8; i++) { ok = await p.evaluate('van.idle()') ? ok + 1 : 0; await p.waitForTimeout(150) }
      await p.waitForTimeout(1200) // the reflections' cube and its fade
      await p.evaluate(() => { const r = van.ctx.renderer; r.setAnimationLoop(null); van.day.u.uDayTime.value = 100; const T = performance.now(); for (let i = 0; i < 3; i++) van.frame(T) }); shots.push(PNG.sync.read(await p.screenshot()))
      await p.evaluate(() => { const g = van.ctx.renderer.getContext(), x = new Uint8Array(4), f = () => { van.frame(performance.now()); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, x) }; window.batch = () => { f(); f(); const t = performance.now(); for (let i = 0; i < 6; i++) f(); return (performance.now() - t) / 6 } })
    }
    const ms = [[], []]; for (let i = 0; i < 16; i++) for (const k of i % 2 ? [1, 0] : [0, 1]) ms[k].push(await pages[k].evaluate('batch()'))
    const low = ms.map(m => m.sort((x, y) => x - y)[4]), info = await Promise.all(pages.map(p => p.evaluate('van.info()')))
    const [A, B] = shots, out = new PNG({ width, height: height * 3 }); let far = 0, sum = 0
    A.data.copy(out.data, 0); B.data.copy(out.data, A.data.length); const o = A.data.length * 2
    for (let i = 0; i < A.data.length; i += 4) { let most = 0; for (let k = 0; k < 3; k++) { const d = Math.abs(A.data[i + k] - B.data[i + k]); most = Math.max(most, d); sum += d; out.data[o + i + k] = Math.min(255, d * 4) } out.data[o + i + 3] = 255; if (most > 24) far++ }
    writeFileSync(`${dir}/${name}.png`, PNG.sync.write(out, { deflateLevel: 1 }))
    console.log(name.padEnd(15) + [low[0].toFixed(1), low[1].toFixed(1), info[0].calls, info[1].calls, (info[0].tris / 1e6).toFixed(2), (info[1].tris / 1e6).toFixed(2), (100 * far / width / height).toFixed(1) + '%', (sum / width / height / 3).toFixed(2)].map(t => String(t).padStart(8)).join(''))
  }
  console.log('errors', JSON.stringify(errs.map(e => [...new Set(e)].slice(0, 4))))
} finally { await b.close(); for (const s of servers) await s.close() }
