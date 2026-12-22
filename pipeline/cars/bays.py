"""The bays of open car parks: rows along both sides of every mapped aisle; where a car park has none mapped, rows laid out along its longer side.
bays(load, solid) -> (centre (n, 2), direction (n, 2) of the nose, lot number, tags of each lot). A bay depends on its car park alone, so neighbouring tiles agree. solid: what no bay may touch."""
import json, numpy as np, shapely
WIDE, DEEP, AISLE = 2.7, 5.3, 6.4                                    # a bay, and the way between two rows, metres
LONG = ('long term', 'long-term', 'economy', 'park n fly', 'employee', 'rental')      # cars that stay for days

def lots(load):
    """Open car parks: tagged 'surface', or not said (a garage says so)."""
    g = load('osm_infrastructure'); g = g[g['class'].eq('parking') & g.geom_type.str.contains('Polygon')]; tags = [json.loads(t) if isinstance(t, str) else {} for t in g.source_tags]
    k = [t.get('parking', 'surface') == 'surface' and t.get('covered') != 'yes' for t in tags]; return g.geometry.values[k], [dict(t, name=n if isinstance(n, str) else '') for t, n, a in zip(tags, g.name, k) if a]

def row(line, side, off):
    """Bay centres and noses along one side of an aisle."""
    n = int((line.length-1)//WIDE)
    if n < 1: return np.zeros((0, 2)), np.zeros((0, 2))
    s = (line.length-n*WIDE)/2+WIDE*(np.arange(n)+.5); at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(line, np.clip(d, 0, line.length)))
    t = at(s+1)-at(s-1); t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]; v = np.c_[-t[:, 1], t[:, 0]]*side; return at(s)+v*off, v

def bays(load, solid):
    G, tags = lots(load); r = load('osm_roads'); r = r[r['class'].eq('service') & ~r.subclass.astype(str).isin(['driveway', 'alley'])]; r = r.geometry.values; tree = shapely.STRtree(r); C, V, K = [], [], []
    shapely.prepare(solid)
    for k, g in enumerate(G):
        g = shapely.make_valid(g); inner = g.buffer(-.1); L = [p for p in shapely.get_parts(shapely.line_merge(shapely.intersection(shapely.union_all(r[tree.query(inner, predicate='intersects')]), inner))) if p.geom_type == 'LineString' and p.length > 6]; rows = [(l, s) for l in L for s in (1, -1)]
        if sum(l.length for l in L) < g.area/60:                     # few or no aisles mapped
            c = shapely.get_coordinates(shapely.minimum_rotated_rectangle(g))
            if len(c) < 4 or g.area < 60: continue
            a, b = c[1]-c[0], c[2]-c[1]; a, b, o = (a, b, c[0]) if np.hypot(*a) >= np.hypot(*b) else (b, a, c[1]); A, B = np.hypot(*a), np.hypot(*b); a, b = a/A, b/max(B, 1e-9); m = max(int((B+1)//(2*DEEP+AISLE)), 1); start = (B-m*(2*DEEP+AISLE))/2 if B > 2*DEEP+AISLE-1 else -DEEP+(B-DEEP-AISLE)/2 if B > DEEP+3 else (B-DEEP)/2-DEEP-AISLE
            L = [shapely.LineString([o+b*y, o+a*A+b*y]) for y in start+DEEP+AISLE/2+(2*DEEP+AISLE)*np.arange(m)]; rows = [(l, s) for l in L for s in (1, -1)]
        way = shapely.union_all([l.buffer(AISLE/2-.25, cap_style='flat') for l in L]); taken = []
        c, v = (np.concatenate(z) for z in zip(*(row(l, s, (AISLE+DEEP)/2) for l, s in rows)))
        if not len(c): continue
        n = np.c_[-v[:, 1], v[:, 0]]; box = shapely.polygons(np.stack([c+v*a*DEEP/2+n*b*WIDE/2 for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))], 1)); small = shapely.buffer(box, -.25, join_style='mitre')
        ok = shapely.contains(g.buffer(.4), small) & ~shapely.intersects(way, small) & ~shapely.intersects(solid, box); c, v, small = c[ok], v[ok], small[ok]; i, j = shapely.STRtree(small).query(small, predicate='intersects'); keep = np.ones(len(c), bool)
        for a, b in sorted(zip(i[i < j], j[i < j])):
            if keep[a]: keep[b] = False
        C.append(c[keep]); V.append(v[keep]); K.append(np.full(keep.sum(), k))
    if not C: return np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0, int), tags
    return np.concatenate(C), np.concatenate(V), np.concatenate(K), tags

def share(tags, x, die):
    """How full a car park is: those for days nearly full, a shop's by day two thirds, a house's or office's half."""
    t = f"{tags.get('name', '')} {tags.get('operator', '')} {tags.get('description', '')}".lower()
    base = .9 if any(w in t for w in LONG) else .8 if tags.get('park_ride') in ('yes', 'bus', 'train') or 'park and ride' in t or 'park & ride' in t else .62 if tags.get('access') in ('customers', 'permissive') else .5
    return base+(die-.5)*.2
