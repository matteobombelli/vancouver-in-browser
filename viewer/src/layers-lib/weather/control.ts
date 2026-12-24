import { KINDS, weather, type Kind } from '../../core/weather'
/** The weather button beside the time of day and its list. Mouse, touch and keyboard (R opens it, arrows move, Escape closes). The choice is kept for the next visit; ?weather= in the address wins. */
const CHOICES: [Kind | 'changing', string][] = [['clear', 'Clear'], ['fair', 'Fair'], ['overcast', 'Overcast'], ['drizzle', 'Drizzle'], ['rain', 'Rain'], ['downpour', 'Heavy rain'], ['fog', 'Fog'], ['snow', 'Snow'], ['changing', 'Changing by itself']]
const CLOUD = '<path d="M6 13h8.5a3 3 0 0 0 .4-6A4.6 4.6 0 0 0 6 6.3 3.4 3.4 0 0 0 6 13z"/>', SUN = (x: number, y: number, r: number) => `<circle cx="${x}" cy="${y}" r="${r}"/><path d="${[0, 1, 2, 3, 4, 5, 6, 7].map(i => { const c = Math.cos(i * Math.PI / 4), s = Math.sin(i * Math.PI / 4), p = (k: number) => `${(x + c * k).toFixed(1)} ${(y + s * k).toFixed(1)}`; return `M${p(r + 1.6)}L${p(r + 3.4)}` }).join('')}"/>`
const ICONS: Record<Kind, string> = {
  clear: SUN(10, 10, 3.4), fair: `<path d="M7 3.6V2M3.6 5L2.4 3.9M3 8.3H1.4M10.8 4.6l1.1-1.2M4.3 9.7a3 3 0 1 1 5.4-3"/><path d="M8 16.5h7a2.6 2.6 0 0 0 .3-5.2 3.9 3.9 0 0 0-7.4-.6A2.9 2.9 0 0 0 8 16.5z"/>`, overcast: `<g transform="translate(0 1.5)">${CLOUD}</g>`,
  drizzle: CLOUD + '<path d="M8 15.5v1M12 15.5v1"/>', rain: CLOUD + '<path d="M7.5 15l-1 3M11 15l-1 3M14.5 15l-1 3"/>', downpour: CLOUD + '<path d="M6 15l-1.5 4M9 15l-1.5 4M12 15l-1.5 4M15 15l-1.5 4"/>',
  fog: '<path d="M3 6h14M5 9.5h12M3 13h11M6 16.5h10"/>', snow: CLOUD + '<path d="M7 16v.01M10 18v.01M13 16v.01" stroke-width="2.4"/>',
}
const CSS = `
.hud button.weather{position:absolute;right:calc(max(16px,env(safe-area-inset-right)) + 484px);top:max(16px,env(safe-area-inset-top));width:40px;height:40px;padding:0;display:grid;place-items:center}
.hud .weather svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
.hud .weathers{position:absolute;right:calc(max(16px,env(safe-area-inset-right)) + 484px);transform:translateX(calc(50% - 20px));top:calc(max(16px,env(safe-area-inset-top)) + 48px);width:190px;max-height:calc(100% - 200px);overflow:auto;overscroll-behavior:contain;pointer-events:auto;padding:8px;z-index:1}
.hud .weathers button[aria-checked=true]{background:#e9eef2;color:#111a22;text-shadow:none}
.hud .weathers :focus-visible{outline-offset:-2px;box-shadow:none}
@media(max-width:640px){.hud button.weather{right:max(16px,env(safe-area-inset-right));top:calc(max(16px,env(safe-area-inset-top)) + 48px)}.hud .weathers{right:max(16px,env(safe-area-inset-right));transform:none;top:calc(max(16px,env(safe-area-inset-top)) + 96px)}.hud .help{top:calc(max(16px,env(safe-area-inset-top)) + 104px)}}
`
const KEY = 'vancouver weather', stored = () => { try { return localStorage.getItem(KEY) } catch { return null } } // storage can be shut off
function choose(what: string, atOnce = false) { weather.changing = what === 'changing'; if (what in KINDS) weather.set(what as Kind, atOnce) }
{ const last = stored(); if (last && !new URLSearchParams(location.search).has('weather') && CHOICES.some(([k]) => k === last)) choose(last, true) }

/** opened(): called when the list opens, to shut the others. */
export function weatherControl(root: HTMLElement, canvas: HTMLElement, opened: () => void) {
  const style = document.createElement('style'), button = document.createElement('button'), list = document.createElement('div'); style.textContent = CSS; document.head.append(style)
  button.type = 'button'; button.className = 'pill weather'; button.setAttribute('aria-haspopup', 'menu'); button.setAttribute('aria-controls', 'hud-weather')
  list.className = 'pill weathers'; list.id = 'hud-weather'; list.setAttribute('role', 'menu'); list.setAttribute('aria-label', 'Weather')
  const ul = document.createElement('ul'); ul.setAttribute('role', 'none'); list.append(ul)
  const items = CHOICES.map(([kind, name]) => {
    const li = document.createElement('li'), b = document.createElement('button'); li.setAttribute('role', 'none'); b.type = 'button'; b.setAttribute('role', 'menuitemradio'); b.textContent = name
    b.addEventListener('click', () => { choose(kind); try { localStorage.setItem(KEY, kind) } catch {} show(false); canvas.focus() }); li.append(b); ul.append(li); return b
  })
  const now = () => weather.changing ? 'changing' : weather.kind; let shown = ''
  const show = (on: boolean) => { list.hidden = !on; button.setAttribute('aria-expanded', String(on)); if (on) { opened(); items[Math.max(CHOICES.findIndex(([k]) => k === now()), 0)].focus({ preventScroll: true }) } }
  show(false); button.addEventListener('click', () => show(!!list.hidden)); canvas.addEventListener('pointerdown', () => show(false))
  list.addEventListener('keydown', e => { const i = items.indexOf(document.activeElement as HTMLButtonElement), to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: items.length - 1 }[e.key]; if (to !== undefined) { e.preventDefault(); items[(to + items.length) % items.length].focus() } })
  root.querySelector('.time')!.after(button, list)
  return {
    close: () => show(false),
    /** the keys R and Escape */ key(code: string) { if (code === 'KeyR') { root.classList.remove('bare'); show(!!list.hidden); if (list.hidden) canvas.focus() } else if (code === 'Escape' && !list.hidden) { show(false); button.focus() } },
    update() {
      const key = now() + weather.kind; if (key === shown) return; shown = key; const name = (k: string) => CHOICES.find(([q]) => q === k)![1]
      button.innerHTML = `<svg viewBox="0 0 20 20" aria-hidden="true">${ICONS[weather.kind]}</svg>`; button.setAttribute('aria-label', `Weather: ${name(weather.kind)}${weather.changing ? ', changing by itself' : ''}`); button.title = name(weather.kind) + ' (R)'
      items.forEach((b, i) => b.setAttribute('aria-checked', String(CHOICES[i][0] === now())))
    },
  }
}
