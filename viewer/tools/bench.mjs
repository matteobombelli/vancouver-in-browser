// Repeatable speed test against a production build served on its own port, in headless Chrome.
// usage: node viewer/tools/bench.mjs [--compare old.json] [--only load,flight,layers,memory] [--out name] [--cold] [--root FOLDER: test this copy of viewer/ instead] [--zip: files as tools/publish.mjs stores them]
// writes data/work/V7/<name>.json (default bench-<time>) and prints the table (also saved beside it as .txt)
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { COLD } from './cold.mjs'
import { build, preview } from 'vite'
import { gzipSync } from 'node:zlib'
import net from 'node:net'
import os from 'node:os'
import { readFileSync, writeFileSync, mkdirSync, statSync } from 'node:fs'
import { extname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }
const root = resolve(opt('root', fileURLToPath(new URL('..', import.meta.url)))), work = fileURLToPath(new URL('../../data/work/V7/', import.meta.url)), outDir = work + 'dist'
const parts = opt('only', 'load,flight,layers,memory').split(','), stamp = new Date().toISOString().slice(0, 19).replace(/:/g, '')
const sleep = ms => new Promise(r => setTimeout(r, ms))
const loadavg = () => +os.loadavg()[0].toFixed(1)
const sorted = x => [...x].sort((p, q) => p - q)
const pct = (x, p) => +(sorted(x)[Math.min(x.length - 1, Math.floor(p * x.length))] ?? 0).toFixed(2)
const best = x => +Math.min(...x).toFixed(2), median = x => pct(x, .5)

// ---------- server: vite preview plus a counter (and, optionally, a slow link) in front of it ----------
const stored = new Map(), zipped = f => { if (!stored.has(f)) { const d = readFileSync(f), z = /\.(glb|bin|json|js|wasm)$/.test(f) ? gzipSync(d, { level: 9 }) : d; stored.set(f, z.length < d.length * .9 ? z : d) } return stored.get(f) }      // the first run packs them: go by the best time
const freePort = () => new Promise(r => { const s = net.createServer().listen(0, () => { const { port } = s.address(); s.close(() => r(port)) }) })
async function server(mbit = 0, delay = 0) {
  const c = { bytes: 0, requests: 0, active: 0, lastEnd: 0, by: {}, failed: [] }
  let linkFree = 0
  const count = (req, res, next) => {
    const chunks = [], write = res.write.bind(res), end = res.end.bind(res)
    const key = req.url.split('?')[0].match(/^\/(tiles\/[^/]+|assets|basis)/)?.[1] ?? 'page'
    c.requests++; c.active++
    const took = x => { if (x && typeof x !== 'function') chunks.push(Buffer.from(x)) }
    res.write = (x, enc, cb) => { took(x); const f = typeof enc === 'function' ? enc : cb; if (f) process.nextTick(f); return true }
    res.end = (x, enc, cb) => {
      took(x)
      const body = Buffer.concat(chunks), done = typeof x === 'function' ? x : typeof enc === 'function' ? enc : cb
      c.bytes += body.length; c.by[key] = (c.by[key] ?? 0) + body.length
      if (res.statusCode >= 400) c.failed.push(`${res.statusCode} ${req.url}`)
      const finish = rest => end(rest?.length ? rest : undefined, () => { c.active--; c.lastEnd = Date.now(); done?.() })
      if (!mbit) { finish(body); return res }
      // one shared link: each 16 KB piece waits its turn
      let i = 0
      setTimeout(function send() {
        if (i >= body.length) return finish()
        const piece = body.subarray(i, i += 16384), now = performance.now()
        linkFree = Math.max(now, linkFree) + piece.length * 8 / (mbit * 1000)
        setTimeout(() => { write(piece); send() }, linkFree - now)
      }, delay)
      return res
    }
    next()
  }
  const TYPE = { '.json': 'application/json', '.glb': 'model/gltf-binary', '.webp': 'image/webp', '.png': 'image/png', '.wasm': 'application/wasm', '.js': 'text/javascript' }
  const tiles = (req, res, next) => {
    const f = join(root, 'public', decodeURIComponent(req.url.split('?')[0])); let s; try { s = statSync(f) } catch {}
    if (!s?.isFile()) return next(); res.setHeader('Content-Type', TYPE[extname(f)] ?? 'application/octet-stream'); res.end(a.includes('--zip') ? zipped(f) : readFileSync(f))
  }
  const port = await freePort()
  const s = await preview({ root, logLevel: 'error', build: { outDir }, preview: { port, strictPort: true }, plugins: [{ name: 'count', configurePreviewServer: s => void s.middlewares.use(count).use(tiles) }] })
  const reset = () => Object.assign(c, { bytes: 0, requests: 0, lastEnd: 0, by: {}, failed: [] })
  return { c, reset, url: `http://localhost:${port}/`, close: () => { s.httpServer.closeAllConnections(); s.httpServer.close() } }
}

