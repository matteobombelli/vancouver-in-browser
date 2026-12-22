import { Mesh, MeshBasicMaterial, MeshStandardMaterial, PlaneGeometry } from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import type { LayerFactory } from '../core/types'
import { share } from '../core/day'
const SIZE = 50000
const make: LayerFactory = async ctx => {
  const index: { level: number; tiles: string[] } = await (await fetch('/tiles/water/index.json')).json()
  const u = { uTime: { value: 0 }, uSun: { value: ctx.sun } }
  // Unlit: the sea is mostly reflection, and real water barely shows the shadows of buildings.
  const mat = new MeshBasicMaterial()
  mat.onBeforeCompile = s => {
    Object.assign(s.uniforms, u)
    s.vertexShader = 'varying vec2 vSea;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvSea = (modelMatrix * vec4(position, 1.)).xz;')
    s.fragmentShader = `varying vec2 vSea; uniform float uTime; uniform vec3 uSun;
float hash(ivec2 p) { uvec2 q = uvec2(p) * uvec2(1597334673u, 3812015801u); return float((q.x ^ q.y) * 1597334673u) * (1. / 4294967295.); }
// slope (d/dx, d/dz) of smooth value noise
vec2 slope(vec2 p) { ivec2 i = ivec2(floor(p)); vec2 f = fract(p), t = f * f * (3. - 2. * f), dt = 6. * f * (1. - f);
  float a = hash(i), b = hash(i + ivec2(1, 0)), c = hash(i + ivec2(0, 1)), d = hash(i + ivec2(1, 1));
  return dt * (vec2(b - a, c - a) + (a - b - c + d) * t.yx); }
// one twinkling point per cell, in a fraction of the cells
float glint(vec2 q, float chance) { ivec2 i = ivec2(floor(q)); float t = uTime * 1.3 + hash(i), n = floor(t);
  ivec2 j = i + ivec2(int(n) * 37, int(n) * 91);
  vec2 o = vec2(hash(j + 11), hash(j + 23)) * .4 + .3;
  float b = hash(j + 41); return step(hash(j), chance) * (1. - smoothstep(.1, .5, length(fract(q) - o))) * sin(3.14159 * (t - n)) * (.25 + .75 * b * b); }
` + s.fragmentShader.replace('#include <opaque_fragment>', `
      vec2 dx = dFdx(vSea), dz = dFdy(vSea);
      float px = max(length(abs(dx) + abs(dz)), 1e-3), lost = 0.; vec2 g = vec2(0.);
      mat2 R = mat2(.8, .6, -.6, .8), M = mat2(1.);
      // wind patches: slicks (0) and ruffled water (1), on two scales
      float ruffle = clamp(.5 + 1.3 * slope(R * vSea / 190. + uTime * .004).x + 1.1 * slope(vSea / 670.).y, 0., 1.);
      float len = 23., amp = .045;
      for (int k = 0; k < 5; k++) {
        float keep = 1. - smoothstep(.12, .45, px / len);
        if (keep > 0.) g += keep * amp * (.55 + .45 * ruffle) * (transpose(M) * slope(M * vSea / len + vec2(.35, .2) * uTime * (1. + float(k) * .35) + float(k) * 17.3));
        lost += (1. - keep) * amp * amp;
        M = R * M; len *= .47; amp *= .93;
      }
      vec3 wn = normalize(vec3(-g.x, 1., -g.y));
      vec3 V = normalize(cameraPosition - vec3(vSea.x, ${index.level.toFixed(3)}, vSea.y)), r = reflect(-V, wn);
      // waves hidden behind one another keep the far sea from turning into a mirror
      float F = .03 + .97 * pow(1. - clamp(dot(wn, V), .13, 1.), 5.);
      vec3 sky = mix(vec3(.42, .54, .66), vec3(.11, .21, .36), pow(clamp(abs(r.y), 0., 1.), .6));
      vec3 body = vec3(.011, .034, .037) * (1. + .25 * ruffle);
      vec3 col = mix(body, sky, F) * (1.07 - .14 * ruffle);
      // sun: the slope a facet needs to mirror it into the eye, less the slope of the waves we can see
      vec3 h = normalize(V + uSun); vec2 need = -h.xz / h.y - g, a = normalize(uSun.xz);
      vec2 e = vec2(dot(need, a) / sqrt(.022 + lost), dot(need, vec2(-a.y, a.x)) / sqrt(.0035 + .5 * lost));
      float D = exp(-.5 * dot(e, e)) * (.45 + .55 * ruffle);
      if (D > .002) {
        // glints sized to about two pixels, cross-faded between powers of two so they never swim or repeat
        float area = sqrt(length(dx) * length(dz)), l = log2(max(area * 2., .35)), s0 = exp2(floor(l));
        float spark = mix(glint(vSea / s0, .75 * D), glint(R * vSea / (2. * s0), .75 * D), fract(l));
        col += vec3(1., .82, .54) * (2.8 * spark + .22 * D * D);
      }
      outgoingLight = col;
      #include <opaque_fragment>`)
  }
  const sea = new Mesh(new PlaneGeometry(SIZE, SIZE, 20, 20).rotateX(-Math.PI / 2), mat)
  sea.position.set(0, index.level, 0); ctx.scene.add(sea)
  const deck = share(new MeshStandardMaterial({ color: 0x77736a, roughness: .95 })), loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  let pending = index.tiles.length
  for (const t of index.tiles) loader.load(`/tiles/water/${t}.glb`, g => {
    g.scene.traverse((o: any) => { if (o.isMesh) { o.material = deck; o.receiveShadow = true } }); ctx.scene.add(g.scene); pending--
  }, undefined, e => { console.error('pier failed', t, e); pending-- })
  return { name: 'water', busy: () => pending > 0, update(dt) { u.uTime.value = (u.uTime.value + dt) % 3600 } }
}
export default make
