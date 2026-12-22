import { MeshStandardMaterial } from 'three'
import type { LayerFactory } from '../core/types'
import { streamTiles } from '../core/tileset'
/** Docks, decks, boats and seawalls. The alpha of the vertex colour says what a wall is made of (pipeline/shoreworks/pack.py), uv = metres along it and up or across. */
const make: LayerFactory = ctx => {
  const mat = new MeshStandardMaterial({ vertexColors: true, roughness: .92 })
  mat.onBeforeCompile = s => {
    s.vertexShader = 'varying vec3 vMade;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvMade = vec3(uv, color.a * 255.);')
    s.fragmentShader = 'varying vec3 vMade;\n' + s.fragmentShader
      .replace('#include <color_fragment>', `#include <color_fragment>
      diffuseColor.a = 1.; vec4 made = vec4(1., 0., 0., .92); vec2 madeX = dFdx(vMade.xy), madeY = dFdy(vMade.xy);
      if (vMade.z < 4.5) {
        int k = int(vMade.z + .5); vec3 tint; made = surfGrad(k == 1 ? SURF_ROCKFACE : k == 2 ? SURF_GRANITE : k == 3 ? SURF_WEATHERED : SURF_SIDEWALK, vMade.xy, madeX, madeY, tint);
        float length_ = k == 2 ? .9 : 3., joint = abs(fract(vMade.x / length_ + .5) - .5) * length_, px = max(length(vec2(madeX.x, madeY.x)), .001), stone = fract(sin(floor(vMade.x / length_) * 12.9898) * 43758.5453);
        diffuseColor.rgb *= tint * (k == 2 ? .88 + .24 * stone : 1.);                                             // every coping stone its own grey
        if (k != 1) diffuseColor.rgb *= 1. - .5 * (1. - smoothstep(.008, .008 + px, joint)) * min(1., .03 / px);        // joints: stones of 0.9 m, castings of 3 m
        if (k == 1 || k == 3) diffuseColor.rgb *= mix(vec3(.42, .45, .36), vec3(1.), smoothstep(.9, 2.3, vMade.y));     // weed and wet up to the tide line
      }`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\nif (abs(vMade.z - 5.) < .4) totalEmissiveRadiance += diffuseColor.rgb * 1.6;')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = made.w;')
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
      if (vMade.z < 4.5) {
        vec3 a = dFdx(-vViewPosition), b = dFdy(-vViewPosition); float turn = madeX.x * madeY.y - madeX.y * madeY.x;
        if (abs(turn) > 1e-10) normal = normalize(normal - ((a * madeY.y - b * madeX.y) * made.y + (b * madeX.x - a * madeY.x) * made.z) / turn);
      }`)
  }
  const s = streamTiles(ctx, 'shoreworks', () => mat)
  return { name: 'shoreworks', update: s.update, busy: s.busy }
}
export default make
