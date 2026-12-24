import { DataArrayTexture, DataTexture, FloatType, LinearFilter, NearestFilter, RedFormat, RGBAFormat, ShaderMaterial, UniformsLib, UniformsUtils, type Texture } from 'three'
import { DAY, day } from '../../core/day'
import { SURF, surfaceUniforms } from '../../core/surfaces'
import { ROOMS, SPECKLE } from './state'
import { MAT, UNIT } from './maker'
import { T } from './plan'
import { H, W } from './text'
// How rooms are painted and lit. Everything is worked out per pixel from one row of numbers a room: no light maps, no shadow maps of our own.
export const TEXELS = 15, SHADE = 64   // numbers a room / 4; width of a room's plan of what stands on the floor, in pixels
/** One row a room. 0 origin seen from the camera, camera inside | 1 cos, sin, width, depth | 2 height, set-back of the glass, door head, how far sliding leaves go | 3 door left, right, how far open, kind | 4 lamps across, lamps deep, their height, softness
 *  5 lamp light, lamps on | 6 glass left, right, sill, head | 7 light from everywhere, which side wall has a second window (1 right, -1 left, 0 none) | 8 first bay, pitch, glass from, to (share of a bay) | 9 wall colour, panes | 10 ceiling colour, crossing over | 11 floor colour, spare
 *  12 second window of a corner shop, as 6 | 13 its bays, as 8 | 14 set-back of its glass, panes, spare: all in the frame of that wall, x from the left as seen from its street, z out to it */
export const roomData = new Float32Array(ROOMS * TEXELS * 4), roomTex = new DataTexture(roomData, TEXELS, ROOMS, RGBAFormat, FloatType)
roomTex.minFilter = roomTex.magFilter = NearestFilter; roomTex.needsUpdate = true
/** What stands on each floor, from above: 0 free, 255 covered. */
export const shadeData = new Uint8Array(SHADE * SHADE * ROOMS), shadeTex = new DataArrayTexture(shadeData, SHADE, SHADE, ROOMS)
shadeTex.format = RedFormat; shadeTex.minFilter = shadeTex.magFilter = LinearFilter; shadeTex.unpackAlignment = 1; shadeTex.needsUpdate = true
// per material: picture from core/surfaces.ts, times its scale, how strongly it shows, how rough (0 = a mirror)
const TABLE: Record<keyof typeof MAT, [string, number, number, number]> = {
  paint: ['PLASTER', 1, .7, .9], wood: ['OAK', 1, 1, .5], planks: ['FLOOR', 1, 1, .4], tile: ['FLOOR_TILE', 1, 1, .3], subway: ['PLASTER', 1, .2, .15], concrete: ['CONCRETE', 1, .8, .55], carpet: ['CARPET', 1, .9, 1], brick: ['BRICK_BROWN', 1, 1, .95], ceiling: ['CEILING', 1, 1, .95],
  metal: ['PLASTER', 2, .15, .3], gloss: ['PLASTER', 1, 0, .25], fabric: ['CARPET', 3, .6, 1], lamp: ['PLASTER', 1, 0, 1], text: ['PLASTER', 1, 0, .9], art: ['PLASTER', 1, 0, .6], books: ['PLASTER', 1, 0, .8], goods: ['PLASTER', 1, 0, .7], leaf: ['PLASTER', 1, 0, .6], mirror: ['PLASTER', 1, 0, 0], screen: ['PLASTER', 1, 0, 1],
  rug: ['CARPET', 1, .8, 1], view: ['PLASTER', 1, 0, 1], terrazzo: ['PLASTER', 1, .3, .25], marble: ['GRANITE', 1, .5, .12], checker: ['PLASTER', 1, .6, .25], slats: ['OAK', 1, .8, .6], wallpaper: ['PLASTER', 1, .5, .9], herringbone: ['OAK', 1, .9, .4], hex: ['PLASTER', 1, .3, .3], label: ['PLASTER', 1, 0, .45],
  blind: ['PLASTER', 1, 0, .9], cork: ['PLASTER', .5, .8, 1], bottle: ['PLASTER', 1, 0, .15], glassy: ['PLASTER', 1, 0, .05],
}
const rows = Object.keys(MAT).map(k => TABLE[k as keyof typeof MAT]), floats = (name: string, a: number[]) => `const float ${name}[${a.length}] = float[${a.length}](${a.map(v => v.toFixed(3)).join(', ')});\n`
const ROOM = 'uniform highp sampler2D uRooms;\n#define ROOM(k) texelFetch(uRooms, ivec2(k, vSlot), 0)\n'

