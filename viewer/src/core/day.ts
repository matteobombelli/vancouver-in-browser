import { DataTexture, HalfFloatType, LinearMipmapLinearFilter, Matrix4, ShaderChunk, Vector3, Vector4, WebGLCubeRenderTarget, type Material, type Texture } from 'three'
import { SURF, surfaceUniforms } from './surfaces'
/** Time of day and its light, shared by every layer. The HUD sets `hour` and `speed`; layers/sky.ts reads them and writes the uniforms;
 *  layers/lamps.ts fills the lamp maps. Everyone else only reads. Exposure stays 1: night is made by dimming the lights. */
// What a face looking down sees is light off the streets: grey, barely warm. The warm ground colour stays for walls (half ground), so shade on them is no colder.
const mixed = 'vec3 irradiance = mix( hemiLight.groundColor, hemiLight.skyColor, hemiDiffuseWeight );'
if (!ShaderChunk.lights_pars_begin.includes(mixed)) console.error('day.ts: hemisphere light chunk has changed')
ShaderChunk.lights_pars_begin = ShaderChunk.lights_pars_begin.replace(mixed,
  'vec3 street = mix( hemiLight.groundColor, dot( hemiLight.groundColor, vec3( .2126, .7152, .0722 ) ) * vec3( 1.02, .995, .97 ), smoothstep( 0., .7, -dotNL ) );\n\t\tvec3 irradiance = mix( street, hemiLight.skyColor, hemiDiffuseWeight );')
/** Swap a piece of three's shader text (up to `end`, if given), or say loudly that three has changed. */
const patch = (chunk: 'tonemapping_pars_fragment' | 'lights_fragment_begin' | 'shadowmap_pars_fragment' | 'shadowmap_pars_vertex' | 'shadowmap_vertex' | 'fog_fragment', from: RegExp, to: string, end?: string) => {
  const s = ShaderChunk[chunk], i = s.search(from), n = s.match(from)?.[0].length ?? 0, j = end ? s.indexOf(end, i) : i + n
  if (i < 0 || j < i) return console.error('day.ts: three has changed', chunk)
  ShaderChunk[chunk] = s.slice(0, i) + to + s.slice(j)
}
// The film curve (layers/sky.ts picks CustomToneMapping): f(x) = x^a / (b x^(a d) + c), which keeps middle grey, opens up shade that ACES crushed and rolls off to white at 6.
// Channels are mixed a little before it and unmixed after, so bright colours pale instead of turning neon. WHITE is the white balance.
patch('tonemapping_pars_fragment', /vec3 CustomToneMapping\( vec3 color \) \{ return color; \}/, /* glsl */`vec3 CustomToneMapping( vec3 color ) {
  const vec3 WHITE = vec3( 1., 1., 1. ); const float A = 1.4, D = .97, B = 1.0492, C = .3295, MIX = .06, VIVID = 1.1, DEEP = .8;
  color = max( color * toneMappingExposure * WHITE, 0. );
  color = mix( color, vec3( ( color.r + color.g + color.b ) / 3. ), MIX );
  color *= 1. + DEEP * exp( - 14. * ( color.r + color.g + color.b ) ); // only the deepest shade, as under trees: the eye gets used to it
  vec3 p = pow( color, vec3( A ) ); color = p / ( pow( p, vec3( D ) ) * B + C );
  float grey = ( color.r + color.g + color.b ) / 3.;
  return saturate( grey + ( color - grey ) * ( VIVID / ( 1. - MIX ) ) );
}`)
// Haze takes blue first and red last, so far hills turn blue before they turn into the horizon.
patch('fog_fragment', /gl_FragColor\.rgb = mix\( gl_FragColor\.rgb, fogColor, fogFactor \);/, `#ifdef FOG_EXP2
		gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, 1. - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth * vec3( .6, 1., 1.75 ) ) );
	#else
		gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );
	#endif`)