// ---------- in the page, before anything else: note what happens in each frame ----------
function probe() {
  const P = window.__p = { first: 0, usable: 0, lastBusy: 0, ev: {}, buffers: 0, textures: 0, bufferBytes: 0, scene: null }
  const note = (k, v = 1) => { P.ev[k] = (P.ev[k] ?? 0) + v }
  const G = WebGL2RenderingContext.prototype, hook = (name, f) => { const o = G[name]; G[name] = function (...x) { f.apply(this, x); return o.apply(this, x) } }
  hook('linkProgram', () => note('shader compile'))
  for (const name of ['texImage2D', 'texImage3D', 'texSubImage2D', 'texSubImage3D', 'compressedTexImage2D', 'compressedTexSubImage2D']) hook(name, (...x) => {
    const d = x.findLast(v => ArrayBuffer.isView(v)), img = x.find(v => v && v.width && !ArrayBuffer.isView(v))
    const bytes = d ? d.byteLength : img ? img.width * img.height * 4 : 0
    if (bytes) note('texture upload KB', bytes / 1024)
  })
  const bound = {}, size = new Map()
  hook('bindBuffer', (t, b) => { bound[t] = b })
  hook('createBuffer', () => P.buffers++); hook('createTexture', () => P.textures++)
  hook('deleteBuffer', b => { if (b) { P.buffers--; P.bufferBytes -= size.get(b) ?? 0; size.delete(b) } })
  hook('deleteTexture', t => { if (t) P.textures-- })
  hook('bufferData', (t, d) => {
    const n = typeof d === 'number' ? d : d?.byteLength ?? 0, b = bound[t]
    P.bufferBytes += n - (size.get(b) ?? 0); size.set(b, n); note('geometry upload KB', n / 1024)
  })
  // which layer put what in the scene: the layer's own build chunk is on the call stack
  Error.stackTraceLimit = 60
  const tools = window.__THREE_DEVTOOLS__ = new EventTarget()
  tools.addEventListener('observe', e => {
    const s = e.detail
    if (!s.isScene || P.scene) return // the first Scene is the viewer's
    P.scene = s; const add = s.add
    s.add = function (...o) {
      const chunks = [...new Error().stack.matchAll(/assets\/([a-z]+)-[\w-]{8}\.js/g)].map(m => m[1])
      for (const x of o) x.userData.chunks = chunks
      return add.apply(this, o)
    }
  })
  const watch = () => {
    const v = window.van, t = performance.now()
    if (!v || !v.idle()) P.lastBusy = t
    if (v && v.frames.length && !P.first) P.first = t
    if (v?.usable?.()) P.usable ||= t; else P.usable = 0
    requestAnimationFrame(watch)
  }
  requestAnimationFrame(watch)
}

const chrome = free => turn(true).then(() => chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu', ...(free ? ['--disable-frame-rate-limit', '--disable-gpu-vsync'] : [])] }))
async function open(browser, srv, query = '') {
  const context = await browser.newContext({ viewport: { width: 1600, height: 900 } }), page = await context.newPage(), errors = []
  page.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errors.push(m.text().slice(0, 200))); page.on('pageerror', e => errors.push(String(e)))
  await page.addInitScript(probe); if (a.includes('--cold')) await page.addInitScript(COLD); srv.reset()
  await page.goto(srv.url + query)
  return { context, page, errors }
}
/** Wait until no request is open and every layer has been idle for a second. Returns ms since navigation. */
async function settle(page, srv, limit = 60) {
  const t0 = Date.now()
  for (;;) {
    const s = await page.evaluate(() => ({ now: performance.now(), busy: window.__p.lastBusy, first: window.__p.first, usable: window.__p.usable, origin: performance.timeOrigin, van: !!window.van }))
    const last = Math.max(s.busy, srv && srv.c.lastEnd ? srv.c.lastEnd - s.origin : 0)
    if (s.van && s.first && !(srv?.c.active) && s.now - last > 1000) return { loaded: true, first_ms: Math.round(s.first), usable_ms: Math.round(s.usable), settled_ms: Math.round(last) }
    if (Date.now() - t0 > limit * 1000) return { loaded: false, first_ms: Math.round(s.first), usable_ms: Math.round(s.usable), settled_ms: Math.round(s.now) }
    await sleep(100)
  }
}

