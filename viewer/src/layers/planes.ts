import { AdditiveBlending, BackSide, BatchedMesh, BufferAttribute, BufferGeometry, CircleGeometry, Color, CustomBlending, DoubleSide, DynamicDrawUsage, Euler, Frustum, InstancedMesh, Matrix4, type Mesh, MeshStandardMaterial, OneFactor, Points, Quaternion, ShaderMaterial, Sphere, Vector2, Vector3, Vector4, ZeroFactor } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
import { offsets, parts, type Tile } from '../core/parts'
import { quality } from '../core/quality'
import { streamTiles } from '../core/tileset'
// The airport (pipeline/airport): aircraft, apron vehicles and floodlight masts; runway and taxiway lights; paint, light piers and fences.
const FAR = 9000, NEAR = 420, GEAR = 650, MAST = 2600, SLOTS = 1800 // metres; most things drawn at once
const PLANES = 6 // the first so many kinds have a near and a far model
/** Paint schemes, all invented: colour, and how it is laid out (0 fin; 1 swept over the tail; 2 belly; 3 tinted all over; 4 stripe along the windows; 5 all over, white fin). */
const LOOKS: [number, number][] = [[0x16305e, 1], [0x0d7c86, 0], [0x9c2531, 4], [0x1d6b45, 0], [0xd5641c, 1], [0xc3c9cf, 0], [0x1c4fa0, 3], [0x5a3480, 0], [0xc79a2e, 2], [0x3b4148, 1], [0x182a4a, 4], [0x6e1f2c, 4], [0xe0a81e, 4], [0x2a6fb0, 2]]
/** Per kind: height of the body's axis, its radius, half its length. */
const AXIS = [[3.75, 1.98, 18.8], [5.35, 2.95, 31.4], [2.42, 1.35, 16.4], [1.95, 1.24, 10.4], [1.62, .76, 7.1], [2.35, .78, 6.4]]
const mirrored = 'inverseTransformDirection(reflect(normalize(-vViewPosition), normal), viewMatrix)'