// Sun shadows from two maps: light 0 casts sharply near the camera, light 1 the same sun coarsely and far; only light 0 is shaded.
// Near by, the edge of a shadow is as soft as what casts it is high: things within TALL metres of the surface are looked up finely, everything beyond them broadly.
// The place in the far map follows from the place in the near one, so vertices only work out that.
patch('shadowmap_pars_vertex', /vDirectionalShadowCoord\[ NUM_DIR_LIGHT_SHADOWS \]/, 'vDirectionalShadowCoord[ 1 ]'); patch('shadowmap_pars_fragment', /vDirectionalShadowCoord\[ NUM_DIR_LIGHT_SHADOWS \]/, 'vDirectionalShadowCoord[ 1 ]')
patch('shadowmap_vertex', /i < NUM_DIR_LIGHT_SHADOWS;/, 'i < 1;')
patch('lights_fragment_begin', /#if \( NUM_DIR_LIGHTS > 0 \) && defined\( RE_Direct \)/, /* glsl */`#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )
  getDirectionalLightInfo( directionalLights[ 0 ], directLight );
  #if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 1
    float facing = dot( geometryNormal, directLight.direction ); if ( receiveShadow && facing > 0. ) directLight.color *= sunShadow( vDirectionalShadowCoord[ 0 ].xyz, facing );
  #endif
  RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif

`, '#if ( NUM_RECT_AREA_LIGHTS')
patch('shadowmap_pars_fragment', /#if NUM_SUN_LIGHT_SHADOWS > 0\s+float getSunShadow\(/, /* glsl */`#if NUM_DIR_LIGHT_SHADOWS > 1 && defined( SHADOWMAP_TYPE_PCF )
  uniform vec4 uDayPenumbra; // near map: fine radius, broad radius (share of the map), depth of TALL metres; far map: radius
  #ifdef USE_REVERSED_DEPTH_BUFFER
    #define NEARER +
  #else
    #define NEARER -
  #endif
  #define LOOK( map, at, z ) texture( directionalShadowMap[ map ], vec3( at, z ) )
  #define LOOK4( map, at, r, z ) ( LOOK( map, at + vec2( .906, .423 ) * ( r ), z ) + LOOK( map, at + vec2( - .423, .906 ) * ( r ), z ) + LOOK( map, at - vec2( .906, .423 ) * ( r ), z ) + LOOK( map, at + vec2( .423, - .906 ) * ( r ), z ) )
  uniform mat4 uDayFar; // from the near map to the far one
  // Eight points spread over a disc. The same ones for every pixel: turning them from pixel to pixel weaves patterns into soft edges.
  const vec2 DISC[ 8 ] = vec2[ 8 ]( vec2( 0.196, 0.083 ), vec2( -0.347, 0.123 ), vec2( 0.223, -0.420 ), vec2( 0.141, 0.544 ), vec2( -0.535, -0.347 ), vec2( 0.695, -0.117 ), vec2( -0.471, 0.604 ), vec2( -0.065, -0.820 ) );
  float sunShadow( vec3 a, float facing ) { // the place in the near map; cosine between surface and sun
    vec2 q = abs( a.xy - .5 ); float w = 1. - smoothstep( .44, .495, max( q.x, q.y ) ), s = 1.;
    if ( w < 1. ) {
      vec3 b = ( uDayFar * vec4( a, 1. ) ).xyz; vec2 e = abs( b.xy - .5 ); float in_ = 1. - smoothstep( .46, .5, max( e.x, e.y ) );
      float z = b.z - ( 0. NEARER directionalLightShadows[ 1 ].shadowBias * ( 1. + min( sqrt( 1. - min( facing * facing, 1. ) ) / facing, 6. ) ) ); // steeper: more play
      if ( in_ > 0. ) s = mix( 1., LOOK4( 1, b.xy, uDayPenumbra.w, z ) * .25, in_ );
    }
    if ( w > 0. ) { // broad: only what is thrown from far away, softly. Most points are wholly lit or wholly shaded, and done sooner
      float z = a.z - ( 0. NEARER directionalLightShadows[ 0 ].shadowBias ), up = z NEARER uDayPenumbra.z, wide = uDayPenumbra.y, near = 0., tall = 0.;
      float broad = LOOK4( 0, a.xy, wide * 1.2, up );
      if ( broad > 0. && broad < 4. ) { // on the soft edge: eight more, which must also find a way past what stands nearer
        float any = 0., ring = broad, mid = z NEARER uDayPenumbra.z * .04;
        for ( int i = 0; i < 8; i ++ ) { vec2 at = a.xy + DISC[ i ] * wide; broad += LOOK( 0, at, up ); any += LOOK( 0, at, mid ); }
        broad = clamp( broad * .125 - .5, 0., 1. ) * min( ring, 1. ) * min( any * .4, 1. ); // no light through the hairline between two houses
        broad = 1. - ( 1. - broad ) * min( 4. - ring, 1. ); // runs over smoothly into the points where four were enough
      } else broad *= .25;
      if ( broad > 0. ) near = LOOK4( 0, a.xy, uDayPenumbra.x, z );
      if ( broad > 0. && near < 4. ) tall = LOOK4( 0, a.xy, uDayPenumbra.x, up );
      s = mix( s, broad * ( 1. - max( tall - near, 0. ) * .25 ), w );
    }
    return s;
  }
#endif

	#if NUM_SUN_LIGHT_SHADOWS > 0

		float getSunShadow(`)
export const cityCube = new WebGLCubeRenderTarget(256, { type: HalfFloatType, generateMipmaps: true, minFilter: LinearMipmapLinearFilter })
const black = new DataTexture(new Uint8Array(4)); black.needsUpdate = true
export const day = {
  /** Local clock time, 0..24, on 22 September. */ hour: +(new URLSearchParams(location.search).get('hour') ?? 15.2),
  /** City hours per real second; 0 = the clock stands still. */ speed: 0,
  /** Add 1 whenever something that casts a shadow appeared or left; the sky layer then redraws the shadows. */ shadows: 0,
  u: {
    uDayTime: { value: 0 },                          // seconds, for animation
    uDayNight: { value: 0 },                         // 0 = day, 1 = lamps and windows fully on
    uDaySun: { value: new Vector3(0, 1, 0) },        // towards the sun, or the moon at night: always where the shadows come from
    uDayTop: { value: new Vector3(.08, .22, .5) },   // sky colour straight up, linear
    uDayLow: { value: new Vector3(.5, .63, .75) },   // sky colour at the horizon, linear
    uDayCity: { value: cityCube.texture as Texture },// what glass mirrors, linear, blurrier in higher mips
    uDaySky: { value: cityCube.texture as Texture },      // the sky alone, for far water: the towers next to the camera are not what it mirrors
    uDayCityOld: { value: cityCube.texture as Texture }, // the cube before this one, while they cross over
    uDayCityAt: { value: new Vector4(0, 0, 0, 1e6) },    // where uDayCity was drawn from, and how far away the things in it are taken to be
    uDayCityWas: { value: new Vector4(0, 0, 0, 1e6) },   // the same of the old one
    uDayCityMix: { value: 1 },                       // 0 = old, 1 = uDayCity alone
    uDayLamp: { value: black as Texture },           // round the camera, repeating, north up: r = lamp light, g = warmth, b = ground height / 200 m (1 = that or more: up there everything is lit, however high it stands)
    uDayLampBox: { value: new Vector4(0, 0, -1e6, 0) }, // world x, z of the middle of what it holds, half its width in metres, 1 / metres per repeat
    uDayLampFar: { value: black as Texture },        // the same for the whole city, coarse
    uDayLampFarBox: { value: new Vector4() },        // world x of its west edge, world z of its north edge, 1 / width, 1 / depth
    uDayFar: { value: new Matrix4() },               // from the near shadow map to the far one
    uDayPenumbra: { value: new Vector4() },          // softness of the sun's shadows, see sunShadow() above
    uDayOpen: { value: black as Texture },           // round the camera, north up: rgb = share of the sky seen 0, 8 and 30 m above the ground, a = ground height (layers-lib/sky/open.ts)
    uDayOpenBox: { value: new Vector4() },           // world x, z of its middle, 1 / width, 1 once it is there
    uDayFill: { value: new Vector3() },              // light thrown back by whatever hides the sky, as a share of the sky's own; and
    uDayBounce: { value: new Vector3() },            // what a wall facing the sun adds to the wall across the street
  },
  tick(dt: number) { day.u.uDayTime.value = (day.u.uDayTime.value + dt) % 3600; day.hour = (day.hour + day.speed * dt + 24) % 24 },
}
/** GLSL for a shader of your own; also assign `day.u` to its uniforms. Standard materials get all this from share(). */
export const DAY = /* glsl */`
uniform float uDayTime, uDayNight; uniform vec3 uDaySun, uDayTop, uDayLow; uniform vec4 uDayLampBox, uDayLampFarBox; uniform samplerCube uDayCity, uDayCityOld, uDaySky; uniform float uDayCityMix; uniform vec4 uDayCityAt, uDayCityWas; uniform sampler2D uDayLamp, uDayLampFar;
/** Street-lamp light arriving at a world position (multiply by the surface colour). Black by day. */
vec3 lampLight(vec3 p) {
  if (uDayNight < .01) return vec3(0.);
  vec2 d = abs(p.xz - uDayLampBox.xy); float coarse = clamp((max(d.x, d.y) - uDayLampBox.z) * .01 + 1., 0., 1.); // over the near map's last 100 m
  vec3 t = vec3(0.);
  if (coarse < 1.) t = textureLod(uDayLamp, p.xz * uDayLampBox.w, 0.).rgb;
  if (coarse > 0.) t = mix(t, texture(uDayLampFar, (p.xz - uDayLampFarBox.xy) * uDayLampFarBox.zw).rgb, coarse); // its rim is black
  return mix(vec3(1., .93, .82), vec3(1., .6, .26), t.g) * t.r * uDayNight * (1. - smoothstep(4., 14., p.y - t.b * 200.) * step(t.b, .99));
}
uniform sampler2D uDayOpen; uniform vec4 uDayOpenBox; uniform vec3 uDayFill, uDayBounce;
/** Share of the sky that a point sees, of what its normal n could see: little in lanes and courts, less under decks. */
float skyOpen(vec3 p, vec3 n) {
  vec2 at = (p.xz + n.xz * 2.5 - uDayOpenBox.xy) * uDayOpenBox.z, e = abs(at);
  float w = uDayOpenBox.w * (1. - smoothstep(.42, .5, max(e.x, e.y)));
  if (w <= 0.) return 1.;
  vec4 s = textureLod(uDayOpen, vec2(at.x, -at.y) + .5, 0.);
  float y = p.y - s.a, v = y < 8. ? mix(s.r, s.g, clamp(y / 8., 0., 1.)) : mix(mix(s.g, s.b, min((y - 8.) / 22., 1.)), 1., smoothstep(30., 110., y));
  return mix(1., min(v * mix(1., 1.8, clamp(1. - abs(n.y), 0., 1.)), 1.), w); // half of what a wall's foot cannot see is its own wall
}
/** What to multiply light from the sky by. */
vec3 skyShade(vec3 p, vec3 n) {
  float v = skyOpen(p, n); // a wall in the shade looks at one in the sun, if the street is wide enough to let it in
  return v + (1. - v) * (uDayFill + uDayBounce * max(-dot(n.xz, uDaySun.xz), 0.) * min(v * 2.5, 1.));
}
/** The sky alone in a world direction. */
vec3 skyMirror(vec3 dir) { return texture(uDaySky, dir).rgb; }
/** What a mirror sees in a world direction; blur 0 = sharp. In a shared material the picture is moved to suit the place of the mirror. */
vec3 mirrorFrom(vec3 dir, vec4 at) {
#ifdef DAY_AT
  vec3 d = DAY_AT - at.xyz; return dir * at.w + d * min(1., 1.5 * at.w / max(length(d), .01));
#else
  return dir;
#endif
}
vec3 mirror(vec3 dir, float blur) {
  vec3 c = textureLod(uDayCity, mirrorFrom(dir, uDayCityAt), blur * 7.).rgb;
  return uDayCityMix < 1. ? mix(textureLod(uDayCityOld, mirrorFrom(dir, uDayCityWas), blur * 7.).rgb, c, uDayCityMix) : c;
}
`
/** Give a standard material the world position `vDay`, lampLight(), mirror(), surf() and light from the street lamps. Call it last, after setting onBeforeCompile. */
export function share<T extends Material>(m: T): T {
  if (m.userData.shared || !(m as any).isMeshStandardMaterial) return m
  const before = m.onBeforeCompile, key = m.customProgramCacheKey() // three's default key is the source of onBeforeCompile, which would now be the same for all
  m.userData.shared = true; m.customProgramCacheKey = () => 'share ' + key
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r); Object.assign(s.uniforms, day.u, surfaceUniforms)
    s.vertexShader = 'varying vec3 vDay;\n' + s.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
{ vec4 p = vec4(transformed, 1.);
#ifdef USE_INSTANCING
  p = instanceMatrix * p;
#endif
  vDay = (modelMatrix * p).xyz; }`)
    s.fragmentShader = 'varying vec3 vDay;\n#define DAY_AT vDay\n' + DAY + SURF + s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n// pale paving under a lamp glared next to the road: take a quarter off pale things\ntotalEmissiveRadiance += diffuseColor.rgb * lampLight(vDay) * (1. - .25 * smoothstep(.15, .35, dot(diffuseColor.rgb, vec3(.3, .6, .1))));')
      .replace('#include <aomap_fragment>', `#include <aomap_fragment>
#ifndef DAY_INDOORS
{ vec3 k = skyShade(vDay, transformNormalByInverseViewMatrix(normal, viewMatrix)); reflectedLight.indirectDiffuse *= k; reflectedLight.indirectSpecular *= .25 + .75 * k; }
#endif`)
  }
  return m
}
