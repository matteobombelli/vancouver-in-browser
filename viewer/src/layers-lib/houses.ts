import { BufferAttribute, BufferGeometry } from 'three'
/** A tile's houses (/tiles/buildings/b/<tile>.bin, records as in pipeline/buildings/pack.py) as one plain mesh: four walls and a flat roof each, metres from the tile's north-west corner.
 *  For whoever draws the city without layers-lib/boxes.ts, e.g. in reflections. Attributes as in the building tiles: position, normal, uv, color (sRGB bytes), _facade. */
export function houseMesh(b: ArrayBuffer, size = 1500) {
  const n = b.byteLength / 20, u = new Uint16Array(b), a = new Uint8Array(b), pos = new Float32Array(n * 60), nor = new Int8Array(n * 80), uv = new Float32Array(n * 40), col = new Uint8Array(n * 80), kind = new Uint8Array(n * 80), ix = new Uint32Array(n * 30); let v = 0, t = 0
  const at = (x: number, y: number, z: number, nx: number, ny: number, nz: number, s: number, h: number, c: number, wall: number, seed: number, fh: number) => {
    pos.set([x, y, z], v * 3); nor.set([nx * 127, ny * 127, nz * 127], v * 4); uv.set([s, h], v * 2); col.set([(c >> 11) * 8.2, (c >> 5 & 63) * 4.05, (c & 31) * 8.2, 255], v * 4); kind.set([wall, seed ? 4 : 5, 0, fh], v * 4); v++
  }
  for (let i = 0; i < n; i++) {
    const k = i * 10, j = i * 20, X = u[k] / 65535 * size, Z = u[k + 1] / 65535 * size, y = u[k + 2] / 100 * (a[j + 15] > 127 ? 2.5 : 1) - 50, top = y + a[j + 8] ** 2 / 256 + a[j + 9] * .05, L = (a[j + 10] / 16) ** 2 / 2, W = (a[j + 11] / 16) ** 2 / 2, r = a[j + 12] * Math.PI / 256, c = Math.cos(r), s = -Math.sin(r)
    const q = [[-L, -W], [L, -W], [L, W], [-L, W]].map(([p, o]) => [X + p * c - o * s, Z + p * s + o * c]) // along the long side (c, s), across it (-s, c)
    for (let e = 0; e < 4; e++) {
      const [p, o] = [q[e], q[(e + 1) % 4]], d = Math.hypot(o[0] - p[0], o[1] - p[1]) || 1, nx = (o[1] - p[1]) / d, nz = -(o[0] - p[0]) / d
      ix.set([v, v + 2, v + 1, v, v + 3, v + 2], t); t += 6
      at(p[0], y, p[1], nx, 0, nz, 0, 0, u[k + 3], 1, i & 1, 0); at(o[0], y, o[1], nx, 0, nz, d, 0, u[k + 3], 1, i & 1, 0); at(o[0], top, o[1], nx, 0, nz, d, top - y, u[k + 3], 1, i & 1, 0); at(p[0], top, p[1], nx, 0, nz, 0, top - y, u[k + 3], 1, i & 1, 0)
    }
    ix.set([v, v + 2, v + 1, v, v + 3, v + 2], t); t += 6; for (const [x, z] of q) at(x, top, z, 0, 1, 0, x, z, u[k + 8], 0, 0, 0)
  }
  const B = (a: Float32Array | Int8Array | Uint8Array, w: number, norm = false) => new BufferAttribute(a, w, norm)
  return new BufferGeometry().setAttribute('position', B(pos, 3)).setAttribute('normal', B(nor, 4, true)).setAttribute('uv', B(uv, 2)).setAttribute('color', B(col, 4, true)).setAttribute('_facade', B(kind, 4)).setIndex(new BufferAttribute(ix, 1))
}
