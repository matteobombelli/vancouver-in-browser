/** Nearest street or trail, cross street, and park or neighbourhood from tiles/places/places.bin (see pipeline/places/build.py). */
const CELL = 100, REACH = 150, TRAIL = 60, BESIDE = 7 // a trail counts within 60 m; one that runs along a street has to be 7 m nearer than it

type Ring = [string, number[]]

export async function loadPlaces(url: string) {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${url}: ${res.status}`)
  const buf = await res.arrayBuffer(), len = new DataView(buf).getUint32(0, true)
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, len))) as
    { names: string[], trails: number, areas: Ring[], parks: Ring[], lineWords: number, junctions: number }
  const d = new Int16Array(buf, 4 + len)

  // grid cell -> offsets of segments (the x of the first end) and, beside each, its name
  const grid = new Map<number, number[]>(), key = (i: number, j: number) => i * 1000 + j
  for (let p = 0; p < head.lineWords;) {
    const name = d[p], n = d[p + 1]
    for (let o = p + 2; o < p + 2 + (n - 1) * 2; o += 2) {
      const i0 = Math.floor(Math.min(d[o], d[o + 2]) / CELL), i1 = Math.floor(Math.max(d[o], d[o + 2]) / CELL)
      const j0 = Math.floor(Math.min(d[o + 1], d[o + 3]) / CELL), j1 = Math.floor(Math.max(d[o + 1], d[o + 3]) / CELL)
      for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
        const c = grid.get(key(i, j))
        if (c) c.push(o, name); else grid.set(key(i, j), [o, name])
      }
    }
    p += 2 + n * 2
  }
  const crossings: [number, number, number][][] = head.names.map(() => []) // per name: x, z, other name
  for (let o = head.lineWords; o < head.lineWords + head.junctions * 4; o += 4) {
    crossings[d[o + 2]].push([d[o], d[o + 1], d[o + 3]])
    crossings[d[o + 3]].push([d[o], d[o + 1], d[o + 2]])
  }

  // parks first; the box each can matter in: a park only inside it, a neighbourhood up to 600 m away
  const rings = [...head.parks.map(r => [...r, true] as const), ...head.areas.map(r => [...r, false] as const)].map(([name, p, is]) => {
    const xs = p.filter((_, i) => !(i & 1)), zs = p.filter((_, i) => i & 1), m = is ? 0 : 600
    return [name, p, { is, x0: Math.min(...xs) - m, x1: Math.max(...xs) + m, z0: Math.min(...zs) - m, z1: Math.max(...zs) + m }] as const
  })

  let last = -1
  return {
    street(x: number, z: number): { name: string, cross?: string } | null {
      const ci = Math.floor(x / CELL), cj = Math.floor(z / CELL), r = Math.ceil(REACH / CELL)
      let best = REACH, name = -1, held = Infinity
      for (let i = ci - r; i <= ci + r; i++) for (let j = cj - r; j <= cj + r; j++) {
        const c = grid.get(key(i, j))
        if (!c) continue
        for (let k = 0; k < c.length; k += 2) {
          const o = c[k], ax = d[o], az = d[o + 1], vx = d[o + 2] - ax, vz = d[o + 3] - az
          const t = Math.max(0, Math.min(1, ((x - ax) * vx + (z - az) * vz) / (vx * vx + vz * vz || 1)))
          const off = Math.hypot(x - ax - vx * t, z - az - vz * t), dist = c[k + 1] < head.trails ? off : off < TRAIL ? off + BESIDE : Infinity
          if (dist < best) { best = dist; name = c[k + 1] }
          if (c[k + 1] === last) held = Math.min(held, dist)
        }
      }
      if (name < 0) { last = -1; return null }
      if (held < best + 6) name = last // stops the two names swapping in the middle of a junction
      last = name
      let near = 250, cross: number | undefined
      for (const [jx, jz, other] of crossings[name]) {
        const dist = Math.hypot(x - jx, z - jz)
        if (dist < near) { near = dist; cross = other }
      }
      return { name: head.names[name], cross: cross === undefined ? undefined : head.names[cross] }
    },
    /** The park here, else the neighbourhood, else the closest one within 600 m: the boundaries stop at the shore. */
    area(x: number, z: number) {
      let best = 600, found: string | null = null
      for (const [area, p, park] of rings) {
        if (x < park.x0 || x > park.x1 || z < park.z0 || z > park.z1) continue
        let inside = false, edge = Infinity
        for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) {
          const ax = p[i], az = p[i + 1], vx = p[j] - ax, vz = p[j + 1] - az
          if ((az > z) !== (p[j + 1] > z) && x < vx * (z - az) / vz + ax) inside = !inside
          const t = Math.max(0, Math.min(1, ((x - ax) * vx + (z - az) * vz) / (vx * vx + vz * vz || 1)))
          edge = Math.min(edge, Math.hypot(x - ax - vx * t, z - az - vz * t))
        }
        if (inside) return area
        if (!park.is && edge < best) { best = edge; found = area }
      }
      return found
    },
  }
}
