import { AdditiveBlending, Box2, BufferAttribute, DataTexture, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry, LinearFilter, LinearMipmapLinearFilter, Mesh, RepeatWrapping, ShaderMaterial, Texture, UniformsLib, UniformsUtils, Vector2, type Vector3 } from 'three'
import { ORIGIN, type LayerFactory } from '../core/types'
import { air, day } from '../core/day'
// Street lamps at night, from pipeline/lamplight/pack.py: the two maps behind lampLight() (2 m a pixel round the camera, 12 m for
// the whole city) and the glow of the lamp heads in one draw call, every head near by, every third and then every ninth far off.

// the near map: a ring of BLOCK-sized pieces that wraps round (piece bx, bz always lives in slot bx mod N, bz mod N)
const PX = 2, BLOCK = 128, N = 12, SIZE = N * BLOCK, B = BLOCK * PX, SPAN = SIZE * PX, R = (N / 2 - 1) * B // 3072 m held, 1280 m out from the camera used
const MAX = 60000, NEAR = 2900, FAR = 18000 // heads: most drawn; all of a tile's within NEAR; none beyond FAR
const DATA = { premultiplyAlpha: 'none', colorSpaceConversion: 'none' } as const
const mod = (a: number) => (a % N + N) % N

interface Tile { up: number; name: string; x: number; z: number; map: boolean; image?: ImageBitmap | null; asked?: boolean; full?: Float32Array | null; far?: Float32Array | null }

