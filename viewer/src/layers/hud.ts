import type { LayerFactory } from '../core/types'
import { toWorld } from '../core/types'
import { blur, fancy } from '../core/quality'
import { walker } from '../core/solid'
import { GROUPS } from '../layers-lib/hud/destinations'
import { build } from '../layers-lib/hud/dom'
import { flight } from '../layers-lib/hud/flight'
import { places } from '../layers-lib/hud/places'
import { timePanel } from '../layers-lib/hud/time'
import { weatherControl } from '../layers-lib/weather/control'

const HIGH = 250 // above this height over the ground only the neighbourhood is named

const make: LayerFactory = ctx => {
  const { camera: cam, canvas } = ctx
  const el = build(ctx.ui, matchMedia('(pointer: coarse)').matches)
  const still = matchMedia('(prefers-reduced-motion: reduce)')
  const time = timePanel(el.root, canvas, still)
  const sky = weatherControl(el.root, canvas, () => { showList(false); showCredits(false); help(0) })
  const names = places(`${import.meta.env.BASE_URL}tiles/places/`)

  let fly: ((dt: number) => boolean) | null = null, wait = 0, ground = 0, helpLeft = 8

  const showList = (on: boolean) => {
    el.list.hidden = !on
    el.go.setAttribute('aria-expanded', String(on))
    if (on) { showCredits(false); sky.close(); help(0); el.list.querySelector('button')!.focus({ preventScroll: true }); el.list.scrollTop = 0 }
  }
  const showCredits = (on: boolean) => {
    el.credits.hidden = !on
    el.link.setAttribute('aria-expanded', String(on))
    if (on) { showList(false); sky.close(); help(0); el.close.focus() }
  }
  const help = (seconds: number) => { helpLeft = seconds; el.help.classList.toggle('off', !seconds) }

  // motion blur: a switch in the help panel, which stays while one is at it, and the key B
  const blurred = () => { el.blur.setAttribute('aria-checked', String(blur.on)); el.blur.querySelector('b')!.textContent = blur.on ? 'on' : 'off' }
  el.blur.hidden = !fancy; blurred(); el.blur.addEventListener('click', e => { blur.choose(!blur.on); blurred(); help(8); if (e.detail) canvas.focus() })
  const hold = () => { if (helpLeft) helpLeft = 1e9 }, letGo = () => { if (helpLeft) helpLeft = 4 }
  for (const [e, f] of [['pointerenter', hold], ['focus', hold], ['pointerleave', letGo], ['blur', letGo]] as const) el.blur.addEventListener(e, f)

  for (const [title, items] of GROUPS) {
    const h = document.createElement('h2'), ul = document.createElement('ul')
    h.textContent = title
    for (const [label, [e, n, up], [te, tn, th]] of items) {
      const b = document.createElement('button'), li = document.createElement('li')
      b.type = 'button'; b.textContent = label
      b.addEventListener('click', () => {
        const w = toWorld(e, n), yaw = -Math.atan2(te - e, tn - n), pitch = Math.atan2(th - up, Math.hypot(te - e, tn - n))
        fly = flight(cam, w.x, up, w.z, yaw, pitch)
        if (still.matches) { fly(1e3); fly = null }
        showList(false)
        canvas.focus()
      })
      li.append(b); ul.append(li)
    }
    el.list.append(h, ul)
  }

  el.go.addEventListener('click', () => showList(!!el.list.hidden))
  el.foot.addEventListener('click', () => { walker.toggle?.(); canvas.focus() })
  el.link.addEventListener('click', () => showCredits(!!el.credits.hidden))
  el.close.addEventListener('click', () => { showCredits(false); el.link.focus() })
  // the flying controls listen on window and would swallow Space and the arrows meant for a button or a panel
  el.root.addEventListener('keydown', e => { if (e.code === 'Space' || e.code.startsWith('Arrow')) e.stopPropagation() })

  // any key, drag or wheel takes control back (capture: before anything acts on it)
  for (const type of ['keydown', 'pointerdown', 'wheel']) addEventListener(type, () => { fly = null }, { capture: true, passive: true })
  canvas.addEventListener('pointerdown', () => { showList(false); showCredits(false) })

  addEventListener('keydown', e => {
    if (e.metaKey || e.ctrlKey || e.altKey || e.repeat) return
    sky.key(e.code)
    if (e.code === 'KeyG') { el.root.classList.remove('bare'); showList(!!el.list.hidden); if (el.list.hidden) canvas.focus() }
    else if (e.code === 'KeyH') { el.root.classList.toggle('bare'); showList(false); sky.close() }
    else if (e.key === '?') { el.root.classList.remove('bare'); help(helpLeft ? 0 : 8) }
    else if (e.code === 'KeyB' && fancy) { blur.choose(!blur.on); blurred(); el.root.classList.remove('bare'); help(3) } // the panel says what it is now
    else if (e.key === 'Escape') {
      if (!el.list.hidden) { showList(false); el.go.focus() }
      if (!el.credits.hidden) { showCredits(false); el.link.focus() }
      help(0)
    }
    else time.key(e.code)
  })

  const set = (node: HTMLElement, text: string) => {
    if (node.textContent !== text) node.textContent = text
    if (node.hidden !== !text) node.hidden = !text
  }
  return {
    name: 'hud',
    update(dt) {
      time.update(dt); sky.update()
      if (fly && !fly(dt)) fly = null
      if (helpLeft && (helpLeft = Math.max(helpLeft - dt, 0)) === 0) help(0)
      if ((wait -= dt) > 0) return
      wait = .25
      if (el.foot.ariaPressed !== String(walker.on)) el.foot.ariaPressed = String(walker.on)
      const { x, y, z } = cam.position
      ground = ctx.groundAt(x, z) ?? ground
      const height = Math.max(y - ground, 0)
      const here = names(x, z), area = here?.area(x, z) ?? '', street = height < HIGH ? here?.street(x, z, height < 5) : null
      if (here !== undefined) set(el.street, street ? street.name + (street.cross ? ` at ${street.cross}` : '') : area || 'Vancouver')
      if (here !== undefined) set(el.area, street ? area : '')
      set(el.height, `${height < 10 ? height.toFixed(1) : Math.round(height)} m above ground`)
    },
  }
}
export default make
