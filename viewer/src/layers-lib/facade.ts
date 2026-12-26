// Windows and wall materials in the shader. Every pattern is box-filtered over the pixel footprint and fades to
// its mean colour before its period gets under ~2 px, so nothing shimmers far away.
// Direct3D's compiler decides how this is written (docs/notes/windows.md): what is the same for a whole wall is worked out at its corners (LOOK) and handed over flat;
// what is drawn in several places is drawn by one call, after branches that only choose its numbers; bays and floors are measured once (waves) for all the pieces cut out of them.
import { ROOF, ROOF_LOOK } from './roof'
import { wallUniforms } from './walls'
import { SHAPE, type BoxUniforms } from './boxes'
import { SURFACES } from '../core/surfaces'
import { MeshStandardMaterial, Vector3 } from 'three'

/** What both halves of the program share. */
const BOTH = /* glsl */`
varying highp vec2 vAt;    // metres on the wall: along it, up; on a roof along the axes of its pattern
// Few numbers, or many small triangles cost the graphics card more than their pixels; what follows from the kind of wall and its seed is read from the table (WALL).
flat varying vec4 vFace; // start along u, width (0 = too small for windows), top, pavement on the building's highest side (metres above its base)
flat varying vec4 vA;    // the direction along the wall (world x, z); 0 = the other one is up, 1 = level (axes()); the pavement at its left end
flat varying vec4 vKind; // style (a roof: -1 - its kind), seed, row of the table, IS_ flags + 65536 age (a roof: how mossy)
flat varying vec4 vBase; // the building's own colour (the wall's, or the glass tint for styles 1 and 2); how much the pavement rises to the right end
flat varying vec4 vEave; // height of the wall's top at its left end and its right end, where along it the highest point is; height above which its stuff changes
flat varying vec4 vRow;  // first floor line, floors, height of a floor, height below which it is a foot
uniform highp sampler2D uWalls; // walls.ts
#define WALL(i) texelFetch(uWalls, ivec2(vKind.y, int(vKind.z) + i), 0)
#define OWN(c) (c.rgb + vBase.rgb * c.a) /* partly the building's own colour */
#define IS_SHOPS 1     /* its ground floor can be shops or a lobby */
#define IS_HIGH 2      /* its ground floor is higher than the others */
#define IS_GLAZED 4
#define IS_GABLE 8
#define IS_ATTIC 16    /* one small window under the ridge */
#define IS_EAVES 64    /* eaves with a gutter along its top; else IS_CORNICE, or a coping */
#define IS_CORNICE 128
#define IS_CORNERS 256 /* painted boards at the corners */
`
const NAMES = Object.keys(SURFACES).map((k, i) => `#define SURF_${k.toUpperCase()} ${i}`).join('\n')

