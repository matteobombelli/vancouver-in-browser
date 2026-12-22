"""Leaf pictures for hedges and garden plants, laid together from CC0 photographs of single leaves (ambientCG LeafSets, data/raw/textures).
usage: python -m pipeline.yards.leaves  ->  viewer/public/tiles/yards/leaves.webp (run once, not per tile)
One picture, no transparency, read by viewer/src/layers-lib/yards/leaves.ts: 1024 x 512 sprays (8 of 256: brightness, hue, flower), below it their cut-out,
below that three seamless 512 layers of dense foliage and one of empty, below that the tilt of their leaves. The viewer gives the colours."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from pipeline.common.grid import OUT, ROOT
TEX = ROOT/'data/raw/textures'; T = 256; S = 512; rng = np.random.default_rng(5)

def cuts(name, turn=0, most=99):
    """The single leaves of a LeafSet as (brightness, hue, cut-out) pictures, base at the bottom, evened out to the same mean brightness."""
    c = np.asarray(Image.open(TEX/name/'color.jpg').convert('RGB'), float); a = np.asarray(Image.open(TEX/name/'opacity.jpg').convert('L')).astype(np.uint8); lab, n = ndimage.label(ndimage.binary_closing(a > 90, iterations=3)); out = []
    for i, s in enumerate(ndimage.find_objects(lab), 1):
        m = (lab[s] == i) & (a[s] > 90)
        if m.sum() < 3000: continue
        q = c[s]; l = q @ [.3, .59, .11]; mean = l[m].mean(); h = (q[..., 0]-q[..., 2])/(q.sum(2)+1); h = np.clip(128+(h-h[m].mean())*500, 0, 255); l = np.clip(150*(l/mean)**1.25, 0, 255); l[~m] = 150; h[~m] = 128
        out.append(Image.merge('RGBA', [Image.fromarray(v.astype(np.uint8)) for v in (l, h, 0*l, m*255)]).rotate(turn, expand=True))
    return out[:most]
class Sheet:
    """Leaves laid over one another, each with a soft shadow on those below. `wrap`: seamless."""
    def __init__(s, n, wrap=False, ground=(0, 128)): s.n = n; s.wrap = wrap; s.c = Image.new('RGB', (n, n), (*ground, 0)); s.a = Image.new('L', (n, n), 0); s.t = Image.new('RGB', (n, n), (128, 128, 0))
    def lay(s, im, x, y, turn, size, light=1., hue=0, tilt=(0, 0), shadow=.45, base=.0):
        """`turn` in degrees from upright; (x, y) = the leaf's stalk when base = 1, its middle when 0."""
        k = size/im.height; im = im.resize((max(2, int(im.width*k)), max(2, int(size))), Image.LANCZOS); h = im.height; im = im.rotate(-turn, expand=True, resample=Image.BICUBIC); r = np.radians(turn); x += np.sin(r)*h/2*base; y -= np.cos(r)*h/2*base
        l, g, b, m = im.split(); l = l.point(lambda v: min(255, int(v*light))); g = g.point(lambda v: max(0, min(255, int(v+hue)))); m = m.point(lambda v: 255 if v > 127 else 0); body = Image.merge('RGB', (l, g, b)); dark = m.filter(ImageFilter.GaussianBlur(max(1, size*.05))).point(lambda v: int(v*shadow)); t = Image.new('RGB', im.size, (int(128+tilt[0]), int(128+tilt[1]), 0))
        for ox in ((0, s.n, -s.n) if s.wrap else (0,)):
            for oy in ((0, s.n, -s.n) if s.wrap else (0,)):
                p = (int(x+ox-im.width/2), int(y+oy-im.height/2))
                if p[0] > s.n or p[1] > s.n or p[0] < -im.width or p[1] < -im.height: continue
                off = int(size*.04)+1; hueband = s.c.getchannel(1); s.c.paste(Image.new('RGB', im.size, (0, 0, 0)), (p[0]+off, p[1]+off), dark); s.c = Image.merge('RGB', (s.c.getchannel(0), hueband, s.c.getchannel(2))); s.c.paste(body, p, m); s.a.paste(255, p, m); s.t.paste(t, p, m)
    def draw(s, f):
        """Something drawn by hand at 4 x size: f(pen for colour, pen for the cut-out)."""
        c, a = s.c.resize((s.n*4,)*2, Image.NEAREST), s.a.resize((s.n*4,)*2, Image.NEAREST); f(ImageDraw.Draw(c), ImageDraw.Draw(a)); s.c, s.a = c.resize((s.n,)*2, Image.BOX), s.a if a is None else a.resize((s.n,)*2, Image.BOX)
