import { BufferAttribute, BufferGeometry, Color, Euler, Matrix3, Matrix4, Vector3 } from 'three'
import { SURFACES } from '../../core/surfaces'
/** Shapes of small things (lamps, benches, hydrants ...), written down once as a list of parts and built four ways:
 *    close  rounded, bevelled, with all its small parts
 *    light  pipes are flat strips that turn to the eye (2 triangles), blocks lose their bevels, and what is thinner than a pixel is gone
 *    far    the same again, from farther away
 *    cast   plain solids for the shadow map
 *  Things stand at the origin, front along -z, metres. */
export type P = readonly [number, number, number]
/** Colour, which picture (core/surfaces.ts) and how large it is drawn, roughness, metalness, and what the shader does with it. */
export interface Skin { hex: number; surf?: keyof typeof SURFACES; size?: number; rough: number; metal: number; mode: number; /** strength of a glow */ glow: number }
export const TINT = 1, GLOW = 2, WATER = 40, LENS = 3 // WATER: a basin's surface; LENS + 0..4: red, amber, green, hand, walker; + 8: of the other crossing
export const skin = (hex: number, rough = .6, metal = 0, more: Partial<Skin> = {}): Skin => ({ hex, rough, metal, mode: 0, glow: 0, ...more })
export interface Part { skin: Skin; m: Matrix4; /** its second largest side: thinner than a pixel = left out */ thick: number; make(b: Pen, how: How): void }
type How = 'close' | 'light' | 'far' | 'cast'
const kinds = Object.keys(SURFACES), v = new Vector3(), n = new Vector3(), a = new Vector3(), c = new Color()

/** Collects vertices of one shape. */
class Pen {
  pos: number[] = []; nor: number[] = []; uv: number[] = []; col: number[] = []; look: number[] = []; rod: number[] = []; index: number[] = []
  skin!: Skin; m = new Matrix4(); r = new Matrix3()
  use(p: Part) { this.skin = p.skin; this.m.copy(p.m); this.r.setFromMatrix4(p.m); return this }
  /** One vertex; `rod` = axis and signed half width of a strip that turns to the eye. */
  at(x: number, y: number, z: number, nx: number, ny: number, nz: number, u: number, w: number, axis?: Vector3, half = 0) {
    const k = this.skin, i = this.pos.length / 3
    v.set(x, y, z).applyMatrix4(this.m); n.set(nx, ny, nz).applyMatrix3(this.r).normalize(); c.set(k.hex)
    this.pos.push(v.x, v.y, v.z); this.nor.push(n.x, n.y, n.z); this.uv.push(u, w); this.col.push(c.r, c.g, c.b, k.rough)
    this.look.push(k.surf ? kinds.indexOf(k.surf) + 1 : 0, k.mode, k.mode === GLOW ? k.glow * 100 : k.metal * 100, (k.size ?? 1) * 50)
    if (axis) { a.copy(axis).applyMatrix3(this.r); this.rod.push(a.x, a.y, a.z, half) } else this.rod.push(0, 0, 0, 0)
    return i
  }
  quad(i: number, j: number, k: number, l: number) { this.index.push(i, j, k, i, k, l) }
  done(strips: boolean) {
    const g = new BufferGeometry(), f = (x: number[], size: number) => new BufferAttribute(new Float32Array(x), size)
    g.setAttribute('position', f(this.pos, 3)); g.setAttribute('normal', f(this.nor, 3)); g.setIndex(this.index)
    if (this.uv.length) { g.setAttribute('uv', f(this.uv, 2)); g.setAttribute('skin', f(this.col, 4)); g.setAttribute('look', new BufferAttribute(new Uint8Array(this.look), 4)); if (strips) g.setAttribute('rod', f(this.rod, 4)) }
    return g
  }
}
const part = (s: Skin, thick: number, make: Part['make']): Part => ({ skin: s, m: new Matrix4(), thick, make })

