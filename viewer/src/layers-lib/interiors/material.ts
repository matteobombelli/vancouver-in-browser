import { DataArrayTexture, DataTexture, FloatType, LinearFilter, NearestFilter, RedFormat, RGBAFormat, ShaderMaterial, UniformsLib, UniformsUtils, type Texture } from 'three'
import { DAY, day } from '../../core/day'
import { SURF, SURFACES, surfaceUniforms } from '../../core/surfaces'
import { ROOMS, SPECKLE } from './state'
import { MAT, UNIT } from './maker'
import { paintPictures, picture, pictures } from './pictures'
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
/** The same for the shader, a row a material: 0 picture, scale, strength, roughness | 1, 2 its pattern, print or shelf: see picture() in pictures.ts. Read from here, not from constants in the shader: Direct3D takes long over those. */
const KINDS = Object.keys(MAT) as (keyof typeof MAT)[], kinds = new DataTexture(new Float32Array(KINDS.flatMap(k => { const [p, ...v] = TABLE[k]; return [Object.keys(SURFACES).indexOf(p.toLowerCase()), ...v, ...picture(k)] })), 3, KINDS.length, RGBAFormat, FloatType); kinds.needsUpdate = true
const ROOM = 'uniform highp sampler2D uRooms;\n#define ROOM(k) texelFetch(uRooms, ivec2(k, vSlot), 0)\n#define KIND(k) texelFetch(uKinds, ivec2(k, vMat), 0)\n'