R = lambda a=0., b=1.: rng.uniform(a, b)

def stem(pen, cut, pts, w, light, hue=128):
    p = [(4*x, 4*y) for x, y in pts]; pen.line(p, (int(light), int(hue), 0), int(w*4), joint='curve'); cut.line(p, 255, int(w*4), joint='curve')
def curve(x0, y0, xm, ym, x1, y1, n=9): return [((1-t)**2*x0+2*t*(1-t)*xm+t*t*x1, (1-t)**2*y0+2*t*(1-t)*ym+t*t*y1) for t in np.linspace(0, 1, n)]
def petals(pen, cut, x, y, r, n, light, hue, wide=.5, heart=None):
    a0 = R(0, 6.3)
    for k in range(n):
        a = a0+k*2*np.pi/n; cx, cy = 4*(x+np.cos(a)*r*.55), 4*(y+np.sin(a)*r*.5); q = 4*r*wide; box = (cx-q, cy-q, cx+q, cy+q); l = int(min(255, light*R(.85, 1.1))); pen.ellipse(box, (l, int(hue), 255)); cut.ellipse(box, 255)
    if heart: q = 4*r*.3; pen.ellipse((4*x-q, 4*y-q, 4*x+q, 4*y+q), (heart, 20, 110))

def sprays():
    laurel, oval, box, cedar, slim, ivy = cuts('LeafSet022'), cuts('LeafSet024'), cuts('LeafSet002'), cuts('LeafSet019', 90), cuts('LeafSet005'), cuts('LeafSet017'); pick = lambda v: v[rng.integers(len(v))]; out = []; M = T/2
    s = Sheet(T)                                                     # broad: a whorl of glossy leaves, young ones on top
    for i in range(56): a, d = R(0, 360), np.sqrt(R())*66*(1-i/75); s.lay(pick(laurel), M+np.sin(np.radians(a))*d, M-np.cos(np.radians(a))*d, a+R(-40, 40), R(66, 88)*(1-i/140), .5+i/62+R(-.08, .08), R(-40, 40), base=.75)
    out.append(s); s = Sheet(T)                                      # small: box sprigs
    for i in range(34): a, d = R(0, 360), np.sqrt(R())*62*(1-i/80); s.lay(pick(box), M+np.sin(np.radians(a))*d, M-np.cos(np.radians(a))*d, a+R(-35, 35), R(72, 98)*(1-i/110), .55+i/50+R(-.08, .08), R(-40, 40), base=.55)
    out.append(s); s = Sheet(T)                                      # cedar: flat fans, upright
    for i in range(22): x = R(76, 180); s.lay(pick(cedar), x, 246-R(0, 70)-i*2.4, (x-M)*.28+R(-22, 22), R(120, 168), .6+i/36+R(-.08, .08), R(-30, 30), base=.9)
    out.append(s); s = Sheet(T)                                      # blades: arching grass with a few seed heads
    def blades(p, c):
        for i in range(120): x = M+R(-17, 17); lean = R(-1, 1)+(x-M)*.012; h = R(120, 236); stem(p, c, curve(x, 254, x+lean*14, 254-h*.8, x+lean*78, 254-h*(1-abs(lean)*.25)), R(1.2, 2.9), R(75, 235), R(60, 200))
    s.draw(blades); out.append(s); s = Sheet(T)                      # mophead: hydrangea, rhododendron
    for i in range(22): a = R(0, 360); d = R(20, 58); s.lay(pick(oval), M+np.sin(np.radians(a))*d, M-np.cos(np.radians(a))*d, a+R(-25, 25), R(70, 92), R(.6, 1.15), R(-40, 40), base=.8)
    def heads(p, c):
        for i in range(330):
            a, d = R(0, 6.3), np.sqrt(R())*52; x, y = M+np.cos(a)*d, 122+np.sin(a)*d*.92; petals(p, c, x, y, 7.2, 4, np.clip(262-d*1.9-(y-122)*.9+R(-25, 25), 60, 255)*(.45+.55*min(1, i/200)), R(0, 255), .46)
    s.draw(heads); out.append(s); s = Sheet(T)                       # maple: fine, deeply cut leaves
    for i in range(40):
        a, d = R(0, 6.3), np.sqrt(R())*84; x, y, t, l, h = M+np.cos(a)*d, M+np.sin(a)*d, 180+R(-45, 45), .55+i/55+R(-.1, .1), R(-50, 50)
        for q, m in ((-95, .55), (-48, .85), (48, .85), (95, .55), (0, 1.)): s.lay(slim[1+rng.integers(len(slim)-1)] if len(slim) > 1 else slim[0], x, y, t+q, 34*m, l*(.85+.15*m), h, base=.95, shadow=.25)
    out.append(s); s = Sheet(T)                                      # spikes: lavender, heather
    def spikes(p, c):
        for i in range(46):
            x = M+R(-30, 30); x1 = M+(x-M)*2.8+R(-12, 12); y1 = 62-R(0, 42)+abs(x1-M)*.28; pts = curve(x, 254, x, 150, x1, y1, 12); stem(p, c, pts, 1.7, R(90, 190))
            for k in range(6): q = pts[rng.integers(0, 7)]; stem(p, c, [q, (q[0]+R(-9, 9), q[1]-R(14, 28))], 2.2, R(80, 190))
            for k in range(20): q = 4*2.7; xx, yy = 4*(x1+R(-4, 4)), 4*(y1+k*2.5-6); p.ellipse((xx-q, yy-q*.8, xx+q, yy+q*.8), (int(R(110, 255)), int(R(0, 255)), 255)); c.ellipse((xx-q, yy-q*.8, xx+q, yy+q*.8), 255)
    s.draw(spikes); out.append(s); s = Sheet(T)                      # daisies: a clump of leaves with flowers above
    for i in range(44): x = R(50, 206); s.lay(pick(laurel+oval), x, 256-R(0, 62), (x-M)*.35+R(-35, 35), R(56, 84), .5+i/60+R(-.1, .1), R(-50, 50), base=.95)
    flowers = sorted((R(24, 150), R(30, 226), R(11, 17)) for _ in range(19))
    s.draw(lambda p, c: [stem(p, c, curve(x, y, x, (y+250)/2, M+(x-M)*.6, 250), 1.8, 110) for y, x, r in flowers]); s.draw(lambda p, c: [petals(p, c, x, y, r, 9, R(175, 255), R(0, 255), .33, 150) for y, x, r in flowers]); out.append(s)
    return out
