import './core/unzip' // first: every request of the layers goes through it
import { BufferGeometry, Color, DirectionalLight, Fog, HemisphereLight, type Mesh, type Object3D, PerspectiveCamera, Scene, Vector3, WebGLRenderer } from 'three'
import type { Ctx, Layer, LayerFactory } from './core/types'
import { toWorld } from './core/types'
import { day } from './core/day'
import { buildSurfaces, surfacesReady } from './core/surfaces'
import { build, buildAll, warmer } from './core/warm'
import { gate } from './core/gate'
import { ahead } from './core/mark'
import { cover } from './core/cover'
import { pacer, quality } from './core/quality'
import { bare, seen } from './core/tileset'
import { painter } from './layers-lib/sky/paint'
import { shader } from './core/shade'
import { weather } from './core/weather'
const canvas = document.querySelector<HTMLCanvasElement>('#view')!, q = new URLSearchParams(location.search)
addEventListener('error', () => { if (!('van' in window)) document.querySelector('#cover p')!.textContent = 'The city could not start. It needs a browser with WebGL 2 and hardware acceleration switched on.' })
const renderer = new WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', reversedDepthBuffer: true })
const keepPace = pacer(renderer) // not in automated browsers: their pictures must not depend on how busy the machine is
renderer.debug.checkShaderErrors = import.meta.env.DEV || q.has('check') // asking for a program's log takes longer than anything else about it (.5 s in all)
const scene = new Scene(), camera = new PerspectiveCamera(60, 1, 1, 60000); scene.background = new Color(0xa9bccb); scene.fog = new Fog(0xa9bccb, 4000, 30000)
// three.js says "Computed radius is NaN" (seen once) but not whose: name the mesh, its parents, where it stands and its first bad corner. Runs once for each shape, not every frame
const measure = BufferGeometry.prototype.computeBoundingSphere; BufferGeometry.prototype.computeBoundingSphere = function () { measure.call(this); if (Number.isNaN(this.boundingSphere?.radius)) { const p = this.attributes.position, who: string[] = []; let i = 0; while (i < p.count && Number.isFinite(p.getX(i) + p.getY(i) + p.getZ(i))) i++; scene.traverse(o => { if ((o as Mesh).geometry === this) { for (let q: Object3D | null = o; q; q = q.parent) who.push(q.name || q.type); who.push('at ' + new Vector3().setFromMatrixPosition(o.matrixWorld).toArray().map(Math.round)) } }); console.error('NaN is in', who.join(' < ') || 'a mesh outside the scene', '| corner', i, 'of', p.count, p.array.constructor.name, p.array.length, '| drawn', this.drawRange.count, '| clock', day.u.uDayTime.value) } }
const sun = new Vector3(-.55, .62, .56).normalize(), light = new DirectionalLight(0xfff1dd, 3); light.position.copy(sun).multiplyScalar(1000); scene.add(light, new HemisphereLight(0xcfe2f5, 0x6b6f62, 1.4))
const ctx: Ctx = { scene, camera, renderer, canvas, ui: document.querySelector('#ui')!, sun, groundAt: () => null }
const built = gate(renderer, scene)
const shade = shader(ctx) // shadows of what moves
const paint = painter(ctx) // draws the scene into ctx.target (4 samples a pixel), then onto the canvas with contact shade
buildSurfaces(renderer, seen, built.turn)
// ?at=E,N,height,heading,pitch in map metres and degrees (heading 0 = north, clockwise)
const [e, n, h, hd, pt] = (q.get('at') ?? '491250,5460700,520,180,-24').split(',').map(Number), w = toWorld(e, n)
camera.position.set(w.x, h, w.z); camera.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ')
let warming: 'wait' | 'on' | 'done' = 'wait', late = false, shown = 0; const warm = warmer(ctx, built), usable = () => !starting && !bare(), loaded = () => !starting && surfacesReady() && layers.every(l => !l.busy?.())
const files = import.meta.glob<{ default: LayerFactory }>('./layers/*.ts'), only = q.get('only')?.split(',')
// all layers load side by side; each keeps its place, because later ones may correct the camera (fly, then hud).
// The sky's own start waits for no other and all others wait for it: a shader built before there is a shadow and a picture of the sky is another one, which nobody needs (12 s of them on Firefox)
const slots: (Layer | undefined)[] = [], layers: Layer[] = [], chosen = Object.entries(files).filter(([path]) => !only || only.some(o => path.endsWith(`/${o}.ts`))); let starting = 0, skyUp = () => {}
const light1 = chosen.some(([path]) => path.endsWith('/sky.ts')) ? new Promise<void>(ok => { skyUp = ok }) : Promise.resolve()
chosen.forEach(([path, load], i) => {
  starting++
  const first = path.endsWith('/sky.ts'); if (first) setTimeout(skyUp, 15000) // whatever happens to it
  Promise.all([load(), first ? 0 : light1]).then(([m]) => m.default(ctx)).then(l => { slots[i] = l; layers.splice(0, layers.length, ...slots.filter(s => s !== undefined)) }, err => console.error('layer failed', path, err)).finally(() => { const all = !--starting, done = buildAll(ctx, built); if (all) done.finally(() => { warming = 'on' }) }) // the shaders of all there is, in view or not
})
const size = () => { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix() }; addEventListener('resize', size); size()
let last = performance.now(); const frames: number[] = []
const frame = (now = performance.now()) => { const dt = Math.max(0, Math.min((now - last) / 1000, .1)); frames.push(now - last); if (warming === 'done' && !navigator.webdriver) keepPace(now - last); if (frames.length > 600) frames.shift(); last = now; camera.updateMatrixWorld(); day.tick(dt); weather.update(dt); for (const l of layers) l.update?.(dt, camera); built.up ||= front.lifted; if (scene.environment) skyUp()
  if (warming === 'on' && !warm(late ? +loaded() : 30) && loaded()) { warming = 'done'; late = true } if (built.shadows) { built.shadows = 0; day.shadows++ }
  if (!front.lifted) { // behind the cover nothing is drawn until all is ready; then a few pictures, so that shadows and mirrors are there and the first draw of each thing is over
    if (warming !== 'done' && front.since() < 120) { renderer.info.render.frame++; return } // core/tileset.ts goes by that number
    if (++shown > 8) front.lift()
  }
  shade(); paint(now) }
// what a layer brings later (shops load when you come near) stays hidden until its shaders are built, or the flight would stutter
scene.addEventListener('childadded', ({ child }) => { if (!late) return; child.visible = false; build(ctx, child).then(() => { child.visible = true; warming = 'on' }) })
const front = cover(built, { layers: () => 1 - starting / (chosen.length || 1), rest: () => warming === 'done' })
const line = ahead(renderer.getContext() as WebGL2RenderingContext), /** a frame, unless the graphics card is still busy with the last ones: then false */ turn = (now?: number) => { if (front.lifted && line.full()) return false; frame(now); line.sent(); return true }
renderer.setAnimationLoop(turn)
/** For testers: window.van */
Object.assign(window, { van: { ctx, built, day, weather, quality, layers, frames, frame, turn, /** The whole view is there, if only coarsely. */ usable, front, idle: () => front.lifted && warming === 'done' && loaded(), info: () => ({ calls: renderer.info.render.calls, tris: renderer.info.render.triangles, geos: renderer.info.memory.geometries }) } })