// ---------- a. first view ----------
async function firstView(browser, srv, runs) {
  const all = []
  for (let i = 0; i < runs; i++) {
    const load = loadavg(), { context, page, errors } = await open(browser, srv)
    const s = await settle(page, srv)
    all.push({ ...s, bytes: srv.c.bytes, requests: srv.c.requests, by_folder: { ...srv.c.by }, failed: srv.c.failed, errors, load })
    await context.close()
  }
  const col = k => all.map(r => r[k])
  return { bytes: median(col('bytes')), requests: median(col('requests')), loaded: all.every(r => r.loaded), first_picture_ms: { best: best(col('first_ms')), median: median(col('first_ms')) }, usable_ms: { best: best(col('usable_ms')), median: median(col('usable_ms')) }, settled_ms: { best: best(col('settled_ms')), median: median(col('settled_ms')) }, runs: all }
}

// ---------- b. flight ----------
// seconds, east, north, height (0 = street level: the fly controls hold the camera just above the ground), heading, pitch
const PATH = [
  [0, 491250, 5460700, 300, 180, -20], [7, 491250, 5459700, 300, 180, -25], [11, 491300, 5459380, 60, 190, -10],
  [14, 491260, 5459200, 60, 200, -10], [18, 491140, 5459080, 60, 135, -15], [20, 491120, 5459050, 0, 135, 0], [25, 491300, 5458870, 0, 135, 0],
]
/** Runs in the page: put the camera where the path says at `s` seconds. */
const POSE = `window.__pose = s => {
  const P = ${JSON.stringify(PATH)}; let i = 0; while (i < P.length - 2 && s > P[i + 1][0]) i++
  const [p, q] = [P[i], P[i + 1]], k = Math.min(Math.max((s - p[0]) / (q[0] - p[0]), 0), 1), at = j => p[j] + (q[j] - p[j]) * k
  const hd = p[4] + (((q[4] - p[4]) % 360 + 540) % 360 - 180) * k, c = van.ctx.camera
  c.position.set(at(1) - 491000, at(3), 5456000 - at(2)); c.rotation.set(at(5) * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ')
}`
async function flight(browser, srv) {
  const { context, page, errors } = await open(browser, srv)
  await settle(page, srv); await page.evaluate(POSE)
  await page.evaluate(() => { window.__pose(0) }); await settle(page, srv)
  // what one ground-height query costs where the flight ends up: several layers call it on a timer
  const groundAt_ms = await page.evaluate(() => { const c = window.__p.scene && window.van.ctx; const t = performance.now(); for (let i = 0; i < 20; i++) c.groundAt(250, -3250); return +((performance.now() - t) / 20).toFixed(2) })
  const load = loadavg(), before = srv.c.requests
  const frames = await page.evaluate(seconds => new Promise(done => {
    const v = window.van, P = window.__p, r = v.ctx.renderer, g = r.getContext(), px = new Uint8Array(4), out = []
    const tiles = o => { if (o.tilesRenderer && !o.__heard) { o.__heard = true; o.tilesRenderer.addEventListener('load-model', e => { const k = 'tile ' + e.tile.content.uri.replace('.glb', ''); const name = o.tilesRenderer.rootURL.match(/tiles\/(\w+)/)[1]; P.ev[`${k} (${name})`] = 1 }) } }
    v.ctx.scene.children.forEach(tiles)
    const cpu = {}
    for (const l of v.layers) if (l.update) { const u = l.update; l.update = (...x) => { const t = performance.now(); u.apply(l, x); cpu[l.name] = performance.now() - t } }
    let shadow = false
    const render = r.render
    r.render = (...x) => { shadow ||= r.shadowMap.needsUpdate; render.apply(r, x) }
    r.setAnimationLoop(null)
    let t0 = 0, prev = null, warm = 30 // frames held at the start, so the switch of loops is not counted
    const step = () => {
      if (warm) { warm--; window.__pose(0); v.frame(performance.now()); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, px); P.ev = {}; shadow = false; return requestAnimationFrame(step) }
      const t = performance.now(); t0 ||= t
      const s = (t - t0) / 1000
      if (prev) {
        const ev = Object.entries(P.ev).filter(([k, n]) => !k.endsWith('KB') || n > 256).map(([k, n]) => k.endsWith('KB') ? `${k.slice(0, -3)} ${Math.round(n)} KB` : n > 1 ? `${k} x${n}` : k)
        if (shadow) ev.push('shadow redraw')
        for (const [k, ms] of Object.entries(prev.cpu)) if (ms > 4) ev.push(`${k} update ${ms.toFixed(0)} ms`)
        out.push({ raw: { ...P.ev }, at_s: +prev.s.toFixed(2), ms: t - prev.t, in_frame_ms: +prev.work.toFixed(1), events: ev, cpu: prev.cpu })
      }
      P.ev = {}; shadow = false
      if (s > seconds) { r.render = render; return done(out) }
      window.__pose(s); v.frame(t); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, px)
      prev = { s, t, work: performance.now() - t, cpu: { ...cpu } }
      requestAnimationFrame(step)
    }
    requestAnimationFrame(step)
  }), PATH.at(-1)[0])
  const gpu = await page.evaluate(() => { const g = window.van.ctx.renderer.getContext(), e = g.getExtension('WEBGL_debug_renderer_info'); return e && g.getParameter(e.UNMASKED_RENDERER_WEBGL) })
  await context.close()
  const ms = frames.map(f => f.ms), names = Object.keys(frames.at(-1).cpu)
  return {
    load, load_after: loadavg(), gpu, errors, frames: ms.length, p50: pct(ms, .5), p95: pct(ms, .95), p99: pct(ms, .99), worst: +Math.max(...ms).toFixed(1),
    over_16_7: ms.filter(t => t > 16.7).length, over_33: ms.filter(t => t > 33.3).length,
    groundAt_ms, requests_in_flight: srv.c.requests - before,
    totals: { tiles_added: frames.reduce((n, f) => n + Object.keys(f.raw).filter(k => k.startsWith('tile ')).length, 0), shader_compiles: frames.reduce((n, f) => n + (f.raw['shader compile'] ?? 0), 0), shadow_redraws: frames.filter(f => f.events.includes('shadow redraw')).length, frames_with_a_layer_update_over_4ms: frames.filter(f => Object.values(f.cpu).some(t => t > 4)).length },
    update_cpu_ms_p95: Object.fromEntries(names.map(n => [n, pct(frames.map(f => f.cpu[n] ?? 0), .95)])),
    ten_worst: [...frames].sort((p, q) => q.ms - p.ms).slice(0, 10).map(({ cpu, raw, ...f }) => ({ ...f, ms: +f.ms.toFixed(1) })),
  }
}

