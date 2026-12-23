/** A published copy of the city holds its shapes and lists gzipped (viewer/tools/publish.mjs), under their own names and with no word from the server: any plain file host will do.
 *  Every request for them passes here, and what begins as gzip does (1f 8b) is unpacked, large files in a worker. No layer needs to know. Only in a production build: elsewhere files are plain. */
const OURS = /\/(tiles|basis)\/[^?]*\.(glb|bin|json|js|wasm)$/, LARGE = 1 << 17
const unpack = async (b: ArrayBuffer) => new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
const wait = new Map<number, [(b: ArrayBuffer) => void, (e: Error) => void]>(); let worker: Worker | undefined, last = 0
const away = (b: ArrayBuffer) => new Promise<ArrayBuffer>((ok, no) => {
  if (!worker) { // from a string: a script of its own would stand in the queue behind the tiles
    worker = new Worker(URL.createObjectURL(new Blob([`const unpack = ${unpack}; onmessage = ({ data: [n, b] }) => unpack(b).then(o => postMessage([n, o], [o]), e => postMessage([n, null, String(e)]))`], { type: 'text/javascript' })))
    worker.onmessage = ({ data: [n, out, e] }) => { const w = wait.get(n)!; wait.delete(n); if (out) w[0](out); else w[1](new Error(e)) }
  }
  wait.set(++last, [ok, no]); worker.postMessage([last, b], [b])
})
if (import.meta.env.PROD) {
  const plain = window.fetch.bind(window)
  window.fetch = async (what, how) => {
    const r = await plain(what, how); if (!r.ok || !OURS.test(new URL(r.url).pathname)) return r
    let b = await r.arrayBuffer(); const v = new DataView(b), headers = { 'Content-Type': r.headers.get('Content-Type') ?? '' }
    if (b.byteLength > 18 && v.getUint16(0) === 0x1f8b) b = await (v.getUint32(b.byteLength - 4, true) /* its size unpacked */ > LARGE ? away(b) : unpack(b))
    return new Response(b, { status: r.status, headers })
  }
}
