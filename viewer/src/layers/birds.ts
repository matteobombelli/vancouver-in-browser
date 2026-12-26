import { BufferAttribute, CustomBlending, DataTexture, DoubleSide, FloatType, GLSL3, InstancedBufferGeometry, Mesh, MeshStandardMaterial, NearestFilter, OneFactor, OrthographicCamera, RGBAFormat, Scene, ShaderMaterial, Vector2, Vector3, Vector4, WebGLRenderTarget, ZeroFactor, type InstancedBufferAttribute } from 'three'
import type { LayerFactory } from '../core/types'
import { day, share } from '../core/day'
import { parts, type Tile } from '../core/parts'
import { quality } from '../core/quality'
import { heard } from '../core/heard'
import { walker } from '../core/solid'
import { weather } from '../core/weather'
import { table } from '../layers-lib/life/table'
import { COATS, KINDS, MINDS, builds, coats } from '../layers-lib/life/birds/kinds'
import { DO, LIVE, MOTION, POSE, RADII, WIDTH, chance, lasts, outing } from '../layers-lib/life/birds/motion'
import { shapes } from '../layers-lib/life/birds/shape'
import { voices, type Flock, type Passing } from '../layers-lib/life/birds/voice'
/** Birds and other animals (pipeline/life/nature.py says where). This file only picks who is near enough to be drawn and in which of three shapes; how each moves, frame by frame, is worked out on the graphics chip: once for each animal into a small picture, which the shapes then read (layers-lib/life/birds/motion.ts). */
const NEAR = 24, MIDDLE = 75, MOST = [66, 240, 860] as const, REACH = 900, ROWS = 48 // metres; animals; metres; rows of the table of ways
const NONE = 65535, WHEN = { day: 0, roost: 1, gulls: 2, night: 3, dusk: 4, always: 5 }
interface Way { kind: number; when: number; gap: number; flocks: number; birds: number; turns: number; long: number; at: [number, number, number][] }
const F = 7, rise = (a: number, b: number, x: number) => { const t = Math.min(Math.max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t) }
/** Share of the animals of each WHEN that are about at this hour of 22 September (sun up at 7:00, down at 19:10). */
const about = (h: number, to: number[]) => {
  const light = rise(6.2, 7.1, h) * (1 - rise(18.9, 19.8, h)); to[0] = Math.max(light, .015); to[1] = Math.max(rise(19.1, 20, h), 1 - rise(6, 6.8, h)); to[2] = .3 + .7 * rise(5.8, 6.8, h) * (1 - rise(19.3, 20.8, h))
  to[3] = Math.max(rise(19.8, 20.6, h), 1 - rise(5.6, 6.4, h)); to[4] = Math.max(rise(18, 18.7, h) * (1 - rise(19.8, 20.3, h)), rise(5.8, 6.1, h) * (1 - rise(6.8, 7.2, h))); to[5] = 1
}
/** How bad the weather is for a bird: 0 as in 'fair' (then all is as without weather) .. 1 a downpour or half a storm. */
const roughness = () => { const w = weather.now; return Math.min(1, Math.max(0, w.rain * 2.2, w.snow * 1.5, (w.wind - 4) / 6, (900 - w.sight) / 1400)) }
/** One program for all three shapes: what is solid is drawn with the others' shader and a blend that changes nothing, for three.js would build another one for a material without any. */
function plumage(u: Record<string, { value: unknown }>, depthWrite: boolean) {
  const m = new MeshStandardMaterial({ side: DoubleSide, forceSinglePass: true, transparent: !depthWrite, depthWrite, roughness: .8, ...depthWrite && { blending: CustomBlending, blendSrc: OneFactor, blendDst: ZeroFactor } }) // the near ones are solid, so what they hide costs nothing
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u, { uSolid: { value: +depthWrite } })
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + MOTION).replace('#include <beginnormal_vertex>', 'animal(); vec3 objectNormal = bN;').replace('#include <begin_vertex>', 'vec3 transformed = bP;')
      .replace('#include <project_vertex>', `#include <project_vertex>
  if (vShow <= 0.) gl_Position = vec4(2., 2., 2., 1.); else if (vPart > 3.5 && vPart < 4.5) { mvPosition.xyz *= .988; gl_Position = projectionMatrix * mvPosition; } // the ground is drawn a few centimetres off here and there`)
    s.fragmentShader = s.fragmentShader.replace('#include <common>', /* glsl */`#include <common>
uniform mediump sampler2DArray uCoats; uniform float uSolid; varying vec2 vAt; varying float vShow; flat varying float vPart, vPage, vOpen; flat varying vec3 vTint; flat varying vec4 vEye; varying vec3 vEyeAt; float aGloss = .1;`)
      .replace('#include <color_fragment>', /* glsl */`
  if (vPart > 3.5 && vPart < 4.5) { float r = 1. - dot(vAt, vAt); if (r < .02) discard; diffuseColor = vec4(0., 0., 0., vShow * r * (1.7 - .7 * r)); }
  else {
    if (vPart > 1.5) diffuseColor.rgb = vTint;
    else {
      float page = vPart < .5 ? 0. : vOpen < .5 ? 3. : gl_FrontFacing ? 1. : 2.; vec4 c = texture(uCoats, vec3(vAt * vec2(${(47 / 48).toFixed(5)}, ${(23 / 24).toFixed(5)}) + vec2(${(.5 / 48).toFixed(5)}, ${(.5 / 24).toFixed(5)}), vPage + page)); diffuseColor.rgb = c.rgb; aGloss = page > .5 && page < 2.5 ? c.a * .15 - .3 : c.a; // an open wing, flat to the sun, would glare
      if (page > .5 && page < 2.5 && vOpen > 1.05) { float o = (vAt.x - .74) / .26, f = abs(fract(vAt.y * 5. + .5) - .5); if (o > 0. && f < .3 * (vOpen - 1.) * sqrt(o)) discard; } // the last feathers stand apart like fingers
      if (vPart < .5) { float e = length(vEyeAt) / vEye.w; if (e < 1.) { diffuseColor.rgb = mix(vec3(.004), vEye.rgb, step(.55, e) * (1. - step(.9, e))); aGloss = 1.; } }
    }
    if (uSolid < .5) diffuseColor.a = vShow; else if (vShow < .996 && vShow < fract(52.983 * fract(dot(gl_FragCoord.xy, vec2(.06711, .00584))))) discard;
  }`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = 1. - .72 * aGloss;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  if (vPart > .5 && vPart < 1.5 && vOpen > .5) totalEmissiveRadiance += diffuseColor.rgb * directionalLights[0].color * .14 * max(-dot(normal, directionalLights[0].direction), 0.); // the sun shines through feathers')
  }
  m.customProgramCacheKey = () => 'birds'; return share(m)
}
const make: LayerFactory = async ctx => {
  const lines = new Float32Array(64 * ROWS * 4), ways = new DataTexture(lines, 64, ROWS, RGBAFormat, FloatType); ways.minFilter = ways.magFilter = NearestFilter
  const here = Array<number>(6).fill(0), clock = new Vector2(), foot = new Vector4(), px = { value: .001 }, footY = { value: 0 }, first = new Float32Array(32), minds = new Float32Array(32), rough = { value: 0 }; COATS.forEach((c, i) => { first[i] = c.first; minds[i] = MINDS[KINDS[i].name] ?? 0 })
  const total = MOST.reduce((a, b) => a + b, 0), poses = new WebGLRenderTarget(WIDTH, total, { type: FloatType, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false, generateMipmaps: false }), eye = new Vector3()
  const u = { uBuild: { value: builds() }, uWays: { value: ways }, uCoats: { value: coats() }, uClock: { value: clock }, uPx: px, uAbout: { value: here }, uFoot: { value: foot }, uFootY: footY, uFirst: { value: first }, uMinds: { value: minds }, uRough: rough }, own = MOST.map((_, i) => ({ uBase: { value: MOST.slice(0, i).reduce((a, b) => a + b, 0) }, uFine: { value: 2 - i } })), paint = own.map((o, i) => plumage({ ...u, ...o, uPose: { value: poses.texture } }, i < 2))
  const meshes = shapes([...MOST]).map((g, i) => { const m = new Mesh(g, paint[i]); m.name = 'birds ' + ['close', 'middle', 'far'][i]; m.frustumCulled = false; m.castShadow = false; m.receiveShadow = i < 2; m.renderOrder = i < 2 ? 5 : 4; m.matrixAutoUpdate = false; ctx.scene.add(m); return m })
  const put = meshes.map(m => ['iAt', 'iWho', 'iDo', 'iFly'].map(n => m.geometry.getAttribute(n) as InstancedBufferAttribute)), used = [0, 0, 0]
  // the pass that works out what each does in this frame: a row an animal
  const stage = new Scene(), flat = new OrthographicCamera(), corners = new BufferAttribute(new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0]), 3); stage.matrixWorldAutoUpdate = false; let ready = false
  const strips = put.map((p, i) => { const g = new InstancedBufferGeometry(); g.setAttribute('position', corners); g.setIndex([0, 1, 2, 0, 2, 3]); ['iAt', 'iWho', 'iDo', 'iFly'].forEach((n, k) => g.setAttribute(n, p[k])); g.instanceCount = 0; const m = new Mesh(g, new ShaderMaterial({ glslVersion: GLSL3, uniforms: { ...u, ...own[i], uRows: { value: total }, uEye: { value: eye } }, vertexShader: LIVE, fragmentShader: POSE, depthTest: false, depthWrite: false })); m.frustumCulled = false; stage.add(m); return g })
  const pass = <T>(f: () => T) => { const r = ctx.renderer, was = r.getRenderTarget(); r.setRenderTarget(poses); const x = f(); r.setRenderTarget(was); return x }
  pass(() => ctx.renderer.compileAsync(stage, flat)).catch(() => {}).finally(() => { ready = true })
  const tiles = new Map<string, Flock[]>(), rows: (string | null)[] = Array(ROWS).fill(null); let lead: Way[] = []
  const span = KINDS.map(k => k.wing ? k.wing.half * 2 : k.rings[0][0] - k.rings[13][0] + .2), tall = KINDS.map(k => Math.hypot(k.rings[0][0] - k.rings[13][0], k.rings[0][1] - k.rings[13][1]) * (k.name === 'squirrel' ? 1.4 : 1)), numbered = new Map<string, number>()
  const calm = (kind: number) => minds[kind] ? 1 - .8 * rough.value : 1 // they go up less often
  /** stays() in motion.ts, a little generous: what fades just now is still drawn. */
  const stays = (f: Flock, own: number, soft = 0) => { if (rough.value <= 0 || f.kind === 0 && f.when) return true; const small = f.kind > 9 && f.kind !== 13, share = 1 - rough.value * minds[f.kind] * (f.what === DO.round || small ? 1 : f.what === DO.stand ? 0 : .6); return (f.what === DO.round ? .7 * f.high + .3 * chance(own, 20) : chance(own, 20)) < share * 1.04 + soft }
  const things = await parts('nature', REACH, head => {
    lead = head.ways; if (head.kinds.join() !== KINDS.map(k => k.name).join()) throw new Error('nature: other kinds than kinds.ts')
    lead.forEach((w, i) => { rows[i] = 'way'; w.at.forEach((p, k) => lines.set(p, (i * 64 + k) * 4)) }); ways.needsUpdate = true
    Object.keys(head.tiles).forEach((n, i) => numbered.set(n, i))
    return {
      *add(t: Tile, d: DataView) {
        const f = table(d.buffer as ArrayBuffer), out: Flock[] = [], X = (v: number) => t.x - 60 + v * .025, Z = (v: number) => t.z - 60 + v * .025, Y = (v: number) => t.own.low + v * .01, base = numbered.get(t.name)! * 131
        const flock = (kind: number, what: number, when: number, x: number, y: number, z: number, many: number, loops: number[] = []): Flock => { const o = { id: (base + out.length) % 4096, kind, what, when, x, y, z, r: 0, loops: loops.filter(l => l !== NONE), birds: new Float32Array(many * F), many, turns: 0, row: 0, likely: KINDS[kind].up[1] * calm(kind), high: 0 }; out.push(o); return o }
        const far = (o: Flock) => { for (let i = 0; i < o.many; i++) o.r = Math.max(o.r, Math.hypot(o.birds[i * F] - o.x, o.birds[i * F + 2] - o.z) + o.birds[i * F + 6]) }
        if (f.at) for (let i = 0, k = 0; i < f.at.rows; i++) {
          const p = f.at.data.subarray(i * 3), w = f.what.data.subarray(i * 4), m = f.m.data, o = flock(w[0], w[1], w[2], X(p[0]), Y(p[1]), Z(p[2]), w[3], [...f.loop.data.subarray(i * 2, i * 2 + 2)])
          for (let j = 0; j < w[3]; j++, k++) { const q = k * 6, stand = w[1] === DO.stand; o.birds.set([o.x + m[q] * .15, o.y + m[q + 2] * .02, o.z + m[q + 1] * .15, stand ? (m[q + 3] + 128) / 128 * Math.PI : 0, stand ? 0 : m[q + 3] / 100, stand ? 0 : m[q + 4] / 100, stand ? 0 : m[q + 5] / 10], j * F) }
          far(o)
        }
        yield
        if (f.line) for (let i = 0; i < f.line.rows; i++) { // in a row on a wire or an edge: in twos and threes with gaps, not like beads
          const p = f.line.data.subarray(i * 6), [kind, sag, when, many] = f.line_what.data.subarray(i * 4, i * 4 + 4), ax = X(p[0]), ay = Y(p[1]), az = Z(p[2]), bx = X(p[3]), by = Y(p[4]), bz = Z(p[5]), long = Math.hypot(bx - ax, bz - az), o = flock(kind, DO.stand, when, (ax + bx) / 2, (ay + by) / 2 - sag * .05, (az + bz) / 2, many, [...f.line_loop.data.subarray(i * 2, i * 2 + 2)])
          const wide = KINDS[kind].rings[9][2] * 2 + .07, gaps = Array.from({ length: many }, (_, j) => wide + (chance(o.id, j + 50) < .5 ? .1 : 1.6) * chance(o.id, j + 90)), all = gaps.reduce((a, b) => a + b, 0), fit = Math.min(1, long * .94 / all), out_ = Math.atan2((bx - ax), -(bz - az)); let s = (long - all * fit) * (.1 + .8 * chance(o.id, 7))
          for (let j = 0; j < many; j++) {
            s += gaps[j] * fit * .5; const u = s / long, k = Math.min(Math.floor(u * 6), 5), v = u * 6 - k, dip = (n: number) => 4 * (n / 6) * (1 - n / 6) * sag * .05; s += gaps[j] * fit * .5
            o.birds.set([ax + (bx - ax) * u, ay + (by - ay) * u - (dip(k) * (1 - v) + dip(k + 1) * v), az + (bz - az) * u, out_ + (chance(o.id, j + 130) - .5) * .9 + (sag && chance(o.id, j + 170) < .35 ? Math.PI : 0)], j * F)
          }
          far(o)
        }
        yield
        if (f.air) for (let i = 0; i < f.air.rows; i++) {
          const p = f.air.data.subarray(i * 3), [kind, when, many, a, b, turn] = f.air_what.data.subarray(i * 6, i * 6 + 6), o = flock(kind, DO.round, when, X(p[0]), Y(p[1]), Z(p[2]), many)
          o.turns = Math.max(1, Math.round(3600 * KINDS[kind].flight!.speed / (Math.PI * 2 * Math.sqrt((a * a + b * b) * 2)))); for (let j = 0; j < many; j++) o.birds.set([o.x, o.y, o.z, 0, a * 2, b * 2, turn * Math.PI / 256], j * F); o.r = a * 2
        }
        if (f.track) for (let i = 0; i < f.track.rows / 32; i++) {
          const row = rows.indexOf(null); if (row < 0) break
          rows[row] = t.name; const p = f.track.data.subarray(i * 96), [kind, when] = f.track_what.data.subarray(i * 2, i * 2 + 2), o = flock(kind, DO.track, when, 0, 0, 0, 1); let long = 0
          for (let k = 0; k < 32; k++) { const at = [X(p[k * 3]), Y(p[k * 3 + 1]), Z(p[k * 3 + 2])]; lines.set(at, (row * 64 + k) * 4); o.x += at[0] / 32; o.y += at[1] / 32; o.z += at[2] / 32; const n = (k + 1) % 32; long += Math.hypot(X(p[n * 3]) - at[0], Z(p[n * 3 + 2]) - at[2]) }
          o.row = row; o.r = 20; o.turns = Math.max(1, Math.round(3600 * KINDS[kind].walk.pace * .8 / long)); o.birds.set([0, 0, 0, 0, row, long], 0); ways.needsUpdate = true
        }
        const up = out.filter(o => o.what === DO.round).sort((a, b) => a.y - b.y); up.forEach((o, i) => { o.high = (i + .5) / up.length })
        tiles.set(t.name, out)
      },
      drop(t: Tile) { tiles.delete(t.name); rows.forEach((r, i) => { if (r === t.name) rows[i] = null }) },
    }
  })
  const passing: Passing[] = [], o = new Vector3(), last = new Vector3(1e9, 0, 0), look = new Vector3(), looked = new Vector3(), screen = new Vector2(), was = new Vector3(); let filled = -1e9, hour = -1, stream = false, speed = 0, now = 0
  /** One animal more, in shape s; false when that shape has no room left (then the next one is asked). */
  const add = (s: number, x: number, y: number, z: number, own: number, kind: number, what: number, when: number, turn: number, id: number, a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, bare = false): void => {
    while (s < 3 && used[s] >= MOST[s]) s++
    if (s > 2) return
    const i = used[s]++ * 4, [p, q, r, t] = put[s], n = COATS[kind].many, coat = bare ? 7 : kind === 1 ? (chance(own, 31) < .72 ? 0 : 2) : kind === 2 ? [0, 0, 1, 1, 0, 2, 0, 3][Math.floor(chance(own, 31) * 8)] : Math.floor(chance(own, 31) * n)
    p.array[i] = x - o.x; p.array[i + 1] = y - o.y; p.array[i + 2] = z - o.z; p.array[i + 3] = own; q.array[i] = kind + 32 * coat; q.array[i + 1] = what + 8 * when; q.array[i + 2] = turn; q.array[i + 3] = id
    r.array[i] = a; r.array[i + 1] = b; r.array[i + 2] = c; r.array[i + 3] = d; t.array[i] = e; t.array[i + 1] = f; t.array[i + 2] = g; t.array[i + 3] = h
  }
  const list: { d: number; f: Flock }[] = []
  function fill(p: Vector3) {
    used.fill(0); list.length = passing.length = 0; stream = false; o.set(Math.round(p.x / 64) * 64, 0, Math.round(p.z / 64) * 64); const k = quality.range, seen = k / (2 * px.value)
    for (const l of tiles.values()) for (const f of l) {
      const v = KINDS[f.kind], want = v.up[1] * calm(f.kind)
      if (Math.abs(want - f.likely) > .001 && !f.scared) { const down = (likely: number) => { const s = outing(now, f.id, v.up[0], likely).since; return s === null || s < -5 || s > lasts(f.loops[f.id & 1] ?? f.loops[0] ?? 0, v.up[2], v.flight?.speed ?? 1) + 3 }; if (down(f.likely) && down(want)) f.likely = want } // not while it is up: it would be down at once
      if (here[f.when] <= 0) continue
      const loop = f.scared?.loop ?? f.loops[f.id & 1] ?? f.loops[0], out = f.r + (loop !== undefined ? RADII[loop >> 5 & 3] * 2 : 0), dx = f.x - p.x, dy = f.y - p.y, dz = f.z - p.z, d = Math.hypot(dx, dy, dz); if (d - out > span[f.kind] * seen) continue
      if (f.what < DO.round && d - f.r > tall[f.kind] * seen && !f.scared) { const t = v.wing ? outing(now, f.id, v.up[0], f.likely).since : null; if (t === null || t < -6 || t > lasts(loop ?? 0, v.up[2], v.flight!.speed) + 3) continue } // wings shut, it is too small to be seen from here
      if (d > out + 12 && (dx * look.x + dy * look.y + dz * look.z) / d < .5 - out / d) continue // behind the camera
      list.push({ d: f.what === DO.round ? Math.hypot(Math.hypot(dx, dz) - f.r * .9, dy) : Math.max(d - f.r, 0), f })
    }
    list.sort((a, b) => a.d - b.d)
    lead.forEach((w, row) => { // the flyways: of the thousands under way, those that are in sight
      if (here[w.when] <= 0) return
      const back = w.when === WHEN.dusk && day.hour < 12, wide = span[w.kind] * seen, step = w.long / 63; let a = 1e9, b = -1
      w.at.forEach((q, i) => { if (Math.hypot(q[0] - p.x, q[1] - p.y, q[2] - p.z) < wide + 60 + step) { a = Math.min(a, i); b = Math.max(b, i) } }); if (b < 0) return
      stream = true; const turns = back ? -w.turns : w.turns, gone = now * w.turns / 3600, from = (a - 1) / 63, to = (b + 1) / 63, n = w.gap ? Math.floor(w.long / w.gap) : w.flocks
      const one = (own: number, id: number, phase: number, aside: number, above: number, j: number) => {
        let s = (phase + gone) % 1; if (s < 0) s += 1; if (back) s = 1 - s; if (s < from || s > to) return
        const gather = w.gap ? .45 + .55 * rise(0, .12, 1 - s) : 1, side = aside * gather, up = above * gather
        const i = Math.min(Math.floor(s * 63), 62), u = s * 63 - i, A = w.at[Math.max(i - 1, 0)], B = w.at[i], C = w.at[i + 1], D = w.at[Math.min(i + 2, 63)], on = (n: number) => { const e = 2 * A[n] - 5 * B[n] + 4 * C[n] - D[n], h = 3 * B[n] - A[n] - 3 * C[n] + D[n]; return .5 * (2 * B[n] + (C[n] - A[n]) * u + e * u * u + h * u * u * u) }, slope = (n: number) => C[n] - A[n] + 2 * (2 * A[n] - 5 * B[n] + 4 * C[n] - D[n]) * u + 3 * (3 * B[n] - A[n] - 3 * C[n] + D[n]) * u * u // along() in motion.ts
        const tx = slope(0), tz = slope(2), l = Math.hypot(tx, tz) || 1, sign = back ? -1 : 1, X = on(0) - tz / l * side * sign, y = on(1) + up, Z = on(2) + tx / l * side * sign, d = Math.hypot(X - p.x, y - p.y, Z - p.z); if (d > wide + 15) return
        const v = KINDS[w.kind].flight!.speed, seen = d <= 40 || ((X - p.x) * look.x + (y - p.y) * look.y + (Z - p.z) * look.z) / d >= .4
        passing.push({ own, kind: w.kind, x: X, y, z: Z, vx: tx / l * sign * v, vz: tz / l * sign * v, d, draw: seen ? () => add(d < NEAR * k * 1.3 ? 0 : d < MIDDLE * k * 1.4 ? 1 : 2, 0, 0, 0, own, w.kind, DO.way, w.when, turns, id, row, phase, aside, above, -1, 0, 0, j) : undefined })
      }
      if (w.gap) { // loose bands with gaps between them
        const m = back ? 1 - to - (gone % 1) : from - (gone % 1), first = Math.floor(m * n) - 1, last_ = Math.ceil((m + to - from) * n) + 1
        for (let q = first; q <= last_; q++) { const j = ((q % n) + n) % n, band = chance(Math.floor(j / 23), row + 60); if (chance(j, row + 40) > .25 + .75 * band) continue; const mid = (band - .5) * 50; one(200000 + (row * 7919 + j) % 60000, row, (j + chance(j, row + 41)) / n, mid + (chance(j, row + 42) + chance(j, row + 43) - 1) * 26, (chance(j, row + 44) - .3) * 16, j % 64) }
      } else for (let q = 0; q < n; q++) for (let j = 0; j < w.birds; j++) { const arm = j % 2 ? 1 : -1, back_ = Math.ceil(j / 2) * (arm > 0 ? 1 : .94); if (arm < 0 && j > w.birds * .7) continue; one(270000 + row * 4096 + q * 64 + j, row, (q + .37 * row) / n + 1 - back_ * 1.35 * span[w.kind] / 1.6 / w.long, arm * back_ * 1.45 * span[w.kind] / 1.6, .1 * back_, j) }
    })
    passing.sort((a, b) => a.d - b.d); for (const q of passing) { if (q.d >= 120) break; q.draw?.() } // those near by first: the shapes may run out
    for (const { d, f } of list) for (let j = 0; j < f.many; j++) {
      const b = f.birds, i = j * F, near = f.what === DO.round || f.what === DO.track ? d : Math.hypot(b[i] - p.x, b[i + 1] - p.y, b[i + 2] - p.z), s = near < NEAR * k * (span[f.kind] > 1.5 ? 1.5 : 1) ? 0 : near < MIDDLE * k ? 1 : 2, own = f.id * 64 + j, c = f.scared, loop = f.loops[f.id & 1] ?? f.loops[0] ?? NONE; if (!stays(f, own, .1)) continue
      add(s, b[i], b[i + 1], b[i + 2], own, f.kind, f.what, f.when, f.turns || b[i + 3], f.id, b[i + 4], b[i + 5], b[i + 6], f.turns || loop, c ? c.at : -1, c?.rounds ?? f.likely, c?.loop ?? f.high, j)
      if (s < 2 && (f.what === DO.walk || f.what === DO.track)) add(2, b[i], b[i + 1], b[i + 2], own, f.kind, f.what, f.when, f.turns || b[i + 3], f.id, b[i + 4], b[i + 5], b[i + 6], f.turns || loop, c ? c.at : -1, c?.rounds ?? f.likely, c?.loop ?? f.high, j, true)
    }
    for (const q of passing) if (q.d >= 120) q.draw?.()
    meshes.forEach((m, s) => { m.position.copy(o); m.updateMatrix(); strips[s].instanceCount = (m.geometry as any).instanceCount = used[s]; m.visible = used[s] > 0; for (const a of put[s]) { a.clearUpdateRanges(); a.addUpdateRange(0, used[s] * 4); a.needsUpdate = used[s] > 0 } })
  }
  /** Someone on foot comes too close: the flock goes up, all but at once, and does not come down while he stands there. */
  function scare() {
    let changed = false; const hurry = 1 + Math.min(speed, 8) / 3
    for (const l of tiles.values()) for (const f of l) {
      const c = f.scared; if (!f.loops.length || !c && (!walker.on || Math.abs(f.x - walker.x) > 40 || Math.abs(f.z - walker.z) > 40)) continue
      const v = KINDS[f.kind].flight!.speed, [looks, , most] = KINDS[f.kind].up, rounds = 1 + Math.floor(chance(f.id, 5) * most); let near = 1e9
      if (walker.on) for (let j = 0; j < f.many; j++) near = Math.min(near, Math.hypot(f.birds[j * F] - walker.x, (f.birds[j * F + 1] - walker.y) * .7, f.birds[j * F + 2] - walker.z))
      if (c) {
        const t = (now - c.at + 3600) % 3600, all = lasts(c.loop, c.rounds, v), lap = 2 * Math.PI * RADII[c.loop >> 5 & 3] / v
        if (t < all && all - t < .3 * lap + 3.2 && all - t > .3 * lap + 2 && near < KINDS[f.kind].shy[1] * 2.5 + 2 && c.rounds < 40) { c.rounds++; changed = true } // one round more
        else if (t > all + 3) { const own = outing(now, f.id, looks, f.likely); if (own.since === null || own.since < -2 && own.left > 0 || own.since > lasts(c.loop, most + 1, v) + 3) { delete f.scared; changed = true } }
      } else if (near < KINDS[f.kind].shy[1] * hurry) {
        const own = outing(now, f.id, looks, f.likely); if (own.since !== null && own.since > -2 && own.since < lasts(f.loops[0], most + 1, v) + 3) continue // up already, or about to be
        const away = (code: number) => { const a = (code & 15) * Math.PI / 8; return Math.cos(a) * (f.x - walker.x) + Math.sin(a) * (f.z - walker.z) }, loop = f.loops.reduce((a, b) => away(b) > away(a) ? b : a); f.scared = { at: now, rounds, loop }; changed = true
      }
    }
    return changed
  }
  heard('birds', voices({ get now() { return now }, get filled() { return filled }, get hour() { return day.hour }, get rough() { return rough.value }, eye: ctx.camera.position, flocks: tiles, passing, there: (f, own) => chance(own, 19) < here[f.when] && stays(f, own) }))
  return { name: 'birds', busy: () => things.busy() || !ready, update(dt, camera) {
    now = day.u.uDayTime.value; clock.set(Math.floor(now), now - Math.floor(now)); about(day.hour, here); rough.value = roughness(); ctx.renderer.getDrawingBufferSize(screen); px.value = 2 * Math.tan(ctx.camera.fov * Math.PI / 360) / screen.y
    if (walker.on) { const v = Math.hypot(walker.x - was.x, walker.z - was.z) / Math.max(dt, .001); speed += (Math.min(v, 12) - speed) * Math.min(dt * 5, 1); was.set(walker.x, 0, walker.z) } else speed = 0
    let changed = things.update(camera); if (scare()) changed = true
    camera.getWorldDirection(look); if (changed || Math.abs(now - filled) > (stream ? .5 : 4) || Math.abs(day.hour - hour) > .02 || last.distanceTo(camera.position) > 3 || looked.dot(look) < .994) { last.copy(camera.position); looked.copy(look); filled = now; hour = day.hour; fill(camera.position) }
    foot.set(walker.x - o.x, walker.z - o.z, Math.min(Math.max(foot.z + (walker.on ? dt : -dt) * 2, 0), 1), speed); footY.value = walker.y - o.y
    if (ready && used.some(n => n)) { eye.copy(camera.position).sub(o); const r = ctx.renderer, auto = r.autoClear; r.autoClear = true; pass(() => r.render(stage, flat)); r.autoClear = auto }
  } }
}
export default make
