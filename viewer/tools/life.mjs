// Drives the moving city without a page over real tiles and counts what may never happen. Two places at a time.
// usage: node viewer/tools/life.mjs [--at E,N[,eye height[,heading]];...] [--hour 8,17] [--minutes 5] [--only traffic|people] [--foot] [--fly m/s] [--toy] [--range 1] [--rain .25] [--snow .4] [--tiles FOLDER] [--list 4]   how many places of each fault to name
//        [--dump OUT.f32 [--dump-gap 2]]   where everybody is, every so many seconds, for pipeline/life/walks_seen.py (one file a run: -E_N_HOUR is added to the name)
//        [--plot OUT.png [--plot-from s] [--plot-gap s] [--plots 6] [--plot-size m]]   pictures from straight above, side by side (one place only)
import { rolldown } from 'rolldown'
import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
const a = process.argv.slice(2), has = k => a.includes('--' + k), opt = (k, or) => { const i = a.indexOf('--' + k); return i < 0 ? or : a[i + 1] }, root = opt('tiles') ? pathToFileURL(resolve(opt('tiles')) + '/') : new URL('../public/tiles/', import.meta.url)
if (!has('one')) {
  const dir = mkdtempSync(join(tmpdir(), 'life-')), out = join(dir, 'run.mjs'), b = await rolldown({ input: fileURLToPath(new URL('../src/layers-lib/life/sim/run.ts', import.meta.url)), platform: 'node' }); await b.write({ file: out }); await b.close()
  const at = has('toy') ? ['491000,5456000'] : opt('at', '491270,5459020;492300,5456700;490000,5457400').split(';'), jobs = at.flatMap(p => opt('hour', '8.3,17').split(',').map(h => [p, h])), rest = a.filter((x, i) => !['--at', '--hour'].includes(x) && !['--at', '--hour'].includes(a[i - 1]))
  let bad = 0; await Promise.all([0, 1].map(async () => { for (let j; (j = jobs.shift());) bad += await new Promise(r => { let s = ''; const c = spawn(process.execPath, [fileURLToPath(import.meta.url), '--one', out, '--at', j[0], '--hour', j[1], ...rest], { stdio: ['ignore', 'pipe', 'inherit'] }); c.stdout.on('data', d => s += d); c.on('close', e => { console.log(s); r(e) }) }) }))
  process.exit(bad ? 1 : 0)
}
const run = await import(pathToFileURL(opt('one'))); run.Faults.most = +opt('list', 4)
const [e, n, h = 60, hd = 0] = opt('at').split(',').map(Number), x = e - 491000, z = 5456000 - n, rad = hd * Math.PI / 180, fly = +opt('fly', 0), index = { roads: [], walks: [] }, toy = has('toy') && run.toy(), toyWalks = toy && run.toyWalks(toy.data)
if (toy) { index.roads.push({ name: 'toy', x: 0, z: 0, note: toy.note }); index.walks.push({ name: 'toy', x: 0, z: 0, note: toyWalks.note }) }
else for (const l of ['roads', 'walks']) if (existsSync(new URL(`${l}/index.json`, root))) for (const [name, note] of Object.entries(JSON.parse(readFileSync(new URL(`${l}/index.json`, root))).tiles)) { const [e, n] = name.split('_').map(Number); index[l].push({ name, x: e - 491000 + 750, z: 5456000 - n - 750, note }) }
const plot = opt('plot'), shots = [], from = +opt('plot-from', 60), gap = +opt('plot-gap', 5), most = +opt('plots', 6), size = +opt('plot-size', 120), t0 = performance.now(), dump = opt('dump'), rows = [], tiles = []
const out = run.drive({
  index, read: (l, name) => { if (toy) return (l === 'walks' ? toyWalks : toy).data; const b = readFileSync(new URL(`${l}/${name}.bin`, root)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) },
  eye: t => ({ eye: [x + Math.sin(rad) * fly * t, h, z - Math.cos(rad) * fly * t], gaze: [Math.sin(rad), 0, -Math.cos(rad)], foot: has('foot') }), hour: +opt('hour'), minutes: +opt('minutes', 5), only: opt('only'), start: +opt('start', 0), rails: toy ? undefined : rails(), range: +opt('range', 1), rain: +opt('rain', 0), snow: +opt('snow', 0),
  see: f => { if (dump && Math.round(f.t * 10) % Math.round(+opt('dump-gap', 2) * 10) === 0) people(f); if (plot && shots.length < most && f.t >= from + shots.length * gap - .01) shots.push(picture(f)) },
})
console.log(`== ${opt('at')} at ${opt('hour')} h, ${opt('minutes', 5)} min in ${((performance.now() - t0) / 1000).toFixed(1)} s`)
for (const [part, r] of Object.entries(out)) { console.log(part); for (const [k, v] of Object.entries(r)) if (v !== '') console.log('  ' + k.padEnd(28), String(v).replaceAll('\n', '\n' + ' '.repeat(31))) }
if (dump) { const f = dump.replace(/\.f32$/, '') + `-${opt('at').split(',').slice(0, 2).join('_')}_${opt('hour')}`; writeFileSync(f + '.f32', Float32Array.from(rows)); writeFileSync(f + '.json', JSON.stringify({ e, n, h, hour: +opt('hour'), wide: 16, tiles })) }
/** t, east and north from the camera, height, slot, what, doing (mode, why, act), way (tile, row, kind), metres along and beside it, waits at a kerb?, speed */
function people(f) {
  const { LOOK, MOVE, SLOTS } = run, W = f.parts[1], m = f.is[1], k = f.look[1]
  for (let i = 0; i < SLOTS; i++) if (k[i * LOOK] >= 0) { const s = W.see(i), q = W.ways[s.way >>> 22], r = s.way & 4194303, a = i * MOVE; let T = q ? tiles.indexOf(q.tile.name) : -1; if (q && T < 0) T = tiles.push(q.tile.name) - 1; rows.push(f.t, m[a] - x, z - m[a + 2], m[a + 1], i, k[i * LOOK], s.mode, s.why, m[a + 7] / 32 & 31, T, r, q ? q.kind[r] : -1, s.u, s.o, s.hold > 0 ? 1 : 0, m[a + 5]) }
}
if (plot) { const sharp = (await import('sharp')).default, c = Math.ceil(Math.sqrt(shots.length)), p = 800, pics = await Promise.all(shots.map(s => sharp(Buffer.from(s)).resize(p, p).png().toBuffer())); await sharp({ create: { width: c * p, height: Math.ceil(shots.length / c) * p, channels: 3, background: '#fff' } }).composite(pics.map((input, i) => ({ input, left: i % c * p, top: Math.floor(i / c) * p }))).toFile(plot) }
/** the railways' level crossings */
function rails() { const u = new URL('../public/tiles/rides/all.bin', import.meta.url); if (!existsSync(u)) return; const b = readFileSync(u), t = run.table(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)); return t.gate && { gate: t.gate.data, shut0: t.shut0.data, shut: t.shut.data } }
/** The place from straight above, north up: lanes grey (narrow ones brown), bars in their light's colour, vehicles with a dark nose, people as dots. */
function picture(f) {
  const { KINDS, LOOK, MOVE, SLOTS, signal } = run, half = size / 2, cx = f.w.now.eye[0], cz = f.w.now.eye[2], inside = (x, z) => Math.abs(x - cx) < half + 15 && Math.abs(z - cz) < half + 15; let s = ''
  for (const layer of ['walks', 'roads']) for (const t of f.w[layer].tiles) if (t) { const g = k => t.t[k].data, first = g('first'), xz = g('xz'), kind = g('kind'); for (let l = 0; l < kind.length; l++) { let on = false, d = ''; for (let i = first[l]; i < first[l + 1]; i++) { const px = t.x + xz[i * 2] / 20, pz = t.z + xz[i * 2 + 1] / 20; on ||= inside(px, pz); d += `${d ? 'L' : 'M'}${px.toFixed(2)} ${pz.toFixed(2)}` } if (!on) continue
    if (layer === 'walks') { s += `<path d="${d}" stroke="#bde" stroke-width=".25" fill="none"/>`; continue }
    s += `<path d="${d}" stroke="${kind[l] === 1 ? '#ccc' : g('against')[l] !== 0xffffffff ? '#b96' : kind[l] === 5 ? '#7b7' : '#777'}" stroke-width=".2" fill="none"/>`; const e = g('end')[l], i = first[l + 1] - 1, px = t.x + xz[i * 2] / 20, pz = t.z + xz[i * 2 + 1] / 20
    if (e > 0 && e < 5 || e === 7) { const q = g('sig'), c = e === 1 || e === 7 && q[l * 3 + 2] > 1 ? { green: '#0a4', amber: '#fa0', red: '#e00' }[signal(f.w.now.time, q[l * 3], q[l * 3 + 1], q[l * 3 + 2]).light] : '#06f'; s += `<circle cx="${px}" cy="${pz}" r=".8" fill="${c}"/>` } } }
  const m = f.is[0], look = f.look[0]; for (let i = 0; i < SLOTS; i++) { const k = look[i * LOOK], a = i * MOVE; if (k < 0 || !inside(m[a], m[a + 2])) continue; const K = KINDS[k], b = m[a + 7], c = K.on === 8 ? '#083' : K.on === 4 ? '#06c' : K.on === 2 ? '#a60' : k === 5 ? '#ec0' : '#c33'
    s += `<g transform="translate(${m[a]} ${m[a + 2]}) rotate(${-m[a + 3] * 180 / Math.PI})"><rect x="${-K.W / 2}" y="${-K.L / 2}" width="${K.W}" height="${K.L}" fill="${c}" fill-opacity=".75"/><rect x="${-K.W / 2}" y="${-K.L / 2}" width="${K.W}" height=".6" fill="#000"/>${b & 2 ? `<rect x="${-K.W / 2}" y="${K.L / 2 - .4}" width="${K.W}" height=".5" fill="#f00"/>` : ''}${b & 4 ? `<circle cx="${-K.W / 2}" cy="${-K.L / 2 + 1}" r=".4" fill="#fa0"/>` : ''}${b & 8 ? `<circle cx="${K.W / 2}" cy="${-K.L / 2 + 1}" r=".4" fill="#fa0"/>` : ''}</g><text x="${m[a] + 1.2}" y="${m[a + 2]}" font-size="1.6" fill="#000">${i}</text>` }
  const q = f.is[1], who = f.look[1]; for (let i = 0; i < SLOTS; i++) if (who[i * LOOK] >= 0 && inside(q[i * MOVE], q[i * MOVE + 2])) s += `<circle cx="${q[i * MOVE]}" cy="${q[i * MOVE + 2]}" r=".3" fill="#60c"/>`
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${cx - half} ${cz - half} ${size} ${size}" width="800" height="800"><rect x="${cx - half}" y="${cz - half}" width="${size}" height="${size}" fill="#fff"/>${s}<text x="${cx - half + 2}" y="${cz - half + 5}" font-size="4">${f.t.toFixed(1)} s</text></svg>`
}
