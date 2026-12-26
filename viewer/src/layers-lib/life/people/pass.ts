import { BufferAttribute, FloatType, GLSL3, DynamicDrawUsage, InstancedBufferGeometry, InstancedInterleavedBuffer, InterleavedBufferAttribute, Mesh, NearestFilter, OrthographicCamera, Scene, ShaderMaterial, Vector3, WebGLRenderTarget, type WebGLRenderer } from 'three'
import { BONES } from './frame'
import { LOOKS, POSES } from './skin'
import { TEXELS } from './look'
import { GAIT, LOWER, SKELETON, TOOLS, UPPER } from './pose'
import { moves } from './moves'
import { DOGS } from './dog'
import { weather } from '../../../core/weather'
/** What the first two steps keep of everyone, a texel each. Stance (GOT): legs and back as they stand, sit or whatever, see LOWER; Do: slot, kind, act, act before; Has: gear, coat, skirt, seated now + 2 x before; A to F: their measures, see measures(). Then with their steps, and every joint (LEG); the ends of a leg: L and R side by side. */
const STANCE = ['P0', 'P1', 'P2', 'P3', 'P4', 'P5', 'P6', 'Root', 'Gait', 'Do', 'Has', 'A', 'B', 'C', 'D', 'E', 'F', 'Luck'], JOINTS = ['Qp', 'Qs', 'Qc', 'Jp', 'Js', 'Jc', 'Head', 'Hip', 'HipR', 'Knee', 'KneeR', 'Foot', 'FootR', 'Turn', 'TurnR', 'Back', 'BackR'], WIDE = 8, HIGH = 4
/** The picture of bones: the n-th person listed has the n-th strip of it, a texel a bone, first all turns, below them all places (skin.ts, turnOf and placeOf).
 *  In steps, and each thing once: how they stand; their steps, back and legs; the arms (four columns a person: left and right, for what they do now and for what they did before); the bones of people; those of dogs. Each step reads the pictures of those before it.
 *  Small programs on purpose: Direct3D, which browsers on Windows use, takes four times as long for one of twice the size. For the same reason what people do is rows of a picture (moves.ts), not branches. It was 8 s and is now about 1.5 s. */
