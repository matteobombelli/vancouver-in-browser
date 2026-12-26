import { BoxGeometry, BufferAttribute, BufferGeometry, Color, CylinderGeometry, CircleGeometry, ConeGeometry, InstancedBufferAttribute, InstancedMesh, Matrix4, Mesh, PlaneGeometry, Points, PointsMaterial, Sphere, Vector3 } from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
import { day } from '../core/day'
import { fittingMaterial, WHAT } from '../layers-lib/fittings'
// Roof units and parapets from pipeline/rooftops/pack.py. Each 500 m leaf is one mesh: its parapet tile with the leaf's units baked in, ordered
// plain units, plain big things, parapets, big things, units, small things, so that every distance draws one stretch of it.
const BIG = 1300, MID = 650, SMALL = 250, PLAIN = 350, RIM = 650, LEAF = 500 // PLAIN: from here a unit is only a box; RIM: parapets, thinner than a pixel from 400 m

const paint = (g: BufferGeometry, hex: number) => {
  const c = new Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3)
  for (let i = 0; i < n; i++) c.toArray(a, i * 3)
  g.deleteAttribute('uv'); g.deleteAttribute('normal'); return g.setAttribute('color', new BufferAttribute(a, 3))
}
// models fill x -.5...5, y 0..1, z -.5...5 and are stretched to the measured width, height and depth. Colours multiply the unit's tint.
const WHITE = 0xffffff, SHADE = 0xbbbbbb, DARK = 0x4a4a4a, BLACK = 0x2a2a2a
const box = (c: number, w: number, h: number, d: number, x = 0, y = h / 2, z = 0) => paint(new BoxGeometry(w, h, d).translate(x, y, z), c)
const tube = (c: number, rx: number, rz: number, y0: number, y1: number, sides: number, x = 0) => paint(new CylinderGeometry(1, 1, y1 - y0, sides, 1, true).scale(rx, 1, rz).translate(x, (y0 + y1) / 2, 0), c)
const disc = (c: number, rx: number, rz: number, y: number, sides: number, x = 0) => paint(new CircleGeometry(1, sides).rotateX(-Math.PI / 2).scale(rx, 1, rz).translate(x, y, 0), c)
/** A dark slat on the side face `side` (0..3: +z, +x, -z, -x) of a box of half width hw. */
const slat = (c: number, side: number, y: number, h: number, w = .8, hw = .5) => paint(new PlaneGeometry(w, h).translate(0, y, hw + .006).rotateY(side * Math.PI / 2), c)
const louvres = (sides: number[], y0: number) => sides.flatMap(s => [0, 1].map(k => slat(DARK, s, y0 + k * .17, .08)))
const join = (...g: BufferGeometry[]) => mergeGeometries(g)!
const MODELS: Record<string, () => BufferGeometry> = {
  vent: () => join(tube(SHADE, .3, .3, 0, .75, 6), paint(new ConeGeometry(.5, .25, 6).translate(0, .87, 0), WHITE), disc(BLACK, .46, .46, .751, 6)),
  duct: () => join(box(WHITE, 1, .45, .8, 0, .72), box(SHADE, .1, .95, .8, -.45), box(DARK, .05, .5, .6, .05), box(DARK, .05, .5, .6, .4)),
  ahu: () => join(box(DARK, .94, .12, .94), box(WHITE, 1, .74, 1, 0, .49), ...[-.24, .24].flatMap(x => [tube(SHADE, .19, .36, .86, .99, 6, x), disc(BLACK, .19, .36, .965, 6, x)]), ...louvres([0, 2], .28)),
  tower: () => join(box(WHITE, 1, .72, 1), tube(SHADE, .42, .42, .72, 1, 10), disc(BLACK, .41, .41, .95, 10), disc(DARK, .08, .08, .96, 6), ...louvres([0, 1, 2, 3], .14)),
  hut: () => join(box(WHITE, .985, .93, .985), box(0xdddddd, 1, .07, 1, 0, .965), slat(DARK, 0, .36, .72, .16, .4925), slat(SHADE, 2, .55, .22, .4, .4925)),
  tank: () => join(tube(WHITE, .5, .5, .14, .9, 9), paint(new ConeGeometry(.5, .1, 9, 1, true).translate(0, .95, 0), SHADE), box(DARK, .8, .16, .14, 0, .08, .24), box(DARK, .8, .16, .14, 0, .08, -.24),
    ...[-.08, .08].map(x => box(DARK, .02, .9, .02, x, .45, .5)), ...[.25, .45, .65, .85].map(y => paint(new PlaneGeometry(.16, .025).translate(0, y, .505), DARK))),
  mast: () => join(tube(WHITE, .06, .06, 0, 1, 4), box(SHADE, .9, .012, .05, 0, .82), box(SHADE, .6, .012, .05, 0, .93), box(DARK, .3, .03, .3)),
  skylight: () => join(box(WHITE, 1, .4, 1), paint(new ConeGeometry(Math.SQRT1_2 * .9, .6, 4, 1, true).rotateY(Math.PI / 4).translate(0, .7, 0), 0x56707c)),
  drain: () => disc(SHADE, .5, .5, 1, 8),
  hatch: () => join(box(WHITE, 1, .85, 1), box(DARK, .3, .15, .06, 0, .925, .25)),
}

