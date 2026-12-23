"""Do the published gardens make sense? usage: python -m pipeline.yards.check SRC [...]
Reads only what the viewer reads, and compares it with streets, lanes, buildings, trees, doors and the drawn ground. Exit code 1 when a limit is passed."""
import sys, numpy as np, geopandas as gpd, shapely
from pipeline.common.grid import WORK, SRC
from pipeline.yards.pack import Site, FENCES, SLABS, THINGS, GATE, VERGE, homes, lonely, parking, pieces, strip, unpack
from pipeline.streets.ways import polygons, U

def read(src):
    """Everything as one table of map coordinates: kind, a, b, height above sea at a and b, width, height, look; and the size of the file."""
    rows, size = unpack(src); v = np.array([r[1:] for r in rows], float).reshape(-1, 9); return np.array([r[0] for r in rows], 'U16'), v[:, :2], v[:, 2:4], v[:, 4], v[:, 5], v[:, 6], v[:, 7], v[:, 8].astype(int), size
def check(src):
    kind, a, b, ya, yb, w, h, look, size = read(src); S = Site(src); parking(S, homes(S)); bad = 0
    if not len(kind): print(f'{src}: no gardens'); return 0
    fence = np.isin(kind, [*FENCES, 'wall']); gate = np.isin(kind, FENCES) & (look & GATE > 0); hedge = kind == 'hedge'; plant = kind == 'plants'; still = np.hypot(*(b-a).T) < .02; line = np.where(still, shapely.points(a), shapely.linestrings(np.stack([a, b+still[:, None]*.01], 1))); up = fence | hedge | plant; thing = np.isin(kind, THINGS)
    def say(name, n, of, limit):
        nonlocal bad; f = n/max(of, 1); fail = f > limit and n > 4; bad += fail; print(f'  {"FAIL" if fail else "ok  "} {name}: {n} of {of} ({f:.2%}, limit {limit:.1%})')
    print(f'{src}: {len(kind)} things, {size/1e3:.0f} kB; ' + ', '.join(f'{k} {(kind == k).sum()}' for k in dict.fromkeys(kind)))
    half = np.where(hedge | plant, w/2, 0); body = shapely.buffer(line, np.maximum(half-.08, .01), quad_segs=2, cap_style='flat'); body = np.where(still, shapely.buffer(line, np.maximum(half-.08, .01), quad_segs=2), body)
    def over(shapes, g):
        """square metres of each shape that lie on g"""
        p = np.array(pieces(polygons(g)), object); i, j = shapely.STRtree(p).query(shapes, predicate='intersects'); return np.bincount(i, shapely.area(shapely.intersection(shapes[i], p[j])), len(shapes))
    for name, g in (('on a road', S.closed), ('on a sidewalk', S.paved), ('in a lane', S.lanes), ('in a car park', S.park.buffer(-VERGE-.05))): on = over(body[up | thing], g) > .02; say('fences, hedges, plants, things '+name, int(on.sum()), int((up | thing).sum()), .004); n = np.unique(kind[up | thing][on], return_counts=True); print('       ', *[f'{k} {v}' for k, v in zip(*n)]) if on.any() else None
    say('walks or drives on a road', int((over(shapely.buffer(line[(kind == 'walk') | (kind == 'drive')], .2), S.closed) > .1).sum()), int(((kind == 'walk') | (kind == 'drive')).sum()), .005)
    t = shapely.STRtree(shapely.buffer(S.fp, -.1)); i, _ = t.query(line[(fence | hedge) & ~still], predicate='intersects'); say('fences and hedges through a building', len(set(i)), int((fence | hedge).sum()), .003)
    i, _ = S.ttree.query(line[fence], predicate='dwithin', distance=.12); say('fences through a trunk', len(set(i)), int(fence.sum()), .003)
    d = S.doors[S.doors.drawn & (S.doors.x > S.e0) & (S.doors.x < S.e0+SRC) & (S.doors.y > S.n0) & (S.doors.y < S.n0+SRC)]; box = np.array([strip([(q.x+q.nx*.1, q.y+q.ny*.1), (q.x+q.nx*(q.depth+.7), q.y+q.ny*(q.depth+.7))], max(q.width, .8)/2-.1) for q in d.itertuples()], object); t = shapely.STRtree(box); i, j = t.query(body[up | thing], predicate='intersects'); say('doors with something before them', len(set(j)), len(box), .01)
    walk = shapely.buffer(line[np.isin(kind, ['walk', 'step'])], .35, cap_style='flat'); drive = shapely.buffer(line[kind == 'drive'], .9, cap_style='flat'); hard = np.r_[walk, drive]; t = shapely.STRtree(hard); i, _ = t.query(line[(fence & ~gate) | hedge], predicate='intersects'); say('fences and hedges across a walk or drive', len(set(i)), int((fence | hedge).sum()), .004)
    # one fence a line: nothing else runs along it within half a metre
    k = np.flatnonzero((fence | hedge) & ~gate & (np.hypot(*(b-a).T) > 1)); m = (a[k]+b[k])/2; t = shapely.STRtree(line[k]); i, j = t.query(shapely.points(m), predicate='dwithin', distance=.4); u = (b-a)[k]/np.hypot(*(b-a)[k].T)[:, None]; same = (i != j) & (np.abs((u[i]*u[j]).sum(1)) > .95); f = fence[k]; say('fences doubled', len(set(i[same & f[i] & f[j]])), int(f.sum()), .005)
    # walks: one end at the pavement, the other at a door or its steps
    g = gpd.read_parquet(WORK/'yards'/f'{src}_ground.parquet'); tile = shapely.box(S.e0, S.n0, S.e0+SRC, S.n0+SRC); green = U(shapely.intersection(g.geometry.values[g.kind.isin(['lawn', 'bed', 'patio'])], tile)); park = shapely.intersection(S.park, tile)
    say('square metres of car parks under lawns, beds and patios', round(shapely.area(shapely.intersection(green, park))), round(park.area), .01); g = g[(g.kind == 'walk') & g.geometry.centroid.within(shapely.box(S.e0, S.n0, S.e0+SRC, S.n0+SRC)).to_numpy()].geometry.values; foot = shapely.points(np.c_[S.doors.x+S.doors.nx*S.doors.depth, S.doors.y+S.doors.ny*S.doors.depth].astype(float)) if len(S.doors) else np.zeros(0, object)
    if len(g): near = np.isin(np.arange(len(g)), shapely.STRtree(foot).query(g, predicate='dwithin', distance=.4)[0]); out = np.isin(np.arange(len(g)), shapely.STRtree(pieces(polygons([S.paved, S.closed]))).query(g, predicate='dwithin', distance=.4)[0]); front = (near | out) & ~np.array([shapely.dwithin(S.lanes, q, .8) for q in g], bool); say('front walks that miss the door or the sidewalk', int((front & ~(near & out)).sum()), int(front.sum()), .06)
    # fence ends: at another fence, a hedge, a house, a gate, a walk
    e = np.r_[a[fence & ~still], b[fence & ~still]]; own = np.tile(np.flatnonzero(fence & ~still), 2); t = shapely.STRtree(np.r_[line[(fence | hedge | thing)], S.fp, hard]); ids = np.r_[np.flatnonzero(fence | hedge | thing), np.full(len(S.fp)+len(hard), -1)]; i, j = t.query(shapely.points(e), predicate='dwithin', distance=.45); ok = np.zeros(len(e), bool); ok[i[ids[j] != own[i]]] = True; say('fence ends that meet nothing', int((~ok).sum()), len(e), .15)
    inner = gate & (np.abs((a+b)/2-[S.e0+SRC/2, S.n0+SRC/2]).max(1) < SRC/2-3); say('gates with nothing beside them', int((lonely(kind, a, b, look, S.fp, .1) & inner).sum()), int(inner.sum()), .0)      # over the edge the next tile has the fence
    say('kilobytes over the 700 a tile may have', max(0, size//1000-700), 700, .0)
    k = kind == 'apron'; m = shapely.linestrings(np.stack([a[k], b[k]], 1)); wide = shapely.buffer(m, w[k]/2, cap_style='flat'); say('aprons without a kerb, by a post, drain or trunk, or on a lane', int((~shapely.dwithin(S.raised, shapely.points(a[k]), .05) | np.isin(np.arange(k.sum()), np.r_[S.posts.query(wide, predicate='dwithin', distance=.2)[0], S.ttree.query(wide, predicate='dwithin', distance=.3)[0]]) | shapely.intersects(S.lanes, m)).sum()), int(k.sum()), .0)
    # on the ground as drawn (a wall may lift a fence)
    for name, k, lo, hi in (('fences and hedges off the ground', fence | hedge, -.12, .12), ('plants off the ground', plant, -.15, .25), ('paving under the ground', np.isin(kind, SLABS), -.02, 9)):
        v = ya[k]-S.G(a[k]); n = b[k]-a[k]; n = np.c_[-n[:, 1], n[:, 0]]/np.maximum(np.hypot(*n.T), .01)[:, None]; free = np.abs(S.G(a[k]+n*.4)-S.G(a[k]-n*.4)) < .25; say(name, int((((v < lo) | (v > hi)) & free).sum()), int(k.sum()), .03)
    return bad
if __name__ == '__main__': sys.exit(1 if sum(check(s) for s in sys.argv[1:]) else 0)