// ---------- c. cost per layer ----------
const VIEWS = { harbour: '491250,5460700,520,180,-24', towers: '491250,5459250,90,150,-8', street: '491120,5459050,45,135,-12' }
async function layerCost(browser, srv) {
  const out = {}
  for (const [view, at] of Object.entries(VIEWS)) {
    const { context, page, errors } = await open(browser, srv, `?at=${at}`)
    const s = await settle(page, srv), load = loadavg()
    const r = await page.evaluate(rounds => {
      const v = window.van, r = v.ctx.renderer, g = r.getContext(), px = new Uint8Array(4)
      r.setAnimationLoop(null)
      const frame = () => { v.frame(performance.now()); g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, px) }
      const names = v.layers.map(l => l.name), mine = {}
      for (const o of v.ctx.scene.children) { const n = o.userData.chunks?.find(c => names.includes(c)); if (n) (mine[n] ??= []).push(o) }
      const variants = ['(all)', ...Object.keys(mine)], res = Object.fromEntries(variants.map(n => [n, { ms: [] }]))
      const show = (n, on) => { for (const o of mine[n] ?? []) o.traverse(x => x.layers.set(on ? 0 : 31)) }
      for (let k = 0; k < rounds; k++) for (const n of variants) {
        show(n, false); for (let i = 0; i < 4; i++) frame()
        const t = performance.now(); for (let i = 0; i < 15; i++) frame()
        res[n].ms.push((performance.now() - t) / 15); Object.assign(res[n], v.info()); show(n, true)
      }
      return { res, unattributed: v.ctx.scene.children.filter(o => !o.userData.chunks?.some(c => names.includes(c))).length }
    }, 5)
    const all = r.res['(all)']
    out[view] = {
      load, loaded: s.loaded, settled_ms: s.settled_ms, errors, unattributed_objects: r.unattributed,
      all: { ms_best: best(all.ms), ms_median: median(all.ms), calls: all.calls, tris: all.tris },
      layers: Object.fromEntries(Object.entries(r.res).filter(([n]) => n !== '(all)').map(([n, x]) => [n, {
        ms_saved_best: +(best(all.ms) - best(x.ms)).toFixed(2), ms_saved_median: +(median(all.ms) - median(x.ms)).toFixed(2), calls: all.calls - x.calls, tris: all.tris - x.tris,
      }])),
    }
    await context.close()
  }
  return out
}

