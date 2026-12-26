// How much sky each place sees (day.u.uDayOpen, read by skyShade() in core/day.ts): narrow streets, courts and the ground under decks and trees are darker.
// A picture of the roofs from straight above, and one of the tree tops, are searched from every texel in 16 directions for the height of the horizon. Drawn again,
// one step a frame, when the camera has moved a tenth of its width or buildings have arrived.
// In bad weather a second, finer picture (day.u.uDayRoof): what the rain falls on round the camera, the tree tops above it, and where water gathers.
import { DataTexture, DepthTexture, DirectionalLight, FloatType, HalfFloatType, LinearFilter, Mesh, NearestFilter, PlaneGeometry, RedFormat, Scene, ShaderMaterial, UnsignedIntType, DoubleSide, Vector3, Vector4, WebGLArrayRenderTarget, WebGLRenderTarget, type Camera, type Object3D, type OrthographicCamera, type Side } from 'three'
import type { Ctx } from '../../core/types'
import { day } from '../../core/day'
import { weather } from '../../core/weather'
const N = 512, WIDTH = 1200, GRID = 48, TOP = 700, DEPTH = 760, PARTS = 4 // texels; metres across near the ground; ground heights a side; heights drawn: -60 to 700 m, or as much higher as the ground is above 400 m
const NEAR = 160, LOW = 150 // metres across the finer picture; how high above the ground the camera may be for it

