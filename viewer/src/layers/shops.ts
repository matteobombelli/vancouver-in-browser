import { DoubleSide, ExternalTexture, InstancedBufferAttribute, InstancedMesh, Matrix4, MeshDepthMaterial, MeshStandardMaterial, PlaneGeometry, BufferGeometry,
  RGBADepthPacking, Vector2, Vector3, Quaternion, Color, SRGBColorSpace, type Material, type WebGLProgramParametersWithUniforms } from 'three'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
import { quality } from '../core/quality'
import { parts, offsets, type Tile } from '../core/parts'
import { models } from '../layers-lib/shops/models'
import { openDoors, ROOMS, SPECKLE } from '../layers-lib/interiors/state'
// Shop signs, doors and entrances from pipeline/shops/pack.py. One instanced mesh per shape for all tiles, refilled by 125 m cell;
// lettering is one mesh per nearby tile, because each tile has its own atlas (loaded within 600 m, freed beyond 900 m).
const CELL = 125, ATLAS = 600, STRIP = 256
const [BOX, AWNING, TEXT, TEXTLIT, TEXTLAMP, NUMBER, SHOPDOOR, MAIN, DOOR, STEPS, GARAGE, CAFE] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
//             kind: shape, draw distance, most instances, casts a shadow
const SHAPES = { [BOX]: ['box', 600, 9000], [AWNING]: ['awning', 600, 1500, true], [SHOPDOOR]: ['shopDoor', 250, 1800], [MAIN]: ['lobby', 250, 900], [DOOR]: ['door', 250, 2500],
  [STEPS]: ['steps', 120, 2000], [GARAGE]: ['garage', 250, 1000], [CAFE]: ['cafe', 150, 600] } as Record<number, [keyof typeof models, number, number, boolean?]>
const TEXTS = 9000

/** Instances of one cell, ready to copy: matrix, size, (mask or stripe, glow), colour; letters add (atlas x, y, w, h) and (number, digits). */
interface Bin { n: number; m: number[]; size: number[]; extra: number[]; col: number[]; rect: number[]; num: number[] }
const bin = (): Bin => ({ n: 0, m: [], size: [], extra: [], col: [], rect: [], num: [] })
const ATTR = [['iSize', 'size', 3], ['iExtra', 'extra', 2], ['iCol', 'col', 3], ['iRect', 'rect', 4], ['iNum', 'num', 2]] as const

const range = { value: 1 }                             // core/quality.ts: a slow machine sees shops from less far
const px = { value: .001 }                              // metres per screen pixel, one metre away
/** The vertex code every shape shares: stretch to the instance's size, hide the parts not asked for, shrink away in the distance. */
const stretch = (reach: number, kind: number) => `
{ int part = int(aInfo.z);
  transformed += aFrac * iSize;
  if (part >= 0 && (int(iExtra.x) >> part & 1) == 0) transformed = vec3(0.);
  float far = distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz);
  float reach = uRange * ${kind === BOX ? `clamp(max(iSize.x, iSize.y) * 220., 110., ${reach}.)` : `${reach}.`};
  transformed *= 1. - smoothstep(reach * .8, reach, far); }`
const PARS = 'uniform float uRange; attribute vec3 aFrac, iSize; attribute vec4 aInfo; attribute vec2 iExtra;\n'

