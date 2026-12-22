"""Do the published gardens make sense? usage: python -m pipeline.yards.check SRC [...]
Reads only what the viewer reads, and compares it with streets, lanes, buildings, trees, doors and the drawn ground. Exit code 1 when a limit is passed."""
import json, sys, numpy as np, geopandas as gpd, shapely
from pipeline.common.grid import OUT, WORK, SRC, parse
from pipeline.yards.pack import Site, FENCES, SLABS, THINGS, GATE, K, REC, SHRUB, SW, SH, pieces, strip
from pipeline.streets.ways import polygons

def read(src):
    """Everything as one table of map coordinates: kind, a, b, height above sea at a and b, width, height, gate; and the size of the file."""
    h = json.loads((OUT/'yards/index.json').read_text()); f = OUT/'yards'/f'{src}.bin'; raw = f.read_bytes() if f.exists() else b''; n = h['tiles'].get(src, {}).get('n', 0)*REC.itemsize; r = np.frombuffer(raw[:n], REC); q = np.frombuffer(raw[n:], SHRUB); e0, n0 = parse(src)
    at = lambda v: np.c_[e0-h['pad']+v['x']*h['xz'], n0+SRC+h['pad']-v['z']*h['xz']]; a = at(r); b = a+np.c_[r['dx'], -r['dz'].astype(int)]/100; y = r['y']/100-10; p = at(q); g = (r['look'] & GATE > 0) & np.isin(r['kind'], [K[k] for k in FENCES])
    return np.r_[np.array(h['kinds'])[r['kind']], np.full(len(q), 'plants')], np.r_[a, p], np.r_[b, p], np.r_[y, q['y']/100-10], np.r_[y+r['dy']/50, q['y']/100-10], np.r_[r['w']*.05, SW[0]+(q['a'] >> 4)*SW[1]], np.r_[r['h']*.02, SH[0]+(q['b'] & 15)*SH[1]], np.r_[g, np.zeros(len(q), bool)], len(raw)
