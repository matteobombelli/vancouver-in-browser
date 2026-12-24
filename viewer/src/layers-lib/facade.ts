// Windows and wall materials in the shader. Every pattern is box-filtered over the pixel footprint and fades to
// its mean colour before its period gets under ~2 px, so nothing shimmers far away.
import { ROOF } from './roof'
import { MeshStandardMaterial } from 'three'

const PARS = /* glsl */`
flat varying vec4 vFace; // start along u, width (0 = too small for windows), top, pavement on the building's highest side (metres above its base)
flat varying vec2 vPave; // the pavement at this wall's two ends
flat varying vec4 vKind; // is-wall, seed, floor height (0 = unknown), style
#ifdef FAR
#define vEave vFace.zzzz // far levels and boxes have walls that end level
#else
flat varying vec4 vEave; // height of the wall's top at its left end and its right end, where along it the highest point is
#endif
flat varying vec2 vAlong; // world x,z of the direction u runs in: cross(up, wall normal)
float hash(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
// fraction of the pixel [x-w/2, x+w/2] inside [a, b]
float band(float x, float w, float a, float b) { return clamp((min(x + .5 * w, b) - max(x - .5 * w, a)) / w, 0., 1.); }
// same for [a, b] repeating every P, going to the mean (b-a)/P before P reaches 2 px
float pulseSum(float x, float P, float a, float b) { float k = floor(x / P); return k * (b - a) + clamp(x - k * P - a, 0., b - a); }
float pulse(float x, float w, float P, float a, float b) {
  if (w >= .42 * P) return (b - a) / P;
  float c = (pulseSum(x + .5 * w, P, a, b) - pulseSum(x - .5 * w, P, a, b)) / w;
  return mix(c, (b - a) / P, smoothstep(.18, .42, w / P));
}
/** top of the wall at x metres along it: straight from each end to the highest point */
#ifdef FAR
#define roofAt(x) vFace.z
#else
float roofAt(float x) { return x < vEave.z ? mix(vEave.x, vFace.z, clamp(x / max(vEave.z, .01), 0., 1.)) : mix(vFace.z, vEave.y, clamp((x - vEave.z) / max(vFace.y - vEave.z, .01), 0., 1.)); }
#endif
float noise(vec2 p) {
  vec2 i = floor(p), t = fract(p); t = t * t * (3. - 2. * t);
  return mix(mix(hash(vec3(i, 1.)), hash(vec3(i + vec2(1, 0), 1.)), t.x), mix(hash(vec3(i + vec2(0, 1), 1.)), hash(vec3(i + 1., 1.)), t.x), t.y);
}

// lamp-lit or dim room behind the glass: from point p (x across, y up, z = 0 at the glass) follow d to the box of this size.
// Returns the colour of what is hit, about 0.5 on average. aa = pixel size in metres.
vec3 room(vec3 p, vec3 d, vec3 size, vec3 id, float aa, float shop) {
  p.xy = clamp(p.xy, vec2(.001), size.xy - .001);
  vec3 dd = mix(d, vec3(1e-4), step(abs(d), vec3(1e-4)));
  vec3 t = (step(0., dd) * size - p) / dd;
  float s = min(t.x, min(t.y, t.z));
  vec3 q = p + d * s;
  float h1 = hash(id), h2 = hash(id.zxy + 5.), h3 = hash(id.yzx + 9.);
  vec3 paint = mix(vec3(.72, .66, .55), mix(vec3(.45, .55, .6), vec3(.7, .42, .3), step(.5, h2)), step(.65, h1) * .7) * (.7 + .45 * h3);
  if (shop > 0.) paint = s == t.z ? mix(mix(vec3(.86, .82, .74), vec3(.24, .36, .42), step(.45, h1)), vec3(.62, .3, .16), step(.8, h1)) * (.75 + .4 * h3) : vec3(.92, .89, .82);
  float trade = shop > 0. ? fract(h1 * 7.) : 1.; // of a shop: under .5 shelves, under .75 tables and chairs, else a desk and plants
  vec3 c;
  if (s == t.y) c = d.y < 0. ? mix(vec3(.3, .2, .12), vec3(.25, .26, .28), step(.5, h2)) : vec3(.8, .8, .78) * (1. + .6 * band(fract(q.x / 1.7), aa / 1.7, .35, .65) * band(fract(q.z / 2.1), aa / 2.1, .4, .6));
  else c = paint * (s == t.x ? .72 : 1.);
  if (aa > .09) {} // too small for furniture
  else if (s == t.z) { // furniture and pictures against the back wall; shelves in shops
    float u = q.x / size.x;
    float a = band(u, aa / size.x, .08 + .3 * h1, .4 + .4 * h1) * band(q.y, aa, 0., .7 + .5 * h2);
    float b = band(u, aa / size.x, .62 + .2 * h3, .8 + .2 * h3) * band(q.y, aa, 0., 1.3 + .9 * h1);
    float pic = band(u, aa / size.x, .2 + .4 * h2, .36 + .4 * h2) * band(q.y, aa, 1.4, 2.);
    c = mix(c, vec3(.16, .11, .09) + .25 * vec3(h3 * h3), a); c = mix(c, vec3(.1, .09, .09), b); c = mix(c, vec3(.2, .35, .4) * (.5 + h1), pic * step(.5, trade));
    if (trade < .5) { // goods on shelves, a stretch of each kind, all cartons of a kind alike
      float row = floor(q.y * 2.4), y = fract(q.y * 2.4), kind = floor(q.x * 1.2 + 3. * hash(vec3(row, h2, 1.))), g = hash(vec3(kind, row, h3)), g2 = fract(g * 41.), sells = fract(h1 * 13.);
      bool jars = hash(vec3(row, h1, 7.)) < .34; // a third of the rows: bottles and jars; else boxes, books, folded things
      float wide = jars ? .1 + .05 * g2 : .07 + .17 * g2, it = hash(vec3(floor(q.x / wide), row, h2)), l = abs(fract(q.x / wide) - .5), tall = jars ? .5 + .34 * g2 + .08 * it : .3 + .3 * g2 + .22 * it;
      // colours of what the shop sells: food, a chemist's, clothes, books and things for the house
      vec3 one = sells < .3 ? vec3(.42, .4, .3) : sells < .5 ? vec3(.68, .68, .66) : sells < .75 ? vec3(.15, .19, .27) : vec3(.33, .26, .18), two = sells < .3 ? vec3(.2, .28, .15) : sells < .5 ? vec3(.34, .45, .5) : sells < .75 ? vec3(.4, .37, .33) : vec3(.18, .28, .28), three = sells < .3 ? vec3(.48, .37, .17) : sells < .5 ? vec3(.58, .54, .48) : sells < .75 ? vec3(.11, .11, .12) : vec3(.54, .5, .42);
      vec3 item = (g < .4 ? one : g < .7 ? two : g < .95 ? three : vec3(.4, .15, .11)) * (.72 + .35 * g2) * (.85 + .3 * it);
      float body = jars ? mix(.42, .15, smoothstep(.6, .72, y / tall)) : .47; if (jars) item *= 1.15 - 1.6 * l * l / (body * body) * .4;
      float fine = 1. - smoothstep(.04, .09, aa), there = band(q.y, aa, .08, 2.1) * band(u, aa / size.x, .07, .93);
      vec3 rack = mix(vec3(.12, .1, .085), item, band(y, aa * 2.4, .1, tall) * band(l, aa / wide, -1., body) * step(.14, fract(it * 29.)));
      c = mix(c, mix(vec3(.25, .23, .2), mix(rack, vec3(.42, .38, .32), band(y, aa * 2.4, 0., .09)), fine), there);
    }
  } else if (s == t.x) c *= 1. - .6 * band(q.z, aa, size.z * (.3 + .3 * h2), size.z * (.55 + .4 * h2)) * band(q.y, aa, 0., 1. + h3);
  // tables, counters and sofas part way in: a second depth that slides past the back wall
  float zm = size.z * (.18 + .2 * h2), tm = (zm - p.z) / dd.z, depth = q.z / size.z;
  if (tm < s && aa < .09) {
    vec3 m = p + d * tm;
    float a = 0.; vec3 f = vec3(.12, .09, .07);
    if (trade >= .5 && shop > 0.) {
      if (trade < .75) { // tables and chairs: thin tops, legs, backs
        float u = m.x / 1.9 + h3, l = fract(u) * 1.9; f = mix(vec3(.3, .18, .09), vec3(.07), step(.5, h2));
        a = max(max(band(l, aa, .3, 1.05) * band(m.y, aa, .7, .75), band(l, aa, .65, .7) * band(m.y, aa, 0., .7)), max(band(l, aa, 1.2, 1.62) * band(m.y, aa, .42, .47), max(band(l, aa, 1.57, 1.62) * band(m.y, aa, 0., .88), band(l, aa, 1.2, 1.24) * band(m.y, aa, 0., .44))));
      } else { // a desk, a plant in a pot
        float at = size.x * (.3 + .3 * h2), l = m.x - at; f = mix(vec3(.34, .21, .11), vec3(.6, .58, .54), step(.5, h3)) * (m.y > 1.04 ? 1.4 : 1. - .3 * step(.9, fract(m.x * 1.4)));
        a = band(l, aa, -1.1, 1.1) * band(m.y, aa, 0., 1.1);
        vec2 p = m.xy - vec2(size.x * (h2 < .5 ? .82 : .14), 1.05); float r = length(p * vec2(1., .75)), turn = atan(p.y, p.x), leaf = 1. - smoothstep(-aa, aa, r - .27 - .07 * sin(turn * 5. + h1 * 20.) - .06 * sin(turn * 13. + r * 9.) - .04 * sin(turn * 23.)), pot = band(p.x, aa, -.17, .17) * band(p.y, aa, -1.05, -.6);
        if (leaf + pot > 0.) { f = mix(f, mix(vec3(.05, .1, .035) * (1. + .9 * sin(p.x * 31.) * sin(p.y * 27.)), vec3(.45, .4, .34), pot), max(leaf, pot)); a = max(a, max(leaf, pot)); }
      }
    } else {
    float u = m.x / 1.5 + h3, high = .6 + .55 * hash(vec3(floor(u), h1, 3.));
    a = band(fract(u), aa / 1.5, .08, .82) * band(m.y, aa, 0., high) * step(.55 - .25 * shop, hash(vec3(floor(u), h2, 8.)));
    f = mix(vec3(.12, .09, .07), paint * .6, hash(vec3(floor(u), h3, 4.))) * (1. + .8 * band(m.y, aa, high - .07, high));
    }
    c = mix(c, f, a);
    depth = mix(depth, zm / size.z, a);
  }
  vec3 e = min(q, size - q); float corner = min(s == t.x ? 9. : e.x, min(s == t.y ? 9. : e.y, s == t.z ? 9. : size.z - q.z));
  return c * mix(1.15, .55, depth) * mix(.55, 1.15, q.y / size.y) * (.66 + .34 * smoothstep(0., 1., corner)); // the light falls off to the back, to the floor and into the corners
}
// is this room's light on at night? id = room, floor
float roomLit(vec2 id, float seed, float share, float office) {
  float h = hash(vec3(id, seed + 3.));
  if (office > 0.) { // whole floors and strips
    float f = hash(vec3(id.y, seed, 71.));
    h = f < .1 ? h * .2 : (hash(vec3(floor(id.x / 4.), id.y, seed + 13.)) < .12 ? h * .25 : .1 + .9 * h);
  }
  float thr = .06 + .85 * hash(vec3(id.yx, seed + 29.));
  return step(h, share) * smoothstep(thr, thr + .05, uDayNight);
}
// a few bright groups among dark ones, with the right mean
float litGroup(vec2 cell, float level, float seed, float mean) { return mean * (step(hash(vec3(floor(cell / exp2(level)), seed + level * 17.)), .3) * 2.8 + .2); }
// share of rooms lit around here; px = pixel size in rooms and floors. Groups of rooms keep towers uneven from far away without sparkle.
float litAt(vec2 cell, vec2 px, float seed, float share, float office) {
  float L = max(0., log2(max(px.x, px.y) * 3.)), mean = share * smoothstep(.06, .93, uDayNight);
  if (L == 0.) return roomLit(floor(cell), seed, share, office);
  float i = floor(L);
  float a = i < .5 ? roomLit(floor(cell), seed, share, office) : litGroup(cell, i, seed, mean);
  return mix(a, litGroup(cell, i + 1., seed, mean), L - i);
}
`