// ---------- d. memory over three loops of the flight (4x speed), returning to the start each time ----------
async function memory(browser, srv) {
  const { context, page, errors } = await open(browser, srv), cdp = await context.newCDPSession(page)
  await settle(page, srv); await page.evaluate(POSE)
  const sample = async () => {
    await page.evaluate(() => { window.__pose(0) }); await sleep(500); await settle(page, srv)
    await cdp.send('HeapProfiler.collectGarbage')
    const heap = (await cdp.send('Runtime.getHeapUsage')).usedSize / 1e6
    const m = await page.evaluate(() => ({ geometries: window.van.ctx.renderer.info.memory.geometries, textures: window.van.ctx.renderer.info.memory.textures, gl_buffers: window.__p.buffers, gl_textures: window.__p.textures, gl_buffer_mb: +(window.__p.bufferBytes / 1e6).toFixed(1) }))
    return { heap_mb: +heap.toFixed(1), ...m, requests: srv.c.requests }
  }
  const load = loadavg(), samples = [await sample()]
  for (let i = 0; i < 3; i++) {
    await page.evaluate(seconds => new Promise(done => {
      let t0 = 0
      const step = t => { t0 ||= t; const s = (t - t0) * 4 / 1000; window.__pose(Math.min(s, seconds)); if (s < seconds) requestAnimationFrame(step); else done() }
      requestAnimationFrame(step)
    }), PATH.at(-1)[0])
    samples.push(await sample())
  }
  await context.close()
  const growth = Object.fromEntries(Object.keys(samples[0]).map(k => [k, +(samples[3][k] - samples[1][k]).toFixed(1)]))
  return { load, errors, samples, growth_loop1_to_loop3: growth }
}

// ---------- run ----------
const t0 = Date.now(), cores = os.cpus().length
mkdirSync(work, { recursive: true })
const out = { when: new Date().toISOString(), cores, load_start: loadavg() }
await build({ root, logLevel: 'error', build: { outDir, emptyOutDir: true, copyPublicDir: false } }) // the tiles are served from where they are
const servers = [], browsers = []
try {
  const fast = await server(), slow = await server(50, 20); servers.push(fast, slow)
  const vsync = await chrome(false), free = await chrome(true); browsers.push(vsync, free)
  if (parts.includes('load')) out.first_view = await firstView(vsync, fast, 3)
  // the memory loops measure no time: they share the machine with the slow link, which mostly waits
  const [slowLoad, mem] = await Promise.all([parts.includes('load') && firstView(vsync, slow, 2), parts.includes('memory') && memory(vsync, fast)])
  if (slowLoad) out.first_view_50mbit = slowLoad
  if (mem) out.memory = mem
  if (parts.includes('flight')) out.flight = await flight(free, fast)
  if (parts.includes('layers')) out.layers = await layerCost(free, fast)
} finally {
  for (const b of browsers) await b.close()
  for (const s of servers) s.close()
}
out.load_end = loadavg(); out.took_s = Math.round((Date.now() - t0) / 1000)

