import { AdditiveBlending, BufferAttribute, BufferGeometry, Color, DoubleSide, DynamicDrawUsage, Euler, Frustum, InstancedBufferAttribute, InstancedMesh, Matrix4, MeshBasicMaterial, MeshStandardMaterial, PerspectiveCamera, PlaneGeometry, Quaternion, ShapeUtils, Sphere, Vector2, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
// Vehicles from pipeline/cars/pack.py. Every model stands on y = 0 with its front along -z, wheels at z = -/+ .31 length.
const NEAR = 120, FAR = 900, CELL = 100
const PAINT = 0, GLASS = 1, TRIM = 2, HEAD = 3, TAIL = 4, PLATE = 5, HUB = 6   // PAINT takes the instance colour, the rest their own
const HEX = [0xffffff, 0x141c22, 0x101112, 0xd9dcda, 0x5a0907, 0xdadcd6, 0x8d9195]
const PAINTS = { white: 0xdfe1e2, silver: 0x9da1a6, grey: 0x565a60, black: 0x101113, blue: 0x1b3d78, red: 0x981a16, green: 0x1f4a37, beige: 0xa39474 } as Record<string, number>
type P = [number, number, number]

/** Triangles gathered into one geometry; winding does not matter, the material is two-sided. */
function builder() {
  const pos: number[] = [], col: number[] = [], part: number[] = [], c = new Color()
  const tri = (a: P, b: P, d: P, k: number, hex = HEX[k]) => { pos.push(...a, ...b, ...d); c.set(hex); for (let i = 0; i < 3; i++) { col.push(c.r, c.g, c.b); part.push(k) } }
  const quad = (a: P, b: P, d: P, e: P, k: number, hex?: number) => { tri(a, b, d, k, hex); tri(a, d, e, k, hex) }
  const box = (k: number, x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, hex?: number) => {
    const p = (x: number, y: number, z: number): P => [x ? x1 : x0, y ? y1 : y0, z ? z1 : z0]
    quad(p(0, 0, 0), p(1, 0, 0), p(1, 1, 0), p(0, 1, 0), k, hex); quad(p(0, 0, 1), p(1, 0, 1), p(1, 1, 1), p(0, 1, 1), k, hex)
    quad(p(0, 0, 0), p(0, 0, 1), p(0, 1, 1), p(0, 1, 0), k, hex); quad(p(1, 0, 0), p(1, 0, 1), p(1, 1, 1), p(1, 1, 0), k, hex)
    quad(p(0, 1, 0), p(1, 1, 0), p(1, 1, 1), p(0, 1, 1), k, hex)
  }
  const wheel = (x: number, z: number, r: number, w: number, sides = 12) => {
    const s = Math.sign(x) || 1, at = (i: number, dx: number, rr: number): P => [x + dx, r + Math.sin(i / sides * 2 * Math.PI) * rr, z + Math.cos(i / sides * 2 * Math.PI) * rr]
    for (let i = 0; i < sides; i++) {
      quad(at(i, -w / 2, r), at(i + 1, -w / 2, r), at(i + 1, w / 2, r), at(i, w / 2, r), TRIM)
      tri([x + s * w / 2, r, z], at(i, s * w / 2, r), at(i + 1, s * w / 2, r), TRIM)
      tri([x + s * (w / 2 + .012), r, z], at(i, s * (w / 2 + .012), r * .62), at(i + 1, s * (w / 2 + .012), r * .62), HUB)
    }
  }
  const done = () => {
    const g = new BufferGeometry()
    g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3)); g.setAttribute('color', new BufferAttribute(new Float32Array(col), 3))
    g.setAttribute('aPart', new BufferAttribute(new Float32Array(part), 1)); g.computeVertexNormals()
    // the sides taper toward the ends: light them as one flat panel, or each triangle shows
    const n = g.attributes.normal
    for (let i = 0; i < n.count; i++) if (Math.abs(n.getX(i)) > .93) n.setXYZ(i, Math.sign(n.getX(i)), 0, 0)
    return g
  }
  return { tri, quad, box, wheel, done }
}