function shapeMaterial(kind: number, reach: number) {
  const door = kind === SHOPDOOR || kind === MAIN || kind === DOOR // gives way to the real one where layers/interiors.ts has a room open
  const m = new MeshStandardMaterial({ vertexColors: true, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 })
  if (kind === AWNING) m.side = DoubleSide
  m.onBeforeCompile = (s: WebGLProgramParametersWithUniforms) => {
    s.uniforms.uRange = range; if (door) s.uniforms.uOpen = openDoors
    s.vertexShader = PARS + (door ? `uniform vec4 uOpen[${ROOMS}]; varying float vGone;\n` : '') + 'attribute vec3 iCol; varying float vGlow, vLit, vRough, vStripe;\n' + s.vertexShader
      .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nobjectNormal = normalize(vec3(objectNormal.x, objectNormal.y * max(iSize.z, .01), objectNormal.z * max(iSize.y, .01)));')
      .replace('#include <color_vertex>', '#include <color_vertex>\nvColor.rgb = mix(color.rgb, color.rgb * iCol, aInfo.x);')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
${stretch(reach, kind)}
${door ? `vGone = 0.; for (int i = 0; i < ${ROOMS}; i++) { vec3 e = abs(uOpen[i].xyz - instanceMatrix[3].xyz); if (e.x < .35 && e.z < .35 && e.y < .7) vGone = mod(uOpen[i].w, 2.); } if (vGone > .999) transformed = vec3(0.);` : ''}
vGlow = aInfo.y; vRough = aInfo.w;
vLit = ${kind === AWNING ? '0.' : 'iExtra.y'} * aInfo.x;
vStripe = ${kind === AWNING ? 'iExtra.y > 0. ? (position.x + aFrac.x * iSize.x) / .5 : -1.' : '-1.'};`)
    s.fragmentShader = (door ? `varying float vGone; ${SPECKLE}\n` : '') + 'varying float vGlow, vLit, vRough, vStripe;\n' + s.fragmentShader
      .replace('#include <color_fragment>', `#include <color_fragment>
${door ? 'if (speckle(gl_FragCoord.xy) < vGone) discard;' : ''}
${kind === AWNING ? 'if (vStripe > -.9) { float w = fwidth(vStripe); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.72, .68, .58), mix(smoothstep(.5 - w, .5 + w, abs(fract(vStripe) - .5) * 2.), .5, smoothstep(.3, .7, w))); }' : ''}`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vRough;')
      // by night: lobbies and door lights give off warm light, box signs their own colour
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += (vec3(.85, .55, .28) * vGlow * .5 + diffuseColor.rgb * vLit) * uDayNight;')
  }
  m.customProgramCacheKey = () => 'shops' + kind
  return share(m)
}
function depthMaterial(kind: number, reach: number) {
  const m = new MeshDepthMaterial({ depthPacking: RGBADepthPacking, side: DoubleSide })
  m.onBeforeCompile = s => { s.uniforms.uRange = range; s.vertexShader = PARS + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>\n${stretch(reach, kind)}`) }
  m.customProgramCacheKey = () => 'shopsdepth' + kind
  return m
}

function textMaterial(atlas: ExternalTexture | null, head: any, row: number) {
  const m = new MeshStandardMaterial({ roughness: .55, alphaToCoverage: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4 })
  m.onBeforeCompile = (s: WebGLProgramParametersWithUniforms) => {
    s.uniforms.uPx = px; s.uniforms.uRange = range; s.uniforms.uText = { value: atlas }; s.uniforms.uRow = { value: row }; s.uniforms.uOpen = openDoors
    s.vertexShader = `attribute vec3 iSize, iCol; attribute vec2 iExtra, iNum; attribute vec4 iRect; uniform float uPx, uRange; uniform vec4 uOpen[${ROOMS}]; varying vec2 vQ, vNum; varying vec4 vRect; varying vec3 vInk; varying float vShow, vLit;
` + s.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
{ float far = distance(cameraPosition, (modelMatrix * instanceMatrix[3]).xyz);
  float reach = uRange * (iSize.y > .5 ? 600. : 350.);
  transformed.xy *= iSize.xy; vQ = vec2(uv.x, 1. - uv.y); vRect = iRect; vNum = iNum; vInk = iCol; vLit = iExtra.y;
  vShow = smoothstep(1.3, 2.4, iSize.y * ${head.cap.toFixed(3)} / (far * uPx)) * (1. - smoothstep(reach * .85, reach, far));
  if (iNum.y > 0.) for (int i = 0; i < ${ROOMS}; i++) { vec3 e = abs(uOpen[i].xyz - instanceMatrix[3].xyz); if (uOpen[i].w > 2.5 && e.x < .35 && e.z < .35 && e.y < 3.2) vShow = 0.; }
  transformed *= step(.001, vShow); }`)
    s.fragmentShader = `uniform sampler2D uText; uniform float uRow; varying vec2 vQ, vNum; varying vec4 vRect; varying vec3 vInk; varying float vShow, vLit;
` + s.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
{ vec2 size = vec2(textureSize(uText, 0)), at = vRect.xy + vQ * vRect.zw;
  vec2 dx = dFdx(vQ) * vRect.zw / size, dy = dFdy(vQ) * vRect.zw / size;
  if (vNum.y > 0.) { // a house number, digit by digit from the strip in row 0
    float k = floor(min(vQ.x, .999) * vNum.y), digit = mod(floor(vNum.x / pow(10., vNum.y - 1. - k) + .001), 10.), cell = floor(${head.digit.toFixed(3)} * uRow + .5);
    at = vec2((digit + fract(vQ.x * vNum.y)) * cell, vQ.y * uRow);
    dx = dFdx(vQ) * vec2(vNum.y * cell, uRow) / size; dy = dFdy(vQ) * vec2(vNum.y * cell, uRow) / size;
  }
  float d = textureGrad(uText, at / size, dx, dy).r, w = clamp(length(vec2(dFdx(d), dFdy(d))) * .75, .02, .45);
  diffuseColor.rgb = vInk; diffuseColor.a = smoothstep(.47 - w, .47 + w, d) * vShow; if (diffuseColor.a < .03) discard; }`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * vLit * uDayNight;')
  }
  m.customProgramCacheKey = () => 'shopstext'
  return share(m)
}

