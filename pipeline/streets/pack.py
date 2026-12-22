"""Vectors + terrain heights -> raised sidewalks, kerbs and road paint, one mesh per 500 m leaf.
usage: python -m pipeline.streets.pack 490500_5458500"""
import sys, subprocess, time, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.ndimage import map_coordinates, median_filter
from shapely import LineString, Point
from pipeline.common.grid import ROOT, WORK, SRC, LEAF, parse, leaves, corner
from pipeline.common import tiles
from pipeline.ground.paint import HALF, SIDEWALK, LANE_HALF, verge          # same carriageway rule as the ground paint
from pipeline.terrain.pack import dtm
STEP, N = 2.5, 600                                                   # terrain LOD0 spacing, cells per source tile
CONCRETE, KERB, ASPHALT, WHITE, YELLOW, GREEN = (174, 171, 163), (190, 187, 179), (122, 121, 120), (226, 226, 220), (224, 176, 40), (62, 128, 82)
MAIN = ['trunk', 'primary', 'secondary', 'tertiary']
# one-way travel bearing (degrees). The city data only says THAT a street is one-way. GUESSES from local knowledge; unlisted: no stop bar.
U = lambda a: shapely.union_all(np.asarray(a, object))
parts = lambda g: [p for p in shapely.get_parts(shapely.get_parts(np.atleast_1d(np.asarray(g, object)))) if not p.is_empty]
polygons = lambda g: [p for p in parts(g) if p.geom_type == 'Polygon']

def vectors(src):
    e0, n0 = parse(src); box = shapely.box(e0-60, n0-60, e0+SRC+60, n0+SRC+60)
    def load(name):
        g = gpd.read_parquet(WORK/'vec'/f'{name}.parquet'); g = g[g.intersects(box)].copy(); g.geometry = g.geometry.make_valid(); return g
    flag = lambda g, c: g[c].astype(str).eq('True') if c in g else False
    r = load('osm_roads'); r = r[(pd.to_numeric(r.level, errors='coerce').fillna(0) == 0) & ~flag(r, 'is_tunnel') & ~flag(r, 'is_bridge') & ~flag(r, 'is_indoor')].copy()
    return load, r

def surfaces(load, r):
    """Carriageway, lanes and right-of-way exactly as pipeline/ground/paint.py makes them; then round the corners (5 m)."""
    par = load('city_property_parcel_polygons'); parcels = U(par[par.geom_type.str.contains('Polygon')].geometry)
    drive = r['class'].isin(list(HALF)); streets = load('city_public_streets'); w = pd.to_numeric(r.width, errors='coerce')
    row = U([U(shapely.buffer(streets.geometry.values, 17)), U(shapely.buffer(r.geometry[drive].values, 13))]).difference(parcels)
    half = np.where(w[drive].notna(), w[drive]/2, np.minimum(r['class'][drive].map(HALF), np.where(r.is_link[drive].astype(str).eq('True'), 4.5, 99)))
    road = U(shapely.buffer(r.geometry[drive].values, np.asarray(half, float))).intersection(row).difference(parcels.buffer(SIDEWALK, join_style='mitre', mitre_limit=2))
    alley = r.subclass.astype(str).eq('alley')
    lanes = U([U(shapely.buffer(load('city_lanes').geometry.values, LANE_HALF+1)), U(shapely.buffer(r.geometry[alley].values, np.asarray(np.where(w[alley].notna(), w[alley]/2, LANE_HALF), float)))]).difference(parcels)
    shut = lambda g: g.buffer(5, quad_segs=4).buffer(-5, quad_segs=4)
    fast = r['class'][drive].eq('motorway').to_numpy(); L = r.geometry[drive].values
    if fast.any():                                                   # never pave the bank between the motorway and a street beside it; only the corners where a ramp meets one
        near = shapely.buffer(L, np.asarray(half, float)); own = [U(near[k]).intersection(road) for k in (fast, ~fast)]
        meet = U(L[fast]).intersection(U(L[~fast]).buffer(.5)); closed = U([shut(own[0]), shut(own[1]), shut(road).intersection(meet.buffer(20))])
    else: closed = shut(road)
    closed = closed.intersection(row).union(road)
    parks = load('city_parks_polygon_representation')
    walk = closed.buffer(5.5, quad_segs=4).intersection(row).difference(U([closed, lanes, U(parks.geometry), verge(r)]))
    walk = walk.buffer(-.5, join_style='mitre').buffer(.5, join_style='mitre').simplify(.08)   # drop slivers
    return road, closed, walk