/** A block w (x) by h (y) by d (z) around x, y, z; its edges are rounded by `bevel` metres close by. */
export const block = (s: Skin, w: number, h: number, d: number, x = 0, y = 0, z = 0, bevel = .012): Part => {
  const X = [w / 2, h / 2, d / 2], e = Math.min(bevel, ...X.map(q => q * .7)), at = [x, y, z]
  return part(s, [w, h, d].sort((p, q) => p - q)[1], (b, how) => {
    const round = how === 'close' && e > .002, id = new Map<string, number>()
    /** corner (sx, sy, sz) on the face across `axis` */
    const corner = (q: number[], axis: number) => {
      const key = q.join() + axis; let i = id.get(key); if (i !== undefined) return i
      const p = q.map((k, j) => at[j] + k * (X[j] - (round && j !== axis ? e : 0))), N = [0, 0, 0]; N[axis] = q[axis]
      const [u, w] = axis === 0 ? [p[2], p[1]] : axis === 1 ? [p[0], p[2]] : [p[0], p[1]] // a long part has its grain along u
      id.set(key, i = b.at(p[0], p[1], p[2], N[0], N[1], N[2], h > w && h > d && axis !== 1 ? w : u, h > w && h > d && axis !== 1 ? u : w)); return i
    }
    const face = (l: [number[], number][]) => { // wound so that it faces away from the middle
      const p = l.map(([q]) => q.map((k, j) => k * X[j])), o = p.reduce((s, q) => s.map((k, j) => k + q[j]), [0, 0, 0]), i = l.map(([q, ax]) => corner(q, ax))
      const at3 = (k: number) => new Vector3().fromArray(b.pos, i[k] * 3), m = new Vector3().subVectors(at3(1), at3(0)).cross(at3(l.length - 1).sub(at3(0)))
      const out = m.dot(v.set(o[0], o[1], o[2]).applyMatrix3(b.r)) > 0, f = out ? i : [...i].reverse()
      if (f.length === 4) b.quad(f[0], f[1], f[2], f[3]); else b.index.push(f[0], f[1], f[2])
    }
    for (let ax = 0; ax < 3; ax++) { const [p, q] = [0, 1, 2].filter(k => k !== ax)
      for (const s of [-1, 1]) {
        if (ax === 1 && s < 0 && (how === 'light' || how === 'far') && at[1] - X[1] < .6) continue // nobody sees it from below
        const k = (i: number, j: number) => { const r = [0, 0, 0]; r[ax] = s; r[p] = i; r[q] = j; return r }
        face([[k(-1, -1), ax], [k(1, -1), ax], [k(1, 1), ax], [k(-1, 1), ax]])
        if (round) for (const t of [-1, 1]) { const r = (i: number) => { const g = [0, 0, 0]; g[p] = s; g[q] = t; g[ax] = i; return g }; face([[r(-1), p], [r(1), p], [r(1), q], [r(-1), q]]) }
      } }
    if (round) for (const i of [-1, 1]) for (const j of [-1, 1]) for (const k of [-1, 1]) face([[[i, j, k], 0], [[i, j, k], 1], [[i, j, k], 2]])
  })
}
const cross = (d: Vector3, u: Vector3, w: Vector3) => { u.set(Math.abs(d.y) > .9 ? 1 : 0, Math.abs(d.y) > .9 ? 0 : 1, 0).cross(d).normalize(); w.crossVectors(d, u) }
/** A round bar along the points, radius r (one number, or one a point). `caps` closes its ends. */
export const bar = (s: Skin, points: P[], r: number | number[], caps = false, sides = 0): Part => {
  const R = points.map((_, i) => typeof r === 'number' ? r : r[Math.min(i, r.length - 1)]), pts = points.map(p => new Vector3(...p)), top = Math.max(...R)
  return part(s, top * 2, (b, how) => {
    if (how === 'light' || how === 'far') {
      const few = pts.length > 4 ? pts.map((_, i) => i).filter(i => i % (how === 'far' ? 4 : 2) === 0 || i === pts.length - 1) : pts.map((_, i) => i)
      let l = 0; for (let k = 0; k + 1 < few.length; k++) {
        const [i, j] = [few[k], few[k + 1]], d = pts[j].clone().sub(pts[i]), L = d.length(); d.normalize()
        const q = ([[i, -1], [i, 1], [j, 1], [j, -1]] as const).map(([e, side]) => b.at(pts[e].x, pts[e].y, pts[e].z, d.x, d.y, d.z, side * R[e], l + (e === j ? L : 0), d, side * R[e]))
        b.quad(q[0], q[1], q[2], q[3]); l += L
      }
      return
    }
    const N = how === 'cast' ? 3 : sides || (top > .1 ? 14 : top > .03 ? 9 : 6), u = new Vector3(), w = new Vector3(), d = new Vector3(), first = b.pos.length / 3; let l = 0
    pts.forEach((p, i) => {
      if (i) l += p.distanceTo(pts[i - 1])
      d.copy(pts[Math.min(i + 1, pts.length - 1)]).sub(pts[Math.max(i - 1, 0)]).normalize(); if (i) { u.addScaledVector(d, -u.dot(d)).normalize(); w.crossVectors(d, u) } else cross(d, u, w) // carried along, so the ring never spins
      for (let k = 0; k <= N; k++) { const t = k / N * 2 * Math.PI, x = Math.cos(t), y = Math.sin(t), nx = u.x * x + w.x * y, ny = u.y * x + w.y * y, nz = u.z * x + w.z * y; b.at(p.x + nx * R[i], p.y + ny * R[i], p.z + nz * R[i], nx, ny, nz, t * top, l) }
      if (i) for (let k = 0; k < N; k++) { const o = first + (i - 1) * (N + 1) + k; b.quad(o, o + 1, o + N + 2, o + N + 1) }
    })
    if (caps && how === 'close') for (const [i, s] of [[0, -1], [pts.length - 1, 1]]) {
      d.copy(pts[Math.min(i + 1, pts.length - 1)]).sub(pts[Math.max(i - 1, 0)]).normalize().multiplyScalar(s); const mid = b.at(pts[i].x, pts[i].y, pts[i].z, d.x, d.y, d.z, 0, 0), ring = first + i * (N + 1), o = b.pos.length / 3
      for (let k = 0; k <= N; k++) { v.fromArray(b.pos, (ring + k) * 3); const q = v.clone().applyMatrix4(b.m.clone().invert()); b.at(q.x, q.y, q.z, d.x, d.y, d.z, q.x, q.z) }
      for (let k = 0; k < N; k++) if (s > 0) b.index.push(mid, o + k, o + k + 1); else b.index.push(mid, o + k + 1, o + k)
    }
  })
}
/** An upright pipe from y0 to y1. */
export const post = (s: Skin, r0: number, r1: number, y0: number, y1: number, x = 0, z = 0, sides = 0) => bar(s, [[x, y0, z], [x, y1, z]], [r0, r1], false, sides)
/** Something turned on a lathe: [radius, height] from the bottom up. Close a top with radius 0. */
export const turned = (s: Skin, line: readonly (readonly [number, number])[], x = 0, z = 0, sides = 0): Part => {
  const top = Math.max(...line.map(p => p[0])), high = line[line.length - 1][1] - line[0][1]
  return part(s, Math.min(top * 2, Math.max(high, top)), (b, how) => {
    const flat = how === 'light' || how === 'far', up = new Vector3(0, 1, 0)
    if (flat) { // strips as wide as each height; on top a square, for whoever looks down
      const l = line.filter((p, i) => !i || i === line.length - 1 || Math.abs(p[0] - line[i - 1][0]) + Math.abs(p[1] - line[i - 1][1]) > (how === 'far' ? .12 : .05))
      for (let i = 0; i + 1 < l.length; i++) { const [p, q] = [l[i], l[i + 1]]; if (Math.abs(q[1] - p[1]) < .012) continue
        const e = ([[p, -1], [p, 1], [q, 1], [q, -1]] as const).map(([o, side]) => b.at(x, o[1], z, 0, 1, 0, side * o[0], o[1], up, side * Math.max(o[0], .004))); b.quad(e[0], e[1], e[2], e[3]) }
      const wide = Math.max(...line.map(p => p[0])), lid = Math.max(...line.filter(p => p[0] > wide * .7).map(p => p[1])), r = wide * .8
      if (wide > .12) { const e = [[-1, -1], [-1, 1], [1, 1], [1, -1]].map(([i, j]) => b.at(x + i * r, lid, z + j * r, 0, 1, 0, i * r, j * r)); b.quad(e[0], e[1], e[2], e[3]) }
      return
    }
    const N = how === 'cast' ? 5 : sides || (top > .2 ? 20 : top > .05 ? 14 : 8), l = line.map(p => [...p]), dir = l.slice(1).map((p, i) => { const dy = p[1] - l[i][1], dr = p[0] - l[i][0], k = Math.hypot(dy, dr) || 1; return [dy / k, -dr / k] }) // outward normal of each stretch
    let along = 0; for (let i = 0; i + 1 < l.length; i++) {
      const soft = (j: number) => { const o = dir[j]; if (!o || o[0] * dir[i][0] + o[1] * dir[i][1] < .75) return dir[i]; const m = [o[0] + dir[i][0], o[1] + dir[i][1]], k = Math.hypot(m[0], m[1]); return [m[0] / k, m[1] / k] }
      const o = b.pos.length / 3, L = Math.hypot(l[i + 1][0] - l[i][0], l[i + 1][1] - l[i][1])
      for (const [p, [nr, ny], w] of [[l[i], soft(i - 1), along], [l[i + 1], soft(i + 1), along + L]] as const) for (let k = 0; k <= N; k++) { const t = k / N * 2 * Math.PI, X = Math.cos(t), Z = -Math.sin(t); b.at(x + p[0] * X, p[1], z + p[0] * Z, nr * X, ny, nr * Z, t * top, w) }
      for (let k = 0; k < N; k++) b.quad(o + k, o + k + 1, o + N + 2 + k, o + N + 1 + k); along += L
    }
  })
}
/** An outline [across, up], counterclockwise as seen from the front (from -z, so x runs to the left there), `deep` thick around z. Flat unless `soft`: then its rim is rounded off in shading. */
export const cut = (s: Skin, line: readonly (readonly [number, number])[], deep: number, z = 0, soft = false): Part => {
  const X = line.map(p => p[0]), Y = line.map(p => p[1]), w = Math.max(...X) - Math.min(...X), h = Math.max(...Y) - Math.min(...Y)
  return part(s, [w, h, deep].sort((p, q) => p - q)[1], b => {
    const L = line.map(p => p), area = L.reduce((t, p, i) => { const q = L[(i + 1) % L.length]; return t + p[0] * q[1] - q[0] * p[1] }, 0); if (area > 0) L.reverse() // now clockwise in x, y: counterclockwise seen from -z
    const N = L.length, face = L.map((p, i) => { const q = L[(i + 1) % N], k = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1; return [-(q[1] - p[1]) / k, (q[0] - p[0]) / k] })
    for (const s of [-1, 1]) { const o = b.pos.length / 3; for (const p of L) b.at(p[0], p[1], z + s * deep / 2, 0, 0, s, p[0], p[1]); for (let i = 1; i + 1 < N; i++) if (s < 0) b.index.push(o, o + i, o + i + 1); else b.index.push(o, o + i + 1, o + i) }
    if (deep < .004) return
    let l = 0; for (let i = 0; i < N; i++) { const p = L[i], q = L[(i + 1) % N], mix = (j: number) => { const f = face[(j + N) % N]; if (!soft || f[0] * face[i][0] + f[1] * face[i][1] < .6) return face[i]; return [f[0] + face[i][0], f[1] + face[i][1]] }, m0 = mix(i - 1), m1 = mix(i + 1), k = Math.hypot(q[0] - p[0], q[1] - p[1])
      const e = [b.at(p[0], p[1], z - deep / 2, m0[0], m0[1], 0, l, 0), b.at(p[0], p[1], z + deep / 2, m0[0], m0[1], 0, l, deep), b.at(q[0], q[1], z + deep / 2, m1[0], m1[1], 0, l + k, deep), b.at(q[0], q[1], z - deep / 2, m1[0], m1[1], 0, l + k, 0)]; b.quad(e[0], e[1], e[2], e[3]); l += k }
  })
}
/** A ring of bar around z (`turn` stands it otherwise), or an arc of it. */
export const ring = (s: Skin, R: number, r: number, x = 0, y = 0, z = 0, from = 0, to = 2 * Math.PI, steps = 20): Part =>
  bar(s, Array.from({ length: steps + 1 }, (_, i) => { const t = from + (to - from) * i / steps; return [x + R * Math.cos(t), y + R * Math.sin(t), z] as P }), r)
/** The parts moved, and turned about the origin first. */
export const move = (parts: Part[], x = 0, y = 0, z = 0, ry = 0, rx = 0, rz = 0): Part[] => {
  const m = new Matrix4().makeRotationFromEuler(new Euler(rx, ry, rz, 'YXZ')).setPosition(x, y, z); return parts.map(p => ({ ...p, m: m.clone().multiply(p.m) }))
}
/** Smaller than a pixel from `from` metres on is left out (900 pixels high, 50 degrees). */
export function build(parts: Part[], how: How, from = 0) {
  const b = new Pen(), least = how === 'cast' ? .03 : from / 965; for (const p of parts) if (p.thick >= least) p.make(b.use(p), how)
  return b.done(how === 'light' || how === 'far')
}