const make: LayerFactory = async ctx => {
  const get = async (file: string) => { const r = await fetch(`/tiles/lamplight/${file}`); if (!r.ok) throw new Error(r.url + ' ' + r.status); return r }
  const head = await get('index.json').then(r => r.json())
  const tiles: Tile[] = Object.entries<{ n: number; map: boolean; up?: number }>(head.tiles).filter(([, t]) => t.n || t.map).map(([name, t]) => {
    const [e, n] = name.split('_').map(Number)
    return { up: t.up ?? 0, name, x: e - ORIGIN.e, z: ORIGIN.n - n - 1500, map: t.map, full: t.n ? undefined : null, far: t.n ? undefined : null }
  })
  let pending = 0
  const distance = (t: Tile, x: number, z: number) => Math.hypot(Math.max(t.x - x, 0, x - t.x - 1500), Math.max(t.z - z, 0, z - t.z - 1500))

  // data, not pictures: row 0 is the north edge, no colour conversion
  const picture = (bitmap: ImageBitmap) => { const t = new Texture(bitmap); t.flipY = false; t.generateMipmaps = false; return t }
  // the whole region's map, from the first dusk on: a piece for every 6 km block with lamps that comes within FAR
  const box = head.far, pieces = new Map(tiles.filter(t => t.map).map(({ name }) => { const [E, S] = name.split('_').map(v => Math.floor(+v / 6000) * 6000); return [`${E}_${S}`, { x: E - ORIGIN.e, z: ORIGIN.n - S - 6000 }] }))
  let farMap: DataTexture | undefined
  const fetchFar = (x: number, z: number) => {
    if (!farMap) {
      farMap = new DataTexture(null, box.w / box.px, box.h / box.px); farMap.source.dataReady = false // zeros, as above
      farMap.generateMipmaps = true; farMap.minFilter = LinearMipmapLinearFilter; farMap.magFilter = LinearFilter; farMap.needsUpdate = true; ctx.renderer.initTexture(farMap); day.u.uDayLampFar.value = farMap
    }
    for (const [name, p] of pieces) if (Math.max(p.x - x, x - p.x - 6000, p.z - z, z - p.z - 6000) < FAR) {
      pieces.delete(name); pending++
      get(`far/${name}.png`).then(r => r.blob()).then(b => createImageBitmap(b, DATA)).then(b => {
        const t = picture(b); ctx.renderer.copyTextureToTexture(t, farMap!, null, new Vector2(Math.max(p.x - box.x, 0) / box.px, Math.max(p.z - box.z, 0) / box.px)); t.dispose(); b.close()
      }).catch(e => console.error('lamp map failed', e)).finally(() => pending--)
    }
  }
  day.u.uDayLampFarBox.value.set(head.far.x, head.far.z, 1 / head.far.w, 1 / head.far.h)

  const near = new DataTexture(null, SIZE, SIZE); near.source.dataReady = false // storage only: it starts as zeros
  near.wrapS = near.wrapT = RepeatWrapping; near.minFilter = near.magFilter = LinearFilter; near.needsUpdate = true
  ctx.renderer.initTexture(near)
  day.u.uDayLamp.value = near
  day.u.uDayLampBox.value.set(0, 0, -1e6, 1 / SPAN)
  const zero = new DataTexture(new Uint8Array(BLOCK * BLOCK * 4), BLOCK, BLOCK), whole = new Box2(new Vector2(), new Vector2(BLOCK, BLOCK)), at = new Vector2()

  // the order in which pieces are wanted: nearest first
  const order: [number, number][] = []
  for (let j = -N / 2; j < N / 2; j++) for (let i = -N / 2; i < N / 2; i++) order.push([i, j])
  order.sort((a, b) => Math.hypot(a[0] + .5, a[1] + .5) - Math.hypot(b[0] + .5, b[1] + .5))
  const held: string[] = [], coming: boolean[] = []
  const ready: { slot: number; key: string; parts: { bitmap: ImageBitmap; x: number; y: number }[] }[] = []

  const loadImage = (t: Tile) => {
    if (t.asked) return
    t.asked = true; pending++
    get(`${t.name}.png`).then(r => r.blob()).then(b => createImageBitmap(b, 1, 1, 750, 750, DATA)) // without the 1 px border
      .then(i => { t.image = i }, e => { console.error('tile failed', 'lamps', t.name, e); t.image = null }).finally(() => pending--)
  }
  /** Cuts the piece's parts out of the tile pictures, off the main thread. False while a picture is still on its way. */
  const compose = (bx: number, bz: number, slot: number) => {
    const X = bx * BLOCK, Z = bz * BLOCK, cuts: Promise<{ bitmap: ImageBitmap; x: number; y: number }>[] = []
    let waiting = false
    for (const t of tiles) {
      const tx = t.x / PX, tz = t.z / PX
      const x0 = Math.max(X, tx), x1 = Math.min(X + BLOCK, tx + 750), z0 = Math.max(Z, tz), z1 = Math.min(Z + BLOCK, tz + 750)
      if (!t.map || x0 >= x1 || z0 >= z1 || t.image === null) continue
      if (!t.image) { loadImage(t); waiting = true; continue }
      if (!waiting) cuts.push(createImageBitmap(t.image, x0 - tx, z0 - tz, x1 - x0, z1 - z0, DATA).then(bitmap => ({ bitmap, x: x0 - X, y: z0 - Z })))
    }
    if (waiting) { cuts.forEach(c => c.then(p => p.bitmap.close())); return false }
    coming[slot] = true; pending++
    Promise.all(cuts).then(parts => ready.push({ slot, key: `${bx},${bz}`, parts }), e => { console.error('tile failed', 'lamps', e); coming[slot] = false; pending-- })
    return true
  }

  /** Keeps the near map filled round (x, z) and says how far out from there it is good. */
  const follow = (x: number, z: number) => {
    const t0 = performance.now()
    while (ready.length && performance.now() - t0 < 1) {
      const { slot, key, parts } = ready.shift()!
      at.set(slot % N * BLOCK, Math.floor(slot / N) * BLOCK)
      ctx.renderer.copyTextureToTexture(zero, near, whole, at)
      for (const p of parts) {
        const tex = picture(p.bitmap)
        ctx.renderer.copyTextureToTexture(tex, near, null, new Vector2(at.x + p.x, at.y + p.y)); tex.dispose(); p.bitmap.close()
      }
      held[slot] = key; coming[slot] = false; pending--
    }
    const cx = Math.round(x / B), cz = Math.round(z / B)
    let good = R, started = 0
    for (const [i, j] of order) {
      const bx = cx + i, bz = cz + j, slot = mod(bz) * N + mod(bx)
      if (held[slot] === `${bx},${bz}`) continue
      good = Math.min(good, Math.max(bx * B - x, x - (bx + 1) * B, bz * B - z, z - (bz + 1) * B, 0))
      if (!coming[slot] && started < 6 && compose(bx, bz, slot)) started++
    }
    for (const t of tiles) if (t.image && distance(t, x, z) > SPAN / 2 + 800) { t.image.close(); t.image = undefined; t.asked = false }
    return good
  }

  // the glow
  const geo = new InstancedBufferGeometry()
  geo.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); geo.setIndex([0, 1, 2, 0, 2, 3])
  const heads = new InstancedBufferAttribute(new Float32Array(MAX * 4), 4).setUsage(DynamicDrawUsage)
  geo.setAttribute('lamp', heads); geo.instanceCount = 0
  const fields: Record<string, number> = Object.fromEntries(head.fields.map((f: [string, string, number]) => [f[0], f[2]]))
  const unpack = (t: Tile, buffer: ArrayBuffer) => {
    const d = new DataView(buffer), n = d.byteLength / head.stride, out = new Float32Array(n * 4), [sx, sy, sz] = head.scale
    for (let i = 0, o = 0; i < n; i++, o += head.stride) {
      out[i * 4] = t.x - head.pad + d.getUint16(o + fields.x, true) * sx
      out[i * 4 + 1] = -10 + t.up + d.getUint16(o + fields.y, true) * sy
      out[i * 4 + 2] = t.z - head.pad + d.getUint16(o + fields.z, true) * sz
      out[i * 4 + 3] = d.getUint8(o + fields.warm) / 255 + 2 * d.getUint8(o + fields.rank) // rank 0: every ninth head, 1: every third, 2: the rest
    }
    return out
  }
  const loadHeads = (t: Tile, which: 'full' | 'far') => {
    t[which] = null; pending++
    get(`${t.name}${which === 'far' ? '.far' : ''}.bin`).then(r => r.arrayBuffer()).then(b => { t[which] = unpack(t, b); shown = '' }, e => console.error('tile failed', 'lamps', t.name, e)).finally(() => pending--)
  }
  let shown = ''
  const gather = (x: number, z: number) => {
    const list: { d: number; a: Float32Array; count: number; id: string }[] = []
    for (const t of tiles) {
      const d = distance(t, x, z)
      if (t.full && d > NEAR + 700) t.full = undefined
      if (d > FAR) continue
      if (d < NEAR && t.full === undefined) loadHeads(t, 'full')
      else if (d >= NEAR && t.far === undefined) loadHeads(t, 'far')
      const full = d < NEAR && t.full, a = full || t.far || t.full
      if (!a) continue
      // the far set is the near one's first third; beyond 6.5 km only its first third again
      const n = a.length / 4, count = full ? n : d > 6500 ? Math.ceil((a === t.full ? Math.ceil(n / 3) : n) / 3) : a === t.full ? Math.ceil(n / 3) : n
      list.push({ d, a, count, id: `${t.name}:${count}` })
    }
    list.sort((p, q) => p.d - q.d)
    const now = list.map(l => l.id).sort().join()
    if (now === shown) return
    shown = now
    let n = 0
    for (const l of list) { const c = Math.min(l.count, MAX - n); heads.array.set(l.a.subarray(0, c * 4), n * 4); n += c }
    geo.instanceCount = n
    heads.clearUpdateRanges(); heads.addUpdateRange(0, n * 4); heads.needsUpdate = true
  }

  const view = new Vector2(), uniforms = { ...UniformsUtils.merge([UniformsLib.fog]), night: day.u.uDayNight, screen: { value: view }, mist: { get value() { return Math.min(Math.sqrt((air.low.x + air.low.y) * 240), 1) * air.low.w } } } // rain and fog round a lamp glow
  const glow = new Mesh(geo, new ShaderMaterial({
    uniforms, fog: true, transparent: true, depthWrite: false, blending: AdditiveBlending,
    vertexShader: /* glsl */`
#include <fog_pars_vertex>
attribute vec4 lamp; uniform vec2 screen; uniform float night, mist;
varying vec2 px; varying vec3 colour; varying float core, halo, peak, soft, reach;
void main() {
  // far off, one head in three stands for three, and farther still one in nine for nine
  float rank = floor(lamp.w * .5), flat_ = distance(lamp.xz, cameraPosition.xz);
  float a = smoothstep(2200., 2800., flat_), b = smoothstep(5500., 6500., flat_);
  float weight = rank > 1.5 ? 1. - a : (1. + 2. * a) * (rank > .5 ? 1. - b : 1. + 2. * b);
  vec4 mvPosition = viewMatrix * vec4(lamp.xyz, 1.);
  float dist = length(mvPosition.xyz), perMetre = .5 * screen.y * projectionMatrix[1][1] / dist; // pixels per metre there
  mvPosition.xyz *= max(dist - .6, 0.) / dist;   // towards the eye, so the lamp's own head does not hide it; same place on screen
  // gaussians, in pixels. The core never gets thinner than about 1.5 px across, so it cannot shimmer
  float floor_ = .65 * max(1., screen.x / 2200.);
  core = max(.09 * perMetre, floor_); halo = clamp(.55 * perMetre, 2. * core, 45.);
  float resolved = smoothstep(floor_, 5. * floor_, .09 * perMetre);
  peak = mix(1.7, 5., resolved) * exp(-dist / 5500.) * night * pow(weight, .25);
  core *= pow(max(weight, 1e-4), .1);            // a stand-in is mostly brighter, hardly bigger: any bigger and streets run into white blobs
  soft = .22 * smoothstep(2., 9., .55 * perMetre) * night;
  reach = max(3.2 * core, soft > 0. ? (2.8 + 2.4 * mist) * halo : 0.);
  colour = mix(vec3(1., .86, .66), vec3(1., .46, .1), lamp.w - 2. * rank);
  px = position.xy * reach;
  gl_Position = projectionMatrix * mvPosition;
  gl_Position.xy += px * 2. / screen * gl_Position.w;
  if (weight < .001) gl_Position = vec4(0.);
  #include <fog_vertex>
}`,
    fragmentShader: /* glsl */`
#include <fog_pars_fragment>
uniform float mist; varying vec2 px; varying vec3 colour; varying float core, halo, peak, soft, reach;
void main() {
  float r2 = dot(px, px);
  float a = peak * exp(-.5 * r2 / (core * core)) + soft * (1. - mist) * exp(-.5 * r2 / (halo * halo));
  a = max(a - .02, 0.) * (1. - smoothstep(.6, 1., sqrt(r2) / reach)); // no faint skirts, or rows of lamps run together; round off before the quad's edge
  float q = max(1. - sqrt(r2) / (halo * (1.6 + 3.5 * mist)), 0.); a += .7 * soft * mist * q * q * q * q; // in rain and fog a wide soft one
  gl_FragColor = vec4(colour * a, 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #ifdef USE_FOG
    #ifdef FOG_EXP2
      gl_FragColor.rgb *= exp(-fogDensity * fogDensity * vFogDepth * vFogDepth);
    #else
      gl_FragColor.rgb *= 1. - smoothstep(fogNear, fogFar, vFogDepth);
    #endif
  #endif
}`,
  }))
  glow.frustumCulled = false; glow.visible = false; glow.renderOrder = 10; ctx.scene.add(glow)
  let filled = false
  return {
    name: 'lamps',
    busy: () => day.u.uDayNight.value > .01 && (!filled || pending > 0),
    update(_dt, camera) {
      glow.visible = day.u.uDayNight.value > .01
      if (!glow.visible) return // by day nothing is fetched or filled
      ctx.renderer.getDrawingBufferSize(view)
      const p: Vector3 = camera.position; fetchFar(p.x, p.z); const good = follow(p.x, p.z)
      day.u.uDayLampBox.value.set(p.x, p.z, good < 100 ? -1e6 : good, 1 / SPAN)
      filled = good >= R
      gather(p.x, p.z)
    },
  }
}
export default make
