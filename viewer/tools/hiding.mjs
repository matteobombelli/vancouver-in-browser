// Does hiding what stands behind other things (src/core/hidden.ts) ever leave out something that shows? Run it after every change to the engine or to a layer that asks hidden(). About a minute on a quiet Mac.
// usage: node viewer/tools/hiding.mjs [--root FOLDER] [--only a,b] [--out DIR]     exit code 1 if a picture differs or WebGL complained
// At each pose the picture with hiding is held against the same one without, and what moves by itself (waves) is left out. Before the first one: the picture is drawn once into another target, the shader of the test boxes is built
// anew, at every other pose the lamps have been on and off again, and then the camera stands still for 90 frames.
import { launch } from './browser.mjs'; import { PNG } from 'pngjs'; import { mkdirSync, readdirSync, writeFileSync } from 'node:fs'
import { turn } from './turn.mjs'
import { serve, VIEWS } from './serve.mjs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a[i + 1] }, out = opt('out', 'data/work/hiding'), only = opt('only')?.split(','), MOST = .02 // per cent of the pixels
const POSES = { // height below 10 = above the ground there; the sixth number is the hour
  eye_downtown: [491120, 5459050, 1.7, 135, 3], eye_gastown: [492130, 5459230, 1.7, 100, 3], eye_kits: [489300, 5457290, 1.7, 100, 2], eye_main: [492385, 5456300, 1.7, 180, 3], eye_village: [492250, 5457450, 1.7, 300, 3], eye_park: [489800, 5460500, 1.7, 40, 3], eye_night: [491000, 5458900, 1.7, 45, 5, 21],
  street: VIEWS.street, towers: VIEWS.towers, creek: VIEWS.creek, place: VIEWS.place, commercial: VIEWS.commercial, houses: VIEWS.houses, spit: VIEWS.spit }