const vertex = /* glsl */`
#include <fog_pars_vertex>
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
  vFogRay = mat3(viewMatrix) * w; vFogDepth = -vFogRay.z; gl_Position = projectionMatrix * vec4(vFogRay, 1.);
  if (o.w > .5 && vMat == ${MAT.view} && aCol.a > 254.) gl_Position = vec4(2., 2., 2., 1.); // the light in the other window: from inside one sees the street itself
  if (o.w > .5) gl_Position.z = NEARER; // the camera stands in this room: it beats whatever the city has here
}`
const fragment = /* glsl */`
precision highp sampler2DArray;
#define DAY_INDOORS // no open sky in here: lamps and the light that falls through the glass (core/day.ts)
${ROOM}${DAY}${SURF}
#include <common>
#include <fog_pars_fragment>
#include <packing>
#include <lights_pars_begin>
#include <shadowmap_pars_fragment>
#if NUM_DIR_LIGHT_SHADOWS > 0
uniform mat4 directionalShadowMatrix[NUM_DIR_LIGHT_SHADOWS];
#endif
uniform sampler2DArray uShade, uPictures; uniform sampler2D uWords, uKinds;
varying vec3 vP, vN; varying vec2 vUv; varying vec4 vCol; flat varying vec3 vEye; flat varying int vSlot, vMat;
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
  vec4 org = ROOM(0), fr = ROOM(1), hi = ROOM(2), door = ROOM(3), lamps = ROOM(4), lamp = ROOM(5), g = ROOM(6), amb = ROOM(7), bays = ROOM(8), wall = ROOM(9), roof = ROOM(10), ground = ROOM(11), g2 = ROOM(12), bays2 = ROOM(13), two = ROOM(14);
  float W = fr.z, D = fr.w, H = hi.x, zg = -hi.y, si = amb.w, z2 = -two.x, k = vCol.a; vec3 p = vP, n = normalize(vN), v = normalize(p - vEye); int m = vMat; bool glass2 = si != 0., light2 = glass2 && m == ${MAT.view} && k > .995;
  if (dot(n, v) > 0. && (m == ${MAT.leaf} || m == ${MAT.fabric})) n = -n;
  vec3 p2 = beside(p, si, fr), n2 = turn(n, si), sunL = local(uDaySun, fr), sunC = vec3(0.), hemiUp = vec3(.4), hemiDown = vec3(.2);
#if NUM_DIR_LIGHTS > 0
  sunC = directionalLights[0].color * .3183;
#endif
#if NUM_HEMI_LIGHTS > 0
  hemiUp = hemisphereLights[0].skyColor * .3183; hemiDown = hemisphereLights[0].groundColor * .3183;
#endif
  // ---- what it is made of
  vec4 made = KIND(0), size = KIND(1), sheet = KIND(2); vec3 c = vCol.rgb, glow = vec3(0.); float rough = made.w, metal = m == ${MAT.metal} ? 1. : 0.;
  vec2 uv = m == ${MAT.herringbone} ? mat2(.7071, .7071, -.7071, .7071) * vUv : vUv, ux = dFdx(uv), uy = dFdy(uv); vec3 pdx = dFdx(p), pdy = dFdy(p);
  if (made.z > 0.) {
    vec3 t; vec4 s = surfGrad(int(made.x), uv * made.y, ux * made.y, uy * made.y, t); c *= mix(vec3(1.), t, made.z); rough = clamp(rough + (s.w - .6) * .4 * made.z, .04, 1.);
    float det = ux.x * uy.y - ux.y * uy.x; if (abs(det) > 1e-12) n = normalize(n - ((pdx * uy.y - pdy * ux.y) * s.y + (pdy * ux.x - pdx * uy.x) * s.z) / det * made.z * .8);
  }
  if (size.z >= 0.) { // its pattern, print or shelf (pictures.ts)
    float i = mod(floor(k * 255. * sheet.z + vCol.r * sheet.w + .01), size.w), many = sheet.x * sheet.y, j = mod(i, many); vec2 q = uv * size.xy, half1 = (sheet.xy - 1.) * .002;
    q = vec2(fract(q.x + (many > sheet.y ? 0. : k * 7.3)), sheet.y > 1. ? q.y : fract(q.y)); q = (clamp(q, half1, 1. - half1) + vec2(mod(j, sheet.x), floor(j / sheet.x))) / sheet.xy;
    vec4 s = textureGrad(uPictures, vec3(q, size.z + floor(i / many)), ux * size.xy / sheet.xy, uy * size.xy / sheet.xy); vec3 a = s.rgb * s.rgb + c * s.a * 2.; if (m == ${MAT.books} && n.y > .7) a = vec3(.78, .74, .64); // the cut pages
    if (m == ${MAT.view} || m == ${MAT.screen}) { glow = light2 ? vec3(0.) : a; a = vec3(.02); } c = a;
  }
  if (m == ${MAT.text}) { float a = textureGrad(uWords, uv * ${UNIT}. / vec2(${W}., ${H}.), ux * ${(UNIT * .66).toFixed(1)} / vec2(${W}., ${H}.), uy * ${(UNIT * .66).toFixed(1)} / vec2(${W}., ${H}.)).r; if (k > .995) { if (a < .45) discard; k = .5; } c = mix(c, dot(c, vec3(.3, .6, .1)) > .22 ? vec3(.02, .02, .022) : vec3(.85, .82, .74), smoothstep(.3, .7, a)); if (k > .8) glow = c * .75 * max(lamp.a, .04); }
  if (m == ${MAT.lamp}) glow = c * k * 6. * (abs(k * 255. - 130.) < 1. ? .5 : max(lamp.a, .02)); // 130: signs that never go out
  if (m == ${MAT.leaf}) c *= .75 + .4 * smoothstep(.02, .1, abs(uv.y - .5)) + .15 * sin(uv.x * 40.) * step(.001, uv.x);
  // ---- the sun and the lamps of the street, for what stands outside the glass and for what they reach in here: each asked once
  bool out2 = glass2 && p2.z > z2 - .015 && n2.z > -.5, street = out2 || p.z > zg - .015 && n.z > -.5; vec3 l2 = turn(sunL, si), at = p + n * .04 + (out2 ? vec3(si * .12, 0., 0.) : vec3(0., 0., .12)); float s = sunC.g > .001 ? max(dot(n, sunL), 0.) : 0.;
  if (s > 0. && !street) { float tf = sunL.z > .02 ? (zg - p.z) / sunL.z : 1e3, ts = glass2 && l2.z > .02 ? (z2 - p2.z) / l2.z : 1e3, t = min(tf, ts); bool sd = ts < tf; // it comes in through the nearer of the two walls
    s *= t < 1e3 ? .8 * glazed(sd ? p2.xy + l2.xy * t : p.xy + sunL.xy * t, sd ? g2 : g, sd ? bays2 : bays, sd ? two.y : wall.a, sd ? vec4(0.) : door, hi.z) : 0.; at = p + sunL * (t + .2); }
  if (s > 0.) s *= outside(org.xyz + world(at, fr));
  vec3 lit, night = lampLight(org.xyz + world(street ? p : vec3(p.x, 1., .5), fr) + cameraPosition);
  if (street) lit = c * (sunC * s + mix(hemiDown, hemiUp, n.y * .5 + .5) * .9 + mix(uDayLow, uDayTop, .2 + .4 * max(n.y, 0.)) * .5 + night * .19) + glow;
  else {
    // ---- daylight from the glass, brighter from above than off the pavement
    vec3 sky = mix(uDayLow, uDayTop, .25) * .9 + hemiUp * .3; sky = mix(vec3(dot(sky, vec3(.3, .5, .2))), sky, .5); vec3 road = hemiDown * .9 + sunC * .12;
    float win = 0.; for (int i = 0; i < 3; i++) { // a loop, not three calls: compilers would work out all three for every pixel
      vec4 w = i == 0 ? g : i == 1 ? vec4(door.xy, 0., hi.z) : g2; if (i == 1 && door.w < .5 || i == 2 && !glass2) w = vec4(0.);
      if (w.y > w.x) win += pane(i == 2 ? p2 : p, i == 2 ? n2 : n, w, i == 2 ? z2 : zg) * (i != 1 ? 1. : door.w > 3.5 ? .1 + .9 * door.z : .9); }
    vec3 E = (mix(road, sky, clamp(n.y * .6 + .5, 0., 1.)) * .85 + night * .16) * win;
    // ---- lamps: the four nearest of a grid, each fading out before the next takes over
    vec2 cell = vec2(W, D) / lamps.xy, i0 = floor(vec2(p.x, -p.z) / cell - .5); float pool = 0., low = lamps.z, up = mix(1., .3, smoothstep(-.12, .5, p.y - low)) * low * low * .55;
    for (int i = 0; i < 4; i++) { vec2 id = i0 + vec2(i & 1, i >> 1), e = vec2(p.x, -p.z) / cell - .5 - id; e = max(1. - e * e, 0.) * step(0., id) * step(id, lamps.xy - .5); vec3 q = vec3((id + .5) * cell, low).xzy * vec3(1., 1., -1.) - p; float d2 = dot(q, q) + lamps.w; pool += e.x * e.x * e.y * e.y * max(dot(n, q) * inversesqrt(d2) * .85 + .15, 0.) * up / d2; }
    E += lamp.rgb * lamp.a * min(pool, 1.6) + amb.rgb;
    // ---- darker where surfaces meet, and under and beside what stands about
    vec3 a = max(vec3(min(p.x, W - p.x), p.y, D + p.z), 0.), b = 1. - vec3(.45, .4, .45) * exp(-a / vec3(.28, .22, .28)) * (1. - abs(n)); float ao = b.x * b.y * b.z * (1. - .35 * exp(-max(H - p.y, 0.) / .25) * (1. - abs(n.y)));
    float cover = textureLod(uShade, vec3(p.x / W, -p.z / D, float(vSlot)), 0.).r; ao *= p.y < .06 ? (n.y > .7 ? 1. - .72 * cover : 1.) : mix(1. - .35 * cover, 1., smoothstep(.0, 1.1, p.y));
    lit = c * (E * ao + sunC * s) * (1. - metal * .6) + glow;
    // ---- what shiny things show of the room
    if (rough < .55) {
      vec3 r = reflect(v, n), e = max((mix(vec3(0., 0., -D), vec3(W, H, zg), step(0., r)) - p) / r, 0.), s1, all = lamp.rgb * lamp.a; float t = min(e.x, min(e.y, e.z)); vec3 q = p + r * t; bool sd = glass2 && t == e.x && r.x * si > 0.;
      if (t == e.y) { vec2 l = abs(fract(vec2(q.x, -q.z) / cell) - .5) * cell; float w = .12 + rough * 1.2; s1 = r.y > 0. ? roof.rgb * (amb.rgb * 1.4 + all * .1) + all * .15 * smoothstep(w + .12, w * .3, length(l)) / (w * w + .02) : ground.rgb * (amb.rgb + all * .3); }
      else { s1 = wall.rgb * (amb.rgb + all * (.12 + .12 * smoothstep(0., H, q.y)) + sky * .1); if (m == ${MAT.mirror}) s1 *= mix(1., .3, max(textureLod(uShade, vec3((q.x + r.x * -.3) / W, -(q.z - r.z * .3) / D, float(vSlot)), 0.).r * step(q.y, .95), step(q.y, .1))); // furniture along the wall shows as its shape
        if (sd || t == e.z && r.z > 0.) s1 = mix((all * .12 + amb.rgb) * wall.rgb, mirror(world(r, fr), rough) * .85, glazed(sd ? beside(q, si, fr).xy : q.xy, sd ? g2 : g, sd ? bays2 : bays, 1., sd ? vec4(0.) : door, hi.z)); }
      float f = m == ${MAT.mirror} ? .88 : mix(.04, .55, metal) + (1. - rough) * .7 * pow(1. - abs(dot(n, v)), 5.); f *= m == ${MAT.glassy} ? 2.5 : 1.; lit = mix(lit, s1 * mix(vec3(1.), c * 1.3, metal) * (ao * .5 + .5), min(f, .95));
    }
    // ---- seen from the street through the pane
    vec3 eye2 = beside(vEye, si, fr), v2 = turn(v, si), way1 = vec3(v.xy, -v.z); float t1 = vEye.z > zg ? (zg - vEye.z) / v.z : -1., t2 = glass2 && eye2.z > z2 ? (z2 - eye2.z) / v2.z : -1., f = 0., shut = 1.; // through the wall it meets last it comes in
    if (org.w < .5 && max(t1, t2) > 0.) {
      vec2 q = vEye.xy + v.xy * t1; bool sd = t2 > t1; if (!sd && door.w > .5 && q.x > door.x && q.x < door.y && q.y < hi.z) shut = 1. - door.z; if (sd) way1 = vec3(-v.x, v.yz);
      f = min((.06 + .94 * pow(1. - abs(sd ? v.x : v.z), 5.)) * 1.25, 1.) * shut; lit *= mix(vec3(1.), vec3(.9, .94, .92), shut);
    }
    if (light2) { way1 = v; f = .85; } // the street's light in the window on the other side
    if (f > 0.) lit = mix(lit, mirror(world(way1, fr), 0.), f);
  }
  gl_FragColor = vec4(lit, 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}`
/** Rooms: opaque, drawn before the city. `words` is the lettering. */
export function roomMaterial(words: Texture, reversed: boolean) {
  const m = new ShaderMaterial({ name: 'interiors', vertexShader: vertex.replace('NEARER', reversed ? '.5 * gl_Position.w + .5 * gl_Position.z' : '-.5 * gl_Position.w + .5 * gl_Position.z'), fragmentShader: fragment, lights: true, fog: true,
    uniforms: { ...UniformsUtils.clone(UniformsLib.lights), ...UniformsUtils.merge([UniformsLib.fog]), uRooms: { value: roomTex }, uShade: { value: shadeTex }, uWords: { value: words }, uKinds: { value: kinds }, uPictures: { value: pictures } } })
  Object.assign(m.uniforms, day.u, surfaceUniforms); void paintPictures(); return m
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
