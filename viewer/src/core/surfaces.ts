import { DataArrayTexture, DataTexture, GLSL3, Group, HalfFloatType, LinearFilter, LinearMipmapLinearFilter, Mesh, OrthographicCamera, PlaneGeometry, RawShaderMaterial, RepeatWrapping, type Texture, WebGLArrayRenderTarget, type WebGLRenderer, WebGLRenderTarget } from 'three'
/** Close-up surface textures, drawn once at start-up: nothing to download. Layer number -> metres one tile covers. */
export const SURFACES = { asphalt: 4, concrete: 3, brick: 1.8, stone: 2.4, stucco: 2, gravel: 2, membrane: 6, grass: 3, paver: 1.2, metal: 2.4, wood: 1.2, soil: 2 } as const
export const LAYER = Object.fromEntries(Object.keys(SURFACES).map((k, i) => [k, i])) as Record<keyof typeof SURFACES, number>
const n = Object.keys(SURFACES).length, plain = new DataArrayTexture(new Uint8Array(4 * n).map((_, i) => i % 4 === 3 ? 230 : 128), 1, 1, n); plain.needsUpdate = true
export const surfaceUniforms = { uSurf: { value: plain as Texture } }
/** surf(LAYER, metres): x = brightness (average 1), yz = slope of the surface along the two axes, w = roughness. Mipmapped, so it fades to plain far away. */
export const SURF = /* glsl */`
uniform sampler2DArray uSurf;
${Object.keys(SURFACES).map((k, i) => `#define SURF_${k.toUpperCase()} ${i}`).join('\n')}
const float SURF_SIZE[${n}] = float[${n}](${Object.values(SURFACES).map(v => v.toFixed(2)).join(', ')});
vec4 surf(int k, vec2 m) { vec4 t = texture(uSurf, vec3(m / SURF_SIZE[k], float(k))); return vec4(t.r * 2., (t.gb - .5) * 2., t.a); }
`
// Pass 1 writes brightness, height (millimetres) and roughness of one material; pass 2 turns height into slope. All noise wraps at the tile edge.
const PAINT = /* glsl */`
precision highp float; precision highp int;
out vec4 o;
const float PI = 3.14159265;
vec2 uv; float px, S; // position in the tile 0..1, one texel and the tile size in metres
float b = 1., h = 0., a = .9;
uniform sampler2D dice; // 512 x 512 random texels: a hash worked out in the shader takes over half a second to compile
vec4 hash(vec2 c, int seed) { return texelFetch(dice, (ivec2(c) + seed * ivec2(131, 269)) & 511, 0) * (255. / 256.); }
float noise(vec2 p, vec2 n, int seed) { p *= n; vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f);
  float x = hash(mod(i, n), seed).x, y = hash(mod(i + vec2(1, 0), n), seed).x, z = hash(mod(i + vec2(0, 1), n), seed).x, w = hash(mod(i + 1., n), seed).x;
  return mix(mix(x, y, f.x), mix(z, w, f.x), f.y); }
float fbm(vec2 p, float n, int seed) { return (noise(p, vec2(n), seed) * 4. + noise(p, vec2(n * 2.), seed + 1) * 2. + noise(p, vec2(n * 4.), seed + 2)) / 7.; }
/** distance in metres to the edges of a box of half size r around 0; positive inside */
float box(vec2 d, vec2 r) { vec2 q = r - abs(d); return min(q.x, q.y); }
float inside(float d) { return smoothstep(-.5, .5, d / (px * S)); }
float line(float d, float w) { return 1. - smoothstep(-.5, .5, (abs(d) - w * .5) / (px * S)); }
/** scattered cells: x = distance to the nearest point, y = how far inside its Voronoi cell (both in cells), zw = its random numbers */
vec4 cells(vec2 p, float n, int seed) { p *= n; vec2 i = floor(p); float d1 = 9., d2 = 9.; vec2 r = vec2(0);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec2 c = i + vec2(x, y); vec4 q = hash(mod(c, n), seed);
    float d = length(c + .1 + .8 * q.xy - p); if (d < d1) { d2 = d1; d1 = d; r = q.zw; } else d2 = min(d2, d); }
  return vec4(d1, d2 - d1, r); }
