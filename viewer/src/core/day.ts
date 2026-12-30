import { DataArrayTexture, DataTexture, HalfFloatType, LinearFilter, LinearMipmapLinearFilter, Matrix4, RepeatWrapping, RGFormat, ShaderChunk, ShaderLib, UniformsLib, Vector3, Vector4, WebGLCubeRenderTarget, type Material, type Texture } from 'three'
import { SURF, surfaceUniforms } from './surfaces'
import { weather } from './weather'
/** Time of day and its light, shared by every layer. The HUD sets `hour` and `speed`; layers/sky.ts reads them and writes the uniforms;
 *  layers/lamps.ts fills the lamp maps. Everyone else only reads. Exposure stays 1: night is made by dimming the lights. */
/** Swap a piece of three's shader text (up to `end`, if given; $ = all the rest), or say loudly that three has changed. */
const patch = (chunk: 'tonemapping_pars_fragment' | 'lights_fragment_begin' | 'lights_physical_fragment' | 'lights_physical_pars_fragment' | 'lights_fragment_maps' | 'shadowmap_pars_fragment' | 'shadowmap_pars_vertex' | 'shadowmap_vertex' | 'fog_fragment' | 'fog_pars_fragment' | 'fog_pars_vertex' | 'fog_vertex', from: RegExp, to: string, end?: string) => {
  const s = ShaderChunk[chunk], i = s.search(from), n = s.match(from)?.[0].length ?? 0, j = end === '$' ? s.length : end ? s.indexOf(end, i) : i + n
  if (i < 0 || j < i) return console.error('day.ts: three has changed', chunk)
  ShaderChunk[chunk] = s.slice(0, i) + to + s.slice(j)
}
// The film curve (layers/sky.ts picks CustomToneMapping): f(x) = x^a / (b x^(a d) + c), which keeps middle grey, opens up shade that ACES crushed and rolls off to white at 6.
// Channels are mixed a little before it and unmixed after, so bright colours pale instead of turning neon. The exposure is always 1 and not asked for.
patch('tonemapping_pars_fragment', /vec3 CustomToneMapping\( vec3 color \) \{ return color; \}/, /* glsl */`vec3 CustomToneMapping( vec3 color ) {
  const float A = 1.4, D = .97, B = 1.0492, C = .3295, MIX = .06, VIVID = 1.1, DEEP = .8;
  color = max( color, 0. );
  color = mix( color, vec3( ( color.r + color.g + color.b ) / 3. ), MIX );
  color *= 1. + DEEP * exp( - 14. * ( color.r + color.g + color.b ) ); // only the deepest shade, as under trees: the eye gets used to it
  vec3 p = pow( color, vec3( A ) ); color = p / ( pow( p, vec3( D ) ) * B + C );
  float grey = ( color.r + color.g + color.b ) / 3.;
  return saturate( grey + ( color - grey ) * ( VIVID / ( 1. - MIX ) ) );
}`)
/** What hangs in the air besides the usual haze; layers/sky.ts fills it, every material with fog has it. Plain objects: three.js would give each material a copy of a vector, but hands these on as they are.
 *  low: x = haze and rain, y = sea fog (both: share of light lost a metre), z = the fog's top (m), under which it is thickest, w = 0 the haze of fair weather alone .. 1 weather alone.   up: x = base of the clouds (m), y = light lost a metre inside them, z = their top, w = how ragged (m)
 *  And the haze of fair weather, which lies low and shines like the sky behind it. fair: x = share of light lost a metre at the sea, y = 1 / metres up in which it thins to a third, z = how much brighter it is towards the sun.
 *  sun: x, z = the level way to the true sun, length 1, y = sine and w = cosine of its height.   glow: what the horizon gets under the sun, top: how the zenith differs from the horizon (both display colours, on top of the fog's own) */
