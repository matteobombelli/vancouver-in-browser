import { BufferAttribute, Color, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, MeshDepthMaterial, MeshStandardMaterial, ShaderMaterial, UniformsLib, UniformsUtils, Vector2, type IUniform } from 'three'
import { DAY, day, share } from '../../core/day'
import { SIZE } from './tower'
/** Straight bars and hanging wires as strips that turn to the eye. A strip is never drawn thinner than about a pixel: a thinner one is made fainter instead (a little less than its width asks for, as the eye picks out thin dark lines), so nothing shimmers however far off it is.
 *  They are see-through at their edges and write no depth, so all that is opaque must be drawn before. */
export const LOD = [420, 700] as const // metres over which a tower's thin bars give way to screens
const PALETTE = [0x6c7275, 0x6a5a4a, 0x5b4238, 0xc9cccb, 0x3d4143].map(c => new Color(c))
const strip = (pieces: number) => { // x along, y across
  const g = new InstancedBufferGeometry(), at: number[] = [], index: number[] = []
  for (let i = 0; i <= pieces; i++) { at.push(i / pieces, -1, 0, i / pieces, 1, 0); if (i < pieces) { const k = i * 2; index.push(k, k + 1, k + 3, k, k + 3, k + 2) } }
  g.setAttribute('position', new BufferAttribute(new Float32Array(at), 3)); g.setIndex(index); g.instanceCount = 0; return g
}
/** An instanced strip whose copies are written into plain arrays: fill `data`, then send(count). */
function mesh(pieces: number, most: number, fields: [string, number][], material: MeshStandardMaterial | ShaderMaterial, name: string) {
  const g = strip(pieces), m = new Mesh(g, material), data = fields.map(([k, n]) => { const a = new InstancedBufferAttribute(new Float32Array(most * n), n); g.setAttribute(k, a); return a })
  m.name = name; m.frustumCulled = false; m.visible = false; m.renderOrder = 4; m.raycast = () => {}
  return { mesh: m, most, data: data.map(a => a.array as Float32Array), send(n: number) { g.instanceCount = n; m.visible = n > 0; if (n) for (const a of data) { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true } } }
}
const TURN = /* glsl */`
  vec3 onBar = mix(from, to, position.x), axis = to - from; float barLong = max(length(axis), 1e-4); axis /= barLong;`

