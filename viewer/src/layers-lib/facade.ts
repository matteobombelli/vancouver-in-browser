// Windows and wall materials in the shader. Every pattern is box-filtered over the pixel footprint and fades to
// its mean colour before its period gets under ~2 px, so nothing shimmers far away.
import { ROOF } from './roof'
import { BufferAttribute, MeshStandardMaterial, type BufferGeometry } from 'three'

/** Per wall face: where it starts along u, its width (0 = too small for windows), its top, and a style 1..7. */
export function prepareFacade(g: BufferGeometry) {
  const uv = g.getAttribute('uv'), f = g.getAttribute('_facade'), col = g.getAttribute('color'), ix = g.getIndex()!, n = uv.count
  const parent = Int32Array.from({ length: n }, (_, i) => i)
  const find = (i: number) => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i }
  for (let t = 0; t < ix.count; t += 3) { const a = find(ix.getX(t)); parent[find(ix.getX(t + 1))] = a; parent[find(ix.getX(t + 2))] = a }
  // building height, to guess a style while the data has none (seed + colour identifies a building)
  const key = (i: number) => f.getZ(i) * 16777216 + Math.round(col.getX(i) * 255) * 65536 + Math.round(col.getY(i) * 255) * 256 + Math.round(col.getZ(i) * 255)
  const height = new Map<number, number>(), box = new Map<number, number[]>()
  for (let i = 0; i < n; i++) {
    if (!f.getX(i)) continue
    const u = uv.getX(i), v = uv.getY(i), r = find(i), k = key(i), b = box.get(r)
    if (!b) box.set(r, [u, u, v, v]); else { b[0] = Math.min(b[0], u); b[1] = Math.max(b[1], u); b[2] = Math.min(b[2], v); b[3] = Math.max(b[3], v) }
    height.set(k, Math.max(height.get(k) ?? 0, v))
  }
  const out = new Float32Array(n * 4)
  for (let i = 0; i < n; i++) {
    const b = box.get(find(i))
    if (!b) continue
    const w = b[1] - b[0], tall = b[3] - Math.max(b[2], 0)
    out.set([b[0], w < 1.8 || tall < 2.5 ? 0 : w, b[3], f.getY(i) || fallback(f.getZ(i), height.get(key(i))!)], i * 4)
  }
  g.setAttribute('aFace', new BufferAttribute(out, 4))
}

function fallback(seed: number, h: number) {
  const r = (seed * 0.6180339887) % 1
  const pick = (t: [number, number][]) => t.find(([p]) => r < p)![1]
  if (h > 35) return pick([[.55, 2], [.77, 1], [1, 3]])
  if (h > 13) return pick([[.4, 2], [.68, 3], [.92, 4], [1, 1]])
  return pick([[.58, 5], [.78, 4], [.9, 6], [.97, 3], [1, 7]])
}