/** Side outline (z, y) of the body below the windows, extruded to width W with rounded corners in plan, wheel arches cut out. */
function hull(b: ReturnType<typeof builder>, L: number, W: number, z0: number, z1: number, top: [number, number][], arches: number[], r: number, sill: number) {
  const out: [number, number][] = [[z0 + .03, sill + .12]], dark: boolean[] = []
  for (const a of arches) {
    const ra = r + .07
    for (const [c, s] of [[-1, -1], [-.92, .4], [-.55, .84], [0, 1], [.55, .84], [.92, .4], [1, -1]]) { out.push([a + c * ra, s < 0 ? sill : r + s * ra]) }
  }
  out.push([z1 - .03, sill + .12])
  const under = out.length - 1
  out.push([z1, sill + .28], ...top, [z0, sill + .32])
  for (let i = 0; i < out.length; i++) dark.push(i < under)
  const half = (z: number, y: number) => W / 2 * (1 - .09 * Math.max(0, (Math.abs(z / L) - .36) / .14) ** 2) * (y < sill + .15 ? .96 : 1)
  const at = ([z, y]: [number, number], s: number): P => [s * half(z, y), y, z]
  for (let i = 0; i < out.length; i++) { const a = out[i], c = out[(i + 1) % out.length]; b.quad(at(a, -1), at(c, -1), at(c, 1), at(a, 1), dark[i] ? TRIM : PAINT) }
  for (const f of ShapeUtils.triangulateShape(out.map(p => new Vector2(...p)), [])) for (const s of [-1, 1]) b.tri(at(out[f[0]], s), at(out[f[1]], s), at(out[f[2]], s), PAINT)
}

/** The cabin: painted shell from the belt line to the roof with glass set just proud of it. Panes are [from, to] along its length. */
function cabin(b: ReturnType<typeof builder>, W: number, belt: number, H: number, ws: number, rf: number, rr: number, rb: number, panes: [number, number][], rear = true) {
  const hb = W / 2 * .96, hr = W / 2 * .8
  const front = (u: number, v: number, o = 0): P => [u * (hb + (hr - hb) * v), belt + (H - belt) * v + o * .5, ws + (rf - ws) * v - o]
  const back = (u: number, v: number, o = 0): P => [u * (hb + (hr - hb) * v), belt + (H - belt) * v + o * .5, rb + (rr - rb) * v + o]
  const side = (s: number, u: number, v: number, o = 0): P => [s * (hb + (hr - hb) * v + o), belt + (H - belt) * v, ws + (rb - ws) * u + (rf + (rr - rf) * u - ws - (rb - ws) * u) * v]
  b.quad(front(-1, 0), front(1, 0), front(1, 1), front(-1, 1), PAINT); b.quad(back(-1, 0), back(1, 0), back(1, 1), back(-1, 1), PAINT)
  b.quad(front(-1, 1), front(1, 1), back(1, 1), back(-1, 1), PAINT)
  b.quad(front(-.92, .05, .012), front(.92, .05, .012), front(.92, .9, .012), front(-.92, .9, .012), GLASS)
  if (rear) b.quad(back(-.9, .15, .012), back(.9, .15, .012), back(.9, .88, .012), back(-.9, .88, .012), GLASS)
  for (const s of [-1, 1]) {
    b.quad(side(s, 0, 0), side(s, 1, 0), side(s, 1, 1), side(s, 0, 1), PAINT)
    for (const [u0, u1] of panes) b.quad(side(s, u0, .07, .012), side(s, u1, .07, .012), side(s, u1, .86, .012), side(s, u0, .86, .012), GLASS)
  }
}

/** Lamps, plates, grille and mirrors. */
function trim(b: ReturnType<typeof builder>, L: number, W: number, head: number, tail: number, mirrorZ: number, mirrorY: number) {
  const f = -L / 2 - .006, r = L / 2 + .006
  const face = (k: number, z: number, x0: number, x1: number, y0: number, y1: number, hex?: number) => b.quad([x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z], k, hex)
  for (const s of [-1, 1]) {
    face(HEAD, f, s * W * .22, s * W * .42, head - .06, head + .05)
    face(TAIL, r, s * W * .28, s * W * .43, tail - .09, tail + .07)
    b.box(PAINT, s * (W / 2 + .03), s * (W / 2 + .2), mirrorY, mirrorY + .13, mirrorZ - .05, mirrorZ + .09)
  }
  face(TRIM, f, -W * .2, W * .2, head - .12, head + .04)
  face(PLATE, f - .004, -.16, .16, head - .26, head - .11); face(PLATE, r + .004, -.16, .16, tail - .27, tail - .12)
  face(TRIM, r, -W * .42, W * .42, .4, .5)
}

