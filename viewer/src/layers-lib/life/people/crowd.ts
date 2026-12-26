import { BufferAttribute, DataTexture, DynamicDrawUsage, FloatType, InstancedBufferAttribute, InstancedBufferGeometry, IntType, Mesh, NearestFilter, PerspectiveCamera, RGBAFormat, ShaderMaterial, UniformsLib, UniformsUtils, Vector3, WebGLRenderTarget, type Camera, type Material } from 'three'
import type { Ctx } from '../../../core/types'
import { day } from '../../../core/day'
import { quality } from '../../../core/quality'
import { weather } from '../../../core/weather'
import { moving, sun } from '../../../core/shade'
import type { Fleet } from '../host'
import { BITS, BORN, FRESH, LOOK, MORE, MOVE, PITCH, SEED, SLOTS, SPEED, STEP, WAY, WHAT, WRAP } from '../state'
import type { Flesh } from './build.worker'
import { BONES } from './frame'
import { ACT, GEAR, type Act, type Gear } from './kinds'
import { hound } from './dog'
import { person, SKY, TEXELS, type Dress, type Look } from './look'
import { ACT_PARTS, OPEN } from './gear'
import { ACROSS, ALONG, CELL, TILE } from './loft'
import { stride } from './pose'
import { mover } from './pass'
import { LOOKS, POSES, READ, skin } from './skin'
/** Draws everyone: sorts them by distance ten times a second, has the graphics chip work out their bones once a frame (pass.ts), then draws them at four levels of detail in four calls (near by what is open and what is closed, then three sheets each, then one): everything is made of the same sheets. */
const GUESTS = 512, ALL = SLOTS + GUESTS, SHEETS = 6000, AWAY = 4000, CAST = 1100, WHOLE = 1000, NEAREST = 14, MIDDLE = 70, CASTING = 60, MOST = 2048 /* people with bones at once: the picture of bones is written anew every frame, so it is as small as can be */ // most drawn finest, with fingers left out, and throwing a shadow of their own
const REACH = [0, 12, 45, 150, 420], SHADOW = 25 // metres at most: with fingers and faces, plain, three sheets, one sheet
const TALL = [44, 20] // someone fewer pixels tall than this is drawn with three sheets, and with one
/** Somebody who stays where they are put: people at tables, behind counters, at desks. */
export interface Guest { /** world metres; y = the floor, or the seat's surface when `seat` > 0 */ x: number; y: number; z: number; /** as three's rotation.y; 0 faces north (-z) */ yaw: number; seed: number; act: Act; /** height of the seat above the floor; 0 = on their feet */ seat?: number; gear?: Gear; /** index into BODIES */ body?: number;
  /** For whoever walks, all three left out by everybody else. Keep the same object and write x, y, z, yaw, act and these into it once per state (when life().people.version has grown), not every frame: in between they glide, as the walkers do.
   *  v: m/s over the floor they stand on (0 = on their feet, turning with small steps). It alone swings the legs: v x STEP further with every state, so give what they really cover on that floor, without the train's own speed. */
  v?: number; /** where they were one state ago, world metres; the train's own way is part of it */ px?: number; pz?: number }
