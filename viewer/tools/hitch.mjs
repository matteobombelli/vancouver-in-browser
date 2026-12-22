// What makes single frames slow? Flies the bench path on the dev server under the CPU profiler and explains the longest frames. About 45 s.
// usage: node viewer/tools/hitch.mjs [count] [--cold] [--root FOLDER: serve this copy of viewer/ instead]
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { readFileSync } from 'node:fs'
import { COLD } from './cold.mjs'
import { serve } from './serve.mjs'
const src = readFileSync(new URL('./bench.mjs', import.meta.url), 'utf8'), PATH = eval(src.match(/const PATH = (\[[\s\S]*?\n\])/)[1]), POSE = eval(src.match(/const POSE = (`[\s\S]*?`)\n/)[1])
const at = process.argv.indexOf('--root'), own = at > 0 && await serve(process.argv[at + 1])
const b = (await turn(true), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })), p = await b.newPage({ viewport: { width: 1600, height: 900 } })
if (process.argv.includes('--cold')) await p.addInitScript(COLD); await p.routeWebSocket(/./, () => {}); await p.goto(own?.url ?? 'http://localhost:5199/'); await p.waitForFunction('window.van', null, { timeout: 20000 }); await p.evaluate(POSE); await p.evaluate('__pose(0)')
const t0 = Date.now(); for (let n = 0, i = 0; i < 160 && n < 6; i++) { n = await p.evaluate('van.idle()') ? n + 1 : 0; await p.waitForTimeout(250) }
console.log('ready after', Date.now() - t0, 'ms'); const c = await p.context().newCDPSession(p); await c.send('Profiler.enable'); await c.send('Profiler.setSamplingInterval', { interval: 250 }); await c.send('Profiler.start')
const slow = await p.evaluate(secs => new Promise(done => {
  const v = van, g = v.ctx.renderer.getContext(), px = new Uint8Array(4), out = [], all = [], seen = new Set(); v.ctx.renderer.setAnimationLoop(null)
  const fresh = () => { const f = []; v.ctx.scene.traverseVisible(o => { if (o.isMesh || o.isPoints || o.isLineSegments) { if (!seen.has(o.uuid)) { seen.add(o.uuid); let q = o; while (q.parent && q.parent !== v.ctx.scene) q = q.parent; f.push(`${q.name || q.type}/${o.name || o.type}/${o.material.name || o.material.type}`) } } }); return f }
  fresh(); let t0, last, shadowed = 0; const R = v.ctx.renderer.render; v.ctx.renderer.render = (...x) => { if (v.ctx.renderer.shadowMap.needsUpdate) shadowed++; R.apply(v.ctx.renderer, x) }
  const step = () => { const t = performance.now(); t0 ??= t; const s = (t - t0) / 1000; if (s > secs) return done({ all, out }); __pose(s); v.frame(t); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, px); const ms = performance.now() - t, n = fresh(); all.push(ms); const i = v.ctx.renderer.info, cost = [i.programs.length, i.memory.textures, i.memory.geometries, shadowed]; shadowed = 0; if (ms > 25) out.push({ s: +s.toFixed(2), ms: +ms.toFixed(1), new_objects: [...new Set(n)], new_programs: i.programs.slice(last?.[0]).map(q => `${q.name} ${q.type ?? ''} ${q.cacheKey.replace(/[\s\S]*?(void main|#include)[\s\S]*/, 'custom')}`.slice(0, 90) + ' ... ' + q.cacheKey.slice(-70).replace(/\s+/g, ' ')), programs_textures_geometries_shadow: [last, cost] }); last = cost; requestAnimationFrame(step) }
  requestAnimationFrame(step)
}), PATH.at(-1)[0])
const { profile } = await c.send('Profiler.stop'); await b.close(); await own?.close?.()
const { all, out } = slow, ms = all.sort((x, y) => x - y); console.log('frames', ms.length, 'median', ms[ms.length >> 1].toFixed(1), '95%', ms[ms.length * .95 | 0].toFixed(1), '99%', ms[ms.length * .99 | 0].toFixed(1), 'worst', ms.at(-1).toFixed(1)); console.log('frames over 25 ms'); for (const f of out) console.log('  ', JSON.stringify(f))
const N = new Map(profile.nodes.map(n => [n.id, n])); for (const n of profile.nodes) for (const k of n.children ?? []) N.get(k).parent = n
const idle = n => ['(idle)', '(program)', '(root)'].includes(n.callFrame.functionName), segs = []; let cur = null
profile.samples.forEach((id, i) => { const dt = (profile.timeDeltas[i + 1] ?? 0) / 1000; let q = N.get(id), inStep = false; for (let r = q; r; r = r.parent) if (r.callFrame.functionName === 'step') inStep = true; if (!inStep) { cur = null; return } if (!cur) segs.push(cur = { ms: 0, by: {} }); cur.ms += dt; const path = []; for (let r = q; r && r.callFrame.functionName !== 'step'; r = r.parent) path.push(`${r.callFrame.functionName || 'anon'}:${r.callFrame.url.split('/').pop().split('?')[0]}:${r.callFrame.lineNumber + 1}`); const key = path.slice(0, 7).join(' < '); cur.by[key] = (cur.by[key] ?? 0) + dt })
for (const s of segs.sort((x, y) => y.ms - x.ms).slice(0, +(parseInt(process.argv[2]) || 3))) { console.log(`\n${s.ms.toFixed(1)} ms`); for (const [k, v] of Object.entries(s.by).sort((x, y) => y[1] - x[1]).slice(0, 5)) console.log('  ', v.toFixed(1), k) }
