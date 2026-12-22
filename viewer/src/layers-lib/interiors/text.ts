import { DataTexture, LinearFilter, LinearMipmapLinearFilter, RedFormat, UnsignedByteType, Vector2, type WebGLRenderer } from 'three'
import { ROOMS } from './state'
// Everything that can be read inside: drawn with the system's own fonts into one grey picture. The upper part is the same for all rooms, below it each room has a strip for its own name.
export const W = 1024, H = 2304; const TOP = 1280, STRIP = 60
export interface Lettering { /** pixels in the picture */ x: number; y: number; w: number; h: number }
const FONTS = { sans: '700 {}px "Helvetica Neue", Arial, sans-serif', light: '400 {}px "Helvetica Neue", Arial, sans-serif', serif: '700 {}px Georgia, serif', chalk: '700 {}px "Chalkboard", "Comic Sans MS", cursive', slab: '700 {}px Rockwell, Georgia, serif',
  futura: '500 {}px Futura, "Century Gothic", sans-serif', script: 'italic 700 {}px "Snell Roundhand", Georgia, serif', type: '700 {}px "American Typewriter", "Courier New", monospace' }
export type Font = keyof typeof FONTS
const WORDS: [string, Font][] = [['EXIT', 'sans'], ['OPEN', 'sans'], ['CLOSED', 'sans'], ['SALE', 'sans'], ['ORDER HERE', 'futura'], ['PICK UP', 'futura'], ['CASHIER', 'sans'], ['PRESCRIPTIONS', 'sans'], ['CONSULTATION', 'light'], ['WASHROOMS', 'light'], ['FITTING ROOMS', 'futura'],
  ['RECEPTION', 'futura'], ['CHECK IN', 'futura'], ['CONCIERGE', 'futura'], ['MAIL', 'futura'], ['DIRECTORY', 'futura'], ['STAFF ONLY', 'light'], ['NEW IN', 'futura'], ['BEST SELLERS', 'serif'], ['FICTION', 'serif'], ['HISTORY', 'serif'], ['TRAVEL', 'serif'], ['COOKING', 'serif'], ['CHILDREN', 'serif'], ['USED', 'serif'],
  ['DAIRY', 'sans'], ['PRODUCE', 'sans'], ['BAKERY', 'sans'], ['FROZEN', 'sans'], ['SNACKS', 'sans'], ['DRINKS', 'sans'], ['HOUSEHOLD', 'sans'], ['MEAT', 'sans'], ['VITAMINS', 'sans'], ['COLD & FLU', 'sans'], ['BEAUTY', 'sans'], ['PAINT', 'sans'], ['TOOLS', 'sans'], ['PLUMBING', 'sans'], ['ELECTRICAL', 'sans'],
  ['RED', 'serif'], ['WHITE', 'serif'], ['LOCAL', 'serif'], ['SPARKLING', 'serif'], ['COMMUNITY', 'futura'], ['WELCOME', 'futura'], ['QUIET PLEASE', 'light'], ['FRESH TODAY', 'chalk'], ['PLEASE WAIT TO BE SEATED', 'light'], ...[...'1234567890'].map(d => [d, 'sans'] as [string, Font]), ['G', 'sans'], ['PUSH', 'light'], ['PULL', 'light'], ['ATM', 'sans'], ['OUT OF ORDER', 'sans'], ['WASH', 'futura'], ['DRY', 'futura'], ['EXCHANGE', 'sans']]