/** overlapping pieces, one a cell, turned any way: returns the top one's height 0..1 (0 = gap) and its random number */
vec2 pieces(float n, vec2 r, int seed, float spread) { vec2 p = uv * n, i = floor(p), top = vec2(0);
  for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) { vec2 c = i + vec2(x, y); vec4 q = hash(mod(c, n), seed), t = hash(mod(c, n), seed + 7);
    float an = (t.x - .5) * spread; vec2 d = p - c - q.xy; d = vec2(d.x * cos(an) + d.y * sin(an), d.y * cos(an) - d.x * sin(an));
    vec2 size = r * (.7 + .6 * t.yz); float e = box(d, size) / min(size.x, size.y) + (noise(uv, vec2(n * 3.), seed + 9) - .5) * .5;
    if (e > 0.) { float z = .15 + .7 * q.z + min(e, .3) * .5 + d.x * (t.w - .5) * .3; if (z > top.x) top = vec2(z, q.w); } }
  return top; }

void asphalt() {
  vec4 s = cells(uv, 260., 1), t = cells(uv, 110., 2);
  float stone = smoothstep(.45, .2, s.x), big = smoothstep(.42, .25, t.x) * step(.55, t.z);
  b = .92 + .2 * (noise(uv, vec2(512), 3) - .5) + stone * (s.z - .35) * .75 + big * (t.w - .3) * .6 + .16 * (fbm(uv, 5., 4) - .5);
  h = stone * 1.5 + big * 2. + noise(uv, vec2(256), 5);
  vec2 w = uv + (vec2(fbm(uv, 12., 6), fbm(uv, 12., 9)) - .5) * .12;
  float crack = line(cells(w, 4., 12).y * S / 8., .006) * smoothstep(.48, .6, fbm(uv, 5., 13));
  b *= 1. - .3 * crack; h -= 2.5 * crack;
  a = .92;
}
void concrete() {
  vec4 s = cells(uv, 140., 21);
  float pit = smoothstep(.26, .06, s.x) * smoothstep(.8, 1., s.z);
  b = 1. + .09 * (noise(uv, vec2(512), 22) - .5) + .13 * (fbm(uv, 24., 23) - .5) + .16 * (fbm(uv, 4., 26) - .5) - .07 * smoothstep(.58, .75, fbm(uv, 7., 29)) - .4 * pit;
  h = 1.2 * fbm(uv, 64., 32) + .4 * noise(uv, vec2(384), 35) - 3. * pit; a = .82;
}
void brick() {
  vec2 p = vec2(uv.x * 9., uv.y * 24.); float row = floor(p.y); p.x += .5 * mod(row, 2.);
  vec2 id = vec2(mod(floor(p.x), 9.), row), d = (fract(p) - .5) * vec2(.2, .075); vec4 q = hash(id, 41), r = hash(id, 42);
  float e = box(d, vec2(.095, .0325)) + (noise(uv, vec2(160), 43) - .5) * .003, m = inside(e);
  float face = .93 + (q.x - .5) * .4 + (r.x > .85 ? -.17 : 0.) + .3 * (fbm(uv, 48., 44) - .5) + .2 * (noise(uv, vec2(300), 47) - .5);
  b = mix(1.3 + .25 * (noise(uv, vec2(384), 48) - .5), face, m);
  h = mix(.8 * noise(uv, vec2(300), 49), 7. + 2. * fbm(uv, 40., 50) + q.y - 2. * smoothstep(.006, 0., e), m); a = mix(.95, .8 + .1 * q.z, m);
}
void stone() {
  float y = uv.y * S, y0 = 0., hh = .35; int row = 0;
  float H[8] = float[8](.35, .25, .3, .3, .35, .2, .35, .3);
  for (; row < 7 && y >= y0 + H[row]; row++) y0 += H[row];
  hh = H[row];
  float n = 3. + floor(hash(vec2(row, 0), 51).x * 2.999), x = uv.x * n + hash(vec2(row, 1), 52).x, i = floor(x);
  #define JOINT(j) (j + (hash(vec2(mod(j, n), float(row)), 53).x - .5) * .6)
  if (x < JOINT(i)) i -= 1.; else if (x > JOINT(i + 1.)) i += 1.;
  float l = (x - JOINT(i)) * S / n, r = (JOINT(i + 1.) - x) * S / n, e = min(min(l, r), min(y - y0, y0 + hh - y)) - .004;
  vec4 q = hash(vec2(mod(i, n), row), 54); float m = inside(e + (noise(uv, vec2(200), 55) - .5) * .004);
  b = mix(.72, 1.02 + (q.x - .5) * .28 + .28 * (fbm(uv + q.yz, 16., 56) - .5) + .2 * (noise(uv, vec2(256), 59) - .5), m);
  h = mix(0., 5. + 5. * fbm(uv, 24., 60) + 2. * noise(uv, vec2(160), 63) - 3. * smoothstep(.015, 0., e), m); a = .85;
}
void stucco() {
  vec4 s = cells(uv + (vec2(noise(uv, vec2(96), 71), noise(uv, vec2(96), 72)) - .5) * .012, 120., 73);
  float dab = smoothstep(.75, .15, s.x);
  h = 3. * dab * (.4 + s.z) + 1.5 * noise(uv, vec2(220), 74) + 2. * fbm(uv, 20., 75);
  b = .9 + .1 * dab + .1 * (noise(uv, vec2(400), 78) - .5) + .1 * (fbm(uv, 3., 79) - .5); a = .93;
}
void gravel() {
  b = .55 + .5 * (noise(uv, vec2(256), 81) - .5); h = 4. * noise(uv, vec2(160), 82);
  for (int l = 0; l < 2; l++) { float n = l == 0 ? 80. : 62.;
    vec4 s = cells(uv + (vec2(noise(uv, vec2(128), 83 + l), noise(uv, vec2(128), 85 + l)) - .5) * .008, n, 87 + l);
    float R = .42 + .2 * s.w, t = s.x / R; if (t >= 1.) continue;
    float z = 5. + 6. * s.z + 13. * sqrt(1. - t * t);
    if (z > h) { h = z; b = (.62 + .9 * s.z * s.z + .2 * (noise(uv, vec2(384), 89) - .5)) * (1. - .25 * t * t * t); } }
  a = .9;
}
void membrane() {
  float y = uv.y * 6., row = floor(y), f = fract(y);                 // strips 1 m wide, lapped along their lower edge
  float x = fract(uv.x - hash(vec2(row, 0), 91).x) * S;               // one end lap a strip
  float lap = smoothstep(.1, .09, f), end = smoothstep(.1, .09, x);
  b = 1. + .35 * (noise(uv, vec2(512), 92) - .5) + .2 * (noise(uv, vec2(256), 93) - .5) + .12 * (fbm(uv, 7., 94) - .5) + (hash(vec2(row, 1), 97).x - .5) * .1;
  h = max(lap, end) * 5. + 1.2 * noise(uv, vec2(256), 98) + 3. * fbm(uv, 10., 99);
  b *= 1. + .12 * max(lap, end) - .45 * max(line((f - .103) * 1., .016), line(x - .103, .016));
  for (int i = 0; i < 3; i++) { vec4 q = hash(vec2(i, 5), 102), r = hash(vec2(i, 6), 103); vec2 d = (fract(uv - q.xy + .5) - .5) * S;
    float e = box(d, .2 + q.zw * vec2(.45, .25)), m = inside(e);
    b = mix(b, b * (r.x < .5 ? .9 : 1.07), m) * (1. - .15 * line(e, .025)); h += 4. * m; }
  a = .85;
}
void grass() {
  float clump = smoothstep(.3, .7, fbm(uv, 14., 111)), patchy = fbm(uv, 4., 114);
  b = .45 + .2 * (noise(uv, vec2(256), 117) - .5); h = 6. * noise(uv, vec2(128), 118);
  for (int l = 0; l < 3; l++) { vec2 t = pieces(l == 2 ? 100. : 80., vec2(.09, .95), 120 + 11 * l, l == 2 ? 6.3 : 2.6);
    float z = t.x * (14. + 14. * clump) + float(l) * 3.; if (t.x > 0. && z > h) { h = z; b = .65 + .65 * t.x + .5 * (t.y - .5); } }
  b = mix(1., b, .85) * (.86 + .28 * clump) * (1. + .2 * (patchy - .5)); a = .95;
}
void paver() {
  vec2 p = uv * 12., c = floor(p); float m = mod(c.x - c.y, 4.); bool up = m > 1.5;   // herringbone of 200 x 100 mm
  vec2 org = c - (m == 1. ? vec2(1, 0) : m == 2. ? vec2(0, 1) : vec2(0)), size = up ? vec2(1, 2) : vec2(2, 1);
  vec2 d = (p - org - size * .5) * .1; vec4 q = hash(mod(org, 12.), 131);
  float e = box(d, size * .05 - .0025), s = inside(e);
  b = mix(.62, 1.03 + (q.x - .5) * .34 + .25 * (noise(uv, vec2(384), 132) - .5) + .15 * (fbm(uv, 16., 133) - .5), s);
  h = mix(0., 5. + q.y + noise(uv, vec2(200), 136) - 2. * smoothstep(.008, 0., e), s); a = .86;
}
void metal() {
  float x = fract(uv.x * 6.) * .4 - .2;                                // standing seams 400 mm apart
  float rib = smoothstep(.02, .008, abs(x)), stiff = smoothstep(.02, 0., abs(abs(x) - .067));
  h = 22. * rib + 1.5 * stiff + 2.5 * fbm(uv, 4., 141);
  b = 1. + .1 * (noise(uv, vec2(120, 3), 144) - .5) + .08 * (fbm(uv, 6., 145) - .5) + .05 * (noise(uv, vec2(512), 148) - .5) + .1 * rib - .28 * line(abs(x) - .019, .01);
  a = .38 + .15 * fbm(uv, 12., 149);
}
void wood() {
  float y = uv.y * 8., row = floor(y), f = fract(y);                   // 150 mm of each board shows
  vec4 q = hash(vec2(row, 0), 151); float x = fract(uv.x - q.x);
  float warp = fbm(uv, 6., 152), grain = noise(uv + vec2(q.y, warp * .06), vec2(5, 180), 155);
  float fine = noise(uv + vec2(0, warp * .03), vec2(40, 384), 156), butt = line((x - .5) * S, .004);
  b = 1.04 + (q.z - .5) * .16 + .3 * (grain - .5) + .2 * (fine - .5) - .5 * smoothstep(.09, .03, f) - .4 * butt;
  h = 12. * min(1. - f, f * 9.) + .8 * grain + .4 * fine - 3. * butt; a = .7;
}
void soil() {
  b = .5 + .5 * (noise(uv, vec2(256), 161) - .5); h = 8. * fbm(uv, 64., 162);
  for (int l = 0; l < 2; l++) { vec2 t = pieces(l == 0 ? 56. : 40., vec2(.75, .27), 165 + 11 * l, 3.2);
    float z = t.x * 22. + float(l) * 5.; if (t.x > 0. && z > h) { h = z; b = .6 + 1.1 * t.y * t.y + .25 * t.x + .3 * (noise(uv, vec2(64, 384), 190) - .5); } }
  b *= .85 + .3 * fbm(uv, 5., 191); a = .95;
}
`
const SLOPE = /* glsl */`
precision highp float; precision highp int;
uniform sampler2D map; uniform float gain, step; out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  #define T(x, y) texelFetch(map, (p + ivec2(x, y)) & 511, 0)
  vec4 t = T(0, 0);
  vec2 s = vec2(T(1, 0).g - T(-1, 0).g, T(0, 1).g - T(0, -1).g) * .001 / (2. * step);
  o = vec4(t.r * .5 * gain, clamp(s, -1., 1.) * .5 + .5, t.b);
}`
/** one small program a material: all twelve in one took half a second more to build */
const paintOne = (name: string, size: number) => `${PAINT}void main() { S = ${size.toFixed(2)}; px = 1. / 512.; uv = gl_FragCoord.xy * px; ${name}(); o = vec4(b, h, a, 1); }`
/** what brings each layer's mean brightness to 1, measured with data/work/S1/sheet.mjs (the random numbers are seeded, so it is the same everywhere) */
const GAIN = [1.029, 1.010, 1.040, 0.970, 1.043, 1.157, 1.003, 1.111, 1.003, 1.006, 1.021, 0.959]
/** Draw the textures. Called once by main.ts. The shaders build off the main thread and one layer is drawn a frame, so for the first moments every surface is plain. */
export async function buildSurfaces(renderer: WebGLRenderer) {
  const out = new WebGLArrayRenderTarget(512, 512, n, { depthBuffer: false }), tmp = new WebGLRenderTarget(512, 512, { depthBuffer: false, type: HalfFloatType })
  Object.assign(out.texture, { wrapS: RepeatWrapping, wrapT: RepeatWrapping, minFilter: LinearMipmapLinearFilter, magFilter: LinearFilter, generateMipmaps: true, anisotropy: 8 })
  let seed = 0; const random = new Uint8Array(512 * 512 * 4)
  for (let i = 0; i < random.length; i++) { let t = seed = seed + 0x6d2b79f5 | 0; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); random[i] = (t ^ t >>> 14) >>> 24 }
  const dice = new DataTexture(random, 512, 512); dice.needsUpdate = true
  const make = (fragmentShader: string, uniforms: Record<string, { value: any }>) => new RawShaderMaterial({ glslVersion: GLSL3, uniforms, fragmentShader, depthTest: false, depthWrite: false,
    vertexShader: 'in vec3 position; void main() { gl_Position = vec4(position.xy, 0, 1); }' })
  const paints = Object.entries(SURFACES).map(([name, size]) => make(paintOne(name, size), { dice: { value: dice } }))
  const slope = make(SLOPE, { map: { value: tmp.texture }, gain: { value: 1 }, step: { value: 1 } })
  const plane = new PlaneGeometry(2, 2), quad = new Mesh(plane, slope), camera = new OrthographicCamera(), all = new Group()
  for (const m of [...paints, slope]) all.add(new Mesh(plane, m))
  const bound = () => [renderer.getRenderTarget(), renderer.getActiveCubeFace(), renderer.getActiveMipmapLevel()] as const
  let before = bound(); renderer.setRenderTarget(tmp) // the program depends on what it draws into
  const ready = renderer.compileAsync(all, camera); renderer.setRenderTarget(...before)
  await ready
  for (const [i, size] of Object.values(SURFACES).entries()) {
    await new Promise(requestAnimationFrame)
    before = bound()
    const check = renderer.debug.checkShaderErrors; renderer.debug.checkShaderErrors = false // asking for the log waits for the graphics process
    quad.material = paints[i]; renderer.setRenderTarget(tmp); renderer.render(quad, camera)
    slope.uniforms.gain.value = GAIN[i]; slope.uniforms.step.value = size / 512; quad.material = slope
    out.texture.mipmapsAutoUpdate = i === n - 1 // one mipmap build for the whole array, after the last layer
    renderer.setRenderTarget(out, i); renderer.render(quad, camera)
    renderer.setRenderTarget(...before); renderer.debug.checkShaderErrors = check
  }
  tmp.dispose(); dice.dispose(); plane.dispose(); for (const m of [...paints, slope]) m.dispose()
  surfaceUniforms.uSurf.value = out.texture
}
