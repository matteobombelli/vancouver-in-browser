import { MeshStandardMaterial } from 'three'
import { share } from '../core/day'
import { COVER, iron } from './covers'
import { openDoors, ROOMS, SPECKLE } from './interiors/state'
// One program for all the small things on houses: signs, awnings, doors, steps and their lettering (layers/shops.ts), balconies with their rails and what stands on them (layers/balconies.ts), roof units (layers/rooftops.ts), manholes and patches (layers/covers.ts).
// As fourteen materials of their own they were as many programs, each a third of a second to build in Firefox. What they are is a uniform (a real branch), so every one still has a material.
export const WHAT = { sign: 0, awning: 1, door: 2, other: 3, slab: 4, thing: 5, text: 6, rail: 7, unit: 8, cover: 9 }
export const RANGE = { value: 1 } // of shops, from the quality settings
export const RAIL = 1.07 // m, how high the rail of a balcony is
/** Shops: stretch to the instance's size, hide the parts not asked for, shrink away in the distance. */
export const STRETCH = /* glsl */`
{ int part = int(aInfo.z);
  transformed += aFrac * iSize;
  if (part >= 0 && (int(iExtra.x) >> part & 1) == 0) transformed = vec3(0.);
  float far = distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz), reach = uRange * (uWhat == ${WHAT.sign} ? clamp(max(iSize.x, iSize.y) * 220., 110., uReach) : uReach);
  transformed *= 1. - smoothstep(reach * .8, reach, far); }`
