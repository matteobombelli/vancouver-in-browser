// Does the drawn ground come through the drawn streets? Reads the finished files: for every triangle of tiles/streets that faces up, the terrain mesh (level 0) under four points of it.
// usage: node pipeline/streets/above.mjs [E_N of a leaf or source tile ...]      prints, per leaf, the share of the surface where ground stands above it, and the worst places (map metres)
import { createRequire } from 'node:module'; import { existsSync, readdirSync } from 'node:fs'; import { pathToFileURL } from 'node:url'
const root = new URL('../../viewer/', import.meta.url), req = createRequire(new URL('package.json', root)), use = n => import(pathToFileURL(req.resolve(n)))
const { NodeIO } = await use('@gltf-transform/core'), { EXTMeshoptCompression, KHRMeshQuantization } = await use('@gltf-transform/extensions'), { MeshoptDecoder } = await use('meshoptimizer')
await MeshoptDecoder.ready
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }), path = (l, n) => new URL(`public/tiles/${l}/0/${n}.glb`, root).pathname
/** corners in metres (east, height, north) from the map's origin 491000, 5456000, triangle by triangle, and the class byte of each */
async function read(f) {
  const out = [], kinds = []
  for (const node of (await io.read(f)).getRoot().listNodes()) for (const p of node.getMesh()?.listPrimitives() ?? []) {
    const P = p.getAttribute('POSITION'), C = p.getAttribute('COLOR_0'), I = p.getIndices(), m = node.getWorldMatrix(), v = [], c = []
    for (let i = 0; i < I.getCount(); i++) { P.getElement(I.getScalar(i), v); out.push(m[0] * v[0] + m[4] * v[1] + m[8] * v[2] + m[12], m[1] * v[0] + m[5] * v[1] + m[9] * v[2] + m[13], -(m[2] * v[0] + m[6] * v[1] + m[10] * v[2] + m[14])); if (C && i % 3 === 0) { C.getElement(I.getScalar(i), c); kinds.push(Math.round(c[3] * 255)) } }
  }
  return { T: out, kinds }
}
const CELL = 2.5, wanted = process.argv.slice(2), all = readdirSync(new URL('public/tiles/streets/0/', root)).filter(f => f.endsWith('.glb')).map(f => f.slice(0, -4))
const names = wanted.length ? all.filter(n => { const [e, m] = n.split('_').map(Number); return wanted.some(w => { const [a, b] = w.split('_').map(Number); return w === n || a % 1500 === 0 && b % 1500 === 0 && e >= a && e < a + 1500 && m >= b && m < b + 1500 }) }) : all
let area = 0, bad = 0
for (const n of names) {
  if (!existsSync(path('terrain', n))) { console.log(n, 'has streets but no terrain'); continue }
  const g = await read(path('terrain', n)), s = await read(path('streets', n)), [e0, n0] = n.split('_').map(Number), grid = new Map(), x0 = e0 - 491000 - 50, y0 = n0 - 5456000 - 50
  const key = (x, y) => Math.floor((x - x0) / CELL) * 4096 + Math.floor((y - y0) / CELL)
  for (let i = 0; i < g.T.length; i += 9) {
    const X = [g.T[i], g.T[i + 3], g.T[i + 6]], Y = [g.T[i + 2], g.T[i + 5], g.T[i + 8]], D = (X[1] - X[0]) * (Y[2] - Y[0]) - (X[2] - X[0]) * (Y[1] - Y[0]); if (Math.abs(D) < 1e-6) continue // upright: skirts and walls
    for (let a = Math.floor((Math.min(...X) + .01 - x0) / CELL); a <= Math.floor((Math.max(...X) - .01 - x0) / CELL); a++) for (let b = Math.floor((Math.min(...Y) + .01 - y0) / CELL); b <= Math.floor((Math.max(...Y) - .01 - y0) / CELL); b++) { const k = a * 4096 + b; grid.has(k) ? grid.get(k).push(i) : grid.set(k, [i]) }
  }
  const at = (x, y) => { let h = -1e9; for (const i of grid.get(key(x, y)) ?? []) { const T = g.T, ax = T[i], ay = T[i + 2], bx = T[i + 3] - ax, by = T[i + 5] - ay, cx = T[i + 6] - ax, cy = T[i + 8] - ay, D = bx * cy - cx * by, u = ((x - ax) * cy - cx * (y - ay)) / D, v = (bx * (y - ay) - (x - ax) * by) / D; if (u > -.001 && v > -.001 && u + v < 1.001) h = Math.max(h, T[i + 1] + u * (T[i + 4] - T[i + 1]) + v * (T[i + 7] - T[i + 1])) } return h }
  const spots = new Map(); let A = 0, B = 0
  for (let i = 0, t = 0; i < s.T.length; i += 9, t++) {
    const T = s.T, bx = T[i + 3] - T[i], by = T[i + 5] - T[i + 2], cx = T[i + 6] - T[i], cy = T[i + 8] - T[i + 2], a = Math.abs(bx * cy - cx * by) / 2; if (a < 1e-4) continue
    for (const [u, v] of [[.333, .333], [.1, .1], [.8, .1], [.1, .8]]) { const x = T[i] + u * bx + v * cx, y = T[i + 2] + u * by + v * cy, z = T[i + 1] + u * (T[i + 4] - T[i + 1]) + v * (T[i + 7] - T[i + 1]), d = at(x, y) - z; A += a / 4
      if (d > .005) { B += a / 4; const k = `${Math.round((x - x0) / 5)}_${Math.round((y - y0) / 5)}`, o = spots.get(k) ?? { d: 0, a: 0 }; o.a += a / 4; if (d > o.d) Object.assign(o, { d, x, y, kind: s.kinds[t] }); spots.set(k, o) } }
  }
  area += A; bad += B; const worst = [...spots.values()].sort((p, q) => q.d * q.a - p.d * p.a).slice(0, 4)
  console.log(n, `${(100 * B / A).toFixed(2)} % of ${Math.round(A)} m2`, worst.map(o => `${(491000 + o.x).toFixed(0)},${(5456000 + o.y).toFixed(0)} +${o.d.toFixed(2)} m, ${o.a.toFixed(1)} m2, kind ${o.kind}`).join(' | '))
}
console.log(`${names.length} leaves: ground above ${(100 * bad / Math.max(area, 1)).toFixed(2)} % of ${Math.round(area)} m2`)
