import { Frustum, Group, Matrix4, Mesh, Vector3, type BufferAttribute, type BufferGeometry, type Camera, type Material, type Object3D, type PerspectiveCamera } from 'three'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import type { Ctx } from './types'
import { share } from './day'
import { bundle, unbundle } from './bundle'
import { fade, kind } from './fade'
import { around, hidden, sees, watch } from './hidden'
import { quality } from './quality'
import { build } from './warm'
// Streams /tiles/<layer>/tileset.json (written by pipeline/common/tiles.py). How it works:
// - The region is cut into BLOCKS of 6 km, each with a list of its own (block_E_N.json) that is fetched when the camera comes within its longest range. A block that is wholly out of range,
//   or so far off that nothing but its coarsest file shows, is dealt with as one: so a frame costs the same however large the region is.
// - The tree is cut into CELLS, its smallest pieces (500 m leaves). Each cell has a path of files that show it, coarse to fine, and picks one by distance alone.
//   A file that covers several cells draws only those that picked it, as runs of its index buffer: so detail ends at its range, not at the edge of a 1500 m tile.
// - A cell changes level only when the new file is ready, and the two cross-fade (core/fade.ts). Out of sight it changes at once.
// - Downloads, all layers together: the coarsest file of everything in view first, then what is wanted, near before far; along the flight a second ahead.
//   When all of that has been there for a while: what lies behind the camera.
type Box = [number, number, number, number, number, number] // x0 y0 z0 x1 y1 z1
export interface Cell { box: Box; name: string; path: File[]; reach: number; shown?: File; old?: File; fade?: Fade; seen: boolean; hold: number }
export interface Fade { from: number; at: number; slot: number }
interface Sheet { mesh: Mesh; base: Material; starts?: Uint32Array; runs: Mesh[] }
interface File { layer: Layer; uri: string; /** its name for core/hidden.ts */ key: string; box: Box; range: number; split: boolean; cells: Cell[]; state: 'away' | 'coming' | 'here' | 'failed'; tile: any; scene?: Object3D; sheets: Sheet[]; bytes: number; extra: number; used: number; d: number; ahead: number; stamp: number; score: number; tries: number }
/** `list`: its own file of names, not fetched yet. `far`: the one file that shows all of it from afar. calm: it is that far off, and all of it shows this file, or nothing. */
interface Block { box: Box; reach: number; cells: Cell[]; list?: string; far?: File; calm: boolean; seen?: boolean }
interface Layer { name: string; files: File[]; cells: Cell[]; blocks: Block[]; lists: number; wanted: Set<File>; now: number; on: boolean; prepare?: (scene: Object3D, uri: string) => Iterator<unknown>; install(f: File, scene: Object3D): void; drop(f: File): void; dirty(): void }
const MOST = .85 * 2 ** 30, LEAST = .65 * 2 ** 30, AT_ONCE = 12, FADE = 350, LATER = 1e7, EARLY = 1500 // bytes kept, all layers together; downloads side by side; ms; -; metres before its range at which a block's list is fetched
const layers: Layer[] = [], here = new Set<File>(), arrived: { f: File; scene: Object3D; work?: Iterator<unknown> }[] = [], loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
let total = 0, active = 0, parsing = 0, calm = 0, settled = false, pumped = -1, stamp = 0
MeshoptDecoder.useWorkers?.(2) // unpacking off the main thread
const flat = (b: Box, p: Vector3) => { const x = Math.max(b[0] - p.x, 0, p.x - b[3]), y = Math.max(b[1] - p.y, 0, p.y - b[4]), z = Math.max(b[2] - p.z, 0, p.z - b[5]); return Math.sqrt(x * x + y * y + z * z) }
/** True while something in view is still missing its coarsest shape: until then there is no picture worth showing. */
export const bare = () => layers.some(l => { if (!l.on || l.lists) return true; for (const f of l.wanted) if (f.score < 1e5) return true; return false })
/** Calls f(uri) for every file of a layer: those known by now, and the others as the lists of their blocks come. */
export function names(layer: string, f: (uri: string) => void) { for (const l of layers) if (l.name === layer) for (const x of l.files) f(x.uri); told.push({ layer, f }) }
const told: { layer: string; f: (uri: string) => void }[] = []
/** The land there is: its west, north, east and south edge in the world, once the terrain's list has come. */
export function land() { let b: number[] | undefined; for (const l of layers) if (l.name === 'terrain') for (const { box: k } of l.blocks) b = b ? [Math.min(b[0], k[0]), Math.min(b[1], k[2]), Math.max(b[2], k[3]), Math.max(b[3], k[5])] : [k[0], k[2], k[3], k[5]]; return b }
/** The highest ground within `side` metres of the straight way from one place to another. */
export function crest(x0: number, z0: number, x1: number, z1: number, side = 300) {
  const X = x1 - x0, Z = z1 - z0; let top = 0
  for (const l of layers) if (l.name === 'terrain') for (const { box: b } of l.cells) if (b[4] > top) {
    const x = (b[0] + b[3]) / 2, z = (b[2] + b[5]) / 2, t = Math.min(Math.max(((x - x0) * X + (z - z0) * Z) / (X * X + Z * Z || 1), 0), 1)
    if (Math.max(Math.abs(x0 + X * t - x) - (b[3] - b[0]) / 2, Math.abs(z0 + Z * t - z) - (b[5] - b[2]) / 2) < side) top = b[4]
  }
  return top
}
/** Of the files wanted for what is in view now: how many are here (or cannot be had), and how many there are. */
export function streamed(): [here: number, all: number] { let here = 0, all = 0; for (const l of layers) for (const f of l.wanted) if (f.score < LATER) { all++; if (f.state === 'here' || f.state === 'failed') here++ } return [here, all] }
let saw: (() => void) | undefined
/** Kept when, for the first time, nothing in view lacks its coarsest shape: what the first picture does not need waits for it. */
export const seen = new Promise<void>(ok => { saw = ok })
/** Once a frame: unpack what has come, start the next downloads, forget what is long unused. */
function pump(ctx: Ctx) {
  const frame = ctx.renderer.info.render.frame; if (frame === pumped) return; pumped = frame
  const t0 = performance.now(); let bytes = 0; if (saw && !bare()) { saw(); saw = undefined }
  while (arrived.length && (!bytes || performance.now() - t0 < (settled ? 2 : 12) && bytes < (settled ? 1.5e6 : 2e7))) {
    const next = arrived[0], { f, scene } = next
    if (next.work ??= f.layer.prepare?.(scene, f.uri)) { // long work, in steps: a little each frame
      let done = true; try { while (!(done = !!next.work.next().done) && performance.now() - t0 < (settled ? 2 : 12)); } catch (e) { console.error('tile broken', f.layer.name, f.uri, String(e)) }
      if (!done) break
    }
    arrived.shift(); parsing--; f.layer.install(f, scene); f.state = 'here'; here.add(f); total += f.bytes; bytes += f.bytes || 1
  }
  let first: File | undefined, need = false
  const pick = () => { first = undefined; for (const l of layers) for (const f of l.wanted) { if (f.score < LATER) need = true; if (f.state === 'away' && (!first || f.score < first.score)) first = f } }
  for (pick(); first && active < AT_ONCE && parsing < 24 && (first.score < LATER || t0 - calm > 2000); pick()) fetchFile(first)
  if (need || active || parsing) { if (need) calm = t0 } else if (!saw) settled = true // not before the first frames, when nobody has asked for anything yet
  if (total > MOST) for (const f of [...here].filter(f => f.used < f.layer.now).sort((a, b) => a.used - b.used)) { if (total < LEAST) break; here.delete(f); total -= f.bytes + f.extra; f.layer.drop(f); f.state = 'away'; f.bytes = f.extra = 0 }
}
async function fetchFile(f: File) {
  const url = `/tiles/${f.layer.name}/${f.uri}`; f.state = 'coming'; active++
  try {
    let b: ArrayBuffer; try { const r = await fetch(url, { priority: 'low' /* what a layer waits for at its start (lists, pictures) goes first; the order among tiles is ours */ }); if (!r.ok) throw new Error(String(r.status)); b = await r.arrayBuffer() } finally { active-- }
    parsing++; try { arrived.push({ f, scene: (await loader.parseAsync(b, '')).scene }) } catch (e) { parsing--; throw e }
  } catch (e) { f.state = ++f.tries < 3 ? 'away' : 'failed'; if (f.state === 'failed') { console.error('tile failed', f.layer.name, url, e); f.layer.dirty() } }
}
/** Sorts a mesh's triangles by cell, so that cells can be drawn one by one. The pack may have done so: extras.cells = { leaf name: [first index, count] }. */
function slice(mesh: Mesh, cells: Cell[], named: Record<string, [number, number]> | undefined) {
  const n = cells.length, starts = new Uint32Array(n * 2), g = mesh.geometry, ix = g.index!, p = g.attributes.position as BufferAttribute
  if (named) { cells.forEach((c, i) => starts.set(named[c.name] ?? [0, 0], i * 2)); return starts }
  const v = new Vector3(), at = (i: number, k: 0 | 2) => k ? p.getZ(i) : p.getX(i), m = mesh.matrixWorld.elements, T = ix.count / 3, mine = new Uint16Array(T), count = new Uint32Array(n + 1)
  const mid = cells.map(c => [(c.box[0] + c.box[3]) / 2, (c.box[2] + c.box[5]) / 2])
  for (let t = 0, last = 0; t < T; t++) { // the packs only scale and move
    const a = ix.getX(t * 3), b = ix.getX(t * 3 + 1), c = ix.getX(t * 3 + 2); v.set((at(a, 0) + at(b, 0) + at(c, 0)) / 3 * m[0] + m[12], 0, (at(a, 2) + at(b, 2) + at(c, 2)) / 3 * m[10] + m[14])
    const far = (i: number) => Math.max(Math.abs(mid[i][0] - v.x), Math.abs(mid[i][1] - v.z))
    let best = last, d = far(last); if (d > 240) for (let i = 0; i < n; i++) { const e = far(i); if (e < d) { d = e; best = i } }
    mine[t] = last = best; count[best + 1]++
  }
  for (let i = 0; i < n; i++) { count[i + 1] += count[i]; starts[i * 2] = count[i] * 3; starts[i * 2 + 1] = (count[i + 1] - count[i]) * 3 }
  const old = ix.array, sorted = old.slice(), next = count.slice()
  for (let t = 0; t < T; t++) { const o = next[mine[t]]++ * 3; sorted[o] = old[t * 3]; sorted[o + 1] = old[t * 3 + 1]; sorted[o + 2] = old[t * 3 + 2] }
  old.set(sorted); return starts
}
const events = () => { const map = new Map<string, Set<(e: any) => void>>(); return { on: (k: string, f: (e: any) => void) => { map.has(k) || map.set(k, new Set()); map.get(k)!.add(f) }, off: (k: string, f: (e: any) => void) => { map.get(k)?.delete(f) }, fire: (type: string, e: object) => { for (const f of map.get(type) ?? []) f({ type, ...e }) } } }
export type Tiles = ReturnType<typeof streamTiles>['tiles']
/** Stream /tiles/<name>/tileset.json. `material` replaces the material of every mesh in it; `uri` ends in <lod>/<tile name>.glb. The tile's own materials are disposed with it, so dispose per-tile textures on 'dispose-model'.
 *  `prepare(scene, uri)`: work on a tile's shapes before it is shown, as a generator: yield every millisecond or less, and it is spread over frames.
 *  1 m of geometricError = 130 m of range at the usual errorTarget of 6, on every screen. `prime`: for a layer first seen in mid-flight (it has no far version): one of its tiles is fetched at the start, so core/warm.ts can get its shader ready; not for materials that load textures per tile. */