const PARS = /* glsl */`
${BOTH}
uniform sampler2D uDice, uGroups; uniform mediump sampler2DArray uRooms, uMarks; // walls.ts
/** four random numbers for a place in a grid, z = what they are for (a whole number) */
vec4 dice(float x, float y, float z) { return texelFetch(uDice, ivec2(floor(vec2(x, y)) + z * vec2(37., 71.)) & 255, 0); }
// fraction of the pixel [x-w/2, x+w/2] inside [a, b]
float band(float x, float w, float a, float b) { return clamp((min(x + .5 * w, b) - max(x - .5 * w, a)) / w, 0., 1.); }
vec2 band(vec2 x, vec2 w, vec2 a, vec2 b) { return clamp((min(x + .5 * w, b) - max(x - .5 * w, a)) / w, 0., 1.); }
vec4 bands(vec4 x, vec4 w, vec4 a, vec4 b) { return clamp((min(x + .5 * w, b) - max(x - .5 * w, a)) / w, 0., 1.); }
// same for [a, b] repeating every P, going to the mean (b-a)/P before P reaches 2 px
float pulse(float x, float w, float P, float a, float b) { vec2 e = x + vec2(.5, -.5) * w, k = floor(e / P), c = clamp(e - k * P - a, 0., b - a); return mix(((k.x - k.y) * (b - a) + c.x - c.y) / w, (b - a) / P, smoothstep(.18, .42, w / P)); }
vec4 pulses(vec4 x, vec4 w, vec4 P, vec4 a, vec4 b) { vec4 e = x + .5 * w, g = x - .5 * w, k = floor(e / P), j = floor(g / P), l = b - a; return mix(((k - j) * l + clamp(e - k * P - a, vec4(0.), l) - clamp(g - j * P - a, vec4(0.), l)) / w, l / P, smoothstep(.18, .42, w / P)); }
// the same for the grid of bays and floors: where the two edges of this pixel lie in it, once, and then any piece [a, b] of a bay (x) and a floor (y)
vec2 fw, wSize, wStep, wMean; vec4 wAt;
void waves(vec2 p, vec2 size) { vec4 e = p.xyxy + vec4(.5, .5, -.5, -.5) * fw.xyxy, k = floor(e / size.xyxy); wAt = e - k * size.xyxy; wStep = k.xy - k.zw; wMean = smoothstep(.18, .42, fw / size); wSize = size; }
vec2 piece(vec2 a, vec2 b) { vec2 l = b - a; return mix((wStep * l + clamp(wAt.xy - a, vec2(0.), l) - clamp(wAt.zw - a, vec2(0.), l)) / fw, l / wSize, wMean); }
/** paint c over a share of what is there */
void lay(inout vec4 o, vec3 c, float a) { o = vec4(mix(o.rgb, c, a), o.w * (1. - a)); }
/** top of the wall at x metres along it: straight from each end to the highest point */
vec2 roofAt(vec2 x) { return mix(mix(vEave.xx, vFace.zz, clamp(x / max(vEave.z, .01), 0., 1.)), mix(vFace.zz, vEave.yy, clamp((x - vEave.z) / max(vFace.y - vEave.z, .01), 0., 1.)), step(vEave.z, x)); }
float noise(vec2 p) { vec2 i = floor(p), t = p - i; return textureLod(uDice, (i + t * t * (3. - 2. * t) + .5) / 256., 0.).x; }

// lamp-lit or dim room behind the glass: from point p (x across, y up, z = 0 at the glass) follow d to the box of this size; h = its random numbers.
// Returns the colour of what is hit, about 0.5 on average. aa = pixel size in metres. The furniture is flat pictures (walls.ts).
vec3 room(vec3 p, vec3 d, vec3 size, vec4 h, float aa, bool shop) {
  p.xy = clamp(p.xy, vec2(.001), size.xy - .001);
  vec3 dd = mix(d, vec3(1e-4), step(abs(d), vec3(1e-4)));
  vec3 t = (step(0., dd) * size - p) / dd;
  float s = min(t.x, min(t.y, t.z)), lod = log2(aa * 100.);
  vec3 q = p + d * s; bool back = s == t.z, side = s == t.x && !back, level = !back && !side;
  vec3 paint = mix(vec3(.72, .66, .55), mix(vec3(.45, .55, .6), vec3(.7, .42, .3), step(.5, h.y)), step(.65, h.x) * .7) * (.7 + .45 * h.z);
  if (shop) paint = back ? mix(mix(vec3(.86, .82, .74), vec3(.24, .36, .42), step(.45, h.x)), vec3(.62, .3, .16), step(.8, h.x)) * (.75 + .4 * h.z) : vec3(.92, .89, .82);
  vec3 c = paint * (side ? .72 : 1.);
  if (level) { vec2 l = band(fract(q.xz / vec2(1.7, 2.1)), aa / vec2(1.7, 2.1), vec2(.35, .4), vec2(.65, .6)); c = d.y < 0. ? mix(vec3(.3, .2, .12), vec3(.25, .26, .28), step(.5, h.y)) : vec3(.8, .8, .78) * (1. + .6 * l.x * l.y); }
  // of a shop: under .5 shelves, under .75 tables and chairs, else a desk and plants
  float trade = shop ? h.w : .4, zm = size.z * (.18 + .2 * h.y), depth = q.z / size.z; vec2 m = p.xy + d.xy * (zm - p.z) / dd.z; bool shelves = shop && trade < .5, between = zm < q.z;
  if (back) { vec4 f = textureLod(uRooms, vec3(shelves ? q.x / 5.12 + h.z : q.x / size.x, q.y / 2.56, (shelves ? 0. : 8.) + floor(h.x * (shelves ? 7.99 : 3.99))), lod); c = mix(c, f.rgb * f.rgb / max(f.a * f.a, .01), f.a); }
  if (between) { // tables, counters and sofas part way in slide past the back wall
    bool desk = trade > .75; vec4 f = textureLod(uRooms, vec3(desk ? m.x / size.x : m.x / 5.12 + h.z, max(m.y, 0.) / 2.56, (desk ? 14. : trade >= .5 ? 12. : 16.) + floor(h.y * (trade < .5 ? 3.99 : 1.99))), lod); f.a *= step(0., m.y);
    c = mix(c, f.rgb * f.rgb / max(f.a * f.a, .01), f.a); depth = mix(depth, zm / size.z, f.a);
  }
  vec3 e = min(q, size - q); float corner = min(side ? 9. : e.x, min(level ? 9. : e.y, back ? 9. : size.z - q.z));
  return c * mix(1.15, .55, depth) * mix(.55, 1.15, q.y / size.y) * (.66 + .34 * smoothstep(0., 1., corner)); // the light falls off to the back, to the floor and into the corners
}
// share of rooms lit around here; h = random numbers of this room, px = pixel size in rooms and floors. Groups of rooms keep towers uneven from far away without sparkle.
float litAt(vec2 cell, vec4 h, vec2 px, float seed, float share, bool office) {
  float L = max(0., log2(max(px.x, px.y) * 3.)), on = 3. * share * smoothstep(.06, .93, uDayNight) * textureLod(uGroups, (cell + floor(seed * vec2(37., 71.))) / 256., L).x;
  if (L < 1.) { // is this room's light on at night? In offices whole floors and strips
    float thr = .06 + .85 * h.w, k = h.x;
    if (office) k = dice(cell.y, 0., seed).y < .1 ? k * .2 : dice(floor(cell.x / 4.), cell.y, seed + 13.).z < .12 ? k * .25 : .1 + .9 * k;
    on = mix(step(k, share) * smoothstep(thr, thr + .05, uDayNight), on, L);
  }
  return on;
}
`

