// Photographs every shape of tree from sixteen sides at start-up: the cards of the far trees. One draw a shape, 2048 x 2048, a few milliseconds.
import { Color, InstancedBufferAttribute, LinearFilter, LinearMipmapLinearFilter, Mesh, OrthographicCamera, Scene, WebGLRenderTarget, type InstancedBufferGeometry, type WebGLRenderer } from 'three'
import { ASPECT } from './geometry'
import { BASE, bakeMaterial, VIEWS, type Uniforms } from './material'
import { FORMS, KINDS, type Form } from './species'

const SIZE = 2048
/** what stands in a grove: shape, place (m), height, crown radius */
const GROVE: [Form, number, number, number, number][] = [['round', -3.5, -2, 13, 4.6], ['tall', 3.5, -3, 16, 4.6], ['oval', 0, 4, 14, 4.2], ['dome', 5, 3.5, 11, 4], ['airy', -5, 4.5, 12, 3.6]]
const FIR_GROVE: [Form, number, number, number, number][] = [['fir', -3.5, -2, 25, 4.4], ['spire', 3, -4, 21, 3.8], ['cedar', 1, 3.5, 23, 4.4], ['spire', -5.5, 4, 16, 3.4], ['fir', 6, 2, 19, 3.8]]
export function photograph(renderer: WebGLRenderer, shapes: Map<Form, InstancedBufferGeometry>, u: Uniforms) {
  const target = new WebGLRenderTarget(SIZE, SIZE, { samples: 4, generateMipmaps: true, minFilter: LinearMipmapLinearFilter, magFilter: LinearFilter, anisotropy: 1 })
  const scene = new Scene(), m = bakeMaterial(u), was = { target: renderer.getRenderTarget(), colour: renderer.getClearColor(new Color()), alpha: renderer.getClearAlpha() }
  const back = (renderer.state.buffers.depth as unknown as { getReversed(): boolean }).getReversed() ? 1 : 0
  // everything in one render: a multisampled target forgets what it holds afterwards
  const shot = (form: Form, row: Form, x: number, z: number, h: number, r: number, base: number, R: number, H: number) => {
    const g = shapes.get(form)!.clone() as InstancedBufferGeometry, kind = KINDS.findIndex(k => k.form === form), stem = Math.round(Math.log(h * .03 / .05) / Math.log(1.3)) << 4 | Math.round(base * 20)
    const one = [Math.round(x * 20), Math.round(z * 20), 200 << 16 | Math.round(h * 2) << 8 | Math.round(r * 10), kind << 24 | stem << 16]
    g.setAttribute('aTree', new InstancedBufferAttribute(Int32Array.from({ length: VIEWS * 4 }, (_, i) => one[i % 4]), 4)); g.instanceCount = VIEWS
    const mesh = new Mesh(g, m); mesh.frustumCulled = false
    mesh.onBeforeRender = () => { m.uniforms.uRow.value = FORMS.indexOf(row); m.uniforms.uBox.value.set(R, H, back); m.uniformsNeedUpdate = true }
    scene.add(mesh)
  }
  for (const f of FORMS) {
    if (f === 'grove') for (const [s, x, z, h, r] of GROVE) shot(s, f, x, z, h, r, .2, 9.5, 16)
    else if (f === 'firs') for (const [s, x, z, h, r] of FIR_GROVE) shot(s, f, x, z, h, r, .15, 9.5, 25)
    else { const r = 4, h = r * ASPECT[f] / (1 - BASE[f]); shot(f, f, 0, 0, h, r, BASE[f], r, h) }
  }
  renderer.setRenderTarget(target); renderer.setClearColor(0, 0); renderer.clear(); renderer.render(scene, new OrthographicCamera())
  renderer.setRenderTarget(was.target); renderer.setClearColor(was.colour, was.alpha)
  for (const o of scene.children) (o as Mesh).geometry.dispose(); m.dispose()
  return target.texture
}
