import { DataArrayTexture, type Texture, type WebGLRenderer } from 'three'
/** Close-up surface textures, drawn once at start-up: nothing to download. Layer number -> metres one tile covers. */
export const SURFACES = { asphalt: 4, concrete: 3, brick: 1.8, stone: 2.4, stucco: 2, gravel: 2, membrane: 6, grass: 3, paver: 1.2, metal: 2.4, wood: 1.2, soil: 2 } as const
export const LAYER = Object.fromEntries(Object.keys(SURFACES).map((k, i) => [k, i])) as Record<keyof typeof SURFACES, number>
const n = Object.keys(SURFACES).length, plain = new DataArrayTexture(new Uint8Array(4 * n).map((_, i) => i % 4 === 3 ? 230 : 128), 1, 1, n); plain.needsUpdate = true
export const surfaceUniforms = { uSurf: { value: plain as Texture } }
/** surf(LAYER, metres): x = brightness (average 1), yz = slope of the surface along the two axes, w = roughness. Mipmapped, so it fades to plain far away. */
export const SURF = /* glsl */`
uniform sampler2DArray uSurf;
${Object.keys(SURFACES).map((k, i) => `#define SURF_${k.toUpperCase()} ${i}`).join('\n')}
const float SURF_SIZE[${n}] = float[${n}](${Object.values(SURFACES).map(v => v.toFixed(2)).join(', ')});
vec4 surf(int k, vec2 m) { vec4 t = texture(uSurf, vec3(m / SURF_SIZE[k], float(k))); return vec4(t.r * 2., (t.gb - .5) * 2., t.a); }
`
/** Draw the textures. Called once by main.ts. */
export function buildSurfaces(_renderer: WebGLRenderer) {}
