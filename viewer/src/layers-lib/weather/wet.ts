import { KINDS } from '../ground/detail'
/** Wet streets, as GLSL for the last step of a frame (layers-lib/sky/paint.ts). The scene is there as a picture with depths; what lies flat, near by and under the open sky gets a film of water and puddles, and mirrors
 *  the picture above it. Asphalt is rough: it draws whatever it mirrors out into a long upright streak. So for each point the picture's column above it is walked through from bottom to top, in strips that already hold
 *  the average of 8 to 64 rows (STRIPS, a small pass of its own); each strip counts by how well its height, seen from the point, fits the mirror's angle. What the picture does not hold comes from the baked cube. */
export const LEVELS = 4
/** Rows of the strip picture for a picture `h` pixels high: level k has strips 8 << k pixels high; an empty row keeps the levels apart. */
export const strips = (h: number) => { const first: number[] = []; let y = 0; for (let k = 0; k < LEVELS; k++) { first.push(y); y += Math.ceil(h / (8 << k)) + 1 } return { first, rows: y } }
/** How much each kind of ground shines when wet. */
const SHINE: Record<string, number> = { asphalt: 1, lot: .95, lane: .95, drive: .8, path: .85, bike: .95, court: .7, sidewalk: .62, plaza: .66, apron: .6, patio: .55, steps: .5, kerb: .5, white: 1, yellow: 1, green: 1, pier: .5, deck: .5, board: .45, dirt: .3, trail: .22, gravel: .15, shoulder: .2, sand: .12 }
export const STRIPS = /* glsl */`
uniform vec4 uFirst; uniform float uDayNight;
void main() {
  float y = gl_FragCoord.y; int k = y < uFirst.y ? 0 : y < uFirst.z ? 1 : y < uFirst.w ? 2 : 3, step_ = 1 << k; int row = (int(y) - int(uFirst[k])) * 8 * step_, x = int(gl_FragCoord.x) * 2; vec4 sum = vec4(0.); float all = 0., lit = 0.; vec3 lamp = vec3(0.);
  if (row >= int(uSize.y)) { gl_FragColor = vec4(0.); return; }
  for (int i = 0; i < 16; i++) {
    ivec2 p = ivec2(x + (i & 1), row + (i * step_ >> 1)); p = min(p, ivec2(uSize) - 1); vec3 c = texelFetch(uPicture, p, 0).rgb; c *= c; float l = max(c.r, max(c.g, c.b));
    float s = smoothstep(.6, 1., l); lamp += c * s; lit += s;
    float w = l + .02; sum += vec4(c, (raw(p) + uLens.z) / uLens.w * w); all += w;
  }
  lit = 1. - lit / 16.; sum.rgb += lamp * uDayNight * (5. + 16. * lit * lit); // a lamp is far brighter than the picture can show; a small light more so than a lit window
  gl_FragColor = vec4(sum.rgb / 16., max(sum.a / all, 0.));
}`
export const WET = /* glsl */`
uniform sampler2D uStrips, uClass, uStreet; uniform vec2 uLeaf[4]; uniform vec4 uFirst; uniform mat3 uTurn; uniform vec3 uEye; uniform float uWet, uRain, uLying;
const float SHINE[${KINDS.length}] = float[](${KINDS.map(([k]) => (SHINE[k] ?? 0).toFixed(2)).join(', ')});
float wHash(vec2 p) { vec3 q = fract(p.xyx * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float wNoise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(wHash(i), wHash(i + vec2(1, 0)), f.x), mix(wHash(i + vec2(0, 1)), wHash(i + 1.), f.x), f.y) - .5; }
int kindAt(vec2 p) { vec2 l = floor(p / 500.), h = mod(l, 2.); return uLeaf[int(h.x + 2. * h.y)] == l ? int(texelFetch(uClass, ivec2(mod(floor(p * 4.), 4000.)), 0).r * 255. + .5) : -1; }
bool road(vec2 p) { int k = kindAt(p); return ${KINDS.flatMap(([k], i) => ['asphalt', 'white', 'yellow', 'green'].includes(k) ? ['k == ' + i] : []).join(' || ')}; }
/** Traffic in the snow: 0 = as it fell .. 1 = bare wet wheel track, at a place on the road p. The way of the street is the one of its grid's two along which the road goes on. */
float driven(vec2 p, float seed) {
  float t = /* as gGrid() in ground/detail.ts */ texelFetch(uStreet, ivec2((p + 6400.) / 50.), 0).r * (255. / 2. * .0174533); vec2 u = vec2(cos(t), sin(t)), v = vec2(u.y, -u.x);
  float r = 13. + 3. * seed; bool x = road(p + u * r) && road(p - u * r), y = road(p + v * r) && road(p - v * r); if (x == y) return .5 + .3 * seed;
  vec2 a = x ? v : u; float e = 14., wide = 0.; for (int s = -1; s < 2; s += 2) { float d = 14.; for (float i = 1.; i < 14.; i += 1.) if (!road(p + a * float(s) * i)) { d = i; break; } if (d < 14.) { float k = .5; for (int i = 0; i < 4; i++) { d += road(p + a * float(s) * (d - k)) ? 0. : -k; k *= .5; } } e = min(e, d); wide += d; }
  float busy = smoothstep(8., 13., wide), lane = busy > .5 ? mod(e - 2.2, 3.3) : wide * .5 - e, w = busy > .5 ? min(abs(lane - .85), abs(lane - 2.45)) : abs(lane - .8); w += .22 * seed;
  return max((1. - smoothstep(.16, .5, w)) * mix(.75, 1., busy), .35 * busy) * smoothstep(1.2, 2.4, e + .5 * seed);
}
/** slope of the water where drops have just fallen: one ring a cell, now here, now there */
vec2 rings(vec2 p, float much) {
  vec2 s = vec2(0.);
  for (int i = 0; i < 3; i++) {
    float size = .3 - .07 * float(i), shift = float(i) * 13.7; vec2 q = p / size + shift, c = floor(q); float t = uDayTime * (1.5 + .3 * float(i)) + wHash(c + shift) * 9., n = floor(t); t -= n;
    vec2 k = c + n * vec2(1.7, 3.1); if (wHash(k) > much) continue; vec2 d = q - c - .5 - .36 * (vec2(wHash(k + 5.), wHash(k + 9.)) - .5); float r = length(d), a = (r - .33 * t) * size / .011;
    s += d / max(r, .01) * sin(clamp(a, -3.14, 3.14)) * (1. - t) * (1. - t) * smoothstep(.5, .4, r);
  }
  return s;
}
vec3 mirrored(vec3 W, vec3 dir) { wetAt = W; return 1. - exp(-1.05 * mirror(dir, .3)); }
/** the light that reaches the eye from W by way of its wet surface. h = away from the eye, level; down = angle the eye looks down on W; mid = height of the angle a mirror would show; wide = how rough; flat_: also the plain mirror's picture */
void reflect_(vec3 W, vec2 h, float down, float mid, float wide, bool still, out vec3 rough, out vec3 plain) {
  float rP = length(W.xz - uEye.xz), top = min(mid + 3.4 * wide, 1.3), from = -down, one = (top - from) / 15., lod = clamp(log2(one * uSize.y * .5 / uLens.y / 8.), 0., 3.); int k = int(lod + .5);
  float base = exp(mid / wide), first = 1. / (1. + base), seen = first, lost = 0., last = from, a = 9., b = 0.; vec3 sum = vec3(0.); vec2 size = vec2(textureSize(uStrips, 0));
  for (int i = 0; i < 15; i++) {
    float e = from + one * (float(i) + .6); vec3 d = vec3(h.x * cos(e), sin(e), h.y * cos(e)) * uTurn; if (d.z > -.05) break;
    vec2 s = d.xy / (-d.z * uLens.xy) * .5 + .5; if (s.y >= 1. || s.x <= 0. || s.x >= 1.) break; if (s.y <= 0.) continue;
    vec4 t = textureLod(uStrips, vec2(s.x, (uFirst[k] + clamp(s.y * uSize.y / float(8 << k), .5, uSize.y / float(8 << k) - .5)) / size.y), 0.); float E = e;
    if (t.a > 2e-5) { float l = 1. / (t.a * -d.z), x = cos(e) * l - rP; if (x < .02) { if (x < -2.6) { last = e; continue; } t.rgb *= .06; x = .02; } /* under a car: its dark belly */ E = atan(uEye.y + sin(e) * l - W.y, x); }
    float now = 1. / (1. + base * exp(-E / wide)); if (E >= mid && a > 8.) { a = last; b = e; }
    last = e; if (now > seen) { float in_ = smoothstep(0., .07, s.x) * smoothstep(1., .93, s.x) * smoothstep(1., .86, s.y); sum += t.rgb * (now - seen) * in_; lost += (now - seen) * (1. - in_); seen = now; }
  }
  float up = max(mid, .05); vec3 cube = mirrored(W, vec3(h.x * cos(up), sin(up), h.y * cos(up)));
  rough = (sum + cube * (lost + 1. - seen)) / (1. - first); plain = rough;
  if (still) { // between two strips lies what a mirror would show: halve the way to it four times in the full picture
    plain = cube; if (a < 8.) { vec2 s = vec2(-1.); for (int i = 0; i < 5; i++) { float e = i < 4 ? (a + b) * .5 : b; vec3 d = vec3(h.x * cos(e), sin(e), h.y * cos(e)) * uTurn; vec2 q = d.xy / (-d.z * uLens.xy) * .5 + .5; float l = far(ivec2(q * uSize)) / -d.z, E = l > 0. && l < 50000. ? atan(uEye.y + sin(e) * l - W.y, cos(e) * l - rP) : e;
      if (E >= mid) { b = e; s = q; } else a = e; if (i == 4) s = q; }
      vec3 c = texelFetch(uPicture, clamp(ivec2(s * uSize), ivec2(0), ivec2(uSize) - 1), 0).rgb; c *= c; c *= 1. + uDayNight * 2. * smoothstep(.6, 1., max(c.r, max(c.g, c.b)));
      float l = far(ivec2(s * uSize)) / -normalize(vec3((s * 2. - 1.) * uLens.xy, -1.)).z, x = l * length((uTurn * normalize(vec3((s * 2. - 1.) * uLens.xy, -1.))).xz) - rP; if (l > 0. && x < .02 && x > -2.6) c *= .06;
      plain = mix(cube, c, smoothstep(0., .07, s.x) * smoothstep(1., .93, s.x) * smoothstep(1., .86, s.y)); }
  }
}
vec3 wetted(vec3 c, ivec2 p, float z) {
  if (!(z > 0. && z < 300.)) return c;
  vec3 P = vec3((gl_FragCoord.xy / uSize * 2. - 1.) * uLens.xy * z, -z), N = normalize(cross(dFdx(P), dFdy(P))), n = uTurn * N, W = uEye + uTurn * P; if (n.y < 0.) n = -n;
  float far_ = length(P), fade = 1. - smoothstep(140., 260., far_); if (fade <= 0. || W.y > uEye.y - .15) return c;
  vec4 o = overhead(W); if (o.w > 0. && o.x < -.4) return c; // a car, a person, a bench
  int kind = kindAt(W.xz); vec4 land = textureLod(uDayOpen, vec3(vec2(1., -1.) * (W.xz - uDayOpenBox.xy) * uDayOpenBox.z + .5, 0.), 0.); float shine = kind < 0 ? .7 * step(max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b)), .12) : SHINE[kind];
  if (uDayOpenBox.w > 0. && W.y - land.a > 3.5) shine = max(shine, .7); // decks and flat roofs
  bool known = o.w > 0. && abs(o.x) < .1 && shine > .4; if (known && n.y < .985) n = vec3(0., 1., 0.); float even = smoothstep(.95, .985, n.y);
  if (shine * even <= 0.) return c;
  float open = exposed(W + vec3(wNoise(W.xz * 3.1), 0., wNoise(W.zx * 2.7)) * .3), wet = uWet * open; if (wet < .01 && uLying < .05) return c;
  float gone = 0.; if (uLying > .05 && far_ < 110. && road(W.xz)) { gone = driven(W.xz, wNoise(W.xz * vec2(1.3, 1.1)) + .5 * wNoise(W.xz * 5.)) * (1. - smoothstep(70., 110., far_)) * smoothstep(.05, .3, uLying); c *= mix(vec3(1.), vec3(.5, .49, .48), gone); wet = max(wet, gone * .9); }
  float px = far_ * 2. * uLens.y / uSize.y, blot = wNoise(W.xz * .31) + .6 * wNoise(W.xz * .87) + .3 * wNoise(W.xz * 2.9);
  float pool = smoothstep(.34, .5, blot + .62 * o.z + .42 * wet - .3) * smoothstep(.45, .9, wet) * step(.55, shine) * (1. - smoothstep(70., 120., far_)) * (1. - smoothstep(.0, .8, o.y));
  wet = clamp(wet * 1.6 + blot * .5 - .3, 0., 1.) * smoothstep(0., .2, wet);
  vec3 V = normalize(uTurn * P); vec2 h = normalize(V.xz), side = vec2(-h.y, h.x), tilt = clamp(-n.xz / n.y, -.2, .2), ring = uRain > .002 && far_ < 45. ? rings(W.xz, min(.15 + 1.5 * sqrt(uRain), .95)) * smoothstep(.012, .003, px) : vec2(0.);
  float grain = (wNoise(W.xz * 38.) + wNoise(W.xz * 91.)) * smoothstep(.02, .004, px), film = shine * wet * fade;
  tilt += ring * mix(.02, .1, pool) + vec2(grain, grain * .3) * .045 * (1. - pool); h = normalize(h - side * 2. * dot(tilt, side) * clamp(-V.y, 0., 1.));
  float down = asin(clamp(-V.y, 0., 1.)), mid = clamp(down + 2. * dot(tilt, h), .004, 1.4), F = .02 + .98 * pow(1. - clamp(sin(mid), .0, 1.), 5.), much = F * mix(.72 * film, min(shine * 1.2, 1.) * fade, pool); if (much < .012) return c;
  vec3 a, b; reflect_(W, h, down, mid, mix(.05, .032, shine) * (1. + .5 * (1. - wet)), pool > .02, a, b);
  vec3 l = c * c * (1. - .3 * pool); float calm = pool * (1. - .8 * min(sqrt(uRain) * 1.3, 1.) * smoothstep(.002, .01, px)); return sqrt(max(mix(l, mix(a, b, calm), much * exp(-(uAir.x + uAir.y * .7) * far_)), 0.));
}
`
