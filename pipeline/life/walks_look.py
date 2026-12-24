"""Pictures of the walks table from above, over what the ground is.
usage: python -m pipeline.life.walks_look SRC [E N [METRES]] [--raw]     -> data/work/life/walks/look/SRC[_E_N].png (E N: the middle; without it the whole tile)
Grey road, light pavement, green apron, dark buildings, red things that stand. Ways by kind: blue sidewalk, green path, brown trail, magenta crossing (yellow: at a signal), orange square, white stairs, cyan seawall; pale = the band. Dots: black joints, red loose ends, yellow doors, violet spots with a stroke where they face."""
import sys, numpy as np, shapely
from PIL import Image, ImageDraw
from pipeline.common.footprints import footprints
from pipeline.common.grid import SRC, parse
from pipeline.life.walks_ground import HERE, things
from pipeline.streets.ways import of, parts
COLOUR = {0: (30, 80, 230), 1: (20, 150, 60), 2: (140, 90, 30), 3: (230, 20, 200), 4: (250, 130, 0), 5: (120, 120, 255), 6: (0, 170, 190), 7: (90, 190, 0), 8: (0, 110, 120), 9: (90, 0, 160), 10: (0, 0, 0)}
class Sheet:
    def __init__(s, c, metres, px=1500): s.k = px/metres*2; s.o = np.array([c[0]-metres/2, c[1]+metres/2]); s.box = shapely.box(c[0]-metres/2, c[1]-metres/2, c[0]+metres/2, c[1]+metres/2); s.im = Image.new('RGB', (px*2, px*2), (214, 222, 205)); s.d = ImageDraw.Draw(s.im, 'RGBA')
    def at(s, c): return [tuple(v) for v in (np.asarray(c)[:, :2]-s.o)*[s.k, -s.k]]
    def fill(s, g, col):
        for p in parts(shapely.intersection(shapely.make_valid(g), s.box)):
            if p.geom_type != 'Polygon': continue
            if not len(p.interiors): s.d.polygon(s.at(p.exterior.coords), fill=col); continue
            m = Image.new('1', s.im.size); d = ImageDraw.Draw(m); d.polygon(s.at(p.exterior.coords), fill=1)
            for i in p.interiors: d.polygon(s.at(i.coords), fill=0)
            s.im.paste(col, mask=m)
    def line(s, c, col, w=.25): s.d.line(s.at(c), fill=col, width=max(int(w*s.k), 1), joint='curve')
    def dot(s, c, r, col): x, y = s.at([c])[0]; r *= s.k; s.d.ellipse([x-r, y-r, x+r, y+r], fill=col)
    def save(s, f): f.parent.mkdir(parents=True, exist_ok=True); s.im.resize((s.im.width//2,)*2, Image.LANCZOS).save(f); print(f)
def ground(S, src):
    W = of(src)
    for k, c in (('rest', (190, 210, 170)), ('service', (170, 170, 176)), ('lanes', (150, 150, 158)), ('walk', (190, 212, 170)), ('paved', (238, 234, 224)), ('side', (238, 234, 224)), ('apron', (200, 214, 190)), ('path', (225, 220, 205)), ('plaza', (232, 224, 208)), ('gravel', (222, 208, 180)), ('trail', (205, 185, 150)), ('board', (210, 190, 160)), ('bike', (225, 190, 180)), ('track', (225, 190, 180))): S.fill(getattr(W, k), c)
    S.fill(W.closed, (128, 128, 134)); S.fill(shapely.multipolygons([p for g in footprints(src).geometry.values for p in parts(g) if p.geom_type == 'Polygon']), (80, 74, 84)); g, _, k, up = things(src); on = shapely.intersects(g, S.box) & (k != 'house')
    for q, u, w in zip(g[on], up[on], k[on]): S.fill(q, (240, 160, 160) if u else (200, 40, 30) if w != 'car' else (90, 40, 40))
def main(src, c=None, metres=None, raw=False):
    e0, n0 = parse(src); whole = c is None; c = c or (e0+SRC/2, n0+SRC/2); metres = metres or (SRC+60 if whole else 200); S = Sheet(c, metres, 2000 if whole else 1500); ground(S, src); r = .35 if not whole else 1.5
    if raw:
        from pipeline.life.walks_net import ends, raw as net
        n = net(src)
        for g, k in zip(n.g, n.kind): S.line(g.coords, COLOUR[int(k)], .25 if not whole else 1)
        _, u, d = ends(n.g)
        for p, v in zip(u, d): S.dot(p, r, (255, 0, 0) if v == 1 else (0, 0, 0))
    else:
        from pipeline.life.walks import load
        T = load(src)
        for q in T.ways:
            a, b = q.xy-q.n*q.band[:, :1], q.xy-q.n*q.band[:, 1:]; col = COLOUR[q.kind] if q.guard != 1 else (240, 200, 0); S.d.polygon(S.at(np.r_[a, b[::-1]]), fill=(*col, 70))
        for q in T.ways: S.line(q.xy, COLOUR[q.kind] if q.guard != 1 else (240, 200, 0), .14 if not whole else 1)
        for q in T.ways:
            for e, l in ((0, q.links[0]), (-1, q.links[1])): S.dot(q.xy[e], r*.6, (255, 0, 0) if not len(l) else (0, 0, 0))
        for d in T.doors: S.line([d.xy, d.at], (200, 170, 0), .1); S.dot(d.xy, r*.7, (255, 210, 0))
        for p in T.spots: a = np.radians(p.face); S.dot(p.xy, .25 if not whole else 1.5, (140, 40, 230)); S.line([p.xy, p.xy+np.array([np.sin(a), np.cos(a)])*.6], (140, 40, 230), .1)
    if not raw and (f := HERE/'cut'/f'{src}.npy').exists():
        for p in np.load(f): S.dot(p, r*.35, (255, 0, 120))
    S.save(HERE/'look'/(src+('' if whole else f'_{c[0]:.0f}_{c[1]:.0f}')+('_raw' if raw else '')+'.png'))
if __name__ == '__main__':
    a = [v for v in sys.argv[1:] if v[:2] != '--']; main(a[0], (float(a[1]), float(a[2])) if len(a) > 2 else None, float(a[3]) if len(a) > 3 else None, '--raw' in sys.argv)
