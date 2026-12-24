"""Where a trunk may stand, and the shortest way there for one that may not: never on a carriageway, lane, crossing, driveway, track, path, trail,
the concrete of a sidewalk, playing field, building, deck or water. A house-street tree stands in the grass between kerb and concrete, a downtown one in a pit by the kerb."""
import numpy as np, pandas as pd, geopandas as gpd, shapely
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from types import SimpleNamespace
from pipeline.common.grid import SRC, WORK, parse
from pipeline.common.landmarks import outline, low
from pipeline.streets.ways import of, flag, U, HALF
from pipeline.water.mask import masks
from pipeline.trees.detect import buildings, vec

KERB, STRIP, NEAR_KERB, GAP, MIN = .55, .8, 3.0, 3.0, 1.6
# a trunk moves at most so far, or goes; one the City has on its list is there for certain, so there our kerb or the tip of the crown must be what is off
FAR, FAR_CITY = 2.0, 3.6
# open ground (grass, yards) costs a street tree this many metres more than the strip by the kerb, and concrete by the kerb this many more than grass there
OPEN, PIT = 1.5, 1.5
TALL = 30.        # m; the treetop decks of the canyon parks are up to 20 m high
TRUNK = .4        # room for half a trunk beside a way
M, RES = 30, .25  # margin and cell of the raster of forbidden ground

class Land:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src); W = of(src); box = shapely.box(s.e0-60, s.n0-60, s.e0+SRC+60, s.n0+SRC+60); load = lambda name: vec(name, box)
        level0 = lambda g: pd.to_numeric(g.level, errors='coerce').fillna(0) == 0
        a = load('osm_roads'); bridge = a[flag(a, 'is_bridge') & ~flag(a, 'is_tunnel') & ~a['class'].isin(['steps'])]
        deck_half = bridge['class'].map({**HALF, 'service': 2.5}).fillna(2.)
        rail = load('osm_rail'); el = rail[flag(rail, 'is_bridge') & ~flag(rail, 'is_tunnel')]
        rail = rail[level0(rail) & ~flag(rail, 'is_tunnel') & ~flag(rail, 'is_bridge') & rail['class'].isin(['standard_gauge', 'subway'])]
        inf = load('osm_infrastructure'); pier = inf[inf['class'].eq('pier')]; cross = inf[inf['class'].eq('crossing') & (inf.geom_type == 'Point')]
        names = load('osm_names'); doors = names[names.kind.astype(str).str.startswith('entrance')]
        play = load('osm_land_use'); play = play[play['class'].isin(['pitch', 'track', 'tee', 'green', 'bunker', 'fairway']) & play.geom_type.str.contains('Polygon')]
        water = load('osm_water'); pond = water[~water['class'].isin(['ocean', 'bay', 'strait']) & water.geom_type.str.contains('Polygon') & (pd.to_numeric(water.level, errors='coerce').fillna(0) >= 0)]
        fp = buildings(src); marks = outline(); s.walls = shapely.STRtree(shapely.get_parts(np.asarray(fp.geometry.values, object))); s.decks = shapely.STRtree([g for g in shapely.get_parts(marks.intersection(box)) if g.area > 0])
        buf = lambda g, d: shapely.buffer(np.asarray(getattr(g, 'geometry', g).values if hasattr(g, 'columns') else g, object), d, quad_segs=3)
        near = W.closed.buffer(1.5, quad_segs=3)
        no = [W.closed.buffer(KERB, quad_segs=4), *buf([W.lanes, W.service, W.path, W.bike, W.gravel, W.board, W.trail, W.side, W.track], TRUNK), *[l.buffer(w+TRUNK) for l, w in W.steps],
              W.paved.difference(near).buffer(.2, quad_segs=2), *buf(rail, 2.6), *buf(load('city_railways'), 2.6), *buf(fp, .5), marks.buffer(.5), low(src).buffer(.5),
              *shapely.buffer(bridge.geometry.values, deck_half.to_numpy(float)), *buf(el, 4), *buf(pier[pier.geom_type.str.contains('Polygon')], .3), *buf(pier[pier.geom_type.str.contains('Line')], 1.8),
              *buf(cross, 3), *buf(doors, 1.5), *buf(pond, .3), *buf(play, -.4)]
        N = round((SRC+2*M)/RES); s.T = from_origin(s.e0-M, s.n0+SRC+M, RES, RES)
        paint = lambda gs, touched=False: rasterize(gs, (N, N), transform=s.T, dtype='u1', all_touched=touched) > 0 if (gs := [g for g in gs if g is not None and not g.is_empty]) else np.zeros((N, N), bool)
        s.no, s.walk, paved = paint(no, True), paint([W.walk]), paint([W.paved])
        s.sea = ndi.binary_dilation(masks(src)[0])            # 1 m nodes of the tile, row 0 = south
        edge = shapely.get_parts(shapely.segmentize(W.closed.boundary, 40)); xy = [shapely.get_coordinates(g) for g in edge]
        seg = np.concatenate([np.stack([c[:-1], c[1:]], 1) for c in xy]) if len(xy) else np.zeros((0, 2, 2)); s.kerbs = shapely.STRtree(shapely.linestrings(seg)) if len(seg) else None
        lines = shapely.get_parts(W.closed.buffer(STRIP, quad_segs=4).boundary)
        P = shapely.get_coordinates(shapely.segmentize(lines, .5)) if len(lines) else np.zeros((0, 2)); P = P[~s.forbidden(P)]
        s.strip = P; s.pit = s.on(paved, P)*PIT; s.strips = cKDTree(P) if len(P) else None

    def on(s, raster, P):
        n = len(raster); return raster[np.clip(((s.n0+SRC+M-P[:, 1])/RES).astype(int), 0, n-1), np.clip(((P[:, 0]-s.e0+M)/RES).astype(int), 0, n-1)]
    def on_walk(s, P): return s.on(s.walk, P)

    def forbidden(s, P):
        bad = s.on(s.no, P)
        j = np.round(P[:, 0]-s.e0).astype(int); i = np.round(P[:, 1]-s.n0).astype(int); k = (i >= 0) & (j >= 0) & (i < s.sea.shape[0]) & (j < s.sea.shape[1])
        bad[k] |= s.sea[i[k], j[k]]
        return bad

    def kerb(s, P):
        """Distance to the nearest kerb line."""
        out = np.full(len(P), 99.)
        if s.kerbs is not None and len(P): (i, _), d = s.kerbs.query_nearest(shapely.points(P), max_distance=20, all_matches=False, return_distance=True); out[i] = d
        return out


