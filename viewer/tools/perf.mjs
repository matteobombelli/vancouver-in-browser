// Where does the time go? The same tests for two (or more) versions of the page, one browser after the other and never two at once, or they would measure each other. About 4 minutes for two versions in one browser, if both start fast.
// usage: node viewer/tools/perf.mjs before=http://localhost:5200/ after=http://localhost:5300/ [--browser firefox,edge] [--rounds 2] [--tests load,still,fly,gpu] [--poses towers,eye] [--size 2560x1440] [--out data/work/tmp/perf.json]
//   load   the first visit (empty profile) and the next one: seconds until the city is there, what they were spent on, how long the page stood still
//   still  ms a frame at some places: script alone, script and graphics card one after the other, what the script does, calls to the graphics card
//   fly    three flights at the pace of the screen, in a window beyond its edge (--free: without any limit): frames a second, slow frames, stops
//   gpu    ms on the graphics card by kind of work (Edge and Chrome only: Firefox has no timer for it)
// The graphics driver keeps shaders of its own, outside any browser profile, so a first visit here is a little faster than the very first on a new computer.
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'; import { dirname, resolve } from 'node:path'; import os from 'node:os'
import { chromium } from 'playwright-core'
import { firefox } from './firefox.mjs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }, versions = a.filter(x => /^\w+=http/.test(x)).map(x => [x.slice(0, x.indexOf('=')), x.slice(x.indexOf('=') + 1)])
const browsers = opt('browser', 'firefox,edge').split(','), rounds = +opt('rounds', 2), tests = opt('tests', 'load,still,fly,gpu').split(','), [width, height] = opt('size', '2560x1440').split('x').map(Number), out = resolve(opt('out', 'data/work/tmp/perf.json')), TMP = os.tmpdir().replaceAll('\\', '/') + '/vancouver-perf/'
if (!versions.length) { console.log('usage: node viewer/tools/perf.mjs before=URL after=URL'); process.exit(1) }
const POSES = { harbour: [491250, 5460700, 520, 180, -24], towers: [491250, 5459250, 90, 150, -8], street: [491120, 5459050, 45, 135, -12], eye: [492385, 5456300, 1.7, 180, 3], houses: [492600, 5455200, 60, 200, -15], region: [491000, 5452000, 2500, 0, -30], night: [491250, 5459250, 90, 150, -8, 21] }, poses = opt('poses')?.split(',') ?? Object.keys(POSES)
/** from, metres a second, degrees a second, seconds */
const FLIGHTS = { 'over downtown': [[491250, 5460500, 260, 180, -20], 55, 0, 20], 'along the streets': [[491120, 5459050, 30, 135, -8], 25, 0, 20], 'turning on the spot': [[491250, 5459250, 90, 0, -8], 0, 30, 12] }

