"""Pictures for the trees and the undergrowth: twigs put together from CC0 photographs of leaves and needles (data/raw/textures, data/raw/models), and from
drawn leaves where there is no photograph (maple, oak, fern, palm).   python -m pipeline.trees.atlas   -> viewer/public/tiles/trees_art/leaf.webp, art.json
Every picture is stored relative to its own mean colour (128 = mean); the shader gives it the colour of the kind of tree. To replace one, change its line in
leaves(): any 512 x 512 picture with its stalk at the bottom middle will do. Bark comes from the shared materials (viewer/src/core/surfaces.ts)."""
import json, math, numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from pipeline.common.grid import RAW, OUT
T, BIG = 512, 1024                    # size of a tile, and what it is drawn at
TEX, MOD = RAW/'textures', RAW/'models'
rng = np.random.default_rng(5); R = rng.random

def cut(name, turn=0, least=4000):
    """The single leaves of a leaf-set picture, tip up."""
    c = np.asarray(Image.open(TEX/name/'color.jpg').convert('RGB')); a = np.asarray(Image.open(TEX/name/'opacity.jpg').convert('L')); lab, n = ndi.label(a > 100); out = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        m = lab[sl] == i
        if m.sum() < least: continue
        im = Image.fromarray(np.dstack([c[sl], np.where(m, a[sl], 0)]).astype('u1')); out.append(im.rotate(turn, expand=True) if turn else im)
    return out
def drawn(right, veins, width=420, height=520):
    """A leaf from the outline of its right half (x 0..1 of the half width, y 0 = stalk .. 1 = tip)."""
    im = Image.new('RGBA', (width, height), (96, 128, 60, 0)); d = ImageDraw.Draw(im); at = lambda x, y: (width/2+x*width/2, height-6-y*(height-12))
    d.polygon([at(x, y) for x, y in right]+[at(-x, y) for x, y in right[::-1]], fill=(96, 128, 60, 255)); d.polygon([at(x, y) for x, y in right], fill=(108, 141, 68, 255))
    for x, y in veins: d.line([at(0, .08), at(x, y)], fill=(140, 168, 100, 255), width=5); d.line([at(0, .08), at(-x, y)], fill=(132, 160, 92, 255), width=5)
    p = np.asarray(im).astype(float); alpha = np.asarray(im.getchannel('A').copy()); v = ndi.gaussian_filter(R((height, width)), 9); p[..., :3] *= (.75+.5*(v-v.min())/np.ptp(v))[..., None]
    p[..., 3] = alpha; return Image.fromarray(p.clip(0, 255).astype('u1'))
MAPLE = [(0, .08), (.2, .02), (.62, .04), (.5, .15), (.98, .24), (.76, .32), (1, .50), (.72, .50), (.74, .62), (.34, .52), (.46, .74), (.25, .76), (.22, .9), (0, 1)]
maple = lambda: [drawn([(x*k if 0 < i < 13 else x, y) for i, (x, y) in enumerate(MAPLE)], [(.55, .05), (.92, .25), (.95, .5), (0, .97)]) for k in (1, .92, .85)]
oak = lambda: [drawn([(0, .0)]+[(max(.62*math.sin(math.pi*min(1, t**.75))**.8*(1+.42*math.sin(t*25+q)), .05), t) for t in np.linspace(.06, .97, 40)]+[(0, 1)], [(.4, .4), (.45, .6), (.35, .8), (0, .98)], 330, 560) for q in (0, .7)]
def narrow(leaves, k): return [l.resize((int(l.width*k), l.height)) for l in leaves]

