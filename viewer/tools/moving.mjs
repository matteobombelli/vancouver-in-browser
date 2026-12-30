// Pictures taken in the middle of a flight or a turn, for judging motion blur: the page's clock is driven by hand, so every run gives the same frame, at any frame rate.
// usage: node viewer/tools/moving.mjs OUT_DIR NAME=E,N,height,heading,pitch@metres a second,degrees a second[,degrees off the way it looks][@hour[@weather]] ... [--url http://localhost:5200/] [--size 1280x720] [--rate 60] [--query blur=off]
import { launch } from './browser.mjs'; import { turn } from './turn.mjs'; import { mkdirSync, writeFileSync } from 'node:fs'
const a = process.argv.slice(2), opt = (k, d) => { const i = a.indexOf('--' + k); return i < 0 ? d : a.splice(i, 2)[1] }, url = opt('url', process.env.VAN_URL ?? 'http://localhost:5199/'), [width, height] = opt('size', '1280x720').split('x').map(Number), rate = +opt('rate', 60), query = opt('query', ''), [dir, ...views] = a; mkdirSync(dir, { recursive: true })
const b = (await turn(), await launch()), p = await b.newPage({ viewport: { width, height } }); p.on('console', m => m.type() === 'error' && console.log(m.text().slice(0, 300))); p.on('pageerror', e => console.log(String(e))); await p.routeWebSocket(/./, () => {})
await p.goto(`${url}?shade=on&${query}&at=${views[0].split('=')[1].split('@')[0]}`, { waitUntil: 'commit' }); await p.waitForFunction('window.van?.idle()', null, { timeout: 120000 })
for (const v of views) {
  const [name, what] = v.split('='), [at, go = '0,0', hour = '15', kind = 'fair'] = what.split('@'), pose = at.split(',').map(Number)
  await p.evaluate(([[e, n, h, d, t], hour, kind]) => { const v = van, c = v.ctx.camera, x = e - 491000, z = 5456000 - n; v.weather.set(kind, true); v.day.hour = +hour; c.position.set(x, h < 10 ? (v.ctx.groundAt(x, z) ?? 0) + h : h, z); c.rotation.set(t * Math.PI / 180, -d * Math.PI / 180, 0, 'YXZ') }, [pose, hour, kind])
  await p.waitForTimeout(2500); for (let i = 0; i < 60 && !(await p.evaluate('van.idle()')); i++) await p.waitForTimeout(200)
  const png = await p.evaluate(([pose, go, rate]) => { const v = van, c = v.ctx.camera, R = v.ctx.renderer, [speed, spin, off = 0] = go.split(',').map(Number), x = c.position.x, z = c.position.z, hd = (pose[3] + off) * Math.PI / 180, t0 = Math.max(performance.now(), window.clock ?? 0) + 1000, n = Math.round(rate * .5); R.setAnimationLoop(null)
    for (let i = 0; i <= n; i++) { const s = i / rate - .5; c.position.set(x + Math.sin(hd) * speed * s, c.position.y, z - Math.cos(hd) * speed * s); c.rotation.set(c.rotation.x, -(pose[3] + spin * s) * Math.PI / 180, 0, 'YXZ'); v.frame(t0 + i * 1000 / rate) }
    const u = R.domElement.toDataURL('image/png'); window.clock = t0 + n * 1000 / rate; const ahead = window.clock - performance.now(); R.setAnimationLoop(() => v.turn(window.clock = performance.now() + ahead)); return u // the page's clock never goes back
    }, [pose, go, rate])
  writeFileSync(`${dir}/${name}.png`, Buffer.from(png.split(',')[1], 'base64')); console.log(name)
}
await b.close()