export const air = {
  low: { x: 0, y: 0, z: 60, w: 0 }, up: { x: 2000, y: 0, z: 2300, w: 0 },
  fair: { x: 0, y: .005, z: 0, w: 0 }, sun: { x: 1, y: 0, z: 0, w: 1 }, glow: { x: 0, y: 0, z: 0 }, top: { x: 0, y: 0, z: 0 },
}
/** Unevenness of fog and clouds: red = the fog's top, repeats every 5280 m, green = the clouds' base, every 7200 m; airLumps() fills it before the first bad weather. A picture, because
 *  worked out in the shader (seven times four random numbers a pixel) it took 45 % of the time an ordinary material needs to build. Not a "texture" to three.js, or each material would get a copy. */
const LUMPS = 512, lumps = Object.assign(new DataTexture(new Uint8Array(2 * LUMPS * LUMPS).fill(128), LUMPS, LUMPS, RGFormat), { wrapS: RepeatWrapping, wrapT: RepeatWrapping, minFilter: LinearFilter, magFilter: LinearFilter, isTexture: false }); lumps.needsUpdate = true
let lumpy = false
export function airLumps() {
  if (lumpy) return
  lumpy = true; const sum = new Float32Array(2 * LUMPS * LUMPS)
  for (const [c, cells, share] of [[0, 16, 1], [0, 59, .6], [0, 170, .3], [1, 8, 1.6], [1, 23, 1], [1, 60, .5], [1, 160, .3]]) { // how many lumps to a side, how strong: 330, 90 and 31 m in fog, 900, 310, 120 and 45 m in clouds
    const r = new Float32Array(cells * cells), at = new Uint16Array(LUMPS), to = new Uint16Array(LUMPS), f = new Float32Array(LUMPS), k = share / (c ? 3.4 : 1.9)
    for (let i = 0; i < r.length; i++) { const h = Math.sin(i * 12.9898 + cells * 78.233) * 43758.5453; r[i] = (h - Math.floor(h)) * k }
    for (let i = 0; i < LUMPS; i++) { const x = (i + .5) / LUMPS * cells, q = x - Math.floor(x); at[i] = Math.floor(x); to[i] = (at[i] + 1) % cells; f[i] = q * q * (3 - 2 * q) }
    for (let y = 0, o = c; y < LUMPS; y++) { const a = at[y] * cells, b = to[y] * cells, g = f[y]; for (let x = 0; x < LUMPS; x++, o += 2) { const i = at[x], j = to[x], u = r[a + i] + (r[a + j] - r[a + i]) * f[x]; sum[o] += u + (r[b + i] + (r[b + j] - r[b + i]) * f[x] - u) * g } }
  }
  const d = lumps.image.data as Uint8Array; for (let i = 0; i < d.length; i++) d[i] = sum[i] * 255 + .5; lumps.needsUpdate = true
}
/** What a shader with AIR in it needs. */
export const airUniforms = { uAir: { value: air.low }, uAirUp: { value: air.up }, uAirPic: { value: lumps as Texture }, uAirFair: { value: air.fair }, uAirSun: { value: air.sun }, uAirGlow: { value: air.glow }, uAirTop: { value: air.top } }
for (const uniforms of [UniformsLib.fog, ...Object.values(ShaderLib).map(l => l.uniforms)] as Record<string, unknown>[]) if (uniforms.fogColor) Object.assign(uniforms, airUniforms)
/** GLSL: how much stands between the eye and a point `far` metres away (its offset in the world), as the exponent of what is lost. */
export const AIR = /* glsl */`
uniform vec4 uAir, uAirUp; uniform highp sampler2D uAirPic; float airTint = 1.;
vec4 airRise(vec4 y) { return .5 * (y + sqrt(y * y + vec4(28., 28., 690., 225.))); } // metres of a path straight up to y metres over four edges that lie above them; the edges are soft
float airLoss(vec3 far) {
  float a = cameraPosition.y, up = abs(far.y) < 1. ? 1. : far.y, len = length(far); vec2 at = cameraPosition.xz + far.xz;
  float lump = 1.9 * textureLod(uAirPic, (cameraPosition.xz + far.xz * (a > uAir.z ? clamp((uAir.z - a) / min(up, -1.), 0., 1.) : 1.)) / 5280., 0.).r - .95, rag = 3.4 * textureLod(uAirPic, at / 7200., 0.).g - 1.7;
  vec4 over = a - vec4(uAir.z + 26. * lump + vec2(0., -30.), uAirUp.x + uAirUp.w * rag, uAirUp.z), rise = (airRise(over + up) - airRise(over)) / up; // share of the way above: the fog's top, its thick part's, the clouds' base, their top
  float fog = (1. - exp(-len * len / 1600.)) * (uAir.y * (1. - rise.x) + min(uAir.y * 5., .06) * (rise.y - rise.x)); // things within thirty metres keep their contrast in fog
  airTint = over.x + min(up, 0.) < 40. ? 1. + .16 * lump * clamp(over.x / 60., 0., 1.) * sign(uAir.y) : 1.; // the lumps seen from above
  return (uAir.x + fog + uAirUp.y * (rise.z - rise.w)) * len;
}`
/** GLSL: the horizon's glow under the sun, for a level direction that has the cosine c with the level way to the sun. The sky (layers-lib/sky/dome.ts) and the haze before it have the same. */
export const GLOW = /* glsl */`
float airGlow(float c) { float t = .5 + .5 * c; t *= t; return .25 * t + .75 * t * t * t; }`
// Whoever reads vFogDepth gets the distance at which the haze of the far distance alone (it grows with the square of the way, whatever the height) would take as much.
patch('fog_pars_vertex', /varying float vFogDepth;/, 'varying float vFogDepth; varying vec3 vFogRay;'); patch('fog_vertex', /vFogDepth = - mvPosition\.z;/, 'vFogDepth = - mvPosition.z; vFogRay = mvPosition.xyz;')
patch('fog_pars_fragment', /uniform float fogDensity;/, `uniform float fogDensity; varying vec3 vFogRay; uniform vec4 uAirFair, uAirSun; uniform vec3 uAirGlow, uAirTop;
${AIR}${GLOW}
		float airLost() {
			vec3 ray = ( vec4( vFogRay, 0. ) * viewMatrix ).xyz; float fair = fogDensity * vFogDepth, up = ray.y * uAirFair.y;
			fair = fair * fair + uAirFair.x * length( ray ) * exp( - cameraPosition.y * uAirFair.y ) * ( abs( up ) < .02 ? 1. - .5 * up : ( 1. - exp( - up ) ) / up );
			if ( uAir.w > 0. ) fair = fair * ( 1. - uAir.w ) + airLoss( ray ); return fair; }
		vec3 airColour() { // as the sky is there where one looks
			vec3 d = normalize( ( vec4( vFogRay, 0. ) * viewMatrix ).xyz ); float c = dot( d.xz, uAirSun.xz ), s = max( c * uAirSun.w + d.y * uAirSun.y, 0. ), up = clamp( d.y, 0., .4 ); s *= s;
			return fogColor + uAirGlow * airGlow( c * inversesqrt( dot( d.xz, d.xz ) + 1e-6 ) ) * exp( - 7. * up ) + uAirTop * up * ( 1.2 + 3. * up ) + uAirFair.z * s * s * s * vec3( 1., .88, .66 ); }
		float airDepth() { return sqrt( airLost() ) / fogDensity; }
		#define vFogDepth airDepth()`)
