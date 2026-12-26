"""Which mapped roads carry traffic, joined to a network once for the whole region: net() -> dict, kept in data/work/life/roads/net.
part:   the pieces between two nodes, arrays: row (of osm_roads), a, b (nodes), geometry as the map has it, turned so that one-way traffic runs a -> b
chain:  parts that follow each other without a junction or a change: list of (part, runs a -> b?) from node to node; way: class, name, sub, link, bridge, tunnel, one (all the same along a chain)
node:   x, y          ring: chains of a roundabout -> its number
Left out: driveways, parking aisles, indoor ways, tracks, what is closed or not built, service roads and back lanes that lead nowhere, TomTom's extra roads ('unknown')."""
import re, numpy as np, pandas as pd, geopandas as gpd, shapely
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from pipeline.common.grid import WORK
from pipeline.life.painted import kept
STREET = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'living_street']
BIG = STREET[:4]
def on_route():
    """The bus routes of the region's own network, night buses included, school buses not."""
    R = gpd.read_parquet(WORK/'vec/osm_routes.parquet'); return R[R['mode'].isin(['bus', 'trolleybus']) & R.network.eq('Translink') & ~R.ref.astype(str).str.match(r'8\d\d') & ~R.geometry.is_empty & R.geometry.notna()]
def holes(r):
    """Where a main street is dug up beside a divided road, the map leaves out the few metres between its two halves. -> rows that close them, one a direction"""
    k = np.flatnonzero(r['class'].isin(BIG[1:]) & r.name.notna() & ~r.is_link); ends, at, new = {}, {}, []
    for i in k:
        c = shapely.get_coordinates(r.geometry.iloc[i]); o = r.oneway.iloc[i]; c = c[::-1] if o < 0 else c; b = re.sub(r'^(West|East|North|South) ', '', r.name.iloc[i])
        for q in c: at.setdefault((b, *q.round(2)), set()).add(i)
        for d in [c] if o else [c, c[::-1]]: ends.setdefault(b, []).append((i, d[-1], d[-1]-d[-2], d[0], d[1]-d[0]))
    dug = r.is_under_construction.to_numpy(); alone = lambda b, p: len(at[(b, *p.round(2))]) == 1; unit = lambda v: v/np.hypot(*v)
    for b, L in ends.items():
        for i, p, v, _, _ in L:
            for j, _, _, q, u in L:
                if i != j and (dug[i] or dug[j]) and 4 < np.hypot(*(q-p)) < 34 and unit(v)@unit(u) > .85 and unit(v)@unit(q-p) > .8 and alone(b, p) and alone(b, q): x = r.iloc[[i]].copy(); x['geometry'] = [shapely.linestrings([p, q])]; x['oneway'] = 1; new.append(x)
    return new
