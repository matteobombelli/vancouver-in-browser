import { Box3, BoxGeometry, BufferAttribute, BufferGeometry, Color, DoubleSide, DynamicDrawUsage, Frustum, InstancedBufferAttribute, InstancedMesh, Matrix4, MeshStandardMaterial, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
import { hidden } from '../core/hidden'
import { offsets, parts, type Tile } from '../core/parts'
// Balconies from pipeline/balconies/pack.py. Three instanced meshes: slabs, rails (glass, pickets or concrete), and near by a few chairs and plants.
// Cells of 250 m are refilled into them: everything within NEAR (so the shadows are whole), farther out only what the camera sees.
// Tiles come and go with core/parts.ts; the meshes have a fixed size and the farthest cells are left out when they are full.
const CELL = 250, NEAR = 320, FAR = 900, STUFF = 130, MOST = 30000, THINGS = 4000, SLAB = .2, RAIL = 1.07
const LEFT = 1, RIGHT = 2

/** Depth shrinks back into the wall towards distance R, so nothing pops. */
const fade = (R: number) => `
{ float f = 1. - smoothstep(${(R * .8).toFixed(1)}, ${R.toFixed(1)}, distance(cameraPosition, instanceMatrix[3].xyz));
  transformed.z = mix(-.25, transformed.z, f); transformed.y *= step(.001, f); }`

/** Only the three faces that can show: the front, the side nearer the eye, and the bottom or the top. As it stands here (right side, bottom) it casts the shadow: that is drawn from the faces turned away from the sun. */
function slabGeometry() {
  const g = new BufferGeometry(), y = -SLAB, z0 = -.02, z1 = 1
  g.setAttribute('position', new BufferAttribute(new Float32Array([-.5, y, z1, .5, y, z1, .5, 0, z1, -.5, 0, z1, .5, y, z1, .5, y, z0, .5, 0, z0, .5, 0, z1, .5, y, z1, -.5, y, z1, -.5, y, z0, .5, y, z0]), 3))
  g.setAttribute('normal', new BufferAttribute(new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1, 0]), 3))
  return g.setIndex([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7, 8, 9, 10, 8, 10, 11])
}
/** Turns the side or the bottom round when the eye is on its other side. */
const turn = `#include <beginnormal_vertex>
vec3 toEye = cameraPosition - instanceMatrix[3].xyz; bool round_ = normal.x != 0. && dot(toEye, instanceMatrix[0].xyz) < 0. || normal.y != 0. && toEye.y > 0.; if (round_) objectNormal = -objectNormal;`
const turned = `
if (round_) { if (normal.x != 0.) transformed.xz = vec2(-transformed.x, .98 - transformed.z); else transformed.xy = vec2(-transformed.x, 0.); }`

function slabMaterial(R: number, open = false) {
  const m = new MeshStandardMaterial({ roughness: .85 })
  m.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>' + (open ? turned : '') + fade(R)); if (open) s.vertexShader = s.vertexShader.replace('#include <beginnormal_vertex>', turn) }
  m.customProgramCacheKey = () => `balcony slab ${R} ${open}`
  return share(m)
}

function railMaterial() {
  const m = new MeshStandardMaterial({ roughness: .5, transparent: true, side: DoubleSide })
  m.forceSinglePass = true; m.depthWrite = true
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
attribute float aSide; attribute vec4 aRail; varying vec2 vRail; flat varying vec3 vType;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
{ float w = length(instanceMatrix[0].xyz), d = length(instanceMatrix[2].xyz), flags = aRail.y;
  vRail = vec2(aSide == 0. ? (position.x + .5) * w : position.z * d, position.y);   // metres along the rail, above the slab
  vType = vec3(aRail.x, aRail.zw);
  if (aSide == 0.) transformed.z -= .03 / d; else transformed.x -= sign(position.x) * .03 / w;
  if ((aSide == 1. && mod(flags, 2.) < 1.) || (aSide == 2. && mod(floor(flags / 2.), 2.) < 1.)) transformed = vec3(0.); }` + fade(FAR))
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
varying vec2 vRail; flat varying vec3 vType;
float cover(float x, float w, float a, float b) { return clamp((min(x + .5 * w, b) - max(x - .5 * w, a)) / w, 0., 1.); }`)
      .replace('#include <color_fragment>', `
{ int type = int(vType.x + .5); float shade = .85 + .25 * vType.z / 255.;
  vec2 fw = max(fwidth(vRail), vec2(.003));
  float far = smoothstep(.04, .5, fw.x);                                          // far off the rail reads as one band
  float top = cover(vRail.y, fw.y, ${RAIL - .06}, ${RAIL.toFixed(2)});
  vec3 metal = fract(vType.y * .37) < .5 ? vec3(.32, .34, .35) : vec3(.06, .065, .07), c; float a;
  if (type < 2) {                                                                 // glass panels, posts, a thin top rail
    float post = cover(mod(vRail.x, 1.3), fw.x, 0., .045); post = mix(post, .045 / 1.3, far);
    float solid = max(top, post);
    vec3 glass = (type == 0 ? vec3(.27, .38, .39) : vec3(.07, .14, .16)) * shade;
    c = mix(glass, metal, solid); a = mix(mix(type == 0 ? .3 : .6, type == 0 ? .55 : .75, far), 1., solid);
  } else if (type == 2) {                                                         // pickets every 12 cm
    float bar = mix(cover(mod(vRail.x, .12), fw.x, 0., .028), .23, smoothstep(.025, .06, fw.x));
    float solid = max(max(top, cover(vRail.y, fw.y, .08, .13)), bar * step(.08, vRail.y));
    c = metal * 1.4; a = mix(solid, max(solid, .4), far);
  } else {                                                                        // concrete parapet with a coping
    c = vec3(.5, .48, .44) * shade * (1. + .18 * top - .3 * cover(vRail.y, fw.y, ${RAIL - .11}, ${RAIL - .06})); a = 1.;
  }
  if (a < .02) discard;
  diffuseColor = vec4(c, a); }`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vType.x < 1.5 ? .08 : roughness;')
  }
  m.customProgramCacheKey = () => 'balcony rail'
  return share(m)
}

