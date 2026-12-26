// Tiles of the made-up town in which the traffic and the people are tested (src/layers-lib/life/sim/toy.ts, toy-walks.ts), so that the viewer shows it on a machine without the city's own tiles. It lies round 491000,5456000. Takes 5 to 20 s.
// usage: node viewer/tools/toy-tiles.mjs FOLDER      FOLDER is viewer/public/tiles, or public/tiles of another copy of viewer/; it must be new, empty or written by this tool: real tiles are never touched
//   then: node viewer/tools/shot.mjs OUT.png --root viewer --only traffic,people,sky,terrain,streets --at 491030,5455965,22,315,-14 [--hour 21] [--weather fog]
//   or:   cd viewer && npx vite --port 5201 --strictPort, and open http://localhost:5201/?only=traffic,people,sky,terrain,streets,fly,hud&at=491030,5455965,22,315,-14
// Real: lanes and walkways, exactly what life.mjs --toy drives. Invented here from those: ground, sidewalks with dropped kerbs, road paint, plain materials. There are no houses, trees, signs or signal heads: a red light shows only in what the cars do.
import { rolldown } from 'rolldown'
import { execFileSync } from 'node:child_process'
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { Document, NodeIO } from '@gltf-transform/core'
import { PNG } from 'pngjs'
import sharp from 'sharp'
const to = process.argv[2] && resolve(process.argv[2]), MARK = 'toy.json'; if (!to) { console.error('usage: node viewer/tools/toy-tiles.mjs FOLDER'); process.exit(1) }
if (existsSync(to) && readdirSync(to).length && !existsSync(join(to, MARK))) { console.error(`${to} holds other tiles: nothing written`); process.exit(1) }
const put = (f, data) => { const p = join(to, f); mkdirSync(dirname(p), { recursive: true }); writeFileSync(p, data instanceof ArrayBuffer ? new Uint8Array(data) : ArrayBuffer.isView(data) ? data : JSON.stringify(data)) }
const tmp = mkdtempSync(join(tmpdir(), 'toy-')); process.on('exit', () => rmSync(tmp, { recursive: true, force: true })) // also when something below fails
const run = (tool, ...args) => execFileSync(process.execPath, [fileURLToPath(new URL(tool, import.meta.url)), ...args.map(String)], { stdio: ['ignore', 'ignore', 'inherit'] })
const b = await rolldown({ input: ['layers-lib/life/sim/toy.ts', 'layers-lib/life/sim/toy-walks.ts', 'layers-lib/life/table.ts', 'layers-lib/ground/detail.ts', 'core/surfaces.ts'].map(f => fileURLToPath(new URL('../src/' + f, import.meta.url))), platform: 'node' }); await b.write({ dir: tmp, entryFileNames: '[name].mjs' }); await b.close()
const [{ toy }, { toyWalks }, { table }, { KINDS }, { SURFACES }] = await Promise.all(['toy', 'toy-walks', 'table', 'detail', 'surfaces'].map(n => import(pathToFileURL(join(tmp, n + '.mjs')))))
put(MARK, { note: 'made-up town, written by viewer/tools/toy-tiles.mjs' })

// ---- what moves: as it is ----
const NAME = '490250_5455250', roads = toy(), walks = toyWalks(roads.data), R = table(roads.data), W = table(walks.data) // the tile whose centre is 491000,5456000
for (const [layer, t] of [['roads', roads], ['walks', walks]]) { put(`${layer}/${NAME}.bin`, t.data); put(`${layer}/index.json`, { tiles: { [NAME]: t.note } }) }
const line = (T, i) => Array.from({ length: T.first.data[i + 1] - T.first.data[i] }, (_, k) => { const p = T.first.data[i] + k; return [T.xz.data[2 * p] * .05, T.xz.data[2 * p + 1] * .05, T.y.data[p] * .025 - 50] })
const ground = x => 8 + 8 * Math.sin(x / 90), KERB = .15, NONE = 0xffffffff // as in toy-walks.ts
for (let i = 0; i < R.kind.rows; i++) for (const [x, , y] of line(R, i)) if (Math.abs(y - ground(x)) > .04) throw new Error('toy.ts has another ground now: change ground() here')

