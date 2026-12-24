/** Small tools to make sounds from nothing. No browser here: they run in a worker (ears.worker.ts) and in Node (tools/sounds.mjs). */
export const RATE = 24000 // samples a second of everything made in advance
export type Wave = Float32Array<ArrayBuffer>
const TAU = 2 * Math.PI
export const wave = (sec: number, f: (t: number, i: number) => number): Wave => { const w = new Float32Array(Math.round(sec * RATE)); for (let i = 0; i < w.length; i++) w[i] = f(i / RATE, i); return w }
/** Repeatable chance: each call gives the next number, 0..1. */
export const dice = (seed: number) => { let s = seed * 2654435761 >>> 0 || 1; return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296 } }
export const noise = (sec: number, seed: number) => { const r = dice(seed); return wave(sec, () => r() * 2 - 1) }
/** Up within `a` s, then falling to 1/e every `d` s. */
export const ping = (t: number, a: number, d: number) => t < 0 ? 0 : t < a ? t / a : Math.exp((a - t) / d)
/** On from 0 to `len`, with soft edges. */
export const gate = (t: number, len: number, up = .005, down = up) => t < 0 || t > len ? 0 : Math.min(1, t / up, (len - t) / down)
export const mix = (a: number, b: number, k: number) => a + (b - a) * Math.min(Math.max(k, 0), 1)
/** A tone whose pitch may move: `hz(t)`, `amp(t)`, and the strength of each harmonic (1st, 2nd ...). */
export const tone = (sec: number, hz: number | ((t: number) => number), amp: (t: number) => number, harmonics: number[] = [1], phase = 0): Wave => {
  const turn = harmonics.map((_, h) => Math.PI * h * (h + 1) / harmonics.length); let p = phase // turned against each other (Schroeder's rule), or they would all peak at once
  return wave(sec, t => { const f = typeof hz === 'number' ? hz : hz(t); p += f / RATE; const a = amp(t); if (!a) return 0; let s = 0; for (let h = 0; h < harmonics.length && f * (h + 1) < RATE * .48; h++) s += harmonics[h] * Math.sin(TAU * p * (h + 1) - turn[h]); return s * a })
}
/** n harmonics, each so many dB weaker than the one before. */
export const falling = (n: number, dB: number) => Array.from({ length: n }, (_, h) => 10 ** (-dB * h / 20))
/** Strength of each harmonic under some resonances [Hz, width in Hz, strength], for a tone of about f Hz. */
export const shaped = (n: number, f: number, peaks: [number, number, number][], floor = .02) => Array.from({ length: n }, (_, h) => floor + peaks.reduce((s, [c, w, a]) => s + a / (1 + (((h + 1) * f - c) / w) ** 2), 0))
/** Two-pole filter; `fc` may move. Changes x itself. */
export function filter(x: Wave, kind: 'low' | 'high' | 'band', fc: number | ((t: number) => number), q = .7): Wave {
  let a = 0, b = 0; for (let i = 0; i < x.length; i++) {
    const g = Math.tan(Math.PI * Math.min(typeof fc === 'number' ? fc : fc(i / RATE), RATE * .47) / RATE), k = 1 / q, d = 1 / (1 + g * (g + k)), v = (a + g * (x[i] - b)) * d, l = b + g * v
    x[i] = kind === 'low' ? l : kind === 'band' ? v * k : x[i] - k * v - l; a = 2 * v - a; b = 2 * l - b
  } return x
}
export const times = (x: Wave, f: number | ((t: number) => number)) => { for (let i = 0; i < x.length; i++) x[i] *= typeof f === 'number' ? f : f(i / RATE); return x }
/** Several waves on one time line: [starts at, how loud, wave]. */
export const layer = (sec: number, ...parts: [number, number, Wave][]) => { const o = new Float32Array(Math.round(sec * RATE)); for (const [at, k, w] of parts) { const s = Math.round(at * RATE); for (let i = Math.max(0, -s); i < w.length && s + i < o.length; i++) o[s + i] += k * w[i] } return o }
/** Struck things: [Hz, seconds to 1/e, strength] each. */
export const struck = (sec: number, modes: [number, number, number][], attack = .0004) => { const o = new Float32Array(Math.round(sec * RATE)); for (const [f, d, a] of modes) if (f < RATE * .48) for (let i = 0; i < o.length; i++) { const t = i / RATE; o[i] += a * Math.sin(TAU * f * t) * ping(t, attack, d) } return o as Wave }
/** Its end runs into its beginning over `over` seconds, so that it can go round without a seam; that much shorter. */
export const looped = (x: Wave, over = .5) => { const n = Math.round(over * RATE), o = x.slice(0, x.length - n); for (let i = 0; i < n; i++) { const k = i / n; o[i] = x[i] * Math.sqrt(k) + x[x.length - n + i] * Math.sqrt(1 - k) } return o }
/** Loudest 50 ms, as root mean square. */
export const loudest = (x: Wave) => { const n = Math.min(Math.round(.05 * RATE), x.length); let s = 0, top = 0; for (let i = 0; i < x.length; i++) { s += x[i] ** 2; if (i >= n) s -= x[i - n] ** 2; if (s > top) top = s } return Math.sqrt(top / n) }
/** The same loudness for all: loudest 50 ms = LEVEL, no sample above 1. Starts and ends at nothing unless it goes round. */
export const LEVEL = .1
export const evened = (x: Wave, round = false) => {
  let mean = 0; for (const v of x) mean += v; mean /= x.length; for (let i = 0; i < x.length; i++) x[i] -= mean
  const k = LEVEL / (loudest(x) || 1), n = round ? 0 : Math.min(48, x.length >> 2); for (let i = 0; i < x.length; i++) { const v = x[i] * k; x[i] = Math.abs(v) < .7 ? v : Math.sign(v) * (.7 + .3 * Math.tanh((Math.abs(v) - .7) / .3)) }
  for (let i = 0; i < n; i++) { x[i] *= Math.min(1, i / 8); x[x.length - 1 - i] *= i / n } return x
}
