import { CanvasTexture, LinearFilter, LinearMipmapLinearFilter, NoColorSpace } from 'three'
/** Everything lettered on vehicles, in one small picture: plain words painted on, and the route signs of the buses, drawn as wide as their rows of lamps are (one texel = one lamp). */
export const WORDS = { POLICE: 1, AMBULANCE: 2, FIRE: 3, TAXI: 4 } // MORE of a lettered face; 0 = the route sign
export const W = 512, H = 1024, /** words: rows of this height at the top, two a row */ WORD = 32, /** signs: lamps across and up; four a row */ DOTS = 128, ROWS = 16, TOP = 64, MOST = (H - TOP) / ROWS * (W / DOTS)
export function signs() {
  const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d', { willReadFrequently: true })!, t = new CanvasTexture(c)
  t.flipY = false; t.colorSpace = NoColorSpace; t.minFilter = LinearMipmapLinearFilter; t.magFilter = LinearFilter; t.anisotropy = 4
  g.fillStyle = '#000'; g.fillRect(0, 0, W, H); g.fillStyle = '#fff'; g.textBaseline = 'middle'; g.textAlign = 'center'
  for (const [w, i] of Object.entries(WORDS)) { g.font = `bold ${WORD - 3}px Helvetica, Arial, sans-serif`; const x = ((i - 1) % 2 + .5) * W / 2, y = (Math.floor((i - 1) / 2) + .5) * WORD + 2, k = (W / 2 - 8) / g.measureText(w).width; g.save(); g.translate(x, y); g.scale(k, 1.25); g.fillText(w, 0, 0); g.restore() }
  let done = 0
  return {
    texture: t,
    /** Call it with host.signs; draws the ones that are new. A sign is "99 UBC": the number, then where it goes. */
    draw(list: string[]) {
      if (done >= Math.min(list.length, MOST)) return
      for (; done < Math.min(list.length, MOST); done++) {
        const s = list[done] ?? '', cut = s.indexOf(' '), no = cut < 0 ? s : s.slice(0, cut), to = cut < 0 ? '' : s.slice(cut + 1).trim(), x = done % (W / DOTS) * DOTS, y = TOP + Math.floor(done / (W / DOTS)) * ROWS
        g.save(); g.beginPath(); g.rect(x, y, DOTS, ROWS); g.clip(); g.fillStyle = '#000'; g.fillRect(x, y, DOTS, ROWS); g.fillStyle = '#fff'
        const text = (what: string, px: number, left: number, wide: number, weight: string) => { g.font = `${weight} ${px}px "Helvetica Neue", Arial, sans-serif`; const w = g.measureText(what).width, k = Math.min(1, wide / w); g.save(); g.translate(x + left + (wide - w * k) / 2, y + ROWS / 2 + 1); g.scale(k, 1); g.textAlign = 'left'; g.fillText(what, 0, 0); g.restore() }
        text(no, 17, 1, 28, 'bold'); if (to) text(to, 14, 32, DOTS - 33, 'bold'); g.restore()
        const p = g.getImageData(x, y, DOTS, ROWS); for (let i = 0; i < p.data.length; i += 4) p.data[i] = p.data[i + 1] = p.data[i + 2] = p.data[i] > 105 ? 255 : 0; g.putImageData(p, x, y) // a lamp is on or off
      }
      t.needsUpdate = true
    },
  }
}