/** Runs before the page: watches every call to WebGL, every program being built and how long the page stands still. */
const WATCH = `(() => {
  const P = WebGL2RenderingContext.prototype, now = () => performance.now(), own = {}, spent = { shaders: 0, uploads: 0, other: 0 }, pending = new Map(), ticks = []; let gl = null, ext = null, linked = 0
  const group = k => /shader|program|uniform(Loc|Block)|ActiveUni|ActiveAtt|AttribLoc/i.test(k) && !/^uniform|useProgram/.test(k) ? 'shaders' : /^(compressed)?tex(Sub)?(Image|Storage)|^buffer(Sub)?Data|generateMipmap/i.test(k) || /^compressedTex/.test(k) ? 'uploads' : 'other'
  for (const k of Object.getOwnPropertyNames(P)) { const d = Object.getOwnPropertyDescriptor(P, k); if (typeof d.value !== 'function' || k === 'constructor') continue; own[k] = d.value; const g = group(k), f = d.value
    P[k] = function (...x) { const t = now(), r = f.apply(this, x); spent[g] += now() - t; if (k === 'linkProgram') { gl = this; linked++; ext ??= own.getExtension.call(gl, 'KHR_parallel_shader_compile') ?? false; if (ext) pending.set(x[0], null); else { pending.set(x[0], own.fenceSync.call(gl, gl.SYNC_GPU_COMMANDS_COMPLETE, 0)); own.flush.call(gl) } } return r } }
  const look = () => { let n = 0; for (const [p, mark] of pending) { if (n > 3) break; const ok = !own.isProgram.call(gl, p) || (ext ? own.getProgramParameter.call(gl, p, ext.COMPLETION_STATUS_KHR) : own.getSyncParameter.call(gl, mark, gl.SYNC_STATUS) === gl.SIGNALED); if (ok) { if (mark) own.deleteSync.call(gl, mark); pending.delete(p) } else n++ } return pending.size }
  let last = 0, timer = setInterval(() => { const t = now(); ticks.push([last, t, look(), linked, spent.shaders, spent.uploads, spent.other]); last = t }, 5)
  const gaps = []; let f0 = 0, on = true; const beat = () => { const t = now(); gaps.push([f0, t - f0]); f0 = t; if (on) requestAnimationFrame(beat) }; requestAnimationFrame(beat)
  const marks = {}; const see = setInterval(() => { const v = window.van; if (!v) return; const there = v.front ? v.front.lifted : v.usable(); if (there) marks.there ??= now(); if (v.idle()) { marks.complete ??= now(); clearInterval(see) } }, 20)
  window.__watch = { marks, linked: () => linked, off() { on = false; clearInterval(timer); clearInterval(see); for (const k in own) P[k] = own[k] },
    /** every moment until the end belongs to one kind of work: the first of these that was going on */
    report() {
      const end = marks.complete ?? now(), sum = { shaders: 0, uploads: 0, script: 0, files: 0, waiting: 0 }, res = performance.getEntriesByType('resource'), busy = { script: 0, shaders: 0, uploads: 0 }; let was = [0, 0, 0, 0, 0, 0, 0]
      for (const t of ticks) { if (t[0] > end) break; const long = Math.min(t[1], end) - t[0], sh = t[4] - was[4], up = t[5] - was[5], ot = t[6] - was[6], stood = long > 9 ? long - 5 : 0
        if (stood) { busy.shaders += Math.min(sh, stood); busy.uploads += Math.min(up, stood); busy.script += Math.max(stood - sh - up, 0) }
        const net = res.some(r => r.startTime < t[1] && r.responseEnd > t[0]) || t[1] < 300 && !linked
        if (was[2] || t[2] || sh > long / 2) sum.shaders += long; else if (up > long / 2) sum.uploads += long; else if (stood) sum.script += long; else if (net) sum.files += long; else sum.waiting += long; was = t }
      const g = gaps.filter(x => x[0] < end); for (const o of [sum, busy]) for (const k in o) o[k] = Math.round(o[k])
      return { there_s: +((marks.there ?? NaN) / 1000).toFixed(2), complete_s: +((marks.complete ?? NaN) / 1000).toFixed(2), wall_ms: sum, page_busy_ms: busy, frozen_ms: Math.round(g.filter(x => x[1] > 100).reduce((s, x) => s + x[1], 0)), longest_freeze_ms: Math.round(Math.max(0, ...g.map(x => x[1]))), programs: linked, files: res.length, MB: +(res.reduce((s, r) => s + (r.encodedBodySize || 0), 0) / 1e6).toFixed(1) }
    } }
})()`

