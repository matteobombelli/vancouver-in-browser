import { CustomBlending, InstancedBufferAttribute, InstancedMesh, OneFactor, ZeroFactor, Matrix4, MeshStandardMaterial, PlaneGeometry, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { share } from '../core/day'
import { offsets, parts, type Tile } from '../core/parts'
// Manholes, drains, valve lids, junction boxes, vaults and asphalt patches from pipeline/covers/pack.py.
// Every piece is one flat quad; its whole look comes from the metres across (x) and along (y) it.
const CELL = 50, FAR = 140, SPAN = Math.ceil(FAR / CELL), MOST = [800, 4000]   // patches, iron

const FRAG = /* glsl */`
varying vec2 vP; varying vec4 vInfo; varying vec2 vSize; varying vec3 vAx, vAz, vEye;
float cvPx, cvRough, cvMetal; vec2 cvSlope;
float cvIn(float d) { return 1. - smoothstep(-.5 * cvPx, .5 * cvPx, d); }                    // coverage of signed distance d < 0
float cvBox(vec2 p, vec2 half_) { vec2 q = abs(p) - half_; return max(q.x, q.y); }
/** Raised bars duty wide every pitch along t, filtered to their mean once they are finer than a pixel. */
float cvBar(float t, float pitch, float duty) {
  float d = (abs(fract(t / pitch) - .5) - .5 * duty) * pitch, soft = max(cvPx, .004);
  return mix(1. - smoothstep(-.5 * soft, .5 * soft, d), duty, smoothstep(.3, .8, cvPx / pitch));
}
/** Height (0..1) of the cast pattern on a lid. 0 squares, 1 rings, 2 diamonds, 3 tread plate. */
float cvCast(vec2 p, int look) {
  if (look == 0) return cvBar(p.x, .06, .62) * cvBar(p.y, .06, .62);
  if (look == 1) return cvBar(length(p), .055, .55);
  vec2 q = vec2(p.x + p.y, p.x - p.y) * .7071;
  if (look == 2) return cvBar(q.x, .065, .62) * cvBar(q.y, .065, .62);
  vec2 c = floor(p / .07); float turn = mod(c.x + c.y, 2.); vec2 f = turn < .5 ? q : q.yx;
  return cvBar(f.x, .035, .4) * cvBar(p.x, .07, .75) * cvBar(p.y, .07, .75);
}
/** A cast lid where d < 0: dark in the hollows, worn bright on top, its slope in cvSlope. */
vec3 cvLid(vec2 p, int look, float wear) {
  const float E = .004;
  float h = cvCast(p, look), seen = 1. - smoothstep(.008, .03, cvPx);
  cvSlope = vec2(cvCast(p + vec2(E, 0.), look) - h, cvCast(p + vec2(0., E), look) - h) / E * .006 * seen;
  cvRough = mix(.75, .38, h); cvMetal = .55 * h + .2;
  return mix(vec3(.028, .022, .018), vec3(.17, .16, .15) * wear, h);
}
void cvIron(vec3 c, float rough, float cover, inout vec3 col) {
  col = mix(col, c, cover); cvRough = mix(cvRough, rough, cover); cvMetal = mix(cvMetal, .5, cover); cvSlope *= 1. - cover;
}
vec4 cvPaint() {
  int kind = int(vInfo.x + .5), type = int(vInfo.y + .5); bool walk = type >= 128; type &= 127;
  float seed = vInfo.z / 255., wear = .8 + .45 * seed, alpha = 1.;
  vec2 p = vP, half_ = vSize * .5; cvPx = max(length(fwidth(vP)) * .7, 1e-4); cvSlope = vec2(0.);
  vec4 grain = surf(walk ? SURF_CONCRETE : SURF_ASPHALT, vDay.xz);
  // what surrounds the iron: newer asphalt in the road, a mortar ring in the sidewalk
  float speck = 1. + .2 * (fract(sin(dot(floor(vDay.xz * 40.), vec2(12.99, 78.23))) * 43758.5) - .5) * (1. - smoothstep(.01, .03, cvPx));
  vec3 around = (walk ? vec3(.22, .21, .19) : vec3(.1, .098, .095)) * grain.x * speck;
  vec3 col = around; float aroundRough = .95; cvRough = aroundRough; cvMetal = 0.;
  if (kind == 0 || kind == 1) {                      // manhole, round or square: collar, frame, seam, lid
    float r = kind == 0 ? length(p) : max(abs(p.x), abs(p.y)), R = kind == 0 ? .35 : .33;
    if (kind == 0) alpha = cvIn(r - half_.x);
    cvIron(vec3(.115, .105, .095) * wear, .5, cvIn(r - R - .065), col);
    cvIron(vec3(.008), .9, cvIn(r - R - .012), col);
    float lid = cvIn(r - R);
    if (lid > 0.) {
      float r0 = cvRough, m0 = cvMetal;
      int look = type == 1 ? 1 : type == 2 ? 2 : seed > .7 ? 2 : 0;
      vec3 c = cvLid(p, look, wear);
      col = mix(col, c, lid); cvRough = mix(r0, cvRough, lid); cvMetal = mix(m0, cvMetal, lid); cvSlope *= lid;
      cvIron(vec3(.12, .11, .1) * wear, .45, cvIn(r - .085) * lid, col);                    // plain boss in the middle
      cvIron(vec3(.11, .1, .092) * wear, .45, cvIn(abs(r - R + .025) - .022), col);         // plain outer ring
      cvIron(vec3(.004), 1., cvIn(length(vec2(abs(p.x) - R + .08, p.y)) - .018), col);     // two pick holes
    }
  } else if (kind == 2) {                            // storm drain: frame, grate, slots you can look down into
    cvIron(vec3(.1, .092, .082) * wear, .5, cvIn(cvBox(p, half_ - .008)), col);
    cvIron(vec3(.012, .01, .008), .9, cvIn(cvBox(p, vec2(.222, .297))), col);
    cvIron(vec3(.15, .14, .128) * wear, .36, cvIn(cvBox(p, vec2(.212, .287))), col);
    float inner = cvIn(cvBox(p, vec2(.18, .262))), slot = inner * cvBar(p.y + .04, .08, .5);
    vec2 q = p + -vEye.xz / max(vEye.y, .15 * length(vEye)) * .05;                        // the point seen 5 cm down
    float deep = cvIn(cvBox(q, vec2(.18, .262))) * cvBar(q.y + .04, .08, .5);
    vec3 hole = mix(vec3(.04, .028, .02), vec3(.001), deep);
    col = mix(col, hole, slot); cvRough = mix(cvRough, 1., slot); cvMetal *= 1. - slot;
    float edge = (fract((p.y + .04) / .08) - .5) * .08;                                   // rounded bar edges
    cvSlope.y = inner * (1. - slot) * sign(edge) * smoothstep(.02, .034, abs(edge)) * .5 * (1. - smoothstep(.006, .025, cvPx));
  } else if (kind == 3) {                            // water valve lid
    float r = length(p); alpha = cvIn(r - half_.x);
    cvIron(vec3(.09, .082, .072) * wear, .55, cvIn(r - .14), col);
    cvIron(vec3(.008), .9, cvIn(r - .108), col);
    cvIron(vec3(.15, .14, .125) * wear, .4, cvIn(r - .098), col);
    cvIron(vec3(.035, .028, .022), .7, cvIn(abs(r - .062) - .009), col);
    cvIron(vec3(.01), .9, cvIn(cvBox(p, vec2(.038, .009))), col);
    cvSlope = p / .098 * .25 * smoothstep(.06, .098, r) * cvIn(r - .098);
  } else if (kind == 4) {                            // concrete or fibreglass junction box lid
    vec3 c = (type == 1 ? vec3(.2) : vec3(.27, .255, .225)) * (.75 + .4 * seed) * surf(SURF_CONCRETE, vP + seed).x;
    col = vec3(.09, .088, .082); cvRough = .9;
    float lid = cvIn(cvBox(p, half_ - .025)); col = mix(col, c, lid);
    cvIron(vec3(.03), .7, cvIn(abs(cvBox(p, half_ - .025)) - .005), col);
    cvIron(vec3(.02), .6, cvIn(length(vec2(p.x, abs(p.y) - .18)) - .016), col);
    cvIron(vec3(.11), .5, cvIn(cvBox(p, vec2(.07, .022))), col);
  } else if (kind == 5 || kind == 6) {               // steel box lid, telecom vault: tread plate in a frame
    cvIron(vec3(.13, .125, .118) * wear, .45, cvIn(cvBox(p, half_ - .006)), col);
    cvIron(vec3(.01), .9, cvIn(cvBox(p, half_ - .032)), col);
    float lid = cvIn(cvBox(p, half_ - .04));
    if (lid > 0.) {
      float r0 = cvRough, m0 = cvMetal; vec3 c = cvLid(p, 3, wear * 1.1); c = mix(c, vec3(.07, .068, .064) * wear, .45);
      col = mix(col, c, lid); cvRough = mix(r0, cvRough, lid); cvMetal = mix(m0, cvMetal, lid); cvSlope *= lid;
    }
    if (kind == 6) cvIron(vec3(.008), .9, cvIn(abs(p.y) - .007) * lid, col);              // two-part cover
    cvIron(vec3(.006), .9, cvIn(cvBox(vec2(p.x, abs(p.y) - half_.y + .11), vec2(.04, .011))), col);
  } else {                                           // asphalt repair patch with a tar seam
    col = vec3(.09, .088, .087) * (.8 + .7 * seed) * grain.x * speck;
    float seam = -cvBox(p, half_) - .018 - .006 * sin(p.x * 23. + p.y * 31.);
    col = mix(col, vec3(.025), cvIn(seam)); cvRough = mix(.95, .55, cvIn(seam));
  }
  alpha *= 1. - smoothstep(${(FAR - 50).toFixed(1)}, ${FAR.toFixed(1)}, distance(vDay, cameraPosition));
  return vec4(col, alpha);
}
`

const make: LayerFactory = async ctx => {
  interface Put { flat: number; m: ArrayLike<number>; info: number[]; size: number[] }
  const cells = new Map<string, { tile: string; puts: Put[] }>(), n = new Vector3(), ax = new Vector3(), az = new Vector3()
  let version = 0, off: Record<string, number> = {}, stride = 0, scale = 0, kinds: string[] = []

  function* add(tile: Tile, d: DataView) {
    const patch = kinds.indexOf('patch')
    for (let i = 0; i < d.byteLength / stride; i++) {
      const o = i * stride, at = (k: 'x' | 'y' | 'z') => scale * d.getInt32(o + off[k], true)
      const x = tile.x + at('x'), y = -10 + at('y'), z = tile.z + at('z'), kind = d.getUint8(o + off.kind)
      const turn = d.getUint16(o + off.heading, true) / 65536 * Math.PI * 2, w = d.getUint8(o + off.w) * .02, l = d.getUint8(o + off.l) * .02
      n.set(-d.getInt8(o + off.sx) / 200, 1, d.getInt8(o + off.sn) / 200)     // normal of the fitted plane (not yet unit: y = 1)
      az.set(-Math.sin(turn), 0, Math.cos(turn)); az.y = -az.dot(n)           // local z lies in the plane, along the long side
      n.normalize(); az.normalize(); ax.crossVectors(n, az)
      const m = new Matrix4().makeBasis(ax.multiplyScalar(w), n, az.multiplyScalar(l)).setPosition(x, y + (kind === patch ? .003 : .006), z).elements
      const key = `${Math.floor(x / CELL)},${Math.floor(z / CELL)}`   // a 50 m cell lies in one tile
      let cell = cells.get(key); if (!cell) cells.set(key, cell = { tile: tile.name, puts: [] })
      cell.puts.push({ flat: kind === patch ? 0 : 1, m, info: [kind, d.getUint8(o + off.type), d.getUint8(o + off.seed), 0], size: [w, l] })
      if (i % 300 === 299) { version++; yield }
    }
    version++
  }
  const stream = await parts('covers', FAR + 300, head => {
    off = offsets(head); stride = head.stride; scale = head.scale; kinds = head.units.kind
    return { add, drop: tile => { for (const [key, c] of cells) if (c.tile === tile.name) cells.delete(key); version++ } }
  })

  // two draw calls: patches under, iron over; fixed sizes, the farthest cells are left out when full
  const meshes = [0, 1].map(flat => {
    const most = MOST[flat], g = new PlaneGeometry(1, 1).rotateX(-Math.PI / 2)
    g.setAttribute('aInfo', new InstancedBufferAttribute(new Float32Array(most * 4), 4))
    g.setAttribute('aSize', new InstancedBufferAttribute(new Float32Array(most * 2), 2))
    // streets draws at -1, -4: patches must beat the ground and the fill, iron must beat the patches
    const mat = new MeshStandardMaterial({ polygonOffset: true, polygonOffsetFactor: -2 - flat, polygonOffsetUnits: -8 - 6 * flat, alphaToCoverage: true,
      depthWrite: flat > 0,   // patches leave no depth, so the iron in them always shows, whatever their fitted planes do
      // keep the canvas's own alpha, or the page shines through the soft edges as a pale rim
      blending: CustomBlending, blendSrc: OneFactor, blendDst: ZeroFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneFactor })
    mat.onBeforeCompile = s => {
      s.vertexShader = 'attribute vec4 aInfo; attribute vec2 aSize;\nvarying vec2 vP; varying vec4 vInfo; varying vec2 vSize; varying vec3 vAx, vAz, vEye;\n' +
        s.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
vInfo = aInfo; vSize = aSize; vP = position.xz * aSize;
{ mat4 at = modelMatrix * instanceMatrix; vec3 x = normalize(at[0].xyz), y = normalize(at[1].xyz), z = normalize(at[2].xyz), e = cameraPosition - (at * vec4(position, 1.)).xyz;
  vEye = vec3(dot(e, x), dot(e, y), dot(e, z)); vAx = mat3(viewMatrix) * x; vAz = mat3(viewMatrix) * z; }`)
      s.fragmentShader = s.fragmentShader
        .replace('#include <clipping_planes_pars_fragment>', '#include <clipping_planes_pars_fragment>\n' + FRAG)
        .replace('#include <color_fragment>', 'diffuseColor = cvPaint(); if (diffuseColor.a < .01) discard;')
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = cvRough;')
        .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = cvMetal;')
        .replace('#include <normal_fragment_maps>', 'normal = normalize(normal - vAx * cvSlope.x - vAz * cvSlope.y);')
    }
    mat.customProgramCacheKey = () => 'covers'
    const m = new InstancedMesh(g, share(mat), most)
    m.name = flat ? 'covers' : 'patches'; m.count = 0; m.visible = false; m.frustumCulled = false; m.receiveShadow = true; m.renderOrder = flat + 1; ctx.scene.add(m)   // after the ground: patches, then iron
    return m
  })
  // cells of the window, nearest first
  const ring: [number, number][] = []
  for (let a = -SPAN; a <= SPAN; a++) for (let b = -SPAN; b <= SPAN; b++) ring.push([a, b])
  ring.sort((p, q) => p[0] * p[0] + p[1] * p[1] - q[0] * q[0] - q[1] * q[1])
  let last = ''
  return {
    name: 'covers',
    busy: stream.busy,
    update(_dt, camera) {
      stream.update(camera)
      const p = camera.position, ci = Math.floor(p.x / CELL), cj = Math.floor(p.z / CELL), high = p.y > 250
      const key = high ? 'high' : `${ci},${cj},${version}`
      if (key === last) return          // refill only when the camera changes cell or a tile arrives
      last = key
      for (const m of meshes) m.count = 0
      if (!high) for (const [a, b] of ring) for (const put of cells.get(`${ci + a},${cj + b}`)?.puts ?? []) {
        const m = meshes[put.flat]
        if (m.count >= MOST[put.flat]) continue
        m.instanceMatrix.array.set(put.m, m.count * 16)
        m.geometry.getAttribute('aInfo').array.set(put.info, m.count * 4); m.geometry.getAttribute('aSize').array.set(put.size, m.count * 2); m.count++
      }
      for (const m of meshes) {
        m.visible = m.count > 0
        for (const a of [m.instanceMatrix, m.geometry.getAttribute('aInfo') as InstancedBufferAttribute, m.geometry.getAttribute('aSize') as InstancedBufferAttribute]) {
          a.clearUpdateRanges(); a.addUpdateRange(0, m.count * a.itemSize); a.needsUpdate = true
        }
      }
    },
  }
}
export default make
