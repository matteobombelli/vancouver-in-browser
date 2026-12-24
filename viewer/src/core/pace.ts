/** What the moving city goes by: the signals' clock and how busy each hour is. No three.js here, so that a worker can use it. */
export const CYCLE = 60 // s; furniture's lenses (layers-lib/things/kit.ts, lensLight) and pipeline/furniture/extras.py use the same
/** What a signal shows at `now` (day.u.uDayTime, s): `offset` of the junction in s, which `axis` of `axes` the approach belongs to. The same sums as lensLight: change both or neither. */
export function signal(now: number, offset: number, axis: number, axes: number): { light: 'green' | 'amber' | 'red'; /** people beside this traffic may start to cross */ walk: boolean; /** s until this light changes */ left: number } {
  const slot = CYCLE / axes, t = (((now + offset - axis * slot) % CYCLE) + CYCLE) % CYCLE
  return t < slot - 5 ? { light: 'green', walk: t < slot - 12, left: slot - 5 - t } : t < slot - 2 ? { light: 'amber', walk: false, left: slot - 2 - t } : { light: 'red', walk: false, left: CYCLE - t }
}
/** Share of the busiest hour, at 0, 1, ... 23 h. Weekday, roughly as counts in the city go; invented where nothing is published. */
const HOURS = {
  traffic: [.1, .06, .05, .05, .08, .2, .48, .8, .95, .8, .74, .78, .82, .82, .88, .97, 1, 1, .85, .65, .52, .42, .3, .18],
  bus: [.25, .1, .06, .06, .12, .45, .8, 1, 1, .8, .7, .7, .7, .75, .9, 1, 1, 1, .85, .65, .55, .5, .45, .35],
  bike: [.03, .02, .01, .01, .03, .12, .4, .85, 1, .6, .5, .55, .65, .65, .65, .8, 1, 1, .75, .5, .3, .18, .1, .05],
  /** shopping streets and downtown */ walk: [.12, .08, .05, .03, .03, .06, .18, .42, .62, .6, .7, .85, 1, .98, .9, .92, .98, 1, .9, .75, .6, .5, .35, .2],
  /** parks, beaches, the seawall */ leisure: [.02, .01, .01, .01, .02, .08, .25, .42, .5, .58, .7, .8, .85, .9, .95, 1, .98, .95, .85, .6, .3, .14, .07, .04],
  /** bars and restaurants */ evening: [.6, .4, .15, .03, .02, .02, .05, .15, .2, .2, .25, .5, .8, .65, .4, .4, .5, .75, .95, 1, .98, .95, .85, .72],
} as const
export type Rhythm = keyof typeof HOURS
export const busy = (what: Rhythm, hour: number) => { const h = HOURS[what], i = Math.floor(hour) % 24, f = hour - Math.floor(hour); return h[i] * (1 - f) + h[(i + 1) % 24] * f }
