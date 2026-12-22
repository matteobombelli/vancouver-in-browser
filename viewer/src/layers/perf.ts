import { Mesh, type Material, type Texture, type WebGLRenderer } from 'three'
import type { Ctx, Layer, LayerFactory } from '../core/types'
/** Speed panel: ?perf or the P key. Off, it is one keydown listener: no update, no hooks, no DOM. */
const make: LayerFactory = ctx => {
  let stop: (() => void) | null = null
  const layer: Layer = { name: 'perf' }
  const toggle = () => {
    if (stop) { stop(); stop = null; layer.update = undefined } else ({ update: layer.update, stop } = start(ctx))
  }
  addEventListener('keydown', e => { if (e.code === 'KeyP' && !e.repeat && !e.metaKey && !e.ctrlKey && !e.altKey) toggle() })
  if (new URLSearchParams(location.search).has('perf')) toggle()
  return layer
}
export default make

function start(ctx: Ctx) {
  const r: WebGLRenderer = ctx.renderer, gl = r.getContext() as WebGL2RenderingContext
  const timer = gl.getExtension('EXT_disjoint_timer_query_webgl2'), queries: WebGLQuery[] = []
  const el = document.createElement('pre')
  el.style.cssText = 'position:absolute;left:8px;top:8px;margin:0;padding:8px 10px;border-radius:8px;background:rgba(12,18,24,.75);font:11px/1.45 ui-monospace,monospace;color:#fff'
  ctx.ui.append(el)

  // processor time: from the start of the animation frame (the timeline's time) to the end of render()
  let cpu = 0, gpu = NaN, calls = 0, tris = 0, last = 0, shown = 0
  const times: [number, number][] = [] // [when, frame ms] of the last 2 s
  const render = r.render
  r.render = (scene, camera) => {
    if (scene !== ctx.scene) return render.call(r, scene, camera)
    const q = timer && queries.length < 8 ? gl.createQuery() : null
    if (q) gl.beginQuery(timer!.TIME_ELAPSED_EXT, q)
    render.call(r, scene, camera)
    if (q) { gl.endQuery(timer!.TIME_ELAPSED_EXT); queries.push(q) }
    cpu += (performance.now() - Number(document.timeline.currentTime) - cpu) * .1
    calls = r.info.render.calls; tris = r.info.render.triangles
  }

  const memory = () => {
    const seen = new Set<object>()
    let geo = 0, tex = 0
    const texture = (t: any) => {
      if (!t?.isTexture || seen.has(t.source)) return
      seen.add(t.source)
      const i = t.image
      if (t.isCompressedTexture) for (const m of t.mipmaps) tex += m.data.byteLength
      else if (i?.data) tex += i.data.byteLength
      else if (i?.width) tex += i.width * i.height * 4 * (t.generateMipmaps ? 4 / 3 : 1)
    }
    const buffer = (a: any) => { const x = a?.data?.array ?? a?.array; if (x && !seen.has(x)) { seen.add(x); geo += x.byteLength } }
    texture(ctx.scene.environment)
    ctx.scene.traverse((o: any) => {
      if (o.shadow?.map) tex += o.shadow.mapSize.x * o.shadow.mapSize.y * 4
      if (!(o instanceof Mesh)) return
      const g = o.geometry
      for (const a of Object.values(g.attributes)) buffer(a)
      buffer(g.index); buffer((o as any).instanceMatrix); buffer((o as any).instanceColor)
      for (const m of [o.material].flat() as Material[]) {
        for (const v of Object.values(m)) texture(v)
        // textures added in onBeforeCompile live in the compiled uniforms
        for (const u of Object.values((r.properties.get(m) as any).uniforms ?? {})) texture((u as { value: Texture }).value)
      }
    })
    return { geo: geo / 1e6, tex: tex / 1e6 }
  }

  const loading = () => {
    let n = 0
    for (const o of ctx.scene.children as any[]) { const s = o.tilesRenderer?.stats; if (s) n += s.queued + s.downloading + s.parsing }
    const busy = ((window as any).van?.layers as Layer[] | undefined)?.filter(l => l.busy?.()).map(l => l.name) ?? []
    return `${n}${busy.length ? ` (${busy.join(' ')})` : ''}`
  }

  const update = () => {
    while (queries.length && gl.getQueryParameter(queries[0], gl.QUERY_RESULT_AVAILABLE)) {
      const q = queries.shift()!
      if (!gl.getParameter(timer!.GPU_DISJOINT_EXT)) gpu = gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6
      gl.deleteQuery(q)
    }
    const now = performance.now()
    if (last) times.push([now, now - last])
    last = now
    while (times.length && now - times[0][0] > 2000) times.shift()
    if (now - shown < 500 || !times.length) return
    shown = now
    const mean = times.reduce((s, t) => s + t[1], 0) / times.length, m = memory()
    el.textContent = [
      `fps        ${(1000 / mean).toFixed(0)}`,
      `worst 2 s  ${Math.max(...times.map(t => t[1])).toFixed(1)} ms`,
      `processor  ${cpu.toFixed(1)} ms`,
      `graphics   ${!timer ? 'no timer query' : isNaN(gpu) ? '...' : gpu.toFixed(1) + ' ms'}`,
      `draw calls ${calls}`,
      `triangles  ${(tris / 1e6).toFixed(2)} M`,
      `textures   ${r.info.memory.textures}, ~${m.tex.toFixed(0)} MB`,
      `geometry   ${r.info.memory.geometries}, ~${m.geo.toFixed(0)} MB`,
      `loading    ${loading()}`,
    ].join('\n')
  }
  return {
    update,
    stop() { r.render = render; for (const q of queries) gl.deleteQuery(q); el.remove() },
  }
}
