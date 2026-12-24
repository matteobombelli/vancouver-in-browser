import { type IUniform, Vector2 } from 'three'
/** The weather, one state for everybody: sky, light, ground, vehicles, people, birds, sound. Read `weather.now` or put `weather.u` into a material; only set() changes it. No request goes out for it: it is chosen, or runs by itself ('changing').
 *  It moves slowly from one state to the next; what lies on the ground follows what falls: streets get wet within a minute or two and dry over ten. */
export interface State {
  /** how much of the sky is covered */ cloud: number; /** 1 = 10 mm an hour, a downpour; ordinary Vancouver rain is .1 to .3 */ rain: number; /** 1 = 3 cm an hour */ snow: number
  /** metres one can see (haze included) */ sight: number; /** m/s at 10 m above ground */ wind: number; /** degrees it blows FROM, clockwise from north; rain comes with the south-east wind here */ from: number; /** degrees C */ warm: number
}
const s = (cloud: number, rain: number, snow: number, sight: number, wind: number, from: number, warm: number): State => ({ cloud, rain, snow, sight, wind, from, warm })
/** 'fair' is the city as it looked before there was weather, and what one sees first. */
export const KINDS = { clear: s(.05, 0, 0, 60e3, 2, 290, 19), fair: s(.35, 0, 0, 45e3, 3, 280, 17), overcast: s(1, 0, 0, 20e3, 3, 130, 13), drizzle: s(1, .06, 0, 9e3, 3, 120, 11), rain: s(1, .25, 0, 6e3, 5, 120, 10), downpour: s(1, 1, 0, 2500, 9, 130, 9), fog: s(.6, 0, 0, 180, .5, 270, 7), snow: s(1, 0, .4, 1500, 2, 60, -1) } as const
export type Kind = keyof typeof KINDS
/** 'changing': what comes after what, and for how many minutes. */
const NEXT: Record<Kind, [Kind, number][]> = { clear: [['fair', 1]], fair: [['clear', 1], ['overcast', 2]], overcast: [['fair', 1], ['drizzle', 2]], drizzle: [['rain', 2], ['overcast', 1]], rain: [['drizzle', 2], ['downpour', 1], ['overcast', 1]], downpour: [['rain', 1]], fog: [['fair', 1]], snow: [['overcast', 1]] }
const f = (value: number): IUniform<number> => ({ value }), asked = typeof location === 'undefined' ? null : new URLSearchParams(location.search).get('weather')
export const weather = {
  now: { ...KINDS.fair } as State, kind: 'fair' as Kind, changing: asked === 'changing', /** 0..1: the ground is wet; snow lies */ wet: 0, lying: 0,
  /** uWet, uLying as above; uRain, uSnow, uCloud as in State; uWind = metres a second towards world x, z */
  u: { uWet: f(0), uLying: f(0), uRain: f(0), uSnow: f(0), uCloud: f(.35), uWind: { value: new Vector2() } },
  /** at once: as if it had been like this for an hour */ set(kind: Kind, atOnce = false) { this.kind = kind; if (atOnce) { Object.assign(this.now, KINDS[kind]); this.wet = Math.min(1, this.now.rain * 12); this.lying = this.now.snow > 0 ? .8 : 0; this.show() } },
  show() { const n = this.now, u = this.u, a = (n.from + 180) * Math.PI / 180; u.uWet.value = this.wet; u.uLying.value = this.lying; u.uRain.value = n.rain; u.uSnow.value = n.snow; u.uCloud.value = n.cloud; u.uWind.value.set(Math.sin(a) * n.wind, -Math.cos(a) * n.wind) },
  /** main.ts calls it once a frame, before the layers. */
  update(dt: number) {
    dt = Math.min(dt, .25); const to = KINDS[this.kind], n = this.now
    if (this.changing && (left -= dt) < 0) { left = 150 + Math.random() * 240; const o = NEXT[this.kind]; let r = Math.random() * o.reduce((a, b) => a + b[1], 0); this.set((o.find(b => (r -= b[1]) < 0) ?? o[0])[0]) }
    const k = 1 - Math.exp(-dt / 12); for (const i of ['cloud', 'wind', 'from', 'warm'] as const) n[i] += (to[i] - n[i]) * k
    n.sight *= Math.exp(Math.log(to.sight / n.sight) * k); const falls = 1 - Math.exp(-dt / 8), ready = Math.max(0, Math.min(1, (n.cloud - .7) * 5)) // nothing falls from a blue sky
    n.rain += (to.rain * ready - n.rain) * falls; n.snow += (to.snow * ready - n.snow) * falls
    this.wet += (Math.min(1, n.rain * 12 + this.lying * .3) - this.wet) * (1 - Math.exp(-dt / (n.rain * 12 > this.wet ? 40 : 240))); this.lying = Math.max(0, Math.min(1, this.lying + dt * (n.snow / 90 - (n.warm > 1 ? .004 + n.rain * .02 : 0)))); this.show()
  },
}
let left = 60
if (asked && asked in KINDS) weather.set(asked as Kind, true)
else weather.show()