/** length, width, height; belt line; cabin foot/roof/roof/foot as fractions of the length */
const SHAPE: Record<string, { L: number; W: number; H: number; belt: number; cab: [number, number, number, number] }> = {
  hatchback: { L: 4.3, W: 1.8, H: 1.5, belt: .95, cab: [-.23, -.06, .37, .49] },
  sedan: { L: 4.8, W: 1.84, H: 1.45, belt: .95, cab: [-.2, -.04, .2, .34] },
  suv: { L: 4.7, W: 1.92, H: 1.74, belt: 1.08, cab: [-.23, -.1, .43, .49] },
  van: { L: 5.2, W: 2, H: 2.2, belt: 1.18, cab: [-.37, -.24, .485, .49] },
  pickup: { L: 5.6, W: 2, H: 1.92, belt: 1.18, cab: [-.25, -.14, .07, .09] },
  truck: { L: 7.5, W: 2.4, H: 3.2, belt: 1.55, cab: [-.5, -.48, .5, .5] },
  bus: { L: 12.2, W: 2.6, H: 3.15, belt: 1.25, cab: [-.5, -.49, .495, .5] },
  motorcycle: { L: 2.1, W: .8, H: 1.2, belt: .8, cab: [0, 0, 0, 0] },
}

function model(kind: string): BufferGeometry {
  const b = builder(), { L, W, H, belt, cab } = SHAPE[kind], [ws, rf, rr, rb] = cab.map(v => v * L), axle = .31 * L
  if (kind === 'motorcycle') {
    for (const z of [-.72, .72]) b.wheel(0, z, .31, .11)
    b.box(PAINT, -.16, .16, .62, .86, -.35, .08); b.box(TRIM, -.14, .14, .7, .82, .08, .62); b.box(PAINT, -.13, .13, .66, .76, .62, .9)
    b.box(TRIM, -.17, .17, .26, .6, -.3, .3); b.box(HUB, .17, .25, .28, .38, .1, .85); b.box(HUB, -.05, .05, .3, .95, -.62, -.52)
    b.box(TRIM, -.38, .38, .96, 1.02, -.52, -.46); b.box(PAINT, -.15, .15, .72, .98, -.66, -.44)
    b.box(HEAD, -.07, .07, .8, .91, -.69, -.66); b.box(TAIL, -.06, .06, .7, .75, .9, .93)
    return b.done()
  }
  const r = kind === 'bus' ? .5 : kind === 'truck' ? .48 : kind === 'pickup' || kind === 'suv' || kind === 'van' ? .37 : .33
  for (const z of [-axle, axle]) for (const s of [-1, 1]) b.wheel(s * (W / 2 - .15), z, r, kind === 'bus' || kind === 'truck' ? .3 : .22)
  const h = L / 2
  if (kind === 'bus') {
    hull(b, L, W, -h, h, [[h, 2.95], [h - .12, H], [-h + .15, H], [-h, 2.8]], [-axle, axle], r, .32)
    for (const s of [-1, 1]) {
      const x = s * (W / 2 + .008), side = (k: number, z0: number, z1: number, y0: number, y1: number, hex?: number, dx = 0) => b.quad([x + s * dx, y0, z0], [x + s * dx, y0, z1], [x + s * dx, y1, z1], [x + s * dx, y1, z0], k, hex)
      side(GLASS, -h + .5, h - .7, 1.35, 2.55)
      for (let z = -h + 1.9; z < h - 1; z += 1.45) side(TRIM, z, z + .09, 1.35, 2.55, undefined, .006)
      side(PLATE, -h + .06, -axle - .6, .62, .95, 0x123f8f, .004); side(PLATE, -axle + .6, axle - .6, .62, .95, 0x123f8f, .004); side(PLATE, axle + .6, h - .06, .62, .95, 0x123f8f, .004)
      side(PLATE, -h + .5, h - .5, 1.06, 1.18, 0xe3b21a, .004)
    }
    for (const z of [-h + .85, .3]) { b.quad([W / 2 + .02, .45, z], [W / 2 + .02, .45, z + 1], [W / 2 + .02, 2.55, z + 1], [W / 2 + .02, 2.55, z], GLASS)   // kerb-side doors
      for (const dz of [0, .48, .95]) b.box(PLATE, W / 2 + .02, W / 2 + .035, .45, 2.55, z + dz, z + dz + .05) }
    b.quad([-1.18, 1.15, -h - .006], [1.18, 1.15, -h - .006], [1.18, 2.6, -h - .006], [-1.18, 2.6, -h - .006], GLASS)
    b.quad([-1.05, 1.7, h + .006], [1.05, 1.7, h + .006], [1.05, 2.55, h + .006], [-1.05, 2.55, h + .006], GLASS)
    b.box(TRIM, -.8, .8, 2.66, 2.88, -h - .012, -h); b.box(PLATE, -.9, .9, H, H + .18, -1.2, 2.6)
    trim(b, L, W, .75, .95, -h + .2, 1.9)
  } else if (kind === 'truck') {
    const end = -.22 * L
    hull(b, L, W * .95, -h, end, [[end, 1.55], [-h + .02, 1.55], [-h, 1.3]], [-axle], r, .5)
    cabin(b, W * .95, 1.55, 2.55, -h + .02, -h + .2, end - .06, end - .02, [[.08, .62]], false)
    b.box(PAINT, -W / 2, W / 2, 1.05, H, end + .08, h)
    b.box(TRIM, -W * .36, W * .36, .55, 1.04, end, h - .3)
    trim(b, L, W * .95, .95, 1.2, -h + .35, 1.7)
  } else {
    const nose = kind === 'pickup' ? 1.02 : kind === 'van' ? .98 : kind === 'suv' ? .94 : .8, tail = kind === 'sedan' ? belt + .04 : belt
    hull(b, L, W, -h, h, [[h - .02, tail], [rb, belt], [ws, belt], [-h + .1, nose], [-h, nose - .14]], [-axle, axle], r, kind === 'suv' || kind === 'pickup' || kind === 'van' ? .32 : .22)
    const panes: Record<string, [number, number][]> = { hatchback: [[.08, .47], [.52, .9]], sedan: [[.08, .47], [.52, .9]], suv: [[.06, .36], [.4, .68], [.72, .94]], van: [[.04, .25]], pickup: [[.08, .5], [.56, .9]] }
    cabin(b, W, belt, H, ws, rf, rr, rb, panes[kind], kind !== 'van')
    if (kind === 'pickup') b.quad([-W * .4, belt + .006, rb + .12], [W * .4, belt + .006, rb + .12], [W * .4, belt + .006, h - .16], [-W * .4, belt + .006, h - .16], TRIM)
    trim(b, L, W, nose - .2, tail - .14, ws + .12, belt + .02)
  }
  return b.done()
}

