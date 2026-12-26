// A viewer of any folder on a port of its own, gone when the script ends: serve('data/work/P1/base') -> { url, close }
import { createServer } from 'vite'
import { createReadStream, statSync } from 'node:fs'; import { fileURLToPath } from 'node:url'; import { resolve } from 'node:path'
const top = fileURLToPath(new URL('../..', import.meta.url))
// Vite lists the public files once, at its start: a tile published while the script waits for its turn would come back as index.html. So tiles are read from the disk, and a missing one is a 404
const TYPE = { json: 'application/json', webp: 'image/webp', png: 'image/png', jpg: 'image/jpeg', js: 'text/javascript', wasm: 'application/wasm' }
const from = dir => (req, res, next) => {
  const u = decodeURIComponent(req.url.split('?')[0]); if (!/^\/(tiles|basis)\//.test(u) || u.includes('..')) return next()
  const f = resolve(dir, 'public', u.slice(1)); let size, tag; try { const i = statSync(f); if (!i.isFile()) throw 0; size = i.size; tag = `"${size}-${i.mtimeMs}"` } catch { res.statusCode = 404; return res.end() }
  res.setHeader('ETag', tag); res.setHeader('Cache-Control', 'no-cache'); if (req.headers['if-none-match'] === tag) { res.statusCode = 304; return res.end() }
  res.setHeader('Content-Type', TYPE[f.split('.').pop()] ?? 'application/octet-stream'); res.setHeader('Content-Length', size); createReadStream(f).on('error', () => res.destroy()).pipe(res)
}
export const tiles = dir => ({ name: 'tiles', configureServer(s) { s.middlewares.use(from(dir)) }, configurePreviewServer(s) { s.middlewares.use(from(dir)) } })
/** With VAN_URL set (http://localhost:5199/) that server is used: where the tiles lie in WSL and the browser runs in Windows. */
export async function serve(root = 'viewer') {
  if (process.env.VAN_URL) return { url: process.env.VAN_URL, close: async () => {} }
  const s = await createServer({ root: resolve(top, root), configFile: false, plugins: [tiles(resolve(top, root))], logLevel: 'error', cacheDir: resolve(top, 'data/work/tmp/vite', root.replace(/[\\/:]/g, '_')), server: { port: 5300 + Math.floor(Math.random() * 600), hmr: false, watch: null, fs: { strict: false } } })
  await s.listen(); return { url: s.resolvedUrls.local[0], close: () => s.close() }
}
export const VIEWS = { harbour: [491250, 5460700, 520, 180, -24], towers: [491250, 5459250, 90, 150, -8], street: [491120, 5459050, 45, 135, -12], creek: [491600, 5458300, 60, 330, -10], place: [492000, 5459800, 80, 215, -8], spit: [485000, 5456600, 90, 100, -14], south: [492700, 5450000, 900, 0, -22], commercial: [494900, 5456400, 110, 15, -22], houses: [494000, 5453000, 95, 300, -10], whole: [484500, 5455500, 1600, 95, -22] }
