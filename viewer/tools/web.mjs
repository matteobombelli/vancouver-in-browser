// Lays the published city out for the web, under the path it has there. usage: node viewer/tools/web.mjs [FROM=dist] [TO=data/work/web]      then: cd viewer && npx wrangler deploy (npm run deploy does both)
// FROM is a folder made by publish.mjs: its tiles are taken as they are (linked, not copied), the page is built again with its new address. To look at it first: node viewer/tools/host.mjs data/work/web 5400, then http://localhost:5400/projects/vancouver-in-browser/
// The tiles lie in a folder named after their state, so browsers may keep them for good and never mix an old city with a new one. Cloudflare knows files by their contents: unchanged ones are not sent again.
import { build } from 'vite'
import { createHash } from 'node:crypto'; import { existsSync } from 'node:fs'; import { link, mkdir, readFile, readdir, rm, stat, writeFile } from 'node:fs/promises'; import { dirname, join, relative, resolve, sep } from 'node:path'; import { fileURLToPath } from 'node:url'
export const BASE = '/projects/vancouver-in-browser/'
const top = fileURLToPath(new URL('../..', import.meta.url)), [a = 'dist', b = 'data/work/web'] = process.argv.slice(2), from = resolve(top, a), out = resolve(top, b), at = join(out, ...BASE.split('/').filter(Boolean)), MARK = '_headers'
if (!existsSync(join(from, 'published.json'))) { console.error(`${from} holds no published city: node viewer/tools/publish.mjs dist`); process.exit(1) }
if ((await readdir(out).catch(() => [])).some(f => f !== MARK && f !== 'projects')) { console.error(`${out} holds other files: choose an empty folder`); process.exit(1) }

const list = async d => (await readdir(d, { recursive: true, withFileTypes: true })).filter(f => f.isFile() && !f.name.startsWith('.') && f.name !== 'README.md').map(f => join(f.parentPath, f.name)), files = [...await list(join(from, 'tiles')), ...await list(join(from, 'basis'))].sort()
const hash = createHash('sha256'); let bytes = 0; const sizes = new Array(files.length)
for (let i = 0; i < files.length; i += 256) (await Promise.all(files.slice(i, i + 256).map(f => stat(f)))).forEach((s, k) => sizes[i + k] = s)
files.forEach((f, i) => { bytes += sizes[i].size; hash.update(`${relative(from, f).split(sep).join('/')} ${sizes[i].size} ${Math.round(sizes[i].mtimeMs)}\n`) })
const state = hash.digest('hex').slice(0, 10)

// The viewer asks for '/tiles/...' and '/basis/...'. Here these become the address on the web, in the page and in its workers.
const moved = () => ({ name: 'moved', enforce: 'pre', transform: (code, id) => /[\\/]src[\\/].*\.ts(\?|$)/.test(id) ? { code: code.replace(/(['"`])\/(tiles|basis)\//g, `$1${BASE}$2/${state}/`).replaceAll('${import.meta.env.BASE_URL}tiles/', `${BASE}tiles/${state}/`), map: null } : null })
await rm(out, { recursive: true, force: true }); await mkdir(at, { recursive: true })
await build({ configFile: false, logLevel: 'error', root: join(top, 'viewer'), base: BASE, plugins: [moved()], worker: { format: 'es', plugins: () => [moved()] }, build: { outDir: at, emptyOutDir: false, copyPublicDir: false, target: 'esnext' } })
for (const f of await list(at)) if (/\.(js|html)$/.test(f) && /["'`(=]\/(tiles|basis|assets)\//.test(await readFile(f, 'utf8'))) { console.error(`${f} still asks for files at the top of the host`); process.exit(1) }

const place = f => { const [kind, ...rest] = relative(from, f).split(sep); return join(at, kind, state, ...rest) }
for (const d of new Set(files.map(f => dirname(place(f))))) await mkdir(d, { recursive: true })
for (let i = 0; i < files.length; i += 64) await Promise.all(files.slice(i, i + 64).map(f => link(f, place(f))))
await writeFile(join(out, MARK), ['assets', 'tiles', 'basis'].map(d => `${BASE}${d}/*\n  Cache-Control: public, max-age=31536000, immutable\n`).join(''))
const all = await list(out); console.log(`${out}: ${all.length} files, tiles ${state}, ${(bytes / 1e6).toFixed(0)} MB; largest ${(Math.max(...sizes.map(s => s.size)) / 1e6).toFixed(1)} MB`)
