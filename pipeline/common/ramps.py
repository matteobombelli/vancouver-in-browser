"""Roads that climb to a bridge: the survey counts the last stretch before the mapped bridge as bridge, not as ground, so the ground sinks away under a road that is there, and the deck stood on its end like a step (Burrard Bridge 4.6 m,
Granville Street 7.8 m). Here the ground takes the scan's own surface on that stretch, from the bridge's end back to where the two agree. cuts.py puts it in, with the places drawn by hand.
usage: python -m pipeline.common.ramps SRC ...  (looks again at these tiles and keeps the rest of the file)   --list prints what is there.   Terrain and everything on it must be built after it"""
import sys, json, fcntl, os, numpy as np, shapely
from functools import lru_cache
from .grid import SRC, WORK, parse
FILE = WORK/'dtm'/'ramps.json'
WIDE = {'motorway': 11, 'trunk': 11, 'primary': 11, 'secondary': 10, 'tertiary': 9, 'residential': 8, 'unclassified': 8, 'living_street': 7}
LEAST, REACH = .7, 170        # metres of step that are worth it; how far back at most
@lru_cache(1)
def roads():
    import geopandas as gpd
    r = gpd.read_parquet(WORK/'vec/osm_roads.parquet', columns=['class', 'name', 'level', 'is_bridge', 'is_tunnel', 'is_link', 'is_abandoned', 'geometry']); r = r[r['class'].isin(list(WIDE)) & ~r.is_tunnel.astype(str).eq('True') & ~r.is_abandoned.astype(str).eq('True')]
    up = r.is_bridge.astype(str).eq('True').values; ends = {}
    for i, g in enumerate(r.geometry.values):
        c = shapely.get_coordinates(g); ends.setdefault(tuple(c[0].round(1)), []).append((i, 0)); ends.setdefault(tuple(c[-1].round(1)), []).append((i, 1))
    return r, up, ends
def joints(src):
    """Where a mapped bridge becomes a road on the ground -> [(point, the bridge's ends there, the roads that go on)]"""
    r, up, ends = roads(); e0, n0 = parse(src); return [(np.array(p), [x for x in v if up[x[0]]], [x for x in v if not up[x[0]]]) for p, v in ends.items() if e0 <= p[0] < e0+SRC and n0 <= p[1] < n0+SRC and any(up[i] for i, _ in v) and not all(up[i] for i, _ in v)]
