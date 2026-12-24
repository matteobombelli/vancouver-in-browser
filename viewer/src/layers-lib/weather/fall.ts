import { DoubleSide, InstancedBufferAttribute, InstancedBufferGeometry, BufferAttribute, Mesh, ShaderMaterial, Vector2, Vector3, Vector4 } from 'three'
import { DAY, day } from '../../core/day'
/** What falls: drops and flakes hang in two boxes round the camera, a small one near by and a big one, that repeat without end; each falls, drifts and goes past at its true speed, and is drawn as long as the way it goes
 *  within EXPOSED seconds as seen from the moving camera. None under a roof, an awning, a bridge, or a tree (day.u.uDayRoof knows what is overhead). Two draw calls: these, and the splashes. */
export const DROPS = 20000, SPLASHES = 3200, BOX = [11, 40], PACES = [.84, .95, 1.06, 1.18], EXPOSED = .019, SPLASH = 18
const quad = (n: number, flat: boolean) => {
  const g = new InstancedBufferGeometry(), at = new Float32Array(n * 4); for (let i = 0; i < n; i++) { at[i * 4] = Math.random(); at[i * 4 + 1] = Math.random(); at[i * 4 + 2] = Math.random(); at[i * 4 + 3] = Math.random() }
  g.setAttribute('position', new BufferAttribute(new Float32Array(flat ? [-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0] : [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.setAttribute('seed', new InstancedBufferAttribute(at, 4)); g.instanceCount = 0; return g
}
export function fall() {
  const own = {
    ...day.u, uAir_: { value: new Vector3() }, uFall: { value: PACES.map(() => new Vector3()) }, uGone: { value: BOX.flatMap(() => PACES.map(() => new Vector3())) }, uGo: { value: new Vector3() },
    uFlakes: { value: 0 }, uSee: { value: 1 }, uPixel: { value: .001 }, uKnown: { value: 0 }, uBeams: { value: [0, 1, 2, 3, 4, 5].map(() => new Vector4(0, -1e4, 0, 0)) }, uMid: { value: new Vector2() },
  }
  const LIGHT = /* glsl */`
uniform vec3 uAir_; uniform float uPixel, uKnown; uniform vec4 uBeams[6]; // the air's own colour; where headlights are and which way they shine
vec3 lit(vec3 p) { // display colour of water in the air there
  vec3 l = lampLight(p) * 1.6; for (int i = 0; i < 6; i++) { vec3 d = p - uBeams[i].xyz; float r = length(d) + .5; l += vec3(1., .95, .86) * uDayNight * 26. / (r * r + 9.) * smoothstep(.9, .985, dot(d.xz, vec2(-sin(uBeams[i].w), -cos(uBeams[i].w))) / r); }
  return sqrt(1. - exp(-l * .55));
}`
  const drops = new Mesh(quad(DROPS, false), new ShaderMaterial({
    uniforms: own, transparent: true, depthWrite: false, side: DoubleSide,
    vertexShader: DAY + LIGHT + /* glsl */`
attribute vec4 seed; uniform vec3 uFall[4], uGone[8], uGo; uniform float uFlakes, uSee; varying vec2 vAt; varying vec4 vC; varying float vRound;
void main() {
  int pace = int(seed.w * 4.), shell = gl_InstanceID % 5 < 2 ? 0 : 1; float box = shell == 0 ? ${BOX[0]}. : ${BOX[1]}., own = fract(seed.w * 57.), flake = step(fract(seed.w * 131.), uFlakes);
  vec3 p = (fract(seed.xyz + uGone[shell * 4 + pace] / box) - .5) * box, v = uFall[pace];
  if (flake > .5) { float a = uDayTime * (1.1 + own) + own * 40.; vec3 w = vec3(sin(a), .3 * sin(a * 1.7), cos(a * .83)); p += w * .16; v += vec3(cos(a), 0., -sin(a * .83)) * .16 * (1.1 + own); }
  vec3 P = p + cameraPosition; vec4 o = overhead(P); float far = length(p);
  float keep = uSee * smoothstep(box * .5, box * .36, far) * smoothstep(.35, .9, far) * (o.w > 0. ? step(o.x, .02) * (1. - .8 * step(1., o.y)) : 1. - uKnown);
  if (shell == 1) keep *= smoothstep(${BOX[0]}. * .3, ${BOX[0]}. * .5, far);
  vec3 a = (viewMatrix * vec4(P, 1.)).xyz, run = (viewMatrix * vec4((v - uGo) * ${EXPOSED}, 0.)).xyz; float l = length(run); run *= min(1., 1.6 / max(l, 1e-4));
  float size = flake > .5 ? mix(.004, .0095, own * own) : mix(.0007, .0016, own * own), px = uPixel * -a.z, wide = max(size, px * .62); // never thinner than a pixel: fainter instead
  vec2 dir = run.xy - a.xy * run.z / a.z; float len = length(dir); dir = len > 1e-5 ? dir / len : vec2(0., 1.);
  vec3 q = a + run * .5 * position.y; q.xy += (vec2(-dir.y, dir.x) * position.x + dir * position.y * (flake > .5 ? 1. : .3)) * wide;
  if (a.z > -.1) keep = 0.;
  float thin = size / wide; vRound = flake; vAt = position.xy;
  // a drop is a lens: it shows the bright sky upside down, so it stands out against dark things and hardly against the sky. The far box stands for many more drops than it holds
  vec3 lamp = lit(P); vec3 c = flake > .5 ? uAir_ * 1.16 + .03 + lamp * .9 : uAir_ * 1.12 + .02 + lamp;
  float blur = flake > .5 ? wide * 2. / (wide * 2. + min(len, 1.6)) * 1.6 : 1.;
  vC = vec4(min(c, 1.), keep * (flake > .5 ? min(thin * thin * 2.2, 1.) * min(blur, 1.) : min(thin * (shell == 0 ? 1.1 : 2.6), .5) + .1 * max(lamp.r, 0.)));
  gl_Position = keep > .003 ? projectionMatrix * vec4(q, 1.) : vec4(2., 2., 2., 1.);
}`,
    fragmentShader: /* glsl */`varying vec2 vAt; varying vec4 vC; varying float vRound;
void main() { float a = vRound > .5 ? 1. - smoothstep(.45, 1., length(vAt)) : (1. - vAt.x * vAt.x) * (1. - smoothstep(.55, 1., abs(vAt.y))); gl_FragColor = vec4(vC.rgb, vC.a * a); }`,
  }))
  const splashes = new Mesh(quad(SPLASHES, true), new ShaderMaterial({
    uniforms: own, transparent: true, depthWrite: false, side: DoubleSide,
    vertexShader: DAY + LIGHT + /* glsl */`
attribute vec4 seed; uniform vec2 uMid; uniform float uSee; varying vec2 vAt; varying vec4 vC; varying float vT;
void main() {
  float t = uDayTime * (2.2 + seed.w) + seed.w * 71., n = floor(t); t = (t - n) * 3.4; vec2 s = fract(seed.xy + n * vec2(.754877, .569840)), p = (fract(s - uMid / ${SPLASH}.) - .5) * ${SPLASH}.;
  vec3 P = vec3(p.x + cameraPosition.x, cameraPosition.y, p.y + cameraPosition.z); vec4 o = overhead(P); P.y += o.x; float far = length(P - cameraPosition), own = fract(seed.w * 91.);
  float keep = o.w * uSee * step(t, 1.) * smoothstep(${SPLASH}. * .5, ${SPLASH}. * .3, far) * (1. - .8 * step(1., o.y - o.x)) * step(P.y, cameraPosition.y - .2);
  float tall = mix(.018, .05, own) * (.35 + .65 * sin(min(t, 1.) * 2.6)), wide = mix(.012, .034, own) * (.35 + .65 * t); vAt = position.xy; vT = t;
  vec3 side = normalize(vec3(cameraPosition.z - P.z, 0., P.x - cameraPosition.x)), q = P + side * position.x * wide + vec3(0., position.y * tall + .004, 0.);
  float px = uPixel * far; vC = vec4(min(uAir_ * 1.12 + .03 + lit(P + vec3(0., .1, 0.)), 1.), keep * (1. - t * .6) * min(wide / px, 1.) * .55);
  gl_Position = keep > .003 ? projectionMatrix * viewMatrix * vec4(q, 1.) : vec4(2., 2., 2., 1.);
}`,
    fragmentShader: /* glsl */`varying vec2 vAt; varying vec4 vC; varying float vT;
void main() { // five droplets thrown up and out, and the low crown they come from
  float a = .7 * (1. - smoothstep(.1, .3, length(vec2(vAt.x * .55, (vAt.y - .08) * 2.4)))) * (1. - vT); for (float i = -2.; i < 3.; i++) { vec2 d = vec2(i * .3 * (.4 + .6 * vT) + .06 * sin(i * 9. + vC.g * 40.), (1.9 - .25 * abs(i)) * vT * (1. - .75 * vT) + .06) - vAt; a += 1. - smoothstep(.02, .17, length(d * vec2(1., .8))); }
  gl_FragColor = vec4(vC.rgb, vC.a * min(a, 1.));
}`,
  }))
  for (const m of [drops, splashes]) { m.frustumCulled = false; m.visible = false; m.renderOrder = 50; m.matrixAutoUpdate = false }
  drops.name = 'rain and snow'; splashes.name = 'splashes'
  return { drops, splashes, own }
}
