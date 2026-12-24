// How much sky each place sees (day.u.uDayOpen, read by skyShade() in core/day.ts): narrow streets, courts and the ground under decks and trees are darker.
// A picture of the roofs from straight above, and one of the tree tops, are searched from every texel in 16 directions for the height of the horizon. Drawn again,
// one step a frame, when the camera has moved a tenth of its width or buildings have arrived.
import { DataTexture, DepthTexture, DirectionalLight, FloatType, HalfFloatType, LinearFilter, Mesh, NearestFilter, PlaneGeometry, RedFormat, Scene, ShaderMaterial, UnsignedIntType, Vector3, Vector4, WebGLRenderTarget, type Camera, type Object3D, type OrthographicCamera } from 'three'
import type { Ctx } from '../../core/types'
import { day } from '../../core/day'
const N = 512, WIDTH = 1200, GRID = 48, TOP = 700, DEPTH = 760, PARTS = 4 // texels; metres across near the ground; ground heights a side; heights drawn: -60 to 700 m, or as much higher as the ground is above 400 m

export function openSky(ctx: Ctx) {
  const { renderer, scene } = ctx, reversed = renderer.state.buffers.depth.getReversed()
  // seen from above, with the machinery of the sun's shadows, which knows how to draw every kind of caster
  const eye = () => {
    const l = new DirectionalLight(), t = new WebGLRenderTarget(N, N), d = t.depthTexture = new DepthTexture(N, N, UnsignedIntType)
    d.minFilter = d.magFilter = NearestFilter; l.castShadow = true; l.shadow.mapSize.set(N, N); l.shadow.map = t; l.shadow.camera.up.set(0, 0, -1); return l
  }
  const roofs = eye(), crowns = eye()
  const ground = new DataTexture(new Float32Array(GRID * GRID), GRID, GRID, RedFormat, FloatType), last = new Vector3()
  const target = () => new WebGLRenderTarget(N, N, { type: HalfFloatType, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false })
  let front = target(), back = target()
  const u = { uRoofs: { value: roofs.shadow.map!.depthTexture }, uCrowns: { value: crowns.shadow.map!.depthTexture }, uGround: { value: ground }, uWidth: { value: WIDTH }, uLift: { value: 0 } }
  const vertexShader = 'varying vec2 v; void main() { v = uv; gl_Position = vec4(position.xy, 0., 1.); }'
  const seek = new ShaderMaterial({
    uniforms: u, vertexShader, depthTest: false, depthWrite: false,
    fragmentShader: /* glsl */`
uniform highp sampler2D uRoofs, uCrowns, uGround; uniform float uWidth, uLift; varying vec2 v;
float height(highp sampler2D t, vec2 at) { float d = textureLod(t, at, 0.).r; return ${TOP}. + uLift - ${DEPTH}. * ${reversed ? '(1. - d)' : 'd'}; }
float land(vec2 at) { vec2 p = at * ${GRID}. - .5, f = fract(p); ivec2 i = ivec2(floor(p)), m = ivec2(${GRID - 1});
  #define L(a, b) texelFetch(uGround, clamp(i + ivec2(a, b), ivec2(0), m), 0).r
  return mix(mix(L(0, 0), L(1, 0), f.x), mix(L(0, 1), L(1, 1), f.x), f.y); }
void main() {
  float g = land(v), h = height(uRoofs, v); vec3 y = max(g + vec3(.5, 8., 30.), h > g + 2.5 ? h + .3 : -99.), sum = vec3(0.), leaves = vec3(0.);
  for (int i = 0; i < 16; i++) {
    float a = (float(i) + .5) * .392699, r = 2.6; vec2 d = vec2(cos(a), sin(a)); vec3 t = vec3(0.);
    for (int k = 0; k < 11; k++, r *= 1.5) t = max(t, (height(uRoofs, v + d * r / uWidth) - y) / r); // to 220 m
    sum += 1. / (1. + t * t);
    for (int k = 0; k < 3; k++) leaves += step(y + 2., vec3(height(uCrowns, v + d * (1. + float(k) * 3.) / uWidth)));
  }
  gl_FragColor = vec4(sum / 16. * (1. - .62 * leaves / 48.), g);
}`,
  })
  const quad = new Mesh(new PlaneGeometry(2, 2), seek), stage = new Scene(), flat = ctx.camera.clone(); quad.frustumCulled = false; stage.add(quad)
  // three only draws shadows in the middle of a render, so draw this one while a stand-in is being drawn
  const idle = new ShaderMaterial({ fragmentShader: 'void main() { gl_FragColor = vec4(0.); }' }) /* one that writes nothing is a WebGL error */, tiny = new WebGLRenderTarget(1, 1, { depthBuffer: false })
  function above(l: DirectionalLight, wanted: (o: Object3D) => boolean) {
    const c = l.shadow.camera as OrthographicCamera, hidden: Object3D[] = [], due = renderer.shadowMap.needsUpdate, auto = renderer.info.autoReset
    c.left = c.bottom = -width / 2; c.right = c.top = width / 2; c.near = 0; c.far = DEPTH; c.updateProjectionMatrix()
    l.position.set(centre.x, TOP + u.uLift.value, centre.z); l.target.position.set(centre.x, 0, centre.z); l.updateMatrixWorld(); l.target.updateMatrixWorld()
    for (const o of scene.children) if (o.visible && !wanted(o)) { o.visible = false; hidden.push(o) }
    quad.material = idle; renderer.info.autoReset = false; renderer.shadowMap.needsUpdate = true
    quad.onBeforeRender = () => { quad.onBeforeRender = () => {}; renderer.shadowMap.render([l], scene, ctx.camera) }
    renderer.setRenderTarget(tiny); renderer.render(stage, flat); renderer.setRenderTarget(null)
    renderer.shadowMap.needsUpdate = due; renderer.info.autoReset = auto; for (const o of hidden) o.visible = true
  }
  const isTree = (o: any) => !!o.geometry?.attributes?.aTree
  const isRoof = (o: any) => o.isBatchedMesh && o.castShadow || /\/(buildings|bridges)\//.test(String(o.tilesRenderer?.rootURL))

  const centre = new Vector3(), held = new Vector4(1e9, 0, 0, 0)
  let step = -1, width = WIDTH, seen = -1, wait = 0
  /** Call every frame with a number that changes when casters do; true = it has just drawn something. */
  return (dt: number, camera: Camera, ground0: number, casters: number) => {
    wait += dt
    if (step < 0) {
      const p = camera.position, w = WIDTH * 1.5 ** Math.max(0, Math.ceil(Math.log(Math.max(1, (p.y - ground0) / 150)) / Math.log(1.5)))
      if (w === held.z && Math.hypot(p.x - held.x, p.z - held.y) < w * .1 && (casters === seen || wait < 1.5)) return false
      seen = casters; wait = 0; width = w; u.uWidth.value = w; u.uLift.value = ground0 > 400 ? Math.floor(ground0 / 100) * 100 - 200 : 0; step = 0
      const texel = w / N; centre.set(Math.round(p.x / texel) * texel, 0, Math.round(p.z / texel) * texel); held.set(centre.x, centre.z, w, 1)
      return false
    }
    if (step === 0) {
      const a = ground.image.data as Float32Array; let y = ground0
      for (let j = 0; j < GRID; j++) for (let i = 0; i < GRID; i++) { y = ctx.groundAt(centre.x + ((i + .5) / GRID - .5) * width, centre.z - ((j + .5) / GRID - .5) * width) ?? y; a[j * GRID + i] = y }
      ground.needsUpdate = true; above(roofs, isRoof)
    } else if (step === 1) above(crowns, isTree)
    else {
      quad.material = seek; back.scissorTest = true; back.scissor.set(0, (step - 2) * N / PARTS, N, N / PARTS)
      const clear = renderer.autoClear; renderer.autoClear = false; renderer.setRenderTarget(back); renderer.render(stage, flat); renderer.setRenderTarget(null); renderer.autoClear = clear
    }
    if (++step === PARTS + 2) { step = -1; [front, back] = [back, front]; day.u.uDayOpen.value = front.texture; day.u.uDayOpenBox.value.set(centre.x, centre.z, 1 / width, 1) }
    return true
  }
}