def check(src):
    kind, a, b, ya, yb, w, h, gate, size = read(src); S = Site(src); bad = 0
    if not len(kind): print(f'{src}: no gardens'); return 0
    fence = np.isin(kind, [*FENCES, 'wall']); hedge = kind == 'hedge'; plant = kind == 'plants'; still = np.hypot(*(b-a).T) < .02; line = np.where(still, shapely.points(a), shapely.linestrings(np.stack([a, b+still[:, None]*.01], 1))); up = fence | hedge | plant; thing = np.isin(kind, THINGS)
    def say(name, n, of, limit):
        nonlocal bad; f = n/max(of, 1); fail = f > limit and n > 4; bad += fail; print(f'  {"FAIL" if fail else "ok  "} {name}: {n} of {of} ({f:.2%}, limit {limit:.1%})')
    print(f'{src}: {len(kind)} things, {size/1e3:.0f} kB; ' + ', '.join(f'{k} {(kind == k).sum()}' for k in dict.fromkeys(kind)))
    half = np.where(hedge | plant, w/2, 0); body = shapely.buffer(line, np.maximum(half-.08, .01), quad_segs=2, cap_style='flat'); body = np.where(still, shapely.buffer(line, np.maximum(half-.08, .01), quad_segs=2), body)
    def over(shapes, g):
        """square metres of each shape that lie on g"""
        p = np.array(pieces(polygons(g)), object); i, j = shapely.STRtree(p).query(shapes, predicate='intersects'); return np.bincount(i, shapely.area(shapely.intersection(shapes[i], p[j])), len(shapes))
    for name, g in (('on a road', S.closed), ('on a sidewalk', S.paved), ('in a lane', S.lanes)): on = over(body[up | thing], g) > .02; say('fences, hedges, plants, things '+name, int(on.sum()), int((up | thing).sum()), .004); n = np.unique(kind[up | thing][on], return_counts=True); print('       ', *[f'{k} {v}' for k, v in zip(*n)]) if on.any() else None
    say('walks or drives on a road', int((over(shapely.buffer(line[(kind == 'walk') | (kind == 'drive')], .2), S.closed) > .1).sum()), int(((kind == 'walk') | (kind == 'drive')).sum()), .005)
    t = shapely.STRtree(shapely.buffer(S.fp, -.1)); i, _ = t.query(line[(fence | hedge) & ~still], predicate='intersects'); say('fences and hedges through a building', len(set(i)), int((fence | hedge).sum()), .003)
    i, _ = S.ttree.query(line[fence], predicate='dwithin', distance=.12); say('fences through a trunk', len(set(i)), int(fence.sum()), .003)
    d = S.doors[S.doors.drawn & (S.doors.x > S.e0) & (S.doors.x < S.e0+SRC) & (S.doors.y > S.n0) & (S.doors.y < S.n0+SRC)]; box = np.array([strip([(q.x+q.nx*.1, q.y+q.ny*.1), (q.x+q.nx*(q.depth+.7), q.y+q.ny*(q.depth+.7))], max(q.width, .8)/2-.1) for q in d.itertuples()], object); t = shapely.STRtree(box); i, j = t.query(body[up | thing], predicate='intersects'); say('doors with something before them', len(set(j)), len(box), .01)
    walk = shapely.buffer(line[np.isin(kind, ['walk', 'step'])], .35, cap_style='flat'); drive = shapely.buffer(line[kind == 'drive'], .9, cap_style='flat'); hard = np.r_[walk, drive]; t = shapely.STRtree(hard); i, _ = t.query(line[(fence & ~gate) | hedge], predicate='intersects'); say('fences and hedges across a walk or drive', len(set(i)), int((fence | hedge).sum()), .004)
    # one fence a line: nothing else runs along it within half a metre
    k = np.flatnonzero((fence | hedge) & ~gate & (np.hypot(*(b-a).T) > 1)); m = (a[k]+b[k])/2; t = shapely.STRtree(line[k]); i, j = t.query(shapely.points(m), predicate='dwithin', distance=.4); u = (b-a)[k]/np.hypot(*(b-a)[k].T)[:, None]; same = (i != j) & (np.abs((u[i]*u[j]).sum(1)) > .95); f = fence[k]; say('fences doubled', len(set(i[same & f[i] & f[j]])), int(f.sum()), .005)
    # walks: one end at the pavement, the other at a door or its steps
    g = gpd.read_parquet(WORK/'yards'/f'{src}_ground.parquet'); g = g[(g.kind == 'walk') & g.geometry.centroid.within(shapely.box(S.e0, S.n0, S.e0+SRC, S.n0+SRC)).to_numpy()].geometry.values; foot = shapely.points(np.c_[S.doors.x+S.doors.nx*S.doors.depth, S.doors.y+S.doors.ny*S.doors.depth].astype(float)) if len(S.doors) else np.zeros(0, object)
    if len(g): near = np.isin(np.arange(len(g)), shapely.STRtree(foot).query(g, predicate='dwithin', distance=.4)[0]); out = np.isin(np.arange(len(g)), shapely.STRtree(pieces(polygons([S.paved, S.closed]))).query(g, predicate='dwithin', distance=.4)[0]); front = (near | out) & ~np.array([shapely.dwithin(S.lanes, q, .8) for q in g], bool); say('front walks that miss the door or the sidewalk', int((front & ~(near & out)).sum()), int(front.sum()), .06)
    # fence ends: at another fence, a hedge, a house, a gate, a walk
    e = np.r_[a[fence & ~still], b[fence & ~still]]; own = np.tile(np.flatnonzero(fence & ~still), 2); t = shapely.STRtree(np.r_[line[(fence | hedge | thing)], S.fp, hard]); ids = np.r_[np.flatnonzero(fence | hedge | thing), np.full(len(S.fp)+len(hard), -1)]; i, j = t.query(shapely.points(e), predicate='dwithin', distance=.45); ok = np.zeros(len(e), bool); ok[i[ids[j] != own[i]]] = True; say('fence ends that meet nothing', int((~ok).sum()), len(e), .15)
    # on the ground as drawn (a wall may lift a fence)
    for name, k, lo, hi in (('fences and hedges off the ground', fence | hedge, -.12, .12), ('plants off the ground', plant, -.15, .25), ('paving under the ground', np.isin(kind, SLABS), -.02, 9)):
        v = ya[k]-S.G(a[k]); n = b[k]-a[k]; n = np.c_[-n[:, 1], n[:, 0]]/np.maximum(np.hypot(*n.T), .01)[:, None]; free = np.abs(S.G(a[k]+n*.4)-S.G(a[k]-n*.4)) < .25; say(name, int((((v < lo) | (v > hi)) & free).sum()), int(k.sum()), .03)
    return bad
if __name__ == '__main__': sys.exit(1 if sum(check(s) for s in sys.argv[1:]) else 0)