class Line:
    def __init__(s, g, name, cls): s.g, s.name, s.cls, s.hw, s.L = g, name, cls, HALF.get(cls, 5.5), g.length
    def at(s, d):
        d = np.clip(d, 0, s.L); xy = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(s.g, d))
        t = xy(np.minimum(d+3, s.L))-xy(np.maximum(d-3, 0)); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        return xy(d), t, np.c_[-t[:, 1], t[:, 0]]                    # point, tangent, left normal

def centre_lines(r):
    d = r[r['class'].isin(list(HALF))]; out = []
    for (name, cls), g in d.groupby([d.name.fillna(d.id), 'class']):
        m = U(g.geometry)
        out += [Line(p, name, cls) for p in parts(shapely.line_merge(m) if m.geom_type != 'LineString' else m) if p.length > 3]
    return out

def junctions(lines):
    """Where lines of different streets meet at more than 35 degrees: (point, i, j)."""
    geoms = np.array([l.g for l in lines], object); tree = shapely.STRtree(geoms); out = []
    for i, j in zip(*tree.query(geoms, predicate='dwithin', distance=1.5)):
        if i >= j or lines[i].name == lines[j].name: continue
        x = lines[i].g.intersection(lines[j].g.buffer(1.5))
        for p in parts(x):
            c = p.centroid; ta = lines[i].at([lines[i].g.project(c)])[1][0]; tb = lines[j].at([lines[j].g.project(c)])[1][0]
            if abs(ta@tb) < .82: out.append((c, i, j))
    return out

def zones(lines, J):
    disc = lambda l, c: l.g.intersection(c.buffer(30)).buffer(l.hw, quad_segs=4)
    return [disc(lines[i], c).intersection(disc(lines[j], c)) for c, i, j in J]

def cross_sections(lines, road, zone):
    """Every 4 m: how far the carriageway reaches left and right of the OSM line -> true centre offset and width."""
    near = shapely.prepare
    near(road); near(zone)
    for l in lines:
        s = np.arange(0, l.L+4, 4).clip(max=l.L); p, t, n = l.at(s); R = 16
        cut = shapely.intersection(shapely.linestrings(np.stack([p-n*R, p+n*R], 1)), road)
        lo, hi = np.full(len(s), np.nan), np.full(len(s), np.nan)
        for k, c in enumerate(cut):
            for q in parts(c):
                v = (shapely.get_coordinates(q)-p[k])@n[k]
                if v.min() <= 2 and v.max() >= -2: lo[k], hi[k] = v.min(), v.max()
        W = hi-lo; ok = (W > 4) & (W < 2*HALF.get(l.cls, 5.5)+7) & ~shapely.contains_xy(zone, p[:, 0], p[:, 1])
        l.s, l.ok = s, ok
        if ok.sum() < 2: l.W, l.c = np.full(len(s), 2*l.hw), np.zeros(len(s)); continue
        smooth = lambda a: median_filter(np.interp(s, s[ok], a[ok]), 7, mode='nearest')
        l.W, l.c = smooth(W), smooth((hi+lo)/2); l.hw = float(np.median(l.W[ok]))/2

def ribbon(l, off, width, dash=False):
    """A painted line at lateral offset off(s) from the true centre."""
    d = np.arange(0, l.L+1.5, 1.5).clip(max=l.L); p, t, n = l.at(d); q = p+n*(np.interp(d, l.s, l.c+off))[:, None]
    if len(d) < 2: return []
    g = LineString(q)
    if not dash: return [g.buffer(width/2, cap_style='flat', join_style='round', quad_segs=2)]
    s = np.arange(1, g.length-3, 9.)                                 # 3 m on, 6 m off
    if not len(s): return []
    pts = shapely.get_coordinates(shapely.line_interpolate_point(g, np.stack([s, s+1.5, s+3], 1).ravel())).reshape(-1, 3, 2)
    return list(shapely.buffer(shapely.linestrings(pts), width/2, cap_style='flat'))

def across(c, t, n, lo, hi, along, width):
    """Rectangle spanning lateral lo..hi, centred `along` metres down the road from c."""
    m = c+t*along; return shapely.Polygon([m+n*lo-t*width/2, m+n*hi-t*width/2, m+n*hi+t*width/2, m+n*lo+t*width/2])

