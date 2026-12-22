/** The time-of-day panel: writes day.hour and day.speed, and keeps ?hour= in the address. Markup and looks are in dom.ts. */
import { day } from '../../core/day'

const PLAY = 24 / 180 // city hours per real second: a whole day in 3 minutes

export function timePanel(root: HTMLElement, canvas: HTMLElement, still: MediaQueryList) {
  const play = root.querySelector<HTMLButtonElement>('.play')!, label = root.querySelector('.clock')!, slider = root.querySelector<HTMLInputElement>('.time input')!
  let left = 0 // hours still to glide
  let held = false // the slider is leading, so don't move it
  let shown = -1, playing: boolean | null = null, dirty = false, written = 0

  const pause = () => { day.speed = 0; dirty = true }
  const toggle = () => { day.speed = day.speed ? 0 : PLAY; dirty = true }
  play.addEventListener('click', toggle)
  slider.addEventListener('pointerdown', pause)
  slider.addEventListener('input', () => { pause(); held = true; left = +slider.value / 60 - day.hour })
  // a focused input stops the flying keys, so hand them back after a drag; keyboard users keep their focus
  slider.addEventListener('pointerup', () => canvas.focus({ preventScroll: true }))

  return {
    key(code: string) {
      if (code === 'KeyT') toggle()
      else if (code === 'Comma' || code === 'Period') { pause(); held = false; left += code === 'Comma' ? -.5 : .5 }
    },
    update(dt: number) {
      if (left) {
        const d = still.matches || Math.abs(left) < .005 ? left : left * (1 - Math.exp(-15 * dt)) // there in about 0.2 s
        day.hour = (day.hour + d + 24) % 24
        if (!(left -= d)) { held = false; shown = -1 }
      }
      const m = Math.round(day.hour * 60) % 1440
      if (m !== shown) {
        shown = m
        const text = `${Math.floor(m / 60) % 12 || 12}:${String(m % 60).padStart(2, '0')} ${m < 720 ? 'am' : 'pm'}`
        label.textContent = text
        slider.setAttribute('aria-valuetext', text)
        if (!held) slider.value = String(m)
      }
      if (playing !== !!day.speed) {
        playing = !!day.speed
        play.classList.toggle('on', playing)
        play.setAttribute('aria-label', playing ? 'Pause the day' : 'Play the day')
      }
      if (dirty && !left && performance.now() - written >= 1000) {
        written = performance.now(); dirty = !!day.speed
        const rest = location.search.slice(1).split('&').filter(s => s && !s.startsWith('hour='))
        history.replaceState(history.state, '', `?${[...rest, 'hour=' + +day.hour.toFixed(3)].join('&')}${location.hash}`)
      }
    },
  }
}
