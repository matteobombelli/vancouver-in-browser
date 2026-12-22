/** GLSL for a roof pixel, pasted into facade.ts. In: base (the roof's real colour, linear), vKind.y (seed), vUv (map metres, v north), vDay, vNormal,
 *  noise(), hash(), band(), pulse(), surf(), wear(), runs(). Out: diffuseColor.rgb, rough, bump.
 *  Flat roofs are laid out on the downtown street grid (45 degrees off north; the shader has no per-building direction), sloped ones along their own contour.
 *  Lines are box-filtered; everything else fades to its mean before it is a few pixels wide. */
export const ROOF = /* glsl */`
  vec3 wn = inverseTransformDirection(normalize(vNormal), viewMatrix);
  float sd = vKind.y, r1 = hash(vec3(sd, 37., 1.)), r2 = hash(vec3(sd, 53., 9.));
  bool sloped = wn.y < .96;
  int look = int(vColor.a * 255. + .5), type = look / 10, age = look % 10; // as in facade.ts
  if (look > 99) { type = sloped && base.r < .4 ? 1 : 0; age = 1 + int(r2 * 5.99); }
  // A, B: world directions of the pattern axes; q: metres along them (on a slope: along the contour, up the slope)
  vec3 A, B; vec2 q;
  if (sloped) {
    A = normalize(vec3(-wn.z, 0., wn.x)); B = cross(A, wn);
    q = vec2(dot(vDay, A), dot(vDay, B));
  } else {
    vec2 a = r2 < .5 ? vec2(.7071) : vec2(-.7071, .7071), b = vec2(-a.y, a.x);
    A = vec3(a.x, 0., -a.y); B = vec3(b.x, 0., -b.y);
    q = vec2(dot(vUv, a), dot(vUv, b));
  }
  vec2 w = max(fwidth(q) * 1.2, vec2(.004));
  float px = max(w.x, w.y);

  // nearly grey roofs in the data turn pink under the warm sun: take most of their tint out, at the same brightness
  float lum = dot(base, vec3(.2126, .7152, .0722)), mx = max(base.r, max(base.g, base.b)), sat = 1. - min(base.r, min(base.g, base.b)) / max(mx, 1e-3);
  bool warm = base.r > base.b * 1.25, teal = base.g > base.r * 1.2, sedum = !sloped && base.g > base.r * 1.08 && base.g > base.b * 1.7;
  base = mix(base, lum * mix(vec3(1.03, .995, .95), vec3(.98, 1.002, 1.025), smoothstep(.06, .3, lum)), .85 * (1. - smoothstep(.22, .45, sat)));

  // 0 gravel, 1 torch-on, 2 single-ply, 3 sedum, 4 pavers, 5 standing seam, 6 shingles, 7 tar and felt, 8 cedar shakes
  int kind;
  if (sloped && type > 0) kind = teal || (age == 6 && r1 < .15) ? 5 : (age < 5 && r1 > .8 ? 8 : 6); // houses: asphalt shingles, some cedar, hardly any metal
  else if (sloped) kind = teal || (lum > .3 && r1 < .5) ? 5 : (lum < .3 && r1 < .75 ? 6 : 7);
  else if (sedum) kind = 3;
  else if (teal) kind = 5;
  else if (vDay.y < 32. && lum > .1 && lum < .45 && r1 > .84) kind = 4; // low roofs: podium terraces
  else if (lum > .34) kind = r1 < .75 ? 2 : 0;
  else if (lum > .11) kind = r1 < (warm ? .8 : .45) ? 0 : 1;
  else kind = 1;

  int mat = kind == 0 ? SURF_DASH : kind == 1 ? (r2 < .7 ? SURF_MEMBRANE : SURF_TAR) : kind == 2 ? SURF_PLASTER : kind == 3 ? SURF_GRASS : kind == 4 ? SURF_PAVER : kind == 5 ? SURF_STUCCO : kind == 6 ? SURF_SHINGLE : kind == 7 ? SURF_TAR : SURF_SHINGLE_WALL;
  float tone = 1.; vec3 col = base;
  rough = kind == 5 ? .5 : kind == 2 ? .68 : .9;
  float seen = 0.; vec2 stain = vec2(.5);
#ifndef FAR
  float near = 1. - smoothstep(.1, .2, px);
  vec2 gx = dFdx(q), gy = dFdy(q);
  if (near > 0.) {
    vec2 e = vec2(dot(gx, gx), dot(gy, gy)); float up = sqrt(e.y / max(e.x, 1e-12)) * .25, over = sqrt(e.x / max(e.y, 1e-12)) * .25; // at a slant: four taps, not eight
    vec3 tint; vec4 sf = surfGrad(mat, q, gx * max(1., up), gy * max(1., over), tint); float con = near * (kind == 2 || kind == 5 ? .5 : kind == 0 ? .8 : 1.);
    col *= mix(vec3(1.), tint, con); bump = -(A * sf.y + B * sf.z) * .6 * con;
  }
  seen = 1. - smoothstep(.22, .42, px); // stains are metres wide
  if (seen > 0.) stain = mix(stain, wear(q * .37 + sd * 1.3, gx * .37, gy * .37), seen);
#endif

  if (kind <= 2) {
    // sheets and areas laid at different times
    tone *= 1. + (hash(vec3(floor(q / vec2(11., 7.) + sd * .37), sd)) - .5) * (kind == 0 ? .08 : .13) * (1. - smoothstep(1., 2.8, px));
    if (kind == 1) { // strips 1 m wide with lapped joints; every fifth joint is tarred
      float row = floor(q.y);
      tone *= 1. + (hash(vec3(row, sd, 2.)) - .5) * .12 * (1. - smoothstep(.2, .45, w.y));
      tone *= 1. - .22 * pulse(q.y, w.y, 1., 0., .06) - .3 * pulse(q.y, w.y, 5., 0., .13);
      tone *= 1. - .2 * pulse(q.x + 8. * hash(vec3(row, sd, 4.)), w.x, 8., 0., .08);
      tone *= 1.04;
    } else if (kind == 2) { // welded seams
      tone *= 1.03 - .28 * pulse(q.y, w.y, 2.4, 0., .08) - .22 * pulse(q.x, w.x, 12., 0., .1);
    }

    // repairs: a patch or a strip of tar in some 5 m squares
    float far = 1. - smoothstep(.5, 1.3, px);
    if (far > 0.) {
      vec2 c = floor(q / 5.), l = q - c * 5.;
      float h = hash(vec3(c, sd + 5.));
      if (h < .22) {
        float h2 = hash(vec3(c.yx, sd + 11.)), h3 = hash(vec3(c, sd + 17.));
        vec2 lo = vec2(.2 + 2. * h2, .2 + 2.5 * h3), hi = lo + (h < .14 ? vec2(.8 + 1.8 * h3, .7 + 1.5 * h2) : (h2 < .5 ? vec2(.14, 2.3) : vec2(2.8, .14)));
        tone *= 1. + (h < .14 ? (h3 < .55 ? -.16 : .14) : -.3) * band(l.x, w.x, lo.x, hi.x) * band(l.y, w.y, lo.y, hi.y) * far;
      }
    }
    // a lighter walkway to the plant, in straight runs
    float lane = floor(q.x / 14.);
    tone *= 1. + .16 * band(q.x - lane * 14., w.x, 6.6, 7.5) * step(.62, hash(vec3(lane, floor((q.y + 5. * r2) / 11.), sd + 23.)));
    // water stands in the low spots and leaves a dark stain with a pale rim
    float pond = smoothstep(.74, .97, stain.x) * seen, rim = smoothstep(.66, .76, stain.x) * (1. - smoothstep(.76, .84, stain.x)) * seen;
    tone *= 1.02 - .17 * pond + .03 * rim;
    // raked and scoured gravel; on membranes, streaks that run with the fall
#ifndef FAR
    if (px < .42) tone *= 1. + ((kind == 0 ? stain.x : runs(q.yx * vec2(.6, .2) + sd).x) - .5) * .2 * (1. - smoothstep(.25, kind == 0 ? .9 : .45, px));
#endif
    rough = mix(rough, .5, pond * .6);
    tone = 1. + (tone - 1.) * (1. + .7 * smoothstep(.3, .65, lum)); // the film curve flattens pale roofs
  } else if (kind == 3) { // sedum: clumps of green, yellow and rust with gravel strips for drainage
    float f = 1. - smoothstep(.3, .9, px);
    col *= mix(vec3(1.), vec3(1.55, .8, .65), smoothstep(.52, .68, mix(.5, noise(q * .55 + sd), 1. - smoothstep(.5, 1.3, px))));
    col *= mix(vec3(1.), vec3(1.2, 1.15, .7), smoothstep(.55, .7, mix(.5, noise(q * .3 - sd), 1. - smoothstep(1., 2.2, px))));
    tone *= 1. + (noise(q * 2.2) - .5) * .5 * (1. - smoothstep(.1, .25, px)) + (noise(q * .8) - .5) * .3 * f;
    float edge = max(pulse(q.x, w.x, 9., 0., .6), pulse(q.y, w.y, 13., 0., .6));
    col = mix(col * .97, vec3(lum * 1.7), edge);
  } else if (kind == 4) { // terrace: large slabs, dark joints between bays, a few planters
    vec2 g = q / .9, gw = w / .9;
    tone *= 1. + (noise(floor(g) + clamp((fract(g) - .5) / gw + .5, 0., .999)) - .5) * .18 * (1. - smoothstep(.2, .45, max(gw.x, gw.y)));
    tone *= 1.04 - .25 * max(pulse(q.x, w.x, 5.4, 0., .18), pulse(q.y, w.y, 4.5, 0., .18));
    vec2 c = floor(q / vec2(5.4, 4.5)), l = q - c * vec2(5.4, 4.5);
    if (hash(vec3(c, sd + 31.)) < .2) {
      float bed = band(l.x, w.x, .5, 3.4) * band(l.y, w.y, .5, 1.9) * (1. - smoothstep(.8, 1.8, px));
      col = mix(col, vec3(.06, .095, .03) * (.6 + .8 * mix(.5, noise(q * 3.), 1. - smoothstep(.08, .25, px))), bed);
    }
  } else if (kind == 5) { // pans running down the slope, raised seams, staggered cross joints, patina
    float pan = floor((q.x - .18) / .8);
    tone *= 1. + (hash(vec3(pan, sd, 6.)) - .5) * .16 * (1. - smoothstep(.15, .35, w.x));
    // sheet metal from different years still shows from far off
    tone *= 1. + (hash(vec3(floor(q.x / 3.2 + sd * .37), sd, 9.)) - .5) * .18 * (1. - smoothstep(.6, 1.8, w.x));
    tone *= 1.02 - .22 * pulse(q.x, w.x, 2.4, 0., .16) - .14 * pulse(q.y, w.y, 3.2, 0., .12);
    tone *= .995 + .35 * pulse(q.x - .18, w.x, .8, 0., .05) - .35 * pulse(q.x - .18, w.x, .8, .05, .1);
    tone *= 1. - .15 * pulse(q.y + 2.4 * hash(vec3(pan, sd, 8.)), w.y, 2.4, 0., .05);
    tone *= 1. + (noise(vec2(q.x * 2.1, q.y * .17) + sd) - .5) * .25 * (1. - smoothstep(.15, .35, px)) + (noise(q * .3 + sd) - .5) * .18 * (1. - smoothstep(.7, 1.6, px));
  } else { // shingles, cedar shakes; felt in metre-wide strips
    if (kind == 7) { float row = floor(q.y / .9); tone *= 1.01 - .3 * pulse(q.y, w.y, .9, 0., .05); tone *= 1. + (hash(vec3(row, sd, 3.)) - .5) * .1 * (1. - smoothstep(.27, .63, w.y)); }
    if (kind == 8) col = mix(col, lum * vec3(1.12, 1., .86), .6);
    // repairs: a square of newer shingles
    if (px < .4) {
      vec2 c = floor(q / 5.), l = q - c * 5.; float h = hash(vec3(c, sd + 5.)), h2 = fract(h * 97.);
      if (h < .07) tone *= 1. + (h2 < .7 ? -.2 : .16) * band(l.x, w.x, .6 + h2, 1.8 + 2. * h2) * band(l.y, w.y, .7, 1.26 + .84 * h2) * (1. - smoothstep(.2, .4, px));
    }
    // weather: grit washed down in streaks; black algae and moss on slopes that see no sun, more the older the house
    float north = smoothstep(.1, -.45, wn.z / max(1. - wn.y * .7, .05)), old = age < 4 ? 1. : age < 5 ? .55 : age < 6 ? .25 : 0.;
    if (seen > 0.) {
      float run = px < .6 ? mix(.5, runs(q * vec2(.6, .3) + sd).x, 1. - smoothstep(.3, .6, px)) : .5;
      tone *= 1. + (stain.x - .5) * .22 * seen - (.1 + .22 * north * old) * smoothstep(.5, .95, run);
      if (kind != 7) { float moss = smoothstep(.62, .85, stain.x + .25 * (run - .5)) * north * old * seen; col = mix(col, vec3(.075, .1, .028) * (.7 + .6 * run), moss * .8); }
    }
  }
  diffuseColor.rgb = col * tone;
`