export function mover(most: number, uLook: { value: unknown }) {
  const g = new InstancedBufferGeometry(), data = new Float32Array(most * 20), b = new InstancedInterleavedBuffer(data, 20); b.setUsage(DynamicDrawUsage); g.setAttribute('position', new BufferAttribute(new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3])
  ;['aFrom', 'aTo', 'aGait', 'aDo', 'aSeat'].forEach((n, i) => g.setAttribute(n, new InterleavedBufferAttribute(b, 4, i * 4))); g.instanceCount = 0
  const picture = (w: number, h: number) => new WebGLRenderTarget(POSES * w, most / POSES * h, { type: FloatType, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false, generateMipmaps: false }), stance = picture(WIDE, HIGH), legs = picture(WIDE, HIGH), arms = picture(4, 4)
  const u = { uMix: { value: 0 }, uTime: { value: 0 }, uEye: { value: new Vector3() }, uLook, uMoves: { value: moves() }, uRain: weather.u.uRain, uSnow: weather.u.uSnow, uWind: weather.u.uWind }
  const top = 'precision highp float; precision highp int;\n', look = `vec4 look(int slot, int k) { return texelFetch(uLook, ivec2((slot & ${LOOKS - 1}) * ${TEXELS} + k, slot / ${LOOKS}), 0); }\n`, strip = `vec2 q = (vec2(at % ${POSES}, at / ${POSES}) + position.xy) / vec2(${POSES}., ${most / POSES}.); gl_Position = vec4(q * 2. - 1., 0., 1.);`
  const kept = (io: string, what: string[]) => what.map(k => `flat ${io} vec4 v${k};`).join(' ') + '\n', keep = (what: string[]) => `${top}${kept('in', what)}out vec4 oOut;\nvoid main() { ivec2 at = ivec2(gl_FragCoord.xy) & ivec2(${WIDE - 1}, ${HIGH - 1}); int i = at.y * ${WIDE} + at.x; oOut = ${what.map((k, i) => `i == ${i} ? v${k} : `).join('')}vec4(0.); }`, plain = `${top}void main() { int at = gl_InstanceID; ${strip} }`
  const lower = /* glsl */`
${top}in vec4 aFrom, aTo, aGait, aDo, aSeat; ${kept('out', STANCE)}uniform float uMix;
${TOOLS}${look}${LOWER}
void main() {
  int s = int(aSeat.w + .5), at = gl_InstanceID, slot = s / 8, kind = s % 8, gear = int(aDo.w + .5), act = int(aDo.x + .5), was = int(aDo.y + .5); float turn = mod(aTo.w - aFrom.w + 3.14159265, 6.2831853) - 3.14159265; ${strip}
  vec4 L = look(slot, 7), p[7], o[7], w[7]; float ago = since(aDo.z), v = mix(aGait.z, aGait.w, uMix); m.seed = look(slot, 9).w; m_t = uTime + m.seed * 611.; m.v = max(v, 0.); m.spin = max(-v, 0.) * (fract(aDo.w) > .1 ? 1. : -1.); m.phase = mix(aGait.x, aGait.y, uMix); m.slope = aSeat.z; m.k = ago < 0. ? 1. : smoothstep(0., .5, ago);
  if (kind == 5) L = vec4(0., 0., 0., 1.); // a dog: see dog.ts; this only keeps the sums below finite
  m.luck = hash(m.seed * 57.); m.whim = hash(m.seed * 23.); who(L); m.hs = look(slot, 8).w; int over = int(look(slot, 2).w + .5); skirt = look(slot, 4).w > 2.5; m.brolly = gear == G_UMBRELLA && aSeat.x <= 0. ? smoothstep(.015 + .025 * m.seed, .03 + .025 * m.seed, max(uRain, uSnow * .3 * step(m.seed, .6))) : 0.; bool chair = gear == G_WHEELCHAIR, sitting = aSeat.x > 0. || chair, sat = aSeat.y > 0. || chair; m.move = chair ? 0. : smoothstep(.03, .4, m.v);
  // what they do now, coming from what they did, and their steps come after: all of it for everyone, as weights, for that builds faster than branches
  float now = chair ? .5 : aSeat.x, before = chair ? .5 : max(aSeat.y, 0.); stand(o); sit(sitting && sat ? mix(before, now, m.k) : max(now, before), mix(leans(sat ? was : act), leans(sitting ? act : was), m.k), w);
  { vec4 a[7], b[7]; lower(act, sitting, o, w, a); lower(was, sat, o, w, b); for (int i = 0; i < 7; i++) p[i] = m.k < 1. ? mix(b[i], a[i], m.k) : a[i]; }
  if (chair) { vec3 f = vec3(.085, .15 + m.ankle, -.44 * mix(1., m.s, .6)); p[3].xyz = f * vec3(-1., 1., 1.); p[4].xyz = f; p[5].xyz = vec3(.15, .1, 0.); p[6].xyz = vec3(.15, -.1, 0.); }
  vP0 = p[0]; vP1 = p[1]; vP2 = p[2]; vP3 = p[3]; vP4 = p[4]; vP5 = p[5]; vP6 = p[6]; vRoot = vec4(mix(aFrom.xyz, aTo.xyz, uMix), aFrom.w + turn * uMix); vGait = vec4(m.phase, m.v, m.spin, m.slope); vDo = vec4(slot, kind, act, was); vHas = vec4(gear, over == 2 || over == 3 || over == 5 || over == 9, skirt, (sitting ? 1 : 0) + (sat ? 2 : 0));
  vA = vec4(m.s, m.ankle, m.ball, m.chest); vB = vec4(m.neck, m.head, m.headZ, m.armX); vC = vec4(m.arm, m.up, m.fo, m.hand); vD = vec4(m.belly, m.hs, m.side, m.hips); vE = vec4(m.seed, m.brolly, m.k, m.move); vF = vec4(m.hipX, m.hip, m.knee, m.waist); vLuck = vec4(m.luck, m.whim, now, before);
}`
  // the rest reads that
  const known = /* glsl */`uniform highp sampler2D uStance;
${[STANCE, JOINTS].map(l => l.map((k, i) => `#define L_${k.toUpperCase()} ${i}`).join('\n')).join('\n')}
${TOOLS}${look}ivec2 home; /* their strip */ vec4 GOT(int i) { return texelFetch(uStance, home + ivec2(i & ${WIDE - 1}, i / ${WIDE}), 0); }
void measures() {
  vec4 a = GOT(L_GAIT); m.phase = a.x; m.v = a.y; m.spin = a.z; m.slope = a.w; a = GOT(L_A); m.s = a.x; m.ankle = a.y; m.ball = a.z; m.chest = a.w; a = GOT(L_B); m.neck = a.x; m.head = a.y; m.headZ = a.z; m.armX = a.w; a = GOT(L_C); m.arm = a.x; m.up = a.y; m.fo = a.z; m.hand = a.w;
  a = GOT(L_D); m.belly = a.x; m.hs = a.y; m.side = a.z; m.hips = a.w; a = GOT(L_E); m.seed = a.x; m.brolly = a.y; m.k = a.z; m.move = a.w; a = GOT(L_LUCK); m.luck = a.x; m.whim = a.y; m_t = uTime + m.seed * 611.;
}
`, steps = /* glsl */`
${top}${kept('out', JOINTS)}${known}${GAIT}
void main() {
  int at = gl_InstanceID; ${strip} home = ivec2(at % ${POSES}, at / ${POSES}) * ivec2(${WIDE}, ${HIGH}); measures(); vec4 F = GOT(L_F), l = GOT(L_LUCK), p[7], o[7]; m.hipX = F.x; m.hip = F.y; m.knee = F.z; m.waist = F.w; gait(o); for (int i = 0; i < 7; i++) p[i] = m.move > 0. ? mix(GOT(i), o[i], m.move) : GOT(i); // walking over what they do; whoever stands gets nothing of it, not even 0 x infinity
  vec3 back = p[2].xyz; vec4 Qp = euler(p[1].xyz), Qs = qmul(Qp, euler(back * .45)); mat3 M = axes(Qp); vec3 Jp = p[0].xyz, Js = Jp + M * vec3(0., m.waist - m.hip, .012 * m.s), Jc = Js + qrot(Qs, vec3(0., m.chest - m.waist, 0.)), H[2], K[2], A[2], Z[2]; vec2 rise;
  for (int i = 0; i < 2; i++) {
    H[i] = Jp + M[0] * S(i) * m.hipX; A[i] = p[3 + i].xyz; float o = -S(i) * (i == 0 ? p[0].w : p[1].w); vec3 pole = normalize(vec3(-sin(o), .35, -cos(o)) - M[2] * .4); K[i] = bend(H[i], A[i], m.hip - m.knee, m.knee - m.ankle, pole);
    vec3 e = K[i] - (H[i] + A[i]) * .5, d = H[i] - K[i]; Z[i] = dot(e, e) > 1e-6 ? -normalize(e) - pole * .15 : -pole; rise[i] = -atan(-d.z, d.y);
  }
  vHip = vec4(H[0], 0.); vHipR = vec4(H[1], 0.); vKnee = vec4(K[0], 0.); vKneeR = vec4(K[1], 0.); vFoot = vec4(A[0], 0.); vFootR = vec4(A[1], 0.); vBack = vec4(Z[0], 0.); vBackR = vec4(Z[1], 0.); vTurn = p[5]; vTurnR = p[6];
  vQp = Qp; vQs = Qs; vQc = qmul(Qs, euler(back * .55)); vJp = vec4(Jp, max(rise.x, rise.y) + .02); vJs = vec4(Js, min(rise.x, rise.y) - .02); vJc = vec4(Jc, l.z); vHead = vec4(vec3(p[2].w, p[3].w, p[4].w) + vec3(-.03, 0., 0.) - vec3(back.x * .7, back.y * .85 + p[1].y, back.z * .6), l.w); // looks ahead whatever the back does
}`, read = /* glsl */`${top}uniform highp sampler2D uLegs; out vec4 oOut;
${known}vec4 LEG(int i) { return texelFetch(uLegs, home + ivec2(i & ${WIDE - 1}, i / ${WIDE}), 0); }
`, body = /* glsl */`vec4 Qp, Qs, Qc, Qn, Qh; vec3 Jp, Js, Jc, Jn, Jh, head; vec2 rise; mat3 Mc;
void trunk() { Qp = LEG(L_QP); Qs = LEG(L_QS); Qc = LEG(L_QC); vec4 a = LEG(L_JP), b = LEG(L_JS); Jp = a.xyz; Js = b.xyz; rise = vec2(a.w, b.w); Jc = LEG(L_JC).xyz; head = LEG(L_HEAD).xyz; Mc = axes(Qc); }
void neck() { Qn = qmul(Qc, euler(head * .4)); Jn = Jc + Mc * vec3(0., m.neck - m.chest, .004 * m.s); Qh = qmul(Qn, euler(head * .6)); Jh = Jn + qrot(Qn, vec3(0., m.head - m.neck, m.headZ - .016 * m.s)); }
`, bones = /* glsl */`vec3 J, Y, Z, off, loc; vec4 turn; bool tied; float size;
`, which = `ivec2 at = ivec2(gl_FragCoord.xy), n = at / ivec2(${BONES / 2}, 4); home = n * ivec2(${WIDE}, ${HIGH}); int b = at.x % ${BONES / 2} + (at.y & 1) * ${BONES / 2}; bool place = (at.y & 2) != 0; ivec4 what = ivec4(GOT(L_DO) + .5); measures(); turn = vec4(0., 0., 0., 1.); off = loc = J = vec3(0.); size = m.s;`
  const upper = /* glsl */`${read}${body}${UPPER}
void main() {
  ivec2 at = ivec2(gl_FragCoord.xy); home = at / 4 * ivec2(${WIDE}, ${HIGH}); at &= 3; bool late = at.x < 2; ivec4 what = ivec4(GOT(L_DO) + .5), has = ivec4(GOT(L_HAS) + .5); measures(); trunk(); neck(); vec4 h[4];
  upper(late ? what.z : what.w, (has.w & (late ? 1 : 2)) != 0, late ? LEG(L_JC).w : LEG(L_HEAD).w, has.x, at.x & 1, has.y == 1, has.z == 1, LEG(L_FOOTR).xyz, h); oOut = h[at.y];
}`, people = /* glsl */`${read}${body}${bones}${SKELETON}
void main() {
  ${which} int act = what.z; trunk(); if (what.y == 5 && b > 0) discard; // that is a dog
  if (b == 0) {
    float shown = since(look(what.x, 11).w), blink = 1. - smoothstep(.05, .1, abs(fract(m_t / (3. + 2. * m.seed)) * (3. + 2. * m.seed) - .1)), k = m.whim, says = act == A_TALK ? smoothstep(-.2, .5, sin(m_t * .55 + k * 9.) + .6 * sin(m_t * .23 + k * 4.)) * (.35 + .65 * abs(sin(m_t * 9.) * sin(m_t * 5.3))) : 0.;
    oOut = place ? vec4(turnTo(m_t, 2.6, m.seed, .12) * .0034, act == A_LIE && m.seed > .4 ? 1. : blink, says, shown < 0. ? 1. : smoothstep(0., 1., shown)) : GOT(L_ROOT);
  } else { tied = false; Y = vec3(0., 1., 0.); Z = vec3(0., 0., 1.); bone(b, at, act, int(GOT(L_HAS).x + .5)); if (tied) turn = along(Y, Z); oOut = place ? vec4(J + qrot(turn, off), size) : qmul(turn, euler(loc)); }
}`, dogs = /* glsl */`${read}${bones}${DOGS}
void main() { ${which} if (what.y != 5 || b == 0) discard; dog(b, look(what.x, 7), what.z, what.w); oOut = place ? vec4(J, size) : euler(loc); }`
  const make = (vertexShader: string, fragmentShader: string, more = {}) => { const o = new Mesh(g, new ShaderMaterial({ glslVersion: GLSL3, uniforms: { ...u, ...more }, depthTest: false, depthWrite: false, vertexShader, fragmentShader })); o.frustumCulled = false; return o }, scene = (...o: Mesh[]) => { const s = new Scene(); s.add(...o); s.matrixWorldAutoUpdate = false; return s }
  const uStance = { value: stance.texture }, uLegs = { value: legs.texture }, uArm = { value: arms.texture }, stands = scene(make(lower, keep(STANCE))), goes = scene(make(steps, keep(JOINTS), { uStance })), holds = scene(make(plain, upper, { uStance, uLegs })), whole = scene(make(plain, people, { uStance, uLegs, uArm }), make(plain, dogs, { uStance }))
  const flat = new OrthographicCamera(), all = (renderer: WebGLRenderer, bones: WebGLRenderTarget, f: (s: Scene) => unknown) => { const back = renderer.getRenderTarget(), done = ([[stands, stance], [goes, legs], [holds, arms], [whole, bones]] as const).map(([s, to]) => { renderer.setRenderTarget(to); return f(s) }); renderer.setRenderTarget(back); return done }
  return { data, u, show(n: number) { g.instanceCount = n; b.clearUpdateRanges(); b.addUpdateRange(0, n * 20); b.needsUpdate = true },
    ready: (renderer: WebGLRenderer, bones: WebGLRenderTarget) => Promise.all(all(renderer, bones, s => renderer.compileAsync(s, flat))),
    draw(renderer: WebGLRenderer, bones: WebGLRenderTarget) { if (!g.instanceCount) return; const auto = renderer.autoClear; renderer.autoClear = true /* or the chip would first load what is there */; all(renderer, bones, s => renderer.render(s, flat)); renderer.autoClear = auto } }
}