/** Once a corner: what kind of wall this is. In: base = its real colour, or the glass tint for styles 1 and 2 (linear), look = the byte about it, kind = is-wall, seed, floor height (0 = unknown), style. */
const LOOK = /* glsl */`
${BOTH}
${NAMES}
${ROOF_LOOK}
float eaveAt(float x) { return x < vEave.z ? mix(vEave.x, vFace.z, clamp(x / max(vEave.z, .01), 0., 1.)) : mix(vFace.z, vEave.y, clamp((x - vEave.z) / max(vFace.y - vEave.z, .01), 0., 1.)); }
void wallLook(int look, vec4 kind) {
  int style = int(kind.w + .5); float seed = kind.y, width = vFace.y, top = vFace.z, high = vFace.w;
#define TABLE(row, i) texelFetch(uWalls, ivec2(int(seed + .5), (row) * 18 + i), 0)
  // what it is and how old (pipeline/style/assign.py, look): type 1 house, 2 flats, 3 church; age 1 before 1930, 2 to 1949, 3 to 1964, 4 to 1985, 5 to 2004, 6 later
  // + 100: the wall is a shopfront, + 200: the back of a building with shops (pipeline/buildings/fronts.py)
  vec4 r = TABLE(0, 0); int front = look > 250 ? 0 : look / 100; look -= front * 100; int type = look / 10, age = look % 10;
  if (look > 99) { type = style == 5 ? (top < 11. ? 1 : 2) : style == 2 ? 2 : 0; age = style == 5 ? 1 + int(r.z * 5.99) : style == 4 ? 1 : style == 3 ? 3 + int(r.y * 2.) : 5; }
  bool house = style == 5 && type == 1; float eave = min(vEave.x, vEave.y); bool gable = top - eave > .9; // eave = where a gable starts
  // pipeline/interiors/pack.py windows() repeats the sums of walls.ts for ground floors and houses: change both together
  float two = high + (front > 0 ? 4.2 : .3 + clamp(kind.z > 0. ? kind.z : 2.9, 2.2, 8.)); // the second floor
  bool special = house && age == 4 && width > 6. && width < 11.5 && top > two + 1.5;
  int row = style < 3 ? max(style, 1) - 1 : style == 3 ? 2 + clamp(age - 3, 0, 2) : style == 4 ? 5 + (vBase.r > vBase.b * 1.45 ? 1 : 0) + (age > 3 ? 2 : 0) + (type == 3 ? 4 : 0) : style == 5 ? (special ? 25 : 12 + clamp(age, 1, 6) + (type == 2 ? 6 : 0)) : style == 6 ? (age < 4 ? 26 : 27) : top < 5.5 ? 28 : 29;
  vec4 win = TABLE(row, 1), stuff = TABLE(row, 5), turn = TABLE(row, 7); float fh = TABLE(row, 2).y, ground = TABLE(row, 3).w, y1 = win.w;
  float split = turn.z == 2. && top > two + 2. || turn.z == 3. || turn.z == 5. ? two - .1 : turn.z == 4. ? high + 1.15 : (turn.z == 1. || turn.z == 2.) && gable ? eave - .1 : 1e4, footTop = turn.w == 1. ? high + (house ? .08 : -.05) : turn.w > 1. ? 1e5 : -1e4;
  if (front > 0 && (style == 5 || style == 6)) ground = 4.2;
  if (kind.z > 0.) { float f = clamp(kind.z, 2.2, 8.); y1 *= f / fh; fh = f; }

  // floors are level and counted from the pavement on the high side; where the street falls away the shops step down with it, and once a whole
  // storey fits between them and the first floor line, it gets its windows too
  bool glazed = style != 7 && width > 0., shops = glazed && ground > 0. && front != 2, homely = ground == 0.;
  float line = high + ground + (homely && style == 5 ? .3 : 0.), full = floor((top - (style <= 2 ? .2 : .5) - line - min(y1, fh)) / fh) + 1., nf = glazed ? max(0., gable ? max(min(full, 1.), floor((mix(eave, top, .45) - .3 - line - min(y1, fh)) / fh) + 1.) : full) : 0.;
  bool small = glazed && gable && style == 5 && vEave.z > .8 && vEave.z < width - .8 && min(eaveAt(vEave.z - .6), eaveAt(vEave.z + .6)) > line + nf * fh + 1.65; // where a gable leaves no room for a row of windows, one small window under the ridge
  bool eaves = style == 5 || type == 3 || gable, cornice = style == 4 && r.y < .72 && age < 4 && top > 5., corners = house && width >= 3. && (age == 1 || age == 2 || age == 6) && int(stuff.x) != SURF_DASH;
  vKind = vec4(style, seed, row * 18, (shops ? IS_SHOPS : 0) + (homely ? 0 : IS_HIGH) + (glazed ? IS_GLAZED : 0) + (gable ? IS_GABLE : 0) + (small ? IS_ATTIC : 0) + (eaves ? IS_EAVES : cornice ? IS_CORNICE : 0) + (corners ? IS_CORNERS : 0) + 65536 * age);
  vEave.w = split; vRow = vec4(line, nf, fh, footTop);
}
/** at: metres along and up a wall, east and north on a roof; the rest as the attributes; kind: is-wall, seed, floor height, style */
void look(vec2 at, vec4 color, vec4 kind, vec4 face, vec2 pave, vec4 eaves, vec3 n, vec3 place) {
  vAt = at; vFace = face; vA = vec4(n.z, -n.x, 0., 0.) / max(length(n.xz), 1e-4); vA.w = pave.x; vEave = eaves; vBase = vec4(pow(color.rgb, vec3(2.2)), pave.y - pave.x); int b = int(color.a * 255. + .5); // sRGB bytes
  if (kind.x < .5) roofLook(b, kind.y, normalize(n), place); else wallLook(b, kind);
}
`