/** The distant vehicle: one shape for all kinds, stretched in the vertex shader. y codes: 0 bottom, 1 belt, 2 roof; z codes: 0 nose .. 5 tail. */
function farModel(): BufferGeometry {
  const b = builder()
  const p = (x: number, y: number, z: number): P => [x, y, z]
  for (const s of [-1, 1]) {
    b.quad(p(s, 0, 0), p(s, 0, 5), p(s, 1, 5), p(s, 1, 0), PAINT)
    b.quad(p(s * .96, 1, 1), p(s * .96, 1, 4), p(s * .8, 2, 3), p(s * .8, 2, 2), GLASS)
    for (const z of [0, 4]) b.quad(p(s * 1.02, -1, z + .15), p(s * 1.02, -1, z + .85), p(s * 1.02, .4, z + .85), p(s * 1.02, .4, z + .15), TRIM)
    b.quad(p(s * .5, .6, -.01), p(s * .85, .6, -.01), p(s * .85, .85, -.01), p(s * .5, .85, -.01), HEAD)
    b.quad(p(s * .55, .65, 5.01), p(s * .9, .65, 5.01), p(s * .9, .9, 5.01), p(s * .55, .9, 5.01), TAIL)
  }
  for (const z of [0, 5]) b.quad(p(-1, 0, z), p(1, 0, z), p(1, 1, z), p(-1, 1, z), PAINT)
  b.quad(p(-1, 1, 0), p(1, 1, 0), p(1, 1, 5), p(-1, 1, 5), PAINT)
  b.quad(p(-.96, 1, 1), p(.96, 1, 1), p(.8, 2, 2), p(-.8, 2, 2), GLASS); b.quad(p(-.96, 1, 4), p(.96, 1, 4), p(.8, 2, 3), p(-.8, 2, 3), GLASS)
  b.quad(p(-.8, 2, 2), p(.8, 2, 2), p(.8, 2, 3), p(-.8, 2, 3), PAINT)
  return b.done()
}