const MAIN = /* glsl */`
vec3 base = pow(vColor.rgb, vec3(2.2)); // sRGB bytes
float glassCov = 0., rough = .88;
vec3 glow = vec3(0.), bump = vec3(0.); // light the wall itself gives off; world-space change of its normal
vec2 ux = dFdx(vUv), uy = dFdy(vUv), fw = max((abs(ux) + abs(uy)) * 1.2, vec2(.004));
if (vKind.x < .5) {
  ${ROOF}
} else {
  int style = int(vKind.w + .5);
  float seed = vKind.y, r1 = hash(vec3(seed, 3., 7.)), r2 = hash(vec3(seed, 11., 5.)), r3 = hash(vec3(seed, 19., 2.)), r4 = hash(vec3(seed, 23., 13.));
  float x = vUv.x - vFace.x, v = vUv.y, width = vFace.y, top = vFace.z, wx = fw.x, wy = fw.y, px = max(wx, wy);
  float high = vFace.w, pave = mix(vPave.x, vPave.y, clamp(x / max(width, .5), 0., 1.));
  // wall axes: T along u, up, N out. d = view ray in (along, up, inward), sun = sun in (along, up, out)
  vec3 T = vec3(vAlong.x, 0., vAlong.y), N = vec3(-vAlong.y, 0., vAlong.x), V = normalize(vDay - cameraPosition);
  vec3 d = vec3(dot(V, T), V.y, max(-dot(V, N), .12)), sun = vec3(dot(uDaySun, T), uDaySun.y, dot(uDaySun, N));
  float sunOn = smoothstep(.03, .15, sun.z) * (1. - .8 * uDayNight);
  // what it is and how old (pipeline/style/assign.py, look): type 1 house, 2 flats, 3 church; age 1 before 1930, 2 to 1949, 3 to 1964, 4 to 1985, 5 to 2004, 6 later
  // + 100: the wall is a shopfront, + 200: the back of a building with shops (pipeline/buildings/fronts.py)
  int look = int(vColor.a * 255. + .5), front = look > 250 ? 0 : look / 100; look -= front * 100; int type = look / 10, age = look % 10;
  if (look > 99) { type = style == 5 ? (top < 11. ? 1 : 2) : style == 2 ? 2 : 0; age = style == 5 ? 1 + int(r3 * 5.99) : style == 4 ? 1 : style == 3 ? 3 + int(r2 * 2.) : 5; }
  bool house = style == 5 && type == 1;
  float roof = roofAt(x), eave = min(vEave.x, vEave.y); // top of the wall here; where a gable starts
#ifdef FAR
  const bool gable = false;
#else
  bool gable = top - eave > .9;
#endif

  vec3 wall = base, frame = vec3(.09), glass = vec3(.03, .045, .06), trim = base;
  // win = x0, x1 (share of bay), y0, y1 (m); D = how far the glass sits back; panes = lights side by side
  // pipeline/interiors/pack.py windows() repeats the sums for ground floors and houses: change both together
  float bay = 2.6, fh = 3.8, ground = 4.6, D = .15 + .25 * r3, panes = 1., transom = 0., fr = .05, casing = 0., bars = 0.;
  vec4 win = vec4(.23, .77, .9, 2.9);
  // mat = the wall, matUp = above split, foot2 = below footTop; con = how strong its picture shows
  int mat = SURF_CAST, matUp = SURF_CAST, foot2 = SURF_CONCRETE; vec3 wall2 = base, footCol = vec3(.3, .29, .265); float split = 1e4, footTop = -1e4, con = 1.;
  float office = 1., share = .2, refl = .16, grime = (age > 5 ? .3 : age > 4 ? .6 : 1.) * (.55 + .9 * r1);
  // base = the building's real colour: the wall's, or the glass tint for styles 1 and 2
  if (style == 1) { // glass curtain wall
    bay = 1.25 + .5 * r3; win = vec4(.025 + .015 * r4, .975 - .015 * r4, r1 < .3 ? .28 : .75 + .4 * r4, 3.74);
    glass = base * (.55 + .15 * r2);
    wall = base * (r2 < .6 ? .95 : 1.4) + .012; frame = r1 < .7 ? vec3(.22, .25, .27) : vec3(.05); trim = frame;
    D = .02 + .03 * r4; fr = .015; refl = .34; mat = SURF_PLASTER; con = .5; grime *= .3; transom = r3 < .3 ? .72 : 0.;
  } else if (style == 2) { // residential glass tower
    bay = 2.8 + 1.1 * r3; fh = 3.; win = vec4(.02, .98, r4 < .5 ? .24 : .45, 2.96);
    wall = mix(vec3(.5, .48, .44), vec3(.6, .6, .58), r1); // pale slab edges
    glass = base * .65; frame = r2 < .5 ? vec3(.3, .32, .33) : vec3(.07); trim = frame; con = .8; grime *= .7;
    D = .05 + .1 * r2; panes = r3 < .5 ? 2. : 3.; office = 0.; share = .35; refl = .24;
  } else if (style == 3) { // concrete and stucco
    if (r4 < .22) win.xy = vec2(.0, 1.);                                   // ribbon windows
    else if (r4 < .5) { bay = 3.2; win.xy = vec2(.14, .86); panes = 3.; }
    else if (r4 < .75) { win = vec4(.28, .72, .55, 3.0); }
    else { win.xy = vec2(.18, .82); panes = 2.; }
    mat = age < 4 ? (r2 < .55 ? SURF_STUCCO : r2 < .75 ? SURF_BRICK_PAINTED : SURF_CAST) : age < 5 ? (r2 < .4 ? SURF_WEATHERED : r2 < .6 ? SURF_DASH : SURF_CAST) : (r2 < .4 ? SURF_STUCCO : r2 < .6 ? SURF_STONE : SURF_CAST);
    frame = r1 < .5 ? vec3(.045) : vec3(.35, .37, .38); trim = base * 1.1;
    foot2 = r3 < .5 ? SURF_GRANITE : SURF_CONCRETE; footCol = r3 < .5 ? vec3(.09, .088, .085) : base * .7;
  } else if (style == 4) { // brick or stone
    fh = 3.4; D = .12 + .18 * r3; office = 0.; share = .3;
    if (r4 < .45) { bay = 1.8 + .5 * r1; win = vec4(.28, .72, .8, 2.45 + .35 * r2); transom = .5; }
    else if (r4 < .75) { bay = 2.9 + .5 * r1; win = vec4(.17, .83, .8, 2.6); panes = 2.; transom = r2 < .5 ? .5 : .72; }
    else { bay = 3.7; win = vec4(.14, .86, .75, 2.6); panes = 3.; transom = .72; }
    bool red = base.r > base.b * 1.45; if (red) wall = base * 1.1 + vec3(.022, .02, .016);
    mat = red ? (age > 3 || r2 > .7 ? SURF_BRICK_BROWN : r1 < .12 ? SURF_BRICK_DARK : SURF_BRICK) : type == 3 ? (r2 < .5 ? SURF_ROCKFACE : SURF_STONE) : r2 < .3 ? SURF_BRICK_BROWN : r2 < .55 ? SURF_BRICK_PAINTED : SURF_STONE;
    trim = r1 < .5 ? vec3(.5, .46, .385) : red ? vec3(.36, .33, .28) : wall * 1.15 + .04; frame = r2 < .45 ? vec3(.55, .53, .47) : r2 < .8 ? vec3(.045, .05, .045) : vec3(.05, .1, .075);
    foot2 = r3 < .6 ? SURF_ROCKFACE : SURF_GRANITE; footCol = r3 < .6 ? vec3(.28, .265, .24) : vec3(.1);
  } else if (style == 5) { // wood frame house / walk-up
    bay = 2.8 + 1.2 * r3; fh = 2.9; ground = 0.; win = vec4(.33, .67, 1., 2.25);
    if (r4 < .35) { win.xy = vec2(.2, .8); panes = 2.; } else if (r4 < .5) { win = vec4(.22, .78, .75, 2.3); panes = 3.; } else transom = r1 < .5 ? .5 : 0.;
    D = .05 + .05 * r1; office = 0.; share = .35;
    float two = high + (front > 0 ? 4.2 : .3 + clamp(vKind.z > 0. ? vKind.z : 2.9, 2.2, 8.)), pale = dot(base, vec3(.3, .6, .1)); // two = the second floor
    trim = pale > .3 ? (r2 < .7 ? vec3(.7, .69, .65) : base * .35) : vec3(.62, .6, .54); frame = vec3(.6, .6, .57);
    if (age == 1) { // character house, Craftsman: lap siding, shingles upstairs or in the gable, wide painted trim
      mat = r2 < .72 ? SURF_SIDING : r2 < .86 ? SURF_SHINGLE_WALL : SURF_STUCCO; casing = .115; bars = r3 < .55 ? 1. : 0.; frame = r1 < .6 ? vec3(.62, .61, .57) : r1 < .8 ? vec3(.05, .08, .06) : vec3(.12, .025, .02);
      matUp = r3 < .8 ? SURF_SHINGLE_WALL : SURF_SIDING; wall2 = r1 < .35 ? base : r1 < .7 ? base * .72 : mix(base, vec3(.42, .36, .26), .6); split = r4 < .4 && top > two + 2. ? two - .1 : gable ? eave - .1 : 1e4;
      foot2 = r4 > .75 ? SURF_RUBBLE : SURF_CONCRETE; footTop = high + .12;
    } else if (age == 2) { // stucco box, siding in the gable
      mat = r2 < .75 ? SURF_DASH : SURF_SIDING; casing = .07; matUp = SURF_SIDING; wall2 = r1 < .5 ? base : vec3(.6, .59, .55); split = gable ? eave - .1 : 1e4; footTop = high + .05; bars = r3 < .3 ? 1. : 0.;
    } else if (age == 3) {
      mat = r2 < .45 ? SURF_DASH : r2 < .7 ? SURF_STUCCO : SURF_SIDING; casing = .05; footTop = high + .05;
      if (r1 < .4) { matUp = mat; split = high + 1.15; mat = r3 < .5 ? SURF_BRICK_BROWN : SURF_SIDING; wall = r3 < .5 ? vec3(.2, .1, .07) : base * .5; } // a band of brick or dark boards below the windows
    } else if (age == 4) { // Vancouver Special: brick or stone round the ground floor at the front, stucco above, aluminium windows
      mat = r2 < .5 ? SURF_DASH : SURF_STUCCO; frame = r1 < .6 ? vec3(.42, .43, .43) : vec3(.07, .055, .045); trim = vec3(.13, .08, .05);
      if (house && width > 6. && width < 11.5 && top > two + 1.5) { matUp = mat; split = two - .12; mat = r3 < .55 ? SURF_BRICK_BROWN : r3 < .8 ? SURF_RUBBLE : SURF_ROCKFACE; wall = r3 < .3 ? vec3(.22, .095, .06) : r3 < .55 ? vec3(.33, .23, .16) : vec3(.33, .3, .26); }
    } else if (age == 5) { // big stucco houses and walk-ups with moulded surrounds
      mat = SURF_STUCCO; casing = .13; trim = base * 1.12 + .02; frame = vec3(.68); if (type == 2 && r1 < .6) { matUp = SURF_SIDING; wall2 = base * 1.1; split = two - .1; mat = SURF_BRICK_BROWN; wall = vec3(.24, .12, .085); }
    } else { // new: fibre-cement boards or panels, black windows, some cedar
      mat = r2 < .55 ? SURF_SIDING : r2 < .75 ? SURF_STUCCO : SURF_BOARD; con = r2 < .75 ? 1. : .35; frame = r1 < .75 ? vec3(.025) : vec3(.68); trim = r1 < .5 ? base : frame; casing = r3 < .5 ? 0. : .08;
      if (r4 < .45) { matUp = mat; split = two - .1; mat = SURF_CEDAR; wall = vec3(.3, .15, .07); con = 1.; } footTop = high + .1;
    }
    if (type == 2 && age > 1 && age < 5) { mat = r2 < .6 ? SURF_STUCCO : SURF_DASH; split = 1e4; wall = base; casing = 0.; }
    if (!house) footTop = min(footTop, high - .05);
  } else if (style == 6) { // industrial
    bay = 6. + 2. * r3; fh = 5.; ground = 0.; win = vec4(.36 - .2 * r4, .64 + .2 * r4, 3.3, 4.1); panes = 3.; D = .1;
    mat = age < 4 ? (r1 < .45 ? SURF_BRICK_PAINTED : r1 < .7 ? SURF_METAL : SURF_STUCCO) : r1 < .6 ? SURF_METAL : SURF_CAST; share = .12; footTop = pave + .5;
  } else { con = .7; mat = top < 5.5 ? (r1 < .45 ? SURF_SIDING : r1 < .85 ? SURF_STUCCO : SURF_CAST) : r1 < .5 ? SURF_WEATHERED : SURF_CAST; } // garages and sheds; parkades
  if (front > 0 && (style == 5 || style == 6)) ground = 4.2;
  if (vKind.z > 0.) { float f = clamp(vKind.z, 2.2, 8.); win.zw *= f / fh; fh = f; }

  // ---- where the windows are ----
  bool glazed = style != 7 && width > 0., gf = false, one = false; // one = a single row of its own: shopfronts, an attic window
  // floors are level and counted from the pavement on the high side; where the street falls away the shops step down with it, and once a whole
  // storey fits between them and the first floor line, it gets its windows too
  float line = high + ground, B = width / max(1., floor(width / (3.6 + 1.6 * r3) + .5)), fall = abs(vPave.y - vPave.x) * B / max(width, .5) * .5, X = x, vu = v, H = fh, nf = 0.;
  float foot = mix(vPave.x, vPave.y, clamp((floor(x / max(B, .1)) + .5) * B / max(width, .5), 0., 1.));
  float below = ground > 0. ? max(0., floor((line - foot - 4.) / fh)) : 0., gtop = line - below * fh, shopTop = min(style <= 2 ? 99. : foot + 3.5, min(gtop - .9, top - .7)); // glass towers: a lobby as high as the storey
  float colId = 0., rowId = 0., k = 0., upper = 0., inside = 0., cx = 0., cy = 0., area = 0., jamb = 0., flatR = 0., lit = 1., winPx = 0., det = 0.;
  vec4 w = win; vec2 a = vec2(0.), b = vec2(0.), cell = vec2(0.), o = vec2(0.);
  if (glazed) {
    gf = ground > 0. && front != 2 && v < gtop - .3 && shopTop > foot + fall + 1.5; one = gf;
    inside = band(x, wx, 0., width);
    if (gf) { // shopfronts and lobby
      H = gtop; nf = 1.;
      w = vec4(.06, .94, foot + fall + .35, shopTop); D = .2 + .4 * r2; panes = B > 4. ? 3. : 2.; transom = .78; fr = .04; bars = 0.;
      frame = r4 < .5 ? vec3(.035) : (r4 < .75 ? vec3(.3, .31, .32) : vec3(.04, .1, .08)); trim = wall;
      glass = vec3(.02, .028, .035); office = 0.; share = .8; refl = .08;
    } else {
      B = width / max(1., floor(width / bay + .5));
      if (ground == 0.) { // houses and sheds: basement windows show where the ground falls below the sill
        line += style == 5 ? .3 : 0.; foot = mix(vPave.x, vPave.y, clamp((floor(x / B) + .5) * B / width, 0., 1.)) + abs(vPave.y - vPave.x) * B / width * .4;
        below = -ceil((foot + .25 - win.z - line) / fh - .001);
      }
      vu = v - line;
      float full = floor((top - (style <= 2 ? .2 : .5) - line - min(win.w, fh)) / fh) + 1.;
      nf = max(0., gable ? max(min(full, 1.), floor((mix(eave, top, .45) - .3 - line - min(win.w, fh)) / fh) + 1.) : full);
      float attic = line + nf * fh + .3; // where a gable leaves no room for a row of windows, one small window under the ridge
      if (gable && style == 5 && v > attic - .3 && vEave.z > .8 && vEave.z < width - .8 && min(roofAt(vEave.z - .6), roofAt(vEave.z + .6)) > attic + 1.35) {
        one = true; B = 1.6; X = x - vEave.z + .8; inside = band(X, wx, 0., B); vu = v - attic + 1.; w = vec4(.2, .8, 1., 2.05); H = 9.; panes = 1.; transom = bars = 0.;
      }
    }
    colId = floor(X / B); rowId = gf ? -1. : one ? 50. : floor(vu / fh);
    if (!one && nf > 1.5 && rowId > nf - 1.5) { // top floor
      if (style == 4) { w.w -= .3 * step(r1, .6); transom = 0.; }
      else if (style == 3 && r1 < .5) w.z = min(w.z, .3);
    }
    k = 1. - smoothstep(.15, .35, max(wx / B, wy / H));
    a = vec2(w.x * B, w.z); b = vec2(w.y * B, min(w.w, H));
    upper = one ? 1. : band(vu, wy, -below * fh, nf * fh);
    if (nf + below < .5 && !one) upper = 0.;
    if (!one && gable && rowId > (ground > 0. ? -.5 : .5)) upper *= step(line + rowId * fh + b.y + .25, min(roofAt(colId * B + a.x - .1), roofAt(colId * B + b.x + .1))); // no window cut by the slope of the roof
    cx = pulse(X, wx, B, a.x, b.x) * inside; cy = one ? band(vu, wy, a.y, b.y) : pulse(vu, wy, fh, a.y, b.y);
    cell = vec2(X - colId * B, vu - (one ? 0. : rowId * fh));
    // trace to the glass plane while a window is big enough to show its sides
    winPx = min((b.x - a.x) / wx, (b.y - a.y) / wy); det = smoothstep(6., 11., winPx);
    o = d.xy / d.z * D * det;
    float gx = cx, gy = cy;
#ifndef FAR
    if (det > 0.) {
      vec2 ga = max(a, a - o), gb = max(ga, min(b, b - o));
      gx = pulse(X, wx, B, ga.x, gb.x) * inside; gy = one ? band(vu, wy, ga.y, gb.y) : pulse(vu, wy, fh, ga.y, gb.y);
      if (sunOn > 0.) { // the part of the glass the sun reaches
        vec2 so = sun.xy / max(sun.z, .05) * D, la = max(ga, a - o - so), lb = max(la, min(gb, b - o - so));
        float lx = pulse(X, wx, B, la.x, lb.x) * inside, ly = one ? band(vu, wy, la.y, lb.y) : pulse(vu, wy, fh, la.y, lb.y);
        lit = clamp(lx * ly / max(gx * gy, 1e-3), 0., 1.);
      }
    }
#endif
    area = gx * gy * upper; jamb = max(0., cx - gx) * cy * upper; flatR = gx * max(0., cy - gy) * upper;
  }

  // ---- the wall ----
  vec3 col = wall;
  float down = roof - v, board = 0.; // board = share of the pixel that is painted trim, without the wall's relief
  if (v > split) col = wall2;
  if (v < footTop) col = footCol;
#ifndef FAR
  float near = style == 1 ? 0. : 1. - smoothstep(.07, .15, px), dirty = style == 1 ? 0. : 1. - smoothstep(.1, .22, px); // each picture ends where its pattern gets finer than two pixels
  if (dirty > 0. && cx * cy * upper < .99) { // not all window
    vec2 blot = vec2(.5);
    if (near > 0.) {
      int m = v < footTop ? foot2 : v > split ? matUp : mat; vec2 q = vUv + vec2(seed * 1.7, 0.), qx = ux, qy = uy;
      // brick over a window stands on end
      if (style == 4 && r1 >= .5 && !gf && upper > 0. && cell.y > b.y && cell.y < b.y + .23 && cell.x > a.x - .12 && cell.x < b.x + .12) { q = q.yx; qx = qx.yx; qy = qy.yx; col *= .88; }
      vec2 e = vec2(dot(qx, qx), dot(qy, qy)); qx *= max(1., sqrt(e.y / max(e.x, 1e-12)) * .25); qy *= max(1., sqrt(e.x / max(e.y, 1e-12)) * .25); // at a slant: four taps, not eight
      vec3 tint; vec4 sf = surfGrad(m, q, qx, qy, tint); // in the shade the sky still lights ledges from above
      col *= mix(vec3(1.), tint, near * con) * (1. - clamp(sf.z, -.6, .6) * near * con * (.45 - .35 * sunOn));
      bump = -(T * sf.y + vec3(0., 1., 0.) * sf.z) * .7 * con * near; rough = mix(.88, sf.w, near);
    }
    float own = seed * 3.1 + width * 2.7 + vPave.x * 5.3; // walls start at 0 again: without this each side of a house has the same stains
    blot = mix(blot, wear(vUv * .43 + own, ux * .43, uy * .43), dirty); vec2 run = runs(vec2(x * (.6 + .5 * r3) + own, v * .45), vec2(ux.x, ux.y * .45), vec2(uy.x, uy.y * .45));
      float s = smoothstep(.55, .98, run.x) * smoothstep(.15 + .3 * r4, .75 + .2 * r4, blot.x + .15 * r1), low = v - pave, dirt = (.12 + .88 * s) * exp(-max(down, 0.) * .8) * .8; // from the top of the wall
      if (!gf && upper > 0. && cell.y < a.y) { // below a sill, most at its ends
        float under = a.y - cell.y, end = min(abs(cell.x - a.x), abs(cell.x - b.x));
        dirt += band(cell.x, wx, a.x - .14, b.x + .14) * exp(-under * 1.5) * (.2 + .8 * exp(-end * 6.)) * (.25 + .75 * s) * .8;
      }
      if (style == 3 && age < 6) dirt += s * exp(-fract((line - v) / fh) * fh * 1.5) * .35; // from every joint between floors
      dirt += .22 * smoothstep(.85, .99, run.x) * smoothstep(.6, .9, blot.x);
      col *= mix(vec3(1.), vec3(.42, .4, .355), min(dirt * grime, 1.) * (.2 + .35 * r4) * dirty);
      col *= 1. + ((blot.x - .5) * .2 - smoothstep(.62, .9, blot.y) * .05) * dirty * min(grime + .3, 1.);
      // splashed and mossy at the foot, more on the shady side
      float wet = 1. - smoothstep(.1, .45 + blot.x, low), damp = smoothstep(.2, -.5, -N.z) * smoothstep(.5, .85, blot.x) * (1. - smoothstep(.3, 3.5, low)) * float(style > 2);
      col *= mix(vec3(1.), vec3(.6, .585, .53), wet * .7 * dirty * min(grime + .3, 1.)); col = mix(col, col * vec3(.72, .84, .55), damp * dirty * grime * .4);
      // patches of newer plaster, paint or pointing
      if (px < .3 && style > 2 && style != 5) {
        vec2 c = floor(vec2(x, v) / vec2(4.1, 3.3)), l = vec2(x, v) - c * vec2(4.1, 3.3); float h = hash(vec3(c, seed + 61.)), g = fract(h * 57.);
        if (h < .1) { vec2 lo = vec2(.3 + 1.2 * g, .3 + g), hi = lo + vec2(.7 + 1.6 * fract(h * 131.), .5 + 1.2 * fract(h * 211.)); col *= 1. + (g < .5 ? .13 : -.1) * band(l.x, wx, lo.x, hi.x) * band(l.y, wy, lo.y, hi.y) * (1. - smoothstep(.15, .3, px)); }
      }
  }
#endif
  if (style == 3 || style == 2) col *= 1. - .3 * (pulse(v - high - ground, wy, fh, 0., .025) + step(.5, r2) * float(style == 3) * pulse(x, wx, bay * 2., 0., .02)); // joints between floors and panels
  {
#ifndef FAR
    if (px < .16 && style != 5 && width > 5. && (!glazed || nf + below < .5) && !gf) { // a blank side wall: pour lines, paint over old writing, a pipe, grilles, a line of dirt along the ground
      float low = v - pave, fine = 1. - smoothstep(.08, .16, px); vec2 blot = wear(vUv * .21 + seed * 1.9 + width, ux * .21, uy * .21);
      if (style == 3 || style == 7) col *= 1. - fine * (.3 * pulse(low, wy, 2.4, 0., .035) + .18 * pulse(x, wx, 7.2, 0., .03)) * (.4 + blot.x) + fine * (hash(vec3(floor(low / 2.4), floor(x / 7.2), seed + 83.)) - .5) * .14;
      float n = floor(x / 13.), h = hash(vec3(n, seed + floor(width), 91.)), g = fract(h * 61.), l = x - n * 13. - 1. - 3. * g, W = 4. + 4. * fract(h * 17.), ragged = (blot.x - .5) * .5;
      if (h < .6) { // rolled over with paint that does not quite match
        float y0 = h < .12 ? 5. : 0., y1 = y0 + 1.7 + 1.6 * g; col = mix(col, mix(col, h < .12 ? vec3(.5, .47, .4) : wall * (g < .5 ? 1.45 : .68) + .02, h < .12 ? .35 + .3 * blot.x : .75), smoothstep(-.03, .03, min(min(l, W - l), min(low - y0, y1 - low)) + ragged * (h < .12 ? .6 : .06)) * fine);
      }
      float at = (n + .75 + .2 * g) * 13., side = x - at; // downpipe
      if (g > .35 && abs(side) < .3 && down > .4) { float p = band(side, wx, -.055, .055); col *= 1. - .35 * band(side, wx, sun.x > 0. ? -.16 : .055, sun.x > 0. ? -.055 : .16) * sunOn; col = mix(col, (g > .7 ? vec3(.09) : wall * .7) * (1.15 - 80. * side * side), p); board = max(board, p); }
      vec2 c = vec2(l - .8 - 2. * g, low - 2.7 - 3.2 * step(.5, fract(h * 29.))); // grille
      if (fract(h * 43.) < .6 && abs(c.x) < .6 && abs(c.y) < .9) { float p = band(c.x, wx, -.32, .32) * band(c.y, wy, -.25, .25); col *= 1. - .3 * band(c.x, wx, -.3, .3) * smoothstep(-.9, -.25, c.y) * step(c.y, -.25) * fine; col = mix(col, vec3(.16, .16, .155) * (.45 + 1.1 * pulse(c.y, wy, .07, .02, .07)), p); board = max(board, p); }
      col *= 1. - .3 * (1. - smoothstep(.25, .5 + .7 * blot.x, low)) * fine;
    }
#endif
    if (style == 5) { // boards where two materials meet and at the corners
      if (split < 1e3) { col *= 1. - .4 * band(v, wy, split - .1, split - .02) * sunOn; board = band(v, wy, split - .02, split + .2) * float(age != 3); }
      if (footTop > -1e3) col *= 1. - .35 * band(v, wy, footTop - .07, footTop);
      if (house && (age == 1 || age == 2 || age == 6) && mat != SURF_DASH && v > footTop) board = max(board, (band(x, wx, 0., .11) + band(x, wx, width - .11, width)) * step(3., width));
      col = mix(col, trim, board);
    }
  }
  // the edge of the roof: eaves with a gutter and their shadow on houses; a cornice on older brick and stone; elsewhere a coping
  if (down < 1.7 + wy) {
    if (style == 5 || type == 3 || gable) {
      col *= 1. - .42 * (1. - smoothstep(.2, house ? .85 : .6, down)) * step(.17, down);
      float edge = band(down, wy, -.6, gable ? .22 : .19); col = mix(col, trim * (1. - .25 * band(down, wy, .13, .19)), edge); board = max(board, edge);
    } else if (style == 4 && r2 < .72 && age < 4 && top > 5.) {
      vec3 c = r1 < .35 ? vec3(.12, .2, .16) : r1 < .5 ? wall * .8 : trim; // painted tin, brick, stone
      float bed = pulse(x, wx, .36, 0., .19); // dentils
      col *= 1. - .5 * (1. - smoothstep(.78, 1.55, down)) * step(.72, down) * mix(.5, 1., sunOn);
      vec3 e = c * (1.15 - .55 * band(down, wy, .2, .27) - .3 * band(down, wy, .27, .4) - .6 * band(down, wy, .4, .58) * (1. - bed) - .2 * band(down, wy, .58, .63));
      col = mix(col, e, band(down, wy, -.6, .76)); board = max(board, band(down, wy, -.6, .76));
    } else {
      col *= 1. - .3 * band(down, wy, .28, .42) * sunOn;
      col = mix(col, style == 1 ? frame * 1.6 : style > 5 ? wall * .7 : wall * 1.2 + .02, band(down, wy, -.6, .28));
    }
  }
  if (style == 4 && !gf && age < 4) { // a stone course over the shops, and one at the sills of some
    float y = v - (high + ground), c = band(y, wy, -.12, .16) + (r3 < .4 ? pulse(vu, wy, fh, a.y - .13, a.y) * upper : 0.);
    col *= 1. - .4 * band(y, wy, -.24, -.12) * mix(.5, 1., sunOn); col = mix(col, trim, min(c, 1.));
  }

  // ---- the windows ----
  if (glazed) {
    bool cased = casing > 0. && !gf, stone = style == 4 && !gf;
#ifndef FAR
    if ((cased || stone || (style == 3 && !gf && age < 6)) && upper > 0. && px < .26) { // boards round the opening, lintel, sill and its shadow
      float side = cased ? casing : r1 < .5 ? .1 : 0., head = cased ? casing * (age == 1 ? 1.5 : 1.) : r1 < .5 && stone ? .22 : 0., ledge = cased ? .055 : style == 3 ? .06 : .1, P = one ? 1e3 : fh;
      float all = pulse(X, wx, B, max(a.x - (cased ? side : 0.), 0.), min(b.x + (cased ? side : 0.), B)) * inside * upper, wide = pulse(X, wx, B, max(a.x - side - .04, 0.), min(b.x + side + .04, B)) * inside * upper, ease = 1. - smoothstep(.13, .26, px); all *= ease; wide *= ease;
      float up = cased ? all * pulse(vu, wy, P, a.y, b.y) : 0., over = head > 0. ? wide * pulse(vu, wy, P, b.y, min(b.y + head, H)) : 0., sill = wide * pulse(vu, wy, P, max(a.y - ledge, 0.), a.y);
      col *= 1. - .45 * wide * pulse(vu, wy, P, max(a.y - ledge - .09, 0.), max(a.y - ledge, 0.)) * mix(.4, 1., sunOn);
      col = mix(col, trim, min(up + over, 1.)); col = mix(col, trim * 1.12, sill); board = max(board, min(up + over + sill, 1.));
      if (age == 1 && cased) col *= 1. - .3 * all * pulse(vu, wy, P, b.y + .035, b.y + .055); // the crown moulding
    }
    if (px < .06 && style > 2 && width > 5. && !gf) { // pipes, vents and meters
      float at = r1 < .5 ? .22 : width - .22;
      if (style > 3 && v > pave + .1 && down > .19 && abs(x - at) < .2) {
        col *= 1. - .4 * band(x, wx, at + (sun.x > 0. ? -.12 : .04), at + (sun.x > 0. ? -.04 : .12)) * sunOn;
        vec3 metal = style == 5 ? (r3 < .5 ? base : trim) : r3 < .5 ? vec3(.07) : wall * .75; float bend = (x - at) / .04;
        float pipe = band(x, wx, at - .04, at + .04); col = mix(col, metal * (1.1 - .5 * bend * bend), pipe); board = max(board, pipe); col = mix(col, metal * .7, pulse(v, wy, 2.1, 0., .05) * band(x, wx, at - .06, at + .06));
      }
      float h = hash(vec3(colId, rowId, seed + 77.)); // a kitchen or bathroom vent beside some windows; gas and power meters near the ground
      if (h < (style == 5 ? .16 : .1) && upper > 0. && a.x > .4 && !one) {
        vec2 c = cell - vec2(max(a.x * .5, .16), b.y + .1); col *= 1. - .3 * band(c.x, wx, -.07, .09) * band(c.y, wy, -.4, -.09);
        col = mix(col, vec3(.45) * (1. - .5 * pulse(c.y, wy, .045, 0., .015)), band(c.x, wx, -.09, .09) * band(c.y, wy, -.09, .09));
      } else if (h > .93 && rowId < .5 && v - pave < 1.5) {
        vec2 g = vec2(cell.x - max(a.x * .5, .25), v - pave - .55);
        col = mix(col, vec3(.3, .31, .31) * (1. - .3 * band(g.y, wy, .2, .24)), band(g.x, wx, -.13, .13) * band(g.y, wy, 0., .42)); col = mix(col, vec3(.25), band(g.x, wx, -.015, .015) * band(g.y, wy, -.6, 0.));
      }
    }
#endif
    // the wall around the glass: sides, sill and head of the opening
    vec3 rv = (style == 1 || style == 2) ? frame : (style == 5 || gf ? trim : wall * .9);
    float jambL = mix(.55, 1.1, step(0., -sign(o.x) * sun.x) * sunOn);
    float flatL = o.y > 0. ? .38 : 1.12;

    if (style == 1) col = mix(frame, col, mix(1., cx, upper)); // mullions run past the spandrels
    if (gf) { // a slim dark lintel over the shops (their signs are layers/shops.ts) and a plinth below: tile, painted panels or granite
      col = mix(col, wall * .35, band(v, wy, shopTop + .02, shopTop + .14) * pulse(x, wx, B, .03 * B, .97 * B) * inside * step(v, top - .3));
      vec3 low = r3 < .3 ? vec3(.12, .11, .1) : r3 < .55 ? frame * 1.3 : r3 < .75 ? wall * .5 : vec3(.2, .19, .175);
      float panel = r3 < .55 && r3 >= .3 ? 1. - .35 * (pulse(cell.x, wx, .62, 0., .03) + band(v, wy, w.z - .06, w.z - .03)) : 1. - .12 * pulse(cell.x, wx, .6, 0., .012);
      col = mix(col, low * panel * (.7 + .3 * smoothstep(0., .25, v - pave)), band(v, wy, -9., w.z) * inside * band(cell.x, wx, .05 * B, .95 * B));
    }
    bump *= 1. - board;
    if (area + jamb + flatR > 0.) { // pixels of plain wall skip the rest of the window
    vec2 g = clamp(cell + o, a, b); // where on the glass
    // frame on the glass plane: border, uprights, transom
    float iw = (b.x - a.x) / panes, fyo = (g.y - a.y) / (b.y - a.y);
    // far off: the exact share of frame, so nothing flickers
    float fm = 1. - clamp(1. - (panes + 1.) * fr / (b.x - a.x), 0., 1.) * clamp(1. - (transom > 0. ? 3.2 : 2.) * fr / (b.y - a.y), 0., 1.), edge = 1.;
#ifndef FAR
    if (det > 0.) {
      float fx = pulse(g.x - a.x, wx, iw, fr * .5, iw - fr * .5) * band(g.x, wx, a.x + fr, b.x - fr) / max(band(g.x, wx, a.x, b.x), .02);
      float fy = band(g.y, wy, a.y + fr, b.y - fr) / max(band(g.y, wy, a.y, b.y), .02);
      if (transom > 0.) { float ty = mix(a.y, b.y, transom); fy *= 1. - band(g.y, wy, ty - fr * .6, ty + fr * .6); }
      if (bars > 0. && fyo > (transom > 0. ? transom : .68)) fx *= 1. - pulse(g.x - a.x, wx, iw / 3., 0., .022); // small panes above
      fm = mix(fm, clamp(1. - fx * fy, 0., 1.), det);
      // the frame stands proud of the glass and shades it, most along the top; the lower sash sits farther back
      if (px < .05) { vec2 rim = min(g - a, b - g) - fr; edge = 1. - .45 * exp(-max(b.y - fr - g.y, 0.) * 22.) - .2 * exp(-max(min(rim.x, rim.y), 0.) * 40.); if (transom == .5 && fyo < .5) edge -= .3 * exp(-(.5 - fyo) * (b.y - a.y) * 25.); }
    }
#endif
    if (style == 1) fm *= .6;

    // blinds and curtains behind the glass
    float winId = colId + 40. * step(.5, panes - 1.5) * floor(clamp((g.x - a.x) / iw, 0., panes - 1.)) * step(float(style), 1.5);
    float h = .5, h2 = .5, blind = 0., curtain = 0.; bool res = office < .5, ajar = false;
    if (k > 0.) {
      h = hash(vec3(winId, rowId, seed)); h2 = hash(vec3(rowId, colId + 17., seed));
      float drop = h2 < .4 ? .15 + .7 * h : 0.; blind = band(fyo, wy / (b.y - a.y), 1. - drop, 2.);
      float ax = (g.x - a.x) / (b.x - a.x); curtain = (h2 > .65 && res && !gf) ? 1. - band(ax, wx / (b.x - a.x), .08 + .3 * h, .92 - .3 * fract(h * 7.)) : 0.;
      ajar = transom == .5 && !gf && age < 4 && fract(h * 91.) < .09 && fyo < .22; // the lower sash pushed up a little
    }
    // blinds and dark rooms: the far mean, plus each pane's own difference from the close mean. By day that difference
    // is held to about a quarter of the pane's brightness, or towers turn into a mosaic; only large windows get it all
    float cover = max(blind, curtain), meanCover = gf ? 0. : (res ? .36 : .2), cs = style <= 2 ? .25 : .55;
    if (gf || ajar) cover = 0.;
    vec3 cloth = mix(vec3(.5, .48, .43), mix(vec3(.55, .5, .36), vec3(.2, .24, .3), step(.6, fract(h * 13.))), curtain * k);
    if (px < .05) cloth *= 1. - .22 * pulse(g.x, wx, .14, 0., .06) * curtain - (fract(h2 * 23.) < .6 ? .35 * pulse(g.y, wy, .05, 0., .016) : 0.) * (1. - curtain) * blind; // folds and slats
    vec3 meanCloth = (res && !gf ? vec3(.46, .445, .39) : vec3(.5, .48, .43)) * cs;
    vec3 mean = mix(glass, meanCloth, meanCover);
    float lim = min(1., .25 * dot(mean, vec3(1.)) / max(abs(dot(meanCloth - glass, vec3(1.))), 1e-3));
    float vary = mix(lim, 1., smoothstep(16., 40., winPx));
    vec3 pane = mix(glass * (.8 + .4 * h), cloth * cs, cover);
    vec3 face = mix(glass, meanCloth, gf ? 0. : mix(res ? .17 : .09, meanCover, k)) + (pane - mean) * vary * k;
    cover = mix(res ? .17 : .09, cover, k); if (gf) cover = 0.;
    face = mix(face, frame, fm) * edge;
    float sh = 1. - .5 * (1. - lit) * sunOn;

    col = mix(col, rv * jambL, clamp(jamb, 0., 1.));
    col = mix(col, rv * flatL, clamp(flatR / max(1. - jamb, 1e-3), 0., 1.));
    col = mix(col, face * sh, clamp(area / max(1. - jamb - flatR, 1e-3), 0., 1.));

    // behind and on the glass
    float pa = area * (1. - fm);
    if (pa > .02) {
      // real panes are never quite flat or parallel
      vec2 tilt = (vec2(h, h2) - .5) * vec2(.035, .025) + (k > 0. ? vec2(g.x / B - .5, fyo - .5) * (hash(vec3(rowId, winId, 5.)) - .5) * .05 : vec2(0.));
      vec3 lean = (T * tilt.x + vec3(0., 1., 0.) * tilt.y) * k * mix(.3, 1., max(smoothstep(16., 40., winPx), uDayNight));
      bump = mix(bump, lean, clamp(area, 0., 1.));
      vec3 R = reflect(V, normalize(N + lean));
      float c = clamp(dot(-V, N), 0., 1.), F = ajar ? 0. : refl + (.9 - refl) * pow(1. - c, 5.);
      vec3 hue = style <= 2 && !gf ? mix(vec3(1.), base / max(max(base.r, max(base.g, base.b)), .02), .45) : vec3(1.);
      vec3 sky = mirror(R, .04);
      // most of what a low reflection meets downtown is the building across the street; from the street itself the cube holds the real one
      float street = smoothstep(-.4, -.1, R.y);
      if (street > 0. && R.y < .62 && uDayCityAt.w > 100.) {
        float roofline = .31; if (k > 0.) { float az = atan(R.z, R.x) * 9.; roofline = mix(.31, .06 + .5 * noise(vec2(floor(az) + smoothstep(.42, .58, fract(az)), seed * .13)), k); } // flat tops and steps; far off their mean
        sky = mix(sky, sky * vec3(.3, .32, .35), (1. - smoothstep(roofline - .04, roofline + .04, R.y)) * street * .8);
      }
#ifndef FAR
      vec3 through = vec3(.45);
      float rooms = style == 1 && !gf ? 3. : 1.;
      float rm = floor((colId + .5) / rooms);
      // the room shows only where no blind hides it, in windows big enough to see into
      // by day the room is under a tenth of what the glass shows, so only large windows pay for it; at night it is the window
      float roomDet = uDayNight < .01 ? smoothstep(16., 28., winPx) : smoothstep(9., 16., winPx);
      if (roomDet > 0. && cover < .98) {
        float floorY = gf ? foot + .1 : max(0., a.y - (style <= 2 ? .25 : .85));
        vec3 size = vec3(B * rooms, max((gf ? gtop : one ? 3.2 : H) - floorY - .25, 2.), gf ? 5. + 3. * r1 : 4. + 3. * hash(vec3(rm, rowId, seed + 1.)));
        vec3 q = vec3(g.x + (colId - rm * rooms) * B, g.y - floorY, 0.);
        through = mix(through, room(q, d, size, vec3(rm, rowId, seed), px, gf ? 1. : 0.), roomDet);
      }
      through = mix(through, cloth * .9, cover);
#else
      vec3 through = mix(vec3(.45), cloth * .9, cover); float rooms = style == 1 && !gf ? 3. : 1., rm = floor((colId + .5) / rooms);
#endif
      float see = style == 1 && !gf ? .5 : (style == 2 && !gf ? .7 : 1.);
      vec3 inner = through * see * .06 * (1. - .92 * uDayNight);
      if (gf && uDayNight < .99) inner += through * vec3(.56, .5, .41) * (.75 + .25 * hash(vec3(colId, -1., seed + 3.))) * (1. - uDayNight); // every shop and lobby has its lamps on by day, as the real rooms of layers/interiors.ts
      if (uDayNight > .01) {
        float on = litAt(vec2(gf ? colId : (colId + .5) / rooms, rowId), vec2(wx / (B * rooms), wy / H), seed, share, office);
        float warm = hash(vec3(rm, rowId, seed + 47.)), bright = .5 + .7 * hash(vec3(rowId, rm, seed + 53.));
        float kl = 1. - smoothstep(.2, .5, max(wx / (B * rooms), wy / H));
        vec3 lampC = mix(vec3(1., .58, .26), vec3(.92, .93, .9), mix(office > .5 ? .7 : .25, office > .5 ? step(.25, warm) : warm * warm * warm, kl));
        if (gf) lampC = mix(lampC, vec3(1., .82, .6), .7);
        inner += lampC * on * mix(.85, bright, kl) * through * (gf ? 1.9 : 1.6) * mix(1., .8, fm);
      }
      glow = pa * edge * (sky * F * hue * (.75 + .25 * sh) + (1. - F) * inner);
    }
    glassCov = clamp(area * (1. - fm), 0., 1.);
    bump *= 1. - clamp(jamb + flatR, 0., 1.);
    }

    col *= 1. + (hash(vec3(rowId, seed, 53.)) - .5) * .06 * upper * (1. - smoothstep(.15, .35, wy / H)); // floor to floor
    // beyond the reach of the real balconies (layers/balconies.ts, gone by 900 m) towers keep a soft shadow under each floor
    if (style == 2 && !gf && top > 35.) {
      float line = 1. - .3 * smoothstep(720., 900., distance(cameraPosition, vDay)) * pulse(vu, wy, fh, fh - .7, fh) * upper;
      col *= line; glow *= line;
    }
  }
  diffuseColor.rgb = col;
  rough = mix(rough, .14, glassCov);
}
`

