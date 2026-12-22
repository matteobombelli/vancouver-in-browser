import type { LayerFactory } from '../core/types'
import { toWorld } from '../core/types'
import { walker } from '../core/solid'
import { GROUPS } from '../layers-lib/hud/destinations'
import { build } from '../layers-lib/hud/dom'
import { flight } from '../layers-lib/hud/flight'
import { loadPlaces } from '../layers-lib/hud/places'
import { timePanel } from '../layers-lib/hud/time'

const HIGH = 250 // above this height over the ground only the neighbourhood is named

const make: LayerFactory = ctx => {
  const { camera: cam, canvas } = ctx
  const el = build(ctx.ui, matchMedia('(pointer: coarse)').matches)
  const still = matchMedia('(prefers-reduced-motion: reduce)')
  const time = timePanel(el.root, canvas, still)
  let places: Awaited<ReturnType<typeof loadPlaces>> | null = null
  loadPlaces(`${import.meta.env.BASE_URL}tiles/places/places.bin`).then(p => { places = p }, e => console.error(e))

  let fly: ((dt: number) => boolean) | null = null, wait = 0, ground = 0, helpLeft = 8

  const showList = (on: boolean) => {
    el.list.hidden = !on
    el.go.setAttribute('aria-expanded', String(on))
    if (on) { showCredits(false); help(0); el.list.querySelector('button')!.focus({ preventScroll: true }); el.list.scrollTop = 0 }
  }
  const showCredits = (on: boolean) => {
    el.credits.hidden = !on
    el.link.setAttribute('aria-expanded', String(on))
    if (on) { showList(false); help(0); el.close.focus() }
  }
  const help = (seconds: number) => { helpLeft = seconds; el.help.classList.toggle('off', !seconds) }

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
    if (e.code === 'KeyG') { el.root.classList.remove('bare'); showList(!!el.list.hidden); if (el.list.hidden) canvas.focus() }
    else if (e.code === 'KeyH') { el.root.classList.toggle('bare'); showList(false) }
    else if (e.key === '?') { el.root.classList.remove('bare'); help(helpLeft ? 0 : 8) }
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
      time.update(dt)
      if (fly && !fly(dt)) fly = null
      if (helpLeft && (helpLeft = Math.max(helpLeft - dt, 0)) === 0) help(0)
      if ((wait -= dt) > 0) return
      wait = .25
      if (el.foot.ariaPressed !== String(walker.on)) el.foot.ariaPressed = String(walker.on)
      const { x, y, z } = cam.position
      ground = ctx.groundAt(x, z) ?? ground
      const height = Math.max(y - ground, 0)
      const area = places?.area(x, z) ?? '', street = height < HIGH ? places?.street(x, z) : null
      set(el.street, street ? street.name + (street.cross ? ` at ${street.cross}` : '') : area || 'Vancouver')
      set(el.area, street ? area : '')
      set(el.height, `${height < 10 ? height.toFixed(1) : Math.round(height)} m above ground`)
    },
  }
}
export default make