def highway(r):
    """Lines of the motorway: each carriageway is a one-way line on the map. -> yellow (left edge), white (lanes and right edge), concrete barrier between the two directions."""
    m = r[r['class'].eq('motorway') & (r.oneway != 0)]; link = m.is_link.astype(str).eq('True'); yellow, white, wall = [], [], []
    def joined(g, o):
        q = [a if b > 0 else a.reverse() for a, b in zip(g, o)]
        return [Line(p, 'motorway', 'motorway') for p in parts(shapely.line_merge(shapely.MultiLineString(q), directed=True)) if p.length > 12] if q else []
    main, ramps = joined(m.geometry[~link], m.oneway[~link]), joined(m.geometry[link], m.oneway[link]); tree = shapely.STRtree([l.g for l in main])
    for lines, others in ((main, ramps), (ramps, main)):
        block = U([shapely.buffer(o.g, 5.2 if others is main else 2.1, cap_style='flat') for o in others])       # an edge line stops where the other joins
        for l in lines:
            l.s = np.arange(0, l.L+4, 4).clip(max=l.L); l.c = np.zeros(len(l.s)); half = 2.3
            if lines is main:
                p, t, n = l.at(l.s); gap = np.full(len(p), np.nan)
                for k in range(len(p)):                               # the other direction, on the left
                    for i in tree.query(shapely.LineString([p[k], p[k]+n[k]*32]), predicate='intersects'):
                        x = main[i].g.intersection(shapely.LineString([p[k]+n[k]*3, p[k]+n[k]*32]))
                        if main[i] is l or x.is_empty: continue
                        c = shapely.get_coordinates(x)[0]; u = main[i].at([main[i].g.project(Point(c))])[1][0]
                        if u@t[k] < -.8: gap[k] = np.nanmin([gap[k], (c-p[k])@n[k]])
                near = np.isfinite(gap); half = float(np.clip(np.median(gap[near])/2-.7, 3.7, 5.5)) if near.mean() > .3 else 5.5
                q = p+n*(gap/2)[:, None]
                if np.median(t[:, 0]+.01*t[:, 1]) > 0:                # once, not from both sides
                    for run in np.split(np.arange(len(p)), np.flatnonzero(np.diff(near.astype(int)))+1):
                        if near[run[0]] and len(run) > 3: wall.append(LineString(median_filter(q[run], (5, 1), mode='nearest')).buffer(.3, cap_style='flat'))
                lanes = 3 if half > 4.8 else 2
                for k in range(1, lanes): white += ribbon(l, half-2*half*k/lanes, .12, dash=True)
            yellow += [g.difference(block) for g in ribbon(l, half, .13)]; white += [g.difference(block) for g in ribbon(l, -half, .13)]
    return U(yellow), U(white), U(wall)

