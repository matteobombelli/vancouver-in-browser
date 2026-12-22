import { MeshoptSimplifier } from 'meshoptimizer'
await MeshoptSimplifier.ready; MeshoptSimplifier.useExperimentalFeatures = true
/** Weld, simplify to `error` metres, keep the vertices still used; positions relative to `at`. Per vertex `own` has the `wide` (7 or 12) numbers normal, colour, and its fourth byte or surface and glow, 0..1 or -1..1; nothing is averaged, small loose parts go first. */
export function simplify({ pos, own, index, wide }, error, at = [0, 0, 0]) {
  const seen = new Map(), P = [], A = [], map = new Uint32Array(pos.length / 3)
  for (let i = 0; i < map.length; i++) { const p = [0, 1, 2].map(k => Math.round((pos[i * 3 + k] - at[k]) * 100) / 100), a = own.slice(i * wide, i * wide + wide).map(x => Math.round(x * 255) / 255), key = p.join() + a.join(); let j = seen.get(key); if (j === undefined) { seen.set(key, j = P.length / 3); P.push(...p); A.push(...a) } map[i] = j }
  const Pf = new Float32Array(P), Af = new Float32Array(A), weights = Array.from({ length: wide }, (_, i) => i < 3 ? .5 : i < 6 ? 1 : 2)
  const [ix] = MeshoptSimplifier.simplifyWithAttributes(Uint32Array.from(index, i => map[i]), Pf, 3, Af, wide, weights, null, 0, error, ['ErrorAbsolute', 'Prune', 'Permissive'])
  const to = new Map(), I = new Uint32Array(ix.length), keep = []
  ix.forEach((v, i) => { let j = to.get(v); if (j === undefined) { to.set(v, j = keep.length); keep.push(v) } I[i] = j })
  const pick = (n, type, f) => { const o = new type(keep.length * n); keep.forEach((v, i) => { for (let k = 0; k < n; k++) o[i * n + k] = f(v, k) }); return o }
  const bytes = at => pick(4, Uint8Array, (v, k) => Math.round(255 * (k < 3 ? Math.min(Math.max(Af[v * wide + at + k], 0), 1) : wide === 7 ? Af[v * 7 + 6] : 1)))
  return { I, pos: pick(3, Float32Array, (v, k) => Pf[v * 3 + k]), nor: pick(3, Int8Array, (v, k) => Math.round(Af[v * wide + k] * 127)), col: bytes(3), surf: wide === 12 && bytes(6), glow: wide === 12 && bytes(9), was: index.length / 3 }
}