function instanced(shape: BufferGeometry, material: Material, most: number, attrs: number) {
  const g = shape.clone()
  for (const [name, , k] of ATTR.slice(0, attrs)) g.setAttribute(name, new InstancedBufferAttribute(new Float32Array(most * k), k))
  const m = new InstancedMesh(g, material, most); m.count = 0; m.visible = false; m.frustumCulled = false; m.receiveShadow = true
  return m
}
/** Nearest cells first, until the mesh is full. With `eye` and `reach` only what stands within reach of it is sent, one by one in cells that straddle the edge. */
function fill(mesh: InstancedMesh, bins: [number, Bin][], attrs: number, eye?: Vector3, reach = 0) {
  bins.sort((a, b) => a[0] - b[0])
  const max = mesh.instanceMatrix.count; let n = 0
  for (const [near, b] of bins) {
    if (eye && Math.hypot(near + CELL * Math.SQRT2, eye.y - b.m[13]) > reach - 15) {
      const to = mesh.instanceMatrix.array as Float32Array
      for (let i = 0; i < b.n && n < max; i++) {
        const o = i * 16; if (Math.hypot(b.m[o + 12] - eye.x, b.m[o + 13] - eye.y, b.m[o + 14] - eye.z) > reach) continue
        for (let k = 0; k < 16; k++) to[n * 16 + k] = b.m[o + k]
        for (const [name, key, k] of ATTR.slice(0, attrs)) { const a = mesh.geometry.attributes[name].array as Float32Array; for (let j = 0; j < k; j++) a[n * k + j] = b[key][i * k + j] }
        n++
      }
      continue
    }
    if (n + b.n > max) break
    ;(mesh.instanceMatrix.array as Float32Array).set(b.m, n * 16)
    for (const [name, key, k] of ATTR.slice(0, attrs)) (mesh.geometry.attributes[name].array as Float32Array).set(b[key], n * k)
    n += b.n
  }
  mesh.count = n; mesh.visible = n > 0
  for (const a of [mesh.instanceMatrix, ...ATTR.slice(0, attrs).map(a => mesh.geometry.attributes[a[0]] as InstancedBufferAttribute)]) { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true }
}

interface Data { own: { row: number; w: number; h: number }; shapes: Map<string, Map<number, Bin>>; text: Map<string, Bin>; most: number
  atlas?: ExternalTexture; mesh?: InstancedMesh; state: 'away' | 'coming' | 'here' }