export const PARS = 'uniform float uRange, uReach; uniform int uWhat; attribute vec3 aFrac, iSize; attribute vec4 aInfo; attribute vec2 iExtra;\n'
/** Between the two halves: few numbers, each used for several things. Letters: vQ place in the quad, vNum number and digits, vRect place in the atlas; rails: vQ metres along and up, vRect as iRect; covers: see COVER */
const VARY = /* glsl */`varying vec3 vOne, vTwo; varying vec2 vQ, vNum; varying vec4 vRect;
#define vGone vOne.x /* share that is not there */
#define vGlow vOne.y
#define vLit vOne.z
#define vRough vTwo.x
#define vStripe vTwo.y /* stripes of an awning; -1: none */
`
const PLACE = /* glsl */`
vOne = vec3(0.); vTwo = vec3(.85, -1., 0.); vQ = vNum = vec2(0.); vRect = iRect;
if (uWhat < ${WHAT.slab}) { ${STRETCH}
  // a door gives way to the real one where layers/interiors.ts has a room open
  if (uWhat == ${WHAT.door}) { for (int i = 0; i < ${ROOMS}; i++) { vec3 e = abs(uOpen[i].xyz - instanceMatrix[3].xyz); if (e.x < .35 && e.z < .35 && e.y < .7) vGone = mod(uOpen[i].w, 2.); } if (vGone > .999) transformed = vec3(0.); }
  vGlow = aInfo.y; vRough = aInfo.w; if (uWhat != ${WHAT.awning}) vLit = iExtra.y * aInfo.x; else if (iExtra.y > 0.) vStripe = (position.x + aFrac.x * iSize.x) / .5;
} else if (uWhat == ${WHAT.text}) {
  float far = distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz), reach = uRange * (iSize.y > .5 ? 600. : 350.);
  vQ = vec2(.5 + position.x, .5 - position.y); transformed.xy *= iSize.xy; vNum = iNum; vLit = iExtra.y; vRough = .55;
  float shown = smoothstep(1.3, 2.4, iSize.y * uAtlas.y / (far * uPx)) * (1. - smoothstep(reach * .85, reach, far));
  if (iNum.y > 0.) for (int i = 0; i < ${ROOMS}; i++) { vec3 e = abs(uOpen[i].xyz - instanceMatrix[3].xyz); if (uOpen[i].w > 2.5 && e.x < .35 && e.z < .35 && e.y < 3.2) shown = 0.; }
  transformed *= step(.001, shown); vGone = 1. - shown;
} else if (uWhat == ${WHAT.cover}) {
  mat4 at = modelMatrix * instanceMatrix; vOne = normalize(at[0].xyz); vTwo = normalize(at[2].xyz); vNum = iNum; vQ = position.xz * iNum;
} else if (uWhat == ${WHAT.unit}) { // shrinks into its own foot (aInfo.xyz) toward its draw distance
  if (aInfo.w > 0.) transformed = mix(transformed, aInfo.xyz, smoothstep(aInfo.w * .75, aInfo.w, distance(cameraPosition, (modelMatrix * vec4(aInfo.xyz, 1.)).xyz))); vRough = .68;
} else { // a balcony's depth shrinks back into the wall towards its reach, so nothing pops
  if (turned) { if (normal.x != 0.) transformed.xz = vec2(-transformed.x, .98 - transformed.z); else transformed.xy = vec2(-transformed.x, 0.); }
  if (uWhat == ${WHAT.rail}) { // iRect: type, 1 left side + 2 right side, seed, shade; aInfo.x: 0 front, 1 left, 2 right
    float w = length(instanceMatrix[0].xyz), d = length(instanceMatrix[2].xyz), side = aInfo.x; vQ = vec2(side == 0. ? (position.x + .5) * w : position.z * d, position.y); vRough = iRect.x < 1.5 ? .08 : .5; // metres along the rail, above the slab
    if (side == 0.) transformed.z -= .03 / d; else transformed.x -= sign(position.x) * .03 / w;
    if (side > 0. && (int(iRect.y) & int(side)) == 0) transformed = vec3(0.);
  }
  float f = 1. - smoothstep(uReach * .8, uReach, distance(cameraPosition, instanceMatrix[3].xyz)); transformed.z = mix(-.25, transformed.z, f); transformed.y *= step(.001, f);
}`
const PAINT = /* glsl */`
if (uWhat == ${WHAT.text}) {
  vec2 size = vec2(textureSize(uText, 0)), at = vRect.xy + vQ * vRect.zw, dx = dFdx(vQ), dy = dFdy(vQ), k = vRect.zw;
  if (vNum.y > 0.) { // a house number, digit by digit from the strip in row 0
    float n = floor(min(vQ.x, .999) * vNum.y), digit = mod(floor(vNum.x / pow(10., vNum.y - 1. - n) + .001), 10.), cell = floor(uAtlas.z * uAtlas.x + .5);
    at = vec2((digit + fract(vQ.x * vNum.y)) * cell, vQ.y * uAtlas.x); k = vec2(vNum.y * cell, uAtlas.x);
  }
  float d = textureGrad(uText, at / size, dx * k / size, dy * k / size).r, w = clamp(length(vec2(dFdx(d), dFdy(d))) * .75, .02, .45);
  diffuseColor.a = smoothstep(.47 - w, .47 + w, d) * (1. - vGone); if (diffuseColor.a < .03) discard;
} else if (uWhat == ${WHAT.rail}) {
  float type = floor(vRect.x + .5), shade = .85 + .25 * vRect.w / 255.; vec2 fw = max(fwidth(vQ), vec2(.003));
  float far = smoothstep(.04, .5, fw.x); // far off the rail reads as one band
  // the top rail, the shade under a coping, the lower rail; the posts of glass panels or pickets every 12 cm
  vec4 e = clamp((min(vec4(vQ.y + .5 * fw.y), vec4(${RAIL.toFixed(2)}, ${(RAIL - .06).toFixed(2)}, .13, 9.)) - max(vec4(vQ.y - .5 * fw.y), vec4(${(RAIL - .06).toFixed(2)}, ${(RAIL - .11).toFixed(2)}, .08, 8.))) / fw.y, 0., 1.);
  float pitch = type < 1.5 ? 1.3 : .12, thick = type < 1.5 ? .045 : .028, m = mod(vQ.x, pitch), bar = clamp((min(m + .5 * fw.x, thick) - max(m - .5 * fw.x, 0.)) / fw.x, 0., 1.);
  vec3 metal = fract(floor(vRect.z + .5) * .37) < .5 ? vec3(.32, .34, .35) : vec3(.06, .065, .07), c; float a;
  if (type < 1.5) { // glass panels, posts, a thin top rail
    float solid = max(e.x, mix(bar, thick / pitch, far)); bool clear = type < .5;
    c = mix((clear ? vec3(.27, .38, .39) : vec3(.07, .14, .16)) * shade, metal, solid); a = mix(mix(clear ? .3 : .6, clear ? .55 : .75, far), 1., solid);
  } else if (type < 2.5) {
    float solid = max(max(e.x, e.z), mix(bar, .23, smoothstep(.025, .06, fw.x)) * step(.08, vQ.y)); c = metal * 1.4; a = mix(solid, max(solid, .4), far);
  } else { c = vec3(.5, .48, .44) * shade * (1. + .18 * e.x - .3 * e.y); a = 1.; } // concrete parapet with a coping
  if (a < .02) discard; diffuseColor = vec4(c, a);
} else if (uWhat == ${WHAT.cover}) {
  diffuseColor = cvPaint(); if (diffuseColor.a < .01) discard;
} else {
  if (speckle(gl_FragCoord.xy) < vGone) discard;
  float w = fwidth(vStripe); if (vStripe > -.9) diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.72, .68, .58), mix(smoothstep(.5 - w, .5 + w, abs(fract(vStripe) - .5) * 2.), .5, smoothstep(.3, .7, w)));
}`

