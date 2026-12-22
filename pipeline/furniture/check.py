"""python -m pipeline.furniture.check [furniture-folder]   (every tile that has a part)"""
import sys, json, pathlib, numpy as np, shapely
from pipeline.common.grid import OUT, ORIGIN
from pipeline.furniture.pack import PARTS, CYCLE, Tile, signalled, compass

folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT/'furniture'
h = json.loads((folder/'furniture.json').read_text()); b = (folder/h['file']).read_bytes(); assert len(b) == h['count']*h['stride']
d = np.frombuffer(b, np.dtype({'names': [f[0] for f in h['fields']], 'formats': [f[1] for f in h['fields']], 'offsets': [f[2] for f in h['fields']], 'itemsize': h['stride']}))
x, y, z = (h['origin'][i]+h['scale']*d[k].astype(float) for i, k in enumerate('xyz'))
xy = np.c_[x+ORIGIN[0], ORIGIN[1]-z]; kind = np.array(h['units']['kind'])[d['kind']]
for f in sorted(PARTS.glob('*.npy')):
    t = Tile(f.stem); m = (np.abs(xy-[t.e0+750, t.n0+750]) < 760).all(1); p, yy = xy[m], y[m]; G = t.G(p); deck = yy-G > 2.5
    road = np.where(deck, shapely.contains_xy(t.deck, *p.T), shapely.contains_xy(t.closed, *p.T))
    deep = road & ~deck & (shapely.distance(shapely.boundary(t.closed), shapely.points(p)) > 2)
    bike = ~deck & shapely.contains_xy(t.cycle.buffer(CYCLE-.05), *p.T)
    walk = ~deck & shapely.contains_xy(t.walk, *p.T)
    err = yy-(G+.15*walk); err = err[~deck]
    print(f.stem, 'items', len(p), '| in carriageway (incl. painted bike lanes and crosswalks)', int(road.sum()), f'of which >2 m {int(deep.sum())}', '| on a cycle track', int(bike.sum()))
    print(f'  height over surface: {int((np.abs(yy-(G+.15*walk))[~deck] > .05).sum())} off by >5 cm, {int((walk[~deck] & (err < -.05)).sum())} sunk in a sidewalk of {int(walk.sum())}; on a deck {int(deck.sum())}')
    # signals: every arriving direction has a head facing it, and no head faces traffic that never comes
    J = list(signalled(t)); C = np.array([c for c, *_ in J])
    heads = np.flatnonzero(np.isin(kind[m], ['signal', 'beacon'])); travel = (d['heading'][m][heads].astype(float)*360/256+90) % 360
    owner = np.linalg.norm(p[heads][:, None]-C[None], axis=2).argmin(1)
    want = got = wrong = bad = 0
    for k, (c, typ, main, _) in enumerate(J):
        come = [compass(next(q[0] for q in l if q[3])[None])[0] for l in main if any(q[3] for q in l)]
        have = travel[owner == k]; near = lambda a, B: any(abs((a-v+180) % 360-180) < 20 for v in B)
        hit = sum(near(a, have) for a in come); extra = sum(not near(a, come) for a in have)
        want += len(come); got += hit; wrong += extra; bad += hit < len(come) or extra > 0
    print(f'  signals: {len(J)} junctions, {want} arrival directions, {got} with a head, {wrong} heads facing no traffic, {bad} junctions wrong')