const make: LayerFactory = async ctx => {
  const tiles = new Map<string, Data & { tile: Tile }>()
  let palette: number[][] = [], head: any, dirty = false, loading = 0
  const source = await parts('shops', ATLAS + 300, h => {
    head = h; const at = offsets(h)
    palette = (h.colours as number[]).map(c => new Color().setHex(c, SRGBColorSpace).toArray())
    const q = new Quaternion(), up = new Vector3(0, 1, 0), pos = new Vector3(), one = new Vector3(1, 1, 1), m = new Matrix4()
    return {
      *add(tile, d) {
        const own = tile.own as Data['own'], data: Data & { tile: Tile } = { tile, own, shapes: new Map(), text: new Map(), most: 0, state: 'away' }
        const x0 = tile.x - h.pad, z0 = tile.z - h.pad, cell = Math.round(own.row * h.digit)
        for (let o = 0, i = 0; o < d.byteLength; o += h.stride, i++) {
          const u16 = (f: string) => d.getUint16(o + at[f], true), u8 = (f: string) => d.getUint8(o + at[f])
          const kind = u8('kind'), a = u8('a'), b = u8('b'), u = u16('u'), w = u16('w')
          pos.set(x0 + u16('x') / h.xz, u16('y') / 100 - 10 + tile.up, z0 + u16('z') / h.xz)
          m.compose(pos, q.setFromAxisAngle(up, u16('yaw') / 65536 * Math.PI * 2), one)
          const key = `${Math.floor(pos.x / CELL)},${Math.floor(pos.z / CELL)}`
          let cellMap = data.shapes.get(key); if (!cellMap) data.shapes.set(key, cellMap = new Map())
          const letters = kind >= TEXT && kind <= NUMBER
          let t: Bin | undefined
          if (letters) { t = data.text.get(key); if (!t) data.text.set(key, t = bin()) }
          else { t = cellMap.get(kind); if (!t) cellMap.set(kind, t = bin()) }
          t.n++; t.m.push(...m.elements); t.col.push(...palette[u8('col')])
          if (letters) {
            const high = a / 100, num = kind === NUMBER
            t.size.push(num ? high * h.digit * b : high * w / own.row, high, 0)
            t.extra.push(0, kind === TEXTLIT ? .9 : kind === TEXTLAMP ? .45 : num ? .12 : 0)
            t.rect.push(num ? 0 : u, num ? 0 : b * own.row, num ? cell : w, own.row); t.num.push(num ? u : 0, num ? b : 0)
            data.most++
          } else {
            const sign = kind === BOX || kind === AWNING || kind === STEPS || kind === CAFE
            t.size.push(a * .05, b * .02, sign ? u / 100 : kind === MAIN ? 1 : 0)
            t.extra.push(sign ? (kind === STEPS ? w : 0) : u, kind === AWNING ? w : kind === BOX || kind === SHOPDOOR || kind === MAIN || kind === DOOR ? (kind === BOX ? w / 100 : 0) : 0)
          }
          if (i % 600 === 599) yield
        }
        tiles.set(tile.name, data); dirty = true
      },
      drop(tile) { const t = tiles.get(tile.name); if (t) free(t); tiles.delete(tile.name); dirty = true },
    }
  })

  const shapes = Object.entries(SHAPES).map(([k, [name, reach, most, shadow]]) => {
    const kind = +k, mesh = instanced(models[name](), shapeMaterial(kind, reach), most, 3)
    if (shadow) { mesh.castShadow = true; mesh.customDepthMaterial = depthMaterial(kind, reach) }
    mesh.name = 'shops ' + name; ctx.scene.add(mesh); return { kind, mesh, reach }
  })
  const quad = new PlaneGeometry()
  // a letter mesh from the start, so that its shader is ready before the first atlas arrives (core/warm.ts)
  const spare = instanced(quad, textMaterial(null, head, 28), 1, 5); ctx.scene.add(spare)

  // ---- atlases: decoded off the main thread, uploaded a strip a frame
  const gl = ctx.renderer.getContext() as WebGL2RenderingContext
  // raw GL, putting back what three thinks is bound (renderer.resetState() would also forget the reversed depth buffer)
  const STORE = [gl.UNPACK_FLIP_Y_WEBGL, gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, gl.UNPACK_ALIGNMENT, gl.UNPACK_SKIP_ROWS]
  function withTexture(tex: WebGLTexture, work: () => void) {
    const bound = gl.getParameter(gl.TEXTURE_BINDING_2D), was = STORE.map(k => gl.getParameter(k))
    gl.bindTexture(gl.TEXTURE_2D, tex); work(); gl.bindTexture(gl.TEXTURE_2D, bound); STORE.forEach((k, i) => gl.pixelStorei(k, was[i]))
  }
  const uploads: { t: Data; tex: WebGLTexture; image: ImageBitmap; y: number }[] = []
  async function atlas(t: Data & { tile: Tile }) {
    t.state = 'coming'; loading++
    try {
      const blob = await fetch(`/tiles/shops/${t.tile.name}.png`).then(r => { if (!r.ok) throw new Error(String(r.status)); return r.blob() })
      const image = await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' })
      const tex = gl.createTexture()!
      withTexture(tex, () => {
        gl.texStorage2D(gl.TEXTURE_2D, 4, gl.R8, t.own.w, t.own.h)
        for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v)
      })
      uploads.push({ t, tex, image, y: 0 })
    } catch (e) { console.error('shops atlas failed', t.tile.name, e); loading-- }
  }
  function upload() {
    const u = uploads[0]; if (!u) return
    const high = Math.min(STRIP, u.t.own.h - u.y)
    withTexture(u.tex, () => {
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.pixelStorei(gl.UNPACK_SKIP_ROWS, u.y)
      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, u.y, u.t.own.w, high, gl.RED, gl.UNSIGNED_BYTE, u.image)
      if (u.y + high >= u.t.own.h) gl.generateMipmap(gl.TEXTURE_2D)
    })
    u.y += high
    if (u.y >= u.t.own.h) {
      u.image.close(); uploads.shift(); loading--
      const t = u.t
      if (t.state === 'coming') {
        t.atlas = new ExternalTexture(u.tex); t.state = 'here'
        t.mesh = instanced(quad, textMaterial(t.atlas, head, t.own.row), Math.min(t.most, TEXTS), 5); t.mesh.name = 'shops text'; ctx.scene.add(t.mesh); dirty = true
      } else gl.deleteTexture(u.tex)
    }
  }
  function free(t: Data) {
    if (t.mesh) { ctx.scene.remove(t.mesh); (t.mesh.material as Material).dispose(); t.mesh.geometry.dispose(); t.mesh.dispose(); t.mesh = undefined }
    if (t.atlas) { gl.deleteTexture((t.atlas as any).sourceTexture); t.atlas.dispose(); t.atlas = undefined }
    t.state = 'away'
  }

  const size = new Vector2(); let last = ''
  function refill(p: Vector3) {
    const near = (key: string) => { const [i, j] = key.split(',').map(Number); return Math.hypot(Math.max(i * CELL - p.x, 0, p.x - (i + 1) * CELL), Math.max(j * CELL - p.z, 0, p.z - (j + 1) * CELL)) }
    // the fill is only redone when the camera crosses into another quarter cell, across or up: hence the margin of one such step
    const margin = CELL / 4 * Math.SQRT2
    for (const s of shapes) {
      const list: [number, Bin][] = []
      for (const t of tiles.values()) for (const [key, map] of t.shapes) { const b = map.get(s.kind); if (!b) continue; const d = near(key); if (Math.hypot(d, Math.max(0, p.y - b.m[13] - 20)) < s.reach * range.value + margin) list.push([d, b]) }
      fill(s.mesh, list, 3, p, s.reach * range.value + margin)
    }
    for (const t of tiles.values()) if (t.mesh) {
      const list: [number, Bin][] = []
      for (const [key, b] of t.text) { const d = near(key); if (d < 600 * range.value + CELL / 2 && p.y < 800) list.push([d, b]) }
      fill(t.mesh, list, 5)
    }
    day.shadows++
  }
  return {
    name: 'shops', busy: () => source.busy() || loading > 0,
    update(_dt, camera) {
      px.value = 2 / (camera.projectionMatrix.elements[5] * ctx.renderer.getDrawingBufferSize(size).y)
      if (source.update(camera)) dirty = true
      const p = camera.position; if (range.value !== quality.range) { range.value = quality.range; dirty = true }
      for (const t of tiles.values()) {
        const d = Math.hypot(Math.max(t.tile.x - p.x, 0, p.x - t.tile.x - 1500), Math.max(t.tile.z - p.z, 0, p.z - t.tile.z - 1500), Math.max(0, p.y - 300))
        if (t.state === 'away' && t.most && d < ATLAS) atlas(t) // no letters, no picture
        else if (t.state !== 'away' && d > ATLAS + 300) { free(t); dirty = true }
      }
      upload()
      const key = `${Math.floor(p.x / (CELL / 4))},${Math.floor(p.z / (CELL / 4))},${Math.min(Math.floor(p.y / (CELL / 4)), 26)}`
      if (key !== last || dirty) { last = key; dirty = false; refill(p) }
    },
  }
}
export default make
