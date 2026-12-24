/** Nearest street or trail, cross street, and park or neighbourhood from tiles/places, one file per 6 km block (see pipeline/places/build.py). */
import { ORIGIN } from '../../core/types'

const BLOCK = 6000, CELL = 100, REACH = 150, TRAIL = 60, BESIDE = 7 // a trail counts within 60 m; one that runs along a street has to be 7 m nearer than it
const OVERHEAD = /Bridge$|^(Georgia|Dunsmuir) Viaduct$|Second Narrows Crossing$/, UNDER = 60 // down on the ground a bridge's name counts only where no other street is within 60 m

type Ring = [string, number[]]

type Places = Awaited<ReturnType<typeof load>>
/** Gives the names around a place: null where there are none, undefined while they are on their way. Near the border of a block the names of the block next to it, if it is there already, do for the moment. */
export function places(base: string) {
  const blocks = new Map<string, Places | null | undefined>(); let last: Places | null = null
  const list = fetch(`${base}index.json`).then(r => r.ok ? r.json() as Promise<string[]> : Promise.reject(Error(`${base}index.json: ${r.status}`))).catch(e => (console.error(e), [] as string[]))
  return (x: number, z: number) => {
    const k = `${Math.floor((x + ORIGIN.e) / BLOCK) * BLOCK}_${Math.floor((ORIGIN.n - z) / BLOCK) * BLOCK}`, b = blocks.get(k)
    if (!blocks.has(k)) { blocks.set(k, undefined); list.then(l => l.includes(k) ? load(`${base}${k}.bin`) : null).catch(e => (console.error(e), null)).then(p => { blocks.set(k, p) }) }
    if (b) last = b
    return b ?? (last && Math.max(Math.abs(x - last.at[0]), Math.abs(z - last.at[1])) < BLOCK / 2 + 400 ? last : b)
  }
}

async function load(url: string) {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${url}: ${res.status}`)
  const buf = await res.arrayBuffer(), len = new DataView(buf).getUint32(0, true)
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, len))) as
    { at: [number, number], names: string[], trails: number, areas: Ring[], parks: Ring[], towns: Ring[], lineWords: number, junctions: number }
  const d = new Int16Array(buf, 4 + len), [X, Z] = head.at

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
  const rings = [...head.parks.map(r => [...r, 0] as const), ...head.areas.map(r => [...r, 600] as const), ...head.towns.map(r => [...r, -1] as const)].map(([name, p, far]) => {
    const xs = p.filter((_, i) => !(i & 1)), zs = p.filter((_, i) => i & 1), m = Math.max(far, 0)
    return [name, p, { far, x0: Math.min(...xs) - m, x1: Math.max(...xs) + m, z0: Math.min(...zs) - m, z1: Math.max(...zs) + m }] as const
  })

  const over = head.names.map(n => OVERHEAD.test(n)); let last = -1
  return {
    at: head.at,
    /** `low`: near the ground, where the bridges pass overhead. */
    street(x: number, z: number, low: boolean): { name: string, cross?: string } | null {
      x -= X; z -= Z
      const ci = Math.floor(x / CELL), cj = Math.floor(z / CELL), r = Math.ceil(REACH / CELL)
      let best = REACH, name = -1, held = Infinity
      for (let i = ci - r; i <= ci + r; i++) for (let j = cj - r; j <= cj + r; j++) {
        const c = grid.get(key(i, j))
        if (!c) continue
        for (let k = 0; k < c.length; k += 2) {
          const o = c[k], ax = d[o], az = d[o + 1], vx = d[o + 2] - ax, vz = d[o + 3] - az
          const t = Math.max(0, Math.min(1, ((x - ax) * vx + (z - az) * vz) / (vx * vx + vz * vz || 1)))
          const off = Math.hypot(x - ax - vx * t, z - az - vz * t) + (low && over[c[k + 1]] ? UNDER : 0), dist = c[k + 1] < head.trails ? off : off < TRAIL ? off + BESIDE : Infinity
          if (dist < best) { best = dist; name = c[k + 1] }
          if (c[k + 1] === last) held = Math.min(held, dist)
        }
      }
      if (name < 0) { last = -1; return null }
      if (held < best + 6) name = last // stops the two names swapping in the middle of a junction
      last = name
      let near = 250, cross: number | undefined
      for (const [jx, jz, other] of crossings[name]) {
        if (low && over[other]) continue
        const dist = Math.hypot(x - jx, z - jz)
        if (dist < near) { near = dist; cross = other }
      }
      return { name: head.names[name], cross: cross === undefined ? undefined : head.names[cross] }
    },
    /** The park here, else the neighbourhood, else the closest one within 600 m: the boundaries stop at the shore. Else the town. */
    area(x: number, z: number) {
      x -= X; z -= Z
      let best = 600, found: string | null = null
      for (const [area, p, park] of rings) {
        if (found && park.far < 0) break
        if (x < park.x0 || x > park.x1 || z < park.z0 || z > park.z1) continue
        let inside = false, edge = Infinity
        for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) {
          const ax = p[i], az = p[i + 1], vx = p[j] - ax, vz = p[j + 1] - az
          if ((az > z) !== (p[j + 1] > z) && x < vx * (z - az) / vz + ax) inside = !inside
          const t = Math.max(0, Math.min(1, ((x - ax) * vx + (z - az) * vz) / (vx * vx + vz * vz || 1)))
          edge = Math.min(edge, Math.hypot(x - ax - vx * t, z - az - vz * t))
        }
        if (inside) return area
        if (park.far > 0 && edge < best) { best = edge; found = area }
      }
      return found
    },
  }
}
