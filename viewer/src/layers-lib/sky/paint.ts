// The last step of a frame: the scene is drawn into a picture of its own (ctx.target: 4 samples a pixel and display colours, exactly as the canvas would hold it), then copied
// to the canvas with contact shade: where the depth picture shows things standing close together, light from the sky is kept out. Main calls paint() instead of renderer.render().
// In bad weather a second version of that copy also lets wet streets mirror what stands along them (layers-lib/weather/wet.ts).
// Then finish.ts blurs what flies past, adds the glow of lights and grades the colours, on the way to the canvas (?look=off: the copy goes there itself).
// High up, or once core/quality.ts has had to step down, there is no contact shade. ?shade=off and ?shade=on decide for it.
import { DepthTexture, FloatType, HalfFloatType, MathUtils, Matrix3, Mesh, LinearFilter, OrthographicCamera, PlaneGeometry, RGFormat, Scene, ShaderMaterial, SRGBColorSpace, Vector2, Vector3, Vector4, WebGLRenderTarget } from 'three'
import type { Ctx } from '../../core/types'
import { AIR, DAY, airUniforms, day } from '../../core/day'
import { looks } from '../../core/hidden'
import { fancy, quality } from '../../core/quality'
import { weather } from '../../core/weather'
import { classUniforms } from '../ground/classes'
import { streetUniforms } from '../ground/detail'
import { finisher } from './finish'
import { STRIPS, strips, WET, wetUniforms } from '../weather/wet'

/** Metres around a point that shade it, but never less than this share of the distance: far off, whole streets are shaded. How dark it gets. */
const REACH = 1.4, SPREAD = .022, DARK = 1.4

