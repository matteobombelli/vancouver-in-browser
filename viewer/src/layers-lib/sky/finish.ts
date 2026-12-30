// The very last pass: what a camera and a film would add to the picture that paint.ts has made. One program for all of it: motion blur, light sharpening, bloom, sun shafts, grading, vignette and a little noise against bands.
// Bloom and shafts come from two small pictures, worked out from the big one first: `near` (an eighth of its height, what is bright in it, spread over 16 pixels) and `wide` (half of that again, spread far; alpha = the shafts).
// The picture holds display colours, so a lamp is no brighter in it than a white wall: what is nearly white counts for many times more here, by night far more than by day.
// core/quality.ts takes bloom, shafts and motion blur away first when a computer is too slow.
import { HalfFloatType, LinearFilter, MathUtils, Matrix4, Quaternion, Vector2, Vector3, Vector4, type IUniform, type ShaderMaterial, WebGLRenderTarget } from 'three'
import type { Ctx } from '../../core/types'
import { air, day } from '../../core/day'
import { blur, quality } from '../../core/quality'
import { look, sunAt } from './light'

/** Seconds the shutter is open: things are drawn as long as the way they go in that time, whatever the frame rate. The longest streak, as a share of the picture's height. */
const OPEN = .014, LONGEST = .03
/** The blur comes in between these paces of the camera, metres and radians a second: walking (3 m/s) and looking round slowly stay sharp. */
const GOES = [4, 16], TURNS = [.25, 1.3]
/** By the height of the sun, degrees: contrast, saturation, tint of the shade r g b, tint of the light r g b, how much counts what is white and how steeply less what is not, bloom near and wide. */
const LOOKS = [
  [-12, .10, 1.00, .95, 1.00, 1.09, 1.03, 1.00, .95, 3.2, 10, .24, .30],
  [-4,  .13, 1.04, .94, .985, 1.08, 1.045, .995, .93, 3.2, 11, .24, .32],
  [2,   .13, 1.05, .945, .985, 1.07, 1.045, 1.00, .93, 3.0, 22, .24, .34],
  [12,  .12, 1.05, .965, .99, 1.05, 1.03, 1.00, .96, 3.5, 34, .22, .30],
  [28,  .10, 1.04, .985, .998, 1.025, 1.01, 1.00, .985, 3.0, 40, .20, .28],
]
const NOTHING = [0, .03, .94, .985, 1, 1.02, 1, 1, 1, 2, 40, .2, .28] // under a closed sky by day
const smooth = MathUtils.smoothstep, mix = MathUtils.lerp

