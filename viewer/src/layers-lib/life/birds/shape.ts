import { BufferAttribute, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry } from 'three'
/** The meshes: no places, only which bit of the animal a corner is. motion.ts puts it where it belongs. position = p, q, r; part:
 *  0 body: ring, angle from the back (radians), -          1 wing: station along it 0-4, share of its depth, side       2 leg: joint 0-2, angle, side (+-1; +-2 the hind legs of a beast)
 *  3 toe: which, corner, side (as legs)     4 the shade under it: corner x, corner z, -     5 ear: corner, -, side */
export const PART = { body: 0, wing: 1, leg: 2, toe: 3, shade: 4, ear: 5 }
class Pen {
  at: number[] = []; part: number[] = []; index: number[] = []
  put(part: number, p: number, q: number, r: number) { this.at.push(p, q, r); this.part.push(part); return this.part.length - 1 }
  /** Rings of `sides` corners, drawn together at the first and last where they are but a point. */
  body(rings: number[], sides: number, flat = false) {
    const rows = rings.map((r, i) => { const tip = i === 0; return tip ? [this.put(0, r, 0, 0)] : i === rings.length - 1 && flat ? [this.put(0, r, Math.PI / 2, 0), this.put(0, r, Math.PI * 1.5, 0)] : Array.from({ length: sides }, (_, k) => this.put(0, r, (sides === 3 ? [0, 2.2, Math.PI * 2 - 2.2][k] : k / sides * Math.PI * 2), 0)) })
    const first = this.index.length
    for (let i = 1; i < rows.length; i++) {
      const a = rows[i - 1], b = rows[i]
      if (a.length === 1) for (let k = 0; k < b.length; k++) this.index.push(a[0], b[(k + 1) % b.length], b[k])
      else if (b.length === 2) { const [r, l] = b; this.index.push(a[0], r, l, a[0], a[1], r, a[1], a[2], r, r, a[2], l, a[2], a[0], l) } // three sides run out into a flat tail
      else for (let k = 0; k < a.length; k++) { const n = (k + 1) % a.length; this.index.push(a[k], a[n], b[n], a[k], b[n], b[k]) }
    }
    for (let i = first; i < this.index.length; i += 3) [this.index[i], this.index[i + 1]] = [this.index[i + 1], this.index[i]] // outside is where the front is
  }
  wings(stations: number[], deep: number[], tip = false) {
    for (const s of [1, -1]) {
      const rows = stations.map((p, i) => tip && i === stations.length - 1 ? [this.put(1, p, .5, s)] : deep.map(q => this.put(1, p, q, s)))
      for (let i = 1; i < rows.length; i++) for (let k = 0; k + 1 < deep.length; k++) {
        const a = rows[i - 1][k], b = rows[i - 1][k + 1], c = rows[i][k + 1], d = rows[i][k]
        const f = d === undefined || c === undefined ? [a, b, rows[i][0]] : [a, b, c, a, c, d]; if (s < 0) f.reverse(); this.index.push(...f)
      }
    }
  }
  legs(sides: number[]) {
    for (const s of sides) {
      const j = [0, 1, 2].map(p => [0, 1, 2].map(k => this.put(2, p, k / 3 * Math.PI * 2, s)))
      for (let p = 0; p < 2; p++) for (let k = 0; k < 3; k++) { const n = (k + 1) % 3; this.index.push(j[p][k], j[p + 1][n], j[p][n], j[p][k], j[p + 1][k], j[p + 1][n]) }
      if (Math.abs(s) === 1) for (let t = 0; t < 4; t++) this.index.push(...[0, 1, 2].map(k => this.put(3, t, k, s)))
    }
  }
  done(most: number) {
    const g = new InstancedBufferGeometry(); const at = new BufferAttribute(new Float32Array(this.at), 3); g.setAttribute('position', at); g.setAttribute('normal', at); /* unused, but without one three.js shades facets */ g.setAttribute('part', new BufferAttribute(new Float32Array(this.part), 1)) /* a byte would make Direct3D build the whole shader a second time at the first draw */; g.setIndex(this.index)
    for (const n of ['iAt', 'iWho', 'iDo', 'iFly']) g.setAttribute(n, new InstancedBufferAttribute(new Float32Array(most * 4), 4).setUsage(DynamicDrawUsage)); g.instanceCount = 0; return g
  }
}
const shade = (b: Pen) => { const i = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([x, z]) => b.put(4, x, z, 0)); b.index.push(i[0], i[2], i[1], i[0], i[3], i[2]) }
/** close: all rings, bent wings, legs with toes (and the hind legs, ears of a beast). middle: a few rings, flat wings, sticks for legs. far: a dart with two wings, or, for one that is drawn in full elsewhere, only the shade under it. */
export function shapes(most: [number, number, number]) {
  const a = new Pen(), b = new Pen(), c = new Pen()
  a.body([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13], 8); a.wings([0, 1, 2, 3, 4], [0, .4, 1]); a.legs([1, -1, 2, -2]); for (const s of [1, -1]) a.index.push(...[0, 1, 2].map(k => a.put(5, k, 0, s)))
  b.body([0, 3, 7, 9, 13], 3, true); b.wings([0, 2, 4], [0, 1], true); for (const s of [1, -1]) b.index.push(b.put(2, 0, 0, s), b.put(2, 0, Math.PI, s), b.put(2, 2, 0, s))
  shade(c); c.body([1, 8, 13], 3, true); c.wings([0, 2, 4], [0, 1], true)
  return [a.done(most[0]), b.done(most[1]), c.done(most[2])] as const
}
