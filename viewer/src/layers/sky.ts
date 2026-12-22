import { ACESFilmicToneMapping, BoxGeometry, Color, CubeCamera, DirectionalLight, DoubleSide, FogExp2, HemisphereLight, Mesh, OrthographicCamera, PCFShadowMap, PMREMGenerator, Scene, ShaderMaterial, SRGBColorSpace, Vector3 } from 'three'
import type { LayerFactory } from '../core/types'
import { cityCube, day } from '../core/day'
// Late September, mid-afternoon: azimuth 228 (southwest), 38 degrees up. +z is south.
const AZ = 228 * Math.PI / 180, EL = 38 * Math.PI / 180, MAP = 4096
// Colours below are display (sRGB) values: three mixes fog after tone mapping, so the dome must not be tone mapped.
const HAZE = 0xbdd0e0, ZENITH = 0x4f82bd, GROUND = 0x77736a
const srgb = (hex: number) => { const c = new Color(hex).getRGB({ r: 0, g: 0, b: 0 }, SRGBColorSpace); return new Vector3(c.r, c.g, c.b) }
const make: LayerFactory = ctx => {
  const { scene, renderer, sun } = ctx
  for (const o of scene.children.filter(o => (o as any).isLight)) scene.remove(o)
  sun.set(Math.sin(AZ) * Math.cos(EL), Math.sin(EL), -Math.cos(AZ) * Math.cos(EL))
  const night = day.hour > 19.3 || day.hour < 6.5 ? 1 : 0, dim = night ? .06 : 1
  day.u.uDayNight.value = night; day.u.uDaySun.value.copy(sun)
  renderer.toneMapping = ACESFilmicToneMapping; renderer.toneMappingExposure = 1
  scene.background = new Color(HAZE).multiplyScalar(dim); scene.fog = new FogExp2(new Color(HAZE).multiplyScalar(dim * .6), 5e-5)

  const dome = new Mesh(new BoxGeometry(20, 20, 20), new ShaderMaterial({
    side: DoubleSide, depthTest: false, depthWrite: false,
    uniforms: { sun: { value: sun }, haze: { value: srgb(HAZE).multiplyScalar(dim) }, zenith: { value: srgb(ZENITH).multiplyScalar(dim) }, ground: { value: srgb(GROUND) }, env: { value: 0 } },
    vertexShader: `varying vec3 d; void main() { d = position; gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.); }`,
    fragmentShader: `uniform vec3 sun, haze, zenith, ground; uniform float env; varying vec3 d;
      void main() {
        vec3 v = normalize(d); float up = max(v.y, 0.), s = max(dot(v, sun), 0.);
        vec3 c = mix(haze, zenith, pow(smoothstep(0., .75, up), .65));
        c += vec3(1., .9, .7) * (.10 * pow(s, 6.) + .25 * pow(s, 80.)) * smoothstep(0., .2, up);
        c = mix(c, vec3(1., .97, .9), smoothstep(.99994, .99998, s) * (1. - env));
        if (env > .5) { c = mix(c, vec3(dot(c, vec3(.3, .6, .1))), .35); c = mix(c, ground, smoothstep(0., -.08, v.y)); c = pow(c, vec3(2.2)); }
        else c += (fract(52.98 * fract(dot(gl_FragCoord.xy, vec2(.06711, .005837)))) - .5) / 255. * step(.001, up);
        gl_FragColor = vec4(c, 1.);
      }`,
  }))
  dome.frustumCulled = false; dome.renderOrder = -1000

  // what glass and water reflect: the same sky with a ground half, baked once
  const bake = new Scene(), pmrem = new PMREMGenerator(renderer)
  dome.material.uniforms.env.value = 1; bake.add(dome)
  scene.environment = pmrem.fromScene(bake, 0, 1, 100).texture; scene.environmentIntensity = .65; pmrem.dispose()
  new CubeCamera(1, 100, cityCube).update(renderer, bake)
  dome.material.uniforms.env.value = 0; scene.add(dome)

  const light = new DirectionalLight(0xffdfae, 4.2 * dim * .4 + (1 - night) * 2.52), shadow = light.shadow
  scene.add(light, light.target, new HemisphereLight(0xc6d8f2, 0xa8937a, 1.5 * dim))
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = PCFShadowMap; renderer.shadowMap.autoUpdate = false
  light.castShadow = true; shadow.mapSize.set(MAP, MAP); shadow.radius = 1.5

  // Tiles outside the view still have to be there to cast into it: give each tileset a second, coarse camera over the shadow area.
  const caster = new OrthographicCamera(), watched = new Set<any>()
  const fwd = new Vector3(), centre = new Vector3(), done = new Vector3(1e9, 0, 0)
  const right = new Vector3().crossVectors(new Vector3(0, 1, 0), sun).normalize(), top = new Vector3().crossVectors(sun, right)
  let width = 0, ground = 0, tiles = -1, timer = 1

  return {
    name: 'sky',
    update(dt, camera) {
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
      if (!changed && w === width && centre.distanceTo(done) < w * .06) return
      width = w; done.copy(centre)
      // snap to whole texels across the light, so edges do not crawl between renders
      const texel = w / MAP, a = centre.dot(right), b = centre.dot(top)
      centre.addScaledVector(right, Math.round(a / texel) * texel - a).addScaledVector(top, Math.round(b / texel) * texel - b)
      const dist = w + 800, c = shadow.camera
      light.target.position.copy(centre); light.position.copy(centre).addScaledVector(sun, dist)
      light.target.updateMatrixWorld(); light.updateMatrixWorld()
      c.left = c.bottom = -w / 2; c.right = c.top = w / 2; c.near = 1; c.far = dist + w; c.updateProjectionMatrix()
      shadow.normalBias = .05 + texel; shadow.bias = -(.05 + texel * .4) / c.far
      caster.copy(c as OrthographicCamera); caster.position.copy(light.position); caster.lookAt(centre); caster.updateMatrixWorld()
      renderer.shadowMap.needsUpdate = true
    },
  }
}
export default make
