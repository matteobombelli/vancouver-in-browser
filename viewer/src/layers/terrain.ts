import { Color, DataTexture, MeshStandardMaterial, SRGBColorSpace, Vector3, type Mesh, type Texture } from 'three'
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js'
import { ORIGIN, type LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { absent } from '../core/files'
import { GROUND, loadBearings, streetUniforms } from '../layers-lib/ground/detail'
import { CLASSES, classesBusy, classUniforms, followClasses } from '../layers-lib/ground/classes'
import { still, STILL, STILL_LIGHT } from '../layers-lib/ground/still'
/** Walls and bare slopes. `_WALL` of a vertex (pipeline/terrain/pack.py): x = 0 ground, 1-4 face of a wall (concrete, fieldstone, block, timber), 17-20 its coping;
 *  y = on the ground, how deep in the corner at a wall's foot (0-255); on a wall, height above its foot in 2 cm; z = 1 at a wall's own corners in the ground. */
const SLOPES = /* glsl */`
varying vec2 vWall; varying vec3 vUp; vec3 gBump = vec3(0);
/** The ground's colour here, with all its detail. Ground, walls and slopes differ in their colour, in the kind of their detail and in the plane its photos lie in, which is chosen first: gMaterial, which reads them, is called once. */
vec3 gLand(vec3 c, vec3 dx, vec3 dy, float far) {
  int wall = int(vWall.x + .5), kind; float w = 0., up = 1., foot = 0.; vec2 e = vec2(0), old = gNoise2(vGround.xzxz * vec4(.021, .021, .047, .047)); vec3 over = c; bool upright = false, bank = false;
  gHere(vGround.xz, dx.xz, dy.xz); gNear = gRamp(75., 40., far);   // past this the picture alone: what is left of the detail averages to it
  if (wall == 0) {
    vec3 seen = c; c = gGround(c, kind); gPond = gPondAt(seen); foot = vWall.y / 255.;
    if (vUp.y < .84) {
      // paving steeper than any street is the retaining wall between two of them
      if (gHave && uLook[gRow(gAt(gP)) + 1][0].w > 0.) { w = gRamp(.75, .67, vUp.y); if (w > (gNear > 0. ? .5 : .01)) wall = 1; }
      else { // earth from 40 degrees, rock from 52, where the picture shows something that grows or lies loose
        float n = dot(gNoise2(vec4(vGround.xz * .09, vGround.xy * .31)), vec2(1., .6)), rock = gRamp(.62, .54, vUp.y + .1 * n); w = gRamp(.76, .68, vUp.y + .1 * n) * gRamp(0., .03, max(2. * c.g - c.r - c.b, (c.r - c.b) * .6)); bank = w > (gNear > 0. ? .5 : .01); w *= .75 + .25 * rock; // moss and shrubs stay on the ledges
        over = mix(uPalette[K_BANK], uPalette[K_CLIFF], rock) * (1. + .25 * n);
        if (bank) { // seen along the axis it faces most, as a direction that turns with the slope would comb the photo into lines; the change of axis is broken up
          vec3 f = abs(vUp) + vec3(.16, 0, -.16) * gNoise(vGround.xz * 1.9 + vGround.y); upright = f.y < max(f.x, f.z) * 1.15; e = f.x > f.z ? vec2(0, 1) : vec2(1, 0); kind = rock > .5 ? K_CLIFF : K_BANK; gNear = w;
        }
      }
    }
  } else { w = 1.; up = vWall.y * .02 - .6; }
  if (wall > 0) {
    kind = wall > 16 ? K_CAP + wall - 17 : wall == 1 && old.x < -.05 ? K_CAST : K_WALL + wall - 1; gNear = w; over = uPalette[kind] * (1. + .3 * old.y);
    if (wall < 5) { upright = true; e = normalize(vec2(-vUp.z, vUp.x) + 1e-5); over *= (.55 + .45 * gRamp(0., .45, up)) * mix(vec3(1), vec3(.8, .84, .68), gRamp(.2, .02, up) * .6); } // damp and shaded at the foot
  }
  vec2 q = gP, x = gDx, y = gDy; if (upright) { q = vec2(dot(q, e), vGround.y); x = vec2(dot(x, e), dx.y); y = vec2(dot(y, e), dy.y); }
  gPlane(q, x, y); if (wall > 0 && wall < 4) over *= mix(vec3(1), vec3(.62, .64, .56), gRamp(.55, .9, runs(q, x, y).x) * (.6 + .5 * old.x)); // rain and moss
  c = mix(c, over, w); if (gNear > 0.) c *= mix(vec3(1), gMaterial(kind), gNear);
  gBump = upright ? vec3(e.x * gSlope.x, gSlope.y, e.y * gSlope.x) : vec3(gSlope.x, 0., gSlope.y); if (bank) gRough = mix(gRough, 1., w);
  return c * (1. - .5 * foot * foot);
}
`
/** Cells of the near mesh: step in metres and size of a tile, per level */
const STEP = [2.5, 6.25, 12.5, 25], SIZE = [500, 1500, 1500, 6000]
type Tile = { mesh: Mesh; h?: Float32Array; cut?: Map<number, number[]>; work?: Iterator<unknown> }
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
      s.uniforms.uGround = map; s.uniforms.uBox = box; Object.assign(s.uniforms, streetUniforms, classUniforms, still)
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vGround, vUp; varying vec2 vWall; attribute vec4 _wall;')
        .replace('#include <project_vertex>', '#include <project_vertex>\nvGround = (modelMatrix * vec4(transformed, 1.)).xyz; vUp = normalize(mat3(modelMatrix) * normal); vWall = _wall.xy;')
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D uGround; uniform vec3 uBox; varying vec3 vGround; float gBare = 0.;
${GROUND}
${CLASSES}
${STILL}
${SLOPES}`)
        .replace('#include <map_fragment>', `{
  float far = length(vViewPosition); vec3 c = gLand(texture2D(uGround, (vGround.xz - uBox.xy) / uBox.z).rgb, dFdx(vGround), dFdy(vGround), far);
  // where the clumps of trees end (CLUMP_END of layers-lib/trees/material.ts) the trees painted into the picture stand for them: as dark as they were, the greener the more, and as dull
  gBare = gRamp(6500., 8000., far); if (gBare > 0.) c *= mix(vec3(1), mix(vec3(1., .96, 1.2), vec3(.42, .41, .48), gRamp(.93, .6, c.r / max(c.g, .001))), gBare);
  if (gPond > 0.) { c *= 1. - gPond; gBump *= 1. - gPond; }
  diffuseColor.rgb *= c;
}`)
        .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nfloat gDull = (1. - gBare) * (1. - gPond); material.specularColor *= gDull; material.specularColorBlended *= gDull; material.specularF90 *= gDull;')
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor *= gRough;')
        .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(normal - mat3(viewMatrix) * gBump);')
        .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
${STILL_LIGHT}`)
    }
    m.customProgramCacheKey = () => 'ground'; m.userData.key = key; m.userData.own = { uGround: map, uBox: box } /* all else is the same from tile to tile: core/bundle.ts */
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
  // That takes some ms, so update() does it beforehand for the tiles near by, a little in every frame; whoever asks earlier waits for the rest of it.
  const table = (t: Tile, x0: number, z1: number, step: number, N: number) => { if (!t.h) { t.work ??= read(t, x0, z1, step, N); while (!t.work.next().done); } return t.h! }
  function* read(t: Tile, x0: number, z1: number, step: number, N: number) {
    const h = new Float32Array(N * N).fill(-Infinity), g = t.mesh.geometry, p = g.getAttribute('position'), w = g.getAttribute('_wall'), I = g.index!.array, cut = t.cut = new Map<number, number[]>(); t.mesh.updateWorldMatrix(true, false)
    const m = t.mesh.matrixWorld.elements, X = new Float32Array(p.count), Y = X.slice(), Z = X.slice(), K = new Uint8Array(p.count)
    for (let i = 0; i < p.count; i++) { X[i] = (p.getX(i) * m[0] + m[12] - x0) / step; Y[i] = (z1 - p.getZ(i) * m[10] - m[14]) / step; Z[i] = p.getY(i) * m[5] + m[13]; K[i] = w ? w.getX(i) || w.getZ(i) * 255 : 0 }
    const cell = (a: number, b: number, c: number) => Math.floor((Y[a] + Y[b] + Y[c]) / 3) * N + Math.floor((X[a] + X[b] + X[c]) / 3)
    for (let i = 0; i < I.length; i += 3) if (K[I[i]] === 255 || K[I[i + 1]] === 255 || K[I[i + 2]] === 255) { const k = cell(I[i], I[i + 1], I[i + 2]); if (!cut.has(k)) cut.set(k, []) }
    yield
    for (let i = 0; i < I.length; i += 3) {
      if (i % 6000 === 5997) yield
      const a = I[i], b = I[i + 1], c = I[i + 2]; if (K[a] > 0 && K[a] < 255) continue
      const ux = X[b] - X[a], uy = Y[b] - Y[a], vx = X[c] - X[a], vy = Y[c] - Y[a], d = ux * vy - uy * vx; if (Math.abs(d) < 1e-5) continue // a skirt
      const west = Math.min(X[a], X[b], X[c]), east = Math.max(X[a], X[b], X[c]), south = Math.min(Y[a], Y[b], Y[c]), north = Math.max(Y[a], Y[b], Y[c])
      if (cut.size && east - west < 1.05 && north - south < 1.05) { const k = cut.get(cell(a, b, c)); if (k) { k.push(X[a], Y[a], Z[a], ux, uy, Z[b] - Z[a], vx, vy, Z[c] - Z[a], d); continue } }
      for (let r = Math.max(0, Math.ceil(south - .02)); r <= Math.min(N - 1, north + .02); r++) for (let q = Math.max(0, Math.ceil(west - .02)); q <= Math.min(N - 1, east + .02); q++) {
        const x = q - X[a], y = r - Y[a], s = (x * vy - y * vx) / d, o = (ux * y - uy * x) / d; if (s < -.03 || o < -.03 || s + o > 1.03) continue
        const z = Z[a] + s * (Z[b] - Z[a]) + o * (Z[c] - Z[a]), k = r * N + q; if (z > h[k]) h[k] = z
      }
    }
    t.h = h; t.work = undefined
  }
  const ahead = () => {
    const until = performance.now() + .7
    for (const [key, t] of loaded) if (!t.h && key[0] === '0') { const [e, n] = key.slice(2).split('_').map(Number); t.work ??= read(t, e - ORIGIN.e, ORIGIN.n - n, STEP[0], SIZE[0] / STEP[0] + 1); while (performance.now() < until) if (t.work.next().done) break; if (!t.h) return }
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
  return { name: 'terrain', update() { s.update(); ahead(); followClasses(ctx.renderer, ctx.camera.position) }, busy: () => s.busy() || waiting > 0 || classesBusy() }
}
export default make