const FADE = `transformed *= 1. - smoothstep(${FAR - 150}., ${FAR}., distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz));`
function material(far: boolean) {
  const m = new MeshStandardMaterial({ vertexColors: true, roughness: .35, metalness: .15, side: DoubleSide })
  m.onBeforeCompile = s => {
    s.vertexShader = `attribute float aPart, aLit; varying float vPart, vLit;${far ? ' attribute vec4 aDim, aCab;' : ''}\n` + s.vertexShader
      .replace('#include <color_vertex>', '#include <color_vertex>\nif (aPart > .5) vColor.rgb = color; vPart = aPart; vLit = aLit;')
      .replace('#include <begin_vertex>', far ? `#include <begin_vertex>
{ float belt = abs(aDim.z), zi = position.z, L = aDim.w;
  float z = zi < 1. ? mix(-.5, aCab.x, zi) : zi < 2. ? mix(aCab.x, aCab.y, zi - 1.) : zi < 3. ? mix(aCab.y, aCab.z, zi - 2.) : zi < 4. ? mix(aCab.z, aCab.w, zi - 3.) : mix(aCab.w, .5, zi - 4.);
  if (aPart > 1.5 && aPart < 2.5) z = (zi < 2. ? -.31 : .31) + (fract(zi) - .5) * .17;
  if (zi > 4.99) z = .5 + (zi - 5.) * .002; if (zi < 0.) z = -.502;
  float y = position.y < 0. ? 0. : position.y < 1. ? mix(.28, belt, position.y) : mix(belt, aDim.y, position.y - 1.);
  transformed = vec3(position.x * aDim.x * .5, y, z * L);
  if (aDim.z < 0. && aPart > .5 && aPart < 1.5) vColor.rgb = instanceColor.rgb; }
${FADE}` : `#include <begin_vertex>\n${FADE}`)
    s.fragmentShader = 'varying float vPart, vLit;\n' + s.fragmentShader
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
float isGlass = step(.5, vPart) * step(vPart, 1.5), isPaint = step(vPart, .5);
roughnessFactor = isGlass > .5 ? .06 : isPaint > .5 ? .32 : .75;`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
{ vec3 wn = inverseTransformDirection(normal, viewMatrix), wv = normalize(vDay - cameraPosition);
  float fres = pow(1. - clamp(dot(-wv, wn), 0., 1.), 4.);
  totalEmissiveRadiance += mirror(reflect(wv, wn), isGlass > .5 ? .05 : .3) * (isGlass * (.12 + .7 * fres) + isPaint * (.025 + .25 * fres)) * (1. - .85 * uDayNight);
  float on = step(.5, vLit) * uDayNight;
  if (vPart > 2.5 && vPart < 3.5) totalEmissiveRadiance += vec3(1., .9, .7) * 4. * on;
  if (vPart > 3.5 && vPart < 4.5) totalEmissiveRadiance += vec3(1., .04, .02) * 3. * on; }`)
  }
  m.customProgramCacheKey = () => 'cars' + far
  return share(m)
}

