/** Has the graphics process worked through all it was told up to here? Asking makes nobody wait.
 *  gl.fenceSync is made for that, but Firefox (162) reports a fence only 1.15 s after it was passed, however little there was to do. Its graphics process takes the work of all contexts in one line, though: so a worker with a tiny
 *  context of its own asks a question there and waits for the answer in the page's stead. When that is back, everything sent before it is done: right to the millisecond, also behind a shader that takes two seconds, and the page goes on.
 *  Should the worker not work somewhere, the fence still comes. */
export interface Mark { passed(): boolean; /** nobody asks any more */ drop(): void }
const waiting = new Map<number, () => void>(); let line: Worker | null | undefined, last = 0
const ask = `const gl = new OffscreenCanvas(1, 1).getContext('webgl2'); if (gl) onmessage = e => { gl.getError(); postMessage(e.data) }`
function start() {
  try { const at = URL.createObjectURL(new Blob([ask])); line = new Worker(at); line.onmessage = e => { waiting.get(e.data)?.(); waiting.delete(e.data) }; line.onerror = () => { line = null; waiting.clear() } } catch { line = null }
}
/** Browsers that cannot tell whether a shader is ready are those with the late fences. */
export const slowFences = (gl: WebGL2RenderingContext) => !gl.getExtension('KHR_parallel_shader_compile')
export function mark(gl: WebGL2RenderingContext): Mark {
  let sync = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0), rung = false; const n = ++last, drop = () => { if (sync) gl.deleteSync(sync); sync = null; waiting.delete(n) }
  if (slowFences(gl)) { gl.flush(); if (line === undefined) start(); if (line) { waiting.set(n, () => { rung = true }); line.postMessage(n) } }
  return { passed: () => { if (sync && (rung || gl.getSyncParameter(sync, gl.SYNC_STATUS) === gl.SIGNALED)) drop(); return !sync }, drop }
}
/** A page that sends pictures faster than the graphics card draws them fills the line between the two, and then any small call stands still until there is room: 40 to 130 ms, now and then, in Edge. So it stays at most `most` pictures ahead.
 *  full(): leave this turn out; sent(): a picture has just been sent. Firefox's own fences are too late for this, and it did not stumble. */
export function ahead(gl: WebGL2RenderingContext, most = 3) {
  const sent: WebGLSync[] = [], works = !slowFences(gl); let since = 0
  return {
    full() { while (sent.length && gl.getSyncParameter(sent[0], gl.SYNC_STATUS) === gl.SIGNALED) gl.deleteSync(sent.shift()!); return sent.length >= most && performance.now() - since < 250 },
    sent() { if (!works) return; if (sent.length > 9) gl.deleteSync(sent.shift()!); const s = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0); if (s) sent.push(s); since = performance.now() }
  }
}
