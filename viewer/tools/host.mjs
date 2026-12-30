// Shows a published city on this computer only, without vite or WSL. usage: node viewer/tools/host.mjs [FOLDER=dist] [PORT=5200] [--open]
import { createServer } from 'node:http'; import { createReadStream, existsSync, statSync } from 'node:fs'; import { extname, join, resolve, sep } from 'node:path'; import { fileURLToPath } from 'node:url'; import { exec } from 'node:child_process'
const open = process.argv.includes('--open'), [dir = fileURLToPath(new URL('../../dist', import.meta.url)), port = 5200] = process.argv.slice(2).filter(a => a !== '--open'), root = resolve(dir), url = `http://localhost:${port}/`
if (!existsSync(join(root, 'index.html')) && !existsSync(join(root, '_headers')) /* laid out for the web, web.mjs */) { console.error(`${root} holds no published city yet: node viewer/tools/publish.mjs dist`); process.exit(1) }
const TYPE = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml' }
const show = () => open && exec(process.platform === 'win32' ? `start "" "${url}"` : `${process.platform === 'darwin' ? 'open' : 'xdg-open'} "${url}"`)
createServer((q, r) => {
  let f, i; try { f = resolve(root, '.' + decodeURIComponent(new URL(q.url, url).pathname)); if (f !== root && !f.startsWith(root + sep)) throw 0; if (statSync(f).isDirectory()) f = join(f, 'index.html'); i = statSync(f) } catch { return r.writeHead(404).end() }
  const tag = `"${i.size}-${i.mtimeMs}"`, head = { ETag: tag, 'Cache-Control': 'no-cache', 'Content-Type': TYPE[extname(f)] ?? 'application/octet-stream' }   // asked again each time, so a newly published city shows at once
  if (q.headers['if-none-match'] === tag) return r.writeHead(304, head).end()
  r.writeHead(200, { ...head, 'Content-Length': i.size }); if (q.method === 'HEAD') return r.end(); createReadStream(f).on('error', () => r.destroy()).pipe(r)
}).on('error', e => { if (e.code !== 'EADDRINUSE') throw e; console.log('It is running already.'); show(); setTimeout(() => process.exit(), 1500) })
  .listen(port, '127.0.0.1', () => { console.log(`Vancouver is open at ${url}\nClose this window to stop it.`); show() })