def walls():
    """Dense foliage: many layers, the deep ones dark."""
    laurel, box, cedar = cuts('LeafSet022')+cuts('LeafSet024'), cuts('LeafSet002'), cuts('LeafSet019', 90); out = []
    for v, n, size, lean in ((laurel, 620, 82, 180), (box, 900, 66, 180), (cedar, 420, 118, 38)):
        s = Sheet(S, True, (14, 120))
        for i in range(n): q = i/n; s.lay(v[rng.integers(len(v))], R(0, S), R(0, S), R(-lean, lean), size*R(.75, 1.25), (.16+1.05*q**1.3)*R(.85, 1.15), R(-45, 45), (R(-85, 85), R(-85, 85)), shadow=.6)
        out.append(s)
    return out
if __name__ == '__main__':
    im = Image.new('RGB', (S*3, S*4)); sp = sprays()
    for k, s in enumerate(sp): p = (k % 4*T, k//4*T); im.paste(s.c, p); im.paste(s.a.crop((5, 5, T-5, T)), (p[0]+5, p[1]+S+5))
    for k, s in enumerate(walls()): im.paste(s.c, (k*S, S*2)); im.paste(s.t, (k*S, S*3))
    f = OUT/'yards/leaves.webp'; f.parent.mkdir(parents=True, exist_ok=True); im.save(f, quality=84, method=6); print(f, im.size, f'{f.stat().st_size/1e3:.0f} kB');