export function painter(ctx: Ctx) {
  const { renderer, scene, camera } = ctx; renderer.info.autoReset = false
  const size = new Vector2(), reversed = renderer.state.buffers.depth.getReversed()
  const picture = new WebGLRenderTarget(1, 1, { samples: 4, depthTexture: new DepthTexture(1, 1, FloatType), minFilter: LinearFilter, magFilter: LinearFilter, storeMultisampledDepthBuffer: false })
  // three then writes tone-mapped display colours into it, as it does to the canvas: edges are smoothed after the film curve, not before
  Object.assign(picture, { isXRRenderTarget: true }); picture.texture.colorSpace = SRGBColorSpace; picture.texture.internalFormat = 'RGBA8'
  ctx.target = picture // shaders built ahead of time have to suit it
  const shade = new WebGLRenderTarget(1, 1, { format: RGFormat, type: HalfFloatType, depthBuffer: false, minFilter: LinearFilter, magFilter: LinearFilter })
  const u = { uPicture: { value: picture.texture }, uDepth: { value: picture.depthTexture }, uShade: { value: shade.texture }, uLens: { value: new Vector4() }, uSize: { value: size }, uStep: { value: 2 }, uDark: { value: 1 } }
  const PARS = /* glsl */`
uniform highp sampler2D uDepth; uniform sampler2D uPicture, uShade; uniform vec4 uLens; uniform vec2 uSize; uniform int uStep; uniform float uDark; // lens: 1 / projection x, y, then depth to distance
float raw(ivec2 p) { return texelFetch(uDepth, clamp(p, ivec2(0), ivec2(uSize) - 1), 0).r; }
float far(ivec2 p) { return uLens.w / (raw(p) ${reversed ? '' : '* 2. - 1.'} + uLens.z); } // metres in front of the eye`
  const pass = (fragmentShader: string, more = {}) => new ShaderMaterial({ uniforms: { ...u, ...more }, depthTest: false, depthWrite: false, toneMapped: false, vertexShader: 'void main() { gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: PARS + fragmentShader })
  const eye = { uTurn: { value: new Matrix3() }, uEye: { value: new Vector3() } }, through = { ...eye, ...airUniforms }
  const look = pass(/* glsl */`
#define cameraPosition uEye
uniform mat3 uTurn; uniform vec3 uEye;
${AIR}
vec3 at(ivec2 p) { float d = far(p); return vec3(((vec2(p) + .5) / uSize * 2. - 1.) * uLens.xy * d, -d); }
void main() {
  ivec2 c = ivec2(gl_FragCoord.xy) * uStep; float d = far(c);
  if (!(d > 0. && d < 500.)) { gl_FragColor = vec4(1., 9999., 0., 1.); return; }
  // the surface through this point. On each side two texels are drawn on to here (depth runs straight across a plane); the side that comes closest is the same surface,
  // and its own slope is taken, so that a painted line, which is drawn nearer than its road, still lies flat
  vec3 P = at(c), V = normalize(-P); float z = raw(c), l = 1e9, r = 1e9; vec3 X, Y;
  for (int i = 0; i < 4; i++) {
    ivec2 o = ivec2(i < 2 ? 2 : 0, i < 2 ? 0 : 2) * (i % 2 * 2 - 1); float e = abs(2. * raw(c + o) - raw(c + 2 * o) - z); vec3 g = (at(c + 2 * o) - at(c + o)) * float(i % 2 * 2 - 1);
    if (i < 2) { if (e < l) { l = e; X = g; } } else if (e < r) { r = e; Y = g; }
  }
  vec3 N = normalize(cross(X, Y));
  float R = max(${REACH}, d * ${SPREAD}), px = min(R * uSize.y / (2. * uLens.y * d), uSize.y * .12); R = px * 2. * uLens.y * d / uSize.y; float low = .03 + .004 * d;
  // two cuts through the view, turned from pixel to pixel; in each, how far up the horizon rises on either side
  ivec2 q = ivec2(gl_FragCoord.xy) & 3; float turn = float((q.x * 5 + q.y * 7 + (q.x ^ q.y) * 2) & 15) / 16., start = float((q.x * 3 + q.y * 9 + q.x * q.y) & 3) / 4., open = 0.;
  for (int i = 0; i < 2; i++) {
    float a = (float(i) + turn) * 1.5707963; vec2 dir = vec2(cos(a), sin(a)); vec2 h = vec2(-1.);
    vec3 D = vec3(dir, 0.), across = normalize(cross(D, V)), flat_ = N - across * dot(N, across), T = cross(V, across);
    float len = length(flat_), n = atan(dot(flat_, T), dot(flat_, V)) * -1.;
    for (int s = 0; s < 3; s++) { float k = (float(s) + .3 + start * .7) / 3.; vec2 o = dir * max(k * k * px, float(s) + 1.5);
      vec3 A = at(c + ivec2(o)) - P, B = at(c - ivec2(o)) - P; float la = length(A), lb = length(B);
      A -= N * low; B -= N * low; // paint, joints and the steps between tiles are no obstacles
      h.x = max(h.x, mix(-1., dot(A, V) / la, clamp(2. - 2. * la / R, 0., 1.))); h.y = max(h.y, mix(-1., dot(B, V) / lb, clamp(2. - 2. * lb / R, 0., 1.))); }
    vec2 g = acos(clamp(h, -1., 1.)); g = vec2(-g.x, g.y); // angles from the view line
    g = n + clamp(g - n, -1.5707963, 1.5707963);
    vec2 arc = .25 * (-cos(2. * g - n) + cos(n) + 2. * g * sin(n)); open += len * (arc.x + arc.y);
  }
  open = mix(clamp(open * .5, 0., 1.), 1., max(smoothstep(200., 500., d), smoothstep(.1, .35, max(abs(X.z), abs(Y.z)) / R))); // far off, and where a surface runs away from the eye, there would only be specks
  if (uAir.w > 0.) open = mix(1., open, exp(-airLoss(uTurn * P))); // fog lies over the shade too
  gl_FragColor = vec4(open, d, 0., 1.);
}`, through)
  const ending = (wet: boolean) => /* glsl */`
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy); vec3 c = texelFetch(uPicture, p, 0).rgb; float d = uDark > 0. ? far(p) : 0.;
  if (d > 0. && d < 500.) { // sixteen texels of the same surface, four at a time, so that the turning pattern above averages out
    vec2 i = floor(gl_FragCoord.xy / float(uStep) - .5), px = 1. / vec2(textureSize(uShade, 0)); float s = 1e-4, w = 1e-4;
    for (int k = 0; k < 4; k++) { vec2 t = textureLod(uShade, (i + vec2(k & 1, k >> 1) * 2.) * px, 0.).rg; float f = max(1. - abs(t.g - d) / (.02 * d + .12), 0.); s += t.r * f; w += f; }
    float open = pow(s / w, ${DARK} * uDark), lit = dot(c, vec3(.3, .6, .1));
    c *= mix(open, 1., .55 * smoothstep(.35, .95, lit)); // what the sun lights loses less
  }
  gl_FragColor = vec4(${wet ? 'wetted(c, p, far(p))' : 'c'}, 1.);
}`
  const copy = pass(ending(false)), low = new WebGLRenderTarget(1, 1, { type: HalfFloatType, depthBuffer: false, minFilter: LinearFilter, magFilter: LinearFilter }), rows = { uStrips: { value: low.texture }, uFirst: { value: new Vector4() }, uDayNight: day.u.uDayNight }
  const strip = pass(STRIPS, rows)
  const wet = pass(`\nvec3 wetAt;\n#define DAY_AT wetAt\n${DAY}${AIR.replace(/float[^]*/, '')}${WET}${ending(true)}`, { ...day.u, ...weather.u, ...classUniforms, ...streetUniforms, ...wetUniforms, ...rows, ...through })
  const quad = new Mesh(new PlaneGeometry(2, 2)), stage = new Scene(), flat = new OrthographicCamera(); quad.frustumCulled = false; stage.add(quad)
  const step = (m: ShaderMaterial, to: WebGLRenderTarget | null) => { quad.material = m; renderer.setRenderTarget(to); renderer.render(stage, flat) }
  const finish = fancy ? finisher(ctx, u, (shader, more) => pass(`\n#define SKY ${reversed ? '0.' : '1.'}\n#define INVERSE ${reversed ? '' : '* 2. - 1.'}${shader}`, more), step) : null, whole = finish ? new WebGLRenderTarget(1, 1, { depthBuffer: false, minFilter: LinearFilter, magFilter: LinearFilter }) : null // the picture with shade and wet streets
  // all are built, and drawn once, while the page loads: no change of weather has to wait for them
  let ready = 0; { const all: [ShaderMaterial, WebGLRenderTarget | null][] = [[strip, low], [wet, whole], [copy, whole], [look, shade], ...finish?.programs ?? []], o = all.map(([m]) => new Mesh(new PlaneGeometry(2, 2), m)), s = new Scene(); s.add(...o); Promise.all(all.map(([, to], i) => { renderer.setRenderTarget(to); const p = renderer.compileAsync(o[i], new OrthographicCamera()); renderer.setRenderTarget(null); return p })).then(() => { ready = 1 }, () => {}) }
  const asked = new URLSearchParams(location.search).get('shade'); let last = performance.now(), strong = asked === 'off' ? 0 : 1
  /** `at_`: the time the camera's place belongs to, ms. */
  return function paint(at_ = performance.now()) {
    const now = performance.now(), part = (now - last) / 2000; last = now // comes and goes over two seconds
    strong = MathUtils.clamp(strong + ((asked ? asked === 'on' : quality.range === 1) ? part : -part), 0, 1); const at = camera.position, ground = ctx.groundAt(at.x, at.z) ?? 0, high = at.y - ground; u.uDark.value = strong * MathUtils.clamp((400 + Math.max(ground - 150, 0) - at.y) / 100, 0, 1)
    renderer.getDrawingBufferSize(size); const fine = u.uStep.value = Math.max(2, Math.round(2 * renderer.getPixelRatio())) // as coarse on a sharper screen
    if (picture.width !== size.x || picture.height !== size.y) { picture.setSize(size.x, size.y); whole?.setSize(size.x, size.y); shade.setSize(Math.ceil(size.x / fine), Math.ceil(size.y / fine)) }
    const rainy = ready > 0 && (ready === 1 || weather.wet + weather.lying > .02 && high < 260), deep = finish?.begin(at_); picture.resolveDepthBuffer = u.uDark.value > 0 || rainy || looks() || !!deep; renderer.info.reset(); renderer.setRenderTarget(picture); renderer.render(scene, camera)
    const e = camera.projectionMatrix.elements; u.uLens.value.set(1 / e[0], 1 / e[5], e[10], e[14])
    eye.uTurn.value.setFromMatrix4(camera.matrixWorld); eye.uEye.value.setFromMatrixPosition(camera.matrixWorld); if (u.uDark.value > 0) step(look, shade)
    if (rainy) {
      const { first, rows: n } = strips(size.y), w = Math.ceil(size.x / 2); if (low.width !== w || low.height !== n) low.setSize(w, n)
      rows.uFirst.value.fromArray(first); step(strip, low); if (ready === 1) { ready = 2; step(wet, whole) }
    }
    const pools = rainy && weather.wet + weather.lying > .02; if (pools || u.uDark.value > 0 || !finish) { step(pools ? wet : copy, whole); finish?.end(whole!) } else finish.end(picture)
  }
}
