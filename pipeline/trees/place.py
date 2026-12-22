"""Where a trunk may stand, and the shortest way there for one that may not: never on a carriageway, lane, crossing, driveway,
track, building, deck or water; a street tree goes to the planting strip 0.8 m behind the kerb."""
import numpy as np, pandas as pd, shapely
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC, parse
from pipeline.common.landmarks import outline, low
from pipeline.ground.paint import HALF, LANE_HALF
from pipeline.streets.pack import vectors, surfaces, polygons, U
from pipeline.water.mask import masks
from pipeline.trees.detect import buildings

KERB, STRIP, NEAR_KERB, REACH, GAP, MIN = .55, .8, 3.0, 6.0, 3.0, 1.6
# a moved trunk goes to the strip if it can; open ground (grass, yards) costs this many metres more
OPEN = 1.5

class Land:
    def __init__(s, src):
        s.src = src; s.e0, s.n0 = parse(src)
        load, r = vectors(src)
        _, closed, walk = surfaces(load, r)
        flag = lambda g, c: g[c].astype(str).eq('True') if c in g else np.zeros(len(g), bool)
        ground = lambda g: (pd.to_numeric(g.level, errors='coerce').fillna(0) == 0) & ~flag(g, 'is_tunnel')
        sub = r.subclass.astype(str); w = pd.to_numeric(r.width, errors='coerce')
        parcels = load('city_property_parcel_polygons'); parcels = U(parcels[parcels.geom_type.str.contains('Polygon')].geometry)
        alley = sub.eq('alley')
        lanes = U([U(shapely.buffer(load('city_lanes').geometry.values, LANE_HALF+1)),                    # as surfaces() has them
                   U(shapely.buffer(r.geometry[alley].values, np.where(w[alley].notna(), w[alley]/2, LANE_HALF)))]).difference(parcels)
        # every road line, also where no right-of-way was cut for it (parks), then driveways and aisles
        drive = r['class'].isin([*HALF, 'motorway'])
        half = np.minimum(np.where(w[drive].notna(), w[drive]/2, r['class'][drive].map(HALF).fillna(7)).astype(float), np.where(r['class'][drive] == 'motorway', 7, 3.5))
        service = r['class'].eq('service') & ~alley
        a = load('osm_roads'); bridge = a[flag(a, 'is_bridge') & ~flag(a, 'is_tunnel') & ~a['class'].isin(['steps'])]
        deck_half = bridge['class'].map({**HALF, 'motorway': 7, 'service': 2.5}).fillna(2.)
        rail = load('osm_rail'); el = rail[flag(rail, 'is_bridge') & ~flag(rail, 'is_tunnel')]
        rail = rail[ground(rail) & ~flag(rail, 'is_bridge') & rail['class'].eq('standard_gauge')]
        inf = load('osm_infrastructure'); pier = inf[inf['class'].eq('pier')]; cross = inf[inf['class'].eq('crossing') & (inf.geom_type == 'Point')]
        names = load('osm_names'); doors = names[names.kind.astype(str).str.startswith('entrance')]
        water = load('osm_water'); pond = water[~water['class'].isin(['ocean', 'bay', 'strait']) & water.geom_type.str.contains('Polygon') & (pd.to_numeric(water.level, errors='coerce').fillna(0) >= 0)]
        fp = buildings(src)
        buf = lambda g, d: shapely.buffer(np.asarray(g.geometry.values, object), d, quad_segs=4)
        no = dict(
            road=closed.buffer(KERB, quad_segs=4),
            lane=U([lanes.buffer(.3, quad_segs=2), U(shapely.buffer(r.geometry[drive].values, half, quad_segs=4)), U(buf(r[service], 2.2))]),
            rail=U([U(buf(rail, 2.6)), U(buf(load('city_railways'), 2.6))]),
            building=U([U(buf(fp, .5)), outline().buffer(.5), low(src).buffer(.5)]),
            deck=U([U(shapely.buffer(bridge.geometry.values, deck_half.to_numpy(float))), U(buf(el, 4)), U(buf(pier[pier.geom_type.str.contains('Polygon')], .3)), U(buf(pier[pier.geom_type.str.contains('Line')], 1.8))]),
            crossing=U([U(buf(cross, 3)), U(buf(doors, 1.5))]),
            water=U(buf(pond, .3)))
        box = shapely.box(s.e0-30, s.n0-30, s.e0+SRC+30, s.n0+SRC+30)
        s.no = shapely.STRtree(np.array(polygons([shapely.intersection(g, box) for g in no.values()]), object))
        s.sea = ndi.binary_dilation(masks(src)[0])            # 1 m nodes of the tile, row 0 = south
        s.walk, s.closed = walk, closed
        for g in (walk, closed): shapely.prepare(g)
        lines = shapely.get_parts(closed.buffer(STRIP, quad_segs=4).boundary)
        P = shapely.get_coordinates(shapely.segmentize(lines, .5)) if len(lines) else np.zeros((0, 2))
        s.strip = P[~s.forbidden(P)]; s.strips = cKDTree(s.strip) if len(s.strip) else None

    def forbidden(s, P):
        bad = np.zeros(len(P), bool)
        if not len(P): return bad
        bad[s.no.query(shapely.points(P), predicate='intersects')[0]] = True
        j = np.round(P[:, 0]-s.e0).astype(int); i = np.round(P[:, 1]-s.n0).astype(int); k = (i >= 0) & (j >= 0) & (i < s.sea.shape[0]) & (j < s.sea.shape[1])
        bad[k] |= s.sea[i[k], j[k]]
        return bad

    def on_walk(s, P): return shapely.contains_xy(s.walk, P[:, 0], P[:, 1]) if len(P) else np.zeros(0, bool)