/** far: for tiles beyond a kilometre, without anything that is under a pixel there (pictures, dirt, trims, rooms behind the glass) */
export function facadeMaterial(far = false) {
  const mat = new MeshStandardMaterial({ vertexColors: true })
  mat.defines = { ...mat.defines, USE_UV: '', ...(far && { FAR: '' }) }
  mat.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 _facade, _face;\n#ifdef FAR\nvec4 vEave;\n#else\nattribute vec4 _eave; flat varying vec4 vEave;\n#endif\nattribute vec2 _ground;\nflat varying vec4 vFace, vKind;\nflat varying vec2 vAlong, vPave;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
vFace = _face * .01;
#ifndef FAR
vEave = _eave.x + _eave.y > 0. ? _eave / 255. * vFace.zzyz : vec4(vFace.zzz, 0.); /* no attribute (older tiles): flat along the top */
#endif
 vPave = _ground * .01; vKind = vec4(_facade.xz, _facade.w * .025, _facade.y);
{ vec3 n = mat3(modelMatrix) * normal; vAlong = vec2(n.z, -n.x) / max(length(n.xz), 1e-4); }`)
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\n' + PARS)
      .replace('#include <color_fragment>', MAIN)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rough;')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal + mat3(viewMatrix) * bump);')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += glow;')
  }
  return mat
}