def paint(load, r, road, closed):
    lines = centre_lines(r); J = junctions(lines)
    cross_sections(lines, closed, U(zones(lines, J))); Z = zones(lines, J); zone = U(Z)
    streets = load('city_public_streets'); arterial = U(streets.geometry[streets.streetuse.eq('Arterial')]).buffer(10)
    ow = r[(r.oneway != 0) & r['class'].isin(list(HALF))]; ow = [g if o > 0 else g.reverse() for g, o in zip(ow.geometry, ow.oneway)]; owt = shapely.STRtree(ow)
    def flow(l, d):
        """One-way traffic along l at distances d: +1 with the line, -1 against it, 0 two-way."""
        p, t, _ = l.at(d); f = np.zeros(len(p))
        for k, (q, u) in enumerate(zip(p, t)):
            for i in owt.query(Point(q), predicate='dwithin', distance=1.5):
                a = ow[i].project(Point(q)); v = shapely.get_coordinates(ow[i].interpolate([max(a-3, 0), min(a+3, ow[i].length)])); v = v[1]-v[0]
                if abs(v@u) > .8*np.hypot(*v): f[k] = np.sign(v@u); break
        return f
    bikes = load('city_bikeways'); bikes = bikes[bikes.status.eq('Active') & bikes.bikeway_type.isin(['Protected Bike Lanes', 'Painted Lanes'])]
    cyc = U(r.geometry[r['class'].eq('cycleway')]); shapely.prepare(arterial)
    inner = closed.buffer(-.25, quad_segs=2); shapely.prepare(inner)
    infra = load('osm_infrastructure'); sig = list(load('city_traffic_signals').geometry); white, yellow, green, cross, stops, walkmarks = [], [], [], [], [], []

    # --- crosswalks
    inf = infra[infra['class'].eq('crossing')]; tags = inf.source_tags.fillna('').astype(str)
    zebra_pts = list(inf.geometry[tags.str.contains('"crossing:markings": "(?:zebra|ladder)') | tags.str.contains('"crossing": "zebra"')].centroid)
    done = []
    def crosswalk(c, t, n, hw, zebra):
        c = np.asarray(c)
        if any(np.hypot(*(c-d)) < 9 for d in done): return False
        area = across(c, t, n, -hw-3, hw+3, 0, 3).intersection(inner)
        area = [a for a in polygons(area) if a.distance(Point(c)) < 2.5]
        if not area: return False
        area = U(area)
        if area.area > 3*2*(hw+2.5) or area.area < 9: return False
        done.append(c); cross.append(area)
        v = (shapely.get_coordinates(area)-c)@n
        if zebra: walkmarks.extend(across(c, t, n, k, k+.6, 0, 3).intersection(area) for k in np.arange(v.min()+.3, v.max()-.5, 1.2))
        else: walkmarks.extend(across(c, t, n, v.min()-1, v.max()+1, a, .2).intersection(area) for a in (-1.4, 1.4))
        return True
    is_zebra = lambda c: any(Point(c).distance(z) < 9 for z in zebra_pts)

    signals = shapely.STRtree(sig)
    for c, i, j in J:
        if not len(signals.query(c, predicate='dwithin', distance=24)): continue
        for a, b in ((i, j), (j, i)):
            l, o = lines[a], lines[b]; s0 = l.g.project(c)
            for sgn in (-1, 1):
                d = s0+sgn*(o.hw+2.2)
                if not 1 < d < l.L-1: continue
                p, t, n = l.at([d]); p, t, n = p[0], t[0], n[0]; W = 2*l.hw
                p = p+n*np.interp(d, l.s, l.c)
                if not crosswalk(p, t, n, l.hw, is_zebra(p)) or not (l.cls in MAIN or o.cls in MAIN): continue
                u = t*sgn; right = np.array([-u[1], u[0]]); side = np.sign(right@n)       # traffic arrives heading -u
                lo, hi = sorted((0, side*(l.hw-.3)))
                if f := flow(l, [d+sgn*4])[0]:
                    if f != -sgn: continue                          # traffic leaves the junction here
                    lo, hi = -l.hw+.3, l.hw-.3
                stops.append(across(p, u, n, lo, hi, 2.9, .4).intersection(inner))
    drive = [l.g for l in lines]; dt = shapely.STRtree(drive)
    pts = [(g.centroid, False) for g in inf.geometry[tags.str.contains('"crossing:markings": "(?:yes|zebra|lines|ladder)') | tags.str.contains('"crossing": "(?:marked|zebra|traffic_signals|uncontrolled)"')] if g.geom_type == 'Point']
    for q, _ in pts+[(g, True) for g in sig]:
        k = dt.query_nearest(q, max_distance=8 if _ else 2)
        if not len(k): continue
        l = lines[k[0]]; d = l.g.project(q); p, t, n = l.at([d]); p = p[0]+n[0]*np.interp(d, l.s, l.c)
        if shapely.contains_xy(zone, *p): continue
        crosswalk(p, t[0], n[0], l.hw, is_zebra(p))

    # --- lines
    for l in lines:
        arts = shapely.contains_xy(arterial, *l.at(np.linspace(0, l.L, 9))[0].T).mean() > .6
        if not (l.cls in MAIN or (arts and l.cls != 'living_street')) or l.L < 12: continue
        mid = l.at(np.linspace(0, l.L, 9))[0]; is_one = np.abs(flow(l, np.linspace(0, l.L, 9))).mean() > .6
        W = l.W; lo, hi = -W/2, W/2                                   # right and left kerbs about the centre
        hit = bikes[bikes.distance(l.g) < 9]
        if len(hit):                                                 # the city stores one record per block; ignore routes that only cross
            share = np.array([b.buffer(9).intersection(l.g).length for b in hit.geometry]); ok = share > np.maximum(25, .6*np.minimum(hit.length, l.L)); hit, share = hit[ok], share[ok]
        if len(hit):
            best = hit.iloc[int(np.argmax(share))]; stretch = U(hit.geometry.buffer(9)); on = shapely.contains_xy(stretch, *l.at(l.s)[0].T); reach = stretch.buffer(6)
            if on.any():
                protected = best.bikeway_type == 'Protected Bike Lanes'
                two = protected and best.bikeway_direction in ('2W', 'Bidirectional')
                bw = 3.0 if two else 1.6
                # side: where OSM has a separate cycle track, else GUESS north/west for two-way, both sides for two-way streets
                p, t, n = l.at(np.linspace(0, l.L, 20)); side = 0
                near = [(q, m) for q, m in zip(p, n) if Point(q).distance(cyc) < 14]
                if near:
                    v = [np.dot(shapely.get_coordinates(shapely.shortest_line(Point(q), cyc))[1]-q, m) for q, m in near]
                    v = [x for x in v if abs(x) > 2]; side = np.sign(np.median(v)) if len(v) > 3 else 0
                if not side and two: side = np.sign(n[:, 1].sum()-n[:, 0].sum()) or 1
                sides = [side] if side else ([-1] if is_one else [-1, 1])
                for sd in sides:
                    green += [g.intersection(reach) for g in ribbon(l, sd*(W/2-bw/2-.2), bw)]
                    white += [g.intersection(reach) for g in ribbon(l, sd*(W/2-bw-.26), .12)]
                    if sd > 0: hi = hi-(bw+.3)*on
                    else: lo = lo+(bw+.3)*on
        drive_w = float(np.median((hi-lo)[l.ok])) if l.ok.any() else float(np.median(hi-lo))
        if drive_w < 5.5: continue
        lanes = int(np.clip(round(drive_w/3.2), 2, 6))
        if is_one:
            for k in range(1, lanes): white += ribbon(l, lo+(hi-lo)*k/lanes, .12, dash=True)
        else:
            half = max(lanes//2, 1); mid_off = (lo+hi)/2
            if arts or l.cls in ('trunk', 'primary', 'secondary'):
                for d in (-.14, .14): yellow += ribbon(l, mid_off+d, .11)
            else: yellow += ribbon(l, mid_off, .12)
            for k in range(1, half):
                white += ribbon(l, mid_off+(hi-mid_off)*k/half, .12, dash=True)+ribbon(l, mid_off+(lo-mid_off)*k/half, .12, dash=True)
    # nothing runs through junctions, crosswalks or onto the pavement
    stop = U(stops) if stops else shapely.Polygon(); cw = U(cross)
    excl = U([U(Z).buffer(1, quad_segs=2), cw.buffer(1.4, quad_segs=2), stop.buffer(.2)])
    clip = lambda g: U(g).difference(excl).intersection(inner)
    hy, hw, wall = highway(r); lay = [U([clip(yellow), hy.intersection(inner)]), U([clip(white), U(walkmarks).intersection(inner), stop, hw.intersection(inner)]), clip(green)]
    return dict(yellow=lay[0], white=lay[1], green=lay[2], wall=wall), dict(crosswalks=len(cross), stop_bars=len(stops), junctions=len(J))

class Ground:
    """The terrain mesh's own surface: 2.5 m grid, split SW-NE, never below 0.45."""
    def __init__(s, src):
        s.e0, s.n0 = parse(src); a = np.arange(N+1)*STEP; X, Y = np.meshgrid(a, a)
        s.H = np.maximum(map_coordinates(dtm(src), [Y, X], order=1, mode='nearest'), .45)
    def __call__(s, xy):
        u = np.clip((xy[:, 0]-s.e0)/STEP, 0, N-1e-9); v = np.clip((xy[:, 1]-s.n0)/STEP, 0, N-1e-9); j, i = u.astype(int), v.astype(int); u, v = u-j, v-i; H = s.H
        a, b, c, d = H[i, j], H[i, j+1], H[i+1, j+1], H[i+1, j]
        return np.where(u >= v, a+(b-a)*u+(c-b)*v, a+(c-d)*u+(d-a)*v)
    def flat(s, k, tol):
        """Which k x k blocks of cells are matched by two big triangles to within tol."""
        m = N//k; B = np.lib.stride_tricks.sliding_window_view(s.H, (k+1, k+1))[::k, ::k]; f = np.arange(k+1)/k; u, v = np.meshgrid(f, f)
        a, b, c, d = (B[..., y, x][..., None, None] for y, x in ((0, 0), (0, k), (k, k), (k, 0)))
        return np.abs(B-np.where(u >= v, a+(b-a)*u+(c-b)*v, a+(c-d)*u+(d-a)*v)).max((2, 3)) <= tol

def drape(G, geom, tol):
    """Cut polygons along the terrain's triangle edges (coarser where it is flat) -> (n, 3, 2) counter-clockwise triangles."""
    def cut(P, size):
        if not len(P): return np.zeros(0, object), np.zeros((0, 2), int)
        b = shapely.bounds(P); o = np.array([G.e0, G.n0]); lo = np.floor((b[:, :2]-o)/size).astype(int).clip(0); hi = np.ceil((b[:, 2:]-o)/size).astype(int).clip(max=int(SRC/size))
        n = (hi-lo).clip(0); c = n.prod(1); i = np.repeat(np.arange(len(P)), c); k = np.arange(c.sum())-np.repeat(np.cumsum(c)-c, c)
        cell = lo[i]+np.c_[k % n[i, 0], k//np.maximum(n[i, 0], 1)]; x, y = (o+cell*size).T
        boxes = shapely.box(x, y, x+size, y+size); A = np.asarray(P, object); shapely.prepare(A)
        hit = shapely.intersects(A[i], boxes); i, cell, boxes = i[hit], cell[hit], boxes[hit]; whole = shapely.contains(A[i], boxes)
        out = boxes.copy(); out[~whole] = shapely.intersection(A[i[~whole]], boxes[~whole]); return out, cell
    P = polygons(geom); P = [q for p in polygons(cut(P, 100)[0]) for q in [p]]
    tris = []
    for k in (4, 2, 1):
        size = STEP*k; C, cell = cut(P, size); C, idx = shapely.get_parts(C, return_index=True); cell = cell[idx]
        keep = shapely.get_type_id(C) == 3; C, cell = C[keep], cell[keep]
        flat = G.flat(k, tol)[cell[:, 1], cell[:, 0]] if k > 1 else np.ones(len(C), bool)
        x, y = (np.array([G.e0, G.n0])+cell[flat]*size).T
        for corners in (((0, 0), (1, 0), (1, 1)), ((0, 0), (1, 1), (0, 1))):
            T = shapely.polygons(np.stack([np.c_[x+a*size, y+b*size] for a, b in corners], 1)) if len(x) else []
            if len(x):
                q = shapely.get_parts(shapely.intersection(C[flat], T)); q = q[(shapely.get_type_id(q) == 3) & (shapely.area(q) > 1e-3)]
                tris.append(shapely.get_parts(shapely.constrained_delaunay_triangles(q)))
        P = list(C[~flat])
    if not tris: return np.zeros((0, 3, 2))
    T = shapely.get_coordinates(np.concatenate(tris)).reshape(-1, 4, 2)[:, :3]
    a, b = T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]; area = a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]; T[area < 0] = T[area < 0][:, ::-1]
    return T[np.abs(area) > 2e-3]

