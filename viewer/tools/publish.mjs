// The whole city as plain files for any web host. usage: node viewer/tools/publish.mjs OUT [ROOT]      ROOT = the viewer folder to publish (viewer)
// Shapes, records and lists are gzipped under their own names where that saves a tenth or more; the viewer sees it by their first bytes (src/core/unzip.ts), so the host needs no settings.
// public/tiles is only read. A second run writes only what has changed and removes what is gone.
import { build } from 'vite'
import { gzip } from 'node:zlib'; import { promisify } from 'node:util'; import { fileURLToPath } from 'node:url'; import { join, relative, resolve, sep } from 'node:path'
import { mkdir, readFile, readdir, realpath, rm, stat, utimes, writeFile } from 'node:fs/promises'
const top = fileURLToPath(new URL('../..', import.meta.url)), [to, root = 'viewer'] = process.argv.slice(2); if (!to) { console.error('usage: node viewer/tools/publish.mjs OUT [ROOT]'); process.exit(1) }
const out = resolve(to), from = resolve(top, root), pub = await realpath(join(from, 'public')), zip = promisify(gzip), inside = (a, b) => (a + sep).startsWith(b + sep)
if ([join(from, 'public'), pub, join(from, 'src')].some(d => inside(out, d) || inside(d, out))) { console.error(`${out} overlaps the source files: choose a folder of its own`); process.exit(1) }
const old = await readdir(out).catch(() => []); if (old.length && !old.includes('published.json')) { console.error(`${out} holds other files: choose an empty folder`); process.exit(1) }
await mkdir(out, { recursive: true }); await writeFile(join(out, 'published.json'), '{}') // the mark by which a later run knows the folder as its own
await rm(join(out, 'assets'), { recursive: true, force: true })
await build({ configFile: false, logLevel: 'error', root: from, worker: { format: 'es' }, build: { outDir: out, emptyOutDir: false, copyPublicDir: false, target: 'esnext' } })
const list = async dir => (await readdir(dir, { recursive: true, withFileTypes: true })).filter(f => !f.isDirectory() && !f.name.startsWith('.') && !f.name.endsWith('~')).map(f => relative(dir, join(f.parentPath, f.name)))
const files = (await list(pub)).filter(f => !f.split(sep).some(p => p.startsWith('.'))), sum = { files: 0, written: 0, plain: 0, stored: 0 }, made = new Set(), next = files.values()
await Promise.all(Array.from({ length: 4 }, async () => {
  for (const f of next) {
    const a = join(pub, f), b = join(out, f), i = await stat(a), was = await stat(b).catch(() => null); if (!i.isFile()) continue; made.add(f); sum.files++; sum.plain += i.size
    if (was && Math.abs(was.mtimeMs - i.mtimeMs) < 2) { sum.stored += was.size; continue } // it carries the time of its source
    let d = await readFile(a); if (/\.(glb|bin|json|js|wasm)$/.test(f)) { const z = await zip(d, { level: 9 }); if (z.length < d.length * .9) d = z }
    await mkdir(join(b, '..'), { recursive: true }); await writeFile(b, d); await utimes(b, i.atime, i.mtime); sum.written++; sum.stored += d.length
  }
}))
let gone = 0; for (const d of ['tiles', 'basis']) for (const f of await list(join(out, d)).catch(() => [])) if (!made.has(join(d, f))) { await rm(join(out, d, f)); gone++ }
await writeFile(join(out, 'published.json'), JSON.stringify({ files: sum.files }))
console.log(`${out}: ${sum.files} files, ${sum.written} written, ${gone} removed; ${(sum.plain / 1e6).toFixed(0)} MB -> ${(sum.stored / 1e6).toFixed(0)} MB`)
