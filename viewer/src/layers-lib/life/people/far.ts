import { BUILDS, J, joints, M } from './frame'
import { even, type Press, type Sheet } from './loft'
import { far as limbs } from './body'
import { far as skulls } from './head'
/** People for far away, of the same 8 x 4 squares as everything else, sampled from the same shapes: three sheets for a body with arms, legs and shoes of its own, or one for all of it. The square between two limbs in a sheet is cut out. */
const REST = BUILDS.map(joints)
/** Names of the sheets, by what is worn: legs 'long' | 'shorts' | 'skirt', arms covered 'S' or bare 's', hair long 'H' or short 'h'. */
export const farParts = (legs: string, arms: string, hair: string) => ({ far: [`far${legs === 'skirt' ? 'skirt' : 'shirt'}${hair}`, `far${arms}`, `far${legs}`], dot: [`dot${legs}${arms}${hair}`] })
export function fars(press: Press) {
  const { top, sleeve, leg, shank, skirt, shoe } = limbs, L = { layers: BUILDS.length, soft: .008, flip: true }, round = [-168, -112, -62, -10, 10, 62, 112, 168, 192].map(d => .5 + d / 360) /* columns 0-3 left, 4-7 right */, place = (a: number) => { let i = 0; while (i < 7 && a >= round[i + 1]) i++; return i + (a - round[i]) / (round[i + 1] - round[i]) }, col = (a: number) => Math.min(Math.max(Math.round(place(a)), 0), 8)
  const head = (hair: string, a: number, b: number, l: number, p: Parameters<Sheet>[3]) => { skulls(hair === 'H')(a, b, l, p); const r = REST[l][p.j], k = [1, 1, .945, .945, .9, .9][l], n = p.j === J.neck; p.x = r[0] + p.x * k; p.y = r[1] + (p.y + (n ? .09 : 0)) * k; p.z = r[2] + (p.z - (n ? .006 : 0)) * k; p.m = M.hair }
  /** Five rows given one by one, and straight lines between them: without those the light has nothing to go by. */
  const rows = (f: (a: number, i: number, l: number, p: Parameters<Sheet>[3]) => void): Sheet => (a, b, l, p) => { const i = Math.round(b * 4), t = b * 4 - i; let x = 0, y = 0, z = 0; if (t) { f(a, i + Math.sign(t), l, p); ({ x, y, z } = p) } f(a, i, l, p); if (t) { const k = Math.abs(t); p.x += (x - p.x) * k; p.y += (y - p.y) * k; p.z += (z - p.z) * k } }
  /** Which limb a column belongs to, and how far round it: the left ones are mirrored, so backwards. */
  const limb = (a: number): [number, number] => { const u = place(a), r = u > 3.5 && u < 7.5; const g = ((u + .5) % 4 + 4) % 4 / 3 - 1 / 6; return r ? [1, g] : [-1, 1 - g] }, apart = (a: number) => col(a) === 4 || col(a) === 8 /* a square is made of what its first corner says, and they are laid from the last column to the first */
  const legs = (kind: string, a: number, i: number, l: number, p: Parameters<Sheet>[3]) => { const [s, g] = limb(a); if (i < 2) shoe(s)(g, i ? .3 : 1, l, p); else if (kind === 'long' || kind === 'shorts' && i > 3) leg(s)(g, [.96, .72, .28][i - 2], l, p); else { shank(s)(g, [.97, .45, 0][i - 2], l, p); if (kind === 'shorts' && i > 2) p.m = M.leg } }
  for (const kind of ['long', 'shorts', 'skirt']) press.loft(`far${kind}:1`, round, even(4), rows((a, i, l, p) => { legs(kind, a, i, l, p); if (apart(a)) p.m = M.cut }), L)
  for (const arms of ['S', 's']) press.loft(`far${arms}:1`, round, even(4), rows((a, i, l, p) => { // two arms, and the crown of the head
    if (i > 2) return head('h', a, i < 4 ? .36 : .07, l, p); const [s, g] = limb(a); sleeve(s)(g, [.955, .5, .06][i], l, p); if (arms === 's' && !i) p.m = M.skin; if (i > 1 || apart(a)) p.m = M.cut }), L)
  const face = (a: number) => col(a) > 2 && col(a) < 6
  for (const hair of ['H', 'h']) {
    for (const kind of ['shirt', 'skirt']) press.loft(`far${kind}${hair}:1`, round, even(4), rows((a, i, l, p) => { if (i > 2) { head(hair, a, i < 4 ? .8 : .36, l, p); if (face(a)) p.m = M.skin } else if (kind === 'skirt' && i < 2) { skirt(a, i ? .3 : .96, l, p); if (i) p.m = M.torso } else top(a, [.06, .42, .72][i], l, p) }), L)
    for (const kind of ['long', 'shorts', 'skirt']) for (const arms of ['S', 's']) press.loft(`dot${kind}${arms}${hair}:1`, round, even(4), rows((a, i, l, p) => {
      if (i > 2) { head(hair, a, i < 4 ? .7 : .06, l, p); if (face(a) && hair === 'h') p.m = i < 4 ? M.skin : M.hair } else if (i > 1 || i && kind !== 'skirt') top(a, i < 2 ? .06 : .72, l, p); else if (i) skirt(a, .96, l, p); else { const [s, g] = limb(a); shank(s)(g, .97, l, p); if (apart(a)) p.m = M.cut; else if (kind === 'long') p.m = M.leg } }), L)
  }
}
