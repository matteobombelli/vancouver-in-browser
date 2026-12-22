import { MeshoptEncoder } from 'meshoptimizer'
await MeshoptEncoder.ready
/** Large meshes of a 500 m leaf: triangles sorted into 8 x 8 patches along a Hilbert curve (neighbours in the list are neighbours on the ground), so the viewer can draw one run of them,
 *  from the first patch in view to the last (viewer/src/core/patches.ts). Call it after reorder() and before quantize(). Primitive extras.patches = [[first index, x0, y0, z0, x1, y1, z1 in whole world metres], ...] */
const N = 8, LEAST = 20000, key = new Uint8Array(N * N)
for (let d = 0; d < N * N; d++) { let x = 0, y = 0, t = d; for (let s = 1; s < N; s *= 2) { const rx = 1 & (t >> 1), ry = 1 & (t ^ rx); if (!ry) { if (rx) { x = s - 1 - x; y = s - 1 - y } [x, y] = [y, x] } x += s * rx; y += s * ry; t >>= 2 } key[y * N + x] = d }
export function patches(doc) {
  for (const n of doc.getRoot().listNodes()) if (n.getMesh() && !n.getExtras().cells) for (const p of n.getMesh().listPrimitives()) {
    const ix = p.getIndices(); if (!ix || ix.getCount() < LEAST * 3 || p.getMaterial()?.getAlphaMode() === 'BLEND') continue
    const A = p.getAttribute('POSITION'), m = n.getWorldMatrix(), v = [], P = new Float32Array(A.getCount() * 3), lo = [Infinity, Infinity], hi = [-Infinity, -Infinity], old = ix.getArray(), T = old.length / 3
    for (let i = 0; i < A.getCount(); i++) { A.getElement(i, v); for (let k = 0; k < 3; k++) P[i * 3 + k] = m[k] * v[0] + m[4 + k] * v[1] + m[8 + k] * v[2] + m[12 + k]; for (const [q, k] of [[0, 0], [1, 2]]) { lo[q] = Math.min(lo[q], P[i * 3 + k]); hi[q] = Math.max(hi[q], P[i * 3 + k]) } }
    const cell = (t, k, q) => Math.min(Math.floor(((P[old[t * 3] * 3 + k] + P[old[t * 3 + 1] * 3 + k] + P[old[t * 3 + 2] * 3 + k]) / 3 - lo[q]) * N / (hi[q] - lo[q] || 1)), N - 1), lists = Array.from({ length: N * N }, () => [])
    for (let t = 0; t < T; t++) lists[key[cell(t, 2, 1) * N + cell(t, 0, 0)]].push(t)
    const sorted = old.slice(), out = []; let at = 0
    for (const l of lists) if (l.length) {
      const b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]; out.push([at, 0, 0, 0, 0, 0, 0])
      // within a patch the order that packs best
      const ids = new Map(), own = [], small = new Uint32Array(l.length * 3); l.forEach((t, j) => { for (let i = 0; i < 3; i++) { const w = old[t * 3 + i]; let q = ids.get(w); if (q === undefined) { ids.set(w, q = own.length); own.push(w) } small[j * 3 + i] = q } })
      const [remap] = MeshoptEncoder.reorderMesh(small, true, true), back = new Uint32Array(own.length); remap.forEach((to, from) => { if (to < back.length) back[to] = own[from] })
      for (const q of small) { const w = sorted[at++] = back[q]; for (let k = 0; k < 3; k++) { b[k] = Math.min(b[k], P[w * 3 + k]); b[k + 3] = Math.max(b[k + 3], P[w * 3 + k]) } }
      out.at(-1).splice(1, 6, ...b.map((x, k) => k < 3 ? Math.floor(x - .1) : Math.ceil(x + .1)))
    }
    // vertices in the order of their first use
    const to = new Int32Array(A.getCount()).fill(-1), from = []; for (let i = 0; i < sorted.length; i++) { const w = sorted[i]; if (to[w] < 0) { to[w] = from.length; from.push(w) } sorted[i] = to[w] }
    for (const a of p.listAttributes()) { const o = a.getArray(), n = a.getElementSize(), c = new o.constructor(from.length * n); from.forEach((w, i) => { for (let k = 0; k < n; k++) c[i * n + k] = o[w * n + k] }); a.setArray(c) }
    ix.setArray(sorted); p.setExtras({ ...p.getExtras(), patches: out })
  }
}
