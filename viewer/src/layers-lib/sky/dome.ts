// The sky itself. Its colours are display values (not tone mapped), because three mixes fog after tone mapping
// and the two must meet at the horizon. With env = 1 it gives linear light for reflections instead.
import { BoxGeometry, DoubleSide, Mesh, ShaderMaterial, Vector2, Vector3 } from 'three'
/** Warm light of the city on the night sky, at the horizon. */
export const CITY = new Vector3(.13, .085, .05)

export function skyDome() {
  const v = () => ({ value: new Vector3() }), f = (value = 0) => ({ value })
  const material = new ShaderMaterial({
    side: DoubleSide, depthWrite: false,
    uniforms: {
      sun: v(), moon: v(), zenith: v(), horizon: v(), glow: v(), halo: v(), disc: v(), cloud: v(), ground: v(),
      glowAmount: f(), dark: f(), city: f(), env: f(), px: f(.001), drift: { value: new Vector2() },
    },
    // at the far plane, after everything solid, so only the sky you can see is shaded
    vertexShader: `varying vec3 d; void main() { d = position; gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.);
#ifdef USE_REVERSED_DEPTH_BUFFER
      gl_Position.z = 0.;
#else
      gl_Position.z = gl_Position.w;
#endif
    }`,
    fragmentShader: `uniform vec3 sun, moon, zenith, horizon, glow, halo, disc, cloud, ground; uniform float glowAmount, dark, city, env, px; uniform vec2 drift; varying vec3 d;
      float hash(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
      float noise(vec2 p) { vec2 i = floor(p), t = fract(p); t = t * t * (3. - 2. * t);
        return mix(mix(hash(vec3(i, 1.)), hash(vec3(i + vec2(1, 0), 1.)), t.x), mix(hash(vec3(i + vec2(0, 1), 1.)), hash(vec3(i + 1., 1.)), t.x), t.y); }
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
      void main() {
        vec3 v = normalize(d); float up = max(v.y, 0.), s = max(dot(v, sun), 0.);
        float t = .5 + .5 * dot(normalize(v.xz + 1e-5), normalize(sun.xz));
        vec3 c = mix(horizon, zenith, pow(smoothstep(0., .75, up), .65));
        c = mix(c, glow, glowAmount * (.25 * t * t + .75 * pow(t, 6.)) * exp(-up * 7.));
        c += halo * (.10 * pow(s, 6.) + .25 * pow(s, 80.)) * smoothstep(0., .2, up);
        c += vec3(${CITY.x}, ${CITY.y}, ${CITY.z}) * city * exp(-up * 11.);
        if (env > .5) {
          c = mix(c, vec3(dot(c, vec3(.3, .6, .1))), .35); c = mix(c, ground, smoothstep(0., -.08, v.y));
          gl_FragColor = vec4(pow(c, vec3(2.2)), 1.); return;
        }
        float r = length(v - moon), moonUp = dark * step(0., v.y);
        if (v.y > .015) {
          // thin high cloud, drifting slowly; gone at the horizon, where it would not meet the fog
          vec2 p = v.xz / (v.y + .12) * vec2(1.3, 3.1) + drift;
          float n = .55 * noise(p) + .3 * noise(p * 2.3 + 11.) + .15 * noise(p * 5.1 + 23.);
          float cover = smoothstep(.5, .85, n) * smoothstep(.015, .2, v.y);
          if (dark > 0.) c += vec3(.8, .85, 1.) * stars(v) * dark * smoothstep(.02, .18, v.y) * (1. - cover) * smoothstep(.01, .08, r);
          c = mix(c, cloud * (1. + .12 * pow(s, 4.)), cover * .55);
        }
        if (moonUp > 0.) {
          float face = smoothstep(.0095 + px, .0095 - px, r);
          c += vec3(.22, .27, .4) * (.55 * exp(-r * 55.) + .16 * exp(-r * 8.)) * moonUp;
          c = mix(c, vec3(.95, .94, .87) * (.86 + .28 * noise(v.xy * 260.) * noise(v.yz * 190.)), face * moonUp);
        }
        c = mix(c, disc, smoothstep(.99994, .99998, s) * smoothstep(-.002, .002, v.y));
        c += (fract(52.98 * fract(dot(gl_FragCoord.xy, vec2(.06711, .005837)))) - .5) / 255. * step(.001, up);
        gl_FragColor = vec4(c, 1.);
      }`,
  })
  const mesh = new Mesh(new BoxGeometry(20, 20, 20), material)
  mesh.frustumCulled = false; mesh.renderOrder = 1000
  return mesh
}
