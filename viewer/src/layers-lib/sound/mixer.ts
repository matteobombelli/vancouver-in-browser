import { BANDS, Part, RULES, TABLES, TONES } from './machines'
import { CUT, ECHO, EFFORT, FIELDS, GAIN, ID, MACHINE, machine, MACHINES, MORE, PAN, RATE, SEED, SPEED, START, VOICES, WET, WHAT } from './voice'
/** Everything one hears is added up here: in the page inside an audio worklet (worklet.ts), in tests under Node (data/work/life/sound). It knows nothing of the city; the scene says 20 times a second what sounds, how loud and from where, and everything glides there.
 *  Units: 1 = 94 dB at the ear. A slow ear sits behind it, as our own: it opens up in a quiet street and closes in a loud one, by .62 of what the street changes, so that nothing roars and a quiet place stays quiet; then the shrill part is taken back, for this is a background and not a recording; last a limiter that looks 1.3 ms ahead, so nothing ever clips. */
const N = 128, H = N / 2, OWN = 24000 /* the rate of what was made in advance (dsp.ts) */, LEVEL = .1, RING = 1024, SIN = new Float32Array(4097).map((_, i) => Math.sin(i / 4096 * 2 * Math.PI)), HISS = new Float32Array(65536 + N)
{ let s = 1234567; for (let i = 0; i < HISS.length; i++) { s ^= s << 13; s ^= s >>> 17; s ^= s << 5; HISS[i] = (s >>> 0) / 2147483648 - 1 } }
const AIR = new Set((['propeller', 'jet', 'helicopter'] as const).map(m => machine[m] - MACHINE)) // their power falls slowly: what reports them jumps from one phase of a flight to the next
class Slot {
  now = new Float64Array(FIELDS); next = new Float64Array(FIELDS); part = new Part(); wave?: Float32Array; round = false; at = 0; on = false; rule = -1
  gain = 0; pan = 0; cut = 8000; rate = 1; echo = 0; v = 0; slow = 0; l1 = 0; l2 = 0; far = 0; w = 0; last = 0; ring = new Float32Array(RING); turn = 0; beat = 0; knocked = 1; engine = 0; phase = new Float64Array(TONES); s = new Float64Array(TONES); b = new Float64Array(BANDS); z = new Float64Array(BANDS * 2)
}
export class Mixer {
  waves: (Float32Array | undefined)[] = []; tables: (Float32Array | undefined)[] = []; slots = Array.from({ length: VOICES }, () => new Slot()); volume = 0; wide = 20; back = 0; voices = 0; ear = 60; peak = 0
  private loud = .001; private open = 4; private mild = 1; private x = new Float32Array(N); private half = new Float32Array(H); private y = new Float32Array(N); private L = new Float32Array(N); private R = new Float32Array(N); private E = new Float32Array(N); private aheadL = new Float32Array(192); private aheadR = new Float32Array(192); private squeeze = 1; private dullL = 0; private dullR = 0; private vol = 0; private lines = [0, 1, 2, 3].map(() => new Float32Array(16384)); private head = 0; private damp = [0, 0, 0, 0]; private long = [0, 0, 0, 0]; private back4 = [0, 0, 0, 0]; /** where in the noise the next block begins: anywhere, or one would hear it go round */ private lot = 1
  constructor(private rate: number, private names: { table: number[]; round: Set<number> } = { table: [], round: new Set() }) {}
  /** The names of what is made in advance, in its order, and which go round. */ know(names: string[], round: boolean[]) { this.names = { table: TABLES.map(n => names.indexOf(n)), round: new Set(round.flatMap((r, i) => r ? [i] : [])) } }
  add(n: number, w: Float32Array) { this.waves[n] = w; const t = this.names.table.indexOf(n); if (t >= 0) this.tables[t] = w }
  say(all: Float64Array) { for (let i = 0; i < VOICES; i++) this.slots[i].next.set(all.subarray(i * FIELDS, (i + 1) * FIELDS)) }
  /** the next 128 samples, beginning at `time` s */
  fill(outL: Float32Array, outR: Float32Array, time: number) {
    const { L, R, E, rate } = this, dt = N / rate; L.fill(0); R.fill(0); E.fill(0); this.voices = 0
    for (const s of this.slots) this.voice(s, time, dt)
    this.echo(); let e = 0; for (let i = 0; i < N; i++) e += L[i] * L[i] + R[i] * R[i]
    // the ear: quick to close, slow to open
    e /= 2 * N; const k = 1 - Math.exp(-dt / (e > this.loud ? .8 : 3.5)); this.loud += (Math.min(e, .4) - this.loud) * k; const rms = Math.sqrt(this.loud) + 1e-6, want = Math.min(Math.max((.0125 / rms) ** .62, .03), 1.8) /* a street of 56 dB comes out at -38 dBFS with the slider in the middle, a sleeping suburb at -46, an engine beside one at -32 */; this.ear = 94 + 20 * Math.log10(rms)
    const burst = e / (this.loud * 2.5 + 1e-9), mild = burst > 1 ? burst ** -.4 : 1 // what jumps out by more than 4 dB, a door or a call close by, is taken back by 80 % of the rest
    const from = this.open * this.vol * this.mild; this.mild += (mild - this.mild) * (1 - Math.exp(-dt / (mild < this.mild ? .006 : .3))); this.vol += (this.volume - this.vol) * (1 - Math.exp(-dt / .06)); if (this.vol < 1e-4 && !this.volume) this.vol = 0; this.open += (want - this.open) * (1 - Math.exp(-dt / .25)); const to = this.open * this.vol * this.mild
    const { aheadL: A, aheadR: B } = this, soft = 1 - Math.exp(-2 * Math.PI * 2600 / rate); let top = 0, dl = this.dullL, dr = this.dullR; for (let i = 0; i < N; i++) { const g = from + (to - from) * i / N; dl += (L[i] - dl) * soft; dr += (R[i] - dr) * soft; A[64 + i] = (dl + (L[i] - dl) * .5) * g; B[64 + i] = (dr + (R[i] - dr) * .5) * g } this.dullL = dl + 1e-20; this.dullR = dr + 1e-20 // above 2.6 kHz 6 dB less
    for (let i = 0; i < 192; i++) top = Math.max(top, Math.abs(A[i]), Math.abs(B[i]))
    const goal = top > .4 ? .4 / top : 1, start = this.squeeze, end = goal < start ? goal : start + (goal - start) * (1 - Math.exp(-dt / .12)) // it has fallen to what the loudest needs by the 64th sample, and that one leaves only after
    for (let i = 0; i < N; i++) { const g = goal < start ? i < 64 ? start + (end - start) * i / 64 : end : start + (end - start) * i / N, l = A[i] * g, r = B[i] * g; outL[i] = l > .98 ? .98 : l < -.98 ? -.98 : l; outR[i] = r > .98 ? .98 : r < -.98 ? -.98 : r; const p = Math.max(Math.abs(l), Math.abs(r)); if (p > this.peak) this.peak = p }
    A.copyWithin(0, N); B.copyWithin(0, N); this.squeeze = end
  }
  private voice(s: Slot, time: number, dt: number) {
    const { x, y } = this, n = s.next; let c = s.now, leaving = false
    if (n[ID] !== c[ID]) { // the old one leaves within 10 ms, then the new one comes in
      if (s.on && s.gain > 1e-5) leaving = true
      else { c.set(n); s.on = c[ID] !== 0; s.gain = 0; s.pan = c[PAN]; s.cut = c[CUT]; s.rate = c[RATE]; s.echo = c[ECHO]; s.v = s.slow = c[SPEED]; s.l1 = s.l2 = s.far = 0; s.wave = undefined; s.rule = -1; s.round = false; s.ring.fill(0); s.at = -1; s.engine = 0; s.s.fill(0); s.b.fill(0); s.z.fill(0); s.last = 0; s.knocked = 1; s.beat = c[SEED]
        if (!s.on) return
        const what = c[WHAT]; if (what >= MACHINE) { s.rule = what - MACHINE; const p = s.part = new Part(); p.seed = c[SEED]; for (let k = 0; k < TONES; k++) s.phase[k] = (c[SEED] * 7.3 + k * .37) % 1 } else s.round = this.names.round.has(what) } }
    else if (s.on) c = n
    if (!s.on) return
    if (s.rule < 0) { // made in advance
      s.wave ??= this.waves[c[WHAT]]; if (!s.wave) return
      const w = s.wave, len = w.length, step = OWN / this.rate; let from = 0
      if (s.at < 0) { const d = (c[START] - time) * this.rate; if (d >= N) return; if (s.round) s.at = c[SEED] * len; else if (d < 0) s.at = -d > .15 * this.rate ? len : 0 /* a little late is better than without its beginning, much too late not at all */; else { from = Math.ceil(d); s.at = 0 } s.gain = leaving ? s.gain : c[GAIN] }
      if (s.at >= len) { s.gain = 0; s.l1 = s.l2 = 0; return }
      s.rate += (c[RATE] - s.rate) * (1 - Math.exp(-dt / .06)); const go = step * s.rate; let p = s.at; for (let i = 0; i < from; i++) x[i] = 0
      for (let i = from; i < N; i++) {
        const j = Math.floor(p), f = p - j; let a, b, d, e; if (j > 0 && j + 2 < len) { a = w[j - 1]; b = w[j]; d = w[j + 1]; e = w[j + 2] } else if (s.round) { a = w[(j + len - 1) % len]; b = w[j % len]; d = w[(j + 1) % len]; e = w[(j + 2) % len] } else { a = w[j - 1] ?? 0; b = w[j] ?? 0; d = w[j + 1] ?? 0; e = w[j + 2] ?? 0 }
        const m = (d - a) * .5, q = (e - b) * .5, u = b - d; x[i] = (((2 * u + m + q) * f - 3 * u - 2 * m - q) * f + m) * f + b; p += go
      }
      for (let i = from; i < N; i++) x[i] *= 1 / LEVEL
      if (s.round) p %= len; s.at = p
    } else this.machine(s, c, dt)
    this.voices++
    // on its way to the ear: air and walls take the high notes, one ear hears it later and duller
    const g0 = s.gain, g1 = leaving ? 0 : c[GAIN], soft = leaving ? .0035 : .03, k = 1 - Math.exp(-dt / soft), g = Math.abs(g1 - g0) < 1e-7 ? g1 : g0 + (g1 - g0) * k; s.gain = leaving && g < 2e-5 ? 0 : g; s.cut += (c[CUT] - s.cut) * (1 - Math.exp(-dt / .05)); s.echo += (c[ECHO] - s.echo) * k
    const a = Math.exp(-2 * Math.PI * Math.min(s.cut, 20000) / this.rate), b = 1 - a; let l1 = s.l1, l2 = s.l2; for (let i = 0; i < N; i++) { l1 = b * x[i] + a * l1; l2 = b * l1 + a * l2; y[i] = l2 * (g0 + (g - g0) * i / N) } s.l1 = l1 + 1e-20; s.l2 = l2 + 1e-20
    const { L, R, E } = this, ring = s.ring, around = c[PAN] === 2; let w = s.w
    if (around) { for (let i = 0; i < N; i++) { ring[w] = y[i]; L[i] += y[i] * .8; R[i] += ring[w - 797 & RING - 1] * .8; w = w + 1 & RING - 1 } }
    else { // -1..1
      const p0 = s.pan === 2 ? 0 : s.pan, p1 = p0 + (c[PAN] - p0) * (1 - Math.exp(-dt / .05)), q = Math.abs(p1), near = Math.sqrt(.5 + .4 * q), away = Math.sqrt(.5 - .4 * q), late = q * 30, dull = 1 - .75 * q; s.pan = p1; let far = s.far; const N0 = p1 < 0 ? L : R, F0 = p1 < 0 ? R : L, l0 = Math.min(Math.abs(p0) * 30, 31)
      for (let i = 0; i < N; i++) { ring[w] = y[i]; const d = l0 + (late - l0) * i / N, j = Math.floor(d), f = d - j, v = ring[w - j & RING - 1] * (1 - f) + ring[w - j - 1 & RING - 1] * f; far += (v - far) * dull; N0[i] += y[i] * near; F0[i] += far * away; w = w + 1 & RING - 1 } s.far = far + 1e-20
    }
    s.w = w; if (s.echo > .001) for (let i = 0; i < N; i++) E[i] += y[i] * s.echo
  }
  /** Half as many samples as are needed, and those between by halves: nothing a machine makes lies above 6 kHz or so, and it is by far the most work here. */
  private machine(s: Slot, c: Float64Array, dt: number) {
    const x = this.half, p = s.part, rate = this.rate / 2; s.v += (c[SPEED] - s.v) * (1 - Math.exp(-dt / .14)); s.slow += (s.v - s.slow) * (1 - Math.exp(-dt / .3)); p.v = Math.max(s.v, 0); p.a = p.t > .5 ? (s.v - s.slow) / .3 : 0; p.effort = p.t ? p.effort + (c[EFFORT] - p.effort) * (1 - Math.exp(-dt / (c[EFFORT] > p.effort ? .4 : AIR.has(s.rule) ? 8 : .4))) : c[EFFORT]; p.wet = c[WET]; p.more = c[MORE]; p.t += dt; s.rate += (c[RATE] - s.rate) * (1 - Math.exp(-dt / .08))
    p.n = 0; p.engine = 0; p.knock = 0; p.b.fill(0); RULES[MACHINES[s.rule]](p, dt); x.fill(0); const quiet = Math.max(3e-5, Math.sqrt(this.loud) * .004) / Math.max(c[GAIN], 1e-9) /* 48 dB under all that is heard: left out */, up = Math.min(p.t / .02, 1)
    const t = this.tables[p.table]; if (t && (p.engine > quiet || s.engine > quiet)) { let u = s.turn; const go = p.turn * s.rate / rate, a = s.engine, d = (p.engine * up - a) / H; for (let i = 0; i < H; i++) { const q = u * 2048, j = q | 0, f = q - j; x[i] += (t[j] * (1 - f) + t[j + 1 & 2047] * f) * (a + d * i); u += go; if (u >= 1) u -= 1 } s.turn = u } s.engine = p.engine * up
    for (let k = 0; k < TONES; k++) { let to = k < p.n ? p.s[k] * 1.4142 * up : 0; const f = Math.abs(p.f[k]) * s.rate; if (f > rate * .42) to = 0; const a = s.s[k]; s.s[k] = to; if (a < quiet && to < quiet) continue; let u = s.phase[k]; const go = f / rate, d = (to - a) / H; for (let i = 0; i < H; i++) { const q = u * 4096, j = q | 0; x[i] += (SIN[j] + (SIN[j + 1] - SIN[j]) * (q - j)) * (a + d * i); u += go; if (u >= 1) u -= 1 } s.phase[k] = u }
    for (let k = 0; k < BANDS; k++) {
      const q = p.q[k], fc = Math.min(Math.max(p.fc[k] * s.rate, 20), rate * .4), g = Math.tan(Math.PI * fc / rate), r = 1 / q, d = 1 / (1 + g * (g + r)), lift = Math.sqrt(3 * rate / (Math.PI * fc * r)) * r, to = p.b[k] * up * lift, a = s.b[k]; s.b[k] = to; if (a < quiet * lift && to < quiet * lift) continue // white noise through a band keeps pi/2 * width of its power
      let z0 = s.z[2 * k], z1 = s.z[2 * k + 1]; const j = this.lot = Math.imul(this.lot, 1664525) + 1013904223 & 65535; const m = (to - a) / H
      if (k === 0 && p.knock > 0) { const go = p.knock * s.rate / rate, die = Math.exp(-1 / (p.ring * rate)), loud = Math.min(1 / Math.sqrt(Math.min(p.knock * p.knocks.length * p.ring, 1)), 5); let u = s.beat, e = s.knocked; for (let i = 0; i < H; i++) { const was = u; u += go; for (const at of p.knocks) if (was <= at && u > at) e = 1; if (u >= 1) u -= 1; e *= die; const v = (z0 + g * (HISS[j + i] * e * loud * (a + m * i) - z1)) * d; const l = z1 + g * v; z0 = 2 * v - z0; z1 = 2 * l - z1; x[i] += v } s.beat = u; s.knocked = e }
      else for (let i = 0; i < H; i++) { const v = (z0 + g * (HISS[j + i] * (a + m * i) - z1)) * d, l = z1 + g * v; z0 = 2 * v - z0; z1 = 2 * l - z1; x[i] += v }
      s.z[2 * k] = z0 + 1e-20; s.z[2 * k + 1] = z1 + 1e-20
    }
    const y = this.x; let last = s.last; for (let i = 0; i < H; i++) { const v = x[i]; y[2 * i] = (last + v) * .5; y[2 * i + 1] = v; last = v } s.last = last
  }
  /** Between two rows of fronts: four ways to and fro, each longer than the one before, fed into each other. */
  private echo() {
    const { E, L, R, lines, damp, long } = this, h0 = this.head, most = Math.min(this.back, .72), way = this.rate / 340, o = this.back4
    for (let k = 0; k < 4; k++) { const want = Math.min(this.wide * [1, 1.62, 2.31, 3.17][k] * way, 16000); long[k] = long[k] ? long[k] + Math.min(Math.max(want - long[k], -1), 1) : want }
    for (let i = 0; i < N; i++) { const h = h0 + i & 16383; for (let k = 0; k < 4; k++) { const v = lines[k][h - (long[k] | 0) & 16383]; damp[k] += (v - damp[k]) * .3; o[k] = damp[k] } const sum = (o[0] + o[1] + o[2] + o[3]) * .5, e = E[i]; for (let k = 0; k < 4; k++) lines[k][h] = e + (o[k] - sum) * most + 1e-20; L[i] += (o[0] + o[2]) * most * .8; R[i] += (o[1] + o[3]) * most * .8 }
    this.head = h0 + N & 16383
  }
}
