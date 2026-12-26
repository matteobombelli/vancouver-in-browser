import { BackSide, BatchedMesh, Box3, BufferAttribute, BufferGeometry, DoubleSide, Mesh, MeshStandardMaterial, Vector3, type Object3D } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { shared } from '../core/files'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
import { SURFACES } from '../core/surfaces'
import { hidden, watch } from '../core/hidden'
import { still } from '../core/bundle'
import { quality } from '../core/quality'
/** A part whose material is named after a kind in core/surfaces.ts ('cast', 'granite', 'cedar') has that surface close up. These names of older models mean something else there. 'metal' is ribbed sheet only if its metalness is under .3. */
const KINDS = Object.keys(SURFACES), OLD: Record<string, string> = { masonry: 'stone', terracotta: 'stone', wall: 'stucco', plaster: 'stucco', tile: '', red: 'metal', blue: 'metal' }
const kindOf = (m: MeshStandardMaterial) => { const n = m.name === 'wall' && m.metalness > .1 ? 'metal' : OLD[m.name] ?? m.name; return n === 'metal' && m.metalness >= .3 ? 0 : KINDS.indexOf(n) + 1 }
/** One material for all landmarks. aSurf: roughness, metalness, 1 = glass with rooms behind it, kind of surface (0 = plain); aGlow: square root of a quarter of its own light. */
function material() {
  const m = new MeshStandardMaterial({ vertexColors: true, side: DoubleSide, shadowSide: BackSide }) // many models have thin walls with one face only: parapets, fences, the spillway of Cleveland Dam
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 aSurf; attribute vec3 aGlow; varying vec3 vSurf, vGlow; flat varying int vKind;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvSurf = aSurf.xyz; vKind = int(aSurf.w * 255. + .5); vGlow = aGlow * aGlow * 4.;')
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vSurf, vGlow; flat varying int vKind; vec3 lBump = vec3(0.); float lRough;')
      .replace('#include <color_fragment>', /* glsl */`#include <color_fragment>
  lRough = vSurf.x;
  { vec2 kx = dFdx(vDay.xz), ky = dFdy(vDay.xz); float hx = dFdx(vDay.y), hy = dFdy(vDay.y), near = 1. - smoothstep(70., 120., distance(cameraPosition, vDay));
    if (vKind > 0 && near > 0.) { // metres along the wall and up it; on level ground, along the axes
      vec3 N = inverseTransformDirection(normalize(vNormal), viewMatrix), U = vec3(1., 0., 0.), V = vec3(0., 0., 1.), t; vec2 m = vDay.xz, dx = kx, dy = ky;
      bool rock = vKind == SURF_ROCK + 1 || vKind == SURF_ROCK_MOSSY + 1;
      if (abs(N.y) < .7 && rock) { bool e = abs(N.x) > abs(N.z); U = e ? vec3(0., 0., 1.) : vec3(1., 0., 0.); V = vec3(0., 1., 0.); m = vec2(e ? vDay.z : vDay.x, vDay.y); dx = vec2(e ? kx.y : kx.x, hx); dy = vec2(e ? ky.y : ky.x, hy); } // the same for neighbouring facets
      else if (abs(N.y) < .7) { U = normalize(vec3(-N.z, 0., N.x)); V = vec3(0., 1., 0.); m = vec2(dot(m, U.xz), vDay.y); dx = vec2(dot(kx, U.xz), hx); dy = vec2(dot(ky, U.xz), hy); }
      float moss = 0., turn = rock ? surfTurned(m) : 0.; vec4 s; // moss where rain stays
      if (vKind == SURF_ROCK + 1) { vec2 e = vec2(.35, .5); moss = smoothstep(.5, .85, wear(vDay.xz * .8 + vDay.y * e, kx * .8 + hx * e, ky * .8 + hy * e).x + .5 * N.y); }
      for (int i = 0; i < 2; i++) { float a = i == 0 ? 1. : moss; if (a > 0.) { vec3 g; vec4 o = surfFree(i == 0 ? vKind - 1 : SURF_ROCK_MOSSY, m, dx, dy, turn, g); s = mix(s, o, a); t = mix(t, i == 0 ? g : g * vec3(.8, 1.05, .45), a); } } // a loop: each call written out is built again
      diffuseColor.rgb *= mix(vec3(1.), t, near); lBump = -(U * s.y + V * s.z) * .7 * near; lRough = mix(lRough, s.w, near * .7);
    } }`)
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal + mat3(viewMatrix) * lBump);')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = lRough;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = vSurf.y;')
      .replace('#include <emissivemap_fragment>', /* glsl */`#include <emissivemap_fragment>
  totalEmissiveRadiance += vGlow * mix(.04, 1., uDayNight); // lights are for the night
  if (uDayNight > .01 && vSurf.z > .5) { // rooms of 3.2 x 3.4 m behind the glass, every third one lit
    vec3 across = inverseTransformDirection(normalize(vNormal), viewMatrix);
    if (abs(across.y) < .5) {
      float turn = floor(atan(across.z, across.x) * 10.18592 + .5) / 10.18592; vec2 n = vec2(cos(turn), sin(turn)); // whole steps, or rooms slide about on round walls
      vec3 room = vec3(dot(vDay.xz, vec2(-n.y, n.x)) / 3.2, vDay.y / 3.4, floor(dot(vDay.xz, n) / 4.));
      vec2 px = fwidth(room.xy); vec3 q = fract(vec3(floor(room.xy), room.z) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); float h = fract((q.x + q.y) * q.z);
      float on = mix(step(.66, h) * (.55 + .45 * fract(h * 57.)), .27, smoothstep(.4, 1.2, max(px.x, px.y)));
      totalEmissiveRadiance += mix(vec3(1., .72, .4), vec3(1., .9, .74), fract(h * 91.)) * on * .5 * uDayNight;
    }
  }`)
  }
  m.customProgramCacheKey = () => 'landmarks'
  return share(m)
}
/** All parts of one landmark, in world space, as one geometry. */
function join(parts: Mesh[]) {
  let nv = 0, ni = 0; for (const m of parts) { nv += m.geometry.attributes.position.count; ni += m.geometry.index!.count }
  const pos = new Float32Array(nv * 3), nor = new Int8Array(nv * 4), col = new Uint8Array(nv * 4), surf = new Uint8Array(nv * 4), glow = new Uint8Array(nv * 4), index = new Uint32Array(ni), v = new Vector3(); let k = 0, t = 0
  for (const m of parts) {
    const g = m.geometry, p = g.attributes.position, n = g.attributes.normal, c = g.attributes.color, S = g.attributes._surf, G = g.attributes._glow, own = m.material as MeshStandardMaterial, e = own.emissive, bright = own.emissiveIntensity
    const s = [own.roughness, own.metalness, own.roughness < .25 && own.metalness > .2 && !e.getHex() ? 1 : 0].map(x => x * 255), l = [e.r, e.g, e.b].map(x => Math.min(Math.sqrt(x * bright / 4), 1) * 255), kind = S ? 0 : kindOf(own)
    for (let i = 0; i < g.index!.count; i++) index[t++] = g.index!.getX(i) + k
    for (let i = 0; i < p.count; i++, k++) {
      v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld).toArray(pos, k * 3); v.fromBufferAttribute(n, i)
      nor.set([v.x * 127, v.y * 127, v.z * 127], k * 4); col.set([c.getX(i) * 255 + .5, c.getY(i) * 255 + .5, c.getZ(i) * 255 + .5, 255], k * 4); surf.set(S ? [S.getX(i) * 255 + .5, S.getY(i) * 255 + .5, S.getZ(i) * 255 + .5] : s, k * 4); surf[k * 4 + 3] = kind; glow.set(G ? [G.getX(i) * 255 + .5, G.getY(i) * 255 + .5, G.getZ(i) * 255 + .5] : l, k * 4)
    }
    g.dispose(); own.dispose()
  }
  const out = new BufferGeometry().setIndex(new BufferAttribute(index, 1)).setAttribute('position', new BufferAttribute(pos, 3)).setAttribute('normal', new BufferAttribute(nor, 4, true))
  return out.setAttribute('color', new BufferAttribute(col, 4, true)).setAttribute('aSurf', new BufferAttribute(surf, 4, true)).setAttribute('aGlow', new BufferAttribute(glow, 4, true))
}
type Entry = { slug: string; x: number; z: number; size: number }
/** Metres from its box where a landmark's coarser copy takes over: true to 0.6 m, then to 2.2 m (0.7 pixels). Made by tools/far.mjs. */
const NEAR = [550, 2500]
/** Hand-modelled landmarks: /tiles/landmarks/index.json lists them, each GLB is in world space. far.glb holds them all, coarse, and comes first. All are drawn as one. */
const make: LayerFactory = async ctx => {
  const list: Entry[] = await fetch('/tiles/landmarks/index.json').then(r => r.ok && r.headers.get('content-type')?.includes('json') ? r.json() : [])
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder); let wait = 0, pending = 1
  let room = { v: 300_000, i: 700_000 }, used = { v: 0, i: 0 }
  const all = new BatchedMesh(list.length * 3, room.v, room.i, material()); all.sortObjects = false; all.castShadow = all.receiveShadow = true; all.frustumCulled = false; all.name = 'landmarks'; still(all)
  /** For walkers: the full shape of every landmark loaded so far, in world space, float positions and an index. */
  const shapes = all.userData.near = new Map<string, BufferGeometry>()
  const put = (g: BufferGeometry) => {
    used.v += g.attributes.position.count; used.i += g.index!.count
    if (used.v > room.v || used.i > room.i) { room = { v: Math.max(room.v, used.v * 1.4 | 0), i: Math.max(room.i, used.i * 1.4 | 0) }; all.setGeometrySize(room.v, room.i) }
    const id = all.addInstance(all.addGeometry(g)); all.setVisibleAt(id, false); if (!all.parent) ctx.scene.add(all) // empty it has no normals, and its shader would not build
    return id
  }
  const items = list.map(l => ({ ...l, box: new Box3(new Vector3(l.x - l.size / 2, 0, l.z - l.size / 2), new Vector3(l.x + l.size / 2, l.size / 2, l.z + l.size / 2)), key: 'landmarks/' + l.slug, level: 2, shown: -1, behind: false, far: false, ids: [undefined, undefined, undefined] as (number | 'loading' | 'none' | undefined)[] }))
  const meshes = (o: Object3D) => { const parts: Mesh[] = []; o.updateWorldMatrix(true, true); o.traverse(m => { if ((m as Mesh).isMesh) parts.push(m as Mesh) }); return parts }
  shared(loader, '/tiles/landmarks/far.glb').then(({ scene }) => { for (const o of [...scene.children]) { const l = items.find(l => l.slug === o.name); if (!l) continue; const g = join(meshes(o)); g.computeBoundingBox(); l.box.copy(g.boundingBox!); l.ids[2] = put(g) } })
    .catch(() => {}).finally(() => { pending--; for (const l of items) l.ids[2] ??= 'none' }) // without it the full shapes are used at any distance
  const moved = watch(ctx, 4, 1); let turned = false
  return { name: 'landmarks', busy: () => pending > 0, update(dt) {
    const p = ctx.camera.position
    if (moved(turned)) { turned = false; for (const l of items) if (l.shown >= 0) { const b = l.box, behind = l.far && hidden(ctx, l.key, [b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z]); if (behind !== l.behind) { l.behind = behind; all.setVisibleAt(l.ids[l.shown] as number, !behind) } } } // near ones may cast a shadow into view
    if ((wait -= dt) > 0) return; wait = .1
    const todo: [number, typeof items[0], number][] = []
    for (const l of items) {
      if (l.ids[2] === undefined) continue
      const d = l.box.distanceToPoint(p), seen = Math.hypot(p.x - l.x, p.z - l.z) < l.size * 70, loaded = (k: number) => typeof l.ids[k] === 'number'
      l.far = d > 1200
      while (l.level > 0 && d < NEAR[l.level - 1] * quality.range) l.level--
      while (l.level < 2 && d > NEAR[l.level] * quality.range * 1.08) l.level++
      let want = l.level; while (want > 0 && l.ids[want] === 'none') want--
      if (seen && l.ids[want] === undefined) todo.push([d, l, want])
      let show = -1; if (seen) for (const k of [want, 2, 1, 0]) if (loaded(k)) { show = k; break }
      if (show === l.shown) continue
      if (l.shown >= 0) all.setVisibleAt(l.ids[l.shown] as number, false)
      if (show >= 0) all.setVisibleAt(l.ids[show] as number, !l.behind)
      l.shown = show; turned = true; if (d < 1500) day.shadows++
    }
    for (const [, l, k] of todo.sort((a, b) => a[0] - b[0])) {
      if (pending > 5) break
      l.ids[k] = 'loading'; pending++; wait = 0
      loader.loadAsync(`/tiles/landmarks/${k ? 'mid/' : ''}${l.slug}.glb`).then(({ scene }) => { const g = join(meshes(scene)); if (!k) shapes.set(l.slug, g); l.ids[k] = put(g) })
        .catch(e => { l.ids[k] = 'none'; if (!k) console.error('landmark failed', l.slug, e) }).finally(() => pending--)
    }
  } }
}
export default make