def place(land, t):
    """-> t with e, n moved where needed, plus shift, walk and street; and the dropped rows. City trees go first, then the tallest."""
    t = t.assign(order=~t.city.astype(bool)).sort_values(['order', 'height', 'e', 'n'], ascending=[True, False, True, True], kind='stable').drop(columns='order').reset_index(drop=True)
    P = t[['e', 'n']].to_numpy(float); R = t[['re', 'rn']].to_numpy(float)
    bad = land.forbidden(P)
    # the City's own point is the better start when the crown's top is over the road and the record is not
    use = bad & (np.hypot(*(R-P).T) <= 6) & ~land.forbidden(np.nan_to_num(R))
    start = np.where(use[:, None], R, P)
    stuck = land.forbidden(start)
    walk = land.on_walk(start)
    kerb = land.kerb(start)
    street = stuck | (walk & (kerb < NEAR_KERB))
    # open ground within reach of each trunk that has to move
    a = np.arange(-3.5, 3.6, .5); disc = np.array([(x, y) for x in a for y in a if x*x+y*y <= FAR_CITY**2])
    m = np.flatnonzero(stuck); Q = (start[m, None]+disc[None]).reshape(-1, 2)
    free = (~land.forbidden(Q) & ~land.on_walk(Q)).reshape(len(m), len(disc)); row = dict(zip(m.tolist(), range(len(m))))
    near = land.strips.query_ball_point(start[street], FAR_CITY) if land.strips and street.any() else []
    near = dict(zip(np.flatnonzero(street).tolist(), near))
    grid = {}; far = np.where(t.city, FAR_CITY, FAR)
    def clear(p, gap):
        i, j = int(p[0]//GAP), int(p[1]//GAP)
        return all((p[0]-x)**2+(p[1]-y)**2 >= gap*gap for a in (i-1, i, i+1) for b in (j-1, j, j+1) for x, y in grid.get((a, b), ()))
    out = np.full((len(t), 2), np.nan)
    for k in range(len(t)):
        got = None
        if street[k]:
            C = land.strip[near[k]] if len(near.get(k, ())) else np.zeros((0, 2)); cost = np.hypot(*(C-start[k]).T)+(land.pit[near[k]] if len(C) else 0)
            if stuck[k]:
                O = start[k]+disc[free[row[k]]]; C = np.r_[C, O]; cost = np.r_[cost, np.hypot(*(O-start[k]).T)+OPEN]
            else:                                            # only tidy it into the row if the row is right there
                C, cost = C[cost <= NEAR_KERB], cost[cost <= NEAR_KERB]
            for c in np.argsort(cost, kind='stable'):
                if cost[c] > far[k]+PIT: break
                if np.hypot(*(C[c]-start[k])) <= far[k] and clear(C[c], GAP): got = C[c]; break
        if got is None and not stuck[k] and clear(start[k], MIN): got = start[k]
        if got is None: continue
        out[k] = got; grid.setdefault((int(got[0]//GAP), int(got[1]//GAP)), []).append((got[0], got[1]))
    keep = np.isfinite(out[:, 0])
    t = t.assign(shift=np.hypot(*(out-P).T), e0_=P[:, 0], n0_=P[:, 1], stuck=stuck)
    t['e'], t['n'] = out[:, 0], out[:, 1]; lost, t = t[~keep], t[keep].reset_index(drop=True)
    P = out[keep]; t['room'] = 99.; t['walk'] = land.on_walk(P); t['kerb'] = land.kerb(P); t['street'] = t.kerb < NEAR_KERB
    # a crown does not grow through a wall, and a big tree does not stand in a slit between two houses
    if len(P) and len(land.walls):
        i, d = land.walls.query_nearest(shapely.points(P), all_matches=False, return_distance=True); gap = np.full(len(P), 99.); gap[i[0]] = d
        t['room'] = np.maximum(gap+.5, np.minimum(.42*t.radius, 3)); t['radius'] = np.minimum(t.radius, t.room); t['height'] = np.where(t.city, t.height, np.minimum(t.height, 6+6*gap))
    # nor through a landmark's deck: a small tree beside one keeps its crown off it, a tall conifer carries it above (pack.py)
    t['deck'] = 99.
    if len(P) and len(land.decks):
        i, d = land.decks.query_nearest(shapely.points(P), max_distance=15, all_matches=False, return_distance=True); t.loc[i[0], 'deck'] = d
        low_ = (t.deck < t.radius) & (t.height < TALL); t.loc[low_, 'radius'] = np.maximum(t.deck[low_], .8); t.loc[low_, 'room'] = t.radius[low_]
    return t, lost
