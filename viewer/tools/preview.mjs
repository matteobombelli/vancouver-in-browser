// The page as it is in viewer/src now, built as for visitors, with the tiles of a published copy: no WSL, no dev server. usage: node viewer/tools/preview.mjs OUT [DIST=dist]      then: node viewer/tools/host.mjs OUT PORT
// OUT gets the page and links to DIST's tiles (nothing is copied). Run it again after a change, a few seconds; the server need not be started again.
import { build } from 'vite'
import { existsSync } from 'node:fs'; import { mkdir, rm, symlink } from 'node:fs/promises'; import { join, resolve } from 'node:path'; import { fileURLToPath } from 'node:url'
const [to, dist = fileURLToPath(new URL('../../dist', import.meta.url))] = process.argv.slice(2); if (!to) { console.error('usage: node viewer/tools/preview.mjs OUT [DIST]'); process.exit(1) }
const out = resolve(to); await mkdir(out, { recursive: true }); for (const d of ['tiles', 'basis']) if (!existsSync(join(out, d))) await symlink(join(resolve(dist), d), join(out, d), 'junction')
await rm(join(out, 'assets'), { recursive: true, force: true })
await build({ configFile: false, logLevel: 'error', root: fileURLToPath(new URL('..', import.meta.url)), worker: { format: 'es' }, build: { outDir: out, emptyOutDir: false, copyPublicDir: false, target: 'esnext' } }); console.log(out)
