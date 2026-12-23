// Sun, moon, sky, fog, shadows and what glass reflects, all following day.hour.
import { Color, CubeCamera, CustomToneMapping, DirectionalLight, DoubleSide, FogExp2, HalfFloatType, HemisphereLight, MathUtils, OrthographicCamera, PCFShadowMap, PMREMGenerator, Scene, SRGBColorSpace, Vector2, Vector3, WebGLCubeRenderTarget, type Camera, type WebGLRenderTarget } from 'three'
import type { LayerFactory } from '../core/types'
import { cityCube, day } from '../core/day'
import { CITY, cloudMap, skyDome } from '../layers-lib/sky/dome'
import { cityMirror } from '../layers-lib/sky/city'
import { openSky } from '../layers-lib/sky/open'
import { aim, bright, linear, look, lookAt, moonAt, sunAt } from '../layers-lib/sky/light'
// the sun's two shadow maps: texels, metres across near the ground, how often that is drawn again (share of its width), softness in metres
const SHADOWS = [{ map: 2560, wide: 145, most: 2600, near: .06, soft: .05 }, { map: 3072, wide: 1500, most: 7000, near: .08, soft: .7 }]
const SKYLIGHT = .5 // share of the sky's picture that lights things; light.ts's hemisphere adds what is thrown back by the ground
const TALL = 18, TALL_SOFT = .32 // the edge of a shadow thrown from more than TALL metres away is this soft
const GROUND = new Vector3(0x75 / 255, 0x73 / 255, 0x6f / 255), MOON = 0x9cacd0
const smooth = MathUtils.smoothstep