// Haze takes blue first and red last, so far hills turn blue before they turn into the horizon; fog and rain take all alike.
patch('fog_fragment', /float fogFactor = 1\.0 - exp\( - fogDensity \* fogDensity \* vFogDepth \* vFogDepth \);/, '')
patch('fog_fragment', /gl_FragColor\.rgb = mix\( gl_FragColor\.rgb, fogColor, fogFactor \);/, `#ifdef FOG_EXP2
		vec3 airLeft = exp( - airLost() * mix( vec3( .6, 1., 1.75 ), vec3( 1. ), uAir.w ) ); gl_FragColor.rgb = mix( airColour() * airTint, gl_FragColor.rgb, airLeft );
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
    float facing = dot( geometryNormal, directLight.direction ); if ( receiveShadow && facing > 0. && directLight.color.g > 0. ) directLight.color *= sunShadow( vDirectionalShadowCoord[ 0 ].xyz, facing );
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
  // Written out, not looped: Direct3D unrolls loops anyway, and takes longer over it.
  #define BOTH( X, Y ) at = a.xy + vec2( X, Y ) * uDayPenumbra.y; sum += vec2( LOOK( 0, at, up ), LOOK( 0, at, mid ) );
  float sunShadow( vec3 a, float facing ) { // the place in the near map; cosine between surface and sun
    vec2 q = abs( a.xy - .5 ); float w = clamp( ( .49 - max( q.x, q.y ) ) * 22., 0., 1. ), s = 1.;
    if ( w < 1. ) {
      vec3 b = ( uDayFar * vec4( a, 1. ) ).xyz; q = abs( b.xy - .5 );
      b.z -= 0. NEARER directionalLightShadows[ 1 ].shadowBias * min( ( 1.5 - .5 * facing ) / facing, 7. ); // steeper: more play
      s = mix( 1., LOOK4( 1, b.xy, uDayPenumbra.w, b.z ) * .25, clamp( ( .5 - max( q.x, q.y ) ) * 25., 0., 1. ) );
    }
    if ( w > 0. ) { // broad: only what is thrown from far away, softly. Most points are wholly lit or wholly shaded, and done sooner
      float z = a.z - ( 0. NEARER directionalLightShadows[ 0 ].shadowBias ), up = z NEARER uDayPenumbra.z;
      float ring = LOOK4( 0, a.xy, uDayPenumbra.y * 1.2, up ), broad = ring * .25;
      if ( ring > 0. ) {
        if ( ring < 4. ) { // on the soft edge: eight more spread over a disc, which must also find a way past what stands nearer. The same ones for every pixel: turning them from pixel to pixel weaves patterns into soft edges
          float mid = z NEARER uDayPenumbra.z * .04; vec2 sum = vec2( 0. ), at;
          BOTH( 0.196, 0.083 ) BOTH( -0.347, 0.123 ) BOTH( 0.223, -0.420 ) BOTH( 0.141, 0.544 ) BOTH( -0.535, -0.347 ) BOTH( 0.695, -0.117 ) BOTH( -0.471, 0.604 ) BOTH( -0.065, -0.820 )
          broad = clamp( ( ring + sum.x ) * .125 - .5, 0., 1. ) * min( ring, 1. ) * min( sum.y * .4, 1. ); // no light through the hairline between two houses
          broad = 1. - ( 1. - broad ) * min( 4. - ring, 1. ); // runs over smoothly into the points where four were enough
        }
        float near = LOOK4( 0, a.xy, uDayPenumbra.x, z ), tall = LOOK4( 0, a.xy, uDayPenumbra.x, up ); broad *= 1. - max( tall - near, 0. ) * .25;
      }
      s = mix( s, broad, w );
    }
    return s;
  }
#endif

	#if NUM_SUN_LIGHT_SHADOWS > 0

		float getSunShadow(`)