def find(src):
    from scipy.ndimage import label, binary_closing, binary_dilation, binary_opening, distance_transform_edt, gaussian_filter, map_coordinates, maximum_filter, minimum_filter
    from scipy.spatial import cKDTree
    from .scan import read; from .ground import raw, PAD; from .cuts import cut
    r, up, ends = roads(); J = joints(src); out = []
    if not J: return out
    old = cut(src, raw(src), PAD, ramps=False)[0]            # never with the ramps of an earlier run in it: they would not be found again
    e0, n0 = parse(src); a = read(src, REACH+30, only=(1, 2)); k = a.number_of_returns <= 1; X, Y, Z, K = a.x[k], a.y[k], a.z[k], a.classification[k]; geo = r.geometry.values; lines = {}; more = {}
    others = [i for i in shapely.STRtree(geo).query(shapely.box(e0-250, n0-250, e0+SRC+250, n0+SRC+250)) if up[i]]
    for p, B, G in J:
        t = np.zeros(2)
        for i, e in B: c = shapely.get_coordinates(geo[i]); c = c if e == 0 else c[::-1]; q = np.array(shapely.LineString(c).interpolate(8).coords[0])-c[0]; t += q/max(np.hypot(*q), 1e-6)
        t /= max(np.hypot(*t), 1e-6)                                                                             # towards the bridge
        # the ground roads that go on from here, REACH metres along them; what branches off more than 60 degrees is another street
        way, seen, todo = [], set(), [(i, e, 0., -t) for i, e in G]
        while todo:
            i, e, d, v = todo.pop()
            if i in seen or d > REACH: continue
            g = geo[i]; g = g if e == 0 else shapely.reverse(g); c = shapely.get_coordinates(g); q = np.array(g.interpolate(8).coords[0])-c[0]
            if q@v < .5*np.hypot(*q): continue
            seen.add(i); way.append(shapely.ops.substring(g, 0, REACH-d).buffer(WIDE[r['class'].iloc[i]]+6)); w = c[-1]-np.array(g.interpolate(max(g.length-8, 0)).coords[0]); todo += [(j, f, d+g.length, w/max(np.hypot(*w), 1e-6)) for j, f in ends.get(tuple(c[-1].round(1)), []) if not up[j] and j not in seen]
        if not way: continue
        x0, y0 = (p-REACH).astype(int); N = 2*REACH; m = (X > x0) & (Y > y0) & (X < x0+N) & (Y < y0+N); 
        if m.sum() < 99: continue
        i, j = (Y[m]-y0).astype(int), (X[m]-x0).astype(int); c = i*N+j; o = np.lexsort((Z[m], c)); u, s, w = np.unique(c[o], return_index=True, return_counts=True); mid = o[s+w//2]; T = np.full(N*N, np.nan); cl = np.zeros(N*N, int); T[u] = Z[m][mid]; cl[u] = K[m][mid]; T = T.reshape(N, N); cl = cl.reshape(N, N)
        jj, ii = np.meshgrid(np.arange(N)+x0+.5, np.arange(N)+y0+.5)
        low = map_coordinates(old, [ii-n0+PAD, jj-e0+PAD], order=1, mode='nearest'); D = T-low
        ahead = (jj-p[0])*t[0]+(ii-p[1])*t[1]; ok = np.isfinite(T) & (cl == 1) & (D > .2) & shapely.contains_xy(shapely.union_all(way), jj, ii) & (ahead < 3); near = np.hypot(jj-p[0], ii-p[1])
        q = np.where(cl > 0, T, np.nan); jump = maximum_filter(np.where(np.isfinite(q), q, -1e9), 3)-minimum_filter(np.where(np.isfinite(q), q, 1e9), 3) > .7          # the edge of a wall or of the deck beside it. Cars, rails and people (class 0) were never read: their roofs lifted the road by 0.6 m
        by = shapely.union_all([geo[i].buffer(4, cap_style='flat') for i in others if i not in [b for b, _ in B] and geo[i].distance(shapely.Point(p)) < REACH and geo[i].distance(shapely.Point(p)) > 1])
        ok &= ~jump; ok = binary_opening(binary_closing(ok, iterations=2) & ~jump, iterations=2) & ~shapely.contains_xy(by, jj, ii); lab, n = label(ok); at = lab[(near < 14) & (ahead < 1) & (lab > 0)]
        if not len(at): continue
        me = lab == np.bincount(at).argmax(); step = np.nanmedian(D[me & (near < 14)]) if (me & (near < 14) & np.isfinite(D)).any() else 0
        if step < LEAST or me.sum() < 60: continue
        # past its edge the ground must be where the area is: the steepest place along the roads' middle lines
        back = -ahead[me].min()
        S = np.where(me & np.isfinite(T), T, 0.); W = (me & np.isfinite(T)).astype(float); H = gaussian_filter(S, 1.6)/np.maximum(gaussian_filter(W, 1.6), 1e-6)
        # where the survey's own ground goes on along the road at nearly this height the two meet within 6 m: the first cells that are not ground are often the roofs of cars
        seam = binary_dilation(me, iterations=2) & ~me & (cl == 2) & (np.abs(D) < .25) & (np.abs(low-H) < 1.2) & (gaussian_filter(W, 1.6) > .01) & (ahead < -4) & shapely.contains_xy(shapely.union_all([geo[i] for i in seen]).buffer(4), jj, ii)
        if seam.any(): far, (si, sj) = distance_transform_edt(~seam, return_indices=True); f = np.clip(far/6, 0, 1); f = f*f*(3-2*f); H = low[si, sj]*(1-f)+H*f
        area = shapely.union_all(shapely.box(jj[me]-.5, ii[me]-.5, jj[me]+.5, ii[me]+.5)).buffer(1.2, join_style='mitre').buffer(-.9, join_style='mitre').simplify(.8); area = max(shapely.get_parts(area), key=lambda g: g.area); area = shapely.Polygon(area.exterior)
        gi, gj = np.nonzero(me & (np.arange(N)[:, None] % 4 == 0) & (np.arange(N) % 4 == 0)); rim = shapely.get_coordinates(shapely.segmentize(area.exterior, 4))[:-1]; mi, mj = np.nonzero(me); q = cKDTree(np.c_[mj+x0+.5, mi+y0+.5]).query(rim)[1]
        mids = [shapely.get_coordinates(shapely.segmentize(geo[i], 1.)) for i in seen]
        pts = np.r_[np.c_[gj+x0+.5, gi+y0+.5, H[gi, gj]], np.c_[rim, H[mi[q], mj[q]]]]; name = next((str(r['name'].iloc[i]) for i, _ in B+G if str(r['name'].iloc[i]) not in ('nan', 'None')), '')
        out.append(dict(src=src, at=p.round(1).tolist(), name=name, step=round(float(step), 1), back=round(float(back)), size=round(area.area), edge=shapely.get_coordinates(area)[:-1].round(1).tolist(), heights=pts.round(2).tolist())); more[id(out[-1])] = (me, H, x0, y0, mids, p, t)
    # two carriageways side by side find the same area: the larger one stays
    out.sort(key=lambda o: -o['size']); keep = []
    for o in out:
        g = shapely.Polygon(o['edge']).buffer(0)
        if all(shapely.intersection(g, h).area < .6*g.area for h in lines.values()): lines[len(keep)] = g; keep.append(o)
    # what is left of the steps along the roads' middle lines when all of these are in; where a car would still meet a wall the area is not what it seemed
    def steepest(o):
        *_, mids, p, t = more[id(o)]; worst = 0.
        for c in mids:
            z = map_coordinates(old, [c[:, 1]-n0+PAD, c[:, 0]-e0+PAD], order=1, mode='nearest')
            for q in keep:
                me, H, x0, y0, *_ = more[id(q)]; i, j = (c[:, 1]-y0).astype(int), (c[:, 0]-x0).astype(int); k = (i >= 0) & (j >= 0) & (i < len(me)) & (j < len(me)); k[k] = me[i[k], j[k]]; z[k] = H[i[k], j[k]]
            worst = max(worst, float(np.abs(np.diff(z))[(np.hypot(*(c[:-1]-p).T) < REACH-15) & ((c[:-1]-p)@t < -3)].max(initial=0)))
        return worst
    for o in keep: o['left'] = round(steepest(o), 2)
    return [o for o in keep if o['left'] < 1.]
@lru_cache(1)
def load(): return json.loads(FILE.read_text()) if FILE.exists() else []
def show(o): print(f"{o['src']} {o['at'][0]:.0f},{o['at'][1]:.0f} {o['name'][:34]:34} step {o['step']:4.1f} m, back {o['back']:3d} m, steepest left {o['left']:4.2f} m in 1 m, {o['size']} m2", flush=True)
if __name__ == '__main__':
    a = [s for s in sys.argv[1:] if s[0] != '-']
    if '--list' in sys.argv: [show(o) for o in load() if not a or o['src'] in a]; sys.exit()
    for s in a:
        new = find(s); [show(o) for o in new]
        if '--dry' in sys.argv: continue
        FILE.parent.mkdir(exist_ok=True)
        with open(FILE.with_suffix('.lock'), 'w') as f:
            fcntl.flock(f, fcntl.LOCK_EX); old = json.loads(FILE.read_text()) if FILE.exists() else []; t = FILE.with_suffix(f'.{os.getpid()}'); t.write_text(json.dumps([o for o in old if o['src'] != s]+new)); os.replace(t, FILE)
