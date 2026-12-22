// A viewer of any folder on a port of its own, gone when the script ends: serve('data/work/P1/base') -> { url, close }
import { createServer } from 'vite'
import { fileURLToPath } from 'node:url'; import { resolve } from 'node:path'
const top = fileURLToPath(new URL('../..', import.meta.url))
export async function serve(root = 'viewer') {
  const s = await createServer({ root: resolve(top, root), configFile: false, logLevel: 'error', cacheDir: resolve(top, 'data/work/tmp/vite', root.replaceAll('/', '_')), server: { port: 5300 + Math.floor(Math.random() * 600), hmr: false, watch: null, fs: { strict: false } } })
  await s.listen(); return { url: s.resolvedUrls.local[0], close: () => s.close() }
}
export const VIEWS = { harbour: [491250, 5460700, 520, 180, -24], towers: [491250, 5459250, 90, 150, -8], street: [491120, 5459050, 45, 135, -12], creek: [491600, 5458300, 60, 330, -10], place: [492000, 5459800, 80, 215, -8], spit: [485000, 5456600, 90, 100, -14], south: [492700, 5450000, 900, 0, -22], commercial: [494900, 5456400, 110, 15, -22], houses: [494000, 5453000, 95, 300, -10], whole: [484500, 5455500, 1600, 95, -22] }