function bodies() {
  const m = new MeshStandardMaterial({ vertexColors: true, roughness: .5 })
  m.onBeforeCompile = s => {
    // which part of which kind in which scheme is settled per corner; per pixel only the edges of the paint are left. vAt: place on the body in shares of its radius and length; vHow: 1 paint, 2 glass; the scheme with an edge; the share of the colour without one
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
varying vec2 vAt; flat varying vec3 vLook, vHow, vLit;
const vec3 AXIS[${PLANES}] = vec3[${PLANES}](${AXIS.map(a => `vec3(${a.map(x => x.toFixed(2)).join()})`).join()});`)
      .replace('#include <color_vertex>', /* glsl */`vColor = vec4(color.rgb, 1.);
  { float part = floor(color.a * 255. + .5); vec4 look = getBatchingColor(getIndirectIndex(gl_DrawID)); int k = int(look.a / 16.), code = int(mod(look.a, 16.)); vec3 a = AXIS[min(k, ${PLANES - 1})];
    vAt = vec2((position.y - a.x) / a.y, position.z / a.z); vLook = look.rgb; bool glass = part > 3.5 && part < 4.5; vHow = vec3(glass ? 2. : 0., 0., 0.);
    if (k < ${PLANES} && part > .5 && part < 3.5) vHow = vec3(1., part < 1.5 && (code == 1 || code == 2 || code == 4) ? float(code) : 0., part < 1.5 ? (code == 3 ? .22 : code == 5 ? 1. : 0.) : part < 2.5 ? (code == 5 ? 0. : 1.) : (code == 1 || code == 3 ? 1. : 0.));
    vLit = glass ? vec3(1., .82, .56) * step(.45, fract(look.r * 57. + look.g * 91. + float(k) * .37)) * .55 : part > 4.5 ? color.rgb * 4. : vec3(0.); }`)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed = (batchingMatrix * vec4(transformed, 1.)).xyz;')
      .replace('#include <project_vertex>', '#undef USE_BATCHING\n#include <project_vertex>') // from here on the place is the world's
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vAt; flat varying vec3 vLook, vHow, vLit;')
      .replace('#include <color_fragment>', /* glsl */`{ float up = vAt.x, z = vAt.y, e = fwidth(up) + .001, t = z + up * .10 - .42 - .1 * up * up, w = fwidth(t) + 1e-5;
    diffuseColor.rgb = mix(vColor.rgb, vLook, vHow.y == 0. ? vHow.z : vHow.y == 1. ? RAMP(-w, w, t) : vHow.y == 2. ? RAMP(e - .42, -e - .42, up) : RAMP(-e, e, up) * RAMP(.17 + e, .17 - e, up) * RAMP(-.96, -.9, z)); }`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vHow.x > 1.5 ? .12 : vHow.x > .5 ? .34 : roughness;')
      .replace('#include <emissivemap_fragment>', /* glsl */`#include <emissivemap_fragment>
  if (vHow.x > .5) { float f = pow(1. - max(dot(normal, normalize(vViewPosition)), 0.), 5.); vec3 k = vHow.x > 1.5 ? vec3(.15, .08, .8) : vec3(.45, .035, .35); totalEmissiveRadiance += mirror(${mirrored}, k.x) * (k.y + k.z * f); }
  // floodlit from the masts; some cabins have their lights on
  totalEmissiveRadiance += uDayNight * (diffuseColor.rgb * vec3(1., .95, .86) * (.2 + .16 * inverseTransformDirection(normal, viewMatrix).y) + vLit);`)
  }
  m.customProgramCacheKey = () => 'planes'; return share(m)
}
/** Things that lie on the ground are pulled a little towards the eye, by a share of the distance: the ground is drawn coarser far off. */
const lift = (s: { vertexShader: string }, k: string) => { s.vertexShader = s.vertexShader.replace('#include <logdepthbuf_vertex>', `mvPosition.xyz *= ${k}; gl_Position = projectionMatrix * mvPosition;\n#include <logdepthbuf_vertex>`) }
/** One program for all four, told apart by a number: each built on its own took as long again. */
function field(size: { value: number }): Record<string, MeshStandardMaterial> {
  const make = (kind: number, o = {}) => {
    const m = new MeshStandardMaterial({ vertexColors: true, roughness: .85, transparent: true, depthWrite: false, side: DoubleSide, ...o })
    m.onBeforeCompile = s => { s.uniforms.uPixel = size; s.uniforms.uKind = { value: kind }; s.vertexShader = 'uniform int uKind;\n' + s.vertexShader; lift(s, '(uKind > 2 ? 1. : .9992)')
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uPixel; uniform int uKind;').replace('#include <color_fragment>', /* glsl */`diffuseColor.rgb = vColor.rgb; float dist = length(vViewPosition);
  if (uKind == 0) { // paint. alpha of the colour = width of the stroke in cm: narrower than a pixel, it fades
    diffuseColor.a = min(1., vColor.a * 2.55 / (dist * uPixel)) * .93;
    if (dist < 90.) { vec3 t; vec4 s = surfFree(SURF_ASPHALT_OLD, vDay.xz, dFdx(vDay.xz), dFdy(vDay.xz), t); diffuseColor.a *= mix(1., RAMP(.35, .75, s.x), .5 - .5 * RAMP(50., 90., dist)); }
  } else if (uKind == 1) diffuseColor.a = vColor.a * .6 * (.8 + .2 * sin(vDay.x * 3.1 + vDay.z * 17.)); // soft
  else if (uKind == 2) { // wire
    vec2 h = vec2(vDay.x + vDay.z) * 6. + vec2(6., -6.) * vDay.y, d = abs(fract(h) - .5), f = fwidth(h), l = clamp((d - .44 + f) / (.02 + f), 0., 1.);
    diffuseColor.a = mix(.13, .75 * max(l.x, l.y), 1. - RAMP(.25, .6, max(f.x, f.y))) * (1. - RAMP(350., 700., dist)); }`) }
    m.customProgramCacheKey = () => 'airport'; return share(m)
  }
  // solid is not see-through: the kind of blending that changes nothing keeps it in the same program, which asks only whether the way of blending is the usual one
  return {
    paint: make(0), soft: make(1, { polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }), wire: make(2),
    solid: make(3, { roughness: .7, depthWrite: true, transparent: false, blending: CustomBlending, blendSrc: OneFactor, blendDst: ZeroFactor, shadowSide: BackSide }),
  }
}
/** Lights as points: never smaller than about 1.5 pixels, so they do not flicker far off. */
function lamps(size: { value: number }) {
  return new ShaderMaterial({ transparent: true, depthWrite: false, blending: AdditiveBlending, uniforms: { uNight: day.u.uDayNight, uTime: day.u.uDayTime, uPixel: size }, vertexShader: /* glsl */`
    attribute vec2 kind; uniform float uNight, uTime, uPixel; varying vec3 vC;
    void main() {
      int k = int(kind.x + .5); vec4 mv = modelViewMatrix * vec4(position, 1.); float d = length(mv.xyz), a = kind.y / 256. * 6.2831853; vec3 eye = normalize(cameraPosition - (modelMatrix * vec4(position, 1.)).xyz);
      float face = dot(eye.xz, vec2(-sin(a), cos(a))); // > 0: seen by a pilot who is landing
      vec3 c = vec3(1., .93, .78); float r = .22, power = 1.;
      if (k == 2) c = face > 0. ? vec3(.1, 1., .35) : vec3(1., .07, .04); else if (k == 3) { c = vec3(.06, .2, 1.); r = .16; } else if (k == 4) { c = vec3(.12, 1., .4); r = .1; power = .6; }
      else if (k == 5) { r = .34; power = face > .15 ? 1.6 : .15; } else if (k == 6) { c = vec3(1., .6, .08); power = .5 + .5 * sin(uTime * 5. + position.x); } else if (k == 7) { r = 1.1; power = 1.5; c = vec3(1., .95, .86); }
      else if (k == 8) { c = fract(position.x * .13) > .5 ? vec3(1.) : vec3(1., .08, .04); r = .3; power = face > .1 ? 1.4 : 0.; } else if (k == 9) { c = vec3(1., .06, .04); r = .1; } else if (k == 1) { r = .1; power = .7; }
      float px = r * 5. / (d * uPixel), least = 2.; vC = c * power * uNight * 1.4 * min(1., px * px / (least * least) + .35 * exp(-d / 5000.)) * exp(-d / 14000.);
      gl_PointSize = clamp(px, least, 40.); mv.xyz *= .9985; gl_Position = uNight * power < .02 ? vec4(2., 2., 2., 1.) : projectionMatrix * mv;
    }`, fragmentShader: 'varying vec3 vC; void main() { vec2 p = gl_PointCoord * 2. - 1.; float r = dot(p, p); if (r > 1.) discard; gl_FragColor = vec4(vC * (exp(-r * 5.) + .8 * smoothstep(.12, .02, r)), 1.); }' })
}
interface Thing { kind: number; at: Matrix4; x: number; y: number; z: number; look: Vector4; r: number; tall: number }
const make: LayerFactory = async ctx => {
  const pixel = { value: .001 }, screen = new Vector2(), paint = field(pixel)
  const ground = streamTiles(ctx, 'airfield', mesh => { const n = (mesh.material as MeshStandardMaterial).name; mesh.renderOrder = { paint: 2, soft: 3, wire: 4 }[n] ?? 0; mesh.castShadow = n === 'solid'; mesh.receiveShadow = true; return paint[n] ?? paint.solid }); ground.tiles.group.name = 'airfield'
  const tiles = new Map<string, Thing[]>(), m = new Matrix4(), q = new Quaternion(), e = new Euler(), v = new Vector3(), s = new Vector3(), c = new Color()
  const [{ scene }, things] = await Promise.all([new GLTFLoader().loadAsync('/tiles/planes/models.glb'), parts('planes', FAR + 300, head => {
    const o = offsets(head), U = head.unit, V = head.up
    return {
      *add(t: Tile, d: DataView) {
        const list: Thing[] = []
        for (let i = 0, k = 0; i < d.byteLength; i += head.stride) {
          const kind = d.getUint8(i + o.kind), x = t.x + d.getUint16(i + o.x, true) / U, y = d.getUint16(i + o.y, true) / V - 10, z = t.z + d.getUint16(i + o.z, true) / U, long = d.getUint8(i + o.long) / 100, wide = d.getUint8(i + o.wide) / 100, look = d.getUint8(i + o.look) % LOOKS.length
          const name = head.kinds[kind], up = name === 'mast' ? long : kind < PLANES ? Math.sqrt(Math.min(long, 1.05) * Math.min(wide, 1.05)) : 1 // a shorter aircraft of the same sort is also a little lower
          e.set(0, -d.getUint16(i + o.head, true) / 65536 * 2 * Math.PI, 0); const at = new Matrix4().compose(v.set(x, y, z), q.setFromEuler(e), s.set(kind < PLANES ? wide : 1, up, kind < PLANES ? long : 1)); c.set(LOOKS[look][0])
          list.push({ kind, at, x, y, z, look: new Vector4(c.r, c.g, c.b, LOOKS[look][1] + 16 * kind), r: kind < PLANES ? FAR : name === 'mast' ? MAST : GEAR, tall: name === 'mast' ? 20 * up : 0 })
          if (++k % 300 === 0) yield
        }
        tiles.set(t.name, list)
      },
      drop(t: Tile) { tiles.delete(t.name) },
    }
  })])
  const names: string[] = things.head.kinds, shape = (n: string) => { const g = (scene.getObjectByName(n) as Mesh).geometry; return g }, geos = names.map((n, k) => k < PLANES ? [shape(n + '_near'), shape(n + '_far')] : [shape(n)]), all = geos.flat()
  const batch = new BatchedMesh(SLOTS, all.reduce((n, g) => n + g.attributes.position.count, 0), all.reduce((n, g) => n + g.index!.count, 0), bodies()); batch.name = 'planes'; batch.sortObjects = false; batch.frustumCulled = false; batch.perObjectFrustumCulled = false; batch.castShadow = batch.receiveShadow = true; batch.visible = false
  const ids = geos.map(l => l.map(g => batch.addGeometry(g))); for (let i = 0; i < SLOTS; i++) { batch.addInstance(ids[0][1]); batch.setColorAt(i, new Vector4()); batch.setVisibleAt(i, false) }
  ctx.scene.add(batch)
  // light of the masts on the apron
  const pool = new InstancedMesh(new CircleGeometry(1, 28).rotateX(-Math.PI / 2), new ShaderMaterial({ transparent: true, depthWrite: false, blending: AdditiveBlending, uniforms: { uNight: day.u.uDayNight }, vertexShader: 'varying vec2 vP; varying float vD; void main() { vP = position.xz; vec4 mv = modelViewMatrix * instanceMatrix * vec4(position, 1.); vD = length(mv.xyz); mv.xyz *= .9988; gl_Position = projectionMatrix * mv; }',
    fragmentShader: 'uniform float uNight; varying vec2 vP; varying float vD; void main() { float r = 1. - dot(vP, vP); gl_FragColor = vec4(vec3(.105, .098, .085) * r * r * uNight * exp(-vD / 9000.), 1.); }' }), 260)
  pool.instanceMatrix.setUsage(DynamicDrawUsage); pool.count = 0; pool.visible = false; pool.frustumCulled = false; pool.renderOrder = 1; ctx.scene.add(pool)
  const glow = lamps(pixel), lit = new Map<string, Points>()
  const lights = await parts('airlights', FAR + 300, head => {
    const o = offsets(head)
    return {
      *add(t: Tile, d: DataView) {
        const n = d.byteLength / head.stride, pos = new Float32Array(n * 3), kind = new Float32Array(n * 2)
        for (let i = 0; i < n; i++) { const b = i * head.stride; pos.set([d.getUint16(b + o.x, true) / head.unit, d.getUint16(b + o.y, true) / head.up - 10, d.getUint16(b + o.z, true) / head.unit], i * 3); kind.set([d.getUint8(b + o.kind), d.getUint8(b + o.head)], i * 2); if (i % 800 === 799) yield }
        const g = new BufferGeometry().setAttribute('position', new BufferAttribute(pos, 3)).setAttribute('kind', new BufferAttribute(kind, 2)); g.boundingSphere = new Sphere(new Vector3(750, 5, 750), 1100); const p = new Points(g, glow); p.position.set(t.x, 0, t.z); p.renderOrder = 6; p.name = 'airlights'; ctx.scene.add(p); lit.set(t.name, p)
      },
      drop(t: Tile) { const p = lit.get(t.name); if (p) { p.removeFromParent(); p.geometry.dispose(); lit.delete(t.name) } },
    }
  })
  const last = new Vector3(1e9, 0, 0), turned = new Quaternion(), view = new Frustum(), ball = new Sphere(); let used = 0
  const chosen: { d: number; t: Thing }[] = []
  return { name: 'planes', busy: () => ground.busy() || things.busy() || lights.busy(), update(_dt, camera) {
    ground.update(); ctx.renderer.getSize(screen); pixel.value = 2 * Math.tan(ctx.camera.fov * Math.PI / 360) / screen.y
    const night = day.u.uDayNight.value > .01; for (const p of lit.values()) p.visible = night; lights.update(camera); pool.visible = night && pool.count > 0
    const p = camera.position, changed = things.update(camera), moved = p.distanceTo(last); if (!changed && moved < 4 && Math.abs(camera.quaternion.dot(turned)) > .9998) return
    last.copy(p); turned.copy(camera.quaternion); chosen.length = 0; pool.count = 0; const reach = quality.range; view.setFromProjectionMatrix(m.multiplyMatrices(ctx.camera.projectionMatrix, ctx.camera.matrixWorldInverse), ctx.camera.coordinateSystem, ctx.camera.reversedDepth)
    for (const l of tiles.values()) for (const t of l) {
      const d = Math.hypot(t.x - p.x, t.y - p.y, t.z - p.z); if (d > t.r * (t.r === GEAR ? reach : 1)) continue
      ball.center.set(t.x, t.y + t.tall / 2, t.z); ball.radius = t.kind < PLANES ? 60 : 40; if (d > 300 && !view.intersectsSphere(ball)) continue
      chosen.push({ d, t })
      if (t.tall && pool.count < 260) pool.setMatrixAt(pool.count++, m.makeScale(t.tall * 2.1, 1, t.tall * 2.1).setPosition(t.x, t.y + .08, t.z))
    }
    pool.instanceMatrix.needsUpdate = true; if (chosen.length > SLOTS) { chosen.sort((a, b) => a.d - b.d); chosen.length = SLOTS }
    const before = used; used = 0
    for (const { d, t } of chosen) {
      const i = used++, r = t.r * (t.r === GEAR ? reach : 1), k = Math.min(1, (r - d) / (r * .22)) // the smaller things shrink away before they are gone
      batch.setGeometryIdAt(i, ids[t.kind][t.kind < PLANES && d > NEAR * reach ? 1 : 0]); batch.setMatrixAt(i, k < 1 && t.r !== FAR ? m.copy(t.at).scale(s.setScalar(k)) : t.at); batch.setColorAt(i, t.look); batch.setVisibleAt(i, true)
    }
    for (let i = used; i < before; i++) batch.setVisibleAt(i, false)
    batch.visible = used > 0; if (changed || moved > 40) day.shadows++
  } }
}
export default make
