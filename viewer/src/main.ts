import { Color, DirectionalLight, Fog, HemisphereLight, PerspectiveCamera, Scene, Vector3, WebGLRenderer } from 'three'
import type { Ctx, Layer, LayerFactory } from './core/types'
import { toWorld } from './core/types'
const canvas = document.querySelector<HTMLCanvasElement>('#view')!, q = new URLSearchParams(location.search)
const renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', reversedDepthBuffer: true })
renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
const scene = new Scene(), camera = new PerspectiveCamera(60, 1, 1, 60000); scene.background = new Color(0xa9bccb); scene.fog = new Fog(0xa9bccb, 4000, 30000)
const sun = new Vector3(-.55, .62, .56).normalize(), light = new DirectionalLight(0xfff1dd, 3); light.position.copy(sun).multiplyScalar(1000); scene.add(light, new HemisphereLight(0xcfe2f5, 0x6b6f62, 1.4))
const ctx: Ctx = { scene, camera, renderer, canvas, ui: document.querySelector('#ui')!, sun, groundAt: () => null }
// ?at=E,N,height,heading,pitch in map metres and degrees (heading 0 = north, clockwise)
const [e, n, h, hd, pt] = (q.get('at') ?? '491250,5460700,520,180,-24').split(',').map(Number), w = toWorld(e, n)
camera.position.set(w.x, h, w.z); camera.rotation.set(pt * Math.PI / 180, -hd * Math.PI / 180, 0, 'YXZ')
const files = import.meta.glob<{ default: LayerFactory }>('./layers/*.ts'), only = q.get('only')?.split(',')
const layers: Layer[] = []
for (const [path, load] of Object.entries(files)) if (!only || only.some(o => path.endsWith(`/${o}.ts`))) { try { layers.push(await (await load()).default(ctx)) } catch (err) { console.error('layer failed', path, err) } }
const size = () => { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix() }; addEventListener('resize', size); size()
let last = performance.now(); const frames: number[] = []
const frame = (now: number) => { const dt = Math.min((now - last) / 1000, .1); frames.push(now - last); if (frames.length > 600) frames.shift(); last = now; camera.updateMatrixWorld(); for (const l of layers) l.update?.(dt, camera); renderer.render(scene, camera) }
renderer.setAnimationLoop(frame)
/** For testers: window.van */
Object.assign(window, { van: { ctx, layers, frames, frame, idle: () => layers.every(l => !l.busy?.()), info: () => ({ calls: renderer.info.render.calls, tris: renderer.info.render.triangles, geos: renderer.info.memory.geometries }) } })