/** The same things from afar: five faces with the average colour of what is on them. Those missing here are simple enough. */
const boxy = (side: number, top: number) => { const g = box(side, 1, 1, 1), c = new Color(top); g.setIndex([...g.index!.array].filter((_, i) => i < 18 || i > 23)); for (let i = 8; i < 12; i++) c.toArray(g.attributes.color.array, i * 3); return g }
const PLAINLY: Record<string, () => BufferGeometry> = {
  duct: () => boxy(0xd8d8d8, WHITE), ahu: () => boxy(0xd0d0d0, 0xc0c0c0), tower: () => boxy(0xc8c8c8, 0x9a9a9a), hut: () => boxy(0xf6f6f6, 0xdddddd),
  tank: () => join(tube(WHITE, .5, .5, 0, .93, 6), disc(SHADE, .5, .5, .93, 6)), mast: () => tube(WHITE, .06, .06, 0, 1, 3),
}
interface Unit { x: number; y: number; z: number; w: number; d: number; h: number; a: number; kind: string; rgb: Color; fade: number }
const make: LayerFactory = async ctx => {
  const head = await (await fetch('/tiles/rooftops/index.json')).json()
  // each leaf's file carries its own units (mesh.userData): 14 bytes each, see pipeline/rooftops/scene.py
  function read({ units, offset }: { units: string; offset: number[] }) {
    const raw = atob(units || ''), bytes = new DataView(Uint8Array.from(raw, c => c.charCodeAt(0)).buffer), list: Unit[] = []
    for (let o = 0; o < bytes.byteLength; o += head.stride) {
      const p = (k: number) => offset[k] + bytes.getUint16(o + 2 * k, true) / head.scale[k], u8 = (k: number) => bytes.getUint8(o + k)
      const w = u8(6) / 10, d = u8(7) / 10, h = u8(8) / 10, found = head.kinds[u8(10) & 127], kind = found === 'ahu' && w > 2.4 * d ? 'duct' : found   // a long narrow unit is a pipe run: fans would smear
      const fade = kind === 'hut' || Math.max(w, d) >= 5 || h >= 2.6 && kind !== 'mast' ? BIG : ['vent', 'drain', 'hatch'].includes(kind) || Math.max(w, d, h) < 1.2 ? SMALL : MID
      list.push({ x: p(0), y: p(1), z: p(2), w, d, h, a: u8(9) / 256 * Math.PI * 2, kind, fade, rgb: new Color(`rgb(${u8(11)},${u8(12)},${u8(13)})`) })
    }
    return list.sort((a, b) => b.fade - a.fade)
  }
  const models = Object.fromEntries(Object.entries(MODELS).map(([k, f]) => [k, f()])), plain = Object.fromEntries(Object.keys(MODELS).map(k => [k, PLAINLY[k]?.() ?? models[k]]))

  const mat = fittingMaterial(WHAT.unit, 0) // each unit shrinks into its own foot toward its draw distance

  const leaves = new Set<InstancedMesh>(), m = new Matrix4(), v = new Vector3()
  function* bake(mesh: Mesh, name: string) {
    const [e, n] = name.split('_').map(Number), ox = e - 491000, oz = 5456000 - n
    mesh.updateWorldMatrix(true, false)
    const rim = mesh.geometry, list = read(mesh.userData.units ? mesh.userData as any : mesh.parent!.userData as any), rimV = rim.attributes.position.count
    let verts = rimV, tris = rim.index!.count
    for (const u of list) for (const g of u.fade === SMALL ? [models[u.kind]] : [models[u.kind], plain[u.kind]]) { verts += g.attributes.position.count; tris += g.index!.count }
    yield
    const pos = new Float32Array(verts * 3), col = new Float32Array(verts * 3), fade = new Float32Array(verts * 4), index = new Uint32Array(tris)
    const rp = rim.attributes.position, rc = rim.attributes.color, linear = (s: number) => Math.pow(s, 2.2)
    for (let i = 0; i < rimV; i++) {
      if (i % 2000 === 1999) yield
      v.fromBufferAttribute(rp, i).applyMatrix4(mesh.matrixWorld)
      pos.set([v.x - ox, v.y, v.z - oz], i * 3); fade.set([v.x - ox, v.y - 1.2, v.z - oz, RIM], i * 4); col.set([linear(rc.getX(i)), linear(rc.getY(i)), linear(rc.getZ(i))], i * 3)
    }
    let k = rimV, t = 0, puts = 0; const end: number[] = [] // where each stretch ends: plain units, plain big things, parapets, big things, units, small things
    const put = (u: Unit, g: BufferGeometry) => {
      const p = g.attributes.position.array, c = g.attributes.color.array, ix = g.index!.array
      const cos = Math.cos(u.a), sin = Math.sin(u.a), x = u.x - ox, z = u.z - oz
      for (let i = 0; i < ix.length; i++) index[t++] = ix[i] + k
      for (let i = 0; i < p.length; i += 3, k++) {
        const a = p[i] * u.w, b = p[i + 2] * u.d
        pos[k * 3] = x + a * cos + b * sin; pos[k * 3 + 1] = u.y + p[i + 1] * u.h; pos[k * 3 + 2] = z - a * sin + b * cos
        col[k * 3] = c[i] * u.rgb.r; col[k * 3 + 1] = c[i + 1] * u.rgb.g; col[k * 3 + 2] = c[i + 2] * u.rgb.b
        fade[k * 4] = x; fade[k * 4 + 1] = u.y; fade[k * 4 + 2] = z; fade[k * 4 + 3] = u.fade
      }
    }
    for (const f of [MID, BIG]) { for (const u of list) if (u.fade === f) { put(u, plain[u.kind]); if (!(++puts % 40)) yield } end.push(t) }
    for (let i = 0; i < rim.index!.count; i++) index[t++] = rim.index!.getX(i)
    end.push(t)
    for (const f of [BIG, MID, SMALL]) { for (const u of list) if (u.fade === f) { put(u, models[u.kind]); if (!(++puts % 40)) yield } end.push(t) }
    const out = new BufferGeometry().setIndex(new BufferAttribute(index, 1))
    out.setAttribute('position', new BufferAttribute(pos, 3)); out.setAttribute('color', new BufferAttribute(col, 3)); out.setAttribute('aInfo', new BufferAttribute(fade, 4))
    out.setAttribute('normal', new InstancedBufferAttribute(new Float32Array([0, 1, 0]), 3)) // one for all: the shader takes the real one from the triangle
    if (!rim.boundingBox) rim.computeBoundingBox(); out.boundingBox = rim.boundingBox!.clone().applyMatrix4(mesh.matrixWorld).translate(v.set(-ox, 0, -oz)); for (const u of list) for (const s of [-4, 4]) out.boundingBox.expandByPoint(v.set(u.x - ox + s, u.y + (s > 0 ? u.h : 0), u.z - oz + s))
    out.boundingSphere = out.boundingBox.getBoundingSphere(new Sphere())
    // the mesh now holds world axes about the leaf's corner
    mesh.parent!.updateWorldMatrix(true, false)
    m.copy(mesh.parent!.matrixWorld).invert().multiply(new Matrix4().makeTranslation(ox, 0, oz)).decompose(mesh.position, mesh.quaternion, mesh.scale)
    // one instance, so that it can share the program of layers-lib/fittings.ts
    const own = new InstancedMesh(out, mesh.material, 1); own.setMatrixAt(0, new Matrix4()); own.name = mesh.name; own.position.copy(mesh.position); own.quaternion.copy(mesh.quaternion); own.scale.copy(mesh.scale)
    own.userData = { end, offset: new Vector3(ox, 0, oz) }; mesh.parent!.add(own); mesh.removeFromParent(); rim.dispose(); leaves.add(own)
  }

  const s = streamTiles(ctx, 'rooftops', () => mat, 6, false, function* (scene, uri) {
    const found: Mesh[] = []; scene.updateMatrixWorld(true); scene.traverse(o => { if ((o as Mesh).isMesh) found.push(o as Mesh) }); for (const o of found) yield* bake(o, uri.split('/').pop()!.replace('.glb', ''))
  })
  s.tiles.addEventListener('dispose-model', (e: any) => e.scene.traverse((o: any) => { if (leaves.delete(o)) { o.geometry.dispose(); o.dispose() } }))

  // red aircraft-warning lights on the tallest towers: steady, three pixels, night only
  const red = new PointsMaterial({ color: new Color(1, .01, 0), toneMapped: false, size: 3.5 * ctx.renderer.getPixelRatio(), sizeAttenuation: false, transparent: true })
  const lights = new Points(new BufferGeometry().setAttribute('position', new BufferAttribute(new Float32Array(Object.values<any>(head.tiles).flatMap(t => t.lights.flat())), 3)), red)
  lights.visible = false; ctx.scene.add(lights)

  const eye = new Vector3()
  return {
    name: 'rooftops',
    busy: s.busy,
    update(_dt, camera) {
      s.update()
      for (const mesh of leaves) {
        const { end, offset } = mesh.userData, dist = mesh.geometry.boundingBox!.distanceToPoint(eye.copy(camera.position).sub(offset))
        mesh.visible = dist < BIG
const [from, to] = dist > MID ? [end[0], end[1]] : dist > PLAIN ? [0, end[2]] : [end[1], dist > SMALL ? end[4] : end[5]]; mesh.geometry.setDrawRange(from, to - from)
      }
      lights.visible = day.u.uDayNight.value > .2; red.opacity = day.u.uDayNight.value
    },
  }
}
export default make
