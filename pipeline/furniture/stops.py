"""Bus stops for the whole region: OpenStreetMap's, and TransLink's (pipeline.life.timetable) where OSM has none. Every stop that a bus line serves gets a pole of its own.
A pair is one stop: first the same number on the pole (up to SAME m apart, then the pole stands where TransLink says), then the nearest within NEAR m, one to one: a pole across the street belongs to the stop there.
A shelter, bench or bin only where OSM says so; TransLink's file has none of them."""
import json, os, numpy as np, geopandas as gpd, pandas as pd, shapely
from functools import lru_cache
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK
NEAR, SAME = 25., 120.
NAMED = dict(Northbound=0, Eastbound=90, Southbound=180, Westbound=270)
unit = lambda v: v/max(np.hypot(*v), 1e-9)

def served():
    """found(), kept in data/work/furniture/served.parquet: 20 s, and every tile of several steps asks for it."""
    k, *old = WORK/'furniture/served.parquet', WORK/'vec/gtfs_lines.parquet', WORK/'vec/gtfs_stops.parquet', __file__
    if k.exists() and all(not os.path.exists(o) or os.path.getmtime(o) < k.stat().st_mtime for o in old): return pd.read_parquet(k)
    d = found(); k.parent.mkdir(parents=True, exist_ok=True); part = k.with_suffix(f'.{os.getpid()}'); d.to_parquet(part, index=False); os.replace(part, k); return d

def found():
    """TransLink's stops with a bus on an ordinary weekday (no school buses): id, number, place, and the way the bus goes there (compass, nan if unknown)."""
    f = WORK/'vec/gtfs_lines.parquet'
    if not f.exists(): return pd.DataFrame(columns=['id', 'code', 'e', 'n', 'way'])
    L = gpd.read_parquet(f); L = L[L['mode'].eq('bus') & ~L.ref.str.match(r'8\d\d$')]; S = gpd.read_parquet(WORK/'vec/gtfs_stops.parquet').set_index('id'); by = {}
    for r in L.itertuples():
        for i in r.stops: by.setdefault(i, []).append(r.geometry)
    out = []
    for i, lines in by.items():
        if i not in S.index: continue
        p = np.array(S.geometry[i].coords[0]); say = NAMED.get(str(S.name[i]).split(' ')[0]) if 'name' in S else None; best = (np.inf, np.nan, False)
        for g in lines[:4]:                                          # each time the line passes: nearest, the named direction and the kerb on the right count
            if g is None: continue
            for part in shapely.get_parts(shapely.intersection(g, shapely.Point(p).buffer(40))):
                if part.geom_type != 'LineString' or part.length < 4: continue
                a = part.project(shapely.Point(p)); u, v = (np.array(part.interpolate(np.clip(a+x, 0, part.length)).coords[0]) for x in (-4, 4)); v = unit(v-u); q = np.array(part.interpolate(a).coords[0]); way = np.degrees(np.arctan2(*v)) % 360; left = (p-q) @ [v[1], -v[0]] < 0
                cost = np.hypot(*(p-q))+(8 if left else 0)+(0 if say is None else 40*(abs((way-say+180) % 360-180) > 75))
                if cost < best[0]: best = (cost, way, left)
        way = best[1]
        if best[2] and say is not None and abs((way-say+180) % 360-180) > 120: way = (way+180) % 360          # the name and the side of the street both say the other way: only the line back is drawn
        out.append((i, str(S.code[i]), *p, way))
    return pd.DataFrame(out, columns=['id', 'code', 'e', 'n', 'way'])

@lru_cache(1)
def table():
    """All stops of the region: e, n, tags (OSM's, or {}), id (TransLink's or None), way, real (does the point come from OSM?)."""
    tag = lambda s: json.loads(s) if isinstance(s, str) else {}
    i = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet', columns=['class', 'source_tags', 'geometry']); i = i[i['class'].eq('bus_stop') & i.geom_type.eq('Point')]
    d = gpd.read_parquet(WORK/'vec/osm_detail.parquet', columns=['kind', 'tags', 'geometry']); d = d[d.kind.eq('highway=bus_stop')]
    at = lambda g: shapely.get_coordinates(shapely.centroid(g.geometry.values)); P, Q = at(i), at(d); T = [tag(s) for s in i.source_tags]; k = [tag(s) for s in d.tags]
    if len(P) and len(Q):                                            # two readings of one map: the tags of the second, and what only it has
        far, j = cKDTree(P).query(Q); [T[b].update(k[a]) for a, b in enumerate(j) if far[a] < 4]; P = np.r_[P, Q[far >= 4]]; T += [k[a] for a in np.flatnonzero(far >= 4)]
    elif len(Q): P, T = Q, k
    O = pd.DataFrame(dict(e=P[:, 0], n=P[:, 1], tags=T, id=None, way=np.nan, real=True)); S = served()
    if not len(S): return O
    G = S[['e', 'n']].to_numpy(float); mine, own = {}, {}; num = {}
    for a, t in enumerate(T):
        for r in str(t.get('ref', '')).replace(',', ';').split(';'):
            if r.strip(): num.setdefault(r.strip(), []).append(a)
    def join(pairs):
        for _, s, a in sorted(pairs):
            if s not in mine and a not in own: mine[s] = a; own[a] = s
    join((np.hypot(*(P[a]-G[s])), s, a) for s, c in enumerate(S.code) for a in num.get(c, []) if np.hypot(*(P[a]-G[s])) < SAME)
    join((np.hypot(*(P[a]-G[s])), s, a) for s, q in enumerate(cKDTree(P).query_ball_point(G, NEAR)) for a in q)
    for s, a in mine.items():
        O.at[a, 'id'] = S.id[s]; O.at[a, 'way'] = S.way[s]
        if np.hypot(*(P[a]-G[s])) > NEAR: O.loc[a, ['e', 'n', 'real']] = [*G[s], False]
    new = S[~S.index.isin(list(mine))]; return pd.concat([O, pd.DataFrame(dict(e=new.e, n=new.n, tags=[{} for _ in range(len(new))], id=new.id, way=new.way, real=False))], ignore_index=True)

def kerbside(o, road, closed, reach=25.):
    """TransLink's points lie up to some metres off: to the kerb on the right of the bus, .6 m behind it. What already stands beside the road on that side stays."""
    out = o[['e', 'n']].to_numpy(float).copy(); edge = shapely.boundary(closed); shapely.prepare(closed)
    for k in np.flatnonzero(~o.real.to_numpy(bool)):
        p = out[k]; q, tan, *_ = road(p); w = o.way.iloc[k]; v = tan if np.isnan(w) else np.array([np.sin(np.radians(w)), np.cos(np.radians(w))])
        if v @ tan < 0: tan = -tan
        if abs(v @ tan) < .5: continue                               # the nearest road is not the bus's own
        right = np.array([tan[1], -tan[0]]) if not np.isnan(w) else unit(p-q); d = shapely.Point(p).distance(edge); inside = shapely.contains_xy(closed, *p)
        if not inside and (p-q) @ right > 0 and d < 3: continue
        on = shapely.get_coordinates(shapely.intersection(shapely.LineString([q, q+right*reach]), edge)); on = on[np.hypot(*(on-q).T) > 1.] if len(on) else on
        if len(on): out[k] = on[np.hypot(*(on-q).T).argmin()]+right*.6
    return out
