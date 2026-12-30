// Sun, moon, sky, fog, shadows and what glass reflects, all following day.hour.
import { Color, CubeCamera, CustomToneMapping, DirectionalLight, DoubleSide, FogExp2, HalfFloatType, HemisphereLight, MathUtils, OrthographicCamera, PCFShadowMap, PMREMGenerator, Scene, SRGBColorSpace, type ShaderMaterial, Vector2, Vector3, WebGLCubeRenderTarget, type Camera, type WebGLRenderTarget } from 'three'
import type { LayerFactory } from '../core/types'
import { air, airLumps, cityCube, day } from '../core/day'
import { weather, type Kind } from '../core/weather'
import { sun as nearSun } from '../core/shade'
import { CITY, cloudMap, skyDome } from '../layers-lib/sky/dome'
import { cityMirror } from '../layers-lib/sky/city'
import { openSky } from '../layers-lib/sky/open'
import { aim, bright, cloudOver, linear, look, lookAt, moonAt, sunAt } from '../layers-lib/sky/light'
import { fancy } from '../core/quality'
// the sun's two shadow maps: texels, metres across near the ground, how often that is drawn again (share of its width), softness in metres
const SHADOWS = [{ map: 2560, wide: 145, most: 2600, near: .06, soft: .05 }, { map: 3072, wide: 1500, most: 7000, near: .08, soft: .7 }]
const SKYLIGHT = .5 // share of the sky's picture that lights things; light.ts's hemisphere adds what is thrown back by the ground
const TALL = 18, TALL_SOFT = .32 // the edge of a shadow thrown from more than TALL metres away is this soft
const GROUND = new Vector3(0x75 / 255, 0x73 / 255, 0x6f / 255), MOON = 0x9cacd0
const smooth = MathUtils.smoothstep, mix = MathUtils.lerp
/** Bad weather. Where the clouds begin (m; fair: above every mountain here); how thick they are; how high sea fog reaches; light of the town on low cloud and in fog. `veil` below: what the fog over us takes of the sun, 1.7 times what it takes along the ground, and as if we stood 15 m lower, for one mostly looks down into it; with less, shadows on the road were too sharp. */
const BASE: Record<Kind, number> = { clear: 2600, fair: 2600, overcast: 1150, drizzle: 500, rain: 700, downpour: 600, fog: 2600, snow: 400 }, DEEP = 380, FOG = 62, TOWN = new Vector3(.142, .122, .108)
/** Haze of fair weather: share of light it takes a metre at the sea, at noon and with the sun at the horizon; metres up in which it thins to a third, the same two; how much brighter it is towards the sun. */
const HAZE = { day: 1.05e-4, low: 2.2e-4, up: 290, down: 135, shine: .13 }