const vertex = /* glsl */`
attribute vec4 aCol, aInfo; uniform highp sampler2D uRooms;
varying vec3 vP, vN; varying vec2 vUv; varying vec4 vCol; flat varying vec3 vEye; flat varying int vSlot, vMat;
void main() {
  int s = int(aInfo.x + .5), leaf = int(aInfo.y + .5); vSlot = s; vMat = int(aInfo.z + .5);
  vec4 o = texelFetch(uRooms, ivec2(0, s), 0), f = texelFetch(uRooms, ivec2(1, s), 0), d = texelFetch(uRooms, ivec2(3, s), 0);
  vec3 p = position / ${UNIT}., n = normal;
  if (leaf > 0) { // a door leaf: 1 and 2 turn into the room about their outer edge, 3 and 4 slide apart
    vec4 h = texelFetch(uRooms, ivec2(2, s), 0);
    if (leaf < 3) { float a = d.z * 1.5 * (leaf == 1 ? 1. : -1.), c = cos(a), q = sin(a), x0 = leaf == 1 ? d.x : d.y; vec2 r = vec2(p.x - x0, p.z + h.y); p.xz = vec2(x0 + r.x * c + r.y * q, -h.y - r.x * q + r.y * c); n.xz = vec2(n.x * c + n.z * q, -n.x * q + n.z * c); }
    else p.x += (leaf == 3 ? -1. : 1.) * d.z * h.w;
  }
  vP = p; vN = n; vCol = vec4(pow(aCol.rgb / 255., vec3(2.2)), aCol.a / 255.); vUv = uv / ${UNIT}.;
  vEye = vec3(-o.x * f.x + o.z * f.y, -o.y, -o.x * f.y - o.z * f.x);
  vec3 w = o.xyz + vec3(p.x * f.x + p.z * f.y, p.y, -p.x * f.y + p.z * f.x);
  gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * w, 1.);
  if (o.w > .5 && vMat == ${MAT.view} && aCol.a > 254.) gl_Position = vec4(2., 2., 2., 1.); // the light in the other window: from inside one sees the street itself
  if (o.w > .5) gl_Position.z = NEARER; // the camera stands in this room: it beats whatever the city has here
}`
const fragment = /* glsl */`
precision highp sampler2DArray;
#define DAY_INDOORS // no open sky in here: lamps and the light that falls through the glass (core/day.ts)
${ROOM}${DAY}${SURF}
#include <common>
#include <packing>
#include <lights_pars_begin>
#include <shadowmap_pars_fragment>
#if NUM_DIR_LIGHT_SHADOWS > 0
uniform mat4 directionalShadowMatrix[NUM_DIR_LIGHT_SHADOWS];
#endif
uniform sampler2DArray uShade; uniform sampler2D uWords;
varying vec3 vP, vN; varying vec2 vUv; varying vec4 vCol; flat varying vec3 vEye; flat varying int vSlot, vMat;
const int PICTURE[${rows.length}] = int[${rows.length}](${rows.map(r => 'SURF_' + r[0]).join(', ')});
${floats('SCALE', rows.map(r => r[1]))}${floats('HOLD', rows.map(r => r[2]))}${floats('ROUGH', rows.map(r => r[3]))}
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 hash3(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yxz + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
/** 1 within half a width w of 0, softened by the pixel size f */
float bar(float x, float w, float f) { return clamp((w * .5 - abs(x)) / max(f, 1e-5) + .5, 0., 1.) * min(1., w / max(f, 1e-5)); }
vec3 world(vec3 v, vec4 f) { return vec3(v.x * f.x + v.z * f.y, v.y, -v.x * f.y + v.z * f.x); }
vec3 local(vec3 v, vec4 f) { return vec3(v.x * f.x - v.z * f.y, v.y, v.x * f.y + v.z * f.x); }
/** the shadow of the city at a point given relative to the camera */
float outside(vec3 w) {
#if NUM_DIR_LIGHT_SHADOWS > 0
  vec4 c = directionalShadowMatrix[0] * vec4(w + cameraPosition, 1.);
  return getShadow(directionalShadowMap[0], directionalLightShadows[0].shadowMapSize, directionalLightShadows[0].shadowIntensity, directionalLightShadows[0].shadowBias, directionalLightShadows[0].shadowRadius, c);
#else
  return 1.;
#endif
}
vec3 edge(vec3 a, vec3 b) { float x = dot(a, b), y = abs(x), v = (.8543985 + (.4965155 + .0145206 * y) * y) / (3.417594 + (4.1616724 + y) * y); return cross(a, b) * (x > 0. ? v : .5 * inversesqrt(max(1. - x * x, 1e-7)) - v); }
/** how much of what a surface sees is this rectangle of the front, 0..1 */
float pane(vec3 p, vec3 n, vec4 g, float z) {
  vec3 a = normalize(vec3(g.x, g.z, z) - p), b = normalize(vec3(g.y, g.z, z) - p), c = normalize(vec3(g.y, g.w, z) - p), d = normalize(vec3(g.x, g.w, z) - p);
  vec3 F = edge(a, b) + edge(b, c) + edge(c, d) + edge(d, a); float l = length(F); F *= dot(F, vec3(0., 0., 1.)) < 0. ? -1. : 1.; return max((l * l + dot(n, F)) / (l + 1.), 0.);
}
/** is there glass at a point of the front? */
float glazed(vec2 q, vec4 g, vec4 b, float panes, vec4 door, float head) {
  float f = (fract((q.x - b.x) / b.y) - b.z) / (b.w - b.z), in1 = smoothstep(0., .02, min(q.y - g.z, g.w - q.y)) * step(0., f) * step(f, 1.) * step(g.x, q.x) * step(q.x, g.y);
  if (panes > 1.5) in1 *= smoothstep(.02, .05, abs(fract(f * panes + .5) - .5));
  return door.w < .5 || door.w > 3.5 ? in1 : max(in1, smoothstep(0., .03, min(min(q.x - door.x - .08, door.y - .08 - q.x), min(head - .1 - q.y, q.y - .1))));
}
/** the room's frame -> that of the side wall with the second window, for directions; and for points */
vec3 turn(vec3 v, float s) { return vec3(-s * v.z, v.y, s * v.x); }
vec3 beside(vec3 p, float s, vec4 f) { return s > 0. ? turn(p - vec3(f.z + ${T}, 0., 0.), s) : turn(p - vec3(-${T}, 0., -f.w), s); }
void main() {
  vec4 org = ROOM(0), fr = ROOM(1), hi = ROOM(2), door = ROOM(3), lamps = ROOM(4), lamp = ROOM(5), g = ROOM(6), amb = ROOM(7), bays = ROOM(8), wall = ROOM(9), roof = ROOM(10), ground = ROOM(11), g2 = vec4(0.), bays2 = vec4(0.), two = vec4(0.);
  float W = fr.z, D = fr.w, H = hi.x, zg = -hi.y; vec3 p = vP, n = normalize(vN), v = normalize(p - vEye); int m = vMat; float si = amb.w, z2 = 0.; bool glass2 = CORNER > 0 && si != 0., light2 = glass2 && m == ${MAT.view} && vCol.a > .995; vec3 p2 = vec3(0.), n2 = vec3(0.); if (glass2) { g2 = ROOM(12); bays2 = ROOM(13); two = ROOM(14); z2 = -two.x; p2 = beside(p, si, fr); n2 = turn(n, si); }
  if (dot(n, v) > 0. && (m == ${MAT.leaf} || m == ${MAT.fabric})) n = -n;
  vec3 sunL = local(uDaySun, fr), sunC = vec3(0.), hemiUp = vec3(.4), hemiDown = vec3(.2);
#if NUM_DIR_LIGHTS > 0
  sunC = directionalLights[0].color * .3183;
#endif
#if NUM_HEMI_LIGHTS > 0
  hemiUp = hemisphereLights[0].skyColor * .3183; hemiDown = hemisphereLights[0].groundColor * .3183;
#endif
  // ---- what it is made of
  vec3 c = vCol.rgb, glow = vec3(0.); float rough = ROUGH[m], k = vCol.a, metal = m == ${MAT.metal} ? 1. : 0.;
  vec2 uv = vUv, ux = dFdx(uv), uy = dFdy(uv), px = abs(ux) + abs(uy); vec3 pdx = dFdx(p), pdy = dFdy(p); float fine = max(px.x, px.y);
  if (HOLD[m] > 0.) {
    vec2 q = uv; if (m == ${MAT.herringbone}) { // blocks of 70 x 420 mm
      vec2 r = mat2(.7071, .7071, -.7071, .7071) * uv / .07, e = floor(r); float t = mod(e.x - e.y, 12.); bool lying = t < 6.; vec2 id = lying ? vec2(e.x - t, e.y) : vec2(e.x, e.y - (11. - t)), in1 = lying ? vec2(r.x - id.x, fract(r.y)) : vec2(r.y - id.y, fract(r.x));
      float h = hash(id + (lying ? 0. : 57.)), w = fine / .07; c *= (.82 + .36 * h) * (1. - .4 * max(bar(in1.y - 1., .06, w) + bar(in1.y, .06, w), bar(in1.x - 6., .06, w) + bar(in1.x, .06, w))); q = in1 * .07 + h * 7.; }
    vec3 t; vec4 s = surfGrad(PICTURE[m], q * SCALE[m], ux * SCALE[m], uy * SCALE[m], t); c *= mix(vec3(1.), t, HOLD[m]); rough = clamp(rough + (s.w - .6) * .4 * HOLD[m], .04, 1.);
    float det = ux.x * uy.y - ux.y * uy.x; if (abs(det) > 1e-12) { vec3 T = (pdx * uy.y - pdy * ux.y) / det, B = (pdy * ux.x - pdx * uy.x) / det; n = normalize(n - (T * s.y + B * s.z) * HOLD[m] * .8); }
    if (m == ${MAT.marble}) { vec2 e = abs(fract(uv / .8) - .5); c *= 1. - .3 * max(bar(e.x - .5, .006, px.x / .8), bar(e.y - .5, .006, px.y / .8)); }
    else if (m == ${MAT.terrazzo}) { for (float i = 0.; i < 2.; i++) { vec2 r = uv * (45. + 38. * i), id = floor(r); vec3 h = hash3(id + i * 71.); float d = length(fract(r) - .3 - .4 * h.xy); c = mix(c, h.z > .66 ? vec3(.5, .36, .27) : h.z > .33 ? vec3(.75) : vec3(.12), smoothstep(.34, .26, d) * .6 * smoothstep(.007, .0025, fine)); } }
    else if (m == ${MAT.checker}) { vec2 r = uv / .3, e = abs(fract(r) - .5); float dark = mod(floor(r.x) + floor(r.y), 2.), blur = smoothstep(.3, 1., fine / .3); c *= mix(mix(1., .12, dark), .56, blur) * (.9 + .2 * hash(floor(r))) * (1. - .35 * max(bar(e.x - .5, .012, px.x / .3), bar(e.y - .5, .012, px.y / .3))); }
    else if (m == ${MAT.hex}) { vec2 r = uv / .055, a = mod(r, vec2(1., 1.732)) - vec2(.5, .866), b = mod(r + vec2(.5, .866), vec2(1., 1.732)) - vec2(.5, .866), e = dot(a, a) < dot(b, b) ? a : b, id = floor(r - e + .5); e = abs(e); float d = max(e.x, e.x * .5 + e.y * .866), w = fine / .055; c *= mix((mod(id.x + id.y * 2., 7.) < 1. ? .25 : .95) * (1. - .5 * smoothstep(.46 - w, .46 + w, d)), .75, smoothstep(.3, .8, w)); }
    else if (m == ${MAT.subway}) { vec2 r = uv / vec2(.15, .075); r.x += .5 * mod(floor(r.y), 2.); vec2 e = abs(fract(r) - .5), w = px / vec2(.15, .075); c *= (.93 + .12 * hash(floor(r))) * (1. - .45 * max(bar(e.x - .5, .03, w.x), bar(e.y - .5, .05, w.y))); }
    else if (m == ${MAT.slats}) { float e = fract(uv.x / .045), w = px.x / .045; c *= mix(.6, .25 + .8 * smoothstep(.0, .25, e) * smoothstep(1., .72, e), smoothstep(.8, .3, w)); }
    else if (m == ${MAT.wallpaper}) { vec2 r = uv / .32; r.x += .5 * mod(floor(r.y), 2.); vec2 e = fract(r) - .5; float a = atan(e.y, e.x), d = length(e); c = mix(c, c * 1.5 + .04, smoothstep(.03, 0., d - .2 - .14 * cos(a * 4.)) * .5 * smoothstep(.03, .01, fine)); }
    else if (m == ${MAT.rug}) { vec2 e = abs(uv - .5); float d = max(e.x, e.y); vec2 r = abs(fract(uv * vec2(9., 13.)) - .5); vec3 two = mix(vec3(.6, .52, .4), c * .35, step(.5, k)); c = mix(c, two, max(step(.43, d) * step(d, .455), step(d, .4) * step(r.x + r.y, .26) * .7)); }
  }
  if (m == ${MAT.text}) { float a = texture(uWords, uv * ${UNIT}. / vec2(${W}., ${H}.), -.6).r; if (k > .995) { if (a < .45) discard; k = .5; } c = mix(c, dot(c, vec3(.3, .6, .1)) > .22 ? vec3(.02, .02, .022) : vec3(.85, .82, .74), smoothstep(.3, .7, a)); if (k > .8) glow = c * .75 * max(lamp.a, .04); }
  else if (m == ${MAT.books}) { float at = uv.x / .031 + k * 37., id = floor(at); vec3 h = hash3(vec2(id, k * 255.)); h = mix(vec3(dot(h, vec3(.33))), h, .45); vec3 b = n.y > .7 ? vec3(.78, .74, .64) : mix(c, h * h * .6, .55); float e = fract(at), y = fract(uv.y * 3.1 + h.x); if (n.y < .7) b = mix(b, vec3(.8, .72, .5), step(.25, e) * step(e, .75) * step(.35, y) * step(y, .5) * step(.35, h.y) * .8); c = mix(c * .8, b * (.45 + .55 * smoothstep(0., .2, e) * smoothstep(1., .8, e)), smoothstep(.02, .006, px.x)); }
  else if (m == ${MAT.label}) { // the front of a carton: a brand block, a picture, lines of print
    vec2 q = vec2(fract(uv.x), uv.y); vec3 h = hash3(vec2(k * 255., 3.)), a = h.x > .5 ? vec3(.86, .85, .8) : c * .3, b = hash3(vec2(k * 255., 9.)); b = mix(vec3(dot(b, vec3(.33))), b, .5); b *= b; vec3 t = c;
    t = mix(t, a, step(h.y * .3 + .45, q.y) * step(q.y, h.y * .3 + .68)); float d = h.z > .5 ? length((q - vec2(.5, .3)) * vec2(1., 1.2)) : max(abs(q.x - .5), abs(q.y - .3)); t = mix(t, b, step(d, .22)); vec3 ink = h.x > .5 ? c * .4 : vec3(.86);
    t = mix(t, ink, step(abs(q.y - h.y * .3 - .57), .05) * step(.12, q.x) * step(q.x, .88) * step(.3, hash(vec2(floor(q.x * 13.), k * 255.)))); t = mix(t, a, step(abs(q.y - .08), .015) * step(.15, q.x) * step(q.x, .8)); t *= .5 + .5 * smoothstep(0., .03, min(q.x, 1. - q.x)); c = mix(t, mix(c, a, .3), smoothstep(.1, .4, px.y)); }
  else if (m == ${MAT.bottle}) { float y = uv.y; vec3 a = hash3(floor(vCol.rg * 91.) + k); a = mix(vec3(dot(a, vec3(.33))), a, .5); c = mix(c, y < .15 ? mix(vec3(.82, .8, .72), a, step(.5, a.x)) : c, step(.035, y) * step(y, .105)); if (y > .22) c = mix(vec3(.05), a * a, .6); }
  else if (m == ${MAT.goods}) { // a shelf of things seen from afar
    int kind = int(k * 255. + .5) >> 4; float s = kind == 1 ? .032 : kind == 2 ? .075 : kind == 3 ? .3 : kind == 4 ? .14 : .13, at = uv.x / s, id = floor(at), e = fract(at); vec3 h = hash3(vec2(id, k * 255.)); h = mix(vec3(dot(h, vec3(.33))), h, kind == 1 ? .4 : .6); vec3 b = mix(c, h * h * .7, kind == 3 ? .25 : .6); float top = (kind == 1 ? .7 : kind == 2 ? .8 : .55) + h.x * .3;
    b *= .55 + .45 * smoothstep(0., .12, e) * smoothstep(1., .88, e); if (kind == 0) b = mix(b, vec3(.8), step(abs(uv.y - .45), .1) * .6); if (kind == 2) b *= step(abs(e - .5), uv.y > .55 ? .16 : .46) * .8 + .2; if (kind == 3) b *= .75 + .35 * fract(uv.y * 6.); c = mix(b * step(uv.y, top) + .02, vec3(.16, .14, .12), smoothstep(.4, 1.2, px.x / s)); }
  else if (light2) c = vec3(0.);
  else if (m == ${MAT.art} || m == ${MAT.view}) { float s = k * 255.; vec3 a = hash3(vec2(s, 1.)), b = hash3(vec2(s, 2.)); a = mix(vec3(dot(a, vec3(.33))), a, .5); b = mix(vec3(dot(b, vec3(.33))), b, .5); a *= a; int kind = int(mod(s + .5, 8.)); float w = fine * 1.5; vec3 paper = vec3(.8, .77, .7); // muted, as prints on a wall are
    if (kind == 0) { for (float i = 0.; i < 4.; i++) { vec3 h = hash3(vec2(s, i + 5.)); c = mix(c, mix(vec3(h.y * .8), h * h, .45), smoothstep(w, -w, length((uv - h.xy) * vec2(1., 1.2)) - .1 - .25 * h.z)); } }
    else if (kind == 1) { c = mix(vec3(.72, .74, .74), mix(vec3(.45, .55, .65), a, .3), uv.y); for (float i = 0.; i < 5.; i++) c = mix(c, mix(vec3(.5, .56, .6), mix(vec3(.02, .035, .04), b * .1, .4), i / 4.), smoothstep(w, -w, uv.y - .74 + .14 * i - .07 * sin(uv.x * (4. + i * 2.) + s + i * 2.) - .03 * sin(uv.x * (13. + i * 5.) + s * i))); } // ranges in the haze
    else if (kind == 2) { float sea = smoothstep(.36 + w, .36 - w, uv.y); vec3 sky = mix(vec3(.78, .5, .3), mix(vec3(.25, .33, .45), a, .3), uv.y); c = mix(sky, vec3(.86, .7, .48), smoothstep(w, -w, length((uv - vec2(.3 + .4 * a.x, .5)) * vec2(1.2, 1.)) - .09)); c = mix(c, mix(vec3(.08, .13, .18), vec3(.6, .42, .28), smoothstep(.2, .9, .5 + .5 * sin(uv.y * 160. + 3. * sin(uv.x * 9. + s))) * exp(-14. * abs(uv.x - .3 - .4 * a.x))), sea); } // the sun over the sea
    else if (kind == 3) { float x = uv.x - .5 - .06 * sin(uv.y * 4. + s), e = smoothstep(w + .006, .004, abs(x)) * step(.08, uv.y) * step(uv.y, .86); vec2 q = vec2(abs(x), uv.y - abs(x) * .7); float id = floor(q.y * 9.), f = (fract(q.y * 9.) - .5) / 9.; e = max(e, smoothstep(w, -w, abs(f) - .04 * sin(clamp(q.x / (.3 - .025 * id), 0., 1.) * PI)) * step(1., id) * step(id, 7.)); c = mix(paper, mix(vec3(.05, .13, .08), a * .3, .4), e); } // a pressed twig
    else if (kind == 4) { float x = uv.x * 15., h = hash(vec2(floor(x), s)); c = mix(vec3(.7, .7, .68), vec3(.35, .4, .46), uv.y); c = mix(c, vec3(.32, .35, .38), smoothstep(w, -w, uv.y - .3 - .45 * hash(vec2(floor(x + .5), s + 3.)))); vec2 q = vec2(fract(x) * 4., uv.y * 42.); c = mix(c, vec3(.05, .06, .07) + .5 * vec3(1., .8, .5) * step(.72, hash(floor(vec2(x * 4., q.y)) + s)) * step(.35, fract(q.x)) * step(.4, fract(q.y)), smoothstep(w, -w, uv.y - .1 - .4 * h * h)); } // a skyline at dusk
    else if (kind == 5) { float d = length((uv - vec2(.5, .12)) * vec2(1., 1.1)) * 9., i = floor(d); c = d > 7. || uv.y < .12 ? paper : mix(mod(i, 3.) < 1. ? a : mod(i, 3.) < 2. ? b : c, paper, smoothstep(.82, .82 + w * 9., fract(d))); } // arcs
    else if (kind == 6) { float y = uv.y * 22. + 1.6 * sin(uv.x * 5. + s) * sin(uv.y * 4. + s * .3); c = mix(paper, a * .25, smoothstep(.12 + w * 22., .1, abs(fract(y) - .5)) * step(.08, uv.y) * step(uv.y, .92)); } // drawn lines
    else { float y = fract(uv.x * (2. + floor(a.x * 3.)) + uv.y * a.y * 2.); c = mix(c, a, smoothstep(.5 - w, .5 + w, y)); } if (m == ${MAT.view}) { glow = c * .9; c = vec3(.02); } } // a television shows a picture too
  else if (m == ${MAT.screen}) { vec2 q = uv; vec3 h = hash3(vec2(floor(q.y * 7.), floor(vCol.r * 99.))); vec3 t = mix(c * .35, c * 1.2 + .1, step(.86, q.y)); t = mix(t, vec3(.75, .8, .85), step(.07, q.x) * step(q.x, .15 + h.x * .7) * step(.3, fract(q.y * 7.)) * step(q.y, .8) * .7); glow = t * 1.1; c = vec3(.02); }
  else if (m == ${MAT.lamp}) glow = c * k * 6. * (abs(k * 255. - 130.) < 1. ? .5 : max(lamp.a, .02)); // 130: signs that never go out
  else if (m == ${MAT.leaf}) c *= .75 + .4 * smoothstep(.02, .1, abs(uv.y - .5)) + .15 * sin(uv.x * 40.) * step(.001, uv.x);
  // ---- outside the glass: lit like the street
  vec3 lit; bool out2 = glass2 && p2.z > z2 - .015 && n2.z > -.5; if (out2 || p.z > zg - .015 && n.z > -.5) {
    float s = max(dot(n, sunL), 0.); if (s > 0. && sunC.g > .001) s *= outside(org.xyz + world(p + (out2 ? vec3(si * .12, 0., 0.) : vec3(0., 0., .12)) + n * .04, fr));
    lit = c * (sunC * s + mix(hemiDown, hemiUp, n.y * .5 + .5) * .9 + mix(uDayLow, uDayTop, .2 + .4 * max(n.y, 0.)) * .5) + c * lampLight(org.xyz + world(p, fr) + cameraPosition) * .19 + glow;
  } else {
    // ---- daylight from the glass, brighter from above than off the pavement
    vec3 sky = mix(uDayLow, uDayTop, .25) * .9 + hemiUp * .3; sky = mix(vec3(dot(sky, vec3(.3, .5, .2))), sky, .5); vec3 road = hemiDown * .9 + sunC * .12;
    float way = 0., win = 0.; for (int i = 0; i < (glass2 ? 3 : 2); i++) { // a loop, not three calls: compilers would work out all three for every pixel
      if (i == 0 ? g.y <= g.x : i == 1 && door.w < .5) continue;
      float e = pane(i == 2 ? p2 : p, i == 2 ? n2 : n, i == 0 ? g : i == 1 ? vec4(door.xy, 0., hi.z) : g2, i == 2 ? z2 : zg); if (i == 1) way = e * (door.w > 3.5 ? .1 + .9 * door.z : .9); else win += e; }
    vec3 E = mix(road, sky, clamp(n.y * .6 + .5, 0., 1.)) * (win + way) * .85 + lampLight(org.xyz + world(vec3(p.x, 1., .5), fr) + cameraPosition) * .16 * (win + way);
    // ---- lamps: the four nearest of a grid, each fading out before the next takes over
    vec2 cell = vec2(W / lamps.x, D / lamps.y), at = vec2(p.x, -p.z) / cell - .5, i0 = floor(at); float pool = 0., low = lamps.z;
    for (int i = 0; i < 4; i++) { vec2 id = i0 + vec2(i & 1, i >> 1), e = at - id; if (id.x < 0. || id.y < 0. || id.x >= lamps.x || id.y >= lamps.y) continue; e = max(1. - e * e, 0.); vec3 q = vec3((id.x + .5) * cell.x, low, -(id.y + .5) * cell.y) - p; float d2 = dot(q, q) + lamps.w; pool += e.x * e.x * e.y * e.y * max(dot(n, q) * inversesqrt(d2) * .85 + .15, 0.) * mix(1., .3, smoothstep(-.12, .5, p.y - low)) * low * low * .55 / d2; }
    E += lamp.rgb * lamp.a * min(pool, 1.6) + amb.rgb;
    // ---- darker where surfaces meet, and under and beside what stands about
    vec3 a = max(vec3(min(p.x, W - p.x), p.y, D + p.z), 0.), b = 1. - vec3(.45, .4, .45) * exp(-a / vec3(.28, .22, .28)) * (1. - abs(n)); float ao = b.x * b.y * b.z * (1. - .35 * exp(-max(H - p.y, 0.) / .25) * (1. - abs(n.y)));
    float cover = texture(uShade, vec3(p.x / W, -p.z / D, float(vSlot))).r; ao *= n.y > .7 && p.y < .06 ? 1. - .72 * cover : p.y < 1.1 && p.y > .06 ? mix(1. - .35 * cover, 1., smoothstep(.0, 1.1, p.y)) : 1.; E *= ao;
    // ---- a patch of sun
    float s = dot(n, sunL); if (s > 0. && sunC.g > .001) { vec3 l2 = turn(sunL, si); float tf = sunL.z > .02 ? (zg - p.z) / sunL.z : 1e3, ts = glass2 && l2.z > .02 ? (z2 - p2.z) / l2.z : 1e3, t = min(tf, ts); // it comes in through the nearer of the two walls
      if (t < 1e3) { bool sd = ts < tf; float in1 = glazed(sd ? p2.xy + l2.xy * t : p.xy + sunL.xy * t, sd ? g2 : g, sd ? bays2 : bays, sd ? two.y : wall.a, sd ? vec4(0.) : door, hi.z); if (in1 > 0.) E += sunC * s * in1 * .8 * outside(org.xyz + world(p + sunL * (t + .2), fr)); } }
    lit = c * E * (1. - metal * .6) + glow;
    // ---- what shiny things show of the room
    if (rough < .55) {
      vec3 r = reflect(v, n), e = max((mix(vec3(0., 0., -D), vec3(W, H, zg), step(0., r)) - p) / r, 0.); float t = min(e.x, min(e.y, e.z)); vec3 q = p + r * t, s1; bool sd = glass2 && t == e.x && r.x * si > 0.;
      if (sd || t == e.z && r.z > 0.) s1 = mix((lamp.rgb * lamp.a * .12 + amb.rgb) * wall.rgb, mirror(world(r, fr), rough) * .85, glazed(sd ? beside(q, si, fr).xy : q.xy, sd ? g2 : g, sd ? bays2 : bays, 1., sd ? vec4(0.) : door, hi.z));
      else if (t == e.y && r.y > 0.) { vec2 l = abs(fract(vec2(q.x, -q.z) / cell) - .5) * cell; float w = .12 + rough * 1.2; s1 = roof.rgb * (amb.rgb * 1.4 + lamp.rgb * lamp.a * .1) + lamp.rgb * lamp.a * .15 * smoothstep(w + .12, w * .3, length(l)) / (w * w + .02); }
      else if (t == e.y) s1 = ground.rgb * (amb.rgb + lamp.rgb * lamp.a * .3); else { s1 = wall.rgb * (amb.rgb + lamp.rgb * lamp.a * (.12 + .12 * smoothstep(0., H, q.y)) + sky * .1); if (m == ${MAT.mirror}) s1 *= mix(1., .3, max(texture(uShade, vec3((q.x + r.x * -.3) / W, -(q.z - r.z * .3) / D, float(vSlot))).r * step(q.y, .95), step(q.y, .1))); } // furniture along the wall shows as its shape
      float f = m == ${MAT.mirror} ? .88 : mix(.04, .55, metal) + (1. - rough) * .7 * pow(1. - abs(dot(n, v)), 5.); f *= m == ${MAT.glassy} ? 2.5 : 1.; lit = mix(lit, s1 * mix(vec3(1.), c * 1.3, metal) * (ao * .5 + .5), min(f, .95));
    }
    // ---- seen from the street through the pane
    float t1 = vEye.z > zg ? (zg - vEye.z) / v.z : -1., t2 = -1., f = 0.; vec3 way1 = vec3(v.xy, -v.z), tint = vec3(.9, .94, .92);
    if (glass2) { vec3 eye2 = beside(vEye, si, fr), v2 = turn(v, si); if (eye2.z > z2) t2 = (z2 - eye2.z) / v2.z; } // through the wall it meets last it comes in
    if (org.w < .5 && max(t1, t2) > 0.) {
      vec3 q = vEye + v * t1; bool sd = t2 > t1; float shut = !sd && door.w > .5 && q.x > door.x && q.x < door.y && q.y < hi.z ? 1. - door.z : 1.; if (sd) way1 = vec3(-v.x, v.yz);
      f = min((.06 + .94 * pow(1. - abs(sd ? v.x : v.z), 5.)) * 1.25, 1.) * shut; tint = mix(vec3(1.), tint, shut);
    } else tint = vec3(1.);
    if (light2) { way1 = v; f = .85; } // the street's light in the window on the other side
    if (f > 0.) lit = mix(lit * tint, mirror(world(way1, fr), 0.), f);
  }
  gl_FragColor = vec4(lit, 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`
