import { Mesh, MeshStandardMaterial, type WebGLProgramParametersWithUniforms } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
/** Glass of a landmark at night: rooms of 3.2 x 3.4 m behind it, every third one lit (share() brings vDay and uDayNight). */
const rooms = (s: WebGLProgramParametersWithUniforms) => {
  s.fragmentShader = s.fragmentShader.replace('#include <emissivemap_fragment>', /* glsl */`#include <emissivemap_fragment>
  if (uDayNight > .01) {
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
type Entry = { slug: string; x: number; z: number; size: number }
/** Hand-modelled landmarks: /tiles/landmarks/index.json lists them, each GLB is in world space and loads when it would be bigger than a few pixels. */
const make: LayerFactory = async ctx => {
  const list: Entry[] = await fetch('/tiles/landmarks/index.json').then(r => r.ok && r.headers.get('content-type')?.includes('json') ? r.json() : [])
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), state = new Map<string, Mesh | 'loading'>(); const glow: MeshStandardMaterial[] = []; let wait = 0, pending = 0
  return { name: 'landmarks', busy: () => pending > 0, update(dt) {
    if ((wait -= dt) > 0) return; wait = .25
    for (const m of glow) m.emissiveIntensity = .04 + .96 * day.u.uDayNight.value // lights are for the night
    for (const l of list) {
      const d = Math.hypot(ctx.camera.position.x - l.x, ctx.camera.position.z - l.z), near = d < l.size * 70, s = state.get(l.slug)
      if (!s && near) {
        state.set(l.slug, 'loading'); pending++
        loader.loadAsync(`/tiles/landmarks/${l.slug}.glb`).then(g => { g.scene.traverse(o => { const m = o as Mesh; if (m.isMesh) { m.castShadow = m.receiveShadow = true; (m.material as MeshStandardMaterial).vertexColors = !!m.geometry.getAttribute('color'); const own = m.material as MeshStandardMaterial; if (own.roughness < .25 && own.metalness > .2 && !own.emissive.getHex()) own.onBeforeCompile = rooms; const mat = share(own); if (mat.emissive.getHex()) glow.push(mat) } }); ctx.scene.add(g.scene); state.set(l.slug, g.scene as any) }).catch(e => console.error('landmark failed', l.slug, e)).finally(() => pending--)
      } else if (s && s !== 'loading') s.visible = near
    }
  } }
}
export default make
