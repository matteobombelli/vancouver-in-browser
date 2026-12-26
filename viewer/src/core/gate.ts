import type { Object3D, Scene, WebGLRenderer } from 'three'
import { mark, slowFences } from './mark'
const SLOW = 500, REST = 4000 // ms
const pause = (ms: number) => new Promise(r => setTimeout(r, ms))
/** Nothing in the scene, nor its shadow, ever waits for a shader. three.js asks a program for its uniforms at the first draw, and that stands still until the driver has built it: on Windows (Direct3D) up to 15 s each,
 *  one after the other, over a minute for the first visit. Here such a draw is left out until its program is ready, so the drivers get all of them at once and build them side by side while the page goes on.
 *  Ready is not quite ready: Direct3D has then done its part, but the graphics driver still translates the result, and a draw before it is through stops everything (measured: 955 ms for the ground at once, 21 ms after a rest of 4 s).
 *  So once there is a picture to be stopped, a program that was slow to build (it came from no cache) rests a while before anyone hears that it is ready.
 *  Other pictures (`renderer.render` of a scene of one's own) are drawn as ever: many are made only once and would stay empty. */
export function gate(renderer: WebGLRenderer, scene: Scene) {
  const LATER = {}, programs = renderer.info.programs!, draw = renderer.renderBufferDirect, gl = renderer.getContext() as WebGL2RenderingContext, all: { isReady(): boolean }[] = [], tells = !slowFences(gl); let on = false
  const state = { /** the first view is there */ up: false, /** draws left out so far */ missed: 0, /** of them shadows, since the last look */ shadows: 0, /** programs built and in use / asked for */ built: 0, asked: 0, /** how many of those asked for are ready */ ready: () => { let n = 0; for (const p of all) if (!(p as { program?: unknown }).program /* thrown away again */ || p.isReady()) n++; return n }, /** there is room for one more */ room: () => open() < most, open: () => open(),
    /** Large work for the graphics process while the cover stands, in turn: each piece begins when there is room for it. */
    turn: (work: () => void) => line = line.then(async () => {
      while (open() >= most) await pause(5)
      work(); if (tells) return
      const end = mark(gl), t = performance.now(); while (!end.passed() && open() >= most && performance.now() - t < 20000) await pause(5) // while there is room, the next may line up behind it
      end.drop()
    }).catch(e => { console.error('graphics work failed', e) }) }
  const open = () => { let n = 0; for (const p of all) if ((p as { program?: unknown }).program && !p.isReady()) n++; return n }
  /** Programs side by side: as many as there are cores for. Firefox builds one after the other, and its line to the graphics process is short: with a few large ones in it the next call of any kind waits, for up to 55 s. */
  const most = tells ? Math.max(8, (navigator.hardwareConcurrency || 8) - 2) : 2; let line = Promise.resolve()
  programs.push = (...list) => {
    for (const p of list as unknown as { getUniforms(): unknown, isReady(): boolean }[]) {
      // Firefox cannot say whether a program is ready, and three.js then takes it for ready: the first question to it stands still until it and all before it are built. But its graphics process works through what it is told
      // in order, so a mark set behind the program comes by when the program is done, and looking for the mark waits for nothing (core/mark.ts)
      const end = tells ? null : mark(gl), passed = () => !end || end.passed()
      const get = p.getUniforms, done = p.isReady, asked = performance.now(); let looked = -99, rested = 0; state.asked++; all.push(p)
      p.isReady = () => { if (rested && performance.now() >= rested) return true; if (!passed() || !done.call(p)) return false; const now = performance.now(); rested ||= state.up && now - asked > SLOW ? now + REST : now; return now >= rested }
      p.getUniforms = () => {
        const now = performance.now(); if (on && (now - looked < 30 || (looked = now, !p.isReady()))) throw LATER
        p.getUniforms = get; state.built++; return p.getUniforms()
      }
    }
    return Array.prototype.push.apply(programs, list)
  }
  const muted = new Set<Object3D>()
  /** three.js calls onAfterRender also after a draw that was left out, and some of ours go on with the program they think is in use (core/hidden.ts) */
  const mute = (o: Object3D) => {
    if (muted.has(o)) return
    const own = Object.hasOwn(o, 'onAfterRender') ? o.onAfterRender : null; muted.add(o)
    o.onAfterRender = () => { muted.delete(o); if (own) o.onAfterRender = own; else delete (o as Partial<Object3D>).onAfterRender }
  }
  renderer.renderBufferDirect = (camera, from, ...rest) => {
    on = (from as Scene | null) === null || from === scene // three.js draws shadows without a scene
    const share = on && from && renderer.getRenderTarget()?.samples ? rest[2].userData.fade as number | undefined : 0 // core/fade.ts
    if (share) { gl.enable(gl.SAMPLE_COVERAGE); gl.sampleCoverage(Math.abs(share), share < 0) }
    try { draw(camera, from, ...rest) } catch (e) { if (e !== LATER) throw e; state.missed++; if (from) mute(rest[2]); else state.shadows++ } finally { on = false; if (share) gl.disable(gl.SAMPLE_COVERAGE) }
  }
  return state
}