export function finisher(ctx: Ctx, u: Record<string, IUniform>, pass: (shader: string, more: Record<string, IUniform>) => ShaderMaterial, step: (m: ShaderMaterial, to: WebGLRenderTarget | null) => void) {
  const small = () => new WebGLRenderTarget(1, 1, { type: HalfFloatType, depthBuffer: false, minFilter: LinearFilter, magFilter: LinearFilter }), near = small(), wide = small()
  const own = {
    uFrom: { value: null as unknown }, uNear: { value: near.texture }, uWide: { value: wide.texture }, uMany: { value: 64 }, uScale: { value: 8 }, uHot: { value: new Vector2(2, 40) },
    /** where the sun is in the picture, 0..1; z = strength of its shafts, w = width / height */ uRays: { value: new Vector4() }, uRayed: { value: new Vector3() },
    /** bloom near, wide; sharpening; vignette */ uAdd: { value: new Vector4(0, 0, .5, .1) }, uTone: { value: new Vector2(0, 1) }, uCool: { value: new Vector3(1, 1, 1) }, uWarm: { value: new Vector3(1, 1, 1) },
    /** from a point before the eye to where it was one opening of the shutter ago; most steps of the blur (0 = none) and its longest streak in pixels */ uWas: { value: new Matrix4() }, uBlur: { value: new Vector2() },
  }
  // loops go by a uniform: Direct3D's compiler would follow every step of a loop whose end it knows
  const bright = pass(/* glsl */`
uniform sampler2D uFrom; uniform int uMany; uniform float uScale; uniform vec2 uHot; uniform vec4 uRays;
void main() { // each pixel gets a tent over its own place and half of its neighbours', so that a lamp's glow moves with it instead of jumping from pixel to pixel
  vec2 at = gl_FragCoord.xy * uScale; vec3 sum = vec3(0.); float all = 0., sky = 0.;
  for (int i = 0; i < uMany; i++) {
    vec2 o = (vec2(i & 7, i >> 3) - 3.5) * uScale * .25, t = 1. - abs(o) / uScale; float w = t.x * t.y; all += w;
    vec3 c = textureLod(uFrom, (at + o) / uSize, 0.).rgb; float l = .5 * max(c.r, max(c.g, c.b)) + dot(c, vec3(.15, .28, .07)); sum += c * c * (pow(l, uHot.y) * uHot.x * w);
    if (uRays.z > 0. && (i & 9) == 0) sky += texelFetch(uDepth, clamp(ivec2(at + o), ivec2(0), ivec2(uSize) - 1), 0).r == SKY ? w * 4. : 0.;
  }
  vec2 d = (at / uSize - uRays.xy) * vec2(uRays.w, 1.); gl_FragColor = vec4(sum / all, min(sky / all, 1.) * exp(-26. * dot(d, d)));
}`, own)
  const spread = pass(/* glsl */`
uniform sampler2D uNear; uniform int uMany; uniform vec4 uRays;
void main() {
  vec2 px = 1. / vec2(textureSize(uNear, 0)), at = gl_FragCoord.xy * 2. * px; vec4 sum = vec4(0.);
  for (int i = 0; i < uMany; i++) { vec2 o = vec2(i & 15, i >> 4) * 2. - 15.; float r = dot(o, o); sum.rgb += textureLod(uNear, at + o * px, 0.).rgb * (.6 * .1286 * exp(-r / 9.9) + .4 * .0165 * exp(-r / 77.)); }
  if (uRays.z > 0.) { vec2 to = uRays.xy - at, d = to * vec2(uRays.w, 1.); for (int i = 0; i < uMany; i += 5) sum.a += textureLod(uNear, at + to * (float(i) + .5) / float(uMany), 0.).a * 5. / float(uMany); sum.a *= .25 + .75 * exp(-5. * length(d)); }
  gl_FragColor = sum;
}`, own)
  const last = pass(/* glsl */`
uniform sampler2D uFrom, uNear, uWide; uniform mat4 uWas; uniform vec2 uBlur; uniform vec3 uRayed, uCool, uWarm; uniform vec4 uAdd; uniform vec2 uTone;
float grey(vec3 c) { return dot(c, vec3(.3, .6, .1)); }
/** how far, in pixels, what stands 1 / i metres before the eye has come here while the shutter was open; s = the place in the picture, -1..1 */
vec2 way(vec2 s, float i) { vec3 q = (uWas * vec4(s * uLens.xy, -1., i)).xyz; return (s - q.xy / (max(-q.z, .05) * uLens.xy)) * .5 * uSize; }
float nigh(ivec2 p) { return max((raw(p) INVERSE + uLens.z) / uLens.w, 1e-6); }
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), end = ivec2(uSize) - 1; vec2 at = gl_FragCoord.xy / uSize, s = at * 2. - 1.; vec3 c = texelFetch(uFrom, p, 0).rgb;
  float dots = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))), still = 1.;
  if (uBlur.x > 0.) {
    float i0 = nigh(p); vec2 v = way(s, i0); float l = length(v), most = min(1., uBlur.y / max(l, .01)); v *= most; l *= most; still = 1. - clamp(l * .5 - .5, 0., 1.);
    if (l > 1.) { // along its own way; of what stands nearer only as much as comes past here itself, or towers would smear over what is far behind them
      vec3 sum = c; float all = 1., steps = min(ceil(l * .3) + 2., uBlur.x);
      for (float i = 0.; i < steps; i++) {
        float k = (i + dots) / steps - .5; vec2 o = gl_FragCoord.xy + v * k; float i1 = nigh(clamp(ivec2(o), ivec2(0), end));
        float w = i1 < i0 * 1.03 ? 1. : clamp((length(way(s, i1)) * most - 2. * abs(k) * l) / (.25 * l) + 1., 0., 1.);
        sum += textureLod(uFrom, o / uSize, 0.).rgb * w; all += w;
      }
      c = sum / all;
    }
  }
  // four samples a pixel, averaged, are a little soft
  float edge = 4. * grey(c); for (int i = 0; i < 4; i++) edge -= grey(texelFetch(uFrom, clamp(p + ivec2(i < 2 ? i * 2 - 1 : 0, i < 2 ? 0 : i * 2 - 5), ivec2(0), end), 0).rgb);
  c = max(c + clamp(edge * uAdd.z * .25, -.035, .035) * still, 0.);
  // light upon light, in amounts of light and not in display values
  if (uAdd.y > 0. || uRays_() > 0.) { vec4 far_ = textureLod(uWide, at, 0.); c = sqrt(1. - (1. - min(c * c, 1.)) * exp(-(textureLod(uNear, at, 0.).rgb * uAdd.x + far_.rgb * uAdd.y + uRayed * far_.a))); }
  c = min(c, 1.); float g = grey(c);
  c = mix(vec3(g), c, uTone.y) * mix(uCool, uWarm, smoothstep(.12, .85, g)); c = clamp(c, 0., 1.); c = mix(c, c * c * (3. - 2. * c), uTone.x);
  vec2 q = s * vec2(.62, .5); c *= 1. - uAdd.w * dot(q, q) * 1.6;
  gl_FragColor = vec4(c + (dots - .5) / 255., 1.);
}`.replace('uRays_()', 'max(uRayed.r, uRayed.g)'), own)

  // ---- the camera's way, by the clock: where it was one opening ago
  const KEEP = 24, way = Array.from({ length: KEEP }, () => ({ t: -1e9, at: new Vector3(), turn: new Quaternion() })); let n = 0, pace = 0, spin = 0
  const back = { at: new Vector3(), turn: new Quaternion() }, was = new Matrix4(), one = new Vector3(1, 1, 1), sun = new Vector3(), eye = new Vector3(); let hour = NaN, el = 0, strong = quality.look, last_ = 0, first = true
  function moved(now: number) {
    const { position: at, quaternion: turn } = ctx.camera, prev = way[(n + KEEP - 1) % KEEP], dt = now - prev.t, far = prev.at.distanceTo(at), angle = 2 * Math.acos(Math.min(Math.abs(prev.turn.dot(turn)), 1))
    // a jump to another place or another way of looking, or the page was hidden: nothing of what was before counts. A flight gathers pace over several frames, a jump has it at once
    if (!(dt < .25) || angle > .3 && angle / Math.max(dt, .004) > 4 * spin + 20 || far > 2 && far / Math.max(dt, .004) > 4 * pace + 400) { for (const w of way) w.t = -1e9; pace = spin = 0 }
    else if (dt > 0) { const k = 1 - Math.exp(-dt / .06); pace += (far / dt - pace) * k; spin += (angle / dt - spin) * k } // one step up a kerb is no flight
    if (dt <= 0) n--
    const w = way[n = (n + KEEP) % KEEP]; w.t = now; w.at.copy(at); w.turn.copy(turn); n = (n + 1) % KEEP
    const goes = smooth(pace, GOES[0], GOES[1]), turns = smooth(spin, TURNS[0], TURNS[1]); if (!blur.on || strong < 1 || goes + turns < .01) return false
    let i = n - 1, k = 0; const then = now - OPEN; for (; k < KEEP - 1; k++, i--) if (way[(i - 1 + 2 * KEEP) % KEEP].t <= then) break
    const a = way[(i - 1 + 2 * KEEP) % KEEP], b = way[(i + 2 * KEEP) % KEEP]; if (a.t < 0) return false
    const part = (then - a.t) / (b.t - a.t); back.at.lerpVectors(a.at, b.at, part).lerp(at, 1 - goes); back.turn.slerpQuaternions(a.turn, b.turn, part).slerp(turn, 1 - turns)
    was.compose(back.at.sub(at), back.turn, one).invert(); own.uWas.value.compose(eye.set(0, 0, 0), turn, one).premultiply(was); return true
  }
  /** the light of the hour and the weather */
  function grade() {
    if (day.hour !== hour) { hour = day.hour; el = sunAt(hour, sun) }
    let i = 0; while (i < LOOKS.length - 2 && el > LOOKS[i + 1][0]) i++
    const a = LOOKS[i], b = LOOKS[i + 1], t = MathUtils.clamp((el - a[0]) / (b[0] - a[0]), 0, 1), grey = Math.max(look.over, Math.min(air.low.y * 60, 1)) * smooth(el, -8, 6), f = (k: number) => mix(mix(a[k], b[k], t), NOTHING[k], grey)
    own.uTone.value.set(f(1), f(2)); own.uCool.value.set(f(3), f(4), f(5)); own.uWarm.value.set(f(6), f(7), f(8)); own.uHot.value.set(f(9), f(10)); own.uAdd.value.set(f(11) * strong, f(12) * strong, .55, .075 - .045 * Math.min(air.low.y * 60, 1))
    // the sun in the picture, or a little outside it
    const e = ctx.camera.projectionMatrix.elements, v = eye.copy(sun).applyQuaternion(back.turn.copy(ctx.camera.quaternion).invert()), x = v.x / -v.z * e[0], y = v.y / -v.z * e[5]
    const shafts = v.z < 0 && el > -1.5 ? strong * smooth(el, -1.5, 2) * (1 - look.lost) * (1 - smooth(Math.max(Math.abs(x), Math.abs(y)), .95, 1.4)) : 0
    own.uRays.value.set(x / 2 + .5, y / 2 + .5, shafts, e[5] / e[0]); own.uRayed.value.set(look.sun.r, look.sun.g, look.sun.b).multiplyScalar(.42 * shafts)
  }
  return {
    /** Before the scene is drawn. Are its depths wanted? `now` in ms, as the camera's way goes by it. */
    begin(now: number) {
      strong = MathUtils.clamp(strong + (quality.look ? 1 : -1) * MathUtils.clamp((now - last_) / 2000, 0, .1), 0, 1); last_ = now
      grade(); own.uBlur.value.x = moved(now / 1000) ? 11 : 0; return own.uBlur.value.x > 0 || own.uRays.value.z > 0
    },
    /** From this picture onto the canvas. */
    end(from: WebGLRenderTarget) {
      const { width: w, height: h } = from, k = Math.max(4, Math.round(h / 180)), W = Math.ceil(w / k), H = Math.ceil(h / k); if (near.width !== W || near.height !== H) { near.setSize(W, H); wide.setSize(Math.ceil(W / 2), Math.ceil(H / 2)) }
      own.uFrom.value = from.texture; own.uScale.value = k; own.uBlur.value.y = LONGEST * h
      if (strong > 0 || first) { own.uMany.value = 64; step(bright, near); own.uMany.value = 256; step(spread, wide); first = false }
      step(last, null)
    },
    programs: [[bright, near], [spread, wide], [last, null]] as [ShaderMaterial, WebGLRenderTarget | null][],
  }
}