const MAIN = /* glsl */`
vec4 dies = WALL(0); float glassCov = 0., seed = vKind.y, r1 = dies.x, r2 = dies.y, r3 = dies.z, r4 = dies.w;
vec3 glow = vec3(0.); // light the wall itself gives off
vec2 ux = dFdx(vAt), uy = dFdy(vAt); fw = max((abs(ux) + abs(uy)) * 1.2, vec2(.004));
int style = int(vKind.x), is = int(vKind.w), age = is >> 16; bool roof = vKind.x < 0., houses = style == 5, tower = style <= 2;
float wx = fw.x, wy = fw.y, px = max(wx, wy), x = vAt.x - vFace.x, v = vAt.y, width = vFace.y, top = vFace.z, wide = max(width, .5), low = v - vA.w - vBase.w * clamp(x / wide, 0., 1.), down = roofAt(vec2(x)).x - v; // metres above the pavement, below the wall's top
vec2 downs = vec2(dFdx(down), dFdy(down)); vec3 T = vec3(vA.x, 0., vA.y), N = vec3(-T.z, 0., T.x); // along the wall, out of it

// ---- what lies over the wall, before the wall itself: windows, trims, pipes, in this order few values have to be kept at a time ----
vec4 over = vec4(0., 0., 0., 1.); // their colours times their share of the pixel; w = the share left to the wall
vec3 lean = vec3(0.); float keep = 1., board = 0., drip = 0., sunOn = 0., floorTone = 1.; vec3 trimC = vec3(0.); bool onEnd = false, blank = false, relief = false; // lean = panes out of true, keep = how much of the wall's relief shows, board = painted trim without relief, relief = the wall shows its through paint
if (!roof) {
  // d = view ray in (along, up, inward), sun = sun in (along, up, out)
  vec3 V = normalize(vDay - cameraPosition), d = vec3(dot(V, T), V.y, max(-dot(V, N), .12)), sun = vec3(dot(uDaySun, T), uDaySun.y, dot(uDaySun, N));
  sunOn = smoothstep(.03, .15, sun.z) * (1. - .8 * uDayNight);
  vec4 w = WALL(1), e2 = WALL(2), e3 = WALL(3); float line = vRow.x, nf = vRow.y, H = vRow.z, D = e2.z, panes = e2.w, transom = e3.x, fr = e3.y, refl = e3.z; w.zw *= H / e2.y; int kinds = int(WALL(5).w), colours = 11; // which of the table's colours are the frame's
  float share = WALL(4).z, bay = width / max(1., floor(width / e2.x + .5)), wideBay = width / max(1., floor(width / (3.6 + 1.6 * r3) + .5)), fall = abs(vBase.w) / wide; bool homely = (is & IS_HIGH) == 0; if (homely) wideBay = bay;
  bool gf = false, one = false, bars = (kinds & 1) != 0, office = kinds > 1; // one = a single row of its own: shopfronts, an attic window
  float foot = vA.w + vBase.w * clamp((floor(x / wideBay) + .5) * wideBay / wide, 0., 1.), below = floor((line - foot + (homely ? w.z - .25 - fall * bay * .4 : -4.)) / H + .001), step_ = fall * wideBay * .5; if (!homely) below = max(below, 0.); // where low ground opens another floor; how much the street falls along a shop's bay
  float gtop = line - below * H, shopTop = min(tower ? 99. : foot + 3.5, min(gtop - .9, top - .7)), floors0 = nf * H, all = width; // glass towers: a lobby as high as the storey
  vec2 at = vec2(x, v - line), size = max(vec2(bay, H), .1); // place, size of a bay and a floor
  if ((is & IS_SHOPS) != 0 && v < gtop - .3 && shopTop > foot + step_ + 1.5) { // shopfronts and lobby
    gf = one = true; at.y = v; size = vec2(wideBay, 1e3); H = gtop; w = vec4(.06, .94, foot + step_ + .35, shopTop); D = .2 + .4 * r2; panes = size.x > 4. ? 3. : 2.; transom = .78; fr = .04; bars = office = false; share = .8; refl = .08; colours = 14;
  } else if ((is & IS_ATTIC) != 0 && at.y > floors0) { one = true; at = vec2(x - vEave.z + .8, at.y - floors0 + .7); size = vec2(1.6, 1e3); all = 1.6; H = 9.; w = vec4(.2, .8, 1., 2.05); panes = 1.; transom = 0.; bars = false; }
  vec2 id = floor(at / size), cell = at - id * size; if (one) id.y = gf ? -1. : 50.; else if (nf > 1.5 && id.y > nf - 1.5) { w.zw = WALL(7).xy; w.w *= H / e2.y; if (style == 4) transom = 0.; } // top floor
  vec2 a = vec2(w.x * size.x, w.z), b = vec2(w.y * size.x, min(w.w, H)); // the window's corners in its bay
  float k = 1. - smoothstep(.15, .35, max(wx / size.x, wy / H)), inside = band(at.x, wx, 0., all), upper = one ? 1. : nf + below < .5 || (is & IS_GLAZED) == 0 ? 0. : band(at.y, wy, -below * H, floors0);
  blank = !houses && width > 5. && nf + below < .5 && !gf;
  if (!one && (is & IS_GABLE) != 0 && id.y > (homely ? .5 : -.5)) { vec2 e = roofAt(id.x * size.x + vec2(a.x - .1, b.x + .1)); upper *= step(line + id.y * H + b.y + .25, min(e.x, e.y)); } // no window cut by the slope of the roof
  vec4 c8 = WALL(8), c12 = WALL(12), trims = WALL(6); vec3 wallC = OWN(c8), trim = OWN(c12); if (style == 5 && age < 4 && dot(vBase.rgb, vec3(.3, .6, .1)) <= .3) trim = vec3(.62, .6, .54); // dark houses have pale trim
  waves(at, size); vec2 c0 = piece(a, b); c0.x *= inside;

  // pipes, vents and meters; on a blank wall a downpipe and grilles
  if (px < (blank ? .16 : .06) && !tower && width > 5. && !gf) {
    float n = floor(x / 13.), r = .04, beside = 9., slat = .045, tone = .45; vec4 h = blank ? dice(n, floor(width), seed + 9.) : dice(id.x, id.y, seed + 77.); vec2 c = vec2(9.), half_ = vec2(.09); vec3 metal;
    if (blank) { r = .055; metal = h.y > .7 ? vec3(.09) : wallC * .7; if (h.y > .35 && down > .4) beside = x - (n + .75 + .2 * h.y) * 13.; if (h.w < .6) { c = vec2(x - n * 13. - 1.8 - 5. * h.y, low - 2.7 - 3.2 * step(.5, h.z)); half_ = vec2(.32, .25); slat = .07; tone = .235; } }
    else {
      metal = houses ? (r3 < .5 ? wallC : trim) : r3 < .5 ? vec3(.07) : wallC * .75; if (style > 3 && low > .1 && down > .19) beside = x - (r1 < .5 ? .22 : width - .22);
      if (h.x < (houses ? .16 : .1) && upper > 0. && a.x > .4 && !one) c = cell - vec2(max(a.x * .5, .16), b.y + .1); // a kitchen or bathroom vent beside some windows; gas and power meters near the ground
      else if (h.x > .93 && id.y < .5 && low < 1.5 && upper > 0.) { c = vec2(cell.x - max(a.x * .5, .25), low - .76); half_ = vec2(.13, .21); slat = 9.; tone = .3; }
    }
    vec4 e = bands(vec4(beside, sun.x > 0. ? -beside : beside, c), fw.xxxy, vec4(-r, r, -half_), vec4(r, 3. * r, half_)); float bend = beside / r, plate = e.z * e.w;
    lay(over, vec3(tone) * (1. - .6 * clamp((.2 - abs(fract(c.y / slat) - .5)) * slat / wy + .5, 0., 1.)), plate); over.w *= 1. - .38 * e.y * sunOn; lay(over, metal * (1.12 - .4 * bend * bend), e.x); board = max(e.x, plate);
  }
  // boards round the opening, lintel, sill and its shadow
  if (trims.w > 0. && upper > 0. && px < .26 && !gf) {
    bool under = cell.y < a.y; float sill = a.y - trims.z; vec4 e = bands(cell.xyxy, fw.xyxy, vec4(a.x - trims.x, sill, a.x - trims.x, sill - .09), vec4(b.x + trims.x, b.y + trims.y, b.x + trims.x, sill)); if (trims.w > 2.5 && under) e.xz = vec2(1.);
    float ease = (1. - smoothstep(.13, .26, px)) * inside * upper, up = e.x * e.y * ease * (trims.w == 2. ? 1. : clamp(max(cell.y - b.y, a.y - cell.y) / wy + .5, 0., 1.));
    over *= 1. - .45 * e.z * e.w * ease * mix(.4, 1., sunOn); lay(over, trim * (under ? 1.12 : 1.), up); board = max(board, up);
    onEnd = style == 4 && r1 >= .5 && cell.y > b.y && cell.y < b.y + .23 && cell.x > a.x - .12 && cell.x < b.x + .12; // brick over a window stands on end
  }
  if (!gf && upper > 0. && cell.y < a.y) drip = band(cell.x, wx, a.x - .14, b.x + .14) * exp(-(a.y - cell.y) * 1.5) * (.2 + .8 * exp(-min(abs(cell.x - a.x), abs(cell.x - b.x)) * 6.)); // dirt below a sill, most at its ends
  if (style == 1 && (is & IS_GLAZED) != 0) { vec4 c = WALL(colours); lay(over, OWN(c), upper * (1. - c0.x)); } // mullions run past the spandrels
  if (gf) { // a slim dark lintel over the shops (their signs are layers/shops.ts) and a plinth below
    vec4 e = bands(vec4(v, v, v, cell.x), fw.yyyx, vec4(shopTop + .02, -9., w.z - .06, .05 * size.x), vec4(shopTop + .14, w.z, w.z - .03, .95 * size.x)); bool painted = r3 < .55 && r3 >= .3;
    lay(over, wallC * .35, e.x * inside * step(v, top - .3)); float panel = clamp(.5 + ((painted ? .015 : .006) - abs(fract(cell.x / .61) - .5) * .61) / wx, 0., 1.) * min(1., .03 / wx);
    vec4 c = WALL(15); lay(over, OWN(c) * (painted ? 1. - .35 * (panel + e.z) : 1. - .12 * panel) * (.7 + .3 * smoothstep(0., .25, low)), e.y * e.w * inside); relief = e.x + e.y > 0.;
  }

  if (c0.x * c0.y * upper > 0.) { // pixels of plain wall skip the window
    // follow the view to the glass, which sits back in the wall, while a window is big enough to show its sides
    float winPx = min((b.x - a.x) / wx, (b.y - a.y) / wy), det = smoothstep(6., 11., winPx), lit = 1.; vec2 o = d.xy / d.z * D * det, g = c0;
    if (det > 0.) {
      vec2 ga = max(a, a - o), gb = max(ga, min(b, b - o)), so = sun.xy / max(sun.z, .05) * D, la = max(ga, a - o - so); vec4 e = bands(cell.xyxy, fw.xyxy, vec4(ga, la), vec4(gb, max(la, min(gb, b - o - so)))); // the glass; the part of it the sun reaches
      g = e.xy * vec2(inside, 1.); if (sunOn > 0.) lit = clamp(e.z * e.w / max(e.x * e.y, 1e-3), 0., 1.);
    }
    float area = g.x * g.y * upper, jamb = max(0., c0.x - g.x) * c0.y * upper, flatR = g.x * max(0., c0.y - g.y) * upper;
    g = clamp(cell + o, a, b); vec2 open = b - a, in1 = (g - a) / open; float iw = open.x / panes; // where on the glass
    // blinds and curtains behind the glass
    float win = id.x + (panes > 1.5 && style > 1 ? 40. * floor(clamp((g.x - a.x) / iw, 0., panes - 1.)) : 0.), rooms = style == 1 && !gf ? 3. : 1., rm = floor((id.x + .5) / rooms); bool res = !office && !gf;
    vec4 h = dice(win, id.y, seed), room4 = dice(rm, id.y, seed + 1.); bool ajar = transom == .5 && !gf && age < 4 && h.z < .09 && in1.y < .22; // the lower sash pushed up a little
    float curtain = h.y > .65 && res ? 1. - band(in1.x, wx / open.x, .08 + .3 * h.x, .92 - .3 * h.w) : 0., cover = gf || ajar ? 0. : h.y < .4 ? band(in1.y, wy / open.y, .85 - .7 * h.x, 2.) : curtain, meanCover = gf ? 0. : res ? .36 : .2, farCover = meanCover * .47, cs = tower ? .25 : .55;
    vec3 cloth = h.y < .4 ? vec3(.5, .48, .43) : h.z > .6 ? vec3(.2, .24, .3) : vec3(.55, .5, .36), through = vec3(.45);
    if (px < .05) cloth *= 1. - (h.y > .4 ? .22 : h.w < .6 ? .35 : 0.) * clamp((.2 - abs(fract(h.y > .4 ? g.x / .14 : g.y / .05) - .5)) * (h.y > .4 ? .14 : .05) / px + .5, 0., 1.); // folds and slats
    // the room shows only where no blind hides it, in windows big enough to see into
    // by day the room is under a tenth of what the glass shows, so only large windows pay for it; at night it is the window
    float roomDet = uDayNight < .01 ? smoothstep(16., 28., winPx) : smoothstep(9., 16., winPx);
    if (roomDet > 0. && cover < .98) {
      float floorY = gf ? foot + .1 : max(0., a.y - (tower ? .25 : .85));
      vec3 box = vec3(size.x * rooms, max((gf ? gtop : one ? 3.2 : H) - floorY - .25, 2.), gf ? 5. + 3. * r1 : 4. + 3. * room4.x);
      through = mix(through, room(vec3(g.x + (id.x - rm * rooms) * size.x, g.y - floorY, 0.), d, box, fract(room4.wxyz * 5.3), px, gf), roomDet);
    }
    // frame on the glass plane: border, uprights, transom, by the distance to the nearest. Far off: the exact share of frame, so nothing flickers
    float fm = 1. - clamp(1. - (panes + 1.) * fr / open.x, 0., 1.) * clamp(1. - (transom > 0. ? 3.2 : 2.) * fr / open.y, 0., 1.), edge = 1.;
    if (det > 0.) {
      vec2 rim = min(g - a, b - g) - fr, e = vec2(min(rim.x, abs(fract(in1.x * panes + .5) - .5) * iw - fr * .5), transom > 0. ? min(rim.y, abs(in1.y - transom) * open.y - fr * .6) : rim.y);
      if (bars && in1.y > (transom > 0. ? transom : .68)) e.x = min(e.x, abs(fract(in1.x * panes * 3. + .5) - .5) * iw / 3. - .011); // small panes above
      e = clamp(.5 - e / fw, 0., 1.) * min(1.3 * fr / fw, 1.); fm = mix(fm, 1. - (1. - e.x) * (1. - e.y), det);
      // the frame stands proud of the glass and shades it, most along the top; the lower sash sits farther back
      if (px < .05) { vec3 s = exp(-max(vec3(b.y - fr - g.y, min(rim.x, rim.y), (.5 - in1.y) * open.y), 0.) * vec3(22., 40., 25.)); edge = 1. - .45 * s.x - .2 * s.y - (transom == .5 && in1.y < .5 ? .3 * s.z : 0.); }
    }
    if (style == 1) fm *= .6;

    vec4 c = WALL(colours); vec3 frame = OWN(c), glass = vec3(.02, .028, .035), reveal = wallC; if (!gf) { c = WALL(13); glass = OWN(c); c = WALL(17); reveal = style == 5 ? trim : OWN(c); }
    // blinds and dark rooms: the far mean, plus each pane's own difference from the close mean. By day that difference
    // is held to about a quarter of the pane's brightness, or towers turn into a mosaic; only large windows get it all
    vec3 meanCloth = (res ? vec3(.46, .445, .39) : vec3(.5, .48, .43)) * cs, mean = mix(glass, meanCloth, meanCover);
    float large = smoothstep(16., 40., winPx), vary = mix(min(1., .25 * dot(mean, vec3(1.)) / max(abs(dot(meanCloth - glass, vec3(1.))), 1e-3)), 1., large);
    vec3 face = mix(glass, meanCloth, mix(farCover, meanCover, k)) + (mix(glass * (.8 + .4 * h.x), cloth * cs, cover) - mean) * vary * k;
    cover = mix(farCover, cover, k); face = mix(face, frame, fm) * edge; float sh = 1. - .5 * (1. - lit) * sunOn;
    // the wall around the glass: sides, sill and head of the opening
    vec3 part = clamp(vec3(jamb, flatR, area) / max(1. - vec3(0., jamb, jamb + flatR), 1e-3), 0., 1.);
    lay(over, reveal * mix(.55, 1.1, step(0., -sign(o.x) * sun.x) * sunOn), part.x); lay(over, reveal * (o.y > 0. ? .38 : 1.12), part.y); lay(over, face * sh, part.z);

    // behind and on the glass
    glassCov = area * (1. - fm);
    if (glassCov > .02) {
      // real panes are never quite flat or parallel
      vec2 tilt = (h.xy - .5) * vec2(.035, .025) + (vec2(g.x / size.x, in1.y) - .5) * (h.z - .5) * .05;
      lean = (T * tilt.x + vec3(0., tilt.y, 0.)) * k * mix(.3, 1., max(large, uDayNight));
      vec3 R = reflect(V, normalize(N + lean)), sky = mirror(R, .04); lean *= area; keep = 1. - area;
      float F = ajar ? 0. : refl + (.9 - refl) * pow(1. - clamp(-dot(V, N), 0., 1.), 5.), street = smoothstep(-.4, -.1, R.y);
      // most of what a low reflection meets downtown is the building across the street; from the street itself the cube holds the real one
      if (street > 0. && R.y < .62 && uDayCityAt.w > 100.) {
        float az = R.x / (abs(R.x) + abs(R.z)) * (R.z < 0. ? -14. : 14.), roofline = mix(.31, .06 + .5 * noise(vec2(floor(az) + smoothstep(.42, .58, fract(az)), seed)), k); // flat tops and steps; far off their mean
        sky *= mix(vec3(1.), vec3(.3, .32, .35), (1. - smoothstep(roofline - .04, roofline + .04, R.y)) * street * .8);
      }
      if (tower && !gf) sky *= mix(vec3(1.), glass / max(max(glass.r, max(glass.g, glass.b)), .001), .45);
      through = mix(through, cloth * .9, cover);
      vec3 light = vec3((gf ? 1. : style == 1 ? .5 : style == 2 ? .7 : 1.) * .06 * (1. - .92 * uDayNight));
      if (gf) light += vec3(.56, .5, .41) * (.75 + .25 * room4.w) * (1. - uDayNight); // every shop and lobby has its lamps on by day, as the real rooms of layers/interiors.ts
      if (uDayNight > .01) {
        vec2 many = vec2(wx / (size.x * rooms), wy / H); float on = litAt(vec2((id.x + .5) / rooms, id.y), fract(room4.zwxy * 11.7), many, seed, share, office), warm = room4.y, kl = 1. - smoothstep(.2, .5, max(many.x, many.y));
        vec3 lampC = mix(vec3(1., .58, .26), vec3(.92, .93, .9), gf ? .2 : mix(office ? .7 : .25, office ? step(.25, warm) : warm * warm * warm, kl));
        light += lampC * on * mix(.85, .5 + .7 * room4.z, kl) * (gf ? 1.9 : 1.6) * mix(1., .8, fm);
      }
      glow = glassCov * edge * (sky * F * (.75 + .25 * sh) + (1. - F) * light * through);
    }
    keep *= 1. - clamp(jamb + flatR, 0., 1.); lean *= keep;
  }
  floorTone = 1. + (dice(id.y, 0., seed + 53.).x - .5) * .06 * upper * (1. - smoothstep(.15, .35, wy / H)); // floor to floor
  // beyond the reach of the real balconies (layers/balconies.ts, gone by 900 m) towers keep a soft shadow under each floor
  if (style == 2 && !gf && top > 35.) floorTone *= 1. - .3 * smoothstep(720., 900., distance(cameraPosition, vDay)) * piece(vec2(0., H - .7), size).y * upper;
  trimC = trim;
}

// ---- the stuff of the wall or roof, how dirty it is, and what was done to it: one set of reads for both ----
float footTop = vRow.w > 9e4 ? v - low + .5 : vRow.w; // 1e5: half a metre above the pavement
int part = roof ? 0 : v < footTop ? 2 : v > vEave.w ? 1 : 0; vec4 own4 = WALL(8 + part), more = WALL(4); vec3 col = OWN(own4), bump = vec3(0.), U = vec3(-vA.y * vA.z, sqrt(max(1. - vA.z * vA.z, 0.)), vA.x * vA.z); // bump = change of the world normal
float rough = more.w, run = .5, dirty = 1. - smoothstep(roof ? .22 : .1, roof ? .42 : .22, px), own = seed * 3.1 + width * 2.7 + vA.w * 5.3; vec2 blot = vec2(.5); // walls start at 0 again: without own each side of a house has the same stains
if (dirty > 0. && more.x > 0. && (over.w > .01 || relief)) {
  float con = more.x * (1. - smoothstep(roof ? .1 : .07, roof ? .2 : .15, px)); // each picture ends where its pattern gets finer than two pixels
  if (con > 0.) {
    int m = int(WALL(5)[part]); vec2 q = vAt + vec2(seed * 1.7, 0.), qx = ux, qy = uy; if (onEnd) { q = q.yx; qx = qx.yx; qy = qy.yx; col *= .88; }
    vec2 e = vec2(dot(qx, qx), dot(qy, qy)); qx *= max(1., sqrt(e.y / max(e.x, 1e-12)) * .25); qy *= max(1., sqrt(e.x / max(e.y, 1e-12)) * .25); // at a slant: four taps, not eight
    vec3 tint; vec4 sf = surfGrad(m, q, qx, qy, tint); // in the shade the sky still lights ledges from above
    col *= mix(vec3(1.), tint, con); bump = -(T * sf.y + U * sf.z) * .7 * con; if (!roof) { col *= 1. - clamp(sf.z, -.6, .6) * con * (.45 - .35 * sunOn); rough = mix(rough, sf.w, con); }
  }
  vec2 m = vec2(x, v), s = roof ? vec2(.6, .25) : vec2(.6 + .5 * r3, .45);
  blot = mix(blot, wear(m * .42 + own, ux * .42, uy * .42), dirty); run = mix(.5, runs(m * s + own, ux * s, uy * s).x, dirty);
}
float edge = (is & IS_EAVES) != 0 ? 12. : (is & IS_CORNICE) != 0 ? 13. : 14.;
vec4 p = vec4(1.), s = vec4(0.);
if (roof || !tower && !houses) p = textureGrad(uMarks, vec3((roof ? vAt : blank ? vec2(x + own * 7., clamp(low, 0., 19.9)) : vec2(x, v) + own * 7.) * .05, roof ? -1. - vKind.x : !blank ? 9. : style == 3 || style == 7 ? 11. : 10.), ux * .05, uy * .05) * 2.;
if (roof || down < 1.6 + wy) s = textureGrad(uMarks, vec3(roof ? vAt / 44. + seed * .37 : vec2(x / 1.44, clamp((down + .6) / 2.3, .002, .998)), roof ? -1. - vKind.x : edge), roof ? ux / 44. : vec2(ux.x / 1.44, downs.x / 2.3), roof ? uy / 44. : vec2(uy.x / 1.44, downs.y / 2.3)) * 2.;
if (roof) {
  ${ROOF}
} else {
  if (more.y * dirty > 0.) {
    float grime = more.y * (age > 5 ? .3 : age > 4 ? .6 : 1.), soil = min(grime + .3, 1.) * dirty; vec4 e = smoothstep(vec4(.55, .15 + .3 * r4, .85, .6), vec4(.98, .75 + .2 * r4, .99, .9), vec4(run, blot.x + .15 * r1, run, blot.x)); float streak = e.x * e.y;
    float dirt = (.12 + .88 * streak) * exp(-max(down, 0.) * .8) * .8 + drip * (.2 + .6 * streak) + .22 * e.z * e.w; // from the top of the wall, from sills, here and there
    if (style == 3 && age < 6) dirt += streak * exp(-fract((vRow.x - v) / vRow.z) * vRow.z * 1.5) * .35; // from every joint between floors
    // splashed and mossy at the foot, more on the shady side
    float wet = 1. - smoothstep(.1, .45 + blot.x, low), damp = tower ? 0. : smoothstep(.2, -.5, -N.z) * smoothstep(.5, .85, blot.x) * (1. - smoothstep(.3, 3.5, low));
    col *= mix(vec3(1.), vec3(.42, .4, .355), min(dirt * grime, 1.) * (.2 + .35 * r4) * dirty) * (1. + ((blot.x - .5) * .2 - smoothstep(.62, .9, blot.y) * .05) * soil) * mix(vec3(1.), vec3(.6, .585, .53), wet * (blank ? .9 : .7) * soil) * mix(vec3(1.), vec3(.72, .84, .55), damp * dirty * grime * .4);
  }
  col *= p.r;
  if (style == 3 || style == 2) { vec4 e = pulses(vec4(v - vRow.x, x, 0., 0.), fw.yxxx, vec4(vRow.z, r4 < .22 || r4 >= .5 ? 5.2 : 6.4, 1., 1.), vec4(0.), vec4(.025, .02, 0., 0.)); col *= 1. - .3 * (e.x + (style == 3 && r2 >= .5 ? e.y : 0.)); } // joints between floors and panels
  // boards where two materials meet and at the corners; stone courses
  float at = houses ? vEave.w - .02 : style == 4 && age < 4 ? vRow.x - .12 : 1e4;
  vec4 e = bands(vec4(v, v, v, min(x, width - x)), fw.yyyx, vec4(at - .1, at, footTop - .07, 0.), vec4(at, at + (houses ? age == 3 ? 0. : .22 : .28), footTop, (is & IS_CORNERS) != 0 && v > footTop ? .11 : 0.)); float up = max(e.y, e.w);
  col = mix(col * (1. - .4 * e.x * sunOn) * (1. - .35 * e.z), trimC, up); board = max(board, up);
  // the edge of the roof: eaves with a gutter and their shadow on houses; a cornice on older brick and stone; elsewhere a coping
  if (down < 1.6 + wy) { bool tin = edge == 13.; vec4 c = WALL(16); col = mix(col * (1. - (tin ? .25 : .19) * mix(tin ? .5 : 0., 1., sunOn) * s.r), (edge == 12. ? trimC : OWN(c)) * s.b, s.g * .5); if (edge < 13.5) board = max(board, s.g * .5); }
  col = (col * over.w + over.rgb) * floorTone; glow *= floorTone;
}
bump = bump * (1. - board) * keep + lean;
diffuseColor.rgb = col; rough = mix(rough, .14, glassCov);
`

