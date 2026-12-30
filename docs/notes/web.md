# The city on the web

Since 25 December 2026: https://apps.matteob.dev/projects/vancouver-in-browser/

- **How:** a Cloudflare Worker named `vancouver-in-browser` that holds files only (`viewer/wrangler.jsonc`); no script of ours runs there. Requests and downloads of such files are free and unlimited. It has 25,700 files, 1.8 GB, none over 1.3 MB. Limits of Cloudflare: 25 MB a file, 100,000 files on the paid plan, 20,000 on the free one. On the free plan the tiles would have to be shared out over two Workers.
- **To put up a new state:** `node viewer/tools/publish.mjs dist` as always, look at it, then `cd viewer && npm run deploy`. That runs `tools/web.mjs` (15 s) and `wrangler deploy`. Only files Cloudflare does not have yet are sent. On 26 December 2026, after the whole region was built again: 7,568 of 25,656 files, about a minute.
- **To go back:** `cd viewer && npx wrangler deployments list` shows the versions, `npx wrangler rollback <version>` puts an older one up. 24b72e20 is the city of 25 December, 8dbd7b13 that of 26 December; 7099ff02 (29 December) is the same city, put up again after the pull from GitHub.
- **Not ours:** in a browser the page also loads `static.cloudflareinsights.com/beacon.min.js`. Cloudflare adds that itself (Web Analytics, a setting of the domain); it is not in `index.html`.
- **What `web.mjs` does:** it links the tiles of `dist` into `data/work/web/projects/vancouver-in-browser/tiles/<state>/` (no copy, no extra space) and builds the page once more with that address in place of `/tiles/` and `/basis/`. `<state>` is made from the names, sizes and times of the files. So browsers may keep tiles for a year, and an old page never gets a new tile. A page that was open while a new state went up has to be loaded again.
- **In the viewer nothing changes:** go on writing `/tiles/...` and `/basis/...` as plain strings. `web.mjs` stops if one is left over.
- **To look at it here first:** `node viewer/tools/host.mjs data/work/web 5400`, then http://localhost:5400/projects/vancouver-in-browser/
- **To test the real one:** `node viewer/tools/visit.mjs [--browser edge]`: a first visit, five places, a second visit; seconds, megabytes, files that failed, errors, pictures in `data/work/tmp/visit`.
- **The two sentences of TransLink** must stay at the top of the credits here too, and the credits must stay reachable from the page.
