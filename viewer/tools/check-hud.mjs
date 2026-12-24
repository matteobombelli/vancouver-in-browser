// node data/work/S13/check.mjs   (dev server on 5199). Time-of-day panel: drag, keys, focus, address, clock, sizes.
import { chromium } from 'playwright-core'
import { turn } from './turn.mjs'
const out = new URL('../../data/work/S13/', import.meta.url).pathname, errs = [], fails = []
const ok = (name, v, info = '') => { console.log(v ? 'ok  ' : 'FAIL', name, info); if (!v) fails.push(name) }
const b = (await turn(), await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=metal', '--enable-gpu'] }))
// loads only what the panel needs; add --pictures for whole-city screenshots (slow); --part keys | wide | small runs a third of it, so that three can run at once
const part = process.argv[process.argv.indexOf('--part') + 1] ?? '', only = process.argv.includes('--part') ? part : ''
const full = process.argv.includes('--pictures'); let page
const open = async (query, opts = { viewport: { width: 1600, height: 900 } }) => {
  await page?.close(); const p = page = await (await b.newContext(opts)).newPage()
  p.on('console', m => (m.type() === 'error' || /^(\[\.)?WebGL(?!.*GPU stall)/.test(m.text())) && errs.push(m.text())); p.on('pageerror', e => errs.push(String(e)))
  await p.routeWebSocket(/./, () => {})
  await p.goto(`http://localhost:5199/?${query}${full ? '' : '&only=fly,hud,sky,terrain'}`); await p.waitForFunction('window.van', null, { timeout: 30000 })
  let n = 0; for (let i = 0; i < 100 && n < 4; i++) { n = await p.evaluate('van.idle()') ? n + 1 : 0; await p.waitForTimeout(250) }
  await p.waitForSelector('.hud .time')
  return p
}
const AT = 'at=491193,5459081,45,135,8'
const state = p => p.evaluate(`({hour:van.day.hour,speed:van.day.speed,clock:document.querySelector('.hud .clock').textContent,value:+document.querySelector('.hud .time input').value,spoken:document.querySelector('.hud .time input').getAttribute('aria-valuetext'),search:location.search,cam:van.ctx.camera.position.toArray().map(v=>+v.toFixed(2)).join(),focus:document.activeElement.tagName+'.'+document.activeElement.className})`)

let p, s, h
if (!only || only === 'keys') {
p = await open(`${AT}&hour=21&x=1`); s = await state(p)
ok('?hour sets start', s.hour === 21 && s.clock === '9:00 pm' && s.spoken === '9:00 pm' && s.value === 1260, s.clock)
ok('no autoplay, address untouched', s.speed === 0 && s.search.includes('hour=21&x=1'))
// idle: no DOM writes
const muts = await p.evaluate(`new Promise(r=>{let n=0;const o=new MutationObserver(m=>n+=m.length);o.observe(document.querySelector('.hud .time'),{subtree:true,childList:true,attributes:true,characterData:true});setTimeout(()=>{o.disconnect();r(n)},1500)})`)
ok('idle panel leaves the DOM alone', muts === 0, muts)
const box = await p.locator('.hud .time input').boundingBox(), y = box.y + box.height / 2
await p.keyboard.press('t'); await p.waitForTimeout(300)
await p.mouse.move(box.x + box.width * .875, y); await p.mouse.down()
ok('pressing the slider pauses', (await state(p)).speed === 0)
await p.evaluate(`window.trace=[];(function f(){trace.push([performance.now(),van.day.hour]);if(trace.length<60)requestAnimationFrame(f)})()`)
await p.mouse.move(box.x + box.width * .4, y); await p.waitForTimeout(700)
const tr = await p.evaluate('trace'), end = tr.at(-1)[1], i0 = tr.findIndex(t => Math.abs(t[1] - tr[0][1]) > .01), i1 = tr.findIndex(t => Math.abs(t[1] - end) < .05 * Math.abs(tr[0][1] - end))
ok('glides, about 0.2 s', i1 - i0 > 3 && tr[i1][0] - tr[i0][0] < 350, `${i1 - i0} frames, ${Math.round(tr[i1][0] - tr[i0][0])} ms to 95%`)
await p.mouse.up(); s = await state(p)
ok('drag lands on the slider', Math.abs(s.hour * 60 - s.value) < 1, `${s.clock} ${s.value}`)
ok('focus back on canvas after drag', s.focus.startsWith('CANVAS'), s.focus)
await p.mouse.click(box.x + box.width * .75, y); await p.waitForTimeout(1300); s = await state(p)
ok('click', Math.abs(s.hour - 18) < .6, s.clock)
ok('address follows, others kept', s.search.includes(`hour=${+s.hour.toFixed(3)}`) && s.search.includes('x=1') && s.search.includes('at=491193,5459081'), s.search)

h = s.hour
await p.keyboard.press('.'); await p.waitForTimeout(500); ok('. steps forward 30 min', Math.abs((await state(p)).hour - h - .5) < .001)
await p.keyboard.press(','); await p.keyboard.press(','); await p.waitForTimeout(500); ok(', steps back', Math.abs((await state(p)).hour - h + .5) < .001)
await p.evaluate('van.day.hour=23.75'); await p.keyboard.press('.'); await p.waitForTimeout(500); ok('wraps midnight', Math.abs((await state(p)).hour - .25) < .001)

await p.evaluate(`window.writes=0;const r=history.replaceState.bind(history);history.replaceState=(...a)=>{writes++;r(...a)}`)
await p.keyboard.press('t'); const a = await state(p); await p.waitForTimeout(3000); const c = await state(p)
const rate = (c.hour - a.hour) / 3
ok('T plays, a day in about 3 min', c.speed > 0 && rate > .1 && rate < .15, rate.toFixed(3) + ' h/s')
const writes = await p.evaluate('writes'); ok('address at most once a second', writes >= 2 && writes <= 4, writes)
await p.keyboard.press('t'); await p.waitForTimeout(1200); s = await state(p)
ok('T pauses, final hour in address', s.speed === 0 && s.search.includes(`hour=${+s.hour.toFixed(3)}`))

// keyboard: tab to the controls
await p.evaluate("document.querySelector('.hud .play').focus()"); await p.keyboard.press('Shift+Tab'); await p.keyboard.press('Tab')
const cam = (await state(p)).cam
await p.keyboard.press('Space'); await p.waitForTimeout(200); s = await state(p); ok('Space on button plays once', s.speed > 0)
await p.screenshot({ path: out + 'focus_button.png', clip: { x: 1100, y: 0, width: 500, height: 80 } })
await p.keyboard.press('Enter'); await p.waitForTimeout(200); ok('Enter pauses', (await state(p)).speed === 0)
await p.keyboard.press('t'); await p.waitForTimeout(100); ok('T with button focused toggles once', (await state(p)).speed > 0); await p.keyboard.press('t')
await p.keyboard.press('Tab'); h = (await state(p)).value
for (const k of ['ArrowRight', 'ArrowRight', 'ArrowUp']) await p.keyboard.down(k)
await p.waitForTimeout(400)
for (const k of ['ArrowRight', 'ArrowUp']) await p.keyboard.up(k)
await p.waitForTimeout(400); s = await state(p)
ok('arrows move the slider only', s.focus.startsWith('INPUT') && s.value > h && s.cam === cam, `${h}->${s.value}`)
await p.screenshot({ path: out + 'focus_slider.png', clip: { x: 1100, y: 0, width: 500, height: 80 } })

// reduced motion, hidden state
await p.keyboard.press('h'); await p.waitForTimeout(200)
ok('H hides it', !(await p.locator('.hud .time').isVisible()))
await p.keyboard.press('h')
}

const overlaps = p => p.evaluate(`(()=>{const q=s=>document.querySelector('.hud '+s),t=q('.time').getBoundingClientRect();return ['.where','.go','.help','.credits-link','.list','.credits'].filter(s=>{const e=q(s),r=e.getBoundingClientRect();return !e.hidden&&getComputedStyle(e).visibility!=='hidden'&&r.left<t.right&&r.right>t.left&&r.top<t.bottom&&r.bottom>t.top})})()`)
for (const [w, hh, extra] of [[1600, 900], [1280, 720], [390, 844, { hasTouch: true, isMobile: true, deviceScaleFactor: 2 }], [360, 640, { reducedMotion: 'reduce' }]]) {
  if (only && only !== (w > 1000 ? 'wide' : 'small')) continue
  for (const hour of [15.2, 21]) {
    p = await open(`${AT}&hour=${hour}`, { viewport: { width: w, height: hh }, ...extra })
    await p.keyboard.press('?'); await p.keyboard.press('?'); await p.waitForTimeout(800)
    let o = await overlaps(p); ok(`${w}x${hh} ${hour} no overlap, help open`, !o.length, o)
    if (full) await p.screenshot({ path: out + `${w}_${hour}.png` })
    await p.locator('.hud .go').click(); await p.waitForTimeout(200); o = await overlaps(p); ok(`${w} list`, !o.length, o)
    await p.locator('.hud .credits-link').click(); await p.waitForTimeout(200); o = await overlaps(p); ok(`${w} credits`, !o.length, o)
  }
  const size = await p.evaluate("[...document.querySelectorAll('.hud .time input,.hud .clock')].map(e=>Math.round(e.getBoundingClientRect().width))")
  console.log('slider, clock width', size)
  if (extra?.reducedMotion) { await p.keyboard.press('Escape'); await p.keyboard.press('.'); await p.waitForTimeout(100); s = await state(p); ok('reduced motion: jumps, no autoplay', s.hour === 21.5 && s.speed === 0, s.hour) }
}
console.log('errors', errs, 'fails', fails)
await b.close()
process.exitCode = errs.length || fails.length ? 1 : 0