/** One program for all buildings, near and far, real shapes and boxes (box: the uniforms of layers-lib/boxes.ts). What would be under a pixel is skipped by real branches. */
export function facadeMaterial(box?: BoxUniforms) {
  const mat = new MeshStandardMaterial({ vertexColors: true })
  mat.customProgramCacheKey = () => 'facade'
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, wallUniforms(), box ?? { uEye: { value: new Vector3() }, uReach: { value: 1 } }, { uBoxed: { value: !!box } })
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 _facade, _face, _eave; attribute vec2 _ground; uniform bool uBoxed;\n' + SHAPE + LOOK)
      .replace('#include <beginnormal_vertex>', 'if (uBoxed) box(); vec3 objectNormal = uBoxed ? bN : normal;')
      .replace('#include <begin_vertex>', 'vec3 transformed = uBoxed ? bP : position;')
      .replace('#include <fog_vertex>', `#include <fog_vertex>
{
  vec2 at = uv, pave = _ground * .01; vec4 color = vColor, kind = vec4(_facade.xz, _facade.w * .025, _facade.y), face = _face * .01, eaves = _eave.x + _eave.y > 0. ? _eave / 255. * face.zzyz : vec4(face.zzz, 0.); vec3 n = mat3(modelMatrix) * normal; // no _eave (older tiles): flat along the top
  if (uBoxed) {
    vec2 b = pair(aB.z), c = pair(aC.y); float high = floor(b.y / 8.); at = bUv; n = bWall; pave = vec2(0.); color = vec4(c565(bW < 0. ? aC.x : aA.w), c.y == 0. ? 1. : c.y / 255.);
    face = vec4(0., bW < 1.8 || bTop < 2.5 ? 0. : bW, bTop, 0.); eaves = vec4(bTop, bTop, bTop, 0.); kind = vec4(bW < 0. ? 0. : 1., pair(aB.w).x, high > 0. ? 2.06 + high * .14 : 0., b.y - high * 8.);
  }
  look(at, color, kind, face, pave, eaves, n, vDay);
}`)
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\n' + PARS)
      .replace('#include <color_fragment>', MAIN)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rough;')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal + mat3(viewMatrix) * bump);')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += glow;')
  }
  return mat
}
