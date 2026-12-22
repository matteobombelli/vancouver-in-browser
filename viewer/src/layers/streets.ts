import { MeshStandardMaterial } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
/** Raised sidewalks, kerbs and road paint near the camera. Leaves load within RANGE and dither in from 400 m to 250 m. */
const RANGE = 500, ERROR = 4 // ERROR: geometricError of each leaf's parent in the tileset
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: 1, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -4 })
  mat.onBeforeCompile = s => {
    s.vertexShader = 'varying vec3 vStreet;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvStreet = (modelMatrix * vec4(transformed, 1.)).xyz;')
    s.fragmentShader = `varying vec3 vStreet;
float streetHash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
` + s.fragmentShader
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
      float streetFar = smoothstep(250., 400., distance(vStreet, cameraPosition));
      if (streetFar > fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))))) discard;`)
      // a little grain so flat fills sit with the ground texture, gone where it would shimmer
      .replace('#include <color_fragment>', `#include <color_fragment>
      diffuseColor.rgb *= 1. + .09 * (streetHash(floor(vStreet.xz * 8.)) - .5) * (1. - smoothstep(.03, .12, length(fwidth(vStreet.xz))));`)
  }
  const s = streamTiles(ctx, 'streets', () => mat)
  s.tiles.group.name = 'streets'
  return {
    name: 'streets', busy: s.busy,
    update() {
      // screen error = geometricError * pixels-per-radian / distance, so this target means "refine within RANGE metres" at any window size
      s.tiles.errorTarget = ERROR * ctx.renderer.domElement.height / (2 * Math.tan(ctx.camera.fov * Math.PI / 360)) / RANGE
      s.update()
    },
  }
}
export default make