// ---- the ground's picture: kinds of surface, 4 pixels a metre, from 1 km north-west to 1 km south-east of the middle ----
const kind = Object.fromEntries(KINDS.map(([n], i) => [n, i])), SIDE = 8000, map = new Uint8Array(SIDE * SIDE).fill(kind.lawn), len = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1])
/** paints a strip from l to r metres beside the line (right = positive), from `from` to `till` metres along it */
function strip(pts, l, r, k, from = -.3, till = 1e9) {
  for (let i = 1, s = 0; i < pts.length; i++) {
    const [a, b] = [pts[i - 1], pts[i]], L = len(a, b), dx = (b[0] - a[0]) / L, dz = (b[1] - a[1]) / L, u0 = Math.max(from - s, -.3), u1 = Math.min(till - s, L + .3), at = (u, v) => [a[0] + dx * u - dz * v, a[1] + dz * u + dx * v], c = [at(u0, l), at(u0, r), at(u1, l), at(u1, r)]; s += L; if (u1 <= u0) continue
    const [x0, x1, z0, z1] = [0, 1].flatMap(j => [Math.min(...c.map(p => p[j])), Math.max(...c.map(p => p[j]))]).map(v => Math.floor((v + 1000) * 4))
    for (let z = Math.max(z0, 0); z <= z1 && z < SIDE; z++) for (let x = Math.max(x0, 0); x <= x1 && x < SIDE; x++) { const X = (x + .5) / 4 - 1000 - a[0], Z = (z + .5) / 4 - 1000 - a[1], u = X * dx + Z * dz, v = Z * dx - X * dz; if (u >= u0 && u < u1 && v >= l && v < r) map[z * SIDE + x] = k }
  }
}
const lanes = Array.from({ length: R.kind.rows }, (_, i) => ({ pts: line(R, i), kind: R.kind.data[i], end: R.end.data[i], alone: R.against.data[i] === NONE, inner: R.left.data[i] === NONE })), ways = Array.from({ length: W.kind.rows }, (_, i) => ({ pts: line(W, i), kind: W.kind.data[i], band: Array.from({ length: W.first.data[i + 1] - W.first.data[i] }, (_, k) => [0, 1].map(j => W.band.data[2 * (W.first.data[i] + k) + j] * .1)) }))
const long = p => p.slice(1).reduce((s, q, i) => s + len(p[i], q), 0), WIDE = 2.2 /* half a sidewalk: it ends at the kerb */, LOOKS = { 0: 'sidewalk', 1: 'path', 5: 'steps', 6: 'sidewalk', 8: 'pier' }, isWalk = w => w.kind === 0 && long(w.pts) > 3 // the short ones lead from the corner down to the crossing
for (const w of ways) if (w.kind !== 3) strip(w.pts, isWalk(w) ? -WIDE : Math.min(...w.band.map(b => b[0])), isWalk(w) ? WIDE : Math.max(...w.band.map(b => b[1])), kind[LOOKS[w.kind] ?? 'path'], isWalk(w) ? -WIDE : 0)
for (const l of lanes) { const half = l.alone ? 2.1 : 3.7; strip(l.pts, -half, half, l.kind === 3 ? kind.lane : kind.asphalt) }
for (const l of lanes) if (l.kind === 0 && l.alone && long(l.pts) > 15) { const L = long(l.pts); if (l.inner) strip(l.pts, -1.62, -1.37, kind.yellow, 0, L); else for (let s = 2; s < L - 4; s += 9) strip(l.pts, -1.78, -1.53, kind.white, s, s + 3); if ([1, 2, 4].includes(l.end)) strip(l.pts, -1.4, 1.5, kind.white, L - .6, L - .1) }
for (const w of ways) if (w.kind === 3) { const raised = w.pts[0][2] - ground(w.pts[0][0]) > .1; for (let s = .4; s < long(w.pts) - .5 && !raised; s += 1.2) strip(w.pts, -1.4, 1.4, kind.white, s, s + .6); if (raised) strip(w.pts, -WIDE, WIDE, kind.sidewalk, 0) } // over the back lane the sidewalk goes on
const LEAF = 2000, tone = await sharp(Buffer.alloc(1000 * 1000, 128), { raw: { width: 1000, height: 1000, channels: 1 } }).webp({ lossless: true }).toBuffer()
for (let i = 0; i < 4; i++) for (let k = 0; k < 4; k++) {
  const name = `${490000 + i * 500}_${5456500 - k * 500}`, leaf = Buffer.alloc(LEAF * LEAF); for (let z = 0; z < LEAF; z++) { const at = (k * LEAF + z) * SIDE + i * LEAF; leaf.set(map.subarray(at, at + LEAF), z * LEAF) }
  put(`ground/class/${name}.webp`, await sharp(leaf, { raw: { width: LEAF, height: LEAF, channels: 1 } }).webp({ lossless: true }).toBuffer()); put(`ground/weather/${name}.webp`, tone)
}
/** the same from afar: `size` pixels for the 1.5 km whose north-west corner is x0, z0 */
function picture(name, x0, z0, size) {
  const p = new PNG({ width: size, height: size }), px = 1500 / size, N = 3
  for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
    const sum = [0, 0, 0]; for (let q = 0; q < N * N; q++) { const x = Math.floor((x0 + (i + (q % N + .5) / N) * px + 1000) * 4), z = Math.floor((z0 + (j + (Math.floor(q / N) + .5) / N) * px + 1000) * 4), c = KINDS[x >= 0 && z >= 0 && x < SIDE && z < SIDE ? map[z * SIDE + x] : kind.lawn]; for (let v = 0; v < 3; v++) sum[v] += c[v + 1] }
    p.data.set([...sum.map(v => v / N / N), 255], (j * size + i) * 4)
  }
  const f = join(tmp, name + '.png'); writeFileSync(f, PNG.sync.write(p)); run('ktx.mjs', f); return f.replace('.png', '.ktx2')
}

