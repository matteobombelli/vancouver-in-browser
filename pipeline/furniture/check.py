"""python -m pipeline.furniture.check [furniture-folder]   (every tile that has a part)"""
import sys, json, pathlib, numpy as np, shapely
from pipeline.common.grid import OUT, ORIGIN, WORK
from pipeline.furniture import extras
from pipeline.furniture.pack import PARTS, CYCLE, OLD, KINDS, REC, Tile, signalled, compass, footprints
BEFORE = WORK/'S10/before/furniture.bin'                              # as it was before the newer kinds

folder = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else OUT/'furniture'
h = json.loads((folder/'furniture.json').read_text()); b_ = b = (folder/h['file']).read_bytes(); assert len(b) == h['count']*h['stride']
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

    # ---- the newer kinds (records from OLD on)
    k_, yy_, hd = kind[m], yy, d['heading'][m].astype(float)*360/256; ht = d['height'][m]*h['units']['height']
    new = ~np.isin(k_, KINDS[:OLD]); solid = ~np.isin(k_, extras.ATTACHED); ids = np.flatnonzero(solid)
    def foot(i):
        w, dp = extras.size(k_[i], ht[i])
        if k_[i] in ('fence', 'handrail'): w -= .3
        return extras.rect(*p[i], hd[i], w, dp)
    F = np.array([foot(i) for i in ids], object); n_ = new[ids]
    fp = shapely.STRtree(footprints(t))
    inb = len(set(fp.query(F[n_], predicate='intersects')[0]))
    kerbed = ~deck[ids] & n_
    onroad = int((shapely.distance(F[kerbed], t.closed) < .38).sum()) + int((shapely.distance(F[n_ & deck[ids]], t.deck) < .38).sum())
    tree = shapely.STRtree(F); a, b = tree.query(F, predicate='intersects'); a, b = a[a < b], b[a < b]
    hit = shapely.area(shapely.intersection(F[a], F[b])) > .004; a, b = a[hit], b[hit]
    mixed = n_[a] | n_[b]
    print(f'  newer kinds: {int(new.sum())} records | in carriageway or within 0.4 m of it {onroad} | in a building {inb} | overlapping {int(mixed.sum())} (older pairs among themselves {int((~mixed).sum())})')
    for i, j in zip(a[mixed][:5], b[mixed][:5]): print('    overlap', k_[ids[i]], k_[ids[j]], p[ids[i]].round(1))
    surf = G+.15*walk; g_ = np.flatnonzero(new & solid & (yy-G < 2.4))                      # higher is a deck or plaza
    anchor = int((np.abs(yy-surf)[g_] > .03).sum())
    skirt = .3; hang = 0
    for i in g_:
        c = shapely.get_coordinates(foot(i))[:4]; low = t.G(c)+.15*shapely.contains_xy(t.walk, *c.T)
        if k_[i] != 'grate': hang += bool((yy[i]-low > skirt+.03).any())
    print(f'  newer kinds floating or sunk > 3 cm at their anchor {anchor}; a corner hanging below the {skirt} m skirt {hang}')
    # signals: play the clock the shader plays; heads that are not red together must be near parallel
    ph = np.flatnonzero(k_ == 'phase'); C = np.array([c for c, *_ in J]); lead = np.arange(len(C))
    for i in range(len(C)):
        for j in range(i):
            if np.linalg.norm(C[i]-C[j]) < 30: lead[lead == lead[i]] = lead[j]
    own = lead[np.linalg.norm(p[ph][:, None]-C[None], axis=2).argmin(1)]; both = 0; T = extras.T
    for j in np.unique(own):
        q = ph[own == j]; code = d['height'][m][q].astype(int); n, k = code % 16, code//16; off = d['seed'][m][q].astype(float)
        now = np.arange(0, T, .1)[:, None]; u = (now+off-k*T/n) % T; go = u < T/n-2
        axis = (hd[q]+90) % 180; cross = np.abs((axis[:, None]-axis[None]+90) % 180-90) > 40
        both += bool(((go[:, :, None] & go[:, None, :]) & cross[None]).any())
    print(f'  signal phases on {len(ph)} poles (signal poles {int((k_ == "signal").sum())}), junctions ever green both ways {both}')

got = np.zeros(h['count'], REC); got[:] = np.frombuffer(b_, REC); was = np.fromfile(BEFORE, REC)
old = got[got['kind'] < OLD]
print('older kinds unchanged:', np.array_equal(np.sort(old), np.sort(was)), f'({len(old)} now, {len(was)} before)')
print('counts (r = from recorded data, i = invented):')
drawn_before = set(KINDS[:OLD])
for kk in KINDS:
    c = int((kind == kk).sum())
    if c: print(f'  {kk}: {c} {"r " + ("first wave" if kk in drawn_before else extras.REAL[kk]) if kk in drawn_before or kk in extras.REAL else "i"}')
