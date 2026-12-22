// Sun, moon, sky, fog, shadows and what glass reflects, all following day.hour.
import { ACESFilmicToneMapping, Color, CubeCamera, DirectionalLight, DoubleSide, FogExp2, HalfFloatType, HemisphereLight, MathUtils, OrthographicCamera, PCFShadowMap, PMREMGenerator, Scene, SRGBColorSpace, Vector2, Vector3, WebGLCubeRenderTarget, type Camera, type WebGLRenderTarget } from 'three'
import type { LayerFactory } from '../core/types'
import { cityCube, day } from '../core/day'
import { CITY, skyDome } from '../layers-lib/sky/dome'
import { cityMirror } from '../layers-lib/sky/city'
import { aim, linear, look, lookAt, moonAt, sunAt } from '../layers-lib/sky/light'
const MAP = 4096, GROUND = new Vector3(0x75 / 255, 0x73 / 255, 0x6f / 255), MOON = 0x8fa8dc
const smooth = MathUtils.smoothstep

const make: LayerFactory = ctx => {
  const { scene, renderer, sun } = ctx
  for (const o of scene.children.filter(o => (o as any).isLight)) scene.remove(o)
  renderer.toneMapping = ACESFilmicToneMapping; renderer.toneMappingExposure = 1
  const background = new Color(), fog = new FogExp2(0, 5e-5); scene.background = background; scene.fog = fog

  const dome = skyDome(), u = dome.material.uniforms
  scene.add(dome)
  const light = new DirectionalLight(), hemi = new HemisphereLight(), shadow = light.shadow
  scene.add(light, light.target, hemi)
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = PCFShadowMap; renderer.shadowMap.autoUpdate = false
  light.castShadow = true; shadow.mapSize.set(MAP, MAP); shadow.radius = 1.5

  // what glass and water reflect: the same sky with a ground half, baked again when the light has changed
  const bakeDome = skyDome(), bake = new Scene(); bakeDome.material.uniforms = u; bake.add(bakeDome)
  const skyCube = new WebGLCubeRenderTarget(64, { type: HalfFloatType }), skyCamera = new CubeCamera(1, 100, skyCube)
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
    const moonlit = el < -3
    if (moonlit) { dir.copy(moon); light.color.set(MOON); light.intensity = .7 * smooth(-el, 3.5, 10) }
    else { aim(Math.atan2(sun.x, -sun.z) * MathUtils.RAD2DEG, Math.max(el, 1.5), dir); light.color.copy(look.sun); light.intensity = look.sunStrength }
    hemi.color.copy(look.hemiSky); { const c = hemi.color, l = .2126 * c.r + .7152 * c.g + .0722 * c.b, k = .95 * (1 - night); c.setRGB(c.r + (l - c.r) * k, c.g + (l - c.g) * k, c.b + (l - c.b) * k) } /* light bounced off the city: shade is cool, not blue */ hemi.groundColor.copy(look.hemiGround); hemi.intensity = look.hemiStrength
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
    u.ground.value.copy(GROUND).multiplyScalar(MathUtils.clamp(look.hemiStrength / 1.5 - .2 * night, .08, 1))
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
  const fwd = new Vector3(), centre = new Vector3(), done = new Vector3(1e9, 0, 0)
  const right = new Vector3(), top = new Vector3(), drawn = new Vector3(), UP = new Vector3(0, 1, 0), size = new Vector2()
  let width = 0, ground = 0, tiles = -1, timer = 1, sinceDraw = 1, drift = 0

  return {
    name: 'sky', busy: city.busy,
    update(dt, camera) {
      if (day.hour !== hour) relight()
      haze(camera)
      drift = (drift + dt * .006) % 1000; u.drift.value.set(drift, drift * .3)
      u.px.value = 2 / (camera.projectionMatrix.elements[5] * renderer.getDrawingBufferSize(size).y)
      // reflections. The city's cube draws the dome in its linear mode, so the switch is around it
      u.env.value = 1; city.update(dt, camera.position); u.env.value = 0
      // the sky's light: at most 5 times a second, and only when it has visibly changed
      if ((sinceBake += dt) >= .2 && now.some((x, i) => Math.abs(x - baked[i]) > .006)) { sinceBake = 0; baked.set(now); rebake() }
      // between bakes, the sky's light on things still dims and brightens smoothly
      scene.environmentIntensity = .65 * MathUtils.clamp(lum / bakedLum, .7, 1.4)
      sinceDraw += dt
      const p = camera.position
      let changed = false
      if ((timer += dt) >= .5) {
        timer = 0; ground = ctx.groundAt(p.x, p.z) ?? ground
        let sum = 0
        for (const g of scene.children as any[]) {
          const t = g.tilesRenderer
          if (!t || !String(t.rootURL).includes('/buildings/')) continue
          if (!watched.has(t) && width) { watched.add(t); t.setCamera(caster); t.setResolution(caster, 1024, 1024) }
          g.traverse((o: any) => { if (o.isMesh) { o.castShadow = true; o.material.shadowSide = DoubleSide; sum += o.id } })
        }
        sum += day.shadows; changed = sum !== tiles; tiles = sum
      }
      // coverage follows height, in 25 % steps so the texel size rarely changes
      const h = Math.max(p.y - ground, 1), w = Math.min(5000, 400 * 1.25 ** Math.ceil(Math.log(Math.max(1, h / 50)) / Math.log(1.25)))
      camera.getWorldDirection(fwd)
      const flat = Math.hypot(fwd.x, fwd.z), hit = fwd.y < -.01 ? h * flat / -fwd.y : 1e9, ahead = Math.min(hit, w * .35)
      centre.set(p.x + (flat ? fwd.x / flat * ahead : 0), ground, p.z + (flat ? fwd.z / flat * ahead : 0))
      // the sun (or moon) has moved: a quarter degree, but no more than 10 times a second while the clock runs
      const turned = dir.angleTo(drawn) > (moonlit ? .75 : .25) * MathUtils.DEG2RAD && (!day.speed || sinceDraw >= .1)
      if (!changed && w === width && centre.distanceTo(done) < w * .06 && !(turned && light.intensity > 0)) return
      width = w; done.copy(centre); drawn.copy(dir); sinceDraw = 0
      right.crossVectors(UP, dir).normalize(); top.crossVectors(dir, right)
      // snap to whole texels across the light, so edges do not crawl between renders
      const texel = w / MAP, a = centre.dot(right), b = centre.dot(top)
      centre.addScaledVector(right, Math.round(a / texel) * texel - a).addScaledVector(top, Math.round(b / texel) * texel - b)
      const dist = w + 800, c = shadow.camera
      light.target.position.copy(centre); light.position.copy(centre).addScaledVector(dir, dist)
      light.target.updateMatrixWorld(); light.updateMatrixWorld()
      c.left = c.bottom = -w / 2; c.right = c.top = w / 2; c.near = 1; c.far = dist + w; c.updateProjectionMatrix()
      shadow.normalBias = .05 + texel; shadow.bias = -(.05 + texel * .4) / c.far
      caster.copy(c as OrthographicCamera); caster.position.copy(light.position); caster.lookAt(centre); caster.updateMatrixWorld()
      renderer.shadowMap.needsUpdate = true
    },
  }
}
export default make
