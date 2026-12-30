import type { WebGLRenderer } from 'three'
/** How far detail reaches, as a share of the usual distance. Every range in tileset.ts follows it, and so do the layers that read it. */
export const quality = { range: 1, /** 0: the dearest of the finer things are left out (bloom, sun shafts, motion blur) */ look: 1 }
const asked = typeof location === 'undefined' ? null : new URLSearchParams(location.search)
/** The finer things of the picture: haze in fair weather, grading, bloom, sun shafts, sharpening, motion blur. ?look=off: as it was without all of them. */
export const fancy = asked?.get('look') !== 'off'
const KEY = 'vancouver blur', kept = () => { try { return localStorage.getItem(KEY) } catch { return null } } // storage can be shut off
/** Motion blur: what the address says (?blur=off), else what the visitor chose last (layers-lib/hud), else on, unless the system asks for less motion. */
export const blur = {
  on: fancy && (asked?.has('blur') ? asked.get('blur') !== 'off' : kept() ? kept() === 'on' : typeof matchMedia !== 'undefined' && !matchMedia('(prefers-reduced-motion: reduce)').matches),
  choose(on: boolean) { this.on = on; try { localStorage.setItem(KEY, on ? 'on' : 'off') } catch { /* then only for now */ } },
}
/** Keeps 60 pictures a second: call it with the time each took. Too slow for a second: one step down, first the finer things go, then sharpness, then range. Smooth for 15 s: one step back up;
 *  a step that proves too much is not tried again until the window changes size, so it can never swing to and fro. */
export function pacer(renderer: WebGLRenderer) {
  const steps: [sharp: number, range: number, look: number][] = [[Math.min(devicePixelRatio, 2), 1, 1]]; for (let r = Math.min(devicePixelRatio, 2); r > 1; r -= .25) steps.push([r, 1, 0])
  steps.push([1, 1, 0], [1, .8, 0], [1, .65, 0], [1, .5, 0], [.85, .5, 0], [.7, .5, 0]); if (devicePixelRatio < 1) steps[0][0] = 1
  let at = 0, best = 0, tried = 1e9, since = 0, last: number[] = []
  const set = (i: number) => { at = i; since = 0; last = []; const [sharp, range, finer] = steps[i]; quality.range = range; quality.look = finer; if (renderer.getPixelRatio() !== sharp) renderer.setPixelRatio(sharp) }
  addEventListener('resize', () => { best = 0; since = 0; last = [] }); set(0)
  return (ms: number) => {
    if (ms > 250) { last = []; return } // the page was hidden
    since += ms; tried += ms; last.push(ms); if (last.length < 50) return
    const usual = last.sort((a, b) => a - b)[30]; last = [] // the odd slow frame, when a tile arrives, does not count
    if (usual > 18.5 && since > 1000 && at < steps.length - 1) { if (tried < 8000) best = at + 1; set(at + 1) } else if (usual < 17.5 && since > 15000 && at > best) { set(at - 1); tried = 0 }
  }
}