const guests: (Guest | undefined)[] = []; let guestNews = 0
const here = new Float32Array(GUESTS * MOVE), there = new Float32Array(GUESTS * MOVE), goes = (g: Guest) => (g.v ?? g.px) !== undefined // this state and the one before, laid out as a fleet's
function note(g: Guest, o: number, first: boolean) {
  const v = g.v ?? 0; for (let k = 0; k < MOVE; k++) there[o + k] = first ? 0 : here[o + k]
  here[o] = g.x; here[o + 1] = g.y; here[o + 2] = g.z; here[o + 3] = g.yaw; here[o + SPEED] = v; here[o + WAY] = (there[o + WAY] + v * STEP) % WRAP
  if (first) for (let k = 0; k < MOVE; k++) there[o + k] = here[o + k]; if (g.px !== undefined) there[o] = g.px; if (g.pz !== undefined) there[o + 2] = g.pz
}
/** Put someone somewhere (indoors, on a terrace); the result takes them away again. At most 512; whoever is out of reach costs nothing. */
export function seatGuest(g: Guest) { let i = guests.indexOf(undefined); if (i < 0) i = guests.length; if (i >= GUESTS) return () => {}; guests[i] = g; guestNews++; return () => { if (guests[i] === g) { guests[i] = undefined; guestNews++ } } }
const texture = (w: number, h: number, data = new Float32Array(w * h * 4)) => { const t = new DataTexture(data, w, h, RGBAFormat, FloatType); t.minFilter = t.magFilter = NearestFilter; t.generateMipmaps = false; t.needsUpdate = true; return t }
const SEATED = Uint8Array.from(ACT, a => ['sit', 'sit forward', 'type', 'swing'].includes(a) ? 1 : 0), TURN = Math.PI * 2, act = (a: Act) => ACT.indexOf(a)
const LIGHT = new Set((['sit on ground', 'lie', 'throw', 'kick'] as Act[]).map(act)), SPORT = new Set((['run', 'stretch'] as Act[]).map(act)), WORK = act('work')
export function crowd(ctx: Ctx) {
  const { renderer, scene } = ctx, flesh = { value: texture(1, 1) }, looks = texture(LOOKS * TEXELS, ALL / LOOKS), bones = new WebGLRenderTarget(POSES * BONES / 2, MOST / POSES * 4, { type: FloatType, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false, generateMipmaps: false })
  const reach = { value: [...REACH.slice(0, 5)] }, cast = { value: SHADOW }, sunny = { value: 1 }, u = { uFlesh: flesh, uLook: { value: looks }, uBones: { value: bones.texture }, uReach: reach, uCast: cast }, { paint, firm, away, shade } = skin(u)
  // what is closed is seen from outside only; but three.js would build a program of its own for a material with one side, so all say they have two and the chip is told here
  const state = renderer.state as unknown as { setMaterial(m: Material, turned: boolean): void; enable(what: number): void }, set = state.setMaterial; state.setMaterial = (m, turned) => { set(m, turned); if (m.userData.shut) state.enable(renderer.getContext().CULL_FACE) }
  // ---- what is drawn: sheets of 8 x 4 squares
  const items = (most: number, corners: number, idx: number[]) => { const g = new InstancedBufferGeometry(), v = new Float32Array(corners * 3); for (let i = 0; i < corners; i++) v[i * 3] = i; g.setAttribute('position', new BufferAttribute(v, 3)); g.setAttribute('normal', g.getAttribute('position')) /* without one three shades flat */; g.setIndex(idx); const a = new InstancedBufferAttribute(new Int32Array(most * 4), 4); a.gpuType = IntType; a.setUsage(DynamicDrawUsage); g.setAttribute('aItem', a); g.instanceCount = 0; return { g, a: a.array as Int32Array, at: a, n: 0 } }
  const grid: number[] = []; for (let j = 0; j < ALONG; j++) for (let i = 0; i < ACROSS; i++) { const a = j * (ACROSS + 1) + i, b = a + 1, d = a + ACROSS + 1, c = d + 1; grid.push(b, c, a, c, d, a) } // both triangles end on the same corner: it says what the square is made of
  // someone in one sheet is under 20 pixels tall, and 39 triangles between 31 of its 45 corners do: legs as they are, less the squares cut out between them; five sides at the shoulders; three round the head, one of them the face
  const few: number[] = [], at = (j: number, i: number) => j * (ACROSS + 1) + i, band = (j: number, low: number[], high: number[]) => { for (let a = 0, b = 0; a < low.length - 1 || b < high.length - 1;) if (high[b + 1] <= (low[a + 1] ?? 99)) few.push(at(j + 1, high[b + 1]), at(j + 1, high[b]), at(j, low[a])), b++; else few.push(at(j, low[a + 1]), at(j + 1, high[b]), at(j, low[a])), a++ }
  const waist = [0, 1, 2, 3, 4, 5, 6, 7, 8], chest = [0, 2, 3, 6, 7, 8], skull = [0, 3, 6, 8]; for (const leg of [[1, 2, 3, 4], [5, 6, 7, 8]]) band(0, leg, leg); band(1, waist, chest); band(2, chest, skull); band(3, skull, skull)
  const sheets = items(SHEETS, CELL, grid), shut = items(SHEETS, CELL, grid), thin = items(AWAY, CELL, grid), dots = items(AWAY, CELL, few), casts = items(CAST, CELL, grid), lists = [sheets, shut, thin, dots, casts]
  lists.forEach((l, i) => { const m = new Mesh(l.g, [paint, firm, away, away, paint][i]); m.customDepthMaterial = shade; m.frustumCulled = false; m.receiveShadow = i < 4; m.name = 'people'; if (i > 3) { m.layers.set(30); moving(m) } m.matrixAutoUpdate = false; scene.add(m) }) // 30: seen by the sun alone (core/shade.ts)
  // ---- a soft dark patch under each
  const patch = new InstancedBufferGeometry(), where = new InstancedBufferAttribute(new Float32Array(WHOLE * 2), 2); where.setUsage(DynamicDrawUsage); patch.setAttribute('position', new BufferAttribute(new Float32Array([-1, 0, -1, 1, 0, -1, 1, 0, 1, -1, 0, 1]), 3)); patch.setIndex([0, 2, 1, 0, 3, 2]); patch.setAttribute('aWhere', where); patch.instanceCount = 0
  const under = new Mesh(patch, new ShaderMaterial({ uniforms: { ...UniformsUtils.merge([UniformsLib.fog]), ...u, uSunny: sunny, uDaySun: day.u.uDaySun, uDayNight: day.u.uDayNight }, fog: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -6,
    vertexShader: READ + /* glsl */`#include <fog_pars_vertex>
attribute vec2 aWhere; varying vec3 vAt; uniform vec3 uDaySun; uniform float uDayNight, uCast, uSunny;
void main() { int s = int(aWhere.x + .5); vec4 r = turnOf(s, 0), a = placeOf(s, 8), b = placeOf(s, 12), h = placeOf(s, 1); float far = length(r.xyz - cameraPosition), beyond = smoothstep(uCast * .8, uCast + .01, far) * (1. - uDayNight) * uSunny; vec2 mid = (a.xz + b.xz) * .5 + vec2(0., .04), half_ = abs(a.xz - b.xz) * .5 + vec2(.2, .24);
  if (aWhere.y > 50.) { float z = look(s, 7).w * .5; mid = vec2(0., .02); half_ = vec2(.17, .42) * z * (look(s, 7).x > 1.5 ? 1.15 : 2.); } else if (h.y < .3) { mid = mix(mid, h.xz, .5) + vec2(0., .12); half_ = vec2(.34, .3 + abs(h.z - mid.y)); } vec2 p = mid + position.xz * half_; float y = (aWhere.y > 50. ? 0. : p.y * -aWhere.y) + .012; vec3 w = vec3(cos(r.w) * p.x + sin(r.w) * p.y, y, -sin(r.w) * p.x + cos(r.w) * p.y);
  vec2 sun = -uDaySun.xz / max(length(uDaySun.xz), .01); w.xz += sun * max(dot(position.xz * half_, vec2(dot(sun, vec2(cos(r.w), -sin(r.w))), dot(sun, vec2(sin(r.w), cos(r.w))))), 0.) * 2.2 * beyond; // far off, where no real shadow falls, it leans away from the sun
  vAt = vec3(position.xz, mix(.42, .55, beyond) * r_(s) * (1. - smoothstep(130., 170., far))); vec4 mvPosition = viewMatrix * vec4(r.xyz + w, 1.); gl_Position = projectionMatrix * mvPosition;
#include <fog_vertex>
}`.replace('r_(s)', 'placeOf(s, 0).w'),
    fragmentShader: /* glsl */`#include <fog_pars_fragment>
varying vec3 vAt; void main() { float d = 1. - length(vAt.xy); if (d <= 0.) discard; gl_FragColor = vec4(0., 0., 0., smoothstep(0., .75, d) * vAt.z);
#include <fog_fragment>
}` })); under.frustumCulled = false; under.renderOrder = 2; under.matrixAutoUpdate = false; scene.add(under)
  // ---- the pass that works out the bones
  const pass = mover(MOST, u.uLook)
  let parts: Record<string, number[]> | undefined, closed = new Set<number>(), ready = false; const worker = new Worker(new URL('./build.worker.ts', import.meta.url), { type: 'module' })
  worker.onmessage = ({ data }: MessageEvent<Flesh>) => { const n = Math.ceil(data.data.length / 4 / TILE), all = new Float32Array(n * TILE * 4); all.set(data.data); flesh.value.dispose(); flesh.value = texture(TILE, n, all); parts = data.parts; closed = new Set(data.shut); worker.terminate(); version = -1 }
  worker.onerror = e => console.error('people', e.message, e.filename, e.lineno); worker.postMessage(0)
  pass.ready(renderer, bones).catch(() => {}).finally(() => { ready = true })
  // ---- what is remembered of everyone
  interface Who { look: Look; near: Int32Array; mid: Int32Array; far: Int32Array; dot: Int32Array; key: number; /** dressed for this weather */ sky: number }
  const who: (Who | undefined)[] = [], phase = new Float32Array(ALL * 2), doing = new Uint8Array(ALL).fill(255), before = new Uint8Array(ALL), since = new Float32Array(ALL).fill(-9), seat = new Float32Array(ALL), seatWas = new Float32Array(ALL), first = new Uint8Array(ALL), /** turning on the spot, -1..1 (+ = to the left): now and a state ago */ spin = new Float32Array(ALL * 2), changed = new Uint8Array(ALL), /** has a dog near by on a leash: needs a hand even when out of view */ holds = new Uint8Array(ALL), listed = new Int32Array(ALL), spot = new Int32Array(ALL), LEG = .92, /** length of the legs, here as well so that nobody's looks have to be fetched for it */ leg = new Float64Array(ALL).fill(LEG), DOG = 5; let round = 1, used = 0
  /** Slot and strip of bones in one number: whoever is asked for first gets the next strip. */
  const strip = (s: number) => { if (listed[s] !== round) { listed[s] = round; spot[s] = used++ } return s + spot[s] * 8192 }
  const ownerOf = (s: number, f: Fleet) => { const h = f.look[s * LOOK + MORE]; return h >= 0 && h < SLOTS && f.look[h * LOOK + WHAT] >= 0 && f.look[h * LOOK + WHAT] < DOG ? h : -1 }
  let last: Fleet['move'] = new Float32Array(0), latest = last
  const NONE: number[] = [], sheetsOf = [0, 1, 2].map(() => new Map<string, number[]>()) // of each part at each level: worked out once, not for every newcomer
  const some = (n: string, lod: number) => { let o = sheetsOf[lod].get(n); if (o) return o; const p = parts![`${n}:${lod}`]; o = NONE; if (p) { const c = (n === 'hound' ? 3 : HEADLIKE.test(n) ? 2 : BODYLIKE.test(n) ? 1 : 0) + CELL * 16; o = p.flatMap(b => [b, closed.has(b) ? -c : c]) } /* less than nothing = closed, seen from outside only */ sheetsOf[lod].set(n, o); return o }
  const got: number[][] = [], code = (list: string[], lod: number) => { let n = 0; for (let i = 0; i < list.length; i++) n += (got[i] = some(list[i], lod)).length; const o = new Int32Array(n); n = 0; for (let i = 0; i < list.length; i++) for (const v of got[i]) o[n++] = v; return o }
  const same = new Map<string, Int32Array>(), shared = (list: string[], lod: number) => { const k = list.join() + lod; let o = same.get(k); if (!o) same.set(k, o = code(list, lod)); return o } // far off there are only a few kinds
  let version = -1, guestsSeen = -1, turned = new Vector3(), stood = new Vector3(), near = REACH[1], middle = REACH[2]; const gaze = new Vector3(), order = new Int32Array(ALL), keys = new Int32Array(ALL), far = new Float32Array(ALL), /** 1 = in the picture, or close to it */ view = new Uint8Array(ALL), half = new Int32Array(ALL), low = new Int32Array(1025), high = new Int32Array(1025)
  /** Nearest first: slots in order[0..n) by keys[slot], their distance in 1/256 m, and those equally far as they came. Two rounds of 1024 drawers: good for 4 km, and over ten times as quick as the engine's own sorting. */
  function nearest(n: number) {
    low.fill(0); high.fill(0); for (let i = 0; i < n; i++) { const k = keys[order[i]]; low[(k & 1023) + 1]++; high[(k >> 10 & 1023) + 1]++ } for (let i = 1; i < 1024; i++) { low[i] += low[i - 1]; high[i] += high[i - 1] }
    for (let i = 0; i < n; i++) { const s = order[i]; half[low[keys[s] & 1023]++] = s } for (let i = 0; i < n; i++) { const s = half[i]; order[high[keys[s] >> 10 & 1023]++] = s }
  }
  const push = (l: typeof sheets, slot: number, base: number, c: number, level: number) => { if (l.n * 4 >= l.a.length) return; const i = l.n++ * 4; l.a[i] = slot; l.a[i + 1] = base; l.a[i + 2] = c; l.a[i + 3] = level }
  const all = (l: typeof sheets, slot: number, list: Int32Array, level: number) => { for (let i = 0; i < list.length; i += 2) { const c = list[i + 1]; push(c < 0 && l === sheets ? shut : l, slot, list[i], Math.abs(c), level) } }
  /** The look of a slot, worked out when first needed. */
  function known(slot: number, what: number, seed: number, more: number, a: number, tBorn: number, sky: number): Who {
    const key = what * 131072 * 32 + seed * 32 + more, w = who[slot]; if (w && w.key === key && w.sky === sky) return w
    const dress: Dress = a === WORK ? 'work' : SPORT.has(a) || first[slot] ? 'sport' : LIGHT.has(a) ? 'light' : 'usual', gear = GEAR[Math.max(more, 0)] ?? 'nothing', look = what === DOG ? hound(seed) : person(Math.min(what, 4), seed, gear, dress, sky), n: Who = { look, near: code(look.parts, 0), mid: code(look.parts, 1), far: what === DOG ? shared(look.parts, 2) : shared(look.far, 1), dot: what === DOG ? shared(look.parts, 2) : shared(look.dot, 1), key, sky };
    look.data[TEXELS * 4 - 1] = tBorn; (looks.image.data as unknown as Float32Array).set(look.data, slot * TEXELS * 4); // rows of whole people
    const at = (Math.floor(slot / LOOKS) * LOOKS * TEXELS + (slot % LOOKS) * TEXELS) * 4; looks.addUpdateRange(at, TEXELS * 4); looks.needsUpdate = true; leg[slot] = look.leg; return who[slot] = n
  }
  /** One state has come: who is where, what they do, and how finely they are drawn. */
  function sort(fleet: Fleet, camera: PerspectiveCamera, fresh: boolean) {
    sunny.value = Math.min((sun.light?.intensity ?? 0) / 2.5, 1)
    const t = day.u.uDayTime.value, p = camera.position, range = Math.max(quality.range, .5), cosine = Math.cos(Math.atan(Math.hypot(1, camera.aspect) * Math.tan(camera.fov * Math.PI / 360)) + .3), pixels = 1.7 * renderer.domElement.height / 2 / Math.tan(camera.fov * Math.PI / 360) /* someone 1 m away is this many tall */, a = pass.data; camera.getWorldDirection(gaze); turned.copy(gaze); stood.copy(p)
    if (fresh) { last = latest.length ? latest : fleet.move; latest = fleet.move; changed.fill(0) } holds.fill(0); round++; let count = 0; for (const l of lists) l.n = 0; const start = performance.now()
    const px = p.x, py = p.y, pz = p.z, gx = gaze.x, gy = gaze.y, gz = gaze.z, move = fleet.move, look = fleet.look, reachable = REACH[4] * range, end = SLOTS + guests.length
    for (let s = 0; s < end; s++) {
      const g = s >= SLOTS ? guests[s - SLOTS] : undefined, L = s * LOOK, o = (g ? s - SLOTS : s) * MOVE, what = s < SLOTS ? look[L + WHAT] : g ? g.body ?? (g.seed % 2) : -1
      if (what < 0) { if (who[s]) { who[s] = undefined; leg[s] = LEG; doing[s] = 255; first[s] = 0 } continue }
      const walks = !g || goes(g); if (g && (fresh || !walks || doing[s] === 255)) note(g, o, doing[s] === 255)
      const m = g ? here : move, l = g ? there : last, bits = g ? 0 : m[o + BITS], x = m[o], z = m[o + 2], y = m[o + 1], v = m[o + SPEED], dx = x - px, dy = y + 1 - py, dz = z - pz, d = Math.sqrt(dx * dx + dy * dy + dz * dz), now = g ? act(g.act) : bits >> 5 & 31, sits = what !== DOG && v < .05 && (SEATED[now] || (g ? (g.seat ?? 0) > .1 : m[o + PITCH] > .25)), high = sits ? (g ? g.seat : m[o + PITCH]) || .45 : 0
      if (bits & FRESH || doing[s] === 255) { phase[s * 2] = phase[s * 2 + 1] = ((g ? g.seed : fleet.look[L + SEED]) * .618034) % 1; doing[s] = before[s] = now; since[s] = -9; seat[s] = seatWas[s] = high; spin[s * 2] = spin[s * 2 + 1] = 0; first[s] = v > 2.3 || now === 1 ? 1 : 0; if (bits & FRESH) { who[s] = undefined; leg[s] = LEG } }
      else if (fresh) { if (now !== doing[s] || high !== seat[s]) { before[s] = doing[s]; seatWas[s] = seat[s]; doing[s] = now; seat[s] = high; since[s] = t; changed[s] = 1 } if (walks) { let way = m[o + WAY] - l[o + WAY]; if (way < -WRAP / 2) way += WRAP; let turn = m[o + 3] - l[o + 3]; if (Math.abs(turn) >= TURN) turn %= TURN; /* rarely: a remainder is slow */ if (Math.abs(turn) > Math.PI) turn -= Math.sign(turn) * Math.PI * 2; if (g && Math.abs(turn) < .035) turn = 0 /* the train goes round a bend, not they */; const still = v < .05 && !sits; spin[s * 2 + 1] = spin[s * 2]; spin[s * 2] += ((still ? Math.max(-1, Math.min(turn / STEP, 1)) : 0) - spin[s * 2]) * .6; if (Math.abs(spin[s * 2]) < .02) spin[s * 2] = 0; const was = phase[s * 2 + 1]; phase[s * 2] = was < 1 ? was : was % 1; phase[s * 2 + 1] = phase[s * 2] + Math.max(way, 0) / stride(v, leg[s]) + Math.abs(turn) * (still ? .64 : v < .3 ? .22 : 0) } }
      if (d < reachable) { far[s] = d; keys[s] = Math.round(d * 256); order[count++] = s; const e = far[s]; view[s] = e < 4 || (dx * gx + dy * gy + dz * gz) / e > cosine ? 1 : 0 } if (what === DOG && d < 50 && !g) { const h = ownerOf(s, fleet); if (h >= 0) holds[h] = 1 }
    }
    nearest(count)
    // near: at most a handful; the line between near and middle moves so that there never are more, and never jumps
    const want = Math.min(REACH[1], count > NEAREST ? Math.max(far[order[NEAREST]] / 1.08, 3) : REACH[1]); near += Math.max(Math.min(want - near, .4), want < near - 3 ? want - near : -.6); reach.value[1] = near; const most = Math.min(Math.max(pixels / TALL[0], 20), REACH[2]) * range, want2 = Math.min(most, count > MIDDLE ? Math.max(far[order[MIDDLE]] / 1.06, near + 4) : most); middle += Math.max(Math.min(want2 - middle, 1.5), want2 < middle - 10 ? want2 - middle : -2); reach.value[2] = middle; reach.value[3] = Math.min(Math.max(pixels / TALL[1], middle + 15), REACH[3]) * range; reach.value[4] = REACH[4] * range
    const want3 = (sun.light?.intensity ?? 0) > 0 ? Math.min(SHADOW, count > CASTING ? far[order[CASTING]] : SHADOW) : 0; cast.value = Math.max(cast.value + Math.max(Math.min(want3 - cast.value, 1), want3 < cast.value - 5 ? want3 - cast.value : -1.5), 0)
    let feet = 0; used = 0; const R = reach.value, air = weather.now, sky = air.snow > .02 || weather.lying > .3 ? SKY.snow : air.rain > .03 ? SKY.rain : air.warm < 12 ? SKY.cool : SKY.mild, open = air.rain > .012 || air.snow > .04, roof = open ? brolly() : undefined, castFar = cast.value, castNear = Math.min(castFar, 9)
    for (let q = 0; q < count; q++) {
      const s = order[q], d = far[s], seen = view[s] === 1, throws = d < (seen ? castFar : castNear); if (!seen && !throws && !holds[s]) continue
      const g = s >= SLOTS ? guests[s - SLOTS] : undefined, L = s * LOOK, o = (g ? s - SLOTS : s) * MOVE, m = g ? here : move, x = m[o], y = m[o + 1], z = m[o + 2]
      if (!who[s] && performance.now() - start > 1 && used > 30) continue // the rest comes with the next states
      const what = g ? g.body ?? (g.seed % 2) : fleet.look[L + WHAT], w = known(s, what, g ? g.seed : fleet.look[L + SEED], g ? GEAR.indexOf(g.gear ?? 'nothing') : fleet.look[L + MORE], doing[s], g ? -9 : fleet.look[L + BORN], g ? Math.min(sky, SKY.cool) : seen && d < 110 && who[s] ? who[s]!.sky : sky) // nobody changes clothes in plain view
      if (used > MOST - 2) break; const id = strip(s), i = spot[s] * 20; { const f = g ? goes(g) ? there : m : m[o + BITS] & FRESH ? m : last; a[i] = f[o]; a[i + 1] = f[o + 1] - (changed[s] && f !== m ? seatWas[s] : seat[s]); a[i + 2] = f[o + 2]; a[i + 3] = f[o + 3]; a[i + 4] = x; a[i + 5] = y - seat[s]; a[i + 6] = z; a[i + 7] = m[o + 3]; a[i + 8] = phase[s * 2]; a[i + 9] = phase[s * 2 + 1]; a[i + 10] = f[o + SPEED] || -Math.abs(spin[s * 2 + 1]); a[i + 11] = m[o + SPEED] || -Math.abs(spin[s * 2]); /* less than nothing = turning on the spot */ a[i + 12] = doing[s]; a[i + 13] = before[s]; a[i + 14] = since[s]; const with_ = g ? GEAR.indexOf(g.gear ?? 'nothing') : fleet.look[L + MORE]; a[i + 15] = what !== DOG && (spin[s * 2] || spin[s * 2 + 1]) > 0 ? with_ + .25 : with_; a[i + 16] = seat[s]; a[i + 17] = seatWas[s]; a[i + 18] = seat[s] || g ? 0 : m[o + PITCH]; a[i + 19] = s * 8 + Math.min(what, 7) }
      const k = 1.07, own = needs(what < 5 ? doing[s] : 0), has = Math.floor(a[i + 15]) === BROLLY, up = has && !seat[s] ? roof : undefined; if (seen) {
        if (has && d < R[2] * k && (seat[s] || air.rain < .055)) all(sheets, id, d < R[1] ? furled().near : furled().mid, d < R[1] ? 0 : 1)
        if (up) { if (d < R[1] * k) all(sheets, id, up.near, 0); if (d > R[1] / k && d < R[2] * k) all(sheets, id, up.mid, 1); if (d > R[2] / k && d < R[3] * k) all(sheets, id, up.far, 2); if (d > R[3] / k) all(sheets, id, up.far, 3) }
        if (d < R[1] * k) { all(sheets, id, w.near, 0); all(sheets, id, own.near, 0) } if (d > R[1] / k && d < R[2] * k) { all(sheets, id, w.mid, 1); all(sheets, id, own.mid, 1) } if (d > R[2] / k && d < R[3] * k) all(what === DOG ? sheets : thin, id, w.far, 2); if (d > R[3] / k) all(what === DOG ? sheets : dots, id, w.dot, 3)
        if (what === DOG && d < R[2] && !g && who[ownerOf(s, fleet)]) push(sheets, id, strip(ownerOf(s, fleet)), 4 + CELL * 16, d < R[1] ? 0 : 1)
        if (d < 170 && feet < WHOLE) { where.array[feet * 2] = id; where.array[feet++ * 2 + 1] = what === DOG ? 99 : seat[s] || g ? 0 : m[o + PITCH] }
      }
      if (throws) if (d < 14) { all(casts, id, w.mid, 1); all(casts, id, own.mid, 1) } else all(casts, id, w.far, 2)
    }
    for (const l of lists) { l.g.instanceCount = l.n; l.at.clearUpdateRanges(); l.at.addUpdateRange(0, l.n * 4); l.at.needsUpdate = true }
    patch.instanceCount = feet; where.clearUpdateRanges(); where.addUpdateRange(0, feet * 2); where.needsUpdate = true; pass.show(used)
  }
  interface Kit { near: Int32Array; mid: Int32Array; far: Int32Array } let shades: Kit | undefined, stick: Kit | undefined; const BROLLY = GEAR.indexOf('umbrella'), kit = (l: string[]): Kit => ({ near: code(l, 0), mid: code(l, 1), far: code(l.slice(0, 1), 1) }), brolly = () => shades ??= kit(OPEN), furled = () => stick ??= kit(['umbrella'])
  const props: ({ near: Int32Array; mid: Int32Array } | undefined)[] = [], needs = (a: number) => props[a] ??= { near: code(ACT_PARTS[ACT[a]] ?? [], 0), mid: code(ACT_PARTS[ACT[a]] ?? [], 1) }
  const HEADLIKE = /^(head|ears|crop|short|side|pulled|curly|afro|bald|bob|long|wavy|longunder|tail|bun|topbun|stubby|beard|fullbeard|cap|beanie|turban|hardhat|bikehelmet|scarf|glasses|wires|shades|headphones)$/, BODYLIKE = /^(tee|fit|sweater|shell|shirt|vest|blazer|hood|collar|skirt|pencil|dress|backpack|straps|bagstrap|shoulderbag|[a-z]+[LR]|(far|dot).+)$/
  return {
    busy: () => !parts || !ready,
    /** Every frame. */
    update(fleet: Fleet, camera: Camera) {
      if (!parts || !ready) return
      const c = camera as PerspectiveCamera, fresh = fleet.version !== version; c.getWorldDirection(gaze)
      if (fresh || guestsSeen !== guestNews || gaze.dot(turned) < .985 /* 10 degrees: the net is cast 17 wider than the picture */ || c.position.distanceToSquared(stood) > 2) { version = fleet.version; guestsSeen = guestNews; sort(fleet, c, fresh) }
      pass.u.uMix.value = fleet.u.uLifeMix.value;
      pass.u.uTime.value = day.u.uDayTime.value; pass.u.uEye.value.copy(c.position)
      pass.draw(renderer, bones)
    },
    counts: () => lists.map(l => l.n),
  }
}