const make: LayerFactory = ctx => {
  const { scene, renderer, sun } = ctx
  for (const o of scene.children.filter(o => (o as any).isLight)) scene.remove(o)
  renderer.toneMapping = CustomToneMapping; renderer.toneMappingExposure = 1
  const background = new Color(), fog = new FogExp2(0, 6e-5); scene.background = background; scene.fog = fog

  const clouds = cloudMap(renderer), dome = skyDome(clouds), u = dome.material.uniforms
  scene.add(dome)
  const light = new DirectionalLight(), wide = new DirectionalLight(), hemi = new HemisphereLight(), open = openSky(ctx)
  scene.add(light, light.target, wide, wide.target, hemi) // `wide` only lends its shadow map to `light` (core/day.ts)
  const reversed = renderer.state.buffers.depth.getReversed()
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = PCFShadowMap; renderer.shadowMap.autoUpdate = false
  const casts = [light, wide].map((l, i) => { l.castShadow = true; l.shadow.autoUpdate = false; l.shadow.mapSize.setScalar(SHADOWS[i].map); return { ...SHADOWS[i], l, width: 0, done: new Vector3(1e9, 0, 0), drawn: new Vector3(), since: 1, stale: true } })

  // what glass and water reflect: the same sky with a ground half, baked again when the light has changed
  const bakeDome = skyDome(clouds), bake = new Scene(); bakeDome.material.uniforms = u; bake.add(bakeDome); bakeDome.layers.enable(1)
  const skyCube = new WebGLCubeRenderTarget(64, { type: HalfFloatType }), skyCamera = new CubeCamera(1, 100, skyCube); skyCamera.layers.set(1) // the dome alone: the city of the mirrors stands in the same scene
  day.u.uDaySky.value = skyCube.texture
  // what mirrors see (day.u.uDayCity): the sky alone at first, then the city around the camera (layers-lib/sky/city.ts)
  const city = cityMirror(ctx, bake, light, hemi), cityCamera = new CubeCamera(1, 100, cityCube)
  const pmrem = new PMREMGenerator(renderer); let env: WebGLRenderTarget | undefined
  function rebake() {
    u.env.value = 1
    skyCamera.update(renderer, bake)
    env = pmrem.fromCubemap(skyCube.texture, env as WebGLCubeRenderTarget | undefined) // the types want a cube; any target of its size does
    scene.environment = env.texture; bakedLum = lum
    u.env.value = 0
  }

  // the light follows the sun; `dir` is where it comes from now
  const dir = new Vector3(), moon = new Vector3(), baked = new Float32Array(11).fill(-9), now = new Float32Array(11)
  let hour = NaN, sinceBake = 0, moonlit = false, lum = 0, bakedLum = 0
  function relight() {
    hour = day.hour
    const el = sunAt(hour, sun), night = 1 - smooth(el, -6, 2), dark = smooth(-el, 3, 11)
    lookAt(el); moonAt(hour, moon)
    // the sun is dark at the horizon and the moon only fades in well below it, so the hand-over is unseen
    moonlit = el < -3
    if (moonlit) { dir.copy(moon); light.color.set(MOON); light.intensity = .7 * smooth(-el, 3.5, 10) }
    else { aim(Math.atan2(sun.x, -sun.z) * MathUtils.RAD2DEG, Math.max(el, 1.5), dir); light.color.copy(look.sun); light.intensity = look.sunStrength }
    hemi.color.copy(look.hemiSky); hemi.groundColor.copy(look.hemiGround); hemi.intensity = look.hemiStrength
    day.u.uDayNight.value = night; day.u.uDaySun.value.copy(dir)
    const top = linear(look.zenith, day.u.uDayTop.value), low = linear(look.horizon, day.u.uDayLow.value)
    lum = .3 * (top.x + low.x) + .6 * (top.y + low.y) + .1 * (top.z + low.z)

    u.sun.value.copy(sun); u.moon.value.copy(moon); u.zenith.value.copy(look.zenith); u.horizon.value.copy(look.horizon); u.glow.value.copy(look.glow)
    u.glowAmount.value = look.glowAmount; u.dark.value = dark; u.city.value = night
    u.halo.value.set(1, .9, .7).lerp(look.glow, smooth(-el, -20, -4)).multiplyScalar(look.halo)
    const c = look.sun.getRGB({ r: 0, g: 0, b: 0 }, SRGBColorSpace)
    u.disc.value.set(c.r, c.g, c.b).lerp(u.cloud.value.set(1, 1, .96), smooth(el, 0, 25) * .8 + .1)
    // clouds: the horizon's colour, lit by the sun or, at night, barely by the city
    u.cloud.value.copy(look.horizon).lerp(look.glow, look.glowAmount * .7).lerp(u.disc.value, .45 * smooth(el, -4, 10))
    // the ground as mirrors see it, and what hides the sky throws back: both live off the sun
    const high = light.intensity * Math.max(dir.y, 0) / 5.3
    u.shadow.value.copy(look.horizon).lerp(look.zenith, .45).multiplyScalar(.86 - .2 * night)
    u.bright.value = bright(night)
    u.ground.value.copy(GROUND).multiplyScalar(moonlit ? .08 : MathUtils.clamp(.35 + .65 * high - .35 * night, .08, 1))
    day.u.uDayFill.value.set(.36, .34, .32); day.u.uDayBounce.value.set(light.color.r, light.color.g, light.color.b).multiplyScalar(light.intensity * .36)
    // ctx.sun is the true sun; once it has set it points straight down, so that nothing glitters or glows from it
    if (el < -1) sun.set(.001, -1, 0).normalize()
    now.set([...look.zenith.toArray(), ...look.horizon.toArray(), ...u.glow.value.toArray().map((x: number) => x * look.glowAmount), night * .1, Math.atan2(u.sun.value.x, u.sun.value.z) * look.glowAmount * .1])
  }
  /** The horizon where the camera looks: fog must end in the colour of the sky behind it. */
  const ahead = new Vector3(), tilt = new Vector3()
  function haze(camera: Camera) {
    camera.getWorldDirection(ahead); tilt.set(0, 1, 0).applyQuaternion(camera.quaternion)
    ahead.addScaledVector(tilt, -ahead.y).setY(0).normalize()
    const s = u.sun.value as Vector3, t = .5 + .5 * (ahead.x * s.x + ahead.z * s.z) / (Math.hypot(s.x, s.z) || 1)
    const w = look.glowAmount * (.25 * t * t + .75 * t ** 6), h = look.horizon, g = look.glow, city = day.u.uDayNight.value
    fog.color.setRGB(h.x + (g.x - h.x) * w + CITY.x * city, h.y + (g.y - h.y) * w + CITY.y * city, h.z + (g.z - h.z) * w + CITY.z * city, SRGBColorSpace)
    background.copy(fog.color)
  }
  relight(); rebake(); baked.set(now)
  u.env.value = 1; cityCamera.update(renderer, bake); u.env.value = 0

  // Tiles outside the view still have to be there to cast into it: give each tileset a second, coarse camera over the shadow area.
  const caster = new OrthographicCamera(), watched = new Set<any>()
  const fwd = new Vector3(), centre = new Vector3(), right = new Vector3(), top = new Vector3(), UP = new Vector3(0, 1, 0), size = new Vector2()
  let ground = 0, tiles = -1, timer = 1, drift = 0

  function cast(m: (typeof casts)[number], p: Vector3, h: number) {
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
      if (day.hour !== hour) relight()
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