/** Soft dark patch under each vehicle, drawn out away from the sun as far as its height throws it. */
function shadowMaterial() {
  const m = new MeshBasicMaterial({ color: 0x000000, transparent: true, depthWrite: false })
  m.onBeforeCompile = s => {
    s.uniforms.uDaySun = day.u.uDaySun; s.uniforms.uDayNight = day.u.uDayNight
    s.vertexShader = 'uniform vec3 uDaySun; uniform float uDayNight; varying vec2 vQ; varying float vFade;\n' + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
{ vec3 a = instanceMatrix[0].xyz, c = instanceMatrix[2].xyz;
  vec2 cast_ = -uDaySun.xz / max(uDaySun.y, .35) * length(instanceMatrix[1].xyz) * .5 * (1. - uDayNight);
  vec2 local = vec2(dot(a.xz, cast_) / dot(a, a), dot(c.xz, cast_) / dot(c, c));
  vQ = position.xz * 2.;
  if (dot(position.xz, local) > 0.) transformed.xz += local * min(1., 2.5 * dot(position.xz, local) / length(local));
  vFade = 1. - smoothstep(350., 500., distance(cameraPosition, instanceMatrix[3].xyz)); }`)
    s.fragmentShader = 'varying vec2 vQ; varying float vFade;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `#include <opaque_fragment>
{ vec2 q = max(abs(vQ) - vec2(.45, .62), 0.) / vec2(.55, .38); gl_FragColor.a = .62 * vFade * (1. - smoothstep(0., 1., length(q))); }`)
  }
  return m
}
function poolMaterial() {
  const m = new MeshBasicMaterial({ color: 0xffdca8, transparent: true, depthWrite: false, blending: AdditiveBlending })
  m.onBeforeCompile = s => {
    s.vertexShader = 'varying vec2 vQ;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvQ = position.xz * 2.;')
    s.fragmentShader = 'varying vec2 vQ;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `#include <opaque_fragment>
{ float t = .5 - .5 * vQ.y; gl_FragColor.a = .26 * max(0., 1. - pow(vQ.x / (1. - .55 * t), 2.)) * smoothstep(1., .65, vQ.y) * smoothstep(-1., .7, vQ.y); }`)
  }
  return m
}

interface Car { kind: number; x: number; y: number; z: number; lit: number; colour: Color; near: Float32Array; far: Float32Array; shadow: Float32Array; pool?: Float32Array; dim: number[]; cab: number[] }

const make: LayerFactory = async ctx => {
  const head = await (await fetch('/tiles/cars/cars.json')).json()
  const d = new DataView(await (await fetch('/tiles/cars/' + head.file)).arrayBuffer())
  const off: Record<string, number> = Object.fromEntries(head.fields.map((f: [string, string, number]) => [f[0], f[2]]))
  const u = head.units, kinds: string[] = u.kind
  const cells = new Map<string, Car[]>(), m = new Matrix4(), e = new Euler(0, 0, 0, 'YXZ'), q = new Quaternion(), v = new Vector3(), s = new Vector3()
  for (let i = 0; i < head.count; i++) {
    const o = i * head.stride, at = (k: string, a: number) => head.origin[a] + head.scale * d.getInt32(o + off[k], true), byte = (k: string) => d.getUint8(o + off[k])
    const x = at('x', 0), y = at('y', 1), z = at('z', 2), name = kinds[byte('kind')], shape = SHAPE[name]
    const L = byte('length') * u.length, H = byte('height') * u.height, flags = byte('flags')
    e.set(d.getInt8(o + off.pitch) * u.tilt, -d.getUint16(o + off.heading, true) / 65536 * 2 * Math.PI, -d.getInt8(o + off.roll) * u.tilt); q.setFromEuler(e)
    const mat = (sx: number, sy: number, sz: number, fwd = 0, up = 0) => new Float32Array(m.compose(v.set(0, up, -fwd).applyQuaternion(q).add(s.set(x, y, z)), q, new Vector3(sx, sy, sz)).elements)
    const moving = flags & u.flags.moving ? 1 : 0, moto = name === 'motorcycle'
    const car: Car = {
      kind: byte('kind'), x, y, z, lit: moving, colour: new Color(PAINTS[u.colour[byte('colour')]]),
      near: mat(1, H / shape.H, L / shape.L), far: mat(1, 1, 1), shadow: mat(shape.W * (moto ? .8 : 1.3), H, L * 1.2, 0, .045),
      pool: moving ? mat(3.6, 1, 8, L / 2 + 4.2, .06) : undefined,
      dim: [shape.W, H, name === 'truck' ? -shape.belt : shape.belt, L], cab: name === 'bus' ? [-.49, -.485, .49, .495] : name === 'truck' ? [-.49, -.47, .49, .5] : shape.cab,
    }
    const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`; let list = cells.get(key); if (!list) cells.set(key, list = [])
    list.push(car)
  }
  const inst = (g: BufferGeometry, mat: MeshStandardMaterial | MeshBasicMaterial, n: number) => {
    const mesh = new InstancedMesh(g, mat, Math.max(1, n)); mesh.instanceMatrix.setUsage(DynamicDrawUsage)
    mesh.count = 0; mesh.visible = false; mesh.frustumCulled = false; ctx.scene.add(mesh); return mesh
  }
  const attr = (g: BufferGeometry, name: string, n: number, size: number) => { const a = new InstancedBufferAttribute(new Float32Array(n * size), size); a.setUsage(DynamicDrawUsage); g.setAttribute(name, a); return a }
  const all = [...cells.values()].flat(), nearMat = material(false)
  const near = kinds.map((name, k) => {
    const n = Math.max(1, all.filter(c => c.kind === k).length), g = model(name), lit = attr(g, 'aLit', n, 1), mesh = inst(g, nearMat, n)
    mesh.setColorAt(0, new Color()); return { mesh, lit }
  })
  const fg = farModel(), far = { lit: attr(fg, 'aLit', all.length, 1), dim: attr(fg, 'aDim', all.length, 4), cab: attr(fg, 'aCab', all.length, 4), mesh: inst(fg, material(true), all.length) }
  far.mesh.setColorAt(0, new Color())
  const flat = new PlaneGeometry(1, 1).rotateX(-Math.PI / 2)
  const shadows = inst(flat, shadowMaterial(), all.length), pools = inst(flat, poolMaterial(), all.filter(c => c.pool).length)
  shadows.renderOrder = 1; pools.renderOrder = 2

  const frustum = new Frustum(), sphere = new Sphere(), vp = new Matrix4(), lastP = new Vector3(1e9, 0, 0), lastQ = new Quaternion()
  let lastFov = 0, lastNight = false
  return {
    name: 'cars',
    update(_dt, camera) {
      const cam = camera as PerspectiveCamera, p = cam.position, night = day.u.uDayNight.value > .3, lens = cam.fov * cam.aspect
      if (p.distanceTo(lastP) < 3 && Math.abs(cam.quaternion.dot(lastQ)) > .9995 && lens === lastFov && night === lastNight) return   // refill only when the view has moved
      lastP.copy(p); lastQ.copy(cam.quaternion); lastFov = lens; lastNight = night
      frustum.setFromProjectionMatrix(vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse), cam.coordinateSystem, cam.reversedDepth)
      for (const k of near) k.mesh.count = 0
      far.mesh.count = shadows.count = pools.count = 0
      const span = Math.ceil(FAR / CELL), ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL)
      // 25 m of slack, so turning a little before the next refill shows nothing missing
      for (let a = -span; a <= span; a++) for (let b = -span; b <= span; b++) {
        const list = cells.get(`${ci + a},${cj + b}`); if (!list) continue
        sphere.center.set((ci + a + .5) * CELL, list[0].y, (cj + b + .5) * CELL); sphere.radius = CELL * .75 + 40
        if (!frustum.intersectsSphere(sphere)) continue
        for (const c of list) {
          sphere.center.set(c.x, c.y + 1, c.z); sphere.radius = 25
          const dist = p.distanceTo(sphere.center); if (dist > FAR || !frustum.intersectsSphere(sphere)) continue
          if (dist < NEAR) {
            const k = near[c.kind], i = k.mesh.count++
            k.mesh.instanceMatrix.array.set(c.near, i * 16); c.colour.toArray(k.mesh.instanceColor!.array, i * 3); k.lit.array[i] = c.lit
          } else if (kinds[c.kind] !== 'motorcycle') {
            const i = far.mesh.count++
            far.mesh.instanceMatrix.array.set(c.far, i * 16); c.colour.toArray(far.mesh.instanceColor!.array, i * 3); far.lit.array[i] = c.lit
            far.dim.array.set(c.dim, i * 4); far.cab.array.set(c.cab, i * 4)
          }
          if (dist < 500) shadows.instanceMatrix.array.set(c.shadow, shadows.count++ * 16)
          if (night && c.pool && dist < 300) pools.instanceMatrix.array.set(c.pool, pools.count++ * 16)
        }
      }
      const send = (mesh: InstancedMesh, ...more: InstancedBufferAttribute[]) => {
        mesh.visible = mesh.count > 0
        for (const a of [mesh.instanceMatrix, mesh.instanceColor, ...more]) if (a) { a.clearUpdateRanges(); a.addUpdateRange(0, Math.max(1, mesh.count) * a.itemSize); a.needsUpdate = true }
      }
      for (const k of near) send(k.mesh, k.lit)
      send(far.mesh, far.lit, far.dim, far.cab); send(shadows); send(pools)
    },
  }
}
export default make