def make(bikes=False):
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet'); r['row'] = np.arange(len(r)); sub = r.subclass.astype(str)
    shut = r.is_abandoned | r.is_indoor | r.is_under_construction & ~(r['class'].isin(BIG) & r.name.notna())          # a main street dug up for some months still counts
    if bikes: r = r[~shut & r['class'].eq('cycleway') & ~r.is_tunnel].reset_index(drop=True)
    else:
        car = r['class'].isin(STREET) | r['class'].eq('service') & ~sub.isin(['driveway', 'parking_aisle']) & ~r.is_tunnel; no = np.flatnonzero(~(car & ~shut) & r['class'].isin([*STREET, 'service', 'unknown'])); bus = np.zeros(len(r), bool)
        mid = lambda x: shapely.line_interpolate_point(r.geometry.values[no], x, normalized=True); T = shapely.STRtree(shapely.get_parts(on_route().geometry.values)); ok = np.ones(len(no), bool)
        for x in (.2, .5, .8): m = np.zeros(len(no), bool); m[T.query(mid(x), predicate='dwithin', distance=.5)[0]] = True; ok &= m
        t = gpd.read_parquet(WORK/'vec/gtfs_lines.parquet'); T = shapely.STRtree(t.geometry.values[t['mode'] == 'bus']); far = shapely.length(r.geometry.values[no]) > 10          # and what TransLink's own drawing of them follows
        for x in (.2, .5, .8): m = np.zeros(len(no), bool); m[T.query(mid(x), predicate='dwithin', distance=3.)[0]] = True; far &= m
        bus[no[ok | far]] = True; r['bus'] = bus; r = r[~shut & car | bus].reset_index(drop=True)          # what only buses use: loops at the stations
    if not bikes: r = pd.concat([r, *holes(r)], ignore_index=True)
    sub = r.subclass.astype(str).to_numpy(object)
    if bikes: sub[:] = ''
    else: sub[r.bus.to_numpy()] = 'bus'; r.loc[r.bus, 'class'] = 'service'
    g = r.geometry.values.copy(); back = (r.oneway < 0).to_numpy(); g[back] = shapely.reverse(g[back]); c, i = shapely.get_coordinates(g, return_index=True)
    _, inv, n = np.unique(np.round(c*100).astype('i8'), axis=0, return_inverse=True, return_counts=True); inv = inv.ravel(); end = np.r_[True, i[1:] != i[:-1]] | np.r_[i[1:] != i[:-1], True]
    ends = np.bincount(inv, end, len(n)) > 0; stop = end | ends[inv] | (n[inv] > 1); k = np.flatnonzero(stop); s = i[k[1:]] == i[k[:-1]]; A, B = k[:-1][s], k[1:][s]          # a part runs from coordinate A to B
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; L = L[B]-L[A]; ok = L > .05
    for u, v in zip(A[~ok], B[~ok]):          # too short to be a road: its two ends become one node (Phibbs Exchange: the buses' way in starts 1 cm beside Main Street)
        if inv[u] != inv[v]: m = inv == inv[v]; c[m] = c[u]; inv[m] = inv[u]
    A, B, L = A[ok], B[ok], L[ok]
    a, b, row = inv[A], inv[B], i[A]; soft = (r['class'].eq('service') & (sub != 'bus')).to_numpy()[row]; stub = np.zeros(len(a), bool) if bikes else soft | (r.name.isna().to_numpy()[row] & (L < 25)); live = np.ones(len(a), bool)
    while True:                                                      # what leads nowhere
        deg = np.bincount(a[live], minlength=len(n))+np.bincount(b[live], minlength=len(n)); dead = live & stub & ((deg[a] < 2) | (deg[b] < 2) | (a == b) & (deg[a] < 4))
        if not dead.any(): break
        live[dead] = False
    A, B, a, b, row = A[live], B[live], a[live], b[live], row[live]; at = np.zeros((len(n), 2)); at[inv] = c
    same = pd.DataFrame(dict(c=r['class'], n=r.name.fillna(''), s=sub, l=r.is_link, b=r.is_bridge | (r.level > 0), t=r.is_tunnel, o=r.oneway != 0)).iloc[row].reset_index(drop=True); key = same.groupby(list(same)).ngroup().to_numpy(); one = same.o.to_numpy()
    touch = [[] for _ in range(len(n))]
    for j, (u, v) in enumerate(zip(a, b)): touch[u].append((j, 0)); touch[v].append((j, 1))
    def on(j, e):
        """The part that goes on from end e of part j, and the end one comes to it."""
        t = touch[b[j] if e else a[j]]
        if len(t) != 2: return None
        k, f = t[0] if t[1] == (j, e) else t[1]; return (k, f) if k != j and key[k] == key[j] and (not one[j] or f != e) else None
    seen = np.zeros(len(a), bool); chains = []
    for j in range(len(a)):
        if seen[j]: continue
        first, e = j, 0; go = {j}          # to the start of the chain first
        while (q := on(first, e)) and q[0] not in go: go.add(q[0]); first, e = q[0], 1-q[1]
        chain, (k, e) = [], (first, 1-e)
        while True:
            chain.append((k, e == 1)); seen[k] = True; q = on(k, e)          # True: run from a to b
            if not q or seen[q[0]]: break
            k, e = q[0], 1-q[1]
        if one[chain[0][0]] and not chain[0][1]: chain = [(k, True) for k, _ in chain[::-1]]
        chains.append(chain)
    lines = [shapely.linestrings(c[x:y+1]) for x, y in zip(A, B)]; first = [ch[0][0] for ch in chains]; ow = r['row'].to_numpy()
    way = same.iloc[first].reset_index(drop=True); way.columns = ['cls', 'name', 'sub', 'link', 'bridge', 'tunnel', 'one']; way['a'] = [a[ch[0][0]] if ch[0][1] else b[ch[0][0]] for ch in chains]; way['b'] = [b[ch[-1][0]] if ch[-1][1] else a[ch[-1][0]] for ch in chains]
    geo = np.array([shapely.linestrings(np.concatenate([shapely.get_coordinates(lines[k])[::1 if f else -1][min(m, 1):] for m, (k, f) in enumerate(ch)])) for ch in chains], object)
    return dict(row=ow[row], line=np.array(lines, object), chain=chains, way=way, geo=geo, node=at, ring={} if bikes else rings(way, geo))
def rings(way, geo):
    """Roundabouts: short one-way chains that lead back to where they began, turning left all the way."""
    L = shapely.length(geo); k = np.flatnonzero(way.one.to_numpy() & (L < 120)); out = {}; start = {}
    for i in k: start.setdefault(way.a[i], []).append(i)
    def head(i, e): c = shapely.get_coordinates(geo[i]); v = c[-1]-c[-2] if e else c[1]-c[0]; return np.arctan2(v[1], v[0])
    turn = lambda i, j: (head(j, 0)-head(i, 1)+np.pi) % (2*np.pi)-np.pi; number = 0
    for i in k:
        if i in out: continue
        path, j = [i], i
        while len(path) < 14 and way.b[j] != way.a[i]:
            go = [q for q in start.get(way.b[j], []) if q not in path]
            if not go: break
            j = max(go, key=lambda q: turn(j, q) if turn(j, q) < 1.2 else -9); path.append(j)
        if way.b[path[-1]] != way.a[i]: continue
        c = np.concatenate([shapely.get_coordinates(geo[q])[:-1] for q in path])
        if len(c) < 5: continue
        p = shapely.Polygon(c)
        if p.is_valid and p.exterior.is_ccw and 50 < p.area < 6000 and 4*np.pi*p.area/p.length**2 > .75: out.update({q: number for q in path}); number += 1
    return out
@lru_cache(1)
def net():
    here = Path(__file__); return plain(kept('net', 'region', [here, WORK/'vec/osm_roads.parquet', WORK/'vec/osm_routes.parquet', WORK/'vec/gtfs_lines.parquet'], make))
def plain(N): N['way'] = SimpleNamespace(**{k: N['way'][k].to_numpy() for k in N['way'].columns}); return N          # the table's own access is slow
class Way:
    """One chain's row: w.cls or w['cls']."""
    def __init__(s, i): s.__dict__.update((k, v[i]) for k, v in vars(net()['way']).items())
    __getitem__ = lambda s, k: s.__dict__[k]
if __name__ == '__main__':
    import time
    t = time.time(); N = net(); w = N['way']; count = lambda v: dict(zip(*[x.tolist() for x in np.unique(v.astype(str), return_counts=True)])); print(f'{time.time()-t:.1f} s', len(N['line']), 'parts', len(w.cls), 'chains', count(w.cls), count(w.sub), len(set(N['ring'].values())), 'roundabouts')