// lists: title, then lines of "thing|price"
const BOARDS: Record<string, [Font, string[]]> = {
  coffee: ['chalk', ['COFFEE', 'Espresso|3.25', 'Americano|3.75', 'Cappuccino|4.50', 'Latte|4.95', 'Flat White|4.75', 'Mocha|5.50', 'Drip|3.00', 'Cold Brew|4.75']],
  bites: ['chalk', ['BITES', 'Croissant|4.25', 'Scone|3.95', 'Muffin|3.75', 'Avocado Toast|11', 'Breakfast Bun|8.50', 'Soup + Bread|9.75', 'Banana Loaf|4.00', 'Cookie|3.25']],
  tea: ['futura', ['TEA', 'Jasmine|4.75', 'Oolong Milk|5.95', 'Matcha|6.25', 'Taro|6.50', 'Mango Green|6.25', 'Brown Sugar|6.95', 'Lemon Black|5.50', '+ Pearls|0.75']],
  mains: ['serif', ['MAINS', 'Roast Chicken|24', 'Wild Salmon|29', 'Mushroom Risotto|22', 'Steak Frites|34', 'House Burger|19', 'Fish & Chips|21', 'Daily Pasta|23', 'Garden Bowl|18']],
  noodles: ['sans', ['NOODLES', 'House Special|17', 'Beef Brisket|16', 'Spicy Miso|17', 'Shrimp Wonton|15', 'Veggie|14', 'Extra Noodles|3', 'Spring Rolls|8', 'Gyoza (6)|9']],
  combos: ['sans', ['COMBOS', '1 Classic|11.99', '2 Double|13.99', '3 Crispy|12.49', '4 Veggie|11.49', '5 Family|34.99', 'Fries|4.29', 'Shake|5.49', 'Drink|2.99']],
  beer: ['type', ['ON TAP', 'Pale Ale|7.5', 'West Coast IPA|8', 'Pilsner|7', 'Stout|8', 'Sour|8.5', 'Lager|6.5', 'Cider|8', 'Flight of 4|14']],
  hair: ['futura', ['PRICES', 'Cut|55', 'Cut + Wash|65', 'Short Cut|35', 'Beard|25', 'Colour|95', 'Highlights|140', 'Blow Dry|45', 'Kids|25']],
  breads: ['serif', ['TODAY', 'Sourdough|8.50', 'Baguette|4.25', 'Rye|8.00', 'Focaccia|7.50', 'Pain au Chocolat|4.75', 'Cinnamon Bun|5.25', 'Fruit Tart|6.95', 'Eclair|5.95']],
  hours: ['light', ['HOURS', 'Mon - Fri|10 - 6', 'Saturday|10 - 6', 'Sunday|11 - 5', 'Holidays|closed', ' |', 'Thank you|']],
  rates: ['sans', ['TODAY', 'USD|1.37', 'EUR|1.61', 'GBP|1.86', 'JPY|0.0091', 'AUD|0.91', 'MXN|0.075', 'CNY|0.19', 'KRW|0.00098']],
  people: ['light', ['DIRECTORY', '1  Lobby|', '2  Design Studio|', '3  Law Offices|', '4  Accounting|', '5  Engineering|', '6  Clinic|', '7  Consulting|', '8  Administration|']],
  notice: ['type', ['NOTICES', 'Yoga, Tuesdays 7 pm|', 'Room to share|', 'Lost: grey cat|', 'Choir seeks tenors|', 'Bike for sale|', 'Spring clean-up|', 'French lessons|']],
}
export function lettering(renderer: WebGLRenderer) {
  const data = new Uint8Array(W * H), tex = new DataTexture(data, W, H, RedFormat, UnsignedByteType)
  tex.generateMipmaps = true; tex.minFilter = LinearMipmapLinearFilter; tex.magFilter = LinearFilter; tex.anisotropy = 8; tex.unpackAlignment = 1
  const at: Record<string, Lettering> = {}, pen = (w: number, h: number) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', { willReadFrequently: true })!; g.fillStyle = '#fff'; g.textBaseline = 'alphabetic'; return g }
  const font = (f: Font, px: number) => FONTS[f].replace('{}', String(px))
  const grey = (g: CanvasRenderingContext2D, w: number, h: number, to: Uint8Array) => { const p = g.getImageData(0, 0, w, h).data; for (let i = 0; i < w * h; i++) to[i] = p[i * 4 + 3]; return to }
  { // the shared half
    const g = pen(W, TOP); let x = 2, y = 0
    for (const [t, f] of WORDS) {
      g.font = font(f, 31); const w = Math.ceil(g.measureText(t).width) + 12
      if (x + w > W) { x = 2; y += 44 }
      g.fillText(t, x + 6, y + 33); at[t] = { x, y, w, h: 43 }; x += w + 2
    }
    y += 46; x = 0
    for (const [name, [f, lines]] of Object.entries(BOARDS)) {
      if (x + 200 > W) { x = 0; y += 262 }
      g.font = font(f, 28); g.textAlign = 'center'; g.fillText(lines[0], x + 100, y + 32); g.fillRect(x + 40, y + 40, 120, 2); g.font = font(f, 19)
      lines.slice(1).forEach((l, i) => { const [a, b] = l.split('|'), v = y + 66 + i * 24; g.textAlign = 'left'; g.fillText(a, x + 12, v, 130); g.textAlign = 'right'; g.fillText(b, x + 188, v) })
      g.textAlign = 'left'; at['#' + name] = { x, y, w: 200, h: 260 }; x += 204
    }
    if (y + 262 > TOP) console.warn('interiors: lettering does not fit', y)
    grey(g, W, TOP, data)
  }
  tex.needsUpdate = true
  const g = pen(W / 2, STRIP)
  return {
    tex, at,
    /** Draws a room's own name into its strip. */
    name(slot: number, text: string, f: Font): Lettering {
      g.clearRect(0, 0, W / 2, STRIP); let px = 44; g.font = font(f, px)
      const wide = g.measureText(text).width; if (wide > W / 2 - 16) { px *= (W / 2 - 16) / wide; g.font = font(f, px) }
      const w = Math.ceil(g.measureText(text).width) + 14, x = slot % 2 * (W / 2), y = TOP + (slot >> 1) * (STRIP + 2)
      g.fillText(text, 7, STRIP / 2 + px * .36); const strip = new DataTexture(grey(g, W / 2, STRIP, new Uint8Array(W / 2 * STRIP)), W / 2, STRIP, RedFormat, UnsignedByteType); strip.unpackAlignment = 1; strip.needsUpdate = true
      renderer.copyTextureToTexture(strip, tex, null, new Vector2(x, y)); strip.dispose()
      return { x, y, w, h: STRIP }
    },
  }
}
if (ROOMS / 2 * (STRIP + 2) > H - TOP) throw new Error('interiors: not enough strips')
