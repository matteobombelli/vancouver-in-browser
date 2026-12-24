import type { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
/** Was the file simply not there? A tile's pictures can be built later than its shape. (Vite answers a missing file with its index page, other servers with 404.) Then go on without it; anything else is a real error. */
export const absent = (e: unknown) => /Missing KTX|Unexpected token '<'|\b404\b/.test(String(e))
const waiting = new Map<string, Promise<ArrayBuffer>>()
/** A shape that two layers read, the view and the small city in the window panes: fetched once, whatever the server says about caching, and let go when the second has it. */
export const shared = (loader: GLTFLoader, url: string) => {
  let file = waiting.get(url); if (file) waiting.delete(url)
  else waiting.set(url, file = fetch(url).then(r => { if (!r.ok) throw new Error(`${url} ${r.status}`); return r.arrayBuffer() }))
  return file.then(b => loader.parseAsync(b, ''))
}
