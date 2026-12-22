import { AdditiveBlending, BufferAttribute, InstancedBufferAttribute, InstancedBufferGeometry, LinearFilter, Mesh, ShaderMaterial, Texture, UniformsLib, UniformsUtils, Vector2 } from 'three'
import type { LayerFactory } from '../core/types'
import { day } from '../core/day'
// Street lamps at night, from pipeline/lamplight/pack.py: the lamp map behind lampLight(), and the glow of every lamp head in one draw call.
const TILE = '/tiles/lamplight/490500_5458500' // ponytail: one tile; with more, stitch their maps into one texture

const make: LayerFactory = async ctx => {
  const get = async (ext: string) => { const r = await fetch(`${TILE}.${ext}`); if (!r.ok) throw new Error(r.url + ' ' + r.status); return r }
  const [box, png, heads] = await Promise.all([get('json').then(r => r.json()), get('png').then(r => r.blob()), get('bin').then(r => r.arrayBuffer())])
  // data, not a picture: row 0 is the north edge, no colour conversion
  const map = new Texture(await createImageBitmap(png, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }))
  map.flipY = false; map.generateMipmaps = false; map.minFilter = map.magFilter = LinearFilter; map.needsUpdate = true
  day.u.uDayLamp.value = map; day.u.uDayLampBox.value.set(box.x, box.z, box.size)

  const geo = new InstancedBufferGeometry()
  geo.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); geo.setIndex([0, 1, 2, 0, 2, 3])
  geo.setAttribute('lamp', new InstancedBufferAttribute(new Float32Array(heads), 4)); geo.instanceCount = heads.byteLength / 16
  const view = new Vector2(), uniforms = { ...UniformsUtils.merge([UniformsLib.fog]), night: day.u.uDayNight, screen: { value: view } }
  const glow = new Mesh(geo, new ShaderMaterial({
    uniforms, fog: true, transparent: true, depthWrite: false, blending: AdditiveBlending,
    vertexShader: /* glsl */`
#include <fog_pars_vertex>
attribute vec4 lamp; uniform vec2 screen; uniform float night;
varying vec2 px; varying vec3 colour; varying float core, halo, peak, soft, reach;
void main() {
  vec4 mvPosition = viewMatrix * vec4(lamp.xyz, 1.);
  float dist = length(mvPosition.xyz), perMetre = .5 * screen.y * projectionMatrix[1][1] / dist; // pixels per metre there
  mvPosition.xyz *= max(dist - .6, 0.) / dist;   // towards the eye, so the lamp's own head does not hide it; same place on screen
  // gaussians, in pixels. The core never gets thinner than about 1.5 px across, so it cannot shimmer
  float floor_ = .65 * max(1., screen.x / 2200.);
  core = max(.09 * perMetre, floor_); halo = clamp(.55 * perMetre, 2. * core, 45.);
  float resolved = smoothstep(floor_, 5. * floor_, .09 * perMetre);
  peak = mix(1.7, 5., resolved) * exp(-dist / 7000.) * night;
  soft = .22 * smoothstep(2., 9., .55 * perMetre) * night;
  reach = max(3.2 * core, soft > 0. ? 2.8 * halo : 0.);
  colour = mix(vec3(1., .86, .66), vec3(1., .46, .1), lamp.w);
  px = position.xy * reach;
  gl_Position = projectionMatrix * mvPosition;
  gl_Position.xy += px * 2. / screen * gl_Position.w;
  #include <fog_vertex>
}`,
    fragmentShader: /* glsl */`
#include <fog_pars_fragment>
varying vec2 px; varying vec3 colour; varying float core, halo, peak, soft, reach;
void main() {
  float r2 = dot(px, px);
  float a = peak * exp(-.5 * r2 / (core * core)) + soft * exp(-.5 * r2 / (halo * halo));
  a *= 1. - smoothstep(.6, 1., sqrt(r2) / reach); // round off before the quad's edge
  gl_FragColor = vec4(colour * a, 1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #ifdef USE_FOG
    #ifdef FOG_EXP2
      gl_FragColor.rgb *= exp(-fogDensity * fogDensity * vFogDepth * vFogDepth);
    #else
      gl_FragColor.rgb *= 1. - smoothstep(fogNear, fogFar, vFogDepth);
    #endif
  #endif
}`,
  }))
  glow.frustumCulled = false; glow.visible = false; glow.renderOrder = 10; ctx.scene.add(glow)
  return {
    name: 'lamps',
    update() {
      glow.visible = day.u.uDayNight.value > .01
      if (glow.visible) ctx.renderer.getDrawingBufferSize(view)
    },
  }
}
export default make
