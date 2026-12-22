// Screenshot + cost of one view, in its own headless Chrome. Needs the dev server on 5199.
// usage: node viewer/tools/shot.mjs OUT.png [--at E,N,height,heading,pitch] [--only terrain,buildings] [--size 1600x900] [--wait 20] [--dpr 2] [--hour 21] [--shade off] [--root FOLDER: serve this copy of viewer/ instead]
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
import { serve } from './serve.mjs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }, out = a[0], own = opt('root') && await serve(opt('root'))
const [w, h] = opt('size', '1600x900').split('x').map(Number), u = new URL(own?.url ?? 'http://localhost:5199/')
u.searchParams.set('shade', opt('shade', 'on')) // else a busy machine would switch it off
for (const k of ['at', 'only', 'hour']) if (opt(k)) u.searchParams.set(k, opt(k))
const b = (await turn(), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] })) // frame rate stays capped: uncapped, cheap scenes starved the screenshot and every other job on the machine
const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: +opt('dpr', 1) }), errs = []
p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs.push(m.text())); p.on('pageerror', e => errs.push(String(e)))
try {
  await p.routeWebSocket(/./, () => {}) // no live reload when another job saves a file
  await p.goto(u.href.replaceAll('%2C', ',')); await p.waitForFunction('window.van', null, { timeout: 60000 })
  const t0 = Date.now(); let ok = 0
  while (Date.now() - t0 < 1000 * opt('wait', 20) && ok < 4) { ok = await p.evaluate('van.idle()') ? ok + 1 : 0; await p.waitForTimeout(250) }
  // true cost of a frame (0.7 s warm-up first: an idling graphics chip reads 2-3 times too slow): draw 40 frames back to back and force the GPU to finish by reading a pixel
  const cost = await p.evaluate(`(()=>{const r=van.ctx.renderer,g=r.getContext(),x=new Uint8Array(4),n=40;r.setAnimationLoop(null);const f=()=>{van.frame(performance.now());g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,x)};for(const w=performance.now();performance.now()-w<700;)f();const t=performance.now();for(let i=0;i<n;i++)f();const ms=(performance.now()-t)/n;r.setAnimationLoop(van.frame);return ms})()`)
  await p.waitForTimeout(200); await p.screenshot({ path: out })
  const gpu = await p.evaluate(`(()=>{const g=van.ctx.renderer.getContext(),e=g.getExtension('WEBGL_debug_renderer_info');return e&&g.getParameter(e.UNMASKED_RENDERER_WEBGL)})()`)
  console.log(JSON.stringify({ loaded: ok >= 4, seconds: +((Date.now() - t0) / 1000).toFixed(1), frame_ms: +cost.toFixed(2), ...await p.evaluate('van.info()'), gpu, errors: errs.slice(0, 8) }))
} finally { await b.close(); await own?.close() }
if (errs.length) process.exitCode = 1
