/** How people keep out of each other's way: everyone picks the speed nearest to the one they would like that hits nobody within the next seconds, and trusts the other to do half of the stepping aside (van den Berg's "optimal reciprocal collision avoidance", worked out from the paper's sums). Walls are the edges of the walkway and are never given up. */
const MOST = 12, ahead = 2.4 // s that people look ahead
const X = new Float64Array(MOST), Z = new Float64Array(MOST), DX = new Float64Array(MOST), DZ = new Float64Array(MOST), X2 = new Float64Array(MOST), Z2 = new Float64Array(MOST), DX2 = new Float64Array(MOST), DZ2 = new Float64Array(MOST)
let n = 0, walls = 0
/** The answer of solve(). */
export const OUT = { x: 0, z: 0 }
export const begin = () => { n = walls = 0 }
/** What goes on is to the left of the line through (x, z) along (dx, dz): speeds on its other side are out. */
function line(x: number, z: number, dx: number, dz: number) { X[n] = x; Z[n] = z; DX[n] = dx; DZ[n] = dz; n++ }
/** Not faster than c towards (nx, nz). Before all neighbours. */
export function wall(nx: number, nz: number, c: number) { line(nx * c, nz * c, -nz, nx); walls = n }
/** Someone at (px, pz) from here, moving at (ox, oz) while I move at (vx, vz); r = how far apart our middles stay; `mine` = my share of stepping aside. */
export function other(px: number, pz: number, vx: number, vz: number, ox: number, oz: number, r: number, mine: number) {
  if (n >= MOST) return
  const rx = vx - ox, rz = vz - oz, dd = px * px + pz * pz, rr = r * r; let ux: number, uz: number, dx: number, dz: number
  if (dd > rr) {
    const k = 1 / ahead, wx = rx - k * px, wz = rz - k * pz, ww = wx * wx + wz * wz, dot = wx * px + wz * pz
    if (dot < 0 && dot * dot > rr * ww) { const l = Math.sqrt(ww), ex = wx / l, ez = wz / l, a = r * k - l; dx = ez; dz = -ex; ux = a * ex; uz = a * ez }
    else {
      const leg = Math.sqrt(dd - rr)
      if (px * wz - pz * wx > 0) { dx = (px * leg - pz * r) / dd; dz = (px * r + pz * leg) / dd } else { dx = -(px * leg + pz * r) / dd; dz = -(-px * r + pz * leg) / dd }
      const a = rx * dx + rz * dz; ux = a * dx - rx; uz = a * dz - rz
    }
  } else { // too close already: apart within half a second, not with a jerk
    const k = 2, wx = rx - k * px, wz = rz - k * pz, l = Math.sqrt(wx * wx + wz * wz) || 1e-6, ex = wx / l, ez = wz / l, a = r * k - l; dx = ez; dz = -ex; ux = a * ex; uz = a * ez
  }
  line(vx + mine * ux, vz + mine * uz, dx, dz)
}
/** Best place on line i that keeps to all lines before it. `far` = as far as possible towards (px, pz) instead of nearest to it. */
function on(i: number, x: Float64Array, z: Float64Array, ex: Float64Array, ez: Float64Array, max: number, px: number, pz: number, far: boolean) {
  const dx = ex[i], dz = ez[i], dot = x[i] * dx + z[i] * dz, q = dot * dot + max * max - x[i] * x[i] - z[i] * z[i]; if (q < 0) return false
  const s = Math.sqrt(q); let a = -dot - s, b = -dot + s
  for (let j = 0; j < i; j++) {
    const den = dx * ez[j] - dz * ex[j], num = ex[j] * (z[i] - z[j]) - ez[j] * (x[i] - x[j])
    if (Math.abs(den) < 1e-6) { if (num < 0) return false; continue }
    const t = num / den; if (den >= 0) { if (t < b) b = t } else if (t > a) a = t
    if (a > b) return false
  }
  const t = far ? (px * dx + pz * dz > 0 ? b : a) : Math.min(Math.max(dx * (px - x[i]) + dz * (pz - z[i]), a), b)
  OUT.x = x[i] + t * dx; OUT.z = z[i] + t * dz; return true
}
/** -> number of the first line that can't be kept, or m */
function all(m: number, x: Float64Array, z: Float64Array, ex: Float64Array, ez: Float64Array, max: number, px: number, pz: number, far: boolean) {
  const l = px * px + pz * pz; if (far || l > max * max) { const k = max / Math.sqrt(l || 1); OUT.x = px * k; OUT.z = pz * k } else { OUT.x = px; OUT.z = pz }
  for (let i = 0; i < m; i++) if (ex[i] * (z[i] - OUT.z) - ez[i] * (x[i] - OUT.x) > 0) { const kx = OUT.x, kz = OUT.z; if (!on(i, x, z, ex, ez, max, px, pz, far)) { OUT.x = kx; OUT.z = kz; return i } }
  return m
}
/** The speed nearest to (px, pz), at most `max`, that keeps to every line; where that can't be, the one that breaks them least, and never a wall. -> false when it was too tight */
export function solve(px: number, pz: number, max: number) {
  let i = all(n, X, Z, DX, DZ, max, px, pz, false); if (i === n) return true; let worst = 0
  for (; i < n; i++) if (DX[i] * (Z[i] - OUT.z) - DZ[i] * (X[i] - OUT.x) > worst) {
    let m = 0; for (; m < walls; m++) { X2[m] = X[m]; Z2[m] = Z[m]; DX2[m] = DX[m]; DZ2[m] = DZ[m] }
    for (let j = walls; j < i; j++) {
      const det = DX[i] * DZ[j] - DZ[i] * DX[j]; let x: number, z: number
      if (Math.abs(det) < 1e-6) { if (DX[i] * DX[j] + DZ[i] * DZ[j] > 0) continue; x = (X[i] + X[j]) / 2; z = (Z[i] + Z[j]) / 2 } else { const t = (DX[j] * (Z[i] - Z[j]) - DZ[j] * (X[i] - X[j])) / det; x = X[i] + t * DX[i]; z = Z[i] + t * DZ[i] }
      let ax = DX[j] - DX[i], az = DZ[j] - DZ[i]; const l = Math.sqrt(ax * ax + az * az) || 1; ax /= l; az /= l; X2[m] = x; Z2[m] = z; DX2[m] = ax; DZ2[m] = az; m++
    }
    const kx = OUT.x, kz = OUT.z; if (all(m, X2, Z2, DX2, DZ2, max, -DZ[i], DX[i], true) < m) { OUT.x = kx; OUT.z = kz }
    worst = DX[i] * (Z[i] - OUT.z) - DZ[i] * (X[i] - OUT.x)
  }
  return false
}
/** Who is near whom: squares of CELL metres round the camera, everyone sorted by square, so that a look at a row of three squares is one run through the arrays. */
export const CELL = 5, SIDE = 208
export class Crowd {
  /** where square c starts; it ends where the next one starts */ start = new Int32Array(SIDE * SIDE + 1); x: Float32Array; z: Float32Array; vx: Float32Array; vz: Float32Array; r: Float32Array; id: Int32Array; private cell: Int32Array; private ox = 0; private oz = 0
  constructor(most: number) { const f = () => new Float32Array(most); this.x = f(); this.z = f(); this.vx = f(); this.vz = f(); this.r = f(); this.id = new Int32Array(most); this.cell = new Int32Array(most) }
  /** square of a place, always inside so that its eight neighbours exist */
  of(x: number, z: number) { const i = Math.min(Math.max((x - this.ox) / CELL | 0, 1), SIDE - 2), j = Math.min(Math.max((z - this.oz) / CELL | 0, 1), SIDE - 2); return j * SIDE + i }
  sort(cx: number, cz: number, top: number, live: Uint8Array, x: Float32Array, z: Float32Array, vx: Float32Array, vz: Float32Array, r: Float32Array) {
    this.ox = cx - SIDE * CELL / 2; this.oz = cz - SIDE * CELL / 2; const s = this.start.fill(0), c = this.cell
    for (let i = 0; i < top; i++) if (live[i]) s[c[i] = this.of(x[i], z[i])]++
    for (let i = 1; i <= SIDE * SIDE; i++) s[i] += s[i - 1]
    for (let i = top - 1; i >= 0; i--) if (live[i]) { const k = --s[c[i]]; this.x[k] = x[i]; this.z[k] = z[i]; this.vx[k] = vx[i]; this.vz[k] = vz[i]; this.r[k] = r[i]; this.id[k] = i }
  }
}
