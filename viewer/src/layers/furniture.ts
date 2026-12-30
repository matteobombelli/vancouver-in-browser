import { BufferAttribute, BufferGeometry, CanvasTexture, Color, CustomBlending, DataTexture, DynamicDrawUsage, InstancedBufferAttribute, InstancedMesh, Matrix4, MaxEquation, MeshStandardMaterial, OneFactor, SRGBColorSpace, Vector3, ZeroFactor } from 'three'
import type { LayerFactory } from '../core/types'
import { share } from '../core/day'
import { offsets, parts, type Tile } from '../core/parts'
import { quality } from '../core/quality'
import { kit } from '../layers-lib/things/kit'
import { CART, MODELS, type Name, NEWS } from '../layers-lib/things/models'
// Street furniture, one file per source tile (pipeline/furniture/pack.py). The shapes are in layers-lib/things/models.ts, front or arm along -z; which of their levels is drawn where, in things/kit.ts.
// Only what bears lettering (signs, street names) and the panes of the bus shelters are drawn here.
const CELL = 125, FAR = 600
const CAPS = [0xb3211b, 0x1f5fc4, 0x2c8a3a, 0xe8c21c, 0xb3211b, 0xdfe6f2], BIKES = [0xc02a22, 0x2258b5, 0x1b1d20, 0xe6e6e0, 0x178f86, 0xe0a81c, 0x2f7d3a, 0x7d858c]
const rgb = (l: number[]) => l.map(c => new Color(c).toArray()), caps = rgb(CAPS), bikes = rgb(BIKES), carts = rgb(CART), news = rgb(NEWS)
/** Records that are simply one model. */
const PLAIN: Record<string, Name> = { beacon: 'beacon', bench: 'bench', bench_stop: 'bench', bus_stop: 'bus_stop', waste_basket: 'basket', bin_stop: 'basket', bollard: 'bollard', line_bollard: 'bollard', post_box: 'post_box', paystation: 'paystation', mapstand: 'mapstand', drinking: 'drinking', washroom: 'washroom', panel: 'panel',
  dock_post: 'dock_post', billboard: 'billboard', vending: 'vending', atm: 'atm', planter: 'planter', gate: 'gate', infoboard: 'infoboard', soffit: 'soffit' }

