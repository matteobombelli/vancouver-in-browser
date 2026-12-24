import { BufferAttribute, GLSL3, DynamicDrawUsage, InstancedBufferGeometry, InstancedInterleavedBuffer, InterleavedBufferAttribute, Mesh, ShaderMaterial, Vector3 } from 'three'
import { BONES } from './frame'
import { LOOKS, POSES } from './skin'
import { TEXELS } from './look'
import { POSES as ACTS, SKELETON } from './pose'
import { DOGS } from './dog'
import { weather } from '../../../core/weather'
/** The picture of bones: the n-th person listed has the n-th strip of it, a texel a bone in each of two pictures (skin.ts, turnOf and placeOf). */
export function mover(most: number, uLook: { value: unknown }) {
  const g = new InstancedBufferGeometry(), data = new Float32Array(most * 20), b = new InstancedInterleavedBuffer(data, 20); b.setUsage(DynamicDrawUsage); g.setAttribute('position', new BufferAttribute(new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3])
  ;['aFrom', 'aTo', 'aGait', 'aDo', 'aSeat'].forEach((n, i) => g.setAttribute(n, new InterleavedBufferAttribute(b, 4, i * 4))); g.instanceCount = 0
  const u = { uMix: { value: 0 }, uTime: { value: 0 }, uEye: { value: new Vector3() }, uLook, uRain: weather.u.uRain, uSnow: weather.u.uSnow, uWind: weather.u.uWind }
  const m = new ShaderMaterial({ glslVersion: GLSL3, uniforms: u, depthTest: false, depthWrite: false, vertexShader: /* glsl */`
in vec4 aFrom, aTo, aGait, aDo, aSeat; flat out vec4 vRoot, vGait, vDo; flat out vec3 vSeat; flat out int vSlot, vKind; uniform float uMix;
void main() { int s = int(aSeat.w + .5), at = gl_InstanceID; vSlot = s / 8; vKind = s % 8; float turn = mod(aTo.w - aFrom.w + 3.14159265, 6.2831853) - 3.14159265; vRoot = vec4(mix(aFrom.xyz, aTo.xyz, uMix), aFrom.w + turn * uMix); vGait = vec4(mix(aGait.x, aGait.y, uMix), mix(aGait.z, aGait.w, uMix), 0., 0.); vDo = aDo; vSeat = aSeat.xyz;
  vec2 p = (vec2(at % ${POSES}, at / ${POSES}) + position.xy) / vec2(${POSES}., ${most / POSES}.); gl_Position = vec4(p * 2. - 1., 0., 1.); }`,
    fragmentShader: /* glsl */`
precision highp float; precision highp int; layout(location = 0) out vec4 oTurn; layout(location = 1) out vec4 oPlace; flat in vec4 vRoot, vGait, vDo; flat in vec3 vSeat; flat in int vSlot, vKind; uniform float uTime; uniform vec3 uEye; uniform float uRain, uSnow; uniform vec2 uWind; uniform highp sampler2D uLook;
vec4 look(int k) { return texelFetch(uLook, ivec2((vSlot & ${LOOKS - 1}) * ${TEXELS} + k, vSlot / ${LOOKS}), 0); }
${ACTS}${SKELETON}${DOGS}
float since(float t) { return mod(uTime - t + 1800., 3600.) - 1800.; }
void main() {
  int b = int(gl_FragCoord.x) % ${BONES / 2} + (int(gl_FragCoord.y) & 1) * ${BONES / 2}; vec4 L = look(7), H = look(8); m.seed = look(9).w; m.t = uTime + m.seed * 611.; m.gear = int(vDo.w + .5); m.act = int(vDo.x + .5); m.v = max(vGait.y, 0.); m.spin = max(-vGait.y, 0.) * (fract(vDo.w) > .1 ? 1. : -1.); m.phase = vGait.x; m.slope = vSeat.z; m.yaw = vRoot.w; m.brolly = m.gear == G_UMBRELLA && vSeat.x <= 0. ? smoothstep(.015 + .025 * m.seed, .03 + .025 * m.seed, max(uRain, uSnow * .3 * step(m.seed, .6))) : 0.; float ago = since(vDo.z), k = ago < 0. ? 1. : smoothstep(0., .5, ago);
  if (b == 0) {
    oTurn = vRoot; float shown = since(look(11).w);
    float q = turnTo(m.t, 2.6, m.seed, .12), blink = 1. - smoothstep(.05, .1, abs(fract(m.t / (3. + 2. * m.seed)) * (3. + 2. * m.seed) - .1)); float says = m.act == A_TALK ? smoothstep(-.2, .5, sin(m.t * .55 + hash(m.seed * 23.) * 9.) + .6 * sin(m.t * .23 + hash(m.seed * 23.) * 4.)) * (.35 + .65 * abs(sin(m.t * 9.) * sin(m.t * 5.3))) : 0.;
    if (m.act == A_LIE && m.seed > .4) blink = 1.; oPlace = vec4(q * .0034, blink, says, shown < 0. ? 1. : smoothstep(0., 1., shown)); return;
  }
  if (vKind == 5) { dog(b, L, k, oTurn, oPlace); return; }
  int o0 = int(L.x) * 5, o1 = int(L.y) * 5; vec4 B[5]; for (int i = 0; i < 5; i++) B[i] = mix(BUILD[o0 + i], BUILD[o1 + i], L.z) * L.w;
  m.s = L.w * mix(BUILD[o0 + 3].w, BUILD[o1 + 3].w, .5) / 1.76; m.hipX = B[0].x; m.hip = B[0].y; m.knee = B[0].z; m.ankle = B[0].w; m.ball = B[1].x; m.waist = B[1].y; m.chest = B[1].z; m.neck = B[1].w; m.head = B[2].x; m.headZ = B[2].y; m.armX = B[2].z; m.arm = B[2].w; m.up = B[3].x; m.fo = B[3].y; m.hand = B[3].z; m.belly = max(B[4].y - .11 * m.s, 0.); m.wide = clamp(L.z, 0., 1.); m.hs = H.w; m.hips = B[4].z; int top = int(look(2).w + .5); m.skirt = look(4).w > 2.5; m.coat = top == 2 || top == 3 || top == 5 || top == 9;
  m.side = max(B[4].z + .02 - m.armX + .015, 0.) * 1.5 + .05 * m.wide; bool chair = m.gear == G_WHEELCHAIR; bool sits = vSeat.x > 0. || chair, sat = vSeat.y > 0. || chair; int was = int(vDo.y + .5); float move = chair ? 0. : smoothstep(.03, .4, m.v);
  // legs and back: what they do now, coming from what they did, and walking over both
  m.seat = chair ? .5 : vSeat.x; lower(m.act, sits); Pose now = p; if (k < 1.) { m.seat = chair ? .5 : max(vSeat.y, .0); lower(was, sat); now = blendLow(p, now, k); p = now; }
  if (chair) for (int i = 0; i < 2; i++) { p.foot[i] = vec3(S(i) * .085, .15 + m.ankle, -.44 * mix(1., m.s, .6)); p.footR[i] = vec3(.15, -S(i) * .1, 0); }
  if (move > 0.) { gait(); p.head = vec3(0); p = blendLow(now, p, move); } trunk();
  // arms and head
  Pose base = p; m.seat = chair ? .5 : vSeat.x; upper(m.act, sits, move); if (k < 1.) { now = p; p = base; m.seat = chair ? .5 : vSeat.y; upper(was, sat, move); p = blendTop(p, now, k); m.seat = vSeat.x; }
  if (m.act != A_PHONE && m.act != A_READ && m.act != A_LIE) { float gl = turnTo(m.t * .8, 4.5, m.seed, .6), g2 = turnTo(m.t, 7., m.seed + .3, .5); p.head.y += gl * mix(.32, .16, move); p.head.x += g2 * .08; }
  trunk(); vec4 q; vec3 J; float size; bone(b, q, J, size); oTurn = q; oPlace = vec4(J, size);
}` })
  const mesh = new Mesh(g, m); mesh.frustumCulled = false
  return { mesh, data, u, show(n: number) { g.instanceCount = n; b.clearUpdateRanges(); b.addUpdateRange(0, n * 20); b.needsUpdate = true } }
}