export function barMesh(most: number, view: IUniform<Vector2>, reach: IUniform<number>) {
  const m = new MeshStandardMaterial({ roughness: .72, metalness: 0, transparent: true, depthWrite: false })
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, { uView: view, uReach: reach, uPalette: { value: PALETTE } })
    s.vertexShader = /* glsl */`attribute vec3 from, to; attribute vec4 size; attribute vec2 skin; uniform vec2 uView; uniform float uReach; uniform vec3 uPalette[5];
varying vec4 vBar; varying vec3 vTint; varying vec2 vEnd; flat varying float vShape;\n` + s.vertexShader.replace('#include <beginnormal_vertex>', TURN + /* glsl */`
  vec3 toEye = cameraPosition - onBar; float far = length(cameraPosition - (from + to) * .5) / uReach; int shape = int(skin.y);
  vec3 side = cross(axis, toEye); float facing = length(side) / max(length(toEye), 1e-3); side = facing > 1e-4 ? normalize(side) : normalize(cross(axis, vec3(.3, .8, .5))); vec3 front = normalize(cross(side, axis));
  float px = max(-(viewMatrix * vec4(onBar, 1.)).z, .2) * 2. / (projectionMatrix[1][1] * uView.y), wide = mix(size.x, size.y, position.x), drawn = max(wide, 1.15 * px);
  float a = pow(clamp(wide / drawn, 0., 1.), .62) * (1. - smoothstep(size.w * .8, size.w, far));
  float near = 1. - smoothstep(${LOD[0]}., ${LOD[1]}., far); if (size.z > 1.5) a *= 1. - near; else if (size.z > .5) a *= near;
  if (shape == 4) a *= fract(skin.y);
  vBar.y = drawn / px * .5; vBar.x = position.y * (vBar.y + .5); vBar.z = a; vBar.w = position.x * barLong; vShape = floor(skin.y); vTint = uPalette[int(skin.x)]; vEnd = vec2(0.);
  if (shape == 3) { float cap = wide * .5 * abs(dot(axis, normalize(toEye))); onBar += normalize(axis - normalize(toEye) * dot(axis, normalize(toEye)) + 1e-5) * (position.x * 2. - 1.) * cap; vEnd = vec2((position.x * 2. - 1.) * (barLong * .5 * facing + cap), cap); vBar.w = barLong * .5 * facing; }
  if (a < .004) onBar = vec3(0., -1e4, 0.); else onBar += side * vBar.x * px;
  vec3 objectNormal = normalize(front + side * position.y * (shape == 1 || shape == 3 ? 1.3 : shape == 4 ? 0. : .5));`)
      .replace('#include <begin_vertex>', 'vec3 transformed = onBar;')
    s.fragmentShader = '#define DAY_INDOORS // up in the open nothing takes sky away: no need to look it up (core/day.ts)\nvarying vec4 vBar; varying vec3 vTint; varying vec2 vEnd; flat varying float vShape;\n' + s.fragmentShader.replace('#include <color_fragment>', /* glsl */`
  float barAlpha = vBar.z * clamp(vBar.y + .5 - abs(vBar.x), 0., 1.), across = vBar.x / vBar.y; diffuseColor.rgb = vTint;
  if (vShape < .5) diffuseColor.rgb *= mix(1., across > .1 ? 1.12 : .78, smoothstep(1., 2.5, vBar.y)); // the two sides of an angle iron
  else if (vShape < 1.5) diffuseColor.rgb *= .94 + .06 * sin(vBar.w * 2.1 + sin(vBar.w * .7) * 3.);
  else if (vShape < 2.5) { float t = vBar.w / .146, soft = clamp(fwidth(t) * 1.2, 0., 1.), disc = mix(smoothstep(.62, .42, abs(fract(t) - .5) * 1.25), .72, soft); barAlpha *= mix(step(abs(across), .3), 1., disc); diffuseColor.rgb *= .7 + .5 * disc; }
  else if (vShape < 3.5) { float over = abs(vEnd.x) - vBar.w, e = over > 0. && vEnd.y > 1e-3 ? length(vec2(over / vEnd.y, across)) : 0.; barAlpha *= 1. - smoothstep(.96, 1.02, e); diffuseColor.rgb *= over > -vEnd.y && e < .97 ? 1. : .85; }
  if (barAlpha < .004) discard;
  diffuseColor.a = barAlpha;`)
  }
  m.customProgramCacheKey = () => 'pylon bars'; share(m)
  const out = mesh(1, most, [['from', 3], ['to', 3], ['size', 4], ['skin', 2]], m, 'pylons')
  // shadows: the same strips turned to the sun. In the coarse map, whose dots are half a metre wide, only what is thick enough for them
  const d = new MeshDepthMaterial(); d.onBeforeCompile = s => {
    s.uniforms.uReach = reach
    s.vertexShader = 'attribute vec3 from, to; attribute vec4 size; attribute vec2 skin;\n' + s.vertexShader.replace('#include <project_vertex>', /* glsl */`
  vec3 A = (modelViewMatrix * vec4(from, 1.)).xyz, B = (modelViewMatrix * vec4(to, 1.)).xyz; vec2 along = B.xy - A.xy; float dot_ = 2. / (projectionMatrix[0][0] * 2800.), wide = mix(size.x, size.y, position.x);
  bool drop = size.z > 1.5 || (dot_ > .12 && wide < .13); vec4 mvPosition = vec4(mix(A, B, position.x), 1.); mvPosition.xy += normalize(vec2(-along.y, along.x) + 1e-5) * position.y * .5 * max(wide, dot_ * .9);
  gl_Position = drop ? vec4(2., 2., 2., 1.) : projectionMatrix * mvPosition;`)
  }
  d.customProgramCacheKey = () => 'pylon bars depth'; out.mesh.customDepthMaterial = d; out.mesh.castShadow = true; m.shadowSide = 2
  return { ...out, /** Copies the numbers of tower.ts, SIZE per bar, to place n; gives the next free place. */ put(list: ArrayLike<number>, n: number) {
    const [f, t, z, k] = out.data; for (let i = 0; i < list.length && n < most; i += SIZE, n++) { for (let j = 0; j < 3; j++) { f[n * 3 + j] = list[i + j]; t[n * 3 + j] = list[i + 3 + j] } for (let j = 0; j < 4; j++) z[n * 4 + j] = list[i + 6 + j]; k[n * 2] = list[i + 10]; k[n * 2 + 1] = list[i + 11] }
    return n
  } }
}

