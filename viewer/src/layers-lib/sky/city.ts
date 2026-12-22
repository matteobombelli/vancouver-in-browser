// What mirrors see (day.u.uDayCity): the real neighbours, drawn into a cube from the camera itself in a street, or from about 40 m up near it.
// A stand-in scene of its own, made of the coarsest tiles and one simple material that never reads the cube.
// One face a frame, only after moving 60 m (12 m in a street) or when the light has changed, then a 1 s fade from the old cube.
import { BufferAttribute, BufferGeometry, Color, CubeCamera, DoubleSide, HalfFloatType, InstancedMesh, LinearMipmapLinearFilter, Matrix4, Mesh, IcosahedronGeometry, PlaneGeometry, ShaderMaterial, SRGBColorSpace, Texture, Vector3, WebGLCubeRenderTarget, type Camera, type DirectionalLight, type HemisphereLight, type Object3D, type Scene } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { ORIGIN, type Ctx } from '../../core/types'
import { cityCube, day } from '../../core/day'
import { absent } from '../../core/files'
import { seen } from '../../core/tileset'
import { houseMesh } from '../houses'
import { bright } from './light'
import { offsets, parts, type Tile } from '../../core/parts'

const UP = 40, MOVE = 60, LOW = 25, STEP = 12, REACH = 1200, TREES = 500, CELL = 10

