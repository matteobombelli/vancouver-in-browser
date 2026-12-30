// The sky itself. Its colours are display values (not tone mapped), because three mixes fog after tone mapping
// and the two must meet at the horizon. With env = 1 it gives linear light for reflections instead.
import { AIR, GLOW, airUniforms } from '../../core/day'
import { fancy } from '../../core/quality'
import { BoxGeometry, DoubleSide, LinearMipmapLinearFilter, Mesh, OrthographicCamera, PlaneGeometry, RepeatWrapping, Scene, ShaderMaterial, Vector2, Vector3, WebGLRenderTarget, type Texture, type WebGLRenderer } from 'three'
/** Warm light of the city on the night sky, at the horizon. */
export const CITY = new Vector3(.13, .085, .05)

/** Clouds seen from below, drawn once and repeating: r = heaped clouds, g = high streaks (both: how thick), b = fine wisps. */
export function cloudMap(renderer: WebGLRenderer) {
  const map = new WebGLRenderTarget(1024, 1024, { depthBuffer: false, generateMipmaps: true, minFilter: LinearMipmapLinearFilter, wrapS: RepeatWrapping, wrapT: RepeatWrapping })
  const quad = new Mesh(new PlaneGeometry(2, 2), new ShaderMaterial({ depthTest: false, uniforms: { steps: { value: 36 } }, vertexShader: 'varying vec2 v; void main() { v = uv; gl_Position = vec4(position.xy, 0., 1.); }', fragmentShader: /* glsl */`varying vec2 v;
float hash(vec2 p, float n, float s) { vec3 q = fract(vec3(mod(p, n), s).xyx * vec3(.1031, .1030, .0973) + s * .137); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p, vec2 n, float s) { p *= n; vec2 i = floor(p), f = fract(p); f = f * f * f * (f * (f * 6. - 15.) + 10.);
  #define H(a, b) hash(vec2(mod(i.x + a, n.x), mod(i.y + b, n.y)), 4096., s)
  return mix(mix(H(0., 0.), H(1., 0.), f.x), mix(H(0., 1.), H(1., 1.), f.x), f.y); }
uniform int steps;
void main() { // six noises of six octaves each, the later ones bent by the first two. In one loop, the end of which the compiler does not know: written out one by one they took it five times as long
  vec3 a = vec3(0.), b = vec3(0.);
  for (int j = 0; j < steps; j++) {
    int g = j / 6; float i = float(j - g * 6);
    vec2 p = v + (a.xy - .5) * (g == 2 ? vec2(.1) : g == 3 ? vec2(.06) : g == 4 ? vec2(.3, .05) : vec2(0.)), n = g < 2 ? vec2(4.) : g == 2 ? vec2(3.) : g == 3 ? vec2(7.) : g == 4 ? vec2(3., 11.) : vec2(24.);
    float o = noise(p, n * exp2(i), (g == 0 ? 3. : float(g) * 10. + 1.) + i); if (g == 3) o = 1. - abs(2. * o - 1.); o *= .5 * pow(g == 3 ? .52 : .5, i);
    a += o * vec3(g == 0, g == 1, g == 2); b += o * vec3(g == 3, g == 4, g == 5);
  }
  gl_FragColor = vec4(clamp(a.z * 1.15 + b.x * .55 - .42, 0., 1.), b.y, b.z, 1.);
}` })), scene = new Scene(); quad.frustumCulled = false; scene.add(quad)
  renderer.setRenderTarget(map); renderer.render(scene, new OrthographicCamera()); renderer.setRenderTarget(null); quad.geometry.dispose(); quad.material.dispose()
  return map.texture
}