/** At the pace of a screen: Edge in a window (outside the screen's edge), which draws when the screen does; Firefox too. --free: without windows and as fast as they can, which fills the line to the graphics card as no screen would. */
const free = process.argv.includes('--free')
async function open(which, profile) {
  if (which === 'firefox') return firefox({ profile, width, height, before: WATCH, window: !free, prefs: free ? { 'layout.frame_rate': 0 } : {} })
  const c = await chromium.launchPersistentContext(profile, { channel: which === 'edge' ? 'msedge' : 'chrome', headless: free, viewport: { width, height }, args: [...(process.platform === 'win32' ? ['--use-angle=d3d11'] : []), '--enable-gpu', ...(free ? ['--disable-frame-rate-limit', '--disable-gpu-vsync'] : ['--window-position=-9000,0', `--window-size=${width},${height}`, '--disable-features=CalculateNativeWinOcclusion', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding'])] }), p = c.pages()[0], logs = []
  p.on('console', m => logs.push([m.type(), m.text()])); p.on('pageerror', e => logs.push(['error', String(e)])); await p.addInitScript(WATCH)
  return { logs, goto: u => p.goto(u, { waitUntil: 'commit' }), eval: (f, ...x) => p.evaluate(`(${f})(...${JSON.stringify(x)})`), close: () => c.close() }
}
const rest = ms => new Promise(r => setTimeout(r, ms))
async function visit(b, url) {
  await b.goto(url + (url.includes('?') ? '&' : '?') + 'shade=on'); const t = Date.now() // contact shade is never switched off to win time
  while (Date.now() - t < 170000 && !(await b.eval(() => !!window.__watch?.marks.complete).catch(() => false))) await rest(150)
  const r = await b.eval(() => __watch.report()); await b.eval(() => { __watch.off() }); return r
}
/** in the page: go to a place and wait until all of it is there */
const GO = `async p => { const v = van, wait = ms => new Promise(q => setTimeout(q, ms)), [e, n, up, hd, pt, hour] = p, x = e - 491000, z = 5456000 - n; v.day.hour = hour ?? 15
  for (let i = 0; i < 2; i++) { v.ctx.camera.position.set(x, up < 10 ? (v.ctx.groundAt(x, z) ?? 0) + up : up, z); v.ctx.camera.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ'); const t = performance.now(); await wait(800); while (!v.idle() && performance.now() - t < 9000) await wait(100) } }`
const STILL = `async () => {
  const v = van, R = v.ctx.renderer, gl = R.getContext(), px = new Uint8Array(4), now = () => performance.now(), wait = ms => new Promise(q => setTimeout(q, ms)); R.setAnimationLoop(null)
  const js = [], all = [], end = () => WebGL2RenderingContext.prototype.readPixels.call(gl, 0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); for (let i = 0; i < 70; i++) { const t = now(); v.frame(); const m = now(); end(); if (i > 9) { js.push(m - t); all.push(now() - t) } if (i % 10 === 9) await wait(0) }
  const mid = l => +l.sort((a, b) => a - b)[l.length >> 1].toFixed(2), out = { script_ms: mid(js), all_ms: mid(all), slow_ms: +all[Math.floor(all.length * .95)].toFixed(2), ...v.info() }
  // what the script does: each moment belongs to the innermost of the things wrapped here
  const sum = {}, stack = []; let at = 0; const back = [], enter = k => { const t = now(); if (stack.length) sum[stack.at(-1)] = (sum[stack.at(-1)] ?? 0) + t - at; stack.push(k); at = t }, leave = () => { const t = now(), k = stack.pop(); sum[k] = (sum[k] ?? 0) + t - at; at = t }
  const wrap = (o, k, name) => { const f = o[k], had = Object.hasOwn(o, k); if (!f) return; o[k] = function (...x) { enter(typeof name === 'string' ? name : name(...x)); try { return f.apply(this, x) } finally { leave() } }; back.push(() => { if (had) o[k] = f; else delete o[k] }) }
  for (const l of v.layers) wrap(l, 'update', 'layer ' + l.name)
  wrap(R, 'render', (s, c) => s === v.ctx.scene && c === v.ctx.camera ? 'drawing: picture' : s === v.ctx.scene ? 'drawing: shadows' : 'drawing: small pictures'); wrap(R.shadowMap, 'render', 'drawing: shadows')
  for (const k of ['getQueryParameter', 'getSyncParameter', 'readPixels', 'getBufferSubData', 'clientWaitSync', 'getParameter']) wrap(gl, k, 'asking the card'); for (const k of ['bufferData', 'bufferSubData', 'texSubImage2D', 'texImage2D', 'texSubImage3D', 'compressedTexSubImage2D', 'compressedTexSubImage3D']) wrap(gl, k, 'sending to the card')
  const N = 40; for (let i = 0; i < N; i++) { enter('rest'); v.frame(); leave(); end(); if (i % 10 === 9) await wait(0); if (i === 9) for (const k in sum) sum[k] = 0 } back.reverse().forEach(f => f())
  out.parts = Object.fromEntries(Object.entries(sum).map(([k, x]) => [k, +(x / (N - 10)).toFixed(3)]).sort((a, b) => b[1] - a[1]))
  const count = {}, P = WebGL2RenderingContext.prototype, names = Object.getOwnPropertyNames(P).filter(k => typeof Object.getOwnPropertyDescriptor(P, k).value === 'function' && k !== 'constructor'); for (const k of names) { const f = P[k]; gl[k] = function (...x) { count[k] = (count[k] ?? 0) + 1; return f.apply(gl, x) } }
  for (let i = 0; i < 5; i++) v.frame(); for (const k of names) delete gl[k]
  out.gl_calls = Math.round(Object.values(count).reduce((s, x) => s + x, 0) / 5); out.gl_top = Object.entries(count).sort((a, b) => b[1] - a[1]).slice(0, 6).map(([k, x]) => k + ' ' + Math.round(x / 5)); R.setAnimationLoop(() => (v.turn ?? v.frame)()); return out
}`
const FLY = `async (from, speed, turn, secs) => { await (${GO})(from); const v = van, R = v.ctx.renderer, c = v.ctx.camera, hd = from[3] * Math.PI / 180, x = c.position.x, z = c.position.z; R.setAnimationLoop(null); const gaps = [], js = []
  await new Promise(done => { const t0 = performance.now(); let last = t0; const f = () => { const t = performance.now(), s = (t - t0) / 1000; if (s > secs) return done(); c.position.set(x + Math.sin(hd) * speed * s, c.position.y, z - Math.cos(hd) * speed * s); c.rotation.set(from[4] * Math.PI / 180, -hd - turn * s * Math.PI / 180, 0, 'YXZ'); const a = performance.now(); if (!v.turn) v.frame(); else if (!v.turn(t)) return requestAnimationFrame(f); gaps.push(t - last); last = t; js.push(performance.now() - a); requestAnimationFrame(f) }; requestAnimationFrame(f) })
  R.setAnimationLoop(() => (v.turn ?? v.frame)()); gaps.shift(); const n = gaps.length, total = gaps.reduce((s, x) => s + x, 0), S = gaps.toSorted((a, b) => a - b), J = js.toSorted((a, b) => a - b), q = (l, p) => +l[Math.min(l.length - 1, Math.floor(l.length * p))].toFixed(1)
  return { fps: +(n / total * 1000).toFixed(1), frame_ms: q(S, .5), slow_1_in_100_ms: q(S, .99), longest_ms: q(S, 1), over_16_7ms: gaps.filter(x => x > 16.7).length, over_50ms: gaps.filter(x => x > 50).length, frames: n, script_ms: q(J, .5) } }`
const GPU = `async p => { await (${GO})(p); const v = van, R = v.ctx.renderer, gl = R.getContext(), T = gl.getExtension('EXT_disjoint_timer_query_webgl2'), wait = ms => new Promise(q => setTimeout(q, ms)); if (!T) return null; R.setAnimationLoop(null)
  const get = q => gl.getQueryParameter(q, gl.QUERY_RESULT_AVAILABLE) ? gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6 : NaN, whole = []; for (let i = 0; i < 15; i++) { const q = gl.createQuery(); gl.beginQuery(T.TIME_ELAPSED_EXT, q); v.frame(); gl.endQuery(T.TIME_ELAPSED_EXT); whole.push(q); await wait(12) } await wait(250)
  const w = whole.map(get).filter(x => x > 0).sort((a, b) => a - b), draw = R.renderBufferDirect, sum = {}, Q = [], N = 9
  R.renderBufferDirect = function (cam, scene, geo, mat, obj, g) { const q = gl.createQuery(); gl.beginQuery(T.TIME_ELAPSED_EXT, q); draw.call(R, cam, scene, geo, mat, obj, g); gl.endQuery(T.TIME_ELAPSED_EXT); let name = ''; for (let o = obj; o && o !== v.ctx.scene; o = o.parent) name = o.name || name; Q.push([q, scene === v.ctx.scene ? 'picture: ' + (name || mat.name || obj.type).replace(/[-_ ]?\\d+.*/, '') : !scene || obj.customDepthMaterial === mat ? 'shadows' : 'small pictures and last pass']) }
  for (let i = 0; i < N; i++) { v.frame(); await wait(12) } R.renderBufferDirect = draw; await wait(400); for (const [q, k] of Q) { const x = get(q); if (x > 0) sum[k] = (sum[k] ?? 0) + x / N } R.setAnimationLoop(() => (v.turn ?? v.frame)())
  return { gpu_ms: +(w[w.length >> 1] ?? NaN).toFixed(2), parts: Object.fromEntries(Object.entries(sum).map(([k, x]) => [k, +x.toFixed(3)]).sort((a, b) => b[1] - a[1]).slice(0, 14)) } }`

const busyCores = async () => { const c = () => os.cpus().reduce(([i, s], { times: t }) => [i + t.idle, s + t.user + t.nice + t.sys + t.idle + t.irq], [0, 0]), x = c(); await rest(1500); const y = c(); return +((1 - (y[0] - x[0]) / (y[1] - x[1])) * os.cpus().length).toFixed(1) }
const all = [], save = () => { mkdirSync(dirname(out), { recursive: true }); writeFileSync(out, JSON.stringify(all, null, 1)) }, say = (...x) => console.log(new Date().toTimeString().slice(0, 8), ...x), add = r => { all.push(r); save(); return r }
for (const which of browsers) for (let round = 1; round <= rounds; round++) for (const [name, url] of round % 2 ? versions : versions.toReversed()) {
  const profile = `${TMP}${which}-${name}`, tag = { browser: which, version: name, round }; if (tests.includes('load')) rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 }); const others = await busyCores(); if (others > 2) say(`note: other programs keep ${others} cores busy`)
  for (const nth of tests.includes('load') ? ['first visit', 'next visit'] : ['next visit']) {
    const b = await open(which, profile)
    try {
      const l = add({ ...tag, test: 'load', what: nth, others, ...await visit(b, url) }); say(which, name, nth, `there ${l.there_s} s, complete ${l.complete_s} s, frozen ${(l.frozen_ms / 1000).toFixed(1)} s`, JSON.stringify(l.wall_ms))
      if (nth === 'next visit') {
        if (tests.includes('still')) for (const k of poses) { const r = add({ ...tag, test: 'still', what: k, ...await b.eval(`async p => { await (${GO})(p); return (${STILL})() }`, POSES[k]) }); say(which, name, k, `script ${r.script_ms}, all ${r.all_ms}, slow ${r.slow_ms} ms, ${r.gl_calls} calls`) }
        if (tests.includes('fly')) for (const [k, f] of Object.entries(FLIGHTS)) { const r = add({ ...tag, test: 'fly', what: k, ...await b.eval(FLY, ...f) }); say(which, name, k, `${r.fps} frames a second, 1 in 100 over ${r.slow_1_in_100_ms} ms, longest ${r.longest_ms}`) }
        if (tests.includes('gpu') && which !== 'firefox') for (const k of poses) { const r = await b.eval(GPU, POSES[k]); if (r) { add({ ...tag, test: 'gpu', what: k, ...r }); say(which, name, k, `graphics card ${r.gpu_ms} ms`) } }
        const bad = b.logs.filter(l => l[0] === 'error').map(l => l[1].slice(0, 200)); if (bad.length) { add({ ...tag, test: 'errors', what: [...new Set(bad)] }); say('errors:', [...new Set(bad)].slice(0, 4)) }
      }
    } finally { await b.close(); await rest(1000) }
  }
}
// the table: the better of the rounds for times (what else runs on the machine only ever adds), every version side by side
const V = versions.map(v => v[0]), pick = (which, test, what, v, key, up) => { const l = all.filter(r => r.browser === which && r.test === test && r.what === what && r.version === v).map(r => key.split('.').reduce((o, k) => o?.[k], r)).filter(Number.isFinite); return l.length ? Math[up ? 'max' : 'min'](...l) : null }
for (const which of browsers) {
  console.log(`\n## ${which}\n| | ${V.join(' | ')} |\n|---|${V.map(() => '---|').join('')}`); const row = (label, test, what, key, up, f = x => x) => { const l = V.map(v => pick(which, test, what, v, key, up)); if (l.some(x => x !== null)) console.log(`| ${label} | ${l.map(x => x === null ? '–' : f(x)).join(' | ')} |`) }, s = x => (x / 1000).toFixed(1)
  for (const n of ['first visit', 'next visit']) { row(`${n}: city there, s`, 'load', n, 'there_s'); row(`${n}: complete, s`, 'load', n, 'complete_s'); row(`${n}: page frozen, s`, 'load', n, 'frozen_ms', 0, s); for (const k of ['shaders', 'uploads', 'script', 'files', 'waiting']) row(`${n}: of it ${k}, s`, 'load', n, 'wall_ms.' + k, 0, s) }
  for (const k of poses) { row(`${k}: script, ms`, 'still', k, 'script_ms'); row(`${k}: script + card, ms`, 'still', k, 'all_ms'); row(`${k}: card, ms`, 'gpu', k, 'gpu_ms'); row(`${k}: calls to the card`, 'still', k, 'gl_calls') }
  for (const k in FLIGHTS) { row(`${k}: frames a second`, 'fly', k, 'fps', 1); row(`${k}: slowest 1 in 100, ms`, 'fly', k, 'slow_1_in_100_ms'); row(`${k}: longest, ms`, 'fly', k, 'longest_ms') }
}
say('written', out); process.exit(0)