/** Rooms: opaque, drawn before the city. `words` is the lettering. */
/** corner: can it show a second window? The other one costs less, and is drawn where no corner room is in sight. */
export function roomMaterial(words: Texture, reversed: boolean, corner: boolean) {
  const m = new ShaderMaterial({ name: 'interiors', vertexShader: vertex.replace('NEARER', reversed ? '.5 * gl_Position.w + .5 * gl_Position.z' : '-.5 * gl_Position.w + .5 * gl_Position.z'), fragmentShader: fragment, lights: true, defines: { CORNER: +corner },
    uniforms: { ...UniformsUtils.clone(UniformsLib.lights), uRooms: { value: roomTex }, uShade: { value: shadeTex }, uWords: { value: words } } })
  Object.assign(m.uniforms, day.u, surfaceUniforms); return m
}
/** The covers: they draw nothing but depth, 4 cm in front of each opening, so that the painted wall behind them stays away. position: x, y in the wall, slot; +100 for the right wall of a corner shop, +200 for the left, x from the left as seen from that street. */
export function coverMaterial() {
  return new ShaderMaterial({ name: 'interiors cover', colorWrite: false, uniforms: { uRooms: { value: roomTex } }, vertexShader: /* glsl */`
uniform highp sampler2D uRooms; flat varying float vFade;
void main() {
  int k = int(position.z + .5), s = k % 100; k /= 100; vec4 o = texelFetch(uRooms, ivec2(0, s), 0), f = texelFetch(uRooms, ivec2(1, s), 0); vFade = texelFetch(uRooms, ivec2(10, s), 0).w;
  vec3 p = k == 0 ? position * vec3(1., 1., 0.) : k == 1 ? vec3(f.z + ${T}, position.y, -position.x) : vec3(-${T}, position.y, position.x - f.w), n = k == 0 ? vec3(f.y, 0., f.x) : vec3(f.x, 0., -f.y) * (k == 1 ? 1. : -1.);
  vec3 w = o.xyz + vec3(p.x * f.x + p.z * f.y, p.y, -p.x * f.y + p.z * f.x); float far = -dot(w, n); // how far the camera stands before the wall
  gl_Position = o.w > .5 || far < .03 || vFade <= 0. ? vec4(2., 2., 2., 1.) : projectionMatrix * vec4(mat3(viewMatrix) * w * (1. - min(.04 / far, .5)), 1.);
}`, fragmentShader: `flat varying float vFade; ${SPECKLE}\nvoid main() { if (speckle(gl_FragCoord.xy) >= vFade) discard; gl_FragColor = vec4(1.); }` })
}