const still = readdirSync(new URL('../src/layers/', import.meta.url)).map(n => n.slice(0, -3)).filter(n => !['hud', 'perf', 'people', 'traffic', 'rides', 'birds'].includes(n)) // whoever walks on between two pictures would count as a fault
const s = await serve(opt('root', 'viewer')), b = (await turn(), await launch()), errs = new Set(); let bad = 0; mkdirSync(out, { recursive: true })
try {
  const p = await b.newPage({ viewport: { width: 1280, height: 720 } }); await p.routeWebSocket(/./, () => {}); p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs.add(m.text().slice(0, 300))); p.on('pageerror', e => errs.add(String(e)))
  const want = Object.entries(POSES).filter(([k]) => !only || only.some(o => k.includes(o))); await p.goto(`${s.url}?shade=on&only=${still}&at=${want[0][1].slice(0, 5)}`); await p.waitForFunction('window.van', null, { timeout: 60000 }); await p.addStyleTag({ content: '#ui { display: none }' })
  await p.evaluate(async () => { window.hid = await import('/src/core/hidden.ts'); const f = () => van.ctx.renderer.info.render.frame
    window.still = async n => { const from = f(); while (f() - from < n) await new Promise(r => setTimeout(r, 30)) } // n pictures later
    window.settle = async () => { for (let i = 0, ok = 0; i < 200 && ok < 6; i++) { ok = van.idle() ? ok + 1 : 0; await new Promise(r => setTimeout(r, 100)) } } })
  const shot = async () => { await p.evaluate(() => { const r = van.ctx.renderer; r.setAnimationLoop(null); van.day.u.uDayTime.value = 100; const T = performance.now(); for (let i = 0; i < 3; i++) van.frame(T) }); const i = await p.evaluate('van.info()'), png = PNG.sync.read(await p.screenshot()); await p.evaluate(() => { van.ctx.renderer.setAnimationLoop(van.frame) }); return { ...i, png } }
  console.log('pose'.padEnd(14) + ['calls', 'without', 'Mtris', 'without', 'differs'].map(t => t.padStart(9)).join(''))
  for (const [i, [name, pose]] of want.entries()) {
    await p.evaluate(async ([e, n, h, hd, pt, hour = 15.2]) => { const c = van.ctx.camera, x = e - 491000, z = 5456000 - n; van.day.hour = hour; c.position.set(x, h < 10 ? 60 : h, z); c.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ'); await still(5)
      for (let i = 0, was = NaN; h < 10 && i < 200; i++) { const g = van.ctx.groundAt(x, z); if (g !== null) { c.position.y = g + h; if (g === was && i > 20) break; was = g } await new Promise(r => setTimeout(r, 50)) } await settle() }, pose)
    await p.evaluate(async ([n, hour]) => {
      const { renderer, scene, camera } = van.ctx, cube = scene.getObjectByName('hidden')
      if (n % 2) { van.day.hour = hour > 19 ? 15.2 : 21; await still(10); van.day.hour = hour; await still(10); await settle() }
      const cubeTarget = window.other ??= new (await import('/src/core/day.ts')).cityCube.constructor(64), was = renderer.getRenderTarget(); renderer.setRenderTarget(cubeTarget, 0); renderer.render(scene, camera); renderer.setRenderTarget(was)
      if (cube) { cube.material.defines = { AGAIN: n }; cube.material.needsUpdate = true }
      await still(90)
    }, [i, pose[5] ?? 15.2])
    const A = await shot(); await p.evaluate(async () => { hid.forget(false); await still(5); await settle(); await still(25) }); const B = await shot(); await p.evaluate(async () => { hid.forget(true); await still(40); await settle() }); const C = await shot() // waves and the like differ between A and C too: those pixels say nothing
    if (A.tris < 1e4) throw Error(`${name}: no city in the picture, are the tiles there?`)
    const moves = new Uint16Array(80 * 45); for (let k = 0; k < A.png.data.length; k += 4) if ([0, 1, 2].some(c => Math.abs(A.png.data[k + c] - C.png.data[k + c]) > 8)) moves[(k / 5120 / 16 | 0) * 80 + (k / 4 % 1280 / 16 | 0)]++ // squares of 16 pixels in which anything moves
    let n = 0; const d = new PNG({ width: 1280, height: 720 }); for (let k = 0; k < d.data.length; k += 4) { let most = 0; const q = k / 4, moving = moves[(q / 1280 / 16 | 0) * 80 + (q % 1280 / 16 | 0)] > 1; for (let c = 0; c < 3; c++) { const x = moving ? 0 : Math.abs(A.png.data[k + c] - B.png.data[k + c]); most = Math.max(most, x); d.data[k + c] = Math.min(255, x * 4) } d.data[k + 3] = 255; if (most > 24) n++ }
    const share = n / 12.80 / 720, wrong = share > MOST; if (wrong) { bad++; for (const [k, x] of [['with', A.png], ['without', B.png], ['difference', d]]) writeFileSync(`${out}/${name}_${k}.png`, PNG.sync.write(x, { deflateLevel: 1 })) }
    console.log(name.padEnd(14) + [A.calls, B.calls, (A.tris / 1e6).toFixed(2), (B.tris / 1e6).toFixed(2), share.toFixed(3) + '%'].map(t => String(t).padStart(9)).join('') + (wrong ? `   WRONG, see ${out}/${name}_*.png` : ''))
  }
  const gl = [...errs].filter(e => /^(\[\.)?WebGL/.test(e)).length; console.log(`errors ${JSON.stringify([...errs].sort((a, b) => +/WebGL/.test(b.slice(0, 9)) - +/WebGL/.test(a.slice(0, 9))).slice(0, 5))}`); console.log(bad || gl ? `NOT GOOD: ${bad} pictures differ, ${gl} WebGL warnings` : 'good'); bad += gl
} finally { await b.close(); await s.close() }
process.exit(bad ? 1 : 0)