/** Front (side 0), left (1) and right (2) of a rail round a 1 x RAIL x 1 balcony. */
function railGeometry() {
  const p: number[] = [], n: number[] = [], side: number[] = [], ix: number[] = []
  const quad = (s: number, a: number[], b: number[], normal: number[]) => {
    const k = p.length / 3
    p.push(a[0], 0, a[1], b[0], 0, b[1], b[0], RAIL, b[1], a[0], RAIL, a[1])
    for (let i = 0; i < 4; i++) { n.push(...normal); side.push(s) }
    ix.push(k, k + 1, k + 2, k, k + 2, k + 3)
  }
  quad(0, [-.5, 1], [.5, 1], [0, 0, 1]); quad(1, [-.5, 0], [-.5, 1], [-1, 0, 0]); quad(2, [.5, 1], [.5, 0], [1, 0, 0])
  const g = new BufferGeometry()
  g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3)); g.setAttribute('normal', new BufferAttribute(new Float32Array(n), 3))
  g.setAttribute('aSide', new BufferAttribute(new Float32Array(side), 1)); g.setIndex(ix)
  return g
}

interface Cell { tile: string; box: Box3; n: number; m: Float32Array; rail: Float32Array; col: Float32Array; things: number; tm: Float32Array; tc: Float32Array }

const rand = (a: number, b: number) => { const x = Math.sin(a * 127.1 + b * 311.7) * 43758.5453; return x - Math.floor(x) }

