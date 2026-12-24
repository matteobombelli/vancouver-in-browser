import './core/unzip' // first: every request of the layers goes through it
import { Color, DirectionalLight, Fog, HemisphereLight, PerspectiveCamera, Scene, Vector3, WebGLRenderer } from 'three'
import type { Ctx, Layer, LayerFactory } from './core/types'
import { toWorld } from './core/types'
import { day } from './core/day'
import { buildSurfaces, surfacesReady } from './core/surfaces'
import { build, warmer } from './core/warm'
import { pacer } from './core/quality'
import { bare, seen } from './core/tileset'
import { painter } from './layers-lib/sky/paint'
import { shader } from './core/shade'
import { weather } from './core/weather'
const canvas = document.querySelector<HTMLCanvasElement>('#view')!, q = new URLSearchParams(location.search)
const renderer = new WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', reversedDepthBuffer: true })
const keepPace = pacer(renderer) // not in automated browsers: their pictures must not depend on how busy the machine is
const scene = new Scene(), camera = new PerspectiveCamera(60, 1, 1, 60000); scene.background = new Color(0xa9bccb); scene.fog = new Fog(0xa9bccb, 4000, 30000)
const sun = new Vector3(-.55, .62, .56).normalize(), light = new DirectionalLight(0xfff1dd, 3); light.position.copy(sun).multiplyScalar(1000); scene.add(light, new HemisphereLight(0xcfe2f5, 0x6b6f62, 1.4))
const ctx: Ctx = { scene, camera, renderer, canvas, ui: document.querySelector('#ui')!, sun, groundAt: () => null }
const shade = shader(ctx) // shadows of what moves
const paint = painter(ctx) // draws the scene into ctx.target (4 samples a pixel), then onto the canvas with contact shade
buildSurfaces(renderer, seen)
// ?at=E,N,height,heading,pitch in map metres and degrees (heading 0 = north, clockwise)
const [e, n, h, hd, pt] = (q.get('at') ?? '491250,5460700,520,180,-24').split(',').map(Number), w = toWorld(e, n)
camera.position.set(w.x, h, w.z); camera.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ')
let warming: 'wait' | 'on' | 'done' = 'wait', late = false; const warm = warmer(ctx), loaded = () => !starting && surfacesReady() && layers.every(l => !l.busy?.())
const files = import.meta.glob<{ default: LayerFactory }>('./layers/*.ts'), only = q.get('only')?.split(',')
// all layers load side by side; each keeps its place, because later ones may correct the camera (fly, then hud)
const slots: (Layer | undefined)[] = [], layers: Layer[] = []; let starting = 0
Object.entries(files).filter(([path]) => !only || only.some(o => path.endsWith(`/${o}.ts`))).forEach(([path, load], i) => {
  starting++
  load().then(m => m.default(ctx)).then(l => { slots[i] = l; layers.splice(0, layers.length, ...slots.filter(s => s !== undefined)) }, err => console.error('layer failed', path, err)).finally(() => { if (!--starting) build(ctx, scene).then(() => { warming = 'on' }) }) // builds shaders of things not in view yet
})
const size = () => { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix() }; addEventListener('resize', size); size()
let last = performance.now(); const frames: number[] = []
const frame = (now: number) => { const dt = Math.min((now - last) / 1000, .1); frames.push(now - last); if (warming === 'done' && !navigator.webdriver) keepPace(now - last); if (frames.length > 600) frames.shift(); last = now; camera.updateMatrixWorld(); day.tick(dt); weather.update(dt); for (const l of layers) l.update?.(dt, camera); if (warming === 'on' && !warm(late ? 0 : 6) && loaded()) { warming = 'done'; late = true } shade(); paint() }
// what a layer brings later (shops load when you come near) stays hidden until its shaders are built, or the flight would stutter
scene.addEventListener('childadded', ({ child }) => { if (!late) return; child.visible = false; build(ctx, child).then(() => { child.visible = true; warming = 'on' }) })
renderer.setAnimationLoop(frame)
/** For testers: window.van */
Object.assign(window, { van: { ctx, day, layers, frames, frame, /** The whole view is there, if only coarsely. */ usable: () => !starting && !bare(), idle: () => warming === 'done' && loaded(), info: () => ({ calls: renderer.info.render.calls, tris: renderer.info.render.triangles, geos: renderer.info.memory.geometries }) } })
