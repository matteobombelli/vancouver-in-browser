"""Pictures of the road network from above, over what is really painted, to look at.  usage: python -m pipeline.life.roads_look E,N,SIZE OUT.png [lanes|turns|routes ...]      SIZE in metres; default everything but routes
Lanes: grey street, blue motorway, brown lane or drive, green bicycle, purple bus; pale red ground: shared by both directions. Turns: dark straight on, orange left, blue right, magenta U.
Dots at the end of a lane: signal by its axis (red, green, blue, yellow), ring = for people only, white square stop, black square all-way stop, white triangle gives way, black cross dead end. Grey boxes: parked cars."""
import sys, numpy as np, shapely
from PIL import Image, ImageDraw
from pipeline.common.grid import SRC, WORK, parse
from pipeline.life.lanes import REGION
from pipeline.life import table
from pipeline.life.painted import kept
def ground(t):
    """Carriageway and paint of a tile as streets/pack.py makes them."""
    def make():
        from pipeline.bridges.over import carried
        from pipeline.streets.pack import paint, vectors
        from pipeline.streets.ways import of
        load, r = vectors(t); W = of(t); m, _ = paint(load, r, W.road, W.closed, carried(t, r)); return dict(road=W.road, **{k: m[k] for k in ('white', 'yellow', 'green')})
    from pathlib import Path; here = Path(__file__).parents[1]; return kept('ground', t, [here/'streets/pack.py', WORK/'ways'/f'{t}.parquet'], make)
def net(t):
    """A tile's table with map coordinates: (arrays, xy, z, note)."""
    from pipeline.life.roads import notes, staged
    A = staged(lambda: table.read('roads', t))
    if not A: return None
    e, n = parse(t); xy = A['xz']*.05*[1, -1]+[e+SRC/2, n+SRC/2]; note = notes()[t]; return A, xy, A['y']*.025-50, note
def look(E, N, size, out, what=('lanes', 'turns')):
    px = 1600; k = px*2/size; im = Image.new('RGB', (px*2, px*2), (206, 212, 200)); D = ImageDraw.Draw(im, 'RGBA'); box = shapely.box(E-size/2, N-size/2, E+size/2, N+size/2); P = lambda c: [tuple(q) for q in np.c_[(c[:, 0]-E+size/2)*k, (N+size/2-c[:, 1])*k]]
    T = [t for t in sorted(REGION) if shapely.box(*parse(t), *(np.array(parse(t))+SRC)).intersects(box)]; hue = dict(road=(150, 150, 152), white=(245, 245, 245), yellow=(250, 205, 60), green=(110, 190, 120))
    for t in T:
        G = ground(t)
        for name, c in hue.items():
            for g in shapely.get_parts(shapely.intersection(G[name], box)):
                if g.geom_type != 'Polygon' or g.is_empty: continue
                D.polygon(P(shapely.get_coordinates(g.exterior)), fill=c)
                if name == 'road': [D.polygon(P(shapely.get_coordinates(h)), fill=(206, 212, 200)) for h in g.interiors]
        from pipeline.life.lanes import parked
        [D.polygon(P(b), fill=(105, 105, 115)) for b in parked(t, True) if abs(b[0, 0]-E) < size and abs(b[0, 1]-N) < size]
    w = max(int(.16*k), 2); near = [t for t in sorted(REGION) if max(abs(parse(t)[0]+SRC/2-E), abs(parse(t)[1]+SRC/2-N)) < SRC/2+size/2+200]
    hues = {0: (40, 40, 40), 2: (20, 60, 200), 3: (120, 70, 20), 4: (120, 70, 20), 5: (0, 130, 40), 6: (130, 0, 160)}; turn = [(30, 30, 30, 150), (235, 110, 0, 200), (0, 100, 235, 200), (230, 0, 200, 220)]; axes = [(230, 30, 30), (0, 170, 60), (30, 80, 240), (240, 200, 0)]
    def arrow(c, col, s=1.):
        j = len(c)//2; v = c[j]-c[j-1]; L = np.hypot(*v); m = (c[j]+c[j-1])/2; v = v/max(L, 1e-6); n = np.array([-v[1], v[0]]); D.polygon(P(np.array([m+v*s, m-v*s*.6+n*s*.55, m-v*s*.6-n*s*.55])), fill=col)
    for t in near:
        R = net(t)
        if R is None: continue
        A, xy, z, note = R; f = A['first']; lo, hi = np.minimum.reduceat(xy, f[:-1]), np.maximum.reduceat(xy, f[:-1]); on = np.flatnonzero((hi > [E-size/2, N-size/2]).all(1) & (lo < [E+size/2, N+size/2]).all(1))
        if 'routes' in what:
            for i in np.unique(A['bus'][:, 0]):
                if i in set(on): D.line(P(xy[f[i]:f[i+1]]), fill=(255, 0, 120, 150), width=w*4)
            for i, d in A['stop'][:, :2]:
                if i in set(on): c = xy[f[i]:f[i+1]]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; q = P(np.array([[np.interp(d/10, s, c[:, 0]), np.interp(d/10, s, c[:, 1])]]))[0]; r = .9*k; D.ellipse([q[0]-r, q[1]-r, q[0]+r, q[1]+r], fill=(255, 0, 120), outline=(255, 255, 255), width=w)
        for i in on[np.argsort(A['kind'][on] == 1)]:
            c = xy[f[i]:f[i+1]]; K = int(A['kind'][i])
            if K == 1:
                if 'turns' in what: D.line(P(c), fill=turn[A['turn'][i]], width=w, joint='curve')
                continue
            if 'lanes' not in what: continue
            if A['against'][i] != 0xffffffff: D.line(P(c), fill=(255, 70, 70, 60), width=int(A['width'][i]*.1*k))
            D.line(P(c), fill=hues[K], width=w, joint='curve'); arrow(c, hues[K]); e = A['end'][i]; q = np.array(P(c[-1:])[0]); r = .6*k; b = [q[0]-r, q[1]-r, q[0]+r, q[1]+r]
            if e in (1, 7): D.ellipse(b, fill=axes[A['sig'][i, 1] % 4] if e == 1 else (255, 255, 255), outline=axes[A['sig'][i, 1] % 4], width=w)
            elif e in (2, 4): D.rectangle(b, fill=(255, 255, 255) if e == 2 else (0, 0, 0), outline=(200, 0, 0), width=max(w//2, 1))
            elif e == 3: D.polygon([(b[0], b[1]), (b[2], b[1]), (q[0], b[3])], fill=(255, 255, 255), outline=(200, 0, 0))
            elif e == 5: D.line([(b[0], b[1]), (b[2], b[3])], fill=(0, 0, 0), width=w); D.line([(b[0], b[3]), (b[2], b[1])], fill=(0, 0, 0), width=w)
    im.resize((px, px), Image.LANCZOS).save(out)
if __name__ == '__main__': e, n, s = map(float, sys.argv[1].split(',')); look(e, n, s, sys.argv[2], sys.argv[3:] or ('lanes', 'turns'))