/** `mirrored`: the one that glass, water and the light from the sky see. It has no stars, and only it is asked for light instead of colours. */
export function skyDome(clouds: Texture, mirrored = false) {
  const v = () => ({ value: new Vector3() }), f = (value = 0) => ({ value })
  const material = new ShaderMaterial({
    side: DoubleSide, depthWrite: false, defines: mirrored ? { MIRRORED: 1, GLARE: '1.' } : { GLARE: fancy ? '.6' : '1.' }, // the last pass adds the glare of the sun that one sees (finish.ts)
    uniforms: {
      sun: v(), moon: v(), zenith: v(), horizon: v(), glow: v(), halo: v(), disc: v(), cloud: v(), ground: v(),
      shadow: v(), glowAmount: f(), dark: f(), city: f(), env: f(), bright: f(1), px: f(.001), heaps: f(.55), drift: { value: new Vector2() }, clouds: { value: clouds },
      over: f(), thick: f(), roll: { value: new Vector2() }, haze: v(), ...airUniforms, // bad weather
    },
    // at the far plane, after everything solid, so only the sky you can see is shaded
    vertexShader: `varying vec3 d; void main() { d = position; gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.);
#ifdef USE_REVERSED_DEPTH_BUFFER
      gl_Position.z = 0.;
#else
      gl_Position.z = gl_Position.w;
#endif
    }`,
    fragmentShader: `${AIR}${GLOW} uniform vec3 haze, uAirGlow; uniform float over, thick; uniform vec2 roll;
      uniform vec3 sun, moon, zenith, horizon, glow, halo, disc, cloud, shadow, ground; uniform float glowAmount, dark, city, env, bright, px, heaps; uniform vec2 drift; uniform sampler2D clouds; varying vec3 d;
#ifndef MIRRORED
      float hash(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
      // one star in some cells of a cube around us; its size is in pixels, so it holds still and sharp
      float stars(vec3 v) {
        vec3 a = abs(v); float face; vec2 q; float m;
        if (a.y >= a.x && a.y >= a.z) { m = a.y; q = v.xz / m; face = 0.; }
        else if (a.x >= a.z) { m = a.x; q = v.yz / m; face = v.x > 0. ? 1. : 2.; }
        else { m = a.z; q = v.xy / m; face = v.z > 0. ? 3. : 4.; }
        vec2 cell = floor(q * 45.);
        float h = hash(vec3(cell, face + 7.));
        if (h > .09) return 0.;
        vec2 at = (cell + .25 + .5 * vec2(hash(vec3(cell, face + 17.)), hash(vec3(cell, face + 29.)))) / 45.;
        vec3 s = face == 0. ? vec3(at.x, 1., at.y) : face < 2.5 ? vec3(face == 1. ? 1. : -1., at) : vec3(at, face == 3. ? 1. : -1.);
        float mag = hash(vec3(cell, face + 41.));
        return smoothstep(1.5, .3, length(v - normalize(s)) / px) * (.18 + .82 * mag * mag * mag);
      }
#endif
      void main() {
        vec3 v = normalize(d); float up = max(v.y, 0.), s = max(dot(v, sun), 0.);
        float t = airGlow(dot(normalize(v.xz + 1e-5), normalize(sun.xz)));
        vec3 c = mix(horizon, zenith, pow(smoothstep(0., .75, up), .65));
        c = mix(c, glow, glowAmount * t * exp(-up * 7.));
        c += halo * (.10 * pow(s, 6.) + .25 * pow(s, 80.)) * smoothstep(0., .2, up) * GLARE;
        c += vec3(${CITY.x}, ${CITY.y}, ${CITY.z}) * city * exp(-up * 11.);
        float r = length(v - moon), moonUp = dark * step(0., v.y), cover = 0.;
        if (v.y > .004) {
          // heaped clouds on a flat ceiling, brighter on the side of the sun, grey where they are thick; above them thin streaks. All fade out into the haze at the horizon
          vec2 p = v.xz / (v.y + .07); float near = smoothstep(.004, .16, v.y);
          float d = texture2D(clouds, p * .085 + drift).r, d2 = texture2D(clouds, p * .085 + drift + sun.xz / (max(sun.y, 0.) + .35) * .007).r, fine = texture2D(clouds, p * .37 + drift * 1.7).b;
          float edge = d + (fine - .5) * .16, heap = smoothstep(1. - heaps, 1.17 - heaps, edge) * near;
          float high = smoothstep(.5, .8, texture2D(clouds, p.yx * vec2(.05, .11) + drift * .6).g) * .42 * near;
          c = mix(c, cloud, high * (1. - heap)); cover = max(heap, high);
          float lit = clamp(.62 + (d - d2) * 3.4 - .5 * smoothstep(1.05 - heaps, 1.5 - heaps, edge) + .25 * pow(s, 8.), 0., 1.);
          c = mix(c, mix(mix(shadow, horizon, .35 * (1. - near)), cloud, lit), heap * mix(.94, .8, dark));
#ifndef MIRRORED
          if (dark > 0.) c += vec3(.8, .85, 1.) * stars(v) * dark * smoothstep(.02, .18, v.y) * (1. - cover) * smoothstep(.01, .08, r);
#endif
        }
        if (over > 0.) { // the closed ceiling: rolls of low cloud, darker where they hang lower, all of it paler towards the horizon
          vec2 q = v.xz / (up + .11) * .5; float near = smoothstep(0., .1, up);
          vec4 a = texture2D(clouds, q * .11 - roll * .11), b = texture2D(clouds, q.yx * .27 - roll.yx * .33 + a.g * .06), c3 = texture2D(clouds, q * .7 - roll * .9);
          float lump = (a.r - .45) * .5 + (b.r - .45) * .34 + (c3.b - .5) * .12 + (b.g - .5) * .3; lump *= near * mix(1., .72, thick);
          vec3 lid = mix(horizon, zenith, smoothstep(0., .5, up)) * (1. - (.42 + .1 * thick) * clamp(lump, -.4, .8)) + halo * (.16 * pow(s, 5.) + .1 * pow(s, 40.)) * (1. - .7 * thick);
          lid += vec3(.142, .122, .108) * city * (.62 + .38 * exp(-up * 5.)) * (1. + .5 * lump); // the town's lamps from below
          c = mix(c, lid, over); cover = max(cover, over);
        }
        if (uAir.w > 0.) { // haze and fog up to the clouds, or through them
          float to = max(uAirUp.y > 0. ? max(uAirUp.x - 2.5 * uAirUp.w, cameraPosition.y + 60.) : 1500., 400.) / max(up, .004); float lose = exp(-airLoss(v * min(to, 60000.)) * uAir.w); c = mix((haze + uAirGlow * t) * airTint, c, lose); cover = max(cover, 1. - lose); moonUp *= lose;
        }
#ifdef MIRRORED
        if (env > .5) {
          c = mix(c, vec3(dot(c, vec3(.3, .6, .1))), .55); c *= vec3(1.03, .98, 1.); /* shade must not turn green */ c = mix(c, ground, smoothstep(0., -.08, v.y));
          gl_FragColor = vec4(pow(c, vec3(2.2)) * mix(1., bright, step(0., v.y)), 1.); return;
        }
#endif
        if (moonUp > 0.) {
          float face = smoothstep(.0095 + px, .0095 - px, r);
          c += vec3(.22, .27, .4) * (.55 * exp(-r * 55.) + .16 * exp(-r * 8.)) * moonUp * (1. - over);
          c = mix(c, vec3(.95, .94, .87) * (.8 + .4 * texture2D(clouds, v.xy * 14.).b * texture2D(clouds, v.yz * 9.).b), face * moonUp * (1. - smoothstep(.2, .7, over)));
        }
        c = mix(c, disc, smoothstep(.99994, .99998, s) * smoothstep(-.002, .002, v.y) * (over + uAir.y > 0. ? pow(1. - min(cover * over, 1.), 3.) : 1.));
        c += (fract(52.98 * fract(dot(gl_FragCoord.xy, vec2(.06711, .005837)))) - .5) / 255. * step(.001, up);
        gl_FragColor = vec4(c, 1.);
      }`,
  })
  const mesh = new Mesh(new BoxGeometry(20, 20, 20), material)
  mesh.frustumCulled = false; mesh.renderOrder = 1000
  return mesh
}