const PARS = /* glsl */`
flat varying vec4 vFace;
flat varying vec3 vKind; // is-wall, seed, floor height (0 = unknown)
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
  vec3 c;
  if (s == t.y) c = d.y < 0. ? mix(vec3(.3, .2, .12), vec3(.25, .26, .28), step(.5, h2)) : vec3(.8, .8, .78) * (1. + .6 * band(fract(q.x / 1.7), aa / 1.7, .35, .65) * band(fract(q.z / 2.1), aa / 2.1, .4, .6));
  else c = paint * (s == t.x ? .72 : 1.);
  if (aa > .09) {} // too small for furniture
  else if (s == t.z) { // furniture and pictures against the back wall; shelves in shops
    float u = q.x / size.x;
    float a = band(u, aa / size.x, .08 + .3 * h1, .4 + .4 * h1) * band(q.y, aa, 0., .7 + .5 * h2);
    float b = band(u, aa / size.x, .62 + .2 * h3, .8 + .2 * h3) * band(q.y, aa, 0., 1.3 + .9 * h1);
    float pic = band(u, aa / size.x, .2 + .4 * h2, .36 + .4 * h2) * band(q.y, aa, 1.4, 2.);
    c = mix(c, vec3(.16, .11, .09) + .25 * vec3(h3 * h3), a); c = mix(c, vec3(.1, .09, .09), b); c = mix(c, vec3(.2, .35, .4) * (.5 + h1), pic * (1. - shop));
    if (shop > 0.) { // goods on shelves
      vec3 item = vec3(hash(vec3(floor(q.x * 7.), floor(q.y * 2.4), h1)), hash(vec3(floor(q.x * 7.), floor(q.y * 2.4), h2)), h3);
      c = mix(c, mix(vec3(.4), .08 + .75 * item, .7), band(fract(q.y * 2.4), aa * 2.4, .1, .72) * band(q.y, aa, .25, 2.4) * (1. - smoothstep(.04, .14, aa)));
    }
  } else if (s == t.x) c *= 1. - .6 * band(q.z, aa, size.z * (.3 + .3 * h2), size.z * (.55 + .4 * h2)) * band(q.y, aa, 0., 1. + h3);
  // tables, counters and sofas part way in: a second depth that slides past the back wall
  float zm = size.z * (.18 + .2 * h2), tm = (zm - p.z) / dd.z, depth = q.z / size.z;
  if (tm < s && aa < .09) {
    vec3 m = p + d * tm;
    float u = m.x / 1.5 + h3, high = .6 + .55 * hash(vec3(floor(u), h1, 3.));
    float a = band(fract(u), aa / 1.5, .08, .82) * band(m.y, aa, 0., high) * step(.55 - .25 * shop, hash(vec3(floor(u), h2, 8.)));
    c = mix(c, mix(vec3(.12, .09, .07), paint * .6, hash(vec3(floor(u), h3, 4.))) * (1. + .8 * band(m.y, aa, high - .07, high)), a);
    depth = mix(depth, zm / size.z, a);
  }
  return c * mix(1.15, .6, depth);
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
vec2 fw = max(fwidth(vUv) * 1.2, vec2(.004));
if (vKind.x < .5) {
  ${ROOF}
} else {
  int style = int(vFace.w + .5);
  float seed = vKind.y, r1 = hash(vec3(seed, 3., 7.)), r2 = hash(vec3(seed, 11., 5.)), r3 = hash(vec3(seed, 19., 2.)), r4 = hash(vec3(seed, 23., 13.));
  float x = vUv.x - vFace.x, v = vUv.y, width = vFace.y, top = vFace.z, wx = fw.x, wy = fw.y;
  // wall axes: T along u, up, N out. d = view ray in (along, up, inward), sun = sun in (along, up, out)
  vec3 T = vec3(vAlong.x, 0., vAlong.y), N = vec3(-vAlong.y, 0., vAlong.x), V = normalize(vDay - cameraPosition);
  vec3 d = vec3(dot(V, T), V.y, max(-dot(V, N), .12)), sun = vec3(dot(uDaySun, T), uDaySun.y, dot(uDaySun, N));
  float sunOn = smoothstep(.03, .15, sun.z) * (1. - .8 * uDayNight);

  vec3 wall = base, frame = vec3(.09), glass = vec3(.03, .045, .06), trim = base;
  // win = x0, x1 (share of bay), y0, y1 (m); D = how far the glass sits back; panes = lights side by side
  float bay = 2.6, fh = 3.8, ground = 4.6, D = .15 + .25 * r3, panes = 1., transom = 0., fr = .05;
  vec4 win = vec4(.23, .77, .9, 2.9);
  int mat = SURF_CONCRETE; float office = 1., share = .2, refl = .07;
  // base = the building's real colour: the wall's, or the glass tint for styles 1 and 2
  if (style == 1) { // glass curtain wall
    bay = 1.25 + .5 * r3; win = vec4(.025 + .015 * r4, .975 - .015 * r4, r1 < .3 ? .28 : .75 + .4 * r4, 3.74);
    glass = base * (.55 + .15 * r2);
    wall = base * (r2 < .6 ? .95 : 1.4) + .012; frame = r1 < .7 ? vec3(.22, .25, .27) : vec3(.05); trim = frame;
    D = .02 + .03 * r4; fr = .015; refl = .13; mat = SURF_METAL; transom = r3 < .3 ? .72 : 0.;
  } else if (style == 2) { // residential glass tower
    bay = 2.8 + 1.1 * r3; fh = 3.; win = vec4(.02, .98, r4 < .5 ? .24 : .45, 2.96);
    wall = mix(vec3(.5, .48, .44), vec3(.6, .6, .58), r1); // pale slab edges
    glass = base * .65; frame = r2 < .5 ? vec3(.3, .32, .33) : vec3(.07); trim = frame;
    D = .05 + .1 * r2; panes = r3 < .5 ? 2. : 3.; office = 0.; share = .35; refl = .11;
  } else if (style == 3) { // concrete and stucco
    if (r4 < .22) win.xy = vec2(.0, 1.);                                   // ribbon windows
    else if (r4 < .5) { bay = 3.2; win.xy = vec2(.14, .86); panes = 3.; }
    else if (r4 < .75) { win = vec4(.28, .72, .55, 3.0); }
    else { win.xy = vec2(.18, .82); panes = 2.; }
    mat = r2 < .5 ? SURF_STUCCO : SURF_CONCRETE; frame = r1 < .5 ? vec3(.07) : vec3(.35, .37, .38);
  } else if (style == 4) { // brick or stone
    fh = 3.4; D = .12 + .18 * r3; office = 0.; share = .3;
    if (r4 < .45) { bay = 1.8 + .5 * r1; win = vec4(.28, .72, .8, 2.45 + .35 * r2); transom = .5; }
    else if (r4 < .75) { bay = 2.9 + .5 * r1; win = vec4(.17, .83, .8, 2.6); panes = 2.; transom = r2 < .5 ? .5 : .72; }
    else { bay = 3.7; win = vec4(.14, .86, .75, 2.6); panes = 3.; transom = .72; }
    mat = base.r > base.b * 1.45 ? SURF_BRICK : SURF_STONE;
    trim = r1 < .5 ? vec3(.55, .5, .42) : wall * 1.2 + .06; frame = r2 < .6 ? vec3(.55, .53, .47) : vec3(.06, .09, .07);
  } else if (style == 5) { // wood frame house / walk-up
    bay = 2.8 + 1.2 * r3; fh = 2.9; ground = 0.; win = vec4(.33, .67, 1., 2.25);
    if (r4 < .35) { win.xy = vec2(.2, .8); panes = 2.; } else if (r4 < .5) { win = vec4(.22, .78, .75, 2.3); panes = 3.; } else transom = r1 < .5 ? .5 : 0.;
    frame = vec3(.6, .6, .57); trim = r2 < .75 ? vec3(.62, .62, .59) : base * .45; D = .05 + .05 * r1; fr = .065;
    mat = r2 < .65 ? SURF_WOOD : SURF_STUCCO; office = 0.; share = .35;
  } else if (style == 6) { // industrial
    bay = 6. + 2. * r3; fh = 5.; ground = 0.; win = vec4(.36 - .2 * r4, .64 + .2 * r4, 3.3, 4.1); panes = 3.; D = .1;
    mat = r1 < .6 ? SURF_METAL : SURF_CONCRETE; share = .12;
  } else mat = SURF_CONCRETE;
  if (vKind.z > 0.) { float f = clamp(vKind.z, 2.2, 8.); win.zw *= f / fh; fh = f; }

  // wall material at real size; the slopes bend the normal
  vec4 sf = surf(mat, vUv);
  bump = -(T * sf.y + vec3(0., 1., 0.) * sf.z) * .6;
  float shade = sf.x;
  if (style == 1 || style == 2) shade = mix(1., sf.x, .5);
  else if (wx < 2.) shade *= 1. + ((noise(vUv * .35 + seed) - .5) * .16) * (1. - smoothstep(1., 2., wx));
  // weather: streaks down from the parapet; joints between floors and panels in concrete
  float wet = 1. - smoothstep(.1, .3, wx), streak = 0.;
  if (wet > 0. && style > 2) streak = noise(vec2(x * 5. + seed, v * .35));
  shade *= 1. - .22 * streak * streak * smoothstep(top - 2.2, top - .3, v) * wet;
  if (style == 3 || style == 2) shade *= 1. - .25 * (pulse(v - ground, wy, fh, 0., .035) + step(.5, r2) * float(style == 3) * pulse(x, wx, bay * 2., 0., .025));
  if (v < 1.2 + wy && style > 2) shade *= 1. - .12 * band(v, wy, -4., .5 + .5 * noise(vec2(x * 1.3, seed))); // grime at the foot
  vec3 col = wall * shade;
  rough = mix(.88, sf.w, .5);

  if (style != 7 && width > 0.) {
    float shopTop = min(3.5, top - .7);
    bool gf = ground > 0. && v < ground - .3 && shopTop > 1.5;
    float B, vu, H, nf;
    vec4 w = win;
    if (gf) { // shopfronts and lobby
      B = width / max(1., floor(width / (3.6 + 1.6 * r3) + .5)); vu = v; H = ground; nf = 1.;
      w = vec4(.06, .94, .35, shopTop); D = .2 + .4 * r2; panes = B > 4. ? 3. : 2.; transom = .78; fr = .04;
      frame = r4 < .5 ? vec3(.05) : (r4 < .75 ? vec3(.3, .31, .32) : vec3(.04, .1, .08)); trim = wall;
      glass = vec3(.02, .028, .035); office = 0.; share = .8; refl = .05;
    } else {
      B = width / max(1., floor(width / bay + .5)); vu = v - ground; H = fh;
      nf = max(0., floor((top - (style <= 2 ? .2 : .5) - ground - min(win.w, fh)) / fh) + 1.);
    }
    float colId = floor(x / B), rowId = gf ? -1. : floor(vu / fh);
    if (!gf && nf > 1.5 && rowId > nf - 1.5) { // top floor
      if (style == 4) { w.w -= .3 * step(r1, .6); transom = 0.; }
      else if (style == 3 && r1 < .5) w.z = min(w.z, .3);
    }
    float k = 1. - smoothstep(.15, .35, max(wx / B, wy / H));
    vec2 a = vec2(w.x * B, w.z), b = vec2(w.y * B, min(w.w, H));
    float inside = band(x, wx, 0., width);
    float upper = gf ? 1. : band(vu, wy, 0., nf * fh);
    if (nf < .5) upper = 0.;
    float cx = pulse(x, wx, B, a.x, b.x) * inside, cy = gf ? band(v, wy, a.y, b.y) : pulse(vu, wy, fh, a.y, b.y);
    float cov = cx * cy * upper;
    // trace to the glass plane while a window is big enough to show its sides
    float winPx = min((b.x - a.x) / wx, (b.y - a.y) / wy), det = smoothstep(6., 11., winPx);
    vec2 o = d.xy / d.z * D * det, ga = a, gb = b;
    float gx = cx, gy = cy, lit = 1.;
    if (det > 0.) {
      ga = max(a, a - o); gb = max(ga, min(b, b - o));
      gx = pulse(x, wx, B, ga.x, gb.x) * inside; gy = gf ? band(v, wy, ga.y, gb.y) : pulse(vu, wy, fh, ga.y, gb.y);
      if (sunOn > 0.) { // the part of the glass the sun reaches
        vec2 so = sun.xy / max(sun.z, .05) * D, la = max(ga, a - o - so), lb = max(la, min(gb, b - o - so));
        float lx = pulse(x, wx, B, la.x, lb.x) * inside, ly = gf ? band(v, wy, la.y, lb.y) : pulse(vu, wy, fh, la.y, lb.y);
        lit = clamp(lx * ly / max(gx * gy, 1e-3), 0., 1.);
      }
    }
    float area = gx * gy * upper;
    vec2 cell = vec2(x - colId * B, vu - (gf ? 0. : rowId * fh));
    vec2 g = clamp(cell + o, a, b); // where on the glass

    // shadow under sills, streaks below them, lintels and sills
    if (!gf && upper > 0. && style >= 3 && style <= 5) {
      float below = band(cell.y, wy, a.y - .75, a.y) * band(cell.x, wx, a.x, b.x) * (1. - smoothstep(.08, .25, wx));
      col *= 1. - .25 * below * streak * smoothstep(a.y - .75, a.y, cell.y);
    }
    // the wall around the glass: sides, sill and head of the opening
    vec3 rv = (style == 1 || style == 2) ? frame : (style == 5 || gf ? trim : wall * shade);
    float jamb = max(0., cx - gx) * cy * upper, flatR = gx * max(0., cy - gy) * upper;
    float jambL = mix(.55, 1.1, step(0., -sign(o.x) * sun.x) * sunOn);
    float flatL = o.y > 0. ? .38 : 1.12;

    if (style == 1) col = mix(frame, col, mix(1., cx, upper)); // mullions run past the spandrels
    if (area + jamb + flatR > 0.) { // pixels of plain wall skip the rest of the window
    // frame on the glass plane: border, uprights, transom
    float iw = (b.x - a.x) / panes;
    // far off: the exact share of frame, so nothing flickers
    float fm = 1. - clamp(1. - (panes + 1.) * fr / (b.x - a.x), 0., 1.) * clamp(1. - (transom > 0. ? 3.2 : 2.) * fr / (b.y - a.y), 0., 1.);
    if (det > 0.) {
      float fx = pulse(g.x - a.x, wx, iw, fr * .5, iw - fr * .5) * band(g.x, wx, a.x + fr, b.x - fr) / max(band(g.x, wx, a.x, b.x), .02);
      float fy = band(g.y, wy, a.y + fr, b.y - fr) / max(band(g.y, wy, a.y, b.y), .02);
      if (transom > 0.) { float ty = mix(a.y, b.y, transom); fy *= 1. - band(g.y, wy, ty - fr * .6, ty + fr * .6); }
      fm = mix(fm, clamp(1. - fx * fy, 0., 1.), det);
    }
    if (style == 1) fm *= .6;

    // blinds and curtains behind the glass
    float winId = colId + 40. * step(.5, panes - 1.5) * floor(clamp((g.x - a.x) / iw, 0., panes - 1.)) * step(float(style), 1.5);
    float h = hash(vec3(winId, rowId, seed)), h2 = hash(vec3(rowId, colId + 17., seed));
    float fyo = (g.y - a.y) / (b.y - a.y);
    float drop = h2 < .4 ? .15 + .7 * h : 0.;
    float blind = band(fyo, wy / (b.y - a.y), 1. - drop, 2.);
    float ux = (g.x - a.x) / (b.x - a.x);
    float curtain = (h2 > .65 && office < .5 && !gf) ? 1. - band(ux, wx / (b.x - a.x), .08 + .3 * h, .92 - .3 * fract(h * 7.)) : 0.;
    // blinds and dark rooms: the far mean, plus each pane's own difference from the close mean. By day that difference
    // is held to about a quarter of the pane's brightness, or towers turn into a mosaic; only large windows get it all
    bool res = office < .5;
    float cover = max(blind, curtain), meanCover = gf ? 0. : (res ? .36 : .2), cs = style <= 2 ? .25 : .55;
    if (gf) cover = 0.;
    vec3 cloth = mix(vec3(.5, .48, .43), mix(vec3(.55, .5, .36), vec3(.2, .24, .3), step(.6, fract(h * 13.))), curtain * k);
    cloth *= 1. - .12 * pulse(g.x, wx, .14, 0., .06) * curtain;
    vec3 meanCloth = (res && !gf ? vec3(.46, .445, .39) : vec3(.5, .48, .43)) * cs;
    vec3 mean = mix(glass, meanCloth, meanCover);
    float lim = min(1., .25 * dot(mean, vec3(1.)) / max(abs(dot(meanCloth - glass, vec3(1.))), 1e-3));
    float vary = mix(lim, 1., smoothstep(16., 40., winPx));
    vec3 pane = mix(glass * (.8 + .4 * h), cloth * cs, cover);
    vec3 face = mix(glass, meanCloth, gf ? 0. : mix(res ? .17 : .09, meanCover, k)) + (pane - mean) * vary * k;
    cover = mix(res ? .17 : .09, cover, k); if (gf) cover = 0.;
    face = mix(face, frame, fm);
    float sh = 1. - .5 * (1. - lit) * sunOn;


    col = mix(col, rv * jambL, clamp(jamb, 0., 1.));
    col = mix(col, rv * flatL, clamp(flatR / max(1. - jamb, 1e-3), 0., 1.));
    col = mix(col, face * sh, clamp(area / max(1. - jamb - flatR, 1e-3), 0., 1.));

    // behind and on the glass
    float pa = area * (1. - fm);
    if (pa > .02) {
      // real panes are never quite flat or parallel
      vec2 tilt = (vec2(h, h2) - .5) * vec2(.035, .025) + vec2(g.x / B - .5, fyo - .5) * (hash(vec3(rowId, winId, 5.)) - .5) * .05;
      vec3 lean = (T * tilt.x + vec3(0., 1., 0.) * tilt.y) * k * mix(.3, 1., max(smoothstep(16., 40., winPx), uDayNight));
      bump = mix(bump, lean, clamp(area, 0., 1.));
      vec3 R = reflect(V, normalize(N + lean));
      float c = clamp(dot(-V, N), 0., 1.), F = refl + (.85 - refl) * pow(1. - c, 5.);
      vec3 tint = style <= 2 && !gf ? mix(vec3(1.), base / max(max(base.r, max(base.g, base.b)), .02), .45) : vec3(1.);
      vec3 sky = mirror(R, .04);
      // most of what a low reflection meets downtown is the building across the street
      float street = smoothstep(-.4, -.1, R.y);
      if (street > 0. && R.y < .62) {
        float az = atan(R.z, R.x) * 9., roofline = .06 + .5 * noise(vec2(floor(az) + smoothstep(.42, .58, fract(az)), seed * .13)); // flat tops and steps
        sky = mix(sky, sky * vec3(.3, .32, .35), (1. - smoothstep(roofline - .04, roofline + .04, R.y)) * street * .8);
      }
      vec3 through = vec3(.45);
      float rooms = style == 1 && !gf ? 3. : 1.;
      float rm = floor((colId + .5) / rooms);
      // the room shows only where no blind hides it, in windows big enough to see into
      // by day the room is under a tenth of what the glass shows, so only large windows pay for it; at night it is the window
      float roomDet = uDayNight < .01 ? smoothstep(16., 28., winPx) : smoothstep(9., 16., winPx);
      if (roomDet > 0. && cover < .98) {
        float floorY = gf ? .1 : max(0., a.y - (style <= 2 ? .25 : .85));
        vec3 size = vec3(B * rooms, max(H - floorY - .25, 2.), gf ? 5. + 3. * r1 : 4. + 3. * hash(vec3(rm, rowId, seed + 1.)));
        vec3 q = vec3(g.x + (colId - rm * rooms) * B, g.y - floorY, 0.);
        through = mix(through, room(q, d, size, vec3(rm, rowId, seed), max(wx, wy), gf ? 1. : 0.), roomDet);
      }
      through = mix(through, cloth * .9, cover);
      float see = style == 1 && !gf ? .5 : (style == 2 && !gf ? .7 : 1.);
      vec3 inner = through * see * (gf ? .22 : .09) * (1. - .92 * uDayNight);
      if (uDayNight > .01) {
        float on = litAt(vec2(gf ? colId : (colId + .5) / rooms, rowId), vec2(wx / (B * rooms), wy / H), seed, share, office);
        float warm = hash(vec3(rm, rowId, seed + 47.)), bright = .5 + .7 * hash(vec3(rowId, rm, seed + 53.));
        float kl = 1. - smoothstep(.2, .5, max(wx / (B * rooms), wy / H));
        vec3 lampC = mix(vec3(1., .58, .26), vec3(.92, .93, .9), mix(office > .5 ? .7 : .25, office > .5 ? step(.25, warm) : warm * warm * warm, kl));
        inner += lampC * on * mix(.85, bright, kl) * through * (gf ? 1.9 : 1.6) * mix(1., .8, fm);
      }
      glow = pa * (sky * F * tint * (.75 + .25 * sh) + (1. - F) * inner);
    }
    glassCov = clamp(area * (1. - fm), 0., 1.);
    bump *= 1. - clamp(jamb + flatR, 0., 1.);
    }
    if (!gf && (style == 4 || style == 5)) {
      float tx = pulse(x, wx, B, a.x - .1, min(b.x + .1, B)) * inside * upper;
      float lintel = tx * pulse(vu, wy, fh, b.y, min(b.y + .2, H)), sillT = tx * pulse(vu, wy, fh, max(a.y - .12, 0.), a.y);
      col = mix(col, trim, lintel); col = mix(col, trim * 1.15, sillT);
      col *= 1. - .35 * tx * pulse(vu, wy, fh, max(a.y - .2, 0.), max(a.y - .12, 0.)) * sunOn;
    }
    if (gf) { // a slim dark lintel over the shops (their signs are layers/shops.ts) and a plinth below
      col = mix(col, wall * .35, band(v, wy, shopTop + .02, shopTop + .14) * pulse(x, wx, B, .03 * B, .97 * B) * inside * step(v, top - .3));
      col = mix(col, vec3(.12, .11, .1), band(v, wy, -4., .35) * inside);
    }

    col *= 1. + (hash(vec3(rowId, seed, 53.)) - .5) * .1 * upper * (1. - smoothstep(.15, .35, wy / H)); // floor to floor
    // beyond the reach of the real balconies (layers/balconies.ts, gone by 900 m) towers keep a soft shadow under each floor
    if (style == 2 && !gf && top > 35.) {
      float line = 1. - .3 * smoothstep(720., 900., distance(cameraPosition, vDay)) * pulse(vu, wy, fh, fh - .7, fh) * upper;
      col *= line; glow *= line;
    }
  }
  // coping along the top of the wall, with its shadow line; a cornice on older brick and stone
  float cop = band(v, fw.y, top - .3, top + 1.);
  col *= 1. - .3 * band(v, fw.y, top - .42, top - .3) * sunOn;
  if (style == 4 && r2 < .6) { col = mix(col, trim, band(v, wy, top - .75, top - .5)); col *= 1. - .35 * band(v, wy, top - .88, top - .75); }
  col = mix(col, style == 1 ? frame * 1.6 : wall * 1.25 + .03, cop); glassCov *= 1. - cop; glow *= 1. - cop;
  diffuseColor.rgb = col;
  rough = mix(rough, .14, glassCov);
}
`

export function facadeMaterial() {
  const mat = new MeshStandardMaterial({ vertexColors: true })
  mat.defines = { ...mat.defines, USE_UV: '' }
  mat.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 _facade, aFace;\nflat varying vec4 vFace;\nflat varying vec3 vKind;\nflat varying vec2 vAlong;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
vFace = aFace; vKind = vec3(_facade.xz, _facade.w * .025);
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
