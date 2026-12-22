/** GLSL for a roof pixel, pasted into facade.ts. In: base (the roof's real colour, linear), vUv (metres), fw (pixel size, m), vDay (world position), noise(). Out: diffuseColor.rgb, rough. */
export const ROOF = /* glsl */`
  float m = max(fw.x, fw.y);
  float g = (noise(vUv * 1.6) - .5) * .35 * (1. - smoothstep(.15, .35, m)) + (noise(vUv * .17) - .5) * .3 * (1. - smoothstep(1.5, 3., m));
  diffuseColor.rgb = base * (1. + g);
`