/** by kind of wire: 230 kV, 69 kV, shield wire, slack wire round a tower, guy */
export const WIRES = { width: [.05, .03, .02, .05, .025], gone: [4200, 1250, 2400, 700, 1500], faint: [.34, .26, .16, .2, .16] }
export function wireMesh(most: number, view: IUniform<Vector2>, reach: IUniform<number>) {
  const m = new ShaderMaterial({
    transparent: true, depthWrite: false, fog: true,
    uniforms: { ...UniformsUtils.clone(UniformsLib.fog), ...day.u, uView: view, uReach: reach, uWidth: { value: WIRES.width }, uGone: { value: WIRES.gone }, uFaint: { value: WIRES.faint } },
    vertexShader: DAY + /* glsl */`
      attribute vec3 from, to; attribute vec4 hang; uniform vec2 uView; uniform float uReach, uWidth[5], uGone[5], uFaint[5]; varying vec3 vColour; varying vec3 vBar;
      #include <fog_pars_vertex>
      vec3 on(float t) { return mix(from, to, t) - vec3(0., 4. * hang.x * t * (1. - t), 0.); }
      void main() {
        float t = mix(hang.z, hang.w, position.x); vec3 w = on(t), axis = to - from; axis.y -= 4. * hang.x * (1. - 2. * t); vec4 mvPosition = viewMatrix * vec4(w, 1.); int k = int(hang.y + .5);
        vec3 toEye = cameraPosition - w, side = cross(axis, toEye); side = length(side) > 1e-4 ? normalize(side) : vec3(0., 1., 0.);
        float px = max(-mvPosition.z, .2) * 2. / (projectionMatrix[1][1] * uView.y), far = length(toEye) / uReach, drawn = max(uWidth[k], 1.1 * px); vBar.y = drawn / px * .5; vBar.x = position.y * (vBar.y + .5);
        vBar.z = max(uWidth[k] / drawn, uFaint[k] * mix(1., .3, smoothstep(300., 2500., far))) * (1. - smoothstep(uGone[k] * .6, uGone[k], far));
        mvPosition.xyz += mat3(viewMatrix) * side * vBar.x * px;
        float lit = .35 + .65 * max(uDaySun.y, 0.); vColour = (k == 0 ? vec3(.085, .09, .095) : k == 4 ? vec3(.07) : vec3(.05, .052, .055)) * (mix(lit, .06, uDayNight) + lampLight(w));
        gl_Position = projectionMatrix * mvPosition; if (vBar.z < .004) gl_Position = vec4(0., 0., 2., 1.);
        #include <fog_vertex>
      }`,
    fragmentShader: /* glsl */`
      varying vec3 vColour, vBar;
      #include <fog_pars_fragment>
      void main() {
        float a = vBar.z * clamp(vBar.y + .5 - abs(vBar.x), 0., 1.); if (a < .004) discard;
        gl_FragColor = vec4(vColour, a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        #include <fog_fragment>
      }`,
  })
  return mesh(6, most, [['from', 3], ['to', 3], ['hang', 4]], m, 'pylon wires')
}
