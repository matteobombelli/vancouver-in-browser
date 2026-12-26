/** GLSL for roofs, pasted into facade.ts. ROOF_LOOK (once a corner): what the roof is made of, by kind: 0 gravel, 1 torch-on, 2 single-ply, 3 sedum, 4 pavers, 5 standing seam, 6 shingles, 7 tar and felt, 8 cedar shakes. ROOF (every pixel): colour and roughness.
 *  Flat roofs are laid out on the downtown street grid (45 degrees off north; the shader has no per-building direction), sloped ones along their own contour. Lines, strips and patches are pictures (marked() in walls.ts): drawn in the shader they took Direct3D two seconds to build. */
export const ROOF_LOOK = /* glsl */`
void roofLook(int look, float sd, vec3 wn, vec3 place) {
  vec3 base = vBase.rgb; vec4 r = texelFetch(uWalls, ivec2(int(sd + .5), 30 * 18), 0); float r1 = r.x, r2 = r.y; bool sloped = wn.y < .96; int type = look / 10, age = look % 10; // as in wallLook()
  if (look > 99) { type = sloped && base.r < .4 ? 1 : 0; age = 1 + int(r2 * 5.99); }
  // nearly grey roofs in the data turn pink under the warm sun: take most of their tint out, at the same brightness
  float lum = dot(base, vec3(.2126, .7152, .0722)), mx = max(base.r, max(base.g, base.b)), sat = 1. - min(base.r, min(base.g, base.b)) / max(mx, 1e-3);
  bool warm = base.r > base.b * 1.25, teal = base.g > base.r * 1.2, sedum = !sloped && base.g > base.r * 1.08 && base.g > base.b * 1.7;
  base = mix(base, lum * mix(vec3(1.03, .995, .95), vec3(.98, 1.002, 1.025), smoothstep(.06, .3, lum)), .85 * (1. - smoothstep(.22, .45, sat)));
  int kind;
  if (sloped && type > 0) kind = teal || (age == 6 && r1 < .15) ? 5 : (age < 5 && r1 > .8 ? 8 : 6); // houses: asphalt shingles, some cedar, hardly any metal
  else if (sloped) kind = teal || (lum > .3 && r1 < .5) ? 5 : (lum < .3 && r1 < .75 ? 6 : 7);
  else if (sedum) kind = 3;
  else if (teal) kind = 5;
  else if (place.y < 32. && lum > .1 && lum < .45 && r1 > .84) kind = 4; // low roofs: podium terraces
  else if (lum > .34) kind = r1 < .75 ? 2 : 0;
  else if (lum > .11) kind = r1 < (warm ? .8 : .45) ? 0 : 1;
  else kind = 1;
  if (kind == 8) base = mix(base, lum * vec3(1.12, 1., .86), .6);
  vKind = vec4(-1 - kind, sd, (30 + kind) * 18, age < 4 ? 1. : age < 5 ? .55 : age < 6 ? .25 : 0.); vBase = vec4(base, 0.); vFace = vEave = vRow = vec4(0.);
  // the axes of the pattern: on a slope along the contour and up the slope (facade.ts makes the second from the first)
  vA = vec4(sloped ? normalize(vec2(-wn.z, wn.x)) : vec2(r2 < .5 ? .7071 : -.7071, -.7071), sloped ? wn.y : 1., 0.);
  vec3 U = vec3(-vA.y * vA.z, sqrt(max(1. - vA.z * vA.z, 0.)), vA.x * vA.z); if (!sloped) place = vec3(vAt.x, 0., -vAt.y); vAt = vec2(dot(place.xz, vA.xy), dot(place, U));
}
`
/** In: p, s = the two pictures at this pixel, blot, run, dirty = stains and how far they show. Out: col, rough */
export const ROOF = /* glsl */`
  int kind = -1 - style; float lum = dot(vBase.rgb, vec3(.2126, .7152, .0722)), tone = more.y * p.r * s.g; bool steep = kind > 5;
  if (kind == 3) col *= mix(vec3(1.), vec3(1.4, .92, .67), smoothstep(.55, .72, blot.x)); // clumps of green, yellow and rust with gravel strips for drainage
  col = mix(col, kind == 3 ? vec3(lum * 1.7) : vec3(.06, .095, .03) * (.6 + .8 * run), s.b * .5); // plants on terraces
  // raked and scoured gravel, patina, grit washed down in streaks
  tone *= 1. + dirty * dot(vec2(blot.x, run) - .5, kind == 0 ? vec2(.2, 0.) : steep ? vec2(.22, 0.) : kind == 3 ? vec2(.3, .4) : kind == 5 ? vec2(.18, .25) : vec2(0., .2));
  if (kind < 3) { // water stands in the low spots and leaves a dark stain with a pale rim
    vec2 rim = smoothstep(vec2(.66, .76), vec2(.76, .84), blot.xx); float pond = smoothstep(.74, .97, blot.x) * dirty;
    tone *= 1.02 - .17 * pond + .03 * rim.x * (1. - rim.y) * dirty; rough = mix(rough, .5, pond * .6);
    tone = 1. + (tone - 1.) * (1. + .7 * smoothstep(.3, .65, lum)); // the film curve flattens pale roofs
  } else if (steep) { // black algae and moss on slopes that see no sun, more the older the house
    vec3 wn = vec3(vA.y * U.y, vA.z, -vA.x * U.y); float north = smoothstep(.1, -.45, wn.z / max(1. - wn.y * .7, .05)) * vKind.w, moss = smoothstep(.62, .85, blot.x + .25 * (run - .5)) * north * dirty;
    tone *= 1. - (.1 + .22 * north) * smoothstep(.5, .95, run) * dirty; if (kind != 7) col = mix(col, vec3(.075, .1, .028) * (.7 + .6 * run), moss * .8);
  }
  col *= tone;
`