// ---- shapes ----
const io = new NodeIO(), P = [], N = [], C = [], I = [], linear = v => Math.round(((v / 255 + .055) / 1.055) ** 2.4 * 255)
const glb = async (P, N, I, C) => {
  const d = new Document(), buffer = d.createBuffer(), a = (type, array, norm = false) => d.createAccessor().setType(type).setArray(array).setNormalized(norm).setBuffer(buffer)
  const p = d.createPrimitive().setAttribute('POSITION', a('VEC3', new Float32Array(P))).setAttribute('NORMAL', a('VEC3', new Float32Array(N))).setIndices(a('SCALAR', new Uint32Array(I))).setMaterial(d.createMaterial()); if (C) p.setAttribute('COLOR_0', a('VEC4', new Uint8Array(C), true))
  d.createScene().addChild(d.createNode().setMesh(d.createMesh().addPrimitive(p))); return io.writeBinary(d)
}
const box = (x0, y0, z0, x1, y1, z1) => ({ box: [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, 0, 0, 0, (y1 - y0) / 2, 0, 0, 0, (z1 - z0) / 2] }), tileset = children => ({ asset: { version: '1.1', gltfUpAxis: 'Z' }, geometricError: 2000, root: { boundingVolume: box(-2000, -1, -2500, 2500, 20, 2000), geometricError: 1000, refine: 'ADD', children } })
/** a flat piece, corners in turn, seen from the side n points to */
const quad = (p, n, k) => { const at = P.length / 3, [a, b, c] = p, u = [0, 1, 2].map(j => b[j] - a[j]), v = [0, 1, 2].map(j => c[j] - a[j]), way = (u[1] * v[2] - u[2] * v[1]) * n[0] + (u[2] * v[0] - u[0] * v[2]) * n[1] + (u[0] * v[1] - u[1] * v[0]) * n[2]; for (const q of p) { P.push(...q); N.push(...n); C.push(...KINDS[k].slice(1).map(linear), k) } I.push(...(way > 0 ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]).map(j => at + j)) }
// dropped kerbs: from the corner (KERB high) down to the road, 2.4 m wide
const drops = ways.filter(w => w.kind === 0 && !isWalk(w)).map(({ pts }) => { const [c, k] = pts, L = len(c, k); return { c, k, L, dx: (c[0] - k[0]) / L, dz: (c[1] - k[1]) / L } })
const drop = (x, z) => { let h = 1; for (const { k, L, dx, dz } of drops) { const X = x - k[0], Z = z - k[1], u = X * dx + Z * dz; if (Math.abs(Z * dx - X * dz) < 1.25 && u < L) h = Math.min(h, Math.max(u, 0) / L) } return h }
for (const w of ways) {
  if (w.kind === 3 || w.kind === 0 && !isWalk(w)) continue
  const { pts } = w, walk = isWalk(w), sums = [0]; for (let i = 1; i < pts.length; i++) sums.push(sums[i - 1] + len(pts[i - 1], pts[i])); const L = sums.at(-1), corner = p => drops.some(d => len(d.c, p) < .1)
  const cuts = walk ? [...new Set([...sums, ...(corner(pts[0]) ? Array.from({ length: 10 }, (_, i) => -WIDE + i * .4) : []), ...(corner(pts.at(-1)) ? Array.from({ length: 10 }, (_, i) => L + WIDE - i * .4) : [])].map(s => +s.toFixed(3)))].sort((a, b) => a - b) : sums.map((s, i) => !i && corner(pts[0]) ? 3.2 : i === pts.length - 1 && corner(pts[i]) ? L - 3.2 : s) // a path begins behind the sidewalk
  const rows = cuts.map(s => { // across the way: left to right; near a corner in small steps, for the dropped kerbs
    let i = 1; while (i < pts.length - 1 && s > sums[i]) i++; const [a, b] = [pts[i - 1], pts[i]], D = sums[i] - sums[i - 1], f = (s - sums[i - 1]) / D, dx = (b[0] - a[0]) / D, dz = (b[1] - a[1]) / D, x = a[0] + (b[0] - a[0]) * f, z = a[1] + (b[1] - a[1]) * f, q = Math.min(Math.max(f, 0), 1)
    const y = f < 0 || f > 1 ? ground(x) + KERB : a[2] + (b[2] - a[2]) * f, [l, r] = walk ? [-WIDE, WIDE] : [0, 1].map(j => w.band[i - 1][j] * (1 - q) + w.band[i][j] * q), n = walk ? 10 : 1
    return { d: [dx, dz], p: Array.from({ length: n + 1 }, (_, j) => { const v = l + (r - l) * j / n, X = x - dz * v, Z = z + dx * v; return [X, y - (walk ? KERB * (1 - drop(X, Z)) : .01), Z] }) }
  })
  const k = kind[LOOKS[w.kind] ?? 'path'], low = p => [p[0], ground(p[0]) - .3, p[2]], wall = (a, b, n) => quad([a, b, low(b), low(a)], n, kind.kerb)
  for (let i = 1; i < rows.length; i++) {
    const [A, B] = [rows[i - 1], rows[i]], n = A.p.length - 1
    for (let j = 0; j < n; j++) quad([A.p[j], A.p[j + 1], B.p[j + 1], B.p[j]], [0, 1, 0], k)
    wall(A.p[0], B.p[0], [B.d[1], 0, -B.d[0]]); wall(A.p[n], B.p[n], [-B.d[1], 0, B.d[0]])
  }
  for (const [{ d, p }, s] of [[rows[0], -1], [rows.at(-1), 1]]) for (let j = 1; j < p.length; j++) wall(p[j - 1], p[j], [d[0] * s, 0, d[1] * s])
}
put('streets/0/toy.glb', await glb(P, N, I, C)); const all = box(-310, -1, -310, 310, 20, 310); put('streets/tileset.json', tileset([{ boundingVolume: all, geometricError: 4, refine: 'ADD', children: [{ boundingVolume: all, geometricError: 0, content: { uri: '0/toy.glb' } }] }]))
const land = []
for (const e of [489000, 490500, 492000]) for (const n of [5454000, 5455500, 5457000]) { // the ground climbs along x only: strips of 6.25 m
  const x0 = e - 491000, z0 = 5456000 - n - 1500, P = [], N = [], I = [], name = `${e}_${n}`, here = x0 < 0 && x0 + 1500 > 0 && z0 < 0 && z0 + 1500 > 0; for (let i = 0; i <= 240; i++) for (const z of [z0, z0 + 1500]) { const x = x0 + i * 6.25, s = 8 / 90 * Math.cos(x / 90), l = Math.hypot(s, 1); P.push(x, ground(x), z); N.push(-s / l, 1 / l, 0); if (i && z > z0) { const k = i * 2; I.push(k - 2, k - 1, k, k, k - 1, k + 1) } }
  put(`terrain/1/${name}.glb`, await glb(P, N, I)); land.push({ boundingVolume: box(x0, -.1, z0, x0 + 1500, 16.1, z0 + 1500), geometricError: 0, content: { uri: `1/${name}.glb` } })
  put(`ground/dir/${name}.bin`, new Uint8Array(900)); mkdirSync(join(to, 'ground/1'), { recursive: true }); copyFileSync(here ? picture(name, x0, z0, 2048) : existsSync(join(tmp, 'plain.ktx2')) ? join(tmp, 'plain.ktx2') : picture('plain', 5000, 5000, 16), join(to, `ground/1/${name}.ktx2`))
}
put('terrain/tileset.json', tileset(land))

