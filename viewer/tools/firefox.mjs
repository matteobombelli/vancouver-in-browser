// Drives the installed Firefox without a window and with a profile of its own (never the one you use), over WebDriver BiDi. Nothing to install.
// usage: import { firefox } from './firefox.mjs'; const b = await firefox({ profile, width, height, before: 'script run before the page', prefs: {} }); await b.goto(url); await b.eval(f, ...args); await b.shot(file); await b.close()
// Why it is here: Firefox on Windows keeps no shaders between visits and has no KHR_parallel_shader_compile, no WEBGL_multi_draw and no timers for the graphics card. What is fast in Edge may stand still for a minute there.
import { spawn } from 'node:child_process'; import { existsSync, mkdirSync, writeFileSync } from 'node:fs'
const EXE = process.env.FIREFOX ?? ['C:/Program Files/Mozilla Firefox/firefox.exe', '/Applications/Firefox.app/Contents/MacOS/firefox', '/usr/bin/firefox'].find(f => existsSync(f)), rest = ms => new Promise(r => setTimeout(r, ms))
export async function firefox({ profile, width = 2560, height = 1440, prefs = {}, port = 9333, before = '', window = false }) {
  if (!EXE) throw new Error('Firefox is not installed (or set FIREFOX=its program)')
  mkdirSync(profile, { recursive: true })
  const P = { 'browser.shell.checkDefaultBrowser': false, 'browser.startup.homepage_override.mstone': 'ignore', 'datareporting.policy.dataSubmissionEnabled': false, 'browser.aboutwelcome.enabled': false, 'app.update.enabled': false, 'app.update.auto': false, 'layout.css.devPixelsPerPx': '1.0', 'browser.sessionstore.resume_from_crash': false, 'dom.disable_beforeunload': true, 'privacy.reduceTimerPrecision': false, ...(window ? { 'widget.windows.window_occlusion_tracking.enabled': false, 'ui.textScaleFactor': 100 } : {}), ...prefs }
  writeFileSync(profile + '/user.js', Object.entries(P).map(([k, v]) => `user_pref(${JSON.stringify(k)}, ${JSON.stringify(v)});`).join('\n'))
  // window: true = a real window at the screen's own pace, put beyond the edge of the screen if Firefox lets it. Without a window every picture is copied back from the graphics card, which costs some ms a frame
  if (window) writeFileSync(profile + '/xulstore.json', JSON.stringify({ 'chrome://browser/content/browser.xhtml': { 'main-window': { screenX: '-9000', screenY: '0', width: String(width), height: String(height + 90), sizemode: 'normal' } } }))
  // the size comes from these variables: browsingContext.setViewport hangs in a Firefox without a window (162). 90 px are its bars
  const p = spawn(EXE, ['-no-remote', '-new-instance', '-wait-for-browser', '-profile', profile, `--remote-debugging-port=${port}`, ...(window ? [] : ['--headless']), 'about:blank'], { stdio: 'ignore', env: { ...process.env, MOZ_HEADLESS_WIDTH: String(width), MOZ_HEADLESS_HEIGHT: String(height + 90) } })
  const gone = new Promise(r => p.on('exit', r)); let ws
  for (let t = 0; ; t++) { ws = new WebSocket(`ws://127.0.0.1:${port}/session`); if (await new Promise(r => { ws.onopen = () => r(1); ws.onerror = () => r(0) })) break; if (t > 60) throw new Error('Firefox does not answer'); await rest(300) }
  let id = 0; const wait = new Map(), logs = []
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && wait.has(d.id)) { const [ok, no] = wait.get(d.id); wait.delete(d.id); d.type === 'error' ? no(new Error(d.error + ': ' + d.message)) : ok(d.result) } else if (d.method === 'log.entryAdded') logs.push([d.params.level, d.params.text]) }
  const send = (method, params = {}, most = 180000) => new Promise((ok, no) => { setTimeout(() => no(new Error('no answer: ' + method)), most).unref(); wait.set(++id, [ok, no]); ws.send(JSON.stringify({ id, method, params })) })
  await send('session.new', { capabilities: {} }); await send('session.subscribe', { events: ['log.entryAdded'] }); if (before) await send('script.addPreloadScript', { functionDeclaration: `() => { ${before} }` })
  const { contexts: [{ context }] } = await send('browsingContext.getTree')
  if (window) try { const { clientWindows: [w] } = await send('browser.getClientWindows', {}, 5000); await send('browser.setClientWindowState', { clientWindow: w.clientWindow, state: 'normal', x: -9000, y: 0, width, height: height + 90 }, 5000) } catch (e) { console.log('the window stays on the screen: ' + e.message) }
  return {
    logs, send, goto: url => send('browsingContext.navigate', { context, url, wait: 'none' }),
    async eval(f, ...args) { const r = await send('script.callFunction', { functionDeclaration: `async (...a) => JSON.stringify(await (${f})(...a.map(x => JSON.parse(x))))`, arguments: args.map(a => ({ type: 'string', value: JSON.stringify(a) })), target: { context }, awaitPromise: true }); if (r.type === 'exception') throw new Error(r.exceptionDetails.text); return r.result.value === undefined ? undefined : JSON.parse(r.result.value) },
    async shot(file) { const r = await send('browsingContext.captureScreenshot', { context }); writeFileSync(file, Buffer.from(r.data, 'base64')) },
    async close() { await Promise.race([send('browser.close').catch(() => {}), rest(3000)]); ws.close(); if (await Promise.race([gone.then(() => 0), rest(6000).then(() => 1)])) p.kill() },
  }
}