export function openSky(ctx: Ctx) {
  const { renderer, scene } = ctx, reversed = renderer.state.buffers.depth.getReversed()
  // seen from above, with the machinery of the sun's shadows, which knows how to draw every kind of caster
  const eye = () => {
    const l = new DirectionalLight(), t = new WebGLRenderTarget(N, N), d = t.depthTexture = new DepthTexture(N, N, UnsignedIntType)
    d.minFilter = d.magFilter = NearestFilter; l.castShadow = true; l.shadow.mapSize.set(N, N); l.shadow.map = t; l.shadow.camera.up.set(0, 0, -1); return l
  }
  const roofs = eye(), crowns = eye()
  const ground = new DataTexture(new Float32Array(GRID * GRID), GRID, GRID, RedFormat, FloatType), last = new Vector3()
  const target = () => new WebGLArrayRenderTarget(N, N, 2, { type: HalfFloatType, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false })
  let front = target(), back = target()
  const u = { uRoofs: { value: roofs.shadow.map!.depthTexture }, uCrowns: { value: crowns.shadow.map!.depthTexture }, uGround: { value: ground }, uWidth: { value: WIDTH }, uLift: { value: 0 }, uFrom: { value: 0 } }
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
  const cover = new ShaderMaterial({
    uniforms: u, vertexShader, depthTest: false, depthWrite: false,
    fragmentShader: /* glsl */`
uniform highp sampler2D uRoofs, uCrowns; uniform float uWidth, uLift, uFrom; varying vec2 v;
float height(highp sampler2D t, vec2 at) { float d = textureLod(t, at, 0.).r; return ${TOP}. + uLift - uFrom - ${DEPTH}. * ${reversed ? '(1. - d)' : 'd'}; }
void main() {
  float h = height(uRoofs, v), c = 0., kerb = 0., low = 0., edge = 0.;
  for (int i = 0; i < 8; i++) {
    float a = float(i) * .785398; vec2 d = vec2(cos(a), sin(a)) / uWidth; c += max(max(height(uCrowns, v + d * .3), height(uCrowns, v + d)), h - 1.) / 8.; // falls off softly at the edge of a crown
    for (float r = .32; r < 1.; r *= 2.) { float up = height(uRoofs, v + d * r) - h; edge = min(edge, up + step(.5, r) * 99.); kerb += step(.07, up) * step(up, .5); } // the gutter; and roofs a texel smaller, so that the mixed step between two texels lies on the roof and not on the ground in front
    float up = height(uRoofs, v + d * 2.2) - h; low += abs(up) < .06 ? up : 0.;                                                                       // a dip
  }
  gl_FragColor = vec4(h + edge, c, clamp(min(kerb * .13, .6) + low * 5., -.5, 1.), 1.);
}`,
  })
  const quad = new Mesh(new PlaneGeometry(2, 2), seek), stage = new Scene(), flat = ctx.camera.clone(); quad.frustumCulled = false; stage.add(quad)
  // three only draws shadows in the middle of a render, so draw this one while a stand-in is being drawn
  const idle = new ShaderMaterial({ fragmentShader: 'void main() { gl_FragColor = vec4(0.); }' }) /* one that writes nothing is a WebGL error */, tiny = new WebGLRenderTarget(1, 1, { depthBuffer: false })
  function above(l: DirectionalLight, wanted: (o: Object3D) => boolean, width: number, centre: Vector3) {
    const c = l.shadow.camera as OrthographicCamera, hidden: Object3D[] = [], due = renderer.shadowMap.needsUpdate, auto = renderer.info.autoReset
    c.left = c.bottom = -width / 2; c.right = c.top = width / 2; c.near = 0; c.far = DEPTH; c.updateProjectionMatrix()
    l.position.set(centre.x, TOP + u.uLift.value, centre.z); l.target.position.set(centre.x, 0, centre.z); l.updateMatrixWorld(); l.target.updateMatrixWorld()
    for (const o of scene.children) if (o.visible && !wanted(o)) { o.visible = false; hidden.push(o) }
    quad.material = idle; renderer.info.autoReset = false; renderer.shadowMap.needsUpdate = true
    quad.onBeforeRender = () => { quad.onBeforeRender = () => {}; renderer.shadowMap.render([l], scene, ctx.camera) }
    renderer.setRenderTarget(tiny); renderer.render(stage, flat); renderer.setRenderTarget(null)
    renderer.shadowMap.needsUpdate = due; renderer.info.autoReset = auto; for (const o of hidden) o.visible = true
  }
  // here the ground has to be seen as well, which casts no shadow
  const isGround = (o: any) => /\/(terrain|streets)\//.test(String(o.tilesRenderer?.rootURL)), isSolid = (o: any) => isRoof(o) || isGround(o) || o.castShadow && /shops|balcon/.test(o.name)
  function rainfall() {
    const lent: Mesh[] = []; for (const o of scene.children) if (isGround(o)) o.traverse(m => { const q = m as Mesh; if (q.isMesh && !q.castShadow) { q.castShadow = true; lent.push(q) } })
    fromAbove(isSolid, isSolid, NEAR, here); for (const m of lent) m.castShadow = false
  }
  /** the roofs' picture; those of `both` with their upper sides: shadows are drawn from the back, and a shell without a floor has none */
  function fromAbove(wanted: (o: Object3D) => boolean, both: (o: Object3D) => boolean, width: number, centre: Vector3) {
    const sides = new Map<{ shadowSide: Side | null }, Side | null>()
    for (const o of scene.children) if (both(o)) o.traverse(m => { if ((m as Mesh).isMesh) for (const s of [(m as Mesh).material].flat()) if (s.shadowSide !== DoubleSide && !sides.has(s)) { sides.set(s, s.shadowSide); s.shadowSide = DoubleSide } })
    above(roofs, wanted, width, centre); for (const [m, side] of sides) m.shadowSide = side
  }
  const isTree = (o: any) => !!o.geometry?.attributes?.aTree
  const isRoof = (o: any) => o.isBatchedMesh && o.castShadow || /\/(buildings|bridges)\//.test(String(o.tilesRenderer?.rootURL))

  const centre = new Vector3(), held = new Vector4(1e9, 0, 0, 0)
  const here = new Vector3(), had = new Vector4(1e9, 0, 0, 0); let step = -1, width = WIDTH, seen = -1, wait = 0, near = -1, old = -1, since = 0
  /** Call every frame with a number that changes when casters do; true = it has just drawn something. */
  return (dt: number, camera: Camera, ground0: number, casters: number) => {
    wait += dt; since += dt
    if (step < 0 && near >= 0) { // the finer picture, in three steps
      if (near === 0) rainfall(); else if (near === 1) above(crowns, isTree, NEAR, here)
      else {
        quad.material = cover; u.uWidth.value = NEAR; for (const t of [front, back]) { t.scissorTest = false; renderer.setRenderTarget(t, 1); renderer.render(stage, flat) }
        renderer.setRenderTarget(null); u.uWidth.value = width; day.u.uDayRoof.value.set(here.x, here.z, 1 / NEAR, u.uFrom.value)
      }
      near = near === 2 ? -1 : near + 1; return true
    }
    if (step < 0) {
      const p = camera.position, w = WIDTH * 1.5 ** Math.max(0, Math.ceil(Math.log(Math.max(1, (p.y - ground0) / 150)) / Math.log(1.5)))
      if (w === held.z && Math.hypot(p.x - held.x, p.z - held.y) < w * .1 && (casters === seen || wait < 1.5)) {
        const bad = weather.now.rain + weather.now.snow + weather.wet + weather.lying > .004 && p.y - ground0 < LOW
        if (bad && (Math.hypot(p.x - had.x, p.z - had.z) > NEAR * .1 || casters !== old && since > 1.5)) { old = casters; since = 0; near = 0; const t = NEAR / N; here.set(Math.round(p.x / t) * t, 0, Math.round(p.z / t) * t); had.set(p.x, 0, p.z, 1); u.uFrom.value = Math.round(ground0) }
        return false
      }
      seen = casters; wait = 0; width = w; u.uWidth.value = w; u.uLift.value = ground0 > 400 ? Math.floor(ground0 / 100) * 100 - 200 : 0; step = 0
      const texel = w / N; centre.set(Math.round(p.x / texel) * texel, 0, Math.round(p.z / texel) * texel); held.set(centre.x, centre.z, w, 1)
      return false
    }
    if (step === 0) {
      const a = ground.image.data as Float32Array; let y = ground0
      for (let j = 0; j < GRID; j++) for (let i = 0; i < GRID; i++) { y = ctx.groundAt(centre.x + ((i + .5) / GRID - .5) * width, centre.z - ((j + .5) / GRID - .5) * width) ?? y; a[j * GRID + i] = y }
      ground.needsUpdate = true; fromAbove(isRoof, o => o.name === 'landmarks', width, centre)
    } else if (step === 1) above(crowns, isTree, width, centre)
    else {
      quad.material = seek; back.scissorTest = true; back.scissor.set(0, (step - 2) * N / PARTS, N, N / PARTS)
      const clear = renderer.autoClear; renderer.autoClear = false; renderer.setRenderTarget(back, 0); renderer.render(stage, flat); renderer.setRenderTarget(null); renderer.autoClear = clear
    }
    if (++step === PARTS + 2) { step = -1; [front, back] = [back, front]; day.u.uDayOpen.value = front.texture; day.u.uDayOpenBox.value.set(centre.x, centre.z, 1 / width, 1) }
    return true
  }
}
