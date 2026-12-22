import type { Camera, PerspectiveCamera, Scene, Vector3, WebGLRenderer } from 'three'
/** What every layer gets. World space: x east, y up, z SOUTH, metres. Map space (EPSG:26910) = world + ORIGIN. */
export interface Ctx {
  scene: Scene; camera: PerspectiveCamera; renderer: WebGLRenderer; canvas: HTMLCanvasElement; ui: HTMLElement
  /** Unit vector pointing AT the sun. */ sun: Vector3
  /** Ground height at a world position, or null while that tile is not loaded. Set by the terrain layer. */
  groundAt(x: number, z: number): number | null
}
/** One file in src/layers per layer, default-exporting a factory. A layer never imports another layer. */
export interface Layer { name: string; update?(dt: number, camera: Camera): void; busy?(): boolean }
export type LayerFactory = (ctx: Ctx) => Layer | Promise<Layer>
export const ORIGIN = { e: 491000, n: 5456000 } as const
export const toWorld = (e: number, n: number) => ({ x: e - ORIGIN.e, z: ORIGIN.n - n })