def flat_layer(G, geom, lift, colour, tol):
    T = drape(G, geom, tol); xy = T.reshape(-1, 2)
    return np.c_[xy, G(xy)+lift], np.tile([0, 0, 1.], (len(xy), 1)), np.tile(colour, (len(xy), 1)), np.arange(len(xy)).reshape(-1, 3)

def kerbs(G, walk, high=.15, colour=KERB):
    a, b = [], []
    for p in polygons(shapely.orient_polygons(walk)):
        for ring in [p.exterior, *p.interiors]:
            c = shapely.get_coordinates(shapely.segmentize(ring, 4.)); a.append(c[:-1]); b.append(c[1:])
    a, b = np.concatenate(a or [np.zeros((0, 2))]), np.concatenate(b or [np.zeros((0, 2))]); d = b-a; L = np.linalg.norm(d, axis=1); a, b, d, L = a[L > .05], b[L > .05], d[L > .05], L[L > .05]
    inside = lambda q: (q[:, 0] > G.e0) & (q[:, 0] < G.e0+SRC) & (q[:, 1] > G.n0) & (q[:, 1] < G.n0+SRC)
    k = inside((a+b)/2); a, b, d, L = a[k], b[k], d[k], L[k]; za, zb = G(a), G(b)
    P = np.stack([np.c_[a, za-.02], np.c_[b, zb-.02], np.c_[b, zb+high], np.c_[a, za+high]], 1).reshape(-1, 3)
    Nn = np.repeat(np.c_[d[:, 1]/L, -d[:, 0]/L, np.zeros(len(L))], 4, 0); I = (np.arange(len(L))[:, None]*4+[0, 1, 2, 0, 2, 3]).reshape(-1, 3)
    return P, Nn, np.tile(colour, (len(P), 1)), I

