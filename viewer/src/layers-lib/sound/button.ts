/** Sound on and off and how loud: one pill above "Credits"; its slider comes out under the pointer or with the keyboard. Remembered from one visit to the next. */
const CSS = `
.hud .sound{position:absolute;right:max(16px,env(safe-area-inset-right));bottom:calc(max(16px,env(safe-area-inset-bottom)) + 32px);height:40px;box-sizing:border-box;display:flex;align-items:center;padding:0 4px;pointer-events:auto}
.hud .sound button{flex:none;width:32px;height:32px;padding:0;border-radius:8px;display:grid;place-items:center}
.hud .sound button:hover{background:rgba(48,62,76,.85)}
.hud .sound svg{width:18px;height:18px;fill:currentColor;stroke:currentColor;stroke-width:1.6;stroke-linecap:round}
.hud .sound .waves,.hud .sound .cross{fill:none}
.hud .sound button[aria-pressed=true] .cross,.hud .sound button[aria-pressed=false] .waves{display:none}
.hud .sound input{width:0;opacity:0;height:32px;margin:0;appearance:none;background:none;cursor:pointer;border-radius:6px;transition:width .15s,opacity .15s}
.hud .sound:hover input,.hud .sound:focus-within input{width:104px;opacity:1;margin:0 8px 0 4px}
.hud .sound input::-webkit-slider-runnable-track{height:4px;border-radius:2px;background:rgba(255,255,255,.55)}
.hud .sound input::-webkit-slider-thumb{appearance:none;width:16px;height:16px;margin-top:-6px;border-radius:50%;background:#fff;border:2px solid #111a22;box-shadow:0 0 0 1px #fff}
.hud .sound input::-moz-range-track{height:4px;border-radius:2px;background:rgba(255,255,255,.55)}
.hud .sound input::-moz-range-thumb{width:12px;height:12px;border-radius:50%;background:#fff;border:2px solid #111a22}
@media(pointer:coarse){.hud .sound input{display:none}}
@media(prefers-reduced-motion:reduce){.hud .sound input{transition:none}}
`
/** `on` is called with the loudness, 0 = off, at once and with every change. */
export function button(hud: Element, canvas: HTMLElement, on: (loud: number) => void) {
  let kept: string | null = null; try { kept = localStorage.getItem('loudness') ?? (localStorage.getItem('sound')?.startsWith('-') ? '-.4' : null) /* the older one, of the days when everything was far louder: only its off still counts */ } catch { /* private window */ }
  let loud = Math.min(Math.abs(parseFloat(kept ?? '.4')) || .4, 1), off = !!kept?.startsWith('-')
  const css = document.createElement('style'); css.textContent = CSS; document.head.append(css)
  const box = document.createElement('div'); box.className = 'pill sound'; box.role = 'group'; box.ariaLabel = 'Sound'
  box.innerHTML = '<button type="button" aria-label="Sound" title="Sound (M)"><svg viewBox="0 0 18 18" aria-hidden="true"><path d="M2 7h3l4-3.5v11L5 11H2z"/><path class="waves" d="M11.8 6.4a4 4 0 0 1 0 5.2M14 4.2a7 7 0 0 1 0 9.6"/><path class="cross" d="M12 7l4 4M16 7l-4 4"/></svg></button><input type="range" min="0" max="100" aria-label="Loudness">'
  const b = box.querySelector('button')!, s = box.querySelector('input')!
  const show = () => { b.ariaPressed = String(!off); s.value = String(off ? 0 : Math.round(loud * 100)); try { localStorage.setItem('loudness', (off ? '-' : '') + loud.toFixed(2)) } catch { /* not kept then */ } on(off ? 0 : loud) }
  const turn = () => { off = !off; show() }
  b.addEventListener('click', e => { turn(); if (e.detail) canvas.focus() }) // by pointer: back to flying; by keyboard: stay
  s.addEventListener('input', () => { off = +s.value === 0; if (!off) loud = +s.value / 100; show() }); s.addEventListener('pointerup', () => canvas.focus())
  addEventListener('keydown', e => { if (e.code === 'KeyM' && !e.metaKey && !e.ctrlKey && !e.altKey && !e.repeat) turn() })
  hud.append(box); show()
}