// ---- every surface up close: a little grain, no picture (as pipeline/materials/bake.py packs them: eight kinds a file) ----
const kinds = Object.keys(SURFACES).length, G = 8, PX = 64; mkdirSync(join(to, 'materials'), { recursive: true })
let seed = 1; const grain = by => 128 + ((seed = seed * 16807 % 2147483647) / 2147483647 - .5) * by
for (const [part, colour] of [['c', () => { const v = grain(40); return [v, v, v, 230] }], ['s', () => { const v = grain(40); return [v, v, v, grain(40)] }]]) for (let g = 0, made = {}; g * G < kinds; g++) {
  const n = Math.min(G, kinds - g * G), raw = join(tmp, `${part}${n}.rgba`), out = join(to, `materials/${part}${g}.ktx2`)
  if (made[n]) copyFileSync(made[n], out); else { writeFileSync(raw, Uint8Array.from(Array.from({ length: n * PX * PX }, colour).flat())); run('../../pipeline/materials/encode.mjs', raw, out, PX, n, 128, 1); made[n] = out }
}
// what the sky's mirrors and the panel ask for: nothing there
const none = new Document(); none.createScene(); const empty = await io.writeBinary(none); for (const f of ['landmarks/far.glb', 'backdrop/backdrop.glb']) put(f, empty)
put('buildings/index.json', { tiles: {} }); put('places/index.json', []); put('trees/index.json', { stride: 1, fields: [], tiles: {} }); put('water/index.json', { level: -5 })
console.log(`toy town in ${to}: ${lanes.length} lanes, ${ways.length} ways, ${I.length / 3} triangles of sidewalk`)