// ---- signs: one atlas, one plate per instance with a face on each side
// Street names are drawn into SLOTS places as their blades come near, the least lately needed making way; the rest of the atlas never changes.
const SW = 1024, SH = 1024, SLOTS = 40
function atlas() {
  const c = Object.assign(document.createElement('canvas'), { width: SW, height: SH }), g = c.getContext('2d')!
  const rects: Record<string, number[]> = {}
  const rect = (x: number, y: number, w: number, h: number) => [(x + 1) / SW, 1 - (y + h - 1) / SH, (w - 2) / SW, (h - 2) / SH]
  const at = (key: string, x: number, y: number, w: number, h: number, draw: () => void) => {
    g.save(); g.translate(x, y); g.beginPath(); g.rect(0, 0, w, h); g.clip(); draw(); g.restore()
    rects[key] = rect(x, y, w, h)
  }
  const fill = (c: string, x: number, y: number, w: number, h: number) => { g.fillStyle = c; g.fillRect(x, y, w, h) }
  const text = (s: string, x: number, y: number, size: number, colour: string, max: number) => {
    g.fillStyle = colour; g.font = `600 ${size}px "Helvetica Neue", Arial, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(s, x, y, max)
  }
  const y0 = 512
  at('stop', 0, y0, 256, 256, () => {
    const oct = (r: number, c: string) => { g.beginPath(); for (let i = 0; i < 8; i++) { const a = (i + .5) * Math.PI / 4; g.lineTo(128 + r * Math.cos(a), 128 + r * Math.sin(a)) } g.fillStyle = c; g.fill() }
    oct(136, '#fff'); oct(122, '#b81f1a'); text('STOP', 128, 132, 84, '#fff', 210)
  })
  at('back', 256, y0, 256, 256, () => { g.beginPath(); for (let i = 0; i < 8; i++) { const a = (i + .5) * Math.PI / 4; g.lineTo(128 + 136 * Math.cos(a), 128 + 136 * Math.sin(a)) } g.fillStyle = '#8d9295'; g.fill() })
  for (const [key, x, dir] of [['left', 0, -1], ['right', 512, 1]] as const) at(key, x, y0 + 256, 512, 170, () => {
    fill('#111', 0, 0, 512, 170); g.fillStyle = '#fff'; g.translate(256, 85); g.scale(dir, 1)
    g.beginPath(); for (const [px, py] of [[-230, -34], [110, -34], [110, -72], [236, 0], [110, 72], [110, 34], [-230, 34]]) g.lineTo(px, py); g.fill()
    g.scale(dir, 1); text('ONE WAY', -28 * dir, 3, 46, '#111', 300)
  })
  at('noparking', 512, y0, 180, 256, () => {
    fill('#f2f2ee', 0, 0, 180, 256); g.strokeStyle = '#c0261f'; g.lineWidth = 14; g.beginPath(); g.arc(90, 90, 62, 0, 7); g.stroke(); text('P', 90, 94, 90, '#111', 100)
    g.beginPath(); g.moveTo(46, 46); g.lineTo(134, 134); g.stroke(); text('ANYTIME', 90, 200, 36, '#c0261f', 160)
  })
  at('disabled', 704, y0, 180, 256, () => {
    fill('#1d5fa8', 0, 0, 180, 256); g.strokeStyle = g.fillStyle = '#fff'; g.lineWidth = 16; g.beginPath(); g.arc(86, 134, 46, .3, 4.6); g.stroke()
    g.beginPath(); g.arc(82, 46, 19, 0, 7); g.fill(); g.beginPath(); g.moveTo(82, 68); g.lineTo(86, 124); g.lineTo(130, 124); g.lineTo(146, 168); g.stroke(); text('PERMIT', 90, 222, 34, '#fff', 160)
  })
  at('zone', 896, y0 + 256, 120, 170, () => { fill('#f2f2ee', 0, 0, 120, 170); fill('#1d5fa8', 6, 6, 108, 92); text('P', 60, 54, 76, '#fff', 90); text('PAY BY', 60, 120, 26, '#111', 108); text('PHONE', 60, 148, 26, '#111', 108) })
  at('grey', 896, y0, 120, 256, () => fill('#8d9295', 0, 0, 120, 256))
  const map = new CanvasTexture(c); map.colorSpace = SRGBColorSpace; map.anisotropy = 8
  const slot = new Map<string, number>(), used = Array<number>(SLOTS).fill(0), held = Array<string>(SLOTS).fill('')
  /** The rectangle of this name, drawing it if need be; `stamp` is the current refill. Null if every place is in use. */
  const named = (name: string, stamp: number) => {
    let i = slot.get(name)
    if (i === undefined) {
      i = used.indexOf(Math.min(...used)); if (used[i] === stamp) return null
      slot.delete(held[i]); held[i] = name; slot.set(name, i)
      g.save(); g.translate(i % 4 * 256, Math.floor(i / 4) * 51); g.scale(.5, 51 / 64)
      fill('#0b6b45', 0, 0, 512, 64); g.strokeStyle = '#fff'; g.lineWidth = 3; g.strokeRect(4, 4, 504, 56); text(name, 256, 34, 44, '#fff', 480); g.restore()
      map.needsUpdate = true
    }
    used[i] = stamp
    return rect(i % 4 * 256, Math.floor(i / 4) * 51, 256, 51)
  }
  return { map, rects, named }
}
const plate = () => {
  const p = [-.5, -.5, 0, .5, -.5, 0, .5, .5, 0, -.5, .5, 0], uv = [0, 0, 1, 0, 1, 1, 0, 1]
  // front faces -z (so its left is at +x), back faces +z
  const pos: number[] = [], t: number[] = [], nor: number[] = [], side: number[] = []
  for (const s of [0, 1]) for (const i of [0, 1, 2, 0, 2, 3]) {
    pos.push((s ? 1 : -1) * p[i * 3], p[i * 3 + 1], s ? .008 : -.008); t.push(uv[i * 2], uv[i * 2 + 1]); nor.push(0, 0, s ? 1 : -1); side.push(s)
  }
  const g = new BufferGeometry(), a = (n: string, v: number[], k: number) => g.setAttribute(n, new BufferAttribute(new Float32Array(v), k))
  a('position', pos, 3); a('uv', t, 2); a('normal', nor, 3); a('side', side, 1); return g
}

interface Put { m: Matrix4; data: number[]; blade?: string }
const make: LayerFactory = async ctx => {
  const signs = atlas(), things = kit(ctx, 'furniture', MODELS)
  // ---- plates: [draw distance, most drawn]
  const flat = (most: number, mat: MeshStandardMaterial) => { const m = new InstancedMesh(plate(), share(mat), most); m.instanceMatrix.setUsage(DynamicDrawUsage); m.count = 0; m.visible = m.frustumCulled = false; ctx.scene.add(m); return m }
  // the glass of the shelters is drawn as a sign with a white one on it: with a program of its own it took as long again. Both have to be `not opaque` for that, which for the signs is a way of blending that changes nothing
  const text = new MeshStandardMaterial({ roughness: .5, map: signs.map, alphaTest: .5, blending: CustomBlending, blendSrc: OneFactor, blendDst: ZeroFactor, blendEquationAlpha: MaxEquation, blendSrcAlpha: OneFactor, blendDstAlpha: OneFactor }), GLASS = 300, SIGN = 180, white = new DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1), glass = new MeshStandardMaterial({ color: 0x9fc3c8, roughness: .08, metalness: .3, transparent: true, opacity: .28, depthWrite: false, map: white, alphaTest: .01 })
  glass.onBeforeCompile = text.onBeforeCompile = s => { s.vertexShader = 'attribute float side; attribute vec4 rectF, rectB; attribute vec2 plateSize;\n' + s.vertexShader.replace('#include <uv_vertex>', '#include <uv_vertex>\n{ vec4 r = side < .5 ? rectF : rectB; vMapUv = r.xy + uv * r.zw; }').replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed.xy *= plateSize;') }
  glass.customProgramCacheKey = text.customProgramCacheKey = () => 'furniture sign'
  const boards = flat(700, text), panes = flat(150, glass); boards.name = 'furniture signs'; panes.name = 'furniture glass'
  for (const [k, n] of [['rectF', 4], ['rectB', 4], ['plateSize', 2]] as const) { boards.geometry.setAttribute(k, new InstancedBufferAttribute(new Float32Array(boards.instanceMatrix.count * n), n).setUsage(DynamicDrawUsage)); panes.geometry.setAttribute(k, new InstancedBufferAttribute(new Float32Array(panes.instanceMatrix.count * n).fill(1), n)) }
  white.needsUpdate = true
  const plates = new Map<string, Map<string, { boards: Put[]; panes: Matrix4[] }>>() // cell -> tile -> what is there

  const tiles = await parts('furniture', FAR + 300, head => {
    const off = offsets(head), kinds: string[] = head.units.kind, [sx, sy, sz] = head.scale, pad: number = head.pad
    return {
      *add(t: Tile, d: DataView) {
        const names: string[] = t.own?.names ?? [], poles = new Map<string, number[]>() // where each signal pole stands -> its height and arm
        const turn = new Matrix4(), m = new Matrix4(), v = new Vector3(), at = new Vector3(), s = new Vector3()
        for (let i = 0; i * head.stride < d.byteLength; i++) {
          if (i % 300 === 299) yield
          const o = i * head.stride, x = t.x - pad + d.getUint16(o + off.x, true) * sx, y = d.getUint16(o + off.y, true) * sy - 10 + t.up, z = t.z - pad + d.getUint16(o + off.z, true) * sz
          const kind = kinds[d.getUint8(o + off.kind)], h = d.getUint8(o + off.heading), yaw = -h / 256 * Math.PI * 2, height = d.getUint8(o + off.height) * head.units.height, seed = d.getUint8(o + off.seed)
          const pole = () => `${d.getUint16(o + off.x, true)},${d.getUint16(o + off.z, true)},${h}`; turn.makeRotationY(yaw); at.set(x, y, z)
          /** A copy `side` metres to the thing's right, `up` above and `back` behind it, stretched, turned by `more`. */
          const put = (name: Name, side = 0, up = 0, back = 0, colour?: ArrayLike<number>, wide = 1, high = 1, deep = 1, more = 0) => {
            v.set(side, up, back).applyMatrix4(turn).add(at); things.put(name, m.makeRotationY(yaw + more).scale(s.set(wide, high, deep)).setPosition(v), colour)
          }
          const here = () => { const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`; let c = plates.get(key); if (!c) plates.set(key, c = new Map()); let l = c.get(t.name); if (!l) c.set(t.name, l = { boards: [], panes: [] }); return l }
          const sign = (w: number, ht: number, up: number, front: string, back: string, high: number) => {
            put('signpost', 0, 0, 0, undefined, 1, high); here().boards.push({ data: [...signs.rects[front], ...signs.rects[back], w, ht], m: new Matrix4().makeRotationY(yaw).setPosition(v.set(0, up, -.036).applyMatrix4(turn).add(at)) })
          }
          if (kind in PLAIN) put(PLAIN[kind])
          else if (kind === 'lamp') put('lamp', 0, 0, 0, undefined, 1, height / 9)
          else if (kind === 'post') put('post', 0, 0, 0, undefined, 1, height / 4.5)
          else if (kind === 'signal') { put('signalPole', 0, 0, 0, undefined, 1, height / 6.5); put('arm', 0, height - .25, 0, undefined, 1, 1, seed * .1); poles.set(pole(), [height, seed * .1]) }
          else if (kind === 'phase') { // one record per signal pole: its heads hang where the pole's arm puts them
            const code = Math.round(height * 10), data = [seed, code >> 4, code & 15], p = poles.get(pole()); if (!p) continue
            const [ph, arm] = p; put('head', 0, ph - .7, .3 - arm, data); if (arm > 5) put('head', 0, ph - .7, -arm * .55, data); put('head', -.28, 3.6, 0, data); put('ped', 0, 0, 0, data)
          } else if (kind === 'hydrant') put('hydrant', 0, 0, 0, caps[seed] ?? caps[0])
          else if (kind === 'meter' && (seed & 3) === 2) sign(.3, .43, 2, 'zone', 'grey', .85) // pay by phone: a plate and no meter
          else if (kind === 'meter') put(seed & 3 ? 'twin' : 'meter')
          else if (kind === 'bicycle_parking') {
            put(seed & 1 ? 'rackRing' : 'rackU'); const n = seed >> 1 & 3, c = seed >> 3 & 7
            for (let k = 0; k < n; k++) { const flip = (c + k) & 1; put('bike', flip ? -.05 : .05, 0, k ? .17 : -.17, bikes[(c + k * 3) % 8], 1, 1, 1, flip ? Math.PI : 0) } // leaning on it on either side, turned as its rider left it
          } else if (kind === 'dock') { put('dock'); if (seed & 1) put('share', 0, 0, .1) }
          else if (kind === 'cart') put('cart', 0, 0, 0, carts[seed % 6])
          else if (kind === 'newsbox') put('newsbox', 0, 0, 0, news[seed % 6])
          else if (kind === 'art') put(`art${seed & 3}` as Name)
          else if (kind === 'cctv') put('cctv', 0, height)
          else if (kind === 'basin') { put('basin', 0, 0, 0, undefined, height, 1, height); put('jet') }
          else if (kind === 'shelter') { put(seed & 1 ? 'shelterSeat' : 'shelter')
            for (const [px, pz, w, q] of [[0, .63, 3.05, 0], [1.55, .08, 1.05, 1]]) here().panes.push(new Matrix4().makeRotationY(yaw + q * Math.PI / 2).scale(s.set(w, 1.62, 1)).setPosition(v.set(px, 1.28, pz).applyMatrix4(turn).add(at)))
          } else if (kind === 'fence' || kind === 'handrail' || kind === 'grate') { // these lie on the slope: fences and rails along their length, grates along their depth
            const rise = (seed - 128) / 200, c = Math.cos(yaw), n = Math.sin(yaw), along = (name: Name, p: number, L: number) => { m.set(c * L, 0, n, x + c * p, rise * L, 1, 0, y + rise * p, -n * L, 0, c, z - n * p, 0, 0, 0, 1); things.put(name, m) }
            if (kind === 'grate') { m.set(c, 0, n, x, 0, 1, -rise, y, -n, 0, c, z, 0, 0, 0, 1); things.put('grate', m) }
            else if (kind === 'handrail') { along('rail', 0, height); for (const e of [-1, 1]) along('railPost', e * (height / 2 - .03), 1) }
            else { const k = Math.max(1, Math.round(height)), L = height / k; for (let j = 0; j < k; j++) along('fence', (j + .5) * L - height / 2, L); along('end', height / 2, 1) }
          } else if (kind === 'stop_sign') sign(.76, .76, 2.2, 'stop', 'back', .99)
          else if (kind === 'oneway_sign') sign(.92, .3, 2.4, 'right', 'left', 1) // the arrow runs the way the traffic does; heading is the face turned to the right of that travel
          else if (kind === 'noparking_sign') sign(.3, .43, 2.1, 'noparking', 'grey', .9)
          else if (kind === 'disabled_sign') sign(.3, .43, 2.1, 'disabled', 'grey', .9)
          else if (kind === 'blade' && names[seed]) // heading = along the street named: the plate lies in that direction, clear of the pole
            here().boards.push({ blade: names[seed], data: [0, 0, 0, 0, 0, 0, 0, 0, 1.15, .23], m: new Matrix4().makeRotationY(yaw + Math.PI / 2).setPosition(v.set(0, height, -.72).applyMatrix4(turn).add(at)) })
        }
        yield
        things.done(t.name)
      },
      drop(t: Tile) { things.drop(t.name); for (const [k, c] of plates) if (c.delete(t.name) && !c.size) plates.delete(k) },
    }
  })

  // nearest cells first, so that a full buffer drops the farthest
  const R = Math.ceil(GLASS / CELL), ring: [number, number][] = []; for (let a = -R; a <= R; a++) for (let b = -R; b <= R; b++) ring.push([a, b])
  ring.sort((p, q) => Math.hypot(...p) - Math.hypot(...q)); let last = '', stamp = 0
  function refill(ci: number, cj: number, high: boolean) {
    stamp++; boards.count = panes.count = 0; const A = boards.geometry.attributes, near = Math.ceil(SIGN * quality.range / CELL)
    if (!high) for (const [a, b] of ring) for (const c of plates.get(`${ci + a},${cj + b}`)?.values() ?? []) {
      for (const g of c.panes) if (panes.count < panes.instanceMatrix.count) panes.setMatrixAt(panes.count++, g)
      if (Math.max(Math.abs(a), Math.abs(b)) <= near) for (const { m, data, blade } of c.boards) {
        if (boards.count >= boards.instanceMatrix.count) break
        const rect = blade ? signs.named(blade, stamp) : null; if (blade && !rect) continue
        const n = boards.count++; boards.setMatrixAt(n, m); A.rectF.array.set(rect ?? data.slice(0, 4), n * 4); A.rectB.array.set(rect ?? data.slice(4, 8), n * 4); A.plateSize.array.set(data.slice(8), n * 2)
      }
    }
    for (const m of [boards, panes]) { m.visible = m.count > 0; m.instanceMatrix.needsUpdate = true }
    for (const k of ['rectF', 'rectB', 'plateSize']) A[k].needsUpdate = true
  }
  return {
    name: 'furniture', busy: tiles.busy,
    update(_dt, camera) {
      const changed = tiles.update(camera), p = camera.position, ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), high = p.y > 500, key = high ? 'high' : `${ci},${cj},${quality.range}`
      if (key !== last || changed) { last = key; refill(ci, cj, high) }
      things.update(camera)
    },
  }
}
export default make