const make: LayerFactory = ctx => {
  const { scene, renderer, sun } = ctx
  for (const o of scene.children.filter(o => (o as any).isLight)) scene.remove(o)
  renderer.toneMapping = CustomToneMapping; renderer.toneMappingExposure = 1
  const gl = renderer.getContext(); renderer.capabilities.maxTextures = gl.getParameter(gl.MAX_COMBINED_TEXTURE_IMAGE_UNITS) // three warns, every frame, of more pictures than ONE stage may read, but counts those of both: the vehicles have 13 for their colours and 5 for their corners
  const background = new Color(), fog = new FogExp2(0, 6e-5); scene.background = background; scene.fog = fog

  const clouds = cloudMap(renderer), dome = skyDome(clouds), u = dome.material.uniforms
  scene.add(dome)
  const light = new DirectionalLight(), wide = new DirectionalLight(), hemi = new HemisphereLight(), open = openSky(ctx)
  nearSun.light = light
  scene.add(light, light.target, wide, wide.target, hemi) // `wide` only lends its shadow map to `light` (core/day.ts)
  const reversed = renderer.state.buffers.depth.getReversed()
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = PCFShadowMap; renderer.shadowMap.autoUpdate = false
  const casts = [light, wide].map((l, i) => { l.castShadow = true; l.shadow.autoUpdate = false; l.shadow.mapSize.setScalar(SHADOWS[i].map); return { ...SHADOWS[i], l, width: 0, done: new Vector3(1e9, 0, 0), drawn: new Vector3(), since: 1, stale: true } })

  // what glass and water reflect: the same sky with a ground half, baked again when the light has changed
  const bakeDome = skyDome(clouds, true), bake = new Scene(); bakeDome.material.uniforms = u; bake.add(bakeDome); bakeDome.layers.enable(1)
  const skyCube = new WebGLCubeRenderTarget(64, { type: HalfFloatType }), skyCamera = new CubeCamera(1, 100, skyCube); skyCamera.layers.set(1) // the dome alone: the city of the mirrors stands in the same scene
  day.u.uDaySky.value = skyCube.texture
  // what mirrors see (day.u.uDayCity): the sky alone at first, then the city around the camera (layers-lib/sky/city.ts)
  const city = cityMirror(ctx, bake, light, hemi), cityCamera = new CubeCamera(1, 100, cityCube)
  const pmrem = new PMREMGenerator(renderer); let env: WebGLRenderTarget | undefined
  // its filter adds up 256 looks at the sky. With the number written into the shader the compiler follows all 256 steps, which took it five times as long
  let filter: ShaderMaterial | null = null; Object.defineProperty(pmrem, '_ggxMaterial', { get: () => filter, set(m: ShaderMaterial | null) { filter = m; if (m) { m.uniforms.uMany = { value: 256 }; m.fragmentShader = 'uniform uint uMany;\n' + m.fragmentShader.replace('i < GGX_SAMPLES', 'i < uMany') } } })
  function rebake() {
    u.env.value = 1
    skyCamera.update(renderer, bake)
    env = pmrem.fromCubemap(skyCube.texture, env as WebGLCubeRenderTarget | undefined) // the types want a cube; any target of its size does
    scene.environment = env.texture; bakedLum = lum
    u.env.value = 0
  }

  // the light follows the sun; `dir` is where it comes from now
  const dir = new Vector3(), moon = new Vector3(), baked = new Float32Array(13).fill(-9), now = new Float32Array(13)
  let hour = NaN, sinceBake = 0, moonlit = false, lum = 0, bakedLum = 0
  const over = new Vector2(NaN, NaN) // where the camera was under the clouds
  // the weather as the sky needs it: all of it 0 in fair weather, eased towards what the kind asks for
  const sky = { base: 2600, mist: 0, over: 0, thick: 0, veil: 0, heaps: .55, inside: 0, white: 0 }, was = { over: 0, thick: 0, veil: 0, heaps: .55, inside: 0, white: 0 }; let cloud = NaN
  function follow(dt: number, y: number) {
    const n = weather.now, k = Math.abs(n.cloud - cloud) > .12 || cloud !== cloud ? 1 : 1 - Math.exp(-dt / 14); cloud = n.cloud // it was set at once
    sky.base += (BASE[weather.kind] - sky.base) * k; sky.mist += (+(weather.kind === 'fog') - sky.mist) * k; if (sky.mist < .002) sky.mist = 0
    const calm = weather.kind === 'fair' && Math.abs(n.cloud - .35) < .004 && n.sight > 44e3 && n.rain + n.snow < .001 && !sky.mist, { low, up } = air, over = smooth(n.cloud, .45, .97), above = smooth(y, sky.base + DEEP - 20, sky.base + DEEP + 160)
    const sight = calm ? 45e3 : Math.exp(mix(Math.log(n.sight), Math.log(mix(9e3, 32e3, smooth(y, FOG - 10, FOG + 120))), sky.mist)); fog.density = 6e-5 * Math.min(45e3 / sight, 1)
    low.w = calm ? 0 : smooth(Math.log(45e3 / sight) / Math.log(5), 0, 1); low.x = 3 / sight * low.w; if (sky.mist) low.w = Math.max(low.w, Math.min(sky.mist * 8, 1)); low.y = sky.mist * 3 / Math.max(n.sight, 150); low.z = FOG
    up.x = sky.base; up.y = calm ? 0 : .016 * over * over; up.z = sky.base + DEEP; up.w = 90; if (up.y > 0) low.w = Math.max(low.w, Math.min(over * 3, 1)); if (low.w > 0) airLumps()
    sky.inside = 1 - smooth(y, FOG - 14, FOG + 30); day.u.uDayVeil.value = (1 - Math.exp(-120 * low.y * low.w)) * sky.inside; /* a street's width of fog, there and back */ sky.over = calm ? 0 : over * (1 - above); sky.thick = Math.min(Math.sqrt(n.rain) * .9 + n.snow, 1); sky.veil = low.y ? 1 - Math.exp(-1.7 * low.y * Math.max(FOG - Math.max(y - 15, 12), 0) / Math.max(dir.y, .25)) : 0
    sky.white = weather.lying; sky.heaps = calm ? .55 : .55 + (n.cloud - .35) * (n.cloud < .35 ? 1.3 : .8)
    let news = false; for (const i in was) { const q = i as keyof typeof was; if (Math.abs(sky[q] - was[q]) > .002 || sky[q] === 0 && was[q] !== 0) { news = true; break } } if (news) for (const i in was) { const q = i as keyof typeof was; was[q] = sky[q] }
    return news
  }
  function relight() {
    hour = day.hour
    const el = sunAt(hour, sun), night = 1 - smooth(el, -6, 2), dark = smooth(-el, 3, 11)
    lookAt(el); if (sky.over || sky.veil || sky.white) cloudOver(sky.over, sky.thick, sky.veil, sky.white); moonAt(hour, moon); u.over.value = sky.over; u.thick.value = sky.thick; u.heaps.value = sky.heaps
    // the sun is dark at the horizon and the moon only fades in well below it, so the hand-over is unseen
    moonlit = el < -3
    if (moonlit) { dir.copy(moon); light.color.set(MOON); light.intensity = .7 * smooth(-el, 3.5, 10) * (1 - look.lost) }
    else { aim(Math.atan2(sun.x, -sun.z) * MathUtils.RAD2DEG, Math.max(el, 1.5), dir); light.color.copy(look.sun); light.intensity = look.sunStrength }
    hemi.color.copy(look.hemiSky); hemi.groundColor.copy(look.hemiGround); hemi.intensity = look.hemiStrength
    day.u.uDayNight.value = night; day.u.uDaySun.value.copy(dir)
    const top = linear(look.zenith, day.u.uDayTop.value), low = linear(look.horizon, day.u.uDayLow.value)
    lum = .3 * (top.x + low.x) + .6 * (top.y + low.y) + .1 * (top.z + low.z)

    u.sun.value.copy(sun); u.moon.value.copy(moon); u.zenith.value.copy(look.zenith); u.horizon.value.copy(look.horizon); u.glow.value.copy(look.glow)
    u.glowAmount.value = look.glowAmount; u.dark.value = dark; u.city.value = night
    u.halo.value.set(1, .9, .7).lerp(look.glow, smooth(-el, -20, -4)).multiplyScalar(look.halo)
    const c = look.sun.getRGB({ r: 0, g: 0, b: 0 }, SRGBColorSpace)
    u.disc.value.set(c.r, c.g, c.b).lerp(u.cloud.value.set(1, 1, .96), smooth(el, 0, fancy ? 12 : 25) * .8 + .1)
    // clouds: the horizon's colour, lit by the sun or, at night, barely by the city
    u.cloud.value.copy(look.horizon).lerp(look.glow, look.glowAmount * .7).lerp(u.disc.value, .45 * smooth(el, -4, 10))
    // the ground as mirrors see it, and what hides the sky throws back: both live off the sun
    const high = light.intensity * Math.max(dir.y, 0) / 5.3
    u.shadow.value.copy(look.horizon).lerp(look.zenith, .45).multiplyScalar(.86 - .2 * night)
    u.bright.value = bright(night)
    u.ground.value.copy(GROUND).multiplyScalar(moonlit ? .08 : MathUtils.clamp(.35 + .65 * high + .3 * look.lost * (1 - night) - .35 * night, .08, 1))
    day.u.uDayFill.value.set(.36, .34, .32); day.u.uDayBounce.value.set(light.color.r, light.color.g, light.color.b).multiplyScalar(light.intensity * .36)
    // ctx.sun is the true sun; once it has set it points straight down, so that nothing glitters or glows from it
    if (el < -1) sun.set(.001, -1, 0).normalize()
    now.set([...look.zenith.toArray(), ...look.horizon.toArray(), ...u.glow.value.toArray().map((x: number) => x * look.glowAmount), night * .1, Math.atan2(u.sun.value.x, u.sun.value.z) * look.glowAmount * .1, sky.over * .3, sky.veil * .3 + sky.heaps * .1])
  }
  /** The haze has the colour of the sky behind it, or hills would stand out from it: `fog.color` that of the horizon away from the sun, `air` what is added towards the sun and further up (core/day.ts).
   *  The haze of fair weather lies low. In the morning and the evening it is thicker and lower: it fills the valley and the harbour. */
  const ahead = new Vector3(), tilt = new Vector3(), away = new Vector3(), under = new Vector3()
  function horizon(w: number, out: Vector3) { // w = share of the sun's glow
    const h = look.horizon, g = look.glow, city = day.u.uDayNight.value
    let x = h.x + (g.x - h.x) * w + CITY.x * city, y = h.y + (g.y - h.y) * w + CITY.y * city, z = h.z + (g.z - h.z) * w + CITY.z * city
    if (sky.over) { x += (TOWN.x - CITY.x) * city * sky.over; y += (TOWN.y - CITY.y) * city * sky.over; z += (TOWN.z - CITY.z) * city * sky.over }
    if (sky.mist) { const m = .3 * x + .6 * y + .1 * z, k = sky.mist * .8, l = m * (1.07 - .13 * sky.inside), t = sky.mist * city * (.5 + .5 * sky.inside); x += (l * 1.0 - x) * k + .1 * t; y += (l * 1.005 - y) * k + .085 * t; z += (l * 1.02 - z) * k + .07 * t } // white from above, greyer inside; at night full of the town's light
    return out.set(x, y, z)
  }
  function haze(camera: Camera) {
    const s = u.sun.value as Vector3, flat = Math.hypot(s.x, s.z) || 1
    if (fancy) {
      horizon(0, away); horizon(look.glowAmount, under); const { fair, sun: to, glow, top } = air, z = look.zenith, h = look.horizon, el = Math.asin(s.y) * MathUtils.RAD2DEG, low = 1 - smooth(Math.abs(el - 1), 4, 22), dark = smooth(-el, 2, 9), am = day.hour < 13 ? 1 : .7
      glow.x = under.x - away.x; glow.y = under.y - away.y; glow.z = under.z - away.z; const t = 1 - sky.mist; top.x = (z.x - h.x) * t; top.y = (z.y - h.y) * t; top.z = (z.z - h.z) * t
      to.x = s.x / flat; to.z = s.z / flat; to.y = s.y; to.w = flat
      fair.x = mix(HAZE.day, HAZE.low, low * am) * (1 - .45 * dark) * Math.min(45e3 / Math.max(weather.now.sight, 1), 1); fair.y = 1 / mix(HAZE.up, HAZE.down, low * am); fair.z = HAZE.shine * smooth(el, -3, 5) * (1 - look.lost)
    } else { // as it was: one colour for all of the picture, that of the middle
      camera.getWorldDirection(ahead); tilt.set(0, 1, 0).applyQuaternion(camera.quaternion); ahead.addScaledVector(tilt, -ahead.y).setY(0).normalize()
      const t = .5 + .5 * (ahead.x * s.x + ahead.z * s.z) / flat; horizon(look.glowAmount * (.25 * t * t + .75 * t ** 6), away)
    }
    fog.color.setRGB(away.x, away.y, away.z, SRGBColorSpace); u.haze.value.copy(away)
    background.copy(fog.color)
  }
  follow(0, ctx.camera.position.y); relight(); haze(ctx.camera); rebake(); baked.set(now)
  u.env.value = 1; cityCamera.update(renderer, bake); u.env.value = 0

  // Tiles outside the view still have to be there to cast into it: give each tileset a second, coarse camera over the shadow area.
  const caster = new OrthographicCamera(), watched = new Set<any>()
  const fwd = new Vector3(), centre = new Vector3(), right = new Vector3(), top = new Vector3(), UP = new Vector3(0, 1, 0), size = new Vector2()
  let ground = 0, tiles = -1, timer = 1, drift = 0

  function cast(m: (typeof casts)[number], p: Vector3, h: number) {
    if (light.intensity <= 0) { m.stale = true; return false } // no sun, no shadow: neither drawn nor looked up
    // coverage follows height, in 25 % steps so the texel size rarely changes
    const w = Math.min(m.most, m.wide * 1.25 ** Math.ceil(Math.log(Math.max(1, h / 50)) / Math.log(1.25)))
    const flat = Math.hypot(fwd.x, fwd.z), hit = fwd.y < -.01 ? h * flat / -fwd.y : 1e9, ahead = Math.min(hit, w * .35)
    centre.set(p.x + (flat ? fwd.x / flat * ahead : 0), ground, p.z + (flat ? fwd.z / flat * ahead : 0))
    // the sun (or moon) has moved: a quarter degree, but no more than 10 times a second while the clock runs
    const turned = dir.angleTo(m.drawn) > (moonlit ? .75 : .25) * MathUtils.DEG2RAD && (!day.speed || m.since >= .1)
    if (!m.stale && w === m.width && centre.distanceTo(m.done) < w * m.near && !(turned && light.intensity > 0)) return false
    m.width = w; m.done.copy(centre); m.drawn.copy(dir); m.since = 0; m.stale = false
    right.crossVectors(UP, dir).normalize(); top.crossVectors(dir, right)
    // snap to whole texels across the light, so edges do not crawl between renders
    const texel = w / m.map, a = centre.dot(right), b = centre.dot(top), { l } = m, shadow = l.shadow, c = shadow.camera
    centre.addScaledVector(right, Math.round(a / texel) * texel - a).addScaledVector(top, Math.round(b / texel) * texel - b)
    const dist = w / 2 + 800
    l.target.position.copy(centre); l.position.copy(centre).addScaledVector(dir, dist)
    l.target.updateMatrixWorld(); l.updateMatrixWorld()
    c.left = c.bottom = -w / 2; c.right = c.top = w / 2; c.near = 1; c.far = dist + w; (c as any)._reversedDepth = reversed; c.updateProjectionMatrix()
    shadow.normalBias = .03 + texel; shadow.bias = -(.04 + texel * (l === light ? .5 : 1.2)) / c.far; shadow.updateMatrices(l)
    day.u.uDayFar.value.copy(light.shadow.matrix).invert().premultiply(wide.shadow.matrix)
    const soft = day.u.uDayPenumbra.value
    if (l === light) soft.set(Math.max(m.soft / w, .8 / m.map), Math.max(TALL_SOFT / w, 1.2 / m.map), TALL / c.far, soft.w)
    else { soft.w = Math.max(m.soft / w, 1 / m.map); caster.copy(c as OrthographicCamera); caster.position.copy(l.position); caster.lookAt(centre); caster.updateMatrixWorld() }
    shadow.needsUpdate = renderer.shadowMap.needsUpdate = true
    return true
  }

  return {
    name: 'sky', busy: city.busy,
    update(dt, camera) {
      const news = follow(dt, camera.position.y); if (news || day.hour !== hour) relight()
      if (sky.over) { // the ceiling drifts with the wind, and passes overhead as one flies under it
        const w = weather.u.uWind.value, r = u.roll.value, q = camera.position, far = .5 / Math.max(sky.base - q.y, 150); let x = q.x - over.x, z = q.z - over.y; if (!(Math.hypot(x, z) < 400 * dt + 1)) x = z = 0
        over.set(q.x, q.z); r.set((r.x + w.x * dt * .0014 - x * far) % 1000, (r.y + w.y * dt * .0014 - z * far) % 1000)
      }
      haze(camera)
      drift = (drift + dt * .0004) % 10; u.drift.value.set(drift, drift)
      u.px.value = 2 / (camera.projectionMatrix.elements[5] * renderer.getDrawingBufferSize(size).y)
      // reflections. The city's cube draws the dome in its linear mode, so the switch is around it
      u.env.value = 1; city.update(dt, camera.position); u.env.value = 0
      // the sky's light: at most 5 times a second, and only when it has visibly changed
      if ((sinceBake += dt) >= .2 && now.some((x, i) => Math.abs(x - baked[i]) > .006)) { sinceBake = 0; baked.set(now); rebake() }
      // between bakes, the sky's light on things still dims and brightens smoothly
      scene.environmentIntensity = SKYLIGHT / u.bright.value * MathUtils.clamp(lum / bakedLum, .7, 1.4)
      for (const c of casts) c.since += dt
      const p = camera.position
      if ((timer += dt) >= .5) {
        timer = 0; ground = ctx.groundAt(p.x, p.z) ?? ground
        let sum = 0
        for (const g of scene.children as any[]) {
          const t = g.tilesRenderer
          if (!t || !String(t.rootURL).includes('/buildings/')) continue
          if (!watched.has(t) && casts[1].width) { watched.add(t); t.setCamera(caster); t.setResolution(caster, 600, 600) }
          g.traverse((o: any) => { if (o.isMesh) { o.castShadow = true; o.material.shadowSide = DoubleSide; sum += o.id } })
        }
        sum += day.shadows; if (sum !== tiles) for (const c of casts) c.stale = true
        tiles = sum
      }
      // one map a frame: the near one first, then the far one, then how much sky each place sees
      const h = Math.max(p.y - ground, 1); camera.getWorldDirection(fwd)
      if (!casts.some(c => cast(c, p, h))) open(dt, camera, ground, tiles)
    },
  }
}
export default make