def place(land, t):
    """-> t with e, n moved where needed, plus shift and walk; dropped rows left out. City trees go first, then the tallest."""
    t = t.assign(order=~t.city.astype(bool)).sort_values(['order', 'height', 'e', 'n'], ascending=[True, False, True, True], kind='stable').drop(columns='order').reset_index(drop=True)
    P = t[['e', 'n']].to_numpy(float); R = t[['re', 'rn']].to_numpy(float)
    bad = land.forbidden(P)
    # the City's own point is the better start when the crown's top is over the road and the record is not
    use = bad & (np.hypot(*(R-P).T) <= REACH) & ~land.forbidden(np.nan_to_num(R))
    start = np.where(use[:, None], R, P)
    stuck = land.forbidden(start)
    walk = land.on_walk(start)
    kerb = np.full(len(t), np.inf)
    if walk.any(): kerb[walk] = shapely.distance(shapely.points(start[walk]), land.closed)
    street = stuck | (walk & (kerb < NEAR_KERB))
    # open ground within reach of each trunk that has to move
    a = np.arange(-REACH, REACH+1, 1.); disc = np.array([(x, y) for x in a for y in a if x*x+y*y <= REACH*REACH])
    m = np.flatnonzero(stuck); Q = (start[m, None]+disc[None]).reshape(-1, 2)
    free = (~land.forbidden(Q) & ~land.on_walk(Q)).reshape(len(m), len(disc)); row = dict(zip(m.tolist(), range(len(m))))
    near = land.strips.query_ball_point(start[street], REACH) if land.strips and street.any() else []
    near = dict(zip(np.flatnonzero(street).tolist(), near))
    grid = {}
    def clear(p, gap):
        i, j = int(p[0]//GAP), int(p[1]//GAP)
        return all((p[0]-x)**2+(p[1]-y)**2 >= gap*gap for a in (i-1, i, i+1) for b in (j-1, j, j+1) for x, y in grid.get((a, b), ()))
    out = np.full((len(t), 2), np.nan)
    for k in range(len(t)):
        got = None
        if street[k]:
            C = land.strip[near[k]] if len(near.get(k, ())) else np.zeros((0, 2)); cost = np.hypot(*(C-start[k]).T)
            if stuck[k]:
                O = start[k]+disc[free[row[k]]]; C = np.r_[C, O]; cost = np.r_[cost, np.hypot(*(O-start[k]).T)+OPEN]
            else:                                            # only tidy it into the row if the row is right there
                C, cost = C[cost <= NEAR_KERB], cost[cost <= NEAR_KERB]
            for c in np.argsort(cost, kind='stable'):
                if np.hypot(*(C[c]-P[k])) <= REACH and clear(C[c], GAP): got = C[c]; break
        if got is None and not stuck[k] and clear(start[k], MIN): got = start[k]
        if got is None: continue
        out[k] = got; grid.setdefault((int(got[0]//GAP), int(got[1]//GAP)), []).append((got[0], got[1]))
    keep = np.isfinite(out[:, 0])
    t = t.assign(shift=np.hypot(*(out-P).T), e0_=P[:, 0], n0_=P[:, 1], stuck=stuck)
    t['e'], t['n'] = out[:, 0], out[:, 1]
    return t[keep].reset_index(drop=True), t[~keep]
