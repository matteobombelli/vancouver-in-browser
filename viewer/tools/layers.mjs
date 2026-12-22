// What costs what: per layer and pass, processor and graphics, corners or pixels. About 15 s a view.
// usage: node viewer/tools/layers.mjs [--views harbour,street | --at name:E,N,h,heading,pitch;...   h below 10 = above the ground] [--root data/work/P1/base] [--hour 21] [--size 1600x900]
// all = whole frame; cpu = until render() returns; tiny = the same frame on 1/64 of the pixels (what corners and calls cost); shadow = extra for a frame that redraws the shadows
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { serve, VIEWS } from './serve.mjs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }, [width, height] = opt('size', '1600x900').split('x').map(Number)
const views = opt('at') ? Object.fromEntries(opt('at').split(';').map((q, i) => { const [n, c] = q.includes(':') ? q.split(':') : ['here' + (i || ''), q]; return [n, c.split(',').map(Number)] })) : Object.fromEntries((opt('views')?.split(',') ?? Object.keys(VIEWS)).map(v => [v, VIEWS[v]]))
const s = await serve(opt('root')), b = (await turn(true), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })), errs = []
try {
  const p = await b.newPage({ viewport: { width, height } }); p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs.push(m.text().slice(0, 200))); p.on('pageerror', e => errs.push(String(e)))
  await p.addInitScript(() => { Error.stackTraceLimit = 60; const tools = window.__THREE_DEVTOOLS__ = new EventTarget(); let mine
    tools.addEventListener('observe', e => { const s = e.detail; if (!s.isScene || mine) return; mine = s; const add = s.add; s.add = function (...o) { const n = new Error().stack.match(/src\/layers\/(\w+)\.ts/)?.[1]; for (const x of o) x.userData.layer ??= n; return add.apply(this, o) } }) })
  await p.goto(`${s.url}?at=${Object.values(views)[0]}${opt('hour') ? '&hour=' + opt('hour') : ''}`); await p.waitForFunction('window.van', null, { timeout: 60000 })
  for (const [v, pose] of Object.entries(views)) {
    await p.evaluate(([e, n, h, hd, pt]) => { const c = van.ctx.camera; c.position.set(e - 491000, h, 5456000 - n); c.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ') }, pose)
    await p.waitForTimeout(600); for (let i = 0, ok = 0; i < 100 && ok < 5; i++) { ok = await p.evaluate('van.idle()') ? ok + 1 : 0; await p.waitForTimeout(150) }
    if (pose[2] < 10) { await p.evaluate(([e, n, h]) => { const c = van.ctx.camera; c.position.y = (van.ctx.groundAt(e - 491000, 5456000 - n) ?? 0) + h }, pose); await p.waitForTimeout(600); for (let i = 0, ok = 0; i < 100 && ok < 5; i++) { ok = await p.evaluate('van.idle()') ? ok + 1 : 0; await p.waitForTimeout(150) } }
    const r = await p.evaluate(([w, h]) => {
      const r = van.ctx.renderer, g = r.getContext(), x = new Uint8Array(4), end = () => g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, x); r.setAnimationLoop(null)
      let cpu = 0; const f = () => { const t = performance.now(); van.frame(t); cpu += performance.now() - t; end() }
      // two states in turns, many short turns: the graphics chip changes its clock and other jobs share it, so only neighbours in time compare
      const turns = (off, on, rounds = 14, n = 3) => {
        const A = [], B = [], C = [], D = [], one = (T, U) => { f(); cpu = 0; const t = performance.now(); for (let i = 0; i < n; i++) f(); T.push((performance.now() - t) / n); U.push(cpu / n) }
        for (let k = 0; k < rounds; k++) { on(); one(A, C); off(); one(B, D) } on()
        const q = x => x.sort((m, n) => m - n)[Math.floor(rounds * .3)]; return [q(A), q(A) - q(B), q(C), q(C) - q(D)]
      }
      const tiny = on => { r.setViewport(0, 0, on ? w / 8 : w, on ? h / 8 : h) } // a smaller canvas would make the layers load other tiles: draw into a corner instead
      for (const t = performance.now(); performance.now() - t < 500;) f()
      const names = [...new Set(van.ctx.scene.children.map(o => o.userData.layer).filter(Boolean))].sort(), set = (n, on) => { for (const o of van.ctx.scene.children) if (n.includes(o.userData.layer)) o.traverse(q => { if (!q.isLight) q.layers.set(on ? 0 : 31) }) }
      const measure = n => { const big = turns(() => set(n, false), () => set(n, true)); set(n, false); f(); const i1 = van.info(); tiny(true); const lo = turns(() => set(n, false), () => set(n, true), 10); tiny(false); f(); const i0 = van.info(); return { big, lo, calls: i0.calls - i1.calls, tris: (i0.tris - i1.tris) / 1e6 } }
      const out = [], every = measure(names), R = r.render, S = r.shadowMap; let shade = false; r.render = (...q) => { if (shade) S.needsUpdate = true; R.apply(r, q) }
      const shaded = turns(() => { shade = false }, () => { shade = true }); shade = true; f(); const si = van.info(); shade = false; f(); const info = van.info(); r.render = R
      out.push(['(all)', every.big[0], every.lo[0], every.big[2], info.calls, info.tris / 1e6, shaded[1], si.calls - info.calls, (si.tris - info.tris) / 1e6], ['(nothing)', every.big[0] - every.big[1], every.lo[0] - every.lo[1], every.big[2] - every.big[3], 0, 0])
      for (const n of names) { const m = measure([n]); out.push([n, m.big[1], m.lo[1], m.big[3], m.calls, m.tris]) }
      const up = {}; for (const l of van.layers) if (l.update) { const t = performance.now(); for (let i = 0; i < 40; i++) l.update(.016, van.ctx.camera); up[l.name] = (performance.now() - t) / 40 }
      r.setAnimationLoop(van.frame); return { out, up }
    }, [width, height])
    console.log(`\n${v.padEnd(12)}${['ms', 'tiny', 'cpu', 'calls', 'Mtris', 'shadow', 'calls', 'Mtris'].map(t => t.padStart(8)).join('')}`)
    for (const [n, ...q] of r.out.sort((x, y) => y[1] - x[1])) if (n[0] === '(' || Math.abs(q[0]) > .05 || q[3]) console.log(n.padEnd(12) + q.map((x, i) => x.toFixed([2, 2, 2, 0, 2, 2, 0, 2][i]).padStart(8)).join(''))
    console.log('update ms  ', Object.entries(r.up).filter(e => e[1] > .02).sort((x, y) => y[1] - x[1]).map(([n, t]) => `${n} ${t.toFixed(2)}`).join(', '))
  }
  console.log('errors', JSON.stringify([...new Set(errs)].slice(0, 5)))
} finally { await b.close(); await s.close() }