export function cityMirror(ctx: Ctx, scene: Scene, sun: DirectionalLight, hemi: HemisphereLight) {
  const { renderer } = ctx
  const u = {
    uSun: { value: new Vector3() }, uSunCol: { value: new Vector3() }, uSky: { value: new Vector3() }, uUnder: { value: new Vector3() },
    uTop: { value: new Vector3() }, uLow: { value: new Vector3() }, uNight: { value: 0 },
  }
  /** kind: 0 = vertex colour (linear), 1 = buildings, 2 = ground picture, 3 = water */
  const material = (kind: number, extra: Record<string, { value: unknown }> = {}) => new ShaderMaterial({
    defines: { KIND: kind }, uniforms: { ...u, ...extra }, side: DoubleSide,
    vertexShader: `varying vec3 vP, vN, vC; varying vec2 vUv; flat varying vec3 vKind;
#if KIND == 1
attribute vec4 _facade;
#endif
#ifdef HAS_COLOR
attribute vec3 color;
#endif
void main() {
  mat4 M = modelMatrix;
#ifdef USE_INSTANCING
  M = M * instanceMatrix;
#endif
  vec4 p = M * vec4(position, 1.); vP = p.xyz; vN = normalize(mat3(M) * normal); vUv = vec2(0.); vKind = vec3(0.);
#ifdef HAS_COLOR
  vC = color;
#else
  vC = vec3(.18);
#endif
#if KIND == 1
  vUv = uv; vKind = vec3(_facade.xy, _facade.w * .025);
#endif
  gl_Position = projectionMatrix * viewMatrix * p;
}`,
    fragmentShader: `uniform vec3 uTint, uSun, uSunCol, uSky, uUnder, uTop, uLow; uniform float uNight; varying vec3 vP, vN, vC; varying vec2 vUv; flat varying vec3 vKind;
#if KIND == 2
uniform sampler2D uMap; uniform vec3 uBox;
#endif
vec3 skyAt(vec3 d) { return mix(uLow, uTop, clamp(d.y * 1.4, 0., 1.)); }
void main() {
  vec3 n = normalize(vN), V = normalize(vP - cameraPosition), c = vC, glow = vec3(0.);
  float gloss = 0.;
#if KIND == 0
  c *= uTint;
#elif KIND == 1
  c = pow(vC, vec3(2.2));
  if (vKind.x > 0.) {
    float floorH = vKind.z > 2. ? vKind.z : 3.2, style = floor(vKind.y + .5);
    vec2 cell = vUv / vec2(3., floorH), f = abs(fract(cell) - .5);
    float soft = clamp(1.5 - max(fwidth(cell.x), fwidth(cell.y)) * 2., 0., 1.);
    float glass = style < 2.5 ? mix(.85, step(f.y, .42), soft) : mix(.35, step(f.x, .3) * step(f.y, .3), soft);
    gloss = glass * (style < 2.5 ? .35 : .15);
    if (style > 2.5) c = mix(c, vec3(.03, .045, .06), glass);
    float lit = step(fract(sin(dot(floor(cell) + floor(vP.xz / 40.), vec2(12.99, 78.23))) * 4375.85), .22);
    glow = vec3(.75, .5, .25) * uNight * mix(.12, lit * glass, soft);
  }
#elif KIND == 2
  c = texture2D(uMap, (vP.xz - uBox.xy) / uBox.z).rgb * uTint; c = mix(c, vec3(dot(c, vec3(.3, .6, .1))), .5); // lawns this coarse would run green into the road
#else
  c = vec3(.015, .04, .05); gloss = .5;
#endif
  vec3 col = c * (mix(uUnder, uSky, n.y * .5 + .5) + uSunCol * max(dot(n, uSun), 0.));
  col = mix(col, skyAt(reflect(V, n)) * (c * 2. + .15), gloss * (1. - .8 * uNight)) + glow;
#if KIND == 2 || KIND == 0
  col += c * uNight * vec3(.3, .2, .1); // street light, spread evenly
#endif
  gl_FragColor = vec4(mix(col, uLow, 1. - exp(-distance(vP, cameraPosition) * .00012)), 1.);
}`,
  })
  const tint = (kind: number, r: number, g: number, b: number, colour = true) => { const m = material(kind, { uTint: { value: new Vector3(r, g, b) } }); if (colour) (m.defines as any).HAS_COLOR = ''; return m }
  const houses = tint(1, 1, 1, 1), plain = tint(0, 1, 1, 1), hills = tint(0, .62, .8, .74), bare = tint(0, 1, 1, 1, false)

  // ---- what stands in it ----
  let loading = 0, dirty = false, fresh = false
  const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), ktx = new KTX2Loader().setTranscoderPath('/basis/').detectSupport(renderer)
  const job = (p: Promise<unknown>) => { loading++; p.catch(e => { if (!absent(e)) console.error('mirror city', e) }).finally(() => { loading--; dirty = fresh = true }) }
  // the view itself comes first: nothing is fetched for the panes while something in it still lacks its coarsest shape (`seen`)
  const add = (url: string, mat: (m: Mesh) => ShaderMaterial, then?: (m: Mesh) => void) => job(seen.then(() => gltf.loadAsync(url)).then(g => {
    g.scene.updateMatrixWorld(true)
    g.scene.traverse((o: Object3D) => { const m = o as Mesh; if (m.isMesh) { m.material = mat(m); then?.(m) } })
    scene.add(g.scene)
  }))
  const uris = (name: string, keep: (uri: string) => boolean, found: (uri: string) => void) => job(seen.then(() => fetch(`/tiles/${name}/tileset.json`)).then(r => r.json()).then(t => {
    const walk = (n: any) => { const uri = n.content?.uri; if (uri && keep(uri)) found(`/tiles/${name}/${uri}`); n.children?.forEach(walk) }
    walk(t.root)
  }))

  // highest roof in each 10 m square, to keep the viewpoint out of buildings
  const roofs = new Map<number, number>(), key = (i: number, j: number) => (i + 5000) * 10000 + j + 5000
  const a = new Vector3(), b = new Vector3(), c = new Vector3()
  /** Notes the roofs under a mesh, a few thousand triangles at a time, and into which squares. */
  async function survey(m: Mesh, mine = new Set<number>()) {
    const p = m.geometry.getAttribute('position'), ix = m.geometry.getIndex()!
    for (let t = 0; t < ix.count; t += 3) {
      if (t % 9000 === 8997) await new Promise(r => setTimeout(r))
      a.fromBufferAttribute(p, ix.getX(t)).applyMatrix4(m.matrixWorld); b.fromBufferAttribute(p, ix.getX(t + 1)).applyMatrix4(m.matrixWorld); c.fromBufferAttribute(p, ix.getX(t + 2)).applyMatrix4(m.matrixWorld)
      const top = Math.max(a.y, b.y, c.y)
      for (let i = Math.floor(Math.min(a.x, b.x, c.x) / CELL); i <= Math.floor(Math.max(a.x, b.x, c.x) / CELL); i++)
        for (let j = Math.floor(Math.min(a.z, b.z, c.z) / CELL); j <= Math.floor(Math.max(a.z, b.z, c.z) / CELL); j++) if (!(roofs.get(key(i, j))! >= top)) { roofs.set(key(i, j), top); mine.add(key(i, j)) }
    }
    return mine
  }
  // coarse buildings and ground come as the camera nears their 1.5 km tile, and go again behind it
  const far: { uri: string; x: number; z: number; run: (uri: string) => Promise<() => void>; drop?: () => void; busy?: boolean /* coming, or failed: not asked for again */ }[] = []
  const later = (name: string, run: (uri: string) => Promise<() => void>) => uris(name, uri => uri.startsWith('2/'), uri => {
    const [, e, n] = uri.match(/(\d+)_(\d+)\.glb/)!
    far.push({ uri, x: +e + 750 - ORIGIN.e, z: ORIGIN.n - +n - 750, run })
  })
  const meshes = (root: Object3D) => { const l: Mesh[] = []; root.updateMatrixWorld(true); root.traverse(o => { if ((o as Mesh).isMesh) l.push(o as Mesh) }); return l }
  // houses are kept apart from the coarse buildings, twenty bytes each (tiles built before that have them in the glb)
  const listed: Promise<Record<string, number>> = fetch('/tiles/buildings/index.json').then(r => r.json()).then(i => i.tiles ?? {}).catch(() => ({}))
  async function housesIn(e: string, n: string) {
    if (!(await listed)[`${e}_${n}`]) return
    const all = await fetch(`/tiles/buildings/b/${e}_${n}.bin`).then(r => r.arrayBuffer()), some = 250 * 20, parts: BufferGeometry[] = []
    for (let i = 0; i < all.byteLength; i += some) { parts.push(houseMesh(all.slice(i, i + some))); await new Promise(r => setTimeout(r)) } // a few milliseconds each
    const m = new Mesh(mergeGeometries(parts), houses); m.position.set(+e - ORIGIN.e, 0, ORIGIN.n - +n - 1500); return m
  }
  later('buildings', async uri => {
    const [, e, n] = uri.match(/(\d+)_(\d+)\.glb/)!, [{ scene: root }, homes] = await Promise.all([gltf.loadAsync(uri), housesIn(e, n).catch(() => undefined /* being built again */)]); if (homes) root.add(homes)
    const list = meshes(root), cells = new Set<number>()
    for (const m of list) { m.material = houses; await survey(m, cells) }
    scene.add(root); return () => { scene.remove(root); list.forEach(m => m.geometry.dispose()); cells.forEach(k => roofs.delete(k)) }
  })
  later('terrain', async uri => {
    const [, e, n] = uri.match(/(\d+)_(\d+)\.glb/)!, [{ scene: root }, map] = await Promise.all([gltf.loadAsync(uri), ktx.loadAsync(`/tiles/ground/2/${e}_${n}.ktx2`)]), list = meshes(root)
    map.colorSpace = SRGBColorSpace
    const m = material(2, { uMap: { value: map }, uBox: { value: new Vector3(+e - ORIGIN.e, ORIGIN.n - +n - 1500, 1500) }, uTint: { value: new Vector3(.55, .55, .57) } }) // mostly in the shade of the towers
    for (const o of list) o.material = m
    scene.add(root); return () => { scene.remove(root); list.forEach(o => o.geometry.dispose()); m.dispose(); map.dispose() }
  })
  const nearby3d = (uri: string, x: number, z: number, roofed: boolean) => far.push({ uri, x, z, run: async uri => {
    const { scene: root } = await gltf.loadAsync(uri), list = meshes(root), cells = new Set<number>()
    for (const m of list) { m.material = m.geometry.getAttribute('color') ? plain : bare; if (roofed) await survey(m, cells) }
    scene.add(root); return () => { scene.remove(root); list.forEach(m => m.geometry.dispose()); cells.forEach(k => roofs.delete(k)) }
  } })
  uris('bridges', uri => uri.startsWith('0/'), uri => { const [, e, n] = uri.match(/(\d+)_(\d+)\.glb/)!; nearby3d(uri, +e + 250 - ORIGIN.e, ORIGIN.n - +n - 250, false) })
  job(seen.then(() => gltf.loadAsync('/tiles/landmarks/far.glb')).then(async ({ scene: root }) => { for (const m of meshes(root)) { m.material = m.geometry.getAttribute('color') ? plain : bare; await survey(m) } scene.add(root) })) // all of them, coarse: the view has just fetched that file
  add('/tiles/backdrop/backdrop.glb', () => hills)
  const sea = new Mesh(new PlaneGeometry(60000, 60000).rotateX(-Math.PI / 2), tint(3, 1, 1, 1, false)); scene.add(sea)
  job(fetch('/tiles/water/index.json').then(r => r.json()).then(w => { sea.position.y = w.level }))

  // trees: one octahedron each, the ones within 500 m
  const cells = new Map<number, number[]>()
  const crown = new IcosahedronGeometry(1, 1)
  crown.setAttribute('color', new BufferAttribute(new Float32Array(crown.getAttribute('position').count * 3).map((_, i) => [.05, .095, .025][i % 3]), 3))
  let trees: InstancedMesh | undefined
  // x, y, z, height, radius by 250 m square, for the tiles near the camera only
  let nearby: Awaited<ReturnType<typeof parts>> | undefined
  const inTile = (t: Tile, k: number) => { const i = Math.floor(k / 10000) - 5000, j = k % 10000 - 5000; return i * 250 >= t.x && i * 250 < t.x + 1500 && j * 250 >= t.z && j * 250 < t.z + 1500 }
  job(seen.then(() => parts('trees', TREES + 300, h => ({
    *add(t: Tile, d: DataView) {
      const at = offsets(h)
      for (let p = 0, i = 1; p < d.byteLength; p += h.stride, i++) {
        const x = t.x + d.getUint16(p + at.x, true) * h.scale, y = d.getUint16(p + at.y, true) * h.scale - 10, z = t.z + d.getUint16(p + at.z, true) * h.scale
        const k = key(Math.floor(x / 250), Math.floor(z / 250))
        if (!cells.has(k)) cells.set(k, [])
        cells.get(k)!.push(x, y, z, d.getUint8(p + at.height) * .5, d.getUint8(p + at.radius) * .1)
        if (i % 2000 === 0) yield
      }
    },
    drop(t: Tile) { for (const k of cells.keys()) if (inTile(t, k)) cells.delete(k) },
  }))).then(p => { nearby = p; trees = new InstancedMesh(crown, plain, 6000); trees.count = 0; trees.frustumCulled = false; scene.add(trees) }))
  const matrix = new Matrix4()
  function plant(at: Vector3) {
    if (!trees) return
    let n = 0
    const i0 = Math.floor(at.x / 250), j0 = Math.floor(at.z / 250), r = Math.ceil(TREES / 250)
    for (let i = i0 - r; i <= i0 + r; i++) for (let j = j0 - r; j <= j0 + r; j++) {
      const t = cells.get(key(i, j)); if (!t) continue
      for (let k = 0; k < t.length && n < 6000; k += 5) {
        const dx = t[k] - at.x, dz = t[k + 2] - at.z
        if (dx * dx + dz * dz > TREES * TREES) continue
        const h = t[k + 3], w = t[k + 4]
        trees.setMatrixAt(n++, matrix.makeScale(w, h * .4, w).setPosition(t[k], t[k + 1] + h * .6, t[k + 2]))
      }
    }
    trees.count = n; trees.instanceMatrix.needsUpdate = true
  }

  /** The nearest spot to (x, z), at height y, with no roof around it. */
  function clear(x: number, z: number, y: number, out: Vector3) {
    let highest = y
    for (let r = 0; r <= 8; r++) for (let i = -r; i <= r; i++) for (let j = -r; j <= r; j++) {
      if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue
      const ci = Math.floor(x / CELL) + i, cj = Math.floor(z / CELL) + j
      let top = -1e9
      for (let k = -1; k <= 1; k++) for (let l = -1; l <= 1; l++) top = Math.max(top, roofs.get(key(ci + k, cj + l)) ?? -1e9)
      if (top < y - 3) return out.set((ci + .5) * CELL, y, (cj + .5) * CELL)
      highest = Math.max(highest, top)
    }
    return out.set(x, highest + 10, z)
  }

  // ---- drawing it ----
  const spare = new WebGLCubeRenderTarget(256, { type: HalfFloatType, generateMipmaps: true, minFilter: LinearMipmapLinearFilter })
  const camera = new CubeCamera(1, 60000, cityCube)
  let front = cityCube, back = spare
  camera.coordinateSystem = renderer.coordinateSystem; camera.updateCoordinateSystem()
  scene.add(camera)
  const anchor = new Vector3(1e9, 0, 0), sig = new Float32Array(16), drawn = new Float32Array(16).fill(-9), col = new Color()
  let face = -1, fading = false, ground = 30, low = false
  function signature() {
    const s = day.u
    sig.set([...s.uDaySun.value.toArray(), ...s.uDayTop.value.toArray(), ...s.uDayLow.value.toArray(), s.uDayNight.value])
    col.copy(sun.color).multiplyScalar(sun.intensity * .2).toArray(sig, 10)
    col.copy(hemi.color).multiplyScalar(hemi.intensity * .2).toArray(sig, 13)
  }
  /** Freeze the light for all six faces. */
  function light() {
    const s = day.u, top = s.uDayTop.value, low = s.uDayLow.value, k = bright(s.uDayNight.value)
    u.uSun.value.copy(s.uDaySun.value); u.uTop.value.copy(top).multiplyScalar(k); u.uLow.value.copy(low).multiplyScalar(k); u.uNight.value = s.uDayNight.value
    // as the standard materials would light it (hemisphere over pi, plus the sky's picture); less sun, since a city shades itself
    col.copy(sun.color).multiplyScalar(sun.intensity * .7 / Math.PI)
    u.uSunCol.value.set(col.r, col.g, col.b)
    col.copy(hemi.color).multiplyScalar(hemi.intensity / Math.PI); u.uSky.value.set(col.r, col.g, col.b).addScaledVector(top, .3).addScaledVector(low, .3)
    col.copy(hemi.groundColor).multiplyScalar(hemi.intensity / Math.PI); u.uUnder.value.set(col.r, col.g, col.b).addScaledVector(low, .12)
  }
  function drawFace(i: number) {
    const old = renderer.getRenderTarget()
    back.texture.generateMipmaps = i === 5 // the blurred levels once, after the last face
    renderer.setRenderTarget(back, i); renderer.render(scene, camera.children[i] as any)
    renderer.setRenderTarget(old)
  }

  return {
    busy: () => loading > 0 || !!nearby?.busy() || face >= 0 || fading || dirty,
    update(dt: number, eye: Vector3) {
      if (nearby?.update({ position: eye } as Camera)) dirty = true
      if (fading && (day.u.uDayCityMix.value = Math.min(day.u.uDayCityMix.value + dt, 1)) >= 1) { fading = false; return }
      if (face >= 0) {
        drawFace(face)
        if (++face < 6) return
        face = -1; fading = true
        day.u.uDayCityOld.value = front.texture; day.u.uDayCity.value = back.texture; day.u.uDayCityMix.value = 0
        day.u.uDayCityWas.value.copy(day.u.uDayCityAt.value); day.u.uDayCityAt.value.set(camera.position.x, camera.position.y, camera.position.z, low ? 28 : 160)
        ;[front, back] = [back, front]
        return
      }
      if (fading) return
      for (const t of far) {
        const d = Math.hypot(t.x - eye.x, t.z - eye.z)
        if (t.drop && d > REACH + 2500) { t.drop(); t.drop = undefined }
        else if (!t.drop && !t.busy && d < REACH + 750) { t.busy = true; job(t.run(t.uri).then(f => { t.drop = f; t.busy = false })) }
      }
      if (loading || nearby?.busy()) return
      // new things: have their shaders built in the background, so that the first face does not stall
      if (fresh) {
        const old = renderer.getRenderTarget(); renderer.setRenderTarget(back); fresh = false; loading++
        renderer.compileAsync(scene, camera.children[0] as any).catch(() => {}).finally(() => loading--); renderer.setRenderTarget(old)
        return
      }
      signature()
      ground = ctx.groundAt(eye.x, eye.z) ?? ground
      const near = eye.y - ground < LOW, moved = near !== low || Math.hypot(eye.x - anchor.x, eye.z - anchor.z) > (near ? STEP : MOVE)
      if (!moved && !dirty && !sig.some((x, i) => Math.abs(x - drawn[i]) > .03)) return
      // this frame only gets ready; the faces follow, one each
      dirty = false; drawn.set(sig); light(); anchor.copy(eye)
      if (low = near) camera.position.set(eye.x, Math.max(eye.y, ground + 2.5), eye.z); else clear(eye.x, eye.z, ground + UP, camera.position)
      camera.updateMatrixWorld(true)
      plant(camera.position)
      face = 0
    },
  }
}
