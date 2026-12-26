// The test browser, without a window, on the machine's real graphics chip. Mac: Chrome with Metal. Windows: Chrome if it is installed, else Edge, with Direct3D 11. Linux: Chrome or Chromium with OpenGL (not tried yet).
// usage: import { launch } from './browser.mjs'; const b = await launch([more flags])      shot.mjs prints which chip it was (`gpu`): "SwiftShader" or "Basic Render" there means none, and times that say nothing
// ANGLE=vulkan node ... draws with another backend: on Windows Direct3D 11 is what visitors get; Vulkan builds the shaders in a few seconds less
import { chromium } from 'playwright-core'
import { existsSync, mkdirSync, unlinkSync } from 'node:fs'; import { fileURLToPath } from 'node:url'; import os from 'node:os'
import { take } from './turn.mjs'
const { LOCALAPPDATA, PROGRAMFILES, 'PROGRAMFILES(X86)': X86 } = process.env, there = l => l.find(f => existsSync(f)) // the places where playwright-core looks for Chrome on Windows
const [which, angle] = process.platform === 'win32' ? [{ channel: there([LOCALAPPDATA, PROGRAMFILES, X86].filter(Boolean).map(d => d + '/Google/Chrome/Application/chrome.exe')) ? 'chrome' : 'msedge' }, 'd3d11']
  : process.platform === 'linux' ? [(f => f ? { executablePath: f } : { channel: 'chrome' })(there(['/opt/google/chrome/chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium'])), 'gl-egl'] : [{ channel: 'chrome' }, 'metal']
/** On Windows it keeps its profile (data/work/tmp/profiles, one for each that runs at a time) and with it the shaders it has built: Direct3D needs a minute of the whole processor for them. FRESH=1 before a tool: an empty one, like a first visit. */
export async function launch(more = []) {
  const o = { ...which, headless: true, args: [`--use-angle=${process.env.ANGLE ?? angle}`, '--enable-gpu', ...more] }
  return process.platform === 'win32' && !process.env.FRESH ? kept(o) : chromium.launch(o)
}
const DIR = fileURLToPath(new URL('../../data/work/tmp/profiles/', import.meta.url))
/** Enough of a Browser for the tools: newPage and close; newContext still gives an empty browser. */
function kept(o) {
  mkdirSync(DIR, { recursive: true }); let context = null, lock = null, other = null; const free = () => { if (lock) try { unlinkSync(lock) } catch { /* gone */ } lock = null }; process.on('exit', free)
  const open = async page => {
    for (let i = 0; i < 24; i++) {
      const f = `${DIR}${i >> 1}.lock`; if (!take(f)) continue // twice each: the first look clears what a killed run left
      lock = f; try { return await chromium.launchPersistentContext(`${DIR}${i >> 1}`, { ...o, ...page }) } catch (e) { free(); if (i > 20) throw e } // still open in a browser that outlived its script
    }
    throw new Error('no free browser profile')
  }
  return {
    async newPage(page = {}) { if (!context) { context = await open(page); return context.pages()[0] ?? context.newPage() } const p = await context.newPage(); if (page.viewport) await p.setViewportSize(page.viewport); return p },
    async newContext(page) { return (other ??= await chromium.launch(o)).newContext(page) },
    async close() { await context?.close(); await other?.close(); context = other = null; free() },
  }
}
const cores = () => os.cpus().reduce(([idle, all], { times: t }) => [idle + t.idle, all + t.user + t.nice + t.sys + t.idle + t.irq], [0, 0]); let was
/** How many cores are busy: the load average. Windows keeps none (always 0), so there it is counted since the last call; the first call takes .4 s to look. */
export function load() {
  if (process.platform !== 'win32') return os.loadavg()[0]
  if (!was) { was = cores(); Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 400) }
  const now = cores(), all = now[1] - was[1], idle = now[0] - was[0]; was = now; return all ? (1 - idle / all) * os.cpus().length : 0
}