// The light of the sky as one block instead of eight functions, worked out in the world's axes: hemisphere light and the sky's picture (roughest mip for matt light), both for the normal and for the mirrored view.
// What a face looking down sees is light off the streets: grey, barely warm. The warm ground colour stays for walls (half ground), so shade on them is no colder.
patch('lights_fragment_begin', /#if defined\( RE_IndirectDiffuse \)/, /* glsl */`#ifdef STANDARD
  vec3 irradiance = vec3( 0. ), radiance = irradiance; const vec3 clearcoatRadiance = vec3( 0. ); {
    vec3 n = ( vec4( geometryNormal, 0. ) * viewMatrix ).xyz; float a = material.roughness * material.roughness;
    vec3 r = normalize( ( vec4( mix( reflect( - geometryViewDir, geometryNormal ), geometryNormal, a * a ), 0. ) * viewMatrix ).xyz );
    #if NUM_HEMI_LIGHTS > 0
      HemisphereLight h = hemisphereLights[ 0 ]; float b = 2. * a / ( 1. + a ); b *= b;
      irradiance = mix( mix( h.groundColor, luminance( h.groundColor ) * vec3( 1.02, .995, .97 ), saturate( - 1.43 * n.y ) ), h.skyColor, .5 + .5 * n.y );
      radiance = RECIPROCAL_PI * mix( h.groundColor, h.skyColor, .5 + .5 * r.y * inversesqrt( r.y * r.y * ( 1. - b ) + b ) ); // rough: a soft horizon
    #endif
    #if defined( USE_ENVMAP ) && defined( ENVMAP_TYPE_PMREM )
      irradiance += PI * envMapIntensity * textureLod( envMap, n, ENVMAP_MAX_LOD ).rgb; radiance += envMapIntensity * textureLod( envMap, r, roughnessToMip( material.roughness ) ).rgb;
    #endif
  }
#endif
`, '$')
patch('lights_fragment_maps', /[^]*/, '')
// three's own reflection, with what its two halves share worked out once, the shade of facet on facet after Hammon (no roots), and light that is scattered twice in the facets told by one factor (the same for metals, half a per cent off for the rest).
patch('lights_physical_pars_fragment', /void RE_Direct_Physical\(/, /* glsl */`void RE_Direct_Physical( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
  float a = material.roughness * material.roughness, a2 = a * a, nl = saturate( dot( geometryNormal, directLight.direction ) ), nv = saturate( dot( geometryNormal, geometryViewDir ) );
  vec3 h = normalize( directLight.direction + geometryViewDir ), light = nl * directLight.color; float vh = saturate( dot( geometryViewDir, h ) ), fres = exp2( ( - 5.55473 * vh - 6.98316 ) * vh );
  float d = pow2( saturate( dot( geometryNormal, h ) ) ) * ( a2 - 1. ) + 1., s = .5 * RECIPROCAL_PI * a2 / ( d * d * max( mix( 2. * nl * nv, nl + nv, a ), EPSILON ) );
  reflectedLight.directSpecular += light * s * material.multiScatteringCompensation * mix( material.specularColorBlended, vec3( material.specularF90 ), fres );
  reflectedLight.directDiffuse += light * RECIPROCAL_PI * material.diffuseContribution * ( 1. - mix( material.specularColor, vec3( material.specularF90 ), fres ) );
}
void RE_IndirectDiffuse_Physical( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
  reflectedLight.indirectDiffuse += irradiance * RECIPROCAL_PI * material.diffuseContribution * ( 1. - material.specularColor * material.dfg.x - material.specularF90 * material.dfg.y );
}
void RE_IndirectSpecular_Physical( const in vec3 radiance, const in vec3 clearcoatRadiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight) {
  reflectedLight.indirectSpecular += radiance * material.multiScatteringCompensation * ( mix( material.specularColor, material.diffuseColor, material.metalness ) * material.dfg.x + material.specularF90 * material.dfg.y );
}

`, '#define RE_Direct				RE_Direct_Physical')
patch('lights_physical_fragment', /vec3 dxy = [^;]*;\s*float geometryRoughness = [^;]*;/, `#ifdef FLAT_SHADED
	float geometryRoughness = 0.;
#else
	vec3 dxy = max( abs( dFdx( nonPerturbedNormal ) ), abs( dFdy( nonPerturbedNormal ) ) ); float geometryRoughness = max( max( dxy.x, dxy.y ), dxy.z );
#endif`)
export const cityCube = new WebGLCubeRenderTarget(256, { type: HalfFloatType, generateMipmaps: true, minFilter: LinearMipmapLinearFilter })
const black = new DataTexture(new Uint8Array(4)), nothing = new DataArrayTexture(new Uint8Array(8), 1, 1, 2); black.needsUpdate = nothing.needsUpdate = true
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
    uDayVeil: { value: 0 },                          // how much of that picture fog hides from a window
    uDayLamp: { value: black as Texture },           // round the camera, repeating, north up: r = lamp light, g = warmth, b = ground height / 200 m (1 = that or more: up there everything is lit, however high it stands)
    uDayLampBox: { value: new Vector4(0, 0, -1e6, 0) }, // world x, z of the middle of what it holds, half its width in metres, 1 / metres per repeat
    uDayLampFar: { value: black as Texture },        // the same for the whole city, coarse
    uDayLampFarBox: { value: new Vector4() },        // world x of its west edge, world z of its north edge, 1 / width, 1 / depth
    uDayFar: { value: new Matrix4() },               // from the near shadow map to the far one
    uDayPenumbra: { value: new Vector4() },          // softness of the sun's shadows, see sunShadow() above
    uDayOpen: { value: nothing as Texture },         // two pictures of the ground round the camera, north up (layers-lib/sky/open.ts). 0: rgb = share of the sky seen 0, 8 and 30 m above the ground, a = ground height
    uDayOpenBox: { value: new Vector4() },           // world x, z of its middle, 1 / width, 1 once it is there
    uDayRoof: { value: new Vector4(0, 0, 0, 0) },    // the same of picture 1, which is only drawn in bad weather, in metres above w: r = what rain falls on (ground, roof, awning), g = tree tops, b = how water gathers on the ground there. 1 / width 0 = not there
    uDayFill: { value: new Vector3() },              // light thrown back by whatever hides the sky, as a share of the sky's own; and
    uDayBounce: { value: new Vector3() },            // what a wall facing the sun adds to the wall across the street
  },
  tick(dt: number) { day.u.uDayTime.value = (day.u.uDayTime.value + dt) % 3600; day.hour = (day.hour + day.speed * dt + 24) % 24 },
}
/** GLSL for a shader of your own; also assign `day.u` to its uniforms. Standard materials get all this from share(). */
export const DAY = /* glsl */`
#define RAMP(a, b, x) clamp((x) * (1. / ((b) - (a))) - (a) / ((b) - (a)), 0., 1.) // smoothstep with its corners left on: one instruction instead of four, in what every material builds
uniform float uDayTime, uDayNight; uniform vec3 uDaySun, uDayTop, uDayLow; uniform vec4 uDayLampBox, uDayLampFarBox; uniform samplerCube uDayCity, uDayCityOld, uDaySky; uniform float uDayCityMix, uDayVeil; uniform vec4 uDayCityAt, uDayCityWas; uniform sampler2D uDayLamp, uDayLampFar;
/** Street-lamp light arriving at a world position (multiply by the surface colour). Black by day. */
vec3 lampLight(vec3 p) {
  if (uDayNight < .01) return vec3(0.);
  vec2 d = abs(p.xz - uDayLampBox.xy); float coarse = clamp((max(d.x, d.y) - uDayLampBox.z) * .01 + 1., 0., 1.); // over the near map's last 100 m
  vec3 t = mix(textureLod(uDayLamp, p.xz * uDayLampBox.w, 0.).rgb, textureLod(uDayLampFar, (p.xz - uDayLampFarBox.xy) * uDayLampFarBox.zw, 0.).rgb, coarse); // the far one's rim is black
  return mix(vec3(1., .93, .82), vec3(1., .6, .26), t.g) * (t.r * uDayNight * (t.b > .99 ? 1. : 1. - RAMP(5.2, 12.8, p.y - t.b * 200.)));
}
uniform sampler2DArray uDayOpen; uniform vec4 uDayOpenBox, uDayRoof; uniform vec3 uDayFill, uDayBounce;
/** Share of the sky that a point sees, of what its normal n could see: little in lanes and courts, less under decks. */
float skyOpen(vec3 p, vec3 n) {
  vec2 at = (p.xz + n.xz * 2.5 - uDayOpenBox.xy) * uDayOpenBox.z, e = abs(at);
  float w = uDayOpenBox.w * (1. - RAMP(.42, .5, max(e.x, e.y)));
  vec4 s = textureLod(uDayOpen, vec3(vec2(at.x, -at.y) + .5, 0.), 0.);
  float y = p.y - s.a, v = mix(mix(s.r, s.g, RAMP(1., 7., y)), mix(s.b, 1., RAMP(39., 101., y)), RAMP(10.5, 27.5, y));
  return mix(1., min(v * (1.8 - .8 * min(abs(n.y), 1.)), 1.), w); // half of what a wall's foot cannot see is its own wall
}
/** Near the camera in bad weather, at a world position: x = metres to the roof overhead (0 or less: under the open sky), y = metres to the tree top overhead, z = how water gathers there, w = 1 if anything is known. */
vec4 overhead(vec3 p) {
  vec2 at = (p.xz - uDayRoof.xy) * uDayRoof.z, e = abs(at); if (uDayRoof.z == 0. || max(e.x, e.y) > .495) return vec4(0.);
  vec3 t = textureLod(uDayOpen, vec3(at.x + .5, .5 - at.y, 1.), 0.).rgb; return vec4(t.xy + uDayRoof.w - p.y, t.z, 1.);
}
/** How much of the rain or snow gets there: none under a roof, a third under a tree. For a wall ask a step (.35 m) in front of it: at its foot the picture is a slope from ground to roof. */
float exposed(vec3 p) {
  vec2 at = (p.xz - uDayRoof.xy) * uDayRoof.z, e = abs(at), t = textureLod(uDayOpen, vec3(at.x + .5, .5 - at.y, 1.), 0.).rg + (uDayRoof.w - p.y);
  return uDayRoof.z == 0. || max(e.x, e.y) > .495 ? 1. : RAMP(1.6, .4, t.x) * (1. - .65 * RAMP(.3, 2.6, t.y));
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
  vec3 d = DAY_AT - at.xyz; float w = at.w;
#ifdef DAY_AFLOAT // over water nothing stands close by, and what lies below the eye in that picture is the water itself, which it never mirrors
  w = max(w, 200.); d.y = 0.;
#endif
  return dir * w + d * min(1., 1.5 * w / max(length(d), .01));
#else
  return dir;
#endif
}
vec3 mirror(vec3 dir, float blur) {
  vec3 c = textureLod(uDayCity, mirrorFrom(dir, uDayCityAt), blur * 7.).rgb;
  if (uDayCityMix < 1.) c = mix(textureLod(uDayCityOld, mirrorFrom(dir, uDayCityWas), blur * 7.).rgb, c, uDayCityMix);
  return mix(c, uDayLow, uDayVeil);
}
`
/** Rain and snow on a surface: n = its normal in the world, p = its place, far = metres from the eye. */
const WEATHERED = /* glsl */`
uniform float uWet, uLying;
float snowHolds = 1.; // share of the snow that stays on it: less on leaves (SNOW_HOLDS). On the ground streets turn to slush (WEATHER_STREETS)
void weathered(inout vec3 c, inout float rough, vec3 n, vec3 p, float far) {
  float open = exposed(p + vec3(n.x, 0., n.z) * .35), blot = textureLod(uSurfPic, vec3(p.xz * .021, float(2 * SURF_WEAR)), 0.).g; // dries here sooner than there
  float wet = clamp(uWet * 1.5 - blot * .5, 0., 1.) * open * (.3 + .7 * RAMP(.05, .6, n.y)), dull = wet * RAMP(.35, .75, rough); // paint and glass are no darker for being wet
  float grey = dot(c, vec3(.3, .6, .1)), road = 0.;
#ifdef WEATHER_STREETS
  road = (1. - smoothstep(.1, .22, (max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b))) / (grey + .02))) * (1. - smoothstep(.2, .32, grey));
#endif
  c = mix(vec3(grey), c, 1. + .18 * dull) * (1. - .42 * dull * RAMP(-.1, .06, grey));
  // the last pass mirrors the street in what lies flat near by (layers-lib/sky/paint.ts); everything else shines with the sky here
  rough = mix(rough, min(rough, .34 + .28 * RAMP(.9, .98, n.y) * RAMP(260., 140., far)), wet);
  if (uLying > 0.) {
    float s = RAMP(.97, 1.17, n.y + .5 * blot + .45 * uLying) * RAMP(0., .25, uLying * 1.35 - .35 * blot) * open; if (snowHolds < 1.) { vec3 q = fract(floor(p * 2.3) * .1031); q += dot(q, q.yzx + 33.33); s *= smoothstep(.45, .8, n.y) * mix(step(fract((q.x + q.y) * q.z), snowHolds), snowHolds, smoothstep(40., 120., far)); } s *= 1. - road * (.42 + .3 * (blot - .5)); c = mix(c, vec3(.86, .885, .92), s); rough = mix(rough, 1., s);
  }
}
`
/** Give a standard material the world position `vDay`, lampLight(), mirror(), surf() and light from the street lamps. Call it last, after setting onBeforeCompile. */
export function share<T extends Material>(m: T): T {
  if (m.userData.shared || !(m as any).isMeshStandardMaterial) return m
  const before = m.onBeforeCompile, key = m.customProgramCacheKey() // three's default key is the source of onBeforeCompile, which would now be the same for all
  m.userData.shared = true; m.customProgramCacheKey = () => 'share ' + key
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r); Object.assign(s.uniforms, day.u, surfaceUniforms, weather.u)
    s.vertexShader = 'varying vec3 vDay;\n' + s.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
{ vec4 p = vec4(transformed, 1.);
#ifdef USE_INSTANCING
  p = instanceMatrix * p;
#endif
  vDay = (modelMatrix * p).xyz; }`)
    s.fragmentShader = (s.fragmentShader.includes('gMaterial') ? '#define WEATHER_STREETS\n' : '') + 'varying vec3 vDay; vec3 lampHere; // light of the street lamps here, once <emissivemap_fragment> is through\n#define DAY_AT vDay\n#define TO_WORLD(n, view) (vec4(n, 0.) * view).xyz\n' + DAY + SURF + WEATHERED + s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n#ifdef SNOW_HOLDS\nsnowHolds = SNOW_HOLDS;\n#endif\n#ifndef DAY_INDOORS\nif (uWet + uLying > 0.) weathered(diffuseColor.rgb, roughnessFactor, TO_WORLD(normal, viewMatrix), vDay, distance(vDay, cameraPosition));\n#endif\n// pale paving under a lamp glared next to the road: take a quarter off pale things\nlampHere = lampLight(vDay); totalEmissiveRadiance += diffuseColor.rgb * lampHere * (1. - .25 * RAMP(.15, .35, dot(diffuseColor.rgb, vec3(.3, .6, .1))));')
      .replace('#include <aomap_fragment>', `#include <aomap_fragment>
#ifndef DAY_INDOORS
{ vec3 k = skyShade(vDay, TO_WORLD(normal, viewMatrix)); reflectedLight.indirectDiffuse *= k; reflectedLight.indirectSpecular *= .25 + .75 * k; }
#endif`)
  }
  return m
}