def pack(src, chunks):
    """chunks: (map xyz, map normal, sRGB, triangles). One merged, welded mesh per leaf."""
    k = 0; P, Nn, C, I = [], [], [], []
    for p, n, c, i in chunks: P.append(p); Nn.append(n); C.append(c); I.append(i+k); k += len(p)
    P, Nn, C, I = map(np.concatenate, (P, Nn, C, I)); lin = np.round(((C/255+.055)/1.055)**2.4*255)    # glTF colours are linear
    mid = P[I].mean(1)[:, :2]; count = 0
    def write(out):
        nonlocal count; names = []; (out/'0').mkdir()
        for name in leaves(src):
            e, n = parse(name); m = (mid[:, 0] >= e) & (mid[:, 0] < e+LEAF) & (mid[:, 1] >= n) & (mid[:, 1] < n+LEAF)
            if not m.any(): continue
            v = I[m].ravel().astype(int); local = np.c_[P[v, 0]-e, P[v, 2], -(P[v, 1]-n)]; nrm = np.c_[Nn[v, 0], Nn[v, 2], -Nn[v, 1]]
            key = np.c_[np.round(local*1000), np.round(nrm*127), lin[v]].astype('i8'); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            mesh = {'POSITION': local[first].astype('f4'), 'NORMAL': np.round(nrm[first]*127).astype('i1'), 'COLOR_0': np.c_[lin[v][first], np.full(len(first), 255)].astype('u1'), 'indices': inv.ravel().astype('u4')}
            tiles.glb(out/'0'/f'{name}.glb', [mesh], name); count += int(m.sum()); names.append((name, mesh['POSITION'].min(0)+corner(name), mesh['POSITION'].max(0)+corner(name)))
        if not names: return None
        subprocess.run(['node', str(ROOT/'pipeline/streets/compress.mjs'), str(out/'0')], check=True)
        # an empty parent with error 4 m over each leaf: the viewer turns that into "load within 500 m"
        kids = [tiles.node(lo, hi, 4, children=[tiles.node(lo, hi, 0, f'0/{name}.glb')]) for name, lo, hi in names]
        return tiles.node(np.min([x[1] for x in names], 0), np.max([x[2] for x in names], 0), 1000, children=kids, refine='ADD')
    size = tiles.publish('streets', src, write); return count, size

def run(src):
    t = time.time(); load, r = vectors(src); G = Ground(src); road, closed, walk = surfaces(load, r); marks, stats = paint(load, r, road, closed)
    edge = shapely.box(G.e0, G.n0, G.e0+SRC, G.n0+SRC)
    walk_in = walk.intersection(edge); fill = closed.difference(road.buffer(.02)).intersection(edge)
    C = dict(sidewalk=flat_layer(G, walk_in, .15, CONCRETE, .03), kerb=kerbs(G, walk), fill=flat_layer(G, fill, .012, ASPHALT, .008))
    for name, lift, colour in (('green', .02, GREEN), ('white', .03, WHITE), ('yellow', .03, YELLOW)):
        C[name] = flat_layer(G, marks[name].intersection(edge), lift, colour, .008)
    if not marks['wall'].is_empty: w = marks['wall'].intersection(edge); C['wall'] = flat_layer(G, w, .85, CONCRETE, .05); C['wall_sides'] = kerbs(G, w, .85, CONCRETE)
    count, size = pack(src, C.values())
    print(stats, {k: len(v[3]) for k, v in C.items()}, f'tris {count}, {size/1e6:.2f} MB, {time.time()-t:.0f} s')

if __name__ == '__main__': run(sys.argv[1])
