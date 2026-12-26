import type { gate } from './gate'
import { streamed } from './tileset'
/** What stands before the city until all of it can be drawn: index.html holds it, so it is there before the first line of script. Nothing is drawn behind it: on Firefox a drawing waits until every shader
 *  asked for before it is built, and the page with it. While only shaders are built, both go on, and the bar moves. */
const KEEP = 'vancouver.shaders', FIRST = 90 // how many shaders there were last time, and on a first visit: the bar has to know the end before all are asked for
const SAY = ['Loading the city', 'Preparing the light and materials', 'Almost there', 'This is taking longer than usual']
export function cover(built: ReturnType<typeof gate>, at: { /** share of the layers that have started */ layers(): number; /** ready but for the last look */ rest(): boolean }) {
  const el = document.querySelector<HTMLElement>('#cover'), bar = el?.querySelector<HTMLElement>('[role=progressbar]'), text = el?.querySelector<HTMLElement>('p'), start = performance.now()
  let was = 0, says = 0; try { was = +(localStorage.getItem(KEEP) ?? 0) } catch { /* private window */ }
  const state = { /** the city can be seen */ lifted: !el, share: 0 }
  const timer = setInterval(() => {
    if (state.lifted) return clearInterval(timer)
    const [here, all] = streamed(), layers = at.layers(), files = layers < 1 ? .5 * layers : all ? here / all : 1, shaders = built.ready() / Math.max(was || FIRST, built.asked)
    // by roughly the time each takes; it never goes back, though more files may be found on the way
    state.share = Math.max(state.share, Math.min(.05 + .1 * layers + .2 * files + .6 * shaders + (at.rest() ? .05 : 0), .99)); show(state.share)
    says = Math.max(says, performance.now() - start > 9e4 ? 3 : layers < 1 || files < 1 ? 0 : shaders < .97 && !at.rest() ? 1 : 2); text!.textContent = SAY[says]
  }, 100)
  const show = (share: number) => { const p = Math.round(share * 100); bar!.setAttribute('aria-valuenow', String(p)); (bar!.firstElementChild as HTMLElement).style.transform = `scaleX(${share})`; el!.querySelector('output')!.textContent = `${p}%` }
  return Object.assign(state, {
    /** Seconds it has stood there. */ since: () => (performance.now() - start) / 1000,
    lift() {
      if (state.lifted || !el) return; state.lifted = true; show(1); try { localStorage.setItem(KEEP, String(built.asked)) } catch { /* private window */ }
      if (navigator.webdriver) return el.remove() // a test's picture must not catch it half gone
      el.classList.add('off'); setTimeout(() => el.remove(), 900)
    },
  })
}