// flat list of the numbers worth comparing; [value, is it noisy, load when measured]
const S = {}
const put = (k, v, noisy, load) => { S[k] = [v, noisy, load] }
for (const [k, r] of [['first', out.first_view], ['50Mbit', out.first_view_50mbit]]) if (r) {
  const load = Math.max(...r.runs.map(x => x.load))
  put(`${k} MB downloaded`, +(r.bytes / 1e6).toFixed(2), false, load); put(`${k} requests`, r.requests, false, load)
  for (const m of ['first_picture_ms', 'usable_ms', 'settled_ms']) for (const s of ['best', 'median']) put(`${k} ${m} ${s}`, r[m][s], true, load)
}
if (out.flight) for (const k of ['p50', 'p95', 'p99', 'worst', 'over_16_7', 'over_33', 'frames', 'groundAt_ms']) put(`flight ${k}`, out.flight[k], true, out.flight.load)
if (out.flight) for (const [k, v] of Object.entries(out.flight.totals)) put(`flight ${k}`, v, true, out.flight.load)
for (const [view, v] of Object.entries(out.layers ?? {})) {
  put(`${view} frame ms best`, v.all.ms_best, true, v.load); put(`${view} frame ms median`, v.all.ms_median, true, v.load)
  put(`${view} draw calls`, v.all.calls, false, v.load); put(`${view} Mtris`, +(v.all.tris / 1e6).toFixed(2), false, v.load)
  for (const [n, l] of Object.entries(v.layers)) {
    put(`${view} -${n} ms saved`, l.ms_saved_median, true, v.load); put(`${view} -${n} calls`, l.calls, false, v.load); put(`${view} -${n} Mtris`, +(l.tris / 1e6).toFixed(2), false, v.load)
  }
}
if (out.memory) for (const [k, v] of Object.entries(out.memory.growth_loop1_to_loop3)) put(`growth loop1-3 ${k}`, v, k === 'heap_mb', out.memory.load)
out.summary = S

const old = opt('compare') && JSON.parse(readFileSync(opt('compare'), 'utf8')).summary
const lines = [`load average ${out.load_start} -> ${out.load_end} on ${cores} cores; took ${out.took_s} s. ~ = timing, noisy` + (Math.max(out.load_start, out.load_end) > cores * .7 ? '; MACHINE BUSY: do not trust any ~ number' : ''),
  `${'measure'.padEnd(34)}${'value'.padStart(9)}${old ? 'old'.padStart(10) + 'change'.padStart(9) : ''}  load`]
for (const [k, [v, noisy, load]] of Object.entries(S)) {
  const was = old?.[k]?.[0]
  const change = !old ? '' : was === undefined ? '       new' : `${String(was).padStart(10)}${(was === v ? '=' : was ? `${v > was ? '+' : ''}${(100 * (v - was) / Math.abs(was)).toFixed(0)}%` : `+${v}`).padStart(9)}`
  lines.push(`${((noisy ? '~ ' : '  ') + k).padEnd(34)}${String(v).padStart(9)}${change}  ${load}`)
}
if (out.flight) lines.push('', 'ten worst flight frames:', ...out.flight.ten_worst.map(f => `  ${String(f.ms).padStart(7)} ms (${f.in_frame_ms} in frame) at ${f.at_s} s: ${f.events.join(', ') || 'nothing recorded'}`))
const errors = [...new Set([out.first_view, out.first_view_50mbit].flatMap(r => r?.runs.flatMap(x => [...x.errors, ...x.failed]) ?? []).concat(out.flight?.errors ?? [], out.memory?.errors ?? [], Object.values(out.layers ?? {}).flatMap(v => v.errors)))]
if (errors.length) lines.push('', 'errors:', ...errors.slice(0, 8))
const name = work + opt('out', `bench-${stamp}`)
writeFileSync(name + '.json', JSON.stringify(out, null, 1)); writeFileSync(name + '.txt', lines.join('\n') + '\n')
console.log(lines.join('\n') + `\n${name}.json`)
