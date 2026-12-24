import type { LayerFactory } from '../core/types'
import { seen } from '../core/tileset'
import { button } from '../layers-lib/sound/button'
/** What the city sounds like (layers-lib/sound). Everything is computed in the browser: no recordings. Nothing of it is loaded before the first picture is there, no sound before the first click or key, and a page that is muted or hidden does no work for it.
 *  vehicles, people: read from their slots; trains, boats, aircraft, birds: core/heard.ts; crossings, beaches, cafes: tiles/sound (pipeline/life/sounds.py) and tiles/walks. */
const make: LayerFactory = ctx => {
  let loud = 0, player: import('../layers-lib/sound/player').Player | undefined, coming = false, ready = false
  const start = () => { if (!ready || !loud || coming || !navigator.userActivation?.hasBeenActive) return; coming = true; import('../layers-lib/sound/player').then(m => m.Player.make(ctx)).then(p => { player = layer.player = p; p.loud(loud) }).catch(e => console.error('sound', e)) }
  const layer = { name: 'sound', player, update(dt: number) { player?.update(dt) } }
  seen.then(() => {
    ready = true; const hud = ctx.ui.querySelector('.hud') ?? ctx.ui; button(hud, ctx.canvas, v => { loud = v; player?.loud(v); start() })
    for (const type of ['pointerup', 'keyup', 'touchend']) addEventListener(type, start, { capture: true, passive: true })
  })
  return layer
}
export default make