/** reach: metres from which on it is gone. Read are, of shops: aFrac, aInfo, color, iSize, iExtra, iCol, of letters: iSize, iExtra, iCol, iRect, iNum; of balconies: iCol, of their rails: aInfo.x, iRect; of roof units: color, aInfo; of covers: iRect, iNum. All need a normal and instances. more: uniforms of letters */
export function fittingMaterial(what: number, reach: number, more?: { uText: { value: unknown }; uPx: { value: number }; uAtlas: { value: number[] /* height of a row, of a capital, width of a digit in rows */ } }) {
  const shop = what < WHAT.slab, m = new MeshStandardMaterial({ vertexColors: true, polygonOffset: shop, polygonOffsetFactor: -1, polygonOffsetUnits: -2 })
  if (what === WHAT.text) { m.polygonOffset = true; m.polygonOffsetFactor = -2; m.polygonOffsetUnits = -4 }
  if (what === WHAT.rail) m.transparent = true
  if (what === WHAT.unit) m.metalness = .12
  // three builds another program for letters because of this flag. Any true value gives that program, but only `true` itself turns the thing on: so the solid ones can share it
  m.alphaToCoverage = what === WHAT.text || what === WHAT.cover || 1 as unknown as boolean
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, { uRange: RANGE, uReach: { value: reach }, uWhat: { value: what }, uOpen: openDoors, uText: { value: null }, uPx: { value: 1 }, uAtlas: { value: [1, 1, 1] }, uIron: { value: iron } }, more)
    s.vertexShader = PARS + `uniform float uPx; uniform vec3 uAtlas; uniform vec4 uOpen[${ROOMS}]; attribute vec3 iCol; attribute vec4 iRect; attribute vec2 iNum; ${VARY}` + s.vertexShader
      // a slab turns its side or its bottom round when the eye is on its other side
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
bool turned = false; if (uWhat < ${WHAT.slab}) objectNormal = normalize(vec3(objectNormal.x, objectNormal.y * max(iSize.z, .01), objectNormal.z * max(iSize.y, .01)));
else if (uWhat == ${WHAT.slab}) { vec3 toEye = cameraPosition - instanceMatrix[3].xyz; turned = normal.x != 0. && dot(toEye, instanceMatrix[0].xyz) < 0. || normal.y != 0. && toEye.y > 0.; if (turned) objectNormal = -objectNormal; }`)
      .replace('#include <color_vertex>', `#include <color_vertex>\nvColor.rgb = uWhat < ${WHAT.slab} ? mix(color.rgb, color.rgb * iCol, aInfo.x) : uWhat == ${WHAT.unit} ? color.rgb : iCol;`)
      .replace('#include <begin_vertex>', '#include <begin_vertex>' + PLACE)
    s.fragmentShader = `uniform int uWhat; uniform sampler2D uText; uniform vec3 uAtlas; ${VARY}${SPECKLE}\n` + s.fragmentShader
      .replace('#include <clipping_planes_pars_fragment>', '#include <clipping_planes_pars_fragment>' + COVER)
      .replace('#include <color_fragment>', '#include <color_fragment>' + PAINT)
      .replace('#include <roughnessmap_fragment>', `float roughnessFactor = uWhat == ${WHAT.cover} ? cvRough : vRough;`)
      .replace('#include <metalnessmap_fragment>', `float metalnessFactor = uWhat == ${WHAT.cover} ? cvMetal : metalness;`)
      .replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>\nif (uWhat == ${WHAT.unit}) normal = normalize(cross(dFdx(vViewPosition), dFdy(vViewPosition)));`) // as three's flatShading
      .replace('#include <normal_fragment_maps>', `if (uWhat == ${WHAT.cover}) normal = normalize(normal - mat3(viewMatrix) * (vOne * cvSlope.x + vTwo * cvSlope.y));`)
      // by night: lobbies and door lights give off warm light, box signs and letters their own colour
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>\ntotalEmissiveRadiance += (vec3(.85, .55, .28) * vGlow * .5 + diffuseColor.rgb * vLit) * (uWhat == ${WHAT.cover} ? 0. : uDayNight);`)
  }
  m.customProgramCacheKey = () => 'fittings'
  return share(m)
}
