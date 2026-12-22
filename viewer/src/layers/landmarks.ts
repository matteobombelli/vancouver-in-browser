import { BatchedMesh, BufferAttribute, BufferGeometry, Mesh, MeshStandardMaterial, Vector3 } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
/** One material for all landmarks. aSurf: roughness, metalness, 1 = glass with rooms behind it; aGlow: square root of a quarter of its own light. */
function material() {
  const m = new MeshStandardMaterial({ vertexColors: true })
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 aSurf, aGlow; varying vec3 vSurf, vGlow;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvSurf = aSurf; vGlow = aGlow * aGlow * 4.;')
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vSurf, vGlow;')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vSurf.x;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = vSurf.y;')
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
    const g = m.geometry, p = g.attributes.position, n = g.attributes.normal, c = g.attributes.color, own = m.material as MeshStandardMaterial, e = own.emissive, bright = own.emissiveIntensity
    const s = [own.roughness, own.metalness, own.roughness < .25 && own.metalness > .2 && !e.getHex() ? 1 : 0].map(x => x * 255), l = [e.r, e.g, e.b].map(x => Math.min(Math.sqrt(x * bright / 4), 1) * 255)
    for (let i = 0; i < g.index!.count; i++) index[t++] = g.index!.getX(i) + k
    for (let i = 0; i < p.count; i++, k++) {
      v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld).toArray(pos, k * 3); v.fromBufferAttribute(n, i)
      nor.set([v.x * 127, v.y * 127, v.z * 127], k * 4); col.set([c.getX(i) * 255 + .5, c.getY(i) * 255 + .5, c.getZ(i) * 255 + .5, 255], k * 4); surf.set(s, k * 4); glow.set(l, k * 4)
    }
    g.dispose(); own.dispose()
  }
  const out = new BufferGeometry().setIndex(new BufferAttribute(index, 1)).setAttribute('position', new BufferAttribute(pos, 3)).setAttribute('normal', new BufferAttribute(nor, 4, true))
  return out.setAttribute('color', new BufferAttribute(col, 4, true)).setAttribute('aSurf', new BufferAttribute(surf, 4, true)).setAttribute('aGlow', new BufferAttribute(glow, 4, true))
}
type Entry = { slug: string; x: number; z: number; size: number }
/** Hand-modelled landmarks: /tiles/landmarks/index.json lists them, each GLB is in world space and loads when it would be bigger than a few pixels. All are drawn as one. */
const make: LayerFactory = async ctx => {
  const list: Entry[] = await fetch('/tiles/landmarks/index.json').then(r => r.ok && r.headers.get('content-type')?.includes('json') ? r.json() : [])
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), state = new Map<string, number | 'loading'>(); let wait = 0, pending = 0
  let room = { v: 300_000, i: 700_000 }, used = { v: 0, i: 0 }
  const all = new BatchedMesh(list.length, room.v, room.i, material()); all.sortObjects = false; all.castShadow = all.receiveShadow = true; all.frustumCulled = false
  const put = (g: BufferGeometry) => {
    used.v += g.attributes.position.count; used.i += g.index!.count
    if (used.v > room.v || used.i > room.i) { room = { v: Math.max(room.v, used.v * 1.4 | 0), i: Math.max(room.i, used.i * 1.4 | 0) }; all.setGeometrySize(room.v, room.i) }
    const id = all.addInstance(all.addGeometry(g)); day.shadows++; if (!all.parent) ctx.scene.add(all) // empty it has no normals, and its shader would not build
    return id
  }
  return { name: 'landmarks', busy: () => pending > 0, update(dt) {
    if ((wait -= dt) > 0) return; wait = .25
    for (const l of list) {
      const d = Math.hypot(ctx.camera.position.x - l.x, ctx.camera.position.z - l.z), near = d < l.size * 70, s = state.get(l.slug)
      if (s === undefined && near) {
        state.set(l.slug, 'loading'); pending++
        loader.loadAsync(`/tiles/landmarks/${l.slug}.glb`).then(({ scene }) => { const parts: Mesh[] = []; scene.updateMatrixWorld(true); scene.traverse(o => { if ((o as Mesh).isMesh) parts.push(o as Mesh) }); state.set(l.slug, put(join(parts))) })
          .catch(e => console.error('landmark failed', l.slug, e)).finally(() => pending--)
      } else if (typeof s === 'number' && all.getVisibleAt(s) !== near) all.setVisibleAt(s, near)
    }
  } }
}
export default make