export function streamTiles(ctx: Ctx, name: string, material: (m: Mesh, uri: string) => Material, errorTarget = 6, prime = false, prepare?: Layer['prepare']) {
  const ev = events(), group = new Group() as Group & { tilesRenderer: unknown }, eyes: Camera[] = [], prepared = new Map<string, Promise<unknown>>(), stats = { queued: 0, downloading: 0, parsing: 0 }
  const lens = () => Math.tan(ctx.camera.fov * Math.PI / 360), usual = lens()
  let state: 'list' | 'prime' | 'on' = 'list', dirty = true, waiting = 0, fading = false, fades: Fade[] = [], last = 0
  const layer: Layer = { name, files: [], cells: [], blocks: [], lists: 0, wanted: new Set(), now: 0, on: false, prepare, install, drop, dirty: () => { dirty = true } }; layers.push(layer)
  const tiles = {
    group, cells: layer.cells, /** Goes up whenever some leaf shows something else, or fades. */ version: 0, /** Something else stands there until a leaf's own level has come: no coarser one is fetched first. */ standIn: false, rootURL: `/tiles/${name}/tileset.json`, stats, addEventListener: ev.on, removeEventListener: ev.off, setResolution() {}, setCamera(c: Camera) { if (c !== ctx.camera && !eyes.includes(c)) { eyes.push(c); dirty = true } },
    /** f(scene, tile) for every tile that is loaded, drawn or not (behind the camera, say); tile.content.uri starts with its level, 0/ = the finest. */
    forEachLoadedModel(f: (scene: Object3D, tile: { content: { uri: string } }) => void) { for (const x of layer.files) if (x.scene) f(x.scene, x.tile) },
    /** Tell the store about memory a tile holds besides its geometry. */
    resourceTracker: { track(tile: any, _key: unknown, { bytes }: { bytes: number }) { const f = tile.file as File; f.extra += bytes; total += bytes } },
  }
  group.name = name; group.tilesRenderer = tiles; ctx.scene.add(group)

  // ---- the tree -> cells and files ----
  const range = (n: any) => n.geometricError * 450 / usual / errorTarget
  const boxOf = (n: any): Box => { const b = n.boundingVolume.box; return [b[0] - b[3], b[1] - b[7], b[2] - b[11], b[0] + b[3], b[1] + b[7], b[2] + b[11]] }
  const file = (n: any): File => { const f: File = { layer, uri: n.content.uri, key: `${name}/${n.content.uri}`, box: boxOf(n), range: range(n), split: name === 'terrain' || !!n.extras?.cells, cells: [], state: 'away', tile: { content: n.content }, sheets: [], bytes: 0, extra: 0, used: 0, d: 0, ahead: 0, stamp: -1, score: 0, tries: 0 }; f.tile.file = f; layer.files.push(f); for (const t of told) if (t.layer === name) t.f(f.uri); return f }
  function walk(b: Block, n: any, reach: number, path: File[]) {
    const kids = n.children ?? [], own = n.content?.uri && file(n), swap = own && n.refine !== 'ADD' && kids.length
    if (swap) return kids.forEach((k: any) => walk(b, k, reach, [...path, own])) // the children take over from it
    if (own) { const c: Cell = { box: own.box, name: own.uri.match(/([^/]+)\.\w+$/)![1], path: [...path, own], reach, seen: false, hold: 0 }; layer.cells.push(c); b.cells.push(c); for (const f of c.path) f.cells.push(c) }
    kids.forEach((k: any) => walk(b, k, Math.min(reach, range(n)), path)) // they come on top of it
  }
  /** A child of the root: a block whose list is a file of its own, or all of it. */
  function block(n: any) {
    const b: Block = { box: boxOf(n), reach: Infinity, cells: [], calm: false }; layer.blocks.push(b)
    if (n.content?.uri.endsWith('.json')) { b.list = n.content.uri; b.reach = range(n); b.calm = true } else { walk(b, n, Infinity, []); if (n.content) b.far = b.cells[0].path[0] }
    return b
  }
  const json = (file: string) => fetch(`/tiles/${name}/${file}`).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.json() }), listed = (tileset: unknown) => ev.fire('load-root-tileset', { tileset, url: tiles.rootURL })
  async function open(b: Block) {
    const file = b.list!; b.list = undefined; layer.lists++
    try { const t = await json(file); for (const k of t.root.children) walk(b, k, b.reach, []); b.calm = false; dirty = true; listed(t) } catch (e) { console.error('tile list failed', name, file, e); setTimeout(() => { b.list = file; dirty = true }, 5000) } finally { layer.lists-- }
  }
  json('tileset.json').then(async t => {
    for (const k of t.root.children) block(k)
    listed(t); const at = ctx.camera.position, away = (b: Block) => flat(b.box, at), nearest = [...layer.blocks].sort((a, b) => away(a) - away(b))
    await Promise.all(nearest.filter((b, i) => b.list && (prime && !i || away(b) < b.reach + EARLY)).map(open))
    if (prime && nearest[0]?.cells.length) {
      state = 'prime'; const f = nearest[0].cells[0].path[0], { scene } = await loader.loadAsync(`/tiles/${name}/${f.uri}`), found: Mesh[] = []; scene.traverse(o => { if ((o as Mesh).isMesh) found.push(o as Mesh) })
      if (prepare) for (const w = prepare(scene, f.uri); !w.next().done;);
      for (const o of found) { (o.material as Material).dispose(); o.material = share(material(o, f.uri)); o.receiveShadow = true; o.visible = false; o.userData.prime = true; ctx.scene.add(o) }
    }
  }).catch(e => { console.error('tile list failed', name, e); ev.fire('load-error', { url: tiles.rootURL, error: e }) }).finally(() => { state = 'on'; layer.on = dirty = true })

  // ---- files come and go ----
  function install(f: File, scene: Object3D) {
    const found: Mesh[] = []; scene.updateMatrixWorld(true); scene.traverse(o => { o.matrixAutoUpdate = false; if ((o as Mesh).isMesh) found.push(o as Mesh) }); f.scene = scene; f.bytes = 0
    scene.updateMatrixWorld = () => {} // a tile never moves
    for (const mesh of found) {
      const named = mesh.userData.cells ?? mesh.parent?.userData.cells, starts = f.cells.length > 1 ? slice(mesh, f.cells, named) : undefined
      ;(mesh.material as Material).dispose(); const base = mesh.material = share(material(mesh, f.uri)); mesh.receiveShadow = true; f.sheets.push({ mesh, base, starts, runs: [] })
    }
    ev.fire('load-model', { scene, tile: f.tile, url: `/tiles/${name}/${f.uri}` })
    const wait: Promise<unknown>[] = []
    for (const { mesh, base } of f.sheets) {
      const g = mesh.geometry as BufferGeometry; for (const a of [...Object.values(g.attributes), g.index]) if (a) f.bytes += ((a as any).data ?? a).array.byteLength
      join(f, mesh, base)
      // the first of each kind of material stays away until its shader is built in the background; otherwise the flight stalls for 150 ms
      const key = kind(base); if (!prepared.has(key)) prepared.set(key, build(ctx, mesh).then(() => { prepared.set(key, Promise.resolve(0)) }))
      wait.push(prepared.get(key)!)
    }
    dirty = true; waiting++; f.used = Infinity // not to be dropped while it waits
    Promise.all(wait).then(() => { waiting--; f.used = layer.now; f.tile.ready = true; dirty = true })
  }
  const join = (f: File, o: Mesh, base: Material) => bundle(ctx, o, f.scene, base.userData.own && kind(base))
  function drop(f: File) {
    for (const s of f.sheets) { unbundle(s.mesh); for (const r of s.runs) { unbundle(r); r.removeFromParent(); r.geometry.dispose() } }
    f.scene!.removeFromParent(); ev.fire('dispose-model', { scene: f.scene, tile: f.tile, url: `/tiles/${name}/${f.uri}` })
    for (const s of f.sheets) s.mesh.geometry.dispose()
    f.scene = undefined; f.sheets = []; f.tile.ready = false; for (const c of f.cells) { if (c.shown === f) c.shown = undefined; if (c.old === f) c.old = undefined }
  }

  // ---- who shows what ----
  // The cells are chosen anew for every 1.5 m or degree the camera moves, for a picture that much larger; what is outside the real one is left out by core/bundle.ts
  const SLACK = 1.5, moved = watch(ctx, SLACK, 1)
  const view = new Frustum(), lights: Frustum[] = [], m = new Matrix4(), p = new Vector3(), ahead = new Vector3(), before = new Vector3(), speed = new Vector3(), ready = (f: File) => f.tile.ready === true
  const measure = (f: File) => { if (f.stamp !== stamp) { f.stamp = stamp; f.d = flat(f.box, p); f.ahead = speed.lengthSq() > 25 ? flat(f.box, ahead) : f.d } return f }
  /** What decides whether a cell goes past level i: the place of the next file, or of this one if its triangles are not sorted by leaf (then all its cells go together). */
  const near = (c: Cell, i: number) => measure(c.path[i].split ? c.path[i + 1] : c.path[i])
  /** Behind other blocks? Asked per leaf nearby, farther off per source tile. */
  const hides = (c: Cell, d: number) => { const f = d > 1500 ? c.path.find(f => f.cells.length <= 9) : undefined; return f ? hidden(ctx, f.key, f.box) : hidden(ctx, c.path[c.path.length - 1].key, c.box) }
  function choose(now: number) {
    layer.wanted.clear(); stamp++; layer.now = now; const k = reach * usual / lens(); let slot: Fade | undefined, missing = 0
    const want = (f: File, score: number) => { f.used = now; if (f.state === 'here' || f.state === 'failed') return; f.score = layer.wanted.has(f) ? Math.min(f.score, score) : score; layer.wanted.add(f) }
    const moves = speed.lengthSq() > 25
    for (const b of layer.blocks) {
      const d = moves ? Math.min(flat(b.box, p), flat(b.box, ahead)) : flat(b.box, p), out = d > (b.far ? b.far.range : b.reach) * k * 1.06 + 5
      if (b.list && d < b.reach * k + EARLY) open(b)
      if (out && b.calm) {
        if (!b.far) continue
        const inView = sees(view, b.box), seen = inView && !hidden(ctx, b.far.key, b.box) || lights.some(l => sees(l, b.box)); b.far.used = now
        if (seen !== b.seen) { b.seen = seen; for (const c of b.cells) c.seen = seen }
        if (b.cells[0].shown || !inView) continue // or it has yet to come
      }
      for (const c of b.cells) one(c)
      b.seen = undefined; b.calm = out && b.cells.every(c => c.shown === b.cells[0].shown && (!c.shown || c.shown === b.far) && !c.fade && !c.old)
    }
    function one(c: Cell) {
      const [root] = c.path, d = measure(root).d, limit = c.reach * k, R = c.shown ? limit * 1.05 + 5 : limit
      if (d > R && !(root.ahead < limit)) { if (c.shown || c.old) { if (c.seen && c.shown && !c.fade) turn(c, undefined); else if (!c.fade || !c.seen) { c.shown = c.old = c.fade = undefined } } c.seen = c.seen && !!c.fade; return }
      let i = 0, j = 0 // the level for here and the one for a second from now; leaving a level takes a little more than entering it
      const level = c.shown ? c.path.indexOf(c.shown) : -1
      while (i + 1 < c.path.length && near(c, i).d < c.path[i].range * k * (level > i ? 1.06 : 1)) i++
      while (j + 1 < c.path.length && near(c, j).ahead < c.path[j].range * k) j++
      const inView = sees(view, c.box), covered = inView && hides(c, d), seen = inView && !covered || lights.some(l => sees(l, c.box)), goal = c.path[i], got = c.shown; c.seen = seen
      if (seen || covered) {
        if (!got && i > 0 && !tiles.standIn && !c.path.some(ready)) want(root, root.d) // something coarse first
        want(goal, 1e5 + goal.d + (inView && !covered ? 0 : 3e4)); if (!ready(goal) && goal.state !== 'failed') missing++
        if (j > i) want(c.path[j], 2e5 + c.path[j].ahead)
      } else { if (goal.d < 300) want(goal, LATER + goal.d); if (root.d < 3000) want(root, LATER + 1e5 + root.d); if (root.state === 'here') root.used = now }
      const best = d > R ? undefined : ready(goal) ? goal : got && ready(got) ? got : c.path.slice(0, i).reverse().find(ready) ?? c.path.slice(i + 1).find(ready)
      if (best) best.used = now; if (c.old) c.old.used = now
      if (best !== got) { if (seen && settled) { if (!c.fade) turn(c, best) } else { c.shown = best; c.old = c.fade = undefined } }
    }
    function turn(c: Cell, to: File | undefined) {
      if (!slot) { const used = new Set(fades.map(f => f.slot)); let s = 0; while (used.has(s)) s++; slot = { from: now, at: 0, slot: s }; if (s < 4) fades.push(slot); else slot.at = 1 }
      c.old = c.shown; c.shown = to; c.fade = slot.at < 1 ? slot : undefined; if (!c.fade) c.old = undefined
    }
    return missing
  }
  const sphere = new Vector3(), inverse = new Matrix4()
  function draw(f: File) {
    let any = false
    for (const s of f.sheets) {
      let n = 0, from = 0, to = -1, mode: Fade | undefined, out = false; const list = f.cells, box: Box = [0, 0, 0, 0, 0, 0]
      const put = () => {
        if (to < from) return
        let o = n ? s.runs[n - 1] : s.mesh
        if (!o) { const g = s.mesh.geometry.clone(); g.index = s.mesh.geometry.index; for (const k in s.mesh.geometry.attributes) g.attributes[k] = s.mesh.geometry.attributes[k]; o = new Mesh(g, s.base); o.matrixAutoUpdate = false; o.matrix.copy(s.mesh.matrix); s.runs.push(o); s.mesh.parent!.add(o); o.updateMatrixWorld(true); o.receiveShadow = s.mesh.receiveShadow; o.renderOrder = s.mesh.renderOrder; join(f, o, s.base) }
        if (n) o.castShadow = s.mesh.castShadow
        o.visible = true; fade(o, mode?.at, out)
        if (s.starts) {
          const a = s.starts[from * 2], b = s.starts[to * 2] + s.starts[to * 2 + 1], g = o.geometry; if (g.drawRange.start !== a || g.drawRange.count !== b - a) {
            g.setDrawRange(a, b - a); if (!g.boundingSphere) g.computeBoundingSphere()
            inverse.copy(o.matrixWorld).invert(); g.boundingSphere!.center.copy(sphere.set((box[0] + box[3]) / 2, (box[1] + box[4]) / 2, (box[2] + box[5]) / 2)).applyMatrix4(inverse); g.boundingSphere!.radius = Math.hypot(box[3] - box[0], box[4] - box[1], box[5] - box[2]) / 2 * inverse.elements[0] + 1
          }
          o.visible = b > a
        }
        n++; any = true; to = -1
      }
      for (let i = 0; i < list.length; i++) {
        const c = list[i], mine = c.shown === f, leaving = !mine && !!c.fade && c.old === f, md = mine || leaving ? c.fade : undefined
        if (!mine && !leaving) { put(); continue }
        if (to >= from && (md !== mode || leaving !== out)) put()
        if (!c.seen) { if (to >= from && s.starts && s.starts[i * 2 + 1] > 6000) put(); continue } // a short stretch out of view is not worth another call: it is skipped only at the end
        if (to < from) { from = i; mode = md; out = leaving; box.splice(0, 6, ...c.box) } else for (let q = 0; q < 3; q++) { box[q] = Math.min(box[q], c.box[q]); box[q + 3] = Math.max(box[q + 3], c.box[q + 3]) }
        to = i
      }
      put(); if (!n) s.mesh.visible = false
      for (let i = Math.max(n, 1); i <= s.runs.length; i++) s.runs[i - 1].visible = false
    }
    if (any) { if (f.scene!.parent !== group) group.add(f.scene!) } else if (f.scene!.parent) f.scene!.removeFromParent()
  }
  let lacking = 0, lit = 0, reach = 1
  function update() {
    if (state === 'on') {
      const cam = ctx.camera as PerspectiveCamera, now = performance.now()
      const dt = (now - last) / 1000; if (dt > .05) { cam.getWorldPosition(p); speed.lerp(ahead.subVectors(p, before).divideScalar(dt), dt > 1 ? 0 : .4); if (dt > 1 || speed.length() > 4000) speed.set(0, 0, 0); before.copy(p); last = now }
      if (fades.length) { for (const f of fades) f.at = Math.min((now - f.from) / FADE, 1); const done = fades.filter(f => f.at >= 1); if (done.length) { fades = fades.filter(f => f.at < 1); for (const b of layer.blocks) if (!b.calm) for (const c of b.cells) if (c.fade && c.fade.at >= 1) c.fade = c.old = undefined; dirty = true } fading = true }
      if (eyes.length) { let sum = 0; for (const e of eyes) for (const x of [e.projectionMatrix.elements, e.matrixWorldInverse.elements]) for (let i = 0; i < 16; i++) sum = sum * 1.1 + x[i]; if (sum !== lit) { lit = sum; dirty = true } }
      const slack = quality.range * (1 - .2 * Math.min(Math.max(speed.length() - 30, 0) / 120, 1)); if (Math.abs(slack - reach) > .02) { reach = slack; dirty = true } // in fast flight detail comes a little later
      if (moved(dirty)) {
        dirty = false; fading = true; cam.getWorldPosition(p); ahead.copy(p).addScaledVector(speed, 1.2)
        around(ctx, view, SLACK)
        eyes.forEach((e, i) => { (lights[i] ??= new Frustum()).setFromProjectionMatrix(m.multiplyMatrices(e.projectionMatrix, e.matrixWorldInverse), e.coordinateSystem) }); lacking = choose(now)
      }
      if (fading) { fading = false; tiles.version++; for (const f of here) if (f.layer === layer && ready(f)) draw(f) }
      stats.queued = 0; for (const f of layer.wanted) if (f.state === 'away' && f.score < LATER) stats.queued++
      stats.downloading = layer.wanted.size - stats.queued
    }
    pump(ctx)
  }
  return { tiles, update, busy: () => state !== 'on' || dirty || waiting > 0 || lacking > 0 || layer.lists > 0 || fades.length > 0 }
}
