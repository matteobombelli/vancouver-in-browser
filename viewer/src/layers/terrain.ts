import { Color, DataTexture, MeshStandardMaterial, SRGBColorSpace, Vector3, type Mesh, type Texture } from 'three'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
import { ORIGIN, type LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { absent } from '../core/files'
import { GROUND, loadBearings, streetUniforms } from '../layers-lib/ground/detail'
import { CLASSES, classesBusy, classUniforms, followClasses } from '../layers-lib/ground/classes'
/** Walls and bare slopes. `_WALL` of a vertex (pipeline/terrain/pack.py): x = 0 ground, 1-4 face of a wall (concrete, fieldstone, block, timber), 17-20 its coping;
 *  y = on the ground, how deep in the corner at a wall's foot (0-255); on a wall, height above its foot in 2 cm; z = 1 at a wall's own corners in the ground. */
const SLOPES = /* glsl */`
varying vec2 vWall; varying vec3 vUp; vec3 gBump = vec3(0);
const vec3 gWallColour[4] = vec3[4](vec3(.33, .32, .3), vec3(.27, .25, .225), vec3(.34, .31, .27), vec3(.15, .112, .078));
/** photo k standing up: u runs along the face, v up it */
vec3 gStand(int k, vec3 dx, vec3 dy, float z, float bump, vec2 off) {
  vec2 t = normalize(vec2(-vUp.z, vUp.x) + 1e-5); vec3 tint; vec4 s = surfGrad(k, (vec2(dot(vGround.xz, t), vGround.y) + off) / z, vec2(dot(dx.xz, t), dx.y) / z, vec2(dot(dy.xz, t), dy.y) / z, tint);
  gBump = vec3(t.x * s.y, s.z, t.y * s.y) * bump; gRough = s.w; return tint;
}
/** the same on a slope: seen along the axis it faces most, as a direction that turns with the slope would comb the photo into lines; the change of axis is broken up */
vec3 gBank(int k, vec3 dx, vec3 dy, float z, float bump, vec2 off) {
  vec3 f = abs(normalize(cross(dx, dy))) + vec3(.16, 0, -.16) * gNoise(vGround.xz * 1.9 + vGround.y), tint; bool top = f.y > max(f.x, f.z) * 1.15, side = f.x > f.z; vec3 p = vGround;
  vec2 u = top ? p.xz : side ? p.zy : p.xy, ux = top ? dx.xz : side ? dx.zy : dx.xy, uy = top ? dy.xz : side ? dy.zy : dy.xy; vec4 s = surfGrad(k, (u + off) / z, ux / z, uy / z, tint);
  gBump = (top ? vec3(s.y, 0, s.z) : side ? vec3(0, s.z, s.y) : vec3(s.yz, 0)) * bump; gRough = s.w; return tint;
}
vec3 gWall(int kind, float up, vec3 dx, vec3 dy) {
  bool top = kind > 16; int k = top ? kind - 17 : kind - 1; float old = gNoise(vGround.xz * .021 + 7.) + .5, px = max(length(dx), length(dy)); vec3 c = gWallColour[k] * (1. + .3 * gNoise(vGround.xz * .047));
  if (top) { gP = vGround.xz; vec3 d = gLay(k == 3 ? SURF_WOOD : k == 0 ? SURF_WEATHERED : SURF_CONCRETE, gGrid(), vec2(0), 1., .9, .6, k != 3); return c * d * (k == 3 ? 1. : 1.12); }
  c *= k == 0 ? (old > .45 ? gStand(SURF_WEATHERED, dx, dy, 1., 1., vec2(0)) : gStand(SURF_CAST, dx, dy, 1., 1., vec2(0))) : k == 1 ? gStand(SURF_RUBBLE, dx, dy, 1.3, 1., vec2(0)) : k == 2 ? gStand(SURF_ROCKFACE, dx, dy, .55, .7, vec2(0)) : gStand(SURF_WOOD, dx, dy, 1.4, 1., vec2(0));
  vec2 t = normalize(vec2(-vUp.z, vUp.x) + 1e-5), r = runs(vec2(dot(vGround.xz, t), vGround.y));
  if (k != 3) c *= mix(vec3(1), vec3(.62, .64, .56), smoothstep(.5, .95, r.x) * (.35 + .5 * old));                                       // rain and moss
  return c * (.55 + .45 * smoothstep(0., .5, up)) * mix(vec3(1), vec3(.8, .84, .68), (1. - smoothstep(0., .22, up)) * .6);              // damp and shaded at the foot
}
/** earth from 40 degrees, rock from 52, where the picture shows something that grows or lies loose */
vec3 gSteep(vec3 c, vec3 dx, vec3 dy) {
  float loose = smoothstep(.0, .03, max(2. * c.g - c.r - c.b, (c.r - c.b) * .6)); if (loose <= 0.) return c;
  float n = gNoise(vGround.xz * .09) + .6 * gNoise(vGround.xy * .31), up = vUp.y + .1 * n, earth = (1. - smoothstep(.66, .78, up)) * loose, rock = (1. - smoothstep(.52, .64, up)) * loose; if (earth <= .01) return c;
  vec2 keep = gSlope; float rough = gRough; vec3 a = gBank(rock > .5 ? SURF_ROCK : SURF_EARTH, dx, dy, 1., 1., vec2(0)), slant = gBump; vec3 b = gBank(SURF_ROCK, dx, dy, 4.7, .8, vec2(3.1, 1.7));
  vec3 bare = mix(vec3(.235, .19, .135), vec3(.2, .19, .175), rock) * a * mix(vec3(1), b, .7) * (1. + .25 * n); float w = earth * mix(.75, 1., rock);      // moss and shrubs stay on the ledges
  gBump = (slant + gBump * .6) * w; gSlope = keep * (1. - w); gRough = mix(rough, 1., w); return mix(c, bare, w);
}
/** paving steeper than any street is the retaining wall between two of them: concrete */
vec3 gCut(vec3 c, vec3 dx, vec3 dy) {
  float w = 1. - smoothstep(.66, .76, vUp.y); if (w <= 0. || !gKnown(gP)) return c;
  int k = gAt(gP); if (k != K_ASPHALT && k != K_LANE && k != K_SIDEWALK && k != K_PLAZA && k != K_DRIVE && k != K_PATH && k != K_BIKE && k != K_APRON) return c;
  float rough = gRough; vec2 keep = gSlope; vec3 wall = gWall(1, 1., dx, dy); gBump *= w; gSlope = keep * (1. - w); gRough = mix(rough, gRough, w); return mix(c, wall, w);
}
`
/** Cells of the near mesh: step in metres and size of a tile, per level */
const STEP = [2.5, 6.25, 12.5, 25], SIZE = [500, 1500, 1500, 6000]
type Tile = { mesh: Mesh; h?: Float32Array; cut?: Map<number, number[]> }
const make: LayerFactory = ctx => {
  const loader = new KTX2Loader().setTranscoderPath('/basis/').detectSupport(ctx.renderer)
  const blank = new DataTexture(new Uint8Array([128, 126, 121, 255])); blank.colorSpace = SRGBColorSpace; blank.needsUpdate = true
  let waiting = 0
  // one material per tile: its picture covers the tile exactly, north up (image row 0 = north = smallest z)
  const loaded = new Map<string, Tile>()
  const ground = (mesh: Mesh, uri: string) => {
    const [, lod, e, n] = uri.match(/([0-3])\/(\d+)_(\d+)\.glb/)!, size = SIZE[+lod], key = `${lod}/${e}_${n}`; loaded.set(key, { mesh }); if (+lod < 3) loadBearings(+e, +n)
    const map = { value: blank as Texture }, box = { value: new Vector3(+e - ORIGIN.e, ORIGIN.n - +n - size, size) }
    const m = new MeshStandardMaterial({ color: new Color(0xffffff), roughness: 1 })
    m.onBeforeCompile = s => {
      s.uniforms.uGround = map; s.uniforms.uBox = box; Object.assign(s.uniforms, streetUniforms, classUniforms)
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vGround, vUp; varying vec2 vWall; attribute vec4 _wall;')
        .replace('#include <project_vertex>', '#include <project_vertex>\nvGround = (modelMatrix * vec4(transformed, 1.)).xyz; vUp = normalize(mat3(modelMatrix) * normal); vWall = _wall.xy;')
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D uGround; uniform vec3 uBox; varying vec3 vGround; float gBare = 0.;
${GROUND}
${CLASSES}
${SLOPES}`)
        .replace('#include <map_fragment>', `{
  vec2 uv = (vGround.xz - uBox.xy) / uBox.z;
  vec3 c = texture2D(uGround, uv).rgb, dx = dFdx(vGround), dy = dFdy(vGround); int kind = int(vWall.x + .5);
  gStart(vGround.xz);
  gNear = 1. - smoothstep(35., 80., length(vViewPosition));       // past this the picture alone: what is left of the detail averages to it
  if (kind > 0) c = gWall(kind, vWall.y * .02 - .6, dx, dy);
  else { c = gGround(c); if (vUp.y < .84) c = gCut(gSteep(c, dx, dy), dx, dy); float s = vWall.y / 255.; c *= 1. - .5 * s * s; }
  // where the clumps of trees end (CLUMP_END of layers-lib/trees/material.ts) the trees painted into the picture stand for them: as dark as they were, the greener the more, and as dull
  gBare = smoothstep(6500., 8000., length(vViewPosition)); if (gBare > 0.) c *= mix(vec3(1), mix(vec3(1., .96, 1.2), vec3(.42, .41, .48), smoothstep(.95, .58, c.r / max(c.g, .001))), gBare);
  diffuseColor.rgb *= c;
}`)
        .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularColor *= 1. - gBare; material.specularColorBlended *= 1. - gBare; material.specularF90 *= 1. - gBare;')
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor *= gRough;')
        .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal - mat3(viewMatrix) * (vec3(gSlope.x, 0., gSlope.y) + gBump));')
        .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
if (gSky > 0.) { vec3 V = normalize(vGround - cameraPosition); totalEmissiveRadiance += mirror(reflect(V, vec3(0, 1, 0)), .8) * (.04 + .96 * pow(1. + min(V.y, 0.), 5.)) * .09 * gSky; }`)
    }
    m.customProgramCacheKey = () => 'ground'; m.userData.key = key
    waiting++
    loader.load(`/tiles/ground/${lod}/${e}_${n}.ktx2`, t => {
      waiting--
      if (m.userData.gone) return t.dispose()
      t.colorSpace = SRGBColorSpace; t.anisotropy = 8; t.needsUpdate = true; map.value = t; m.userData.map = t
    }, undefined, err => { waiting--; if (!absent(err)) console.error('ground texture failed', lod, e, n, err) })
    return m
  }
  const s = streamTiles(ctx, 'terrain', ground)
  // the shared cache must know about the pictures too, or it keeps far more tiles than fit in memory
  s.tiles.addEventListener('load-model', (e: any) => (s.tiles as any).resourceTracker.track(e.tile, { picture: e.url }, { bytes: /\/2\//.test(e.tile.content.uri) ? .35e6 : 1.4e6 }))
  s.tiles.addEventListener('dispose-model', (ev: any) => ev.scene.traverse((o: any) => { if (o.isMesh) { o.material.userData.gone = true; loaded.delete(o.material.userData.key); o.material.userData.map?.dispose(); o.material.dispose() } }))
  // ground height without searching triangles: on first use each tile's mesh is read out at its grid nodes. Between them the surface is that of pipeline/retaining/mesh.py:
  // cells split SW-NE where row + column is even, NW-SE where odd. Cells with a wall in them keep their own triangles.
  const table = (t: Tile, x0: number, z1: number, step: number, N: number) => {
    if (t.h) return t.h
    const h = t.h = new Float32Array(N * N).fill(-Infinity), g = t.mesh.geometry, p = g.getAttribute('position'), w = g.getAttribute('_wall'), I = g.index!.array, cut = t.cut = new Map<number, number[]>(); t.mesh.updateWorldMatrix(true, false)
    const m = t.mesh.matrixWorld.elements, X = new Float32Array(p.count), Y = X.slice(), Z = X.slice(), K = new Uint8Array(p.count)
    for (let i = 0; i < p.count; i++) { X[i] = (p.getX(i) * m[0] + m[12] - x0) / step; Y[i] = (z1 - p.getZ(i) * m[10] - m[14]) / step; Z[i] = p.getY(i) * m[5] + m[13]; K[i] = w ? w.getX(i) || w.getZ(i) * 255 : 0 }
    const cell = (a: number, b: number, c: number) => Math.floor((Y[a] + Y[b] + Y[c]) / 3) * N + Math.floor((X[a] + X[b] + X[c]) / 3)
    for (let i = 0; i < I.length; i += 3) if (K[I[i]] === 255 || K[I[i + 1]] === 255 || K[I[i + 2]] === 255) { const k = cell(I[i], I[i + 1], I[i + 2]); if (!cut.has(k)) cut.set(k, []) }
    for (let i = 0; i < I.length; i += 3) {
      const a = I[i], b = I[i + 1], c = I[i + 2]; if (K[a] > 0 && K[a] < 255) continue
      const ux = X[b] - X[a], uy = Y[b] - Y[a], vx = X[c] - X[a], vy = Y[c] - Y[a], d = ux * vy - uy * vx; if (Math.abs(d) < 1e-5) continue // a skirt
      const west = Math.min(X[a], X[b], X[c]), east = Math.max(X[a], X[b], X[c]), south = Math.min(Y[a], Y[b], Y[c]), north = Math.max(Y[a], Y[b], Y[c])
      if (cut.size && east - west < 1.05 && north - south < 1.05) { const k = cut.get(cell(a, b, c)); if (k) { k.push(X[a], Y[a], Z[a], ux, uy, Z[b] - Z[a], vx, vy, Z[c] - Z[a], d); continue } }
      for (let r = Math.max(0, Math.ceil(south - .02)); r <= Math.min(N - 1, north + .02); r++) for (let q = Math.max(0, Math.ceil(west - .02)); q <= Math.min(N - 1, east + .02); q++) {
        const x = q - X[a], y = r - Y[a], s = (x * vy - y * vx) / d, o = (ux * y - uy * x) / d; if (s < -.03 || o < -.03 || s + o > 1.03) continue
        const z = Z[a] + s * (Z[b] - Z[a]) + o * (Z[c] - Z[a]), k = r * N + q; if (z > h[k]) h[k] = z
      }
    }
    return h
  }
  const look = (lod: number, x: number, z: number) => {
    const size = SIZE[lod], step = STEP[lod], N = size / step + 1, e = Math.floor((x + ORIGIN.e) / size) * size, n = Math.floor((ORIGIN.n - z) / size) * size, t = loaded.get(`${lod}/${e}_${n}`); if (!t) return null
    const x0 = e - ORIGIN.e, z1 = ORIGIN.n - n, h = table(t, x0, z1, step, N), gx = (x - x0) / step, gy = (z1 - z) / step, c = Math.min(gx | 0, N - 2), r = Math.min(gy | 0, N - 2), u = gx - c, w = gy - r, k = r * N + c, tri = t.cut!.get(k)
    if (tri) {
      let best = -1, y = 0
      for (let i = 0; i < tri.length; i += 10) { const X = gx - tri[i], Y = gy - tri[i + 1], s = (X * tri[i + 7] - Y * tri[i + 6]) / tri[i + 9], o = (tri[i + 3] * Y - tri[i + 4] * X) / tri[i + 9], inside = Math.min(s, o, 1 - s - o); if (i === 0 || inside > best) { best = inside; y = tri[i + 2] + s * tri[i + 5] + o * tri[i + 8] } }
      if (best > -.05) return y
    }
    const a = h[k], b = h[k + 1], q = h[k + N + 1], d = h[k + N]
    const y = (r + c) % 2 === 0 ? u >= w ? a + (b - a) * u + (q - b) * w : a + (q - d) * u + (d - a) * w : u + w <= 1 ? a + (b - a) * u + (d - a) * w : q + (d - q) * (1 - u) + (b - q) * (1 - w)
    return Number.isFinite(y) ? y : null
  }
  ctx.groundAt = (x, z) => look(0, x, z) ?? look(1, x, z) ?? look(2, x, z) ?? look(3, x, z)
  return { name: 'terrain', update() { s.update(); followClasses(ctx.renderer, ctx.camera.position) }, busy: () => s.busy() || waiting > 0 || classesBusy() }
}
export default make