class Tile:
    """Drawn from the back to the front; what lies on top throws a little shade on what is below."""
    def __init__(s): s.rgb = np.full((BIG, BIG, 3), 90.); s.a = np.zeros((BIG, BIG))
    def put(s, leaf, x, y, angle, size, light=1.):
        """leaf with its stalk at x, y (pixels, y down), its tip `size` pixels away at `angle` (0 = up, clockwise)."""
        w, h = max(3, round(leaf.width*size/leaf.height)), max(3, round(size)); q = Image.new('RGBA', (2*max(w, h)+4,)*2); c = q.width//2
        q.paste(leaf.resize((w, h), Image.LANCZOS), (c-w//2, c-h)); q = np.asarray(q.rotate(-angle, Image.BICUBIC)).astype(float); x0, y0 = int(x)-c, int(y)-c
        i0, j0 = max(0, y0), max(0, x0); i1, j1 = min(BIG, y0+q.shape[0]), min(BIG, x0+q.shape[1])
        if i1 <= i0 or j1 <= j0: return
        q = q[i0-y0:i1-y0, j0-x0:j1-x0]; a = q[..., 3:]/255; box = np.s_[i0:i1, j0:j1]
        shade = ndi.shift(ndi.uniform_filter(a[..., 0], max(3, int(size/9))), (size/14, size/30), order=1)[..., None]
        s.rgb[box] = s.rgb[box]*(1-.45*shade)*(1-a)+q[..., :3]*light*a; s.a[box] = np.maximum(s.a[box], q[..., 3])
    def stick(s, pts, w0, w1, colour=(92, 74, 52)):
        im = Image.new('L', (BIG, BIG)); d = ImageDraw.Draw(im); n = len(pts)-1
        for i in range(n): w = w0+(w1-w0)*i/n; d.line([tuple(pts[i]), tuple(pts[i+1])], fill=255, width=max(1, round(w))); d.ellipse([pts[i][0]-w/2, pts[i][1]-w/2, pts[i][0]+w/2, pts[i][1]+w/2], fill=255)
        a = np.asarray(im)[..., None]/255.; s.rgb = s.rgb*(1-a)+np.array(colour)*a; s.a = np.maximum(s.a, a[..., 0]*255)
    def crop(s): im = Image.fromarray(np.dstack([s.rgb.clip(0, 255), s.a]).astype('u1')); return [im.crop(im.getbbox())]
    def done(s, natural):
        """natural: keep that much of the colour differences between leaves."""
        a = s.a/255; k = a > .5; m = s.rgb[k].mean(0); grey = s.rgb.mean(-1, keepdims=True)/m.mean(); rel = grey+(s.rgb/m-grey)*natural
        rel[~k] = 1; return Image.fromarray(np.dstack([(rel*128).clip(0, 255), s.a]).astype('u1')).resize((T, T), Image.BOX)

def curve(x0, y0, angle, length, bend, n=12):
    """Points of a twig, y down; angle 0 = up."""
    p = [(x0, y0)]
    for i in range(n): a = math.radians(angle+bend*i/n); p.append((p[-1][0]+math.sin(a)*length/n, p[-1][1]-math.cos(a)*length/n))
    return p
def twigs(leaves, size, sides, along, spread=52, natural=.6, whorl=1, stem=9):
    """A leafy branch end: a stem from the bottom, side twigs left and right, leaves along all of them."""
    t = Tile(); main = curve(BIG/2, BIG-4, -4, BIG*.8, 10); jobs = []; t.stick(main, stem, 3); lines = [(main, .28)]
    for i in range(sides):
        u = .1+.78*i/max(sides-1, 1); p = main[int(u*12)]; s = -1 if i % 2 else 1; long = BIG*(.47-.2*u)*(.85+.3*R())
        lines.append((curve(*p, s*(spread+14*R()), long, -s*26*R()), .12)); t.stick(lines[-1][0], stem*.5, 2)
    for line, first in lines:
        n = max(2, round(along*math.dist(line[0], line[-1])/BIG*1.45))
        for i in range(n):
            u = first+(1-first)*(i+R()*.6)/n; k = min(int(u*12), 11); p, q = line[k], line[k+1]; head = math.degrees(math.atan2(q[0]-p[0], p[1]-q[1]))
            for w in range(whorl): jobs.append((R()+.6*u, p[0], p[1], head+(0 if i == n-1 else (38+34*R())*(-1 if (i+w) % 2 else 1))+(w-whorl/2)*24, size*(.72+.45*R())))
    jobs.sort(); m = len(jobs)
    # no two leaves quite the same: some darker, some yellower
    for i, (_, x, y, a, z) in enumerate(jobs): t.put(leaves[int(R()*len(leaves))], x, y, a, z, (.62+.5*i/m+.26*(R()-.5))*np.array([1+.34*(R()-.45), 1, 1+.2*(R()-.5)]))
    return t.done(natural)
def bough(sprays, size, pairs, angle, shape, natural=.5, droop=0, stem=10):
    """A conifer's bough: the axis with sprays on both sides, `shape`(0 root .. 1 tip) = their length."""
    t = Tile(); main = curve(BIG/2, BIG-2, -3, BIG*.93, 6); t.stick(main, stem, 2); jobs = []
    for i in range(pairs):
        u = .03+.94*i/pairs; k = min(int(u*12), 11); f = u*12-k; x, y = (main[k][j]+(main[k+1][j]-main[k][j])*f for j in (0, 1))
        for s in (-1, 1): jobs.append((R()+u, x, y, s*(angle*(1-.45*u)+10*(R()-.5))+droop*s, size*shape(u)*(.8+.35*R())))
    jobs.append((9, *main[-3], 3, size*shape(1)*1.2)); jobs.sort(); m = len(jobs)
    for i, (_, x, y, a, z) in enumerate(jobs): t.put(sprays[int(R()*len(sprays))], x, y, a, z, .6+.5*i/m+.2*(R()-.5))
    return t.done(natural)

def fir_sprays():
    """The fir twigs lie on black in the sapling's picture."""
    c = np.asarray(Image.open(MOD/'fir_sapling_medium/textures/fir_sapling_medium_twigs_diff_1k.jpg').convert('RGB'))[:, 180:]; g = c.max(-1).astype(float)
    a = np.clip((g-22)*9, 0, 255); a[740:] = 0; a[:, :10] = 0; near = ndi.binary_closing(a > 100, iterations=3); lab, n = ndi.label(near); out = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        if (lab[sl] == i).sum() > 4000: out.append(Image.fromarray(np.dstack([c[sl], np.where(lab[sl] == i, a[sl], 0)]).astype('u1')))
    return out
def pinnate(leaves, pairs, w=.62):
    """An ash or rowan leaf: leaflets in pairs."""
    t = Tile(); main = curve(BIG/2, BIG-4, 0, BIG*.74, 6); t.stick(main, 9, 4, (110, 120, 60)); L = narrow(leaves, w)
    for i in range(pairs):
        p = main[2+int(9*i/pairs)]
        for s in (-1, 1): t.put(L[int(R()*len(L))], *p, s*(62-8*i/pairs), BIG*.33*(1-.25*abs(i/pairs-.4)), .8+.3*R())
    t.put(L[0], *main[-1], 3, BIG*.28, 1.05); return t.crop()
def palmate(leaves, n, w=.8):
    """A chestnut leaf: leaflets from one point."""
    t = Tile(); L = narrow(leaves, w); x, y = BIG/2, BIG*.6; t.stick([(x, BIG-4), (x, y)], 10, 8, (120, 130, 70))
    for i in sorted(range(n), key=lambda i: -abs(i-(n-1)/2)): a = (i-(n-1)/2)/(n-1)*2; t.put(L[int(R()*len(L))], x, y, a*118, BIG*.56*(1-.42*abs(a)), .8+.3*R())
    return t.crop()
def pine():
    needles = cut('PineNeedles001', -90, 300); t = Tile(); main = curve(BIG/2, BIG-4, -3, BIG*.62, 8); t.stick(main, 16, 9, (110, 84, 58)); tips = [(main[-1], 0)]
    for i in range(6): s = -1 if i % 2 else 1; l = curve(*main[3+i], s*(48+10*R()), BIG*(.34-.025*i), -s*30); t.stick(l, 9, 6, (110, 84, 58)); tips.append((l[-1], s*30)); tips.append((l[6], s*40))
    for (x, y), lean in tips:
        for i in range(46): a = lean+(R()-.5)*230; t.put(needles[int(R()*len(needles))], x+(R()-.5)*30, y+(R()-.5)*40, a, BIG*(.17+.07*R()), .55+.7*R())
    return t.done(.4)
def floor():
    """Undergrowth: left half two fronds of sword fern, right half two sprigs of salal."""
    t = Tile()
    for x0, k in ((BIG*.125, 1.), (BIG*.375, .88)):
        main = curve(x0, BIG-3, -3, BIG*.95*k, 7, 60); t.stick(main, 9, 2, (120, 104, 60)); pinna = drawn([(0, 0), (.55, .05), (.62, .2), (.5, .5), (.3, .8), (0, 1)], [(0, .95)], 90, 460)
        for i in range(4, 60):
            u = i/60; w = BIG*.118*min(1, u*5)*min(1, (1-u)*2.1+.04)
            for s in (-1, 1): t.put(pinna, *main[i], s*(76-16*u), w*(.93+.14*R()), .72+.45*R())
    leaves = cut('LeafSet024')
    for x0, k in ((BIG*.625, 1.), (BIG*.875, .85)):
        main = curve(x0, BIG-3, -4, BIG*.86*k, 9, 24); t.stick(main, 11, 4, (128, 76, 52))
        for i in range(3, 25, 2): s = -1 if i % 4 == 1 else 1; t.put(leaves[int(R()*6)], *main[i], s*(58-12*i/24)+(0 if i < 23 else -50*s), BIG*.155*(.85+.3*R()), .7+.45*R())
    return t.done(.35)
def palm():
    t = Tile(); x, y = BIG/2, BIG*.56; t.stick([(x, BIG-2), (x, y)], 20, 14, (120, 140, 70)); blade = drawn([(0, 0), (.35, .1), (.8, .5), (.55, .8), (0, 1)], [(0, .98)], 60, 520)
    for i in rng.permutation(38): a = (i-18.5)/18.5; t.put(blade, x, y, a*150+4*(R()-.5), BIG*(.54-.12*abs(a)), .65+.5*R())
    return t.done(.3)

def leaves():
    round_, toothed, heart, long_, fir = cut('LeafSet024'), cut('LeafSet014'), cut('LeafSet023', 90), cut('LeafSet022')[1:], fir_sprays(); taper = lambda u: min(1, u*6+.35)*(1-u)**.75+.12
    return dict(
        maple=twigs(maple(), 250, 4, 6), maple_far=twigs(maple(), 140, 10, 15), leaf=twigs(narrow(toothed, .85), 235, 5, 7), leaf_far=twigs(toothed, 122, 12, 18), small=twigs(narrow(round_, .8), 92, 14, 21, stem=6),
        linden=twigs(heart, 215, 5, 7, natural=.35), ash=twigs(pinnate(toothed, 5), 320, 8, 5), chestnut=twigs(palmate(long_, 7), 275, 8, 5), oak=twigs(oak(), 170, 8, 9, whorl=2), willow=twigs(narrow(long_, .42), 155, 13, 18, spread=30, natural=.3),
        fir=bough(fir, 470, 21, 60, taper), hemlock=bough(fir, 340, 30, 68, lambda u: taper(u)*(.8+.3*math.sin(u*40)), stem=6), cedar=bough(cut('LeafSet019', -90), 460, 18, 52, taper, droop=8, natural=.3),
        pine=pine(), laurel=twigs(long_, 215, 8, 8, spread=46, whorl=2, natural=.35), floor=floor(), palm=palm(),
        linden_far=twigs(heart, 128, 11, 14, natural=.35))

def sheet(pictures, mode, across, name, **kw):
    out = Image.new(mode, (across*T, -(-len(pictures)//across)*T), (128, 128, 128, 0)[:len(mode)])
    for i, im in enumerate(pictures.values()): out.paste(im, (i % across*T, i//across*T))
    out.save(OUT/'trees_art'/name, method=6, **kw); return list(pictures)
if __name__ == '__main__':
    (OUT/'trees_art').mkdir(parents=True, exist_ok=True); L = leaves(); (OUT/'trees_art/bark.webp').unlink(missing_ok=True)
    head = dict(size=T, across=4, leaf=sheet(L, 'RGBA', 4, 'leaf.webp', quality=62, alpha_quality=55))
    k = [round(float((np.asarray(im)[..., 3] > 127).mean()), 2) for im in L.values()]
    (OUT/'trees_art/art.json').write_text(json.dumps(head)); print(dict(zip(L, k)), {p.name: p.stat().st_size//1024 for p in (OUT/'trees_art').iterdir()}, 'KB')