const make: LayerFactory = async ctx => {
  const cells = new Set<Cell>(), mat = new Matrix4(), t = new Matrix4(), colour = new Color(), v = new Vector3()
  let version = 0, off: Record<string, number> = {}, stride = 0

  function* add(tile: Tile, d: DataView) {
    const lists = new Map<string, { m: number[]; rail: number[]; col: number[]; tm: number[]; tc: number[]; box: Box3 }>()
    for (let o = 0; o < d.byteLength; o += stride) {
      const u8 = (k: string) => d.getUint8(o + off[k]), u16 = (k: string) => d.getUint16(o + off[k], true)
      const x = tile.x + d.getInt32(o + off.x, true) / 100, y = -10 + tile.up + u16('y') / 100, z = tile.z + d.getInt32(o + off.z, true) / 100
      const yaw = u16('yaw') / 65536 * Math.PI * 2, pitch = u16('pitch') / 1000, width = u16('width') / 100, depth = u8('depth') / 50
      const rail = u8('rail'), flags = u8('flags'), seed = u8('seed'), shade = u8('shade')
      const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`
      let c = lists.get(key); if (!c) lists.set(key, c = { m: [], rail: [], col: [], tm: [], tc: [], box: new Box3() })
      for (let i = 0; i < u8('n'); i++) {
        const fy = y + i * pitch
        colour.setRGB(.5, .48, .44).multiplyScalar(.82 + .34 * shade / 255)
        mat.makeRotationY(yaw).setPosition(x, fy, z)
        c.box.expandByPoint(v.set(x, fy, z))
        c.m.push(...t.copy(mat).scale(v.set(width, 1, depth)).elements); c.rail.push(rail, flags & (LEFT | RIGHT), seed, shade); c.col.push(colour.r, colour.g, colour.b)
        // what people keep out there: a chair, a plant or a bike, on about two balconies in five
        const r = rand(x + z, fy)
        if (r > .42) continue
        const along = (rand(fy, x) - .5) * Math.max(width - 1.4, 0), out = Math.min(depth - .35, .75)
        const put = (w: number, h: number, dp: number, du: number, up: number, hex: number) => {
          c!.tm.push(...t.copy(mat).multiply(new Matrix4().makeTranslation(along + du, up + h / 2, out)).scale(v.set(w, h, dp)).elements)
          colour.set(hex); c!.tc.push(colour.r, colour.g, colour.b)
        }
        const paint = [0xd8d4c8, 0x35393c, 0x8a5a36, 0x2f5d8a, 0x9c3b2e][Math.floor(rand(x, fy) * 5)]
        if (r < .2) { put(.5, .44, .48, 0, 0, paint); put(.5, .5, .07, 0, .44, paint) }        // chair
        else if (r < .34) { put(.34, .36, .34, 0, 0, 0x9a6248); put(.5, .62, .46, 0, .34, 0x3d6130) } // plant in a pot
        else if (width > 2.4) { put(1.55, .06, .05, 0, .55, paint); put(.55, .55, .05, -.55, .02, 0x17191b); put(.55, .55, .05, .55, .02, 0x17191b) } // bike
      }
      if ((o / stride) % 40 === 39) yield
    }
    for (const c of lists.values()) {
      cells.add({
        tile: tile.name, box: c.box.expandByScalar(5), n: c.rail.length / 4, m: new Float32Array(c.m), rail: new Float32Array(c.rail), col: new Float32Array(c.col),
        things: c.tm.length / 16, tm: new Float32Array(c.tm), tc: new Float32Array(c.tc),
      })
      version++
      yield
    }
  }
  const stream = await parts('balconies', FAR + 300, head => {
    off = offsets(head); stride = head.stride;
    return { add, drop: tile => { for (const c of cells) if (c.tile === tile.name) cells.delete(c); version++ } }
  })

  const mesh = (g: BufferGeometry, m: MeshStandardMaterial, n: number) => {
    const o = new InstancedMesh(g, m, n)
    o.instanceMatrix.setUsage(DynamicDrawUsage); o.receiveShadow = true; o.frustumCulled = false; o.count = 0; o.visible = false; ctx.scene.add(o)
    return o
  }
  // a unit slab: 1 wide, its top at 0, from just inside the wall out to 1
  const slabs = mesh(slabGeometry(), slabMaterial(FAR, true), MOST)
  slabs.castShadow = true
  slabs.instanceColor = new InstancedBufferAttribute(new Float32Array(MOST * 3), 3)
  const rg = railGeometry(), aRail = new InstancedBufferAttribute(new Float32Array(MOST * 4), 4)
  rg.setAttribute('aRail', aRail)
  const rails = mesh(rg, railMaterial(), MOST)
  const things = mesh(new BoxGeometry(1, 1, 1), slabMaterial(STUFF), THINGS)
  things.instanceColor = new InstancedBufferAttribute(new Float32Array(THINGS * 3), 3)

  const frustum = new Frustum(), view = new Matrix4()
  let last = '', lastNear = '', id = 0, filled = 0, filledWith = -1, drawn = new Set<number>()
  const ids = new WeakMap<Cell, number>(), used = (a: InstancedBufferAttribute, n: number) => { a.clearUpdateRanges(); a.addUpdateRange(0, n * a.itemSize); a.needsUpdate = true }
  return {
    name: 'balconies',
    busy: stream.busy,
    update(_dt, camera) {
      stream.update(camera)
      frustum.setFromProjectionMatrix(view.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse), camera.coordinateSystem, ctx.camera.reversedDepth)
      const show: { c: Cell; d: number; seen: boolean }[] = []
      let key = version + ':', near = version + ':'; const list = new Set<number>()
      for (const c of cells) {
        const d = c.box.distanceToPoint(camera.position)
        if (d > FAR) continue
        const seen = frustum.intersectsBox(c.box)
        if (d > NEAR && !seen) continue
        let i = ids.get(c); if (i === undefined) ids.set(c, i = id++)
        if (d > NEAR && hidden(ctx, 'balconies/' + i, [c.box.min.x, c.box.min.y, c.box.min.z, c.box.max.x, c.box.max.y, c.box.max.z])) continue
        show.push({ c, d, seen }); list.add(i); key += i + ' '
        if (d <= NEAR) near += i + ' '
        if (d <= STUFF && seen) key += 's '
      }
      const now = performance.now(); if (key === last || now - filled < 1000 && filledWith === version && [...list].every(i => drawn.has(i))) return // something only went out of sight: no hurry
      last = key; filled = now; drawn = list; filledWith = version
      show.sort((a, b) => a.d - b.d)
      let n = 0, k = 0
      for (const { c, d, seen } of show) {
        if (n + c.n <= MOST) {
          slabs.instanceMatrix.array.set(c.m, n * 16); rails.instanceMatrix.array.set(c.m, n * 16)
          slabs.instanceColor!.array.set(c.col, n * 3); aRail.array.set(c.rail, n * 4); n += c.n
        }
        if (d <= STUFF && seen && k + c.things <= THINGS) { things.instanceMatrix.array.set(c.tm, k * 16); things.instanceColor!.array.set(c.tc, k * 3); k += c.things }
      }
      slabs.count = rails.count = n; things.count = k
      for (const o of [slabs, rails, things]) { o.visible = o.count > 0; used(o.instanceMatrix, o.count) }
      used(slabs.instanceColor!, n); used(aRail, n); used(things.instanceColor!, k)
      if (near !== lastNear) { lastNear = near; day.shadows++ }   // the sky layer redraws the shadows
    },
  }
}
export default make
