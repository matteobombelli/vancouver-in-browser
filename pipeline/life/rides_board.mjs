// Everybody who gets on or off at every platform, for pipeline/life/rides_check.py: runs the page's own code (layers-lib/life/rides/board.ts) over tiles/rides without a page. usage: node rides_board.mjs OUT.f32 [hour,hour...] [FOLDER of all.bin and index.json]
// Looks for people closer together than NEAR, through the side of a train but not through an open door, past the platform's edge; times the plans. OUT.f32: where feet were (edge, x, y, z), every half second. The last line it writes is JSON.
import { createRequire } from 'node:module'; import { pathToFileURL, fileURLToPath } from 'node:url'; import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'; import { tmpdir } from 'node:os'; import { join } from 'node:path'
const req = createRequire(new URL('../../viewer/package.json', import.meta.url)), { rolldown } = await import(pathToFileURL(req.resolve('rolldown'))), dir = mkdtempSync(join(tmpdir(), 'board-')), lib = n => JSON.stringify(fileURLToPath(new URL(`../../viewer/src/layers-lib/life/${n}.ts`, import.meta.url)))
writeFileSync(join(dir, 'in.ts'), `export * from ${lib('rides/board')}; export { timetable, share_, doorsOf, IDS } from ${lib('rides/course')}; export { table } from ${lib('table')}`); const b = await rolldown({ input: join(dir, 'in.ts'), platform: 'node' }); await b.write({ file: join(dir, 'out.mjs') }); await b.close()
const L = await import(pathToFileURL(join(dir, 'out.mjs'))); rmSync(dir, { recursive: true }); const root = process.argv[4] ? pathToFileURL(process.argv[4] + '/') : new URL('../../viewer/public/tiles/rides/', import.meta.url), raw = readFileSync(new URL('all.bin', root)), note = JSON.parse(readFileSync(new URL('index.json', root))).tiles.all, f = L.table(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength)), runs = L.timetable(f, note)
const [out, hours = '8,13,23'] = process.argv.slice(2), NEAR = .4, HALF = .22, feet = [], total = { events: 0, off: 0, on: 0, wanted: 0, close: 0, least: 9, door: 0, edge: 0, slices: 0, ms: 0, worst: 0, slow: 0 }, bad = [], count = []
const edges = L.edges(f.edge.data, f.line.data, f.spot.data, f.exit.data, f.way.data, f.tail?.data, f.go?.data, note, runs, r => r.gang.flatMap(b => L.doorsOf(L.IDS.indexOf(note.kinds[b.kind][0])).map(d => b.off + d)))
for (const hour of hours.split(',').map(Number)) {
  const board = new L.Board(e => L.share_(e.run.rhythm, hour) > e.run.rank, (r, out) => L.busy(r, out, hour)), station = new Map(); let events = 0, off = 0, on = 0
  for (const g of edges) {
    const key = g.mates.at(-1) ?? g, here = station.get(key) ?? []; station.set(key, here)
    for (const [i, e] of board.list(g).entries()) {
      const job = board.make(g, i); let p; for (;;) { const t = performance.now(), r = job.next(), ms = performance.now() - t; total.slices++; total.ms += ms; total.worst = Math.max(total.worst, ms); if (ms > 3) total.slow++; if (r.done) { p = r.value; break } }
      const c = count[edges.indexOf(g)] ??= [0, 0, 0, 0]; if (g.kind !== 3 && g.exits.length) { c[0] += p.off.length; c[1] += board.many(g, e, true) } if (g.kind !== 2) { c[2] += p.on.length; c[3] += board.many(g, e, false) } events++; off += p.off.length; on += p.on.length; if (g.kind !== 2) total.wanted += g.exits.length ? board.many(g, e, false) : 0; if (g.kind !== 3 && g.exits.length) total.wanted += board.many(g, e, true); const half = g.sill > 3 ? .95 : .68, l = board.list(g), prev = l[(i + l.length - 1) % l.length], back = p.since + prev.long // without a way out they came with the train before
      for (const o of [...p.off, ...p.on]) {
        here.push({ o, e, g }); const k = o.k; let was, h = 0
        for (let t = k[0]; t < k[k.length - 4]; t += .05) {
          h = L.whereabouts(k, t, h); const { x, y, z } = L.at, [u, v] = L.uv(g.line, x, z), beside = Math.abs(y - g.y) < .5 && Math.abs(u) < (g.sill > 3 ? 17 : 48), early = !g.exits.length && t < 0, d = Math.min(...(early ? prev : e).doors.map(q => Math.abs(q - u))), T = early ? t + back : t, long = early ? prev.long : e.long; if (was !== undefined && beside && (was - g.sill) * (v - g.sill) <= 0 && was !== v) { const wide = half * Math.min(T / 2.2, (long - T) / 2.2, 1); if (!(wide > 0) || d + HALF > wide + .02) { total.door++; if (bad.length < 12) bad.push(`door: edge ${edges.indexOf(g)} ${hour} h, ${t.toFixed(1)} s of ${e.long.toFixed(0)}, ${d.toFixed(2)} m beside it, open ${wide.toFixed(2)}`) } }
          if (beside && v > g.sill + .02 && v < g.sill + .28 && d > .3) { total.edge++; if (bad.length < 12) bad.push(`edge: ${edges.indexOf(g)} ${hour} h, u ${u.toFixed(1)} v ${v.toFixed(2)}`) } was = v
          if (v > g.sill + .1 && Math.round(t * 20) % 10 === 0 && hour === +hours.split(',')[0]) feet.push(edges.indexOf(g), x, y, z)
        }
      }
    }
  }
  for (const all of station.values()) { // who comes near whom
    const S = .2, at = new Map(); for (const [n, { o, e }] of all.entries()) { let h = 0; for (let i = Math.ceil((e.open + o.k[0]) / S), end = (e.open + o.k[o.k.length - 4]) / S; i <= end; i++) { h = L.whereabouts(o.k, i * S - e.open, h); const c = (i % (3600 / S) + 3600 / S) % (3600 / S); let l = at.get(c); if (!l) at.set(c, l = []); l.push(n, L.at.x, L.at.y, L.at.z) } }
    for (const [c, l] of at) for (let a = 0; a < l.length; a += 4) for (let b = 0; b < a; b += 4) { if (l[a] === l[b]) continue; const d = Math.hypot(l[a + 1] - l[b + 1], l[a + 3] - l[b + 3]); if (d < 1 && Math.abs(l[a + 2] - l[b + 2]) < 1.5) { total.least = Math.min(total.least, d); if (d < NEAR) { total.close++; if (bad.length < 24) { const A = all[l[a]], B = all[l[b]]; bad.push(`close: edge ${edges.indexOf(A.g)} and ${edges.indexOf(B.g)}, ${hour} h, second ${(c * S).toFixed(1)}: ${d.toFixed(2)} m`) } } } }
  }
  console.log(`    ${hour} h: ${events} times doors open at ${[...station.keys()].length} stations, ${off} get off, ${on} get on`); total.events += events; total.off += off; total.on += on
}
writeFileSync(out, new Float32Array(feet)); for (const l of bad) console.log('      ' + l)
console.log(JSON.stringify({ ...total, count, stops: edges.map(g => g.events.length), exits: edges.map(g => g.exits.length), ends: edges.flatMap(g => g.exits.map(q => q.tails.length ? (q.tails.every(t => t.door) ? 1 : 2) : q.far ? 3 : 0)) }))
