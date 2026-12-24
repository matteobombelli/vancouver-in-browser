"""What streets/ways.py decides + terrain heights -> raised sidewalks, grass strips, kerbs, park drives, paths, steps and road paint, one mesh per 500 m leaf.
usage: python -m pipeline.streets.pack 490500_5458500      (after buildings.build and trees.pack)
COLOR_0: linear colour, and in its alpha the ground class (index into ground.paint.NAMES), which tells the shader what the surface is."""
import sys, subprocess, time
from functools import lru_cache, partial
import numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.spatial import cKDTree
from shapely import LineString, Point
from pipeline.common.grid import ROOT, WORK, SRC, LEAF, parse, leaves, corner
from pipeline.common import tiles
from pipeline.ground.paint import C, RGB
from pipeline.streets.ways import HALF, KERB, SIDEWALK, LANE_HALF, Line, U, area, centre_lines, ease, junctions, of, parts, polygons, vectors, verge          # others import these from here
from pipeline.common.ground import Ground, drape          # others import these from here
from pipeline.common.footprints import footprints
from pipeline.trees.read import standing
STRIP, LAY = .3, .02          # the concrete along a kerb: its width, and how far it lies above the terrain
MAIN = ['trunk', 'primary', 'secondary', 'tertiary']

def surfaces(load, r=None):
    """-> carriageway, the same with rounded corners, raised ground behind the kerb (concrete, grass strip and cycle track together)."""
    W = of(load.src); return W.road, W.closed, W.walk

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
        W = hi-lo; ok = (W > 4) & (W < 2*HALF.get(l.cls, 5.5)+9) & ~shapely.contains_xy(zone, p[:, 0], p[:, 1])
        l.s, l.ok = s, ok
        if ok.sum() < 2: l.W, l.c = np.full(len(s), 2*l.hw), np.zeros(len(s)); continue
        smooth = lambda a: gaussian_filter1d(median_filter(np.interp(s, s[ok], a[ok]), 9, mode='nearest'), 3, mode='nearest')      # 12 m: no wobble in the paint
        l.W, l.c = smooth(W), smooth((hi+lo)/2); l.hw = float(np.median(l.W[ok]))/2

def splits(lines, first, near=.82):
    """Carriageways that part or join at a small angle lie on top of each other there. l.rivals: whose lanes l must not paint on, as (o, k, m): the points nearer to o than k times their distance from l, plus m.
    first(l, o, through): above 0 if l goes before o and keeps all its lines, below 0 if o does, 0 if the middle divides them, None if they are no such pair."""
    tree = shapely.STRtree([l.g for l in lines]); seen = set(); xy = lambda l, d: shapely.get_coordinates(l.g.interpolate(min(max(d, 0), l.L)))[0]; unit = lambda v: v/max(np.hypot(*v), .1)
    for l in lines: l.rivals = []
    for i, l in enumerate(lines):
        for d, sg in ((0, 1), (l.L, -1)):
            q = l.g.interpolate(d); u = unit(xy(l, d+30*sg)-xy(l, d))          # the way on over 30 m: on the map halves often part with a sharp bend
            for j in tree.query(q, predicate='dwithin', distance=.5):
                o = lines[j]; a = o.g.project(q)
                if i == j or (i, j) in seen or max(u@unit(xy(o, a+b)-xy(o, a)) for b in (-30, 30)) < near: continue          # the same way on from here, not one behind the other
                k = first(l, o, 5 < a < o.L-5); seen |= {(i, j), (j, i)}
                if k is None: continue
                if k <= 0: l.rivals.append((o, 1, o.half-l.half) if k == 0 else (o, 0, o.hw))
                if k >= 0: o.rivals.append((l, 1, l.half-o.half) if k == 0 else (l, 0, l.hw))

def mine(l, q):
    """Which points of l's paint are not on the lanes of a rival."""
    ok = np.ones(len(q), bool); q = shapely.points(q)
    for o, k, m in l.rivals: a = shapely.line_locate_point(o.g, q); ok &= (shapely.distance(o.g, q) > k*shapely.distance(l.g, q)+m-.05) | (a <= 0) | (a >= o.L)
    return ok

def ribbon(l, off, width, dash=False, rivals=()):
    """A painted line at lateral offset off(s) from the true centre. With rivals=l.rivals: without what lies on their lanes."""
    d = np.arange(0, l.L+1.5, 1.5).clip(max=l.L); p, t, n = l.at(d); q = p+n*(np.interp(d, l.s, l.c+off))[:, None]
    if len(d) < 2: return []
    g = LineString(q)
    if not dash:
        runs = [q]
        if rivals: ok = mine(l, q); runs = [x for x in np.split(q, np.flatnonzero(np.diff(ok))+1) if len(x) > 1 and mine(l, x[:1])[0]]
        return [LineString(x).buffer(width/2, cap_style='flat', join_style='round', quad_segs=2) for x in runs]
    s = np.arange(1, g.length-3, 9.)                                 # 3 m on, 6 m off
    if not len(s): return []
    pts = shapely.get_coordinates(shapely.line_interpolate_point(g, np.stack([s, s+1.5, s+3], 1).ravel())).reshape(-1, 3, 2)
    if rivals: pts = pts[mine(l, pts.reshape(-1, 2)).reshape(-1, 3).all(1)]
    return list(shapely.buffer(shapely.linestrings(pts), width/2, cap_style='flat'))

def across(c, t, n, lo, hi, along, width):
    """Rectangle spanning lateral lo..hi, centred `along` metres down the road from c."""
    m = c+t*along; return shapely.Polygon([m+n*lo-t*width/2, m+n*hi-t*width/2, m+n*hi+t*width/2, m+n*lo+t*width/2])

def highway(r, plan=False):
    """Lines of the motorway: each carriageway is a one-way line on the map. -> yellow (left edge), white (lanes and right edge), concrete barrier between the two directions."""
    m = r[r['class'].eq('motorway') & (r.oneway != 0)]; link = m.is_link.astype(str).eq('True'); yellow, white, wall = [], [], []
    def joined(g, o):
        q = [a if b > 0 else a.reverse() for a, b in zip(g, o)]
        return [Line(p, 'motorway', 'motorway') for p in parts(shapely.line_merge(shapely.MultiLineString(q), directed=True)) if p.length > 12] if q else []
    main, ramps = joined(m.geometry[~link], m.oneway[~link]), joined(m.geometry[link], m.oneway[link]); tree = shapely.STRtree([l.g for l in main])
    for lines, others in ((main, ramps), (ramps, main)):
        block = U([shapely.buffer(o.g, 5.2 if others is main else 2.1, cap_style='flat') for o in others])       # an edge line stops where the other joins
        for l in lines:
            l.s = np.arange(0, l.L+4, 4).clip(max=l.L); l.c = np.zeros(len(l.s)); half = 2.3; l.lanes = 1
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
                l.lanes = 3 if half > 4.8 else 2
            l.half = l.hw = half
        splits(lines, lambda l, o, through: 0, .5)                 # ramps fork wider than streets
        if plan: continue
        for l in lines:
            half = l.half
            for k in range(1, l.lanes): white += ribbon(l, half-2*half*k/l.lanes, .12, dash=True, rivals=l.rivals)
            yellow += [g.difference(block) for g in ribbon(l, half, .13, rivals=l.rivals)]; white += [g.difference(block) for g in ribbon(l, -half, .13, rivals=l.rivals)]
    return main+ramps if plan else (U(yellow), U(white), U(wall))

def paint(load, r, road, closed, above=shapely.Polygon(), plan=False):
    """plan=True (pipeline/life/roads.py): only decides, -> lines (l.lay = lane centres off the true centre, their two outer edges, one-way?, a quiet street without lane lines?), stop bars (line, distance, direction), crosswalks."""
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
    bikes = pd.concat([load('city_bikeways'), load('by_bikeways')]); bikes = bikes[bikes.status.eq('Active') & bikes.bikeway_type.isin(['Protected Bike Lanes', 'Painted Lanes'])]
    cyc = U(r.geometry[r['class'].eq('cycleway')]); shapely.prepare(arterial); own = of(load.src); apart = U([own.bike, own.track]); shapely.prepare(apart)
    inner = closed.buffer(-.25, quad_segs=2); shapely.prepare(inner); worn = dict(track=[], oil=[], parked=[])
    def bar(l, d, way):
        """Stop bar across the lanes of the traffic that drives along l in the direction way (1 with the line, -1 against it)."""
        p, t, n = (x[0] for x in l.at([d])); p = p+n*np.interp(d, l.s, l.c); f = flow(l, [d])[0]
        if f and f != way: return                                    # traffic leaves the junction here
        bars.append((l, d, way)); lo, hi = (-l.hw+.3, l.hw-.3) if f else sorted((0, -way*(l.hw-.3))); stops.append(across(p, t, n, lo, hi, 0, .4).intersection(inner))
    infra = load('osm_infrastructure'); sig = list(load('city_traffic_signals').geometry); white, yellow, green, cross, stops, walkmarks, bars = [], [], [], [], [], [], []

    # --- crosswalks
    inf = infra[infra['class'].eq('crossing')]; tags = inf.source_tags.fillna('').astype(str)
    zebra_pts = list(inf.geometry[tags.str.contains('"crossing:markings": "(?:zebra|ladder)') | tags.str.contains('"crossing": "zebra"')].centroid)
    done = []
    def crosswalk(c, t, n, hw, zebra):
        """Draws one, unless there is one within 9 m; -> where it is, or None if it can't be."""
        c = np.asarray(c)
        for d in done:
            if np.hypot(*(c-d)) < 9: return d
        near = across(c, t, n, -hw-3, hw+3, 0, 3).intersection(inner)
        near = [a for a in polygons(near) if a.distance(Point(c)) < 2.5]
        if not near: return None
        near = U(near)
        if near.area > 3*2*(hw+2.5) or near.area < 9: return None
        done.append(c); cross.append(near)
        v = (shapely.get_coordinates(near)-c)@n
        if zebra: walkmarks.extend(across(c, t, n, k, k+.6, 0, 3).intersection(near) for k in np.arange(v.min()+.3, v.max()-.5, 1.2))
        else: walkmarks.extend(across(c, t, n, v.min()-1, v.max()+1, a, .2).intersection(near) for a in (-1.4, 1.4))
        return c
    is_zebra = lambda c: any(Point(c).distance(z) < 9 for z in zebra_pts)

    signals = shapely.STRtree(sig); marked = tags.str.contains('"crossing:markings": "(?:yes|zebra|lines|ladder)') | tags.str.contains('"crossing": "(?:marked|zebra|traffic_signals|uncontrolled)"') & ~tags.str.contains('"crossing:markings": "no"')
    # the map draws many crossings as lines from sidewalk to sidewalk: those marked, or at a signal, exactly where they are
    at_kerb = r.geometry[r.kind.eq('crossing')].values; mk = shapely.STRtree(inf.geometry[marked].values)
    for g in at_kerb:
        if g.length > 40 or not (len(mk.query(g, predicate='dwithin', distance=1.5)) or len(signals.query(g, predicate='dwithin', distance=16))): continue
        for q in parts(g.intersection(closed)):
            if q.geom_type != 'LineString' or q.length < 4: continue
            p = shapely.get_coordinates(q)[[0, -1]]; n = (p[1]-p[0])/max(np.hypot(*(p[1]-p[0])), .1); c = p.mean(0); crosswalk(c, np.array([n[1], -n[0]]), n, q.length/2, is_zebra(c))
    for c, i, j in J:
        if not len(signals.query(c, predicate='dwithin', distance=24)): continue
        for a, b in ((i, j), (j, i)):
            l, o = lines[a], lines[b]; s0 = l.g.project(c)
            for sgn in (-1, 1):
                d = s0+sgn*(o.hw+2.2)
                if not 1 < d < l.L-1: continue
                p, t, n = l.at([d]); p, t, n = p[0], t[0], n[0]
                p = p+n*np.interp(d, l.s, l.c); at = crosswalk(p, t, n, l.hw, is_zebra(p))
                if at is None or not (l.cls in MAIN or o.cls in MAIN): continue
                bar(l, d+(at-p)@t+sgn*2.9, -sgn)
    # stop signs where a side street meets a bigger one
    st = infra[infra['class'].eq('stop')]; way = r[r['class'].isin(list(HALF))]; wt = shapely.STRtree(way.geometry.values); lt = shapely.STRtree([l.g for l in lines])
    for q, tag in zip(st.geometry, st.source_tags.fillna('')):
        k = wt.query_nearest(q, max_distance=1.5); m = lt.query(q, predicate='dwithin', distance=1.5) if len(k) else []
        if not len(m): continue
        g = way.geometry.values[k[0]]; a = g.project(q); v = shapely.get_coordinates(shapely.line_interpolate_point(g, [max(a-3, 0), min(a+3, g.length)])); v = (v[1]-v[0])*(-1 if '"backward"' in tag else 1); l = lines[m[0]]; d = l.g.project(q); t = l.at([d])[1][0]
        ahead = [o for o in lt.query(q, predicate='dwithin', distance=17) if o != m[0] and lines[o].cls in MAIN]
        if not ahead or not 6 < d < l.L-.5: continue
        s0 = l.g.project(l.g.interpolate(d)); side = 1 if v@t > 0 else -1; o = lines[ahead[0]]; x = shapely.shortest_line(l.g, o.g); at = l.g.project(shapely.get_point(x, 0)); stop_at = at-side*(o.hw+2.6)
        if 1 < stop_at < l.L-1 and not any(np.hypot(*(l.at([stop_at])[0][0]-c)) < 6 for c in done): bar(l, stop_at, side)
    drive = [l.g for l in lines]; dt = shapely.STRtree(drive)
    pts = [(g.centroid, False) for g in inf.geometry[tags.str.contains('"crossing:markings": "(?:yes|zebra|lines|ladder)') | tags.str.contains('"crossing": "(?:marked|zebra|traffic_signals|uncontrolled)"')] if g.geom_type == 'Point']
    for q, _ in pts+[(g, True) for g in sig]:
        k = dt.query_nearest(q, max_distance=8 if _ else 2)
        if not len(k): continue
        l = lines[k[0]]; d = l.g.project(q); p, t, n = l.at([d]); p = p[0]+n[0]*np.interp(d, l.s, l.c)
        if shapely.contains_xy(zone, *p): continue
        crosswalk(p, t[0], n[0], l.hw, is_zebra(p))

    # --- lines
    for l in lines: l.half = 0
    one = lru_cache(None)(lambda l: int(np.abs(flow(l, np.linspace(0, l.L, 9))).mean() > .6)); rank = lambda l: -list(HALF).index(l.cls)
    def first(l, o, through):
        """A one-way half against what it parts from: a street that goes on, or one with two directions, or a bigger one keeps its lines."""
        if not (one(l) or one(o)): return None
        return -1 if through else one(o)-one(l) or np.sign(rank(l)-rank(o))
    splits(lines, first)
    for l in lines:
        arts = shapely.contains_xy(arterial, *l.at(np.linspace(0, l.L, 9))[0].T).mean() > .6
        if not (l.cls in MAIN or (arts and l.cls != 'living_street')) or l.L < 12: continue
        mid = l.at(np.linspace(0, l.L, 9))[0]; is_one = one(l)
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
                # a side with a cycle path of its own behind the kerb has none on the road
                k = np.flatnonzero(on); q, _, m = l.at(l.s[k]); sides = [sd for sd in sides if apart.is_empty or np.mean(shapely.dwithin(shapely.points(q+m*(l.c[k]+sd*(np.broadcast_to(W, l.s.shape)[k]/2+3))[:, None]), apart, 4)) < .5]
                l.bike = [(sd, bw, bool(two), on) for sd in sides]
                for sd in sides:
                    green += [g.intersection(reach) for g in ribbon(l, sd*(W/2-bw/2-.2), bw)]
                    white += [g.intersection(reach) for g in ribbon(l, sd*(W/2-bw-.26), .12)]
                    if sd > 0: hi = hi-(bw+.3)*on
                    else: lo = lo+(bw+.3)*on
        drive_w = float(np.median((hi-lo)[l.ok])) if l.ok.any() else float(np.median(hi-lo))
        if drive_w < 5.5: continue
        lanes = int(np.clip(round(drive_w/3.2), 2, 6)); quiet = not arts and l.cls not in ('trunk', 'primary', 'secondary', 'tertiary') and drive_w > 7
        two = max(lanes//2, 1); mid = (lo+hi)/2; at = [mid-1.5, mid+1.5] if quiet else [lo+(hi-lo)*(k+.5)/lanes for k in range(lanes)] if is_one or (l.cls == 'trunk' and lanes == 3) else [mid+(e-mid)*(k+.5)/two for e in (lo, hi) for k in range(two)]
        l.lay = at, lo, hi, bool(is_one), quiet
        if plan: continue
        for o in at: worn['track'] += ribbon(l, o-.78, .5)+ribbon(l, o+.78, .5); worn['oil'] += ribbon(l, o, .5)
        if quiet or arts: worn['parked'] += ribbon(l, lo+1.1, 1.1)+ribbon(l, hi-1.1, 1.1)
        line = partial(ribbon, l, rivals=l.rivals)
        if is_one:
            for k in range(1, lanes): white += line(lo+(hi-lo)*k/lanes, .12, dash=True)
        elif l.cls == 'trunk' and lanes == 3:                       # one lane each way and one in the middle that changes direction
            for k in (1, 2): yellow += line(lo+(hi-lo)*k/3, .12, dash=True)
            for e in (lo+.35, hi-.35): white += line(e, .12)
        else:
            half = max(lanes//2, 1); mid_off = (lo+hi)/2
            if arts or l.cls in ('trunk', 'primary', 'secondary'):
                for d in (-.14, .14): yellow += line(mid_off+d, .11)
            else: yellow += line(mid_off, .12)
            for k in range(1, half):
                white += line(mid_off+(hi-mid_off)*k/half, .12, dash=True)+line(mid_off+(lo-mid_off)*k/half, .12, dash=True)
    if plan: return lines, bars, cross
    # nothing runs through junctions, crosswalks or onto the pavement
    stop = U(stops) if stops else shapely.Polygon(); cw = U(cross)
    excl = U([U(Z).buffer(1, quad_segs=2), cw.buffer(1.4, quad_segs=2), stop.buffer(.2)])
    clip = lambda g: U(g).difference(excl).intersection(inner)
    hy, hw, wall = (q.difference(above) for q in highway(r))
    lay = [U([clip(yellow), hy.intersection(inner)]), U([clip(white), U(walkmarks).intersection(inner), stop, hw.intersection(inner)]), clip(green)]
    for g in r.geometry[r.kind.eq('lane')]: worn['track'] += [shapely.offset_curve(g, o).buffer(.25, cap_style='flat') for o in (-.78, .78)]
    queue = zone.buffer(18, quad_segs=2).difference(zone.buffer(.5, quad_segs=2)); worn['oil'] = [U(worn['oil']).intersection(queue)]; worn['parked'] = [U(worn['parked']).difference(zone.buffer(6, quad_segs=2))]      # oil drips where cars wait
    wear = gpd.GeoDataFrame([(k, U(g)) for k, g in worn.items()], columns=['kind', 'geometry'], geometry='geometry', crs=26910); f = WORK/'G3/wear'/f'{load.src}.parquet'; f.parent.mkdir(parents=True, exist_ok=True); wear.to_parquet(f)
    return dict(yellow=lay[0], white=lay[1], green=lay[2], wall=wall), dict(crosswalks=len(cross), stop_bars=len(stops), junctions=len(J))

class Lift:
    """How far the walk stands above the road: 0.15 m, sloping down over the last metre to where people, bikes and cars cross the kerb (W.low)."""
    RAMP = 1.1
    def __init__(s, low):
        s.near = low.buffer(s.RAMP, quad_segs=3); s.low = low; e = [c for p in polygons(low) for ring in [p.exterior, *p.interiors] for c in [shapely.get_coordinates(ring)]]
        s.tree = shapely.STRtree(shapely.linestrings(np.concatenate([np.stack([c[:-1], c[1:]], 1) for c in e]))) if e else None; shapely.prepare(s.low)
    def __call__(s, xy):
        out = np.full(len(xy), KERB)
        if s.tree is None or not len(xy): return out
        u, inv = np.unique(np.round(xy, 3), axis=0, return_inverse=True); q = shapely.points(u); i, d = s.tree.query_nearest(q, max_distance=s.RAMP, return_distance=True, all_matches=False); h = np.full(len(u), KERB)
        h[i[0]] = KERB*d/s.RAMP; h[shapely.intersects_xy(s.low, u[:, 0], u[:, 1])] = 0; return np.maximum(h, .015)[inv.ravel()]

class Walk:
    """Seawall paths lie at the height streets/level.py worked out, also where the ground under their edge already falls to the water."""
    def __init__(s, src, G, up):
        f = WORK/'ways'/f'{src}_levels.parquet'; s.G, s.up, s.tree = G, up, None
        if not f.exists(): return
        l = gpd.read_parquet(f); l = l[l.kind.eq('seawall')]
        if len(l): c, i = shapely.get_coordinates(shapely.segmentize(l.geometry.values, 1.), include_z=True, return_index=True); s.tree, s.z, s.half = cKDTree(c[:, :2]), c[:, 2], l.half.to_numpy()[i]
    def __call__(s, xy):
        if s.tree is None or not len(xy): return np.full(len(xy), s.up)
        d, i = s.tree.query(xy); on = np.clip((s.half[i]+1.6-d)/1., 0, 1); return s.up+on*np.clip(s.z[i]-s.G(xy), 0, 5)

def colour(cls, n):
    """Linear colour bytes and the class."""
    v = np.round(((RGB[C[cls]]/255+.055)/1.055)**2.4*255); return np.tile([*v, C[cls]], (n, 1))
def drawn(G, src):
    """G.land, but as high as terrain/pack.py really draws it: beside seawalls, and inside the cells of steep banks, its mesh stands above the ground file."""
    from pipeline.common.ground import dtm, level
    land = G.land
    if level(src) is None: return land
    from pipeline.terrain import pack as t
    d = dtm(src); X, Y, H, _, W, T = t.near(src, d, t.shore(src), t.wallzone(d, src), t.beds(src, d)); T = T[(W[T, 0] == 0).all(1)]; P = np.c_[X+G.e0, Y+G.n0, H]; Q = P[T]; T = T[np.any([(m := Q[:, u].mean(1))[:, 2]-land(m[:, :2]) > .01 for u in ([0], [1], [2], [0, 1], [1, 2], [2, 0], [0, 1, 2])], 0)]; A, B, C_ = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]; b, c = B-A, C_-A
    w = b[:, 0]*c[:, 1]-b[:, 1]*c[:, 0]; k = np.abs(w) > 1e-3; A, b, c, w, T = A[k], b[k], c[k], w[k], T[k]; tree = shapely.STRtree(shapely.polygons(P[T][:, :, :2]))
    def f(xy):
        xy = np.asarray(xy, float).reshape(-1, 2); z = land(xy); i, k = tree.query(shapely.points(xy), predicate='intersects')
        if len(i): q = xy[i]-A[k, :2]; np.maximum.at(z, i, A[k, 2]+((q[:, 0]*c[k, 1]-q[:, 1]*c[k, 0])*b[k, 2]+(b[k, 0]*q[:, 1]-b[k, 1]*q[:, 0])*c[k, 2])/w[k])
        return z
    return f
def over(G, xy, lift):
    """Heights of a layer `lift` above the ground or the sidewalk's base, but never under the terrain as it is drawn: that stands up to 10 cm above the base in places."""
    up = lift(xy) if callable(lift) else np.full(len(xy), float(lift)); return np.maximum(G(xy)+up, G.land(xy)+np.minimum(up, .015))
def flat_layer(G, geom, lift, cls, tol):
    T = drape(G, geom, tol); xy = T.reshape(-1, 2)
    return np.c_[xy, over(G, xy, lift)], np.tile([0, 0, 1.], (len(xy), 1)), colour(cls, len(xy)), np.arange(len(xy)).reshape(-1, 3)

def follow(G, L, tol=.012):
    """The same lines with one more corner in the middle of every piece the ground leaves by more than tol."""
    if not len(L): return L
    c, i = shapely.get_coordinates(np.array(L, object), return_index=True); a, b = c[:-1], c[1:]; m = (a+b)/2; z = G(c); k = np.flatnonzero((i[1:] == i[:-1]) & (np.abs(G(m)-(z[:-1]+z[1:])/2) > tol) & (np.hypot(*(b-a).T) > .5))
    return list(shapely.linestrings(np.insert(c, k+1, m[k], 0), indices=np.insert(i, k+1, i[k]))) if len(k) else L

def kerbs(G, walk, high=KERB, cls='kerb', gutter=None):
    """Upright faces round the polygons. gutter: the carriageway; a concrete strip is laid on it along the kerb."""
    lift = high if callable(high) else None; L = [shapely.segmentize(ring, 4.) for p in polygons(shapely.orient_polygons(walk)) for ring in [p.exterior, *p.interiors]]
    if lift is not None and lift.tree is not None and L:              # corners where the ramps begin and end
        L = np.array(L, object); near = shapely.intersects(L, lift.near); cut = L[near]; flat = lift.low.buffer(.02, quad_segs=1)
        one = lambda g: [p for q in shapely.get_parts(g) for p in shapely.get_parts(shapely.line_merge(q)) if p.geom_type == 'LineString']
        L = [*L[~near], *one(shapely.difference(cut, lift.near)), *one(shapely.difference(shapely.intersection(cut, lift.near), flat)), *one(shapely.intersection(cut, flat))]
    for _ in range(3): L = follow(G, L)
    c, i = shapely.get_coordinates(np.array(L, object), return_index=True) if len(L) else (np.zeros((0, 2)), np.zeros(0)); same = i[1:] == i[:-1]; a, b = c[:-1][same], c[1:][same]
    d = b-a; n = np.linalg.norm(d, axis=1); k = n > .05; a, b, d, n = a[k], b[k], d[k], n[k]; m = (a+b)/2
    k = (m[:, 0] > G.e0) & (m[:, 0] < G.e0+SRC) & (m[:, 1] > G.n0) & (m[:, 1] < G.n0+SRC); a, b, d, n = a[k], b[k], d[k], n[k]; za, zb = G(a), G(b); ha, hb = over(G, a, high)-za, over(G, b, high)-zb
    out = np.c_[d[:, 1], -d[:, 0]]/np.maximum(n, 1e-9)[:, None]
    if gutter is not None:                                             # at the back, where the ground outside is as high as the slab, there is no face to see
        q = (a+b)/2+out*.3; shapely.prepare(gutter); k = shapely.contains_xy(gutter, q[:, 0], q[:, 1]) | (G(q) < np.minimum(za+ha, zb+hb)-.02); a, b, za, zb, ha, hb, out = a[k], b[k], za[k], zb[k], ha[k], hb[k], out[k]
    P = np.stack([np.c_[a, za-.3], np.c_[b, zb-.3], np.c_[b, zb+hb], np.c_[a, za+ha]], 1).reshape(-1, 3); Nn = np.repeat(np.c_[out, np.zeros(len(a))], 4, 0); I = (np.arange(len(a))[:, None]*4+[0, 1, 2, 0, 2, 3]).reshape(-1, 3)
    if gutter is not None and len(a):
        shapely.prepare(gutter); q = (a+b)/2+out*.25; k = shapely.contains_xy(gutter, q[:, 0], q[:, 1]); a, b, out = a[k], b[k], out[k]; h = G.land          # on the terrain itself, not on the sidewalk's base
        for _ in range(3):                                             # one more joint where the ground bulges up between two, or leaves a hollow
            m = (a+b)/2; bend = np.stack([h(m+out*w)-(h(a+out*w)+h(b+out*w))/2 for w in (0, STRIP)]); k = ((bend.max(0) > .009) | (bend.min(0) < -.03)) & (np.hypot(*(b-a).T) > .6); a, b, out = np.r_[a, m[k]], np.r_[np.where(k[:, None], m, b), b[k]], np.r_[out, out[k]]
        a2, b2 = a+out*STRIP, b+out*STRIP; Q = np.stack([np.c_[a, h(a)+LAY], np.c_[a2, h(a2)+LAY-.006], np.c_[b2, h(b2)+LAY-.006], np.c_[b, h(b)+LAY]], 1).reshape(-1, 3); I = np.r_[I, (np.arange(len(a))[:, None]*4+[0, 1, 2, 0, 2, 3]).reshape(-1, 3)+len(P)]; P = np.r_[P, Q]; Nn = np.r_[Nn, np.tile([0, 0, 1.], (len(Q), 1))]
    return P, Nn, colour(cls, len(P)), I

def stairs(G, flights):
    """Real treads: the ground's own profile cut into risers of about 16 cm, with cheeks at the sides."""
    P, Nn = [], []
    for g, w in flights:
        l = Line(g, None, 'steps'); d = np.linspace(0, l.L, max(int(l.L/.25), 4)+1); p, t, n = l.at(d); z = np.maximum.accumulate(G(p)); rise = z[-1]-z[0]; k = int(round(rise/.16))
        if k < 2 or rise/l.L > 1.2 or not (G.e0 <= p[0, 0] < G.e0+SRC and G.n0 <= p[0, 1] < G.n0+SRC): continue
        cut = np.interp(np.arange(k+1)*rise/k, z-z[0]+np.arange(len(z))*1e-6, d); cut[-1] = l.L; q, t, n = l.at(cut); top = z[0]+(np.arange(k)+1)*rise/k+.02; low = top-rise/k; a, b, na, nb = q[:-1], q[1:], n[:-1]*w, n[1:]*w; at = lambda xy, h: np.c_[xy, h]
        P += [np.stack(f, 1) for f in ((at(a-na, low-.1), at(a-na, top), at(a+na, top), at(a+na, low-.1)), (at(a-na, top), at(b-nb, top), at(b+nb, top), at(a+na, top)),
                                       (at(a-na, low-.5), at(b-nb, low-.5), at(b-nb, top), at(a-na, top)), (at(b+nb, low-.5), at(a+na, low-.5), at(a+na, top), at(b+nb, top)))]
        up = np.zeros((k, 3)); up[:, 2] = 1; f = -np.c_[t[:-1], np.zeros(k)]; side = np.c_[n[:-1], np.zeros(k)]; Nn += [f, up, -side, side]
    if not P: return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 4)), np.zeros((0, 3), int)
    P, Nn = np.concatenate(P), np.concatenate(Nn); m = len(P); return P.reshape(-1, 3), np.repeat(Nn, 4, 0), colour('steps', 4*m), (np.arange(m)[:, None]*4+[0, 1, 2, 0, 2, 3]).reshape(-1, 3)

def pits(src, W):
    """Street trees in paving stand in a square of earth, 1.2 m, square with the kerb."""
    T = standing(src); road = polygons(W.closed)
    if not len(T) or W.paved.is_empty or not road: return shapely.Polygon()
    shapely.prepare(W.paved); T = T[shapely.contains_xy(W.paved, T[:, 0], T[:, 1])]; q = shapely.points(T[:, :2]); edge = np.array([p.boundary for p in road], object)
    if not len(q): return shapely.Polygon()
    i, j = shapely.STRtree(edge).query_nearest(q, max_distance=6, all_matches=False); c = shapely.get_coordinates(q[i]); v = shapely.get_coordinates(shapely.shortest_line(q[i], edge[j])).reshape(-1, 2, 2); v = v[:, 1]-v[:, 0]; v /= np.maximum(np.linalg.norm(v, axis=1), 1e-6)[:, None]; u = np.c_[-v[:, 1], v[:, 0]]
    return U(shapely.polygons(np.stack([c+(v*a+u*b)*.6 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1))).intersection(W.paved)

def marks_on_paths(r, W):
    """Between a walking and a cycling path side by side: a white line. Down a wide two-way cycling path: a dashed yellow one."""
    foot, ride = U([W.path, W.side, W.plaza]), U([W.bike, W.path]); white = shapely.Polygon()
    if not W.bike.is_empty: near = W.bike.boundary.intersection(foot.buffer(.45)); white = U([LineString(ease(shapely.get_coordinates(shapely.simplify(p, .15)), 6., .5)).buffer(.06, cap_style='flat') for p in parts(shapely.line_merge(near)) if p.geom_type == 'LineString' and p.length > 12])
    m = r[r.kind.eq('bike') & r.name.notna() & (r.oneway == 0) & ~r.wood]; yellow = []
    for _, g in m.groupby('name'):
        for p in parts(shapely.line_merge(U(g.geometry.values))):
            if p.length > 60: l = Line(p, None, 'cycleway'); l.s = np.array([0., l.L]); l.c = np.zeros(2); yellow += ribbon(l, 0, .1, dash=True)
    return white.difference(W.closed), U(yellow).intersection(W.bike.buffer(-.4)).difference(white.buffer(.3)) if yellow else shapely.Polygon()

def stalls(load, r, W, G, half=.055, lift=.03, tol=.016):
    """White lines between the bays of open car parks, INVENTED like the bays (cars/bays.py; pipeline.cars stands its cars in the same ones): one long rectangle each, cut only where the ground bends. None over a step or wall in the ground, on green, in a building or on a landmark's plan."""
    from pipeline.cars.bays import WIDE, DEEP, bays
    from pipeline.common.landmarks import outline
    c, v = bays(load, U([W.closed, W.walk]))[:2]; k = ((c > [G.e0-9, G.n0-9]) & (c < [G.e0+SRC+9, G.n0+SRC+9])).all(1); c, v = c[k], v[k]
    if not len(c): return np.zeros((0, 3)), np.zeros((0, 3)), colour('white', 0), np.zeros((0, 3), int)
    n = np.c_[-v[:, 1], v[:, 0]]; m = np.stack([c-n*WIDE/2, c+n*WIDE/2], 1).reshape(-1, 2); v = np.repeat(v, 2, 0); twin = np.array(sorted(cKDTree(m).query_pairs(.6))).reshape(-1, 2); keep = np.ones(len(m), bool)
    for a, b in twin[np.abs((v[twin[:, 0]]*v[twin[:, 1]]).sum(1)) > .95]:      # two bays share the line between them
        if keep[a]: keep[b] = False
    m, v = m[keep], v[keep]; f = WORK/'vec/ubc_soft.parquet'; water = load('osm_water')
    off = np.concatenate([polygons(g) for g in (*footprints(load.src).geometry.values, outline(), *water.geometry[water.geom_type.str.contains('Polygon')], *(load('ubc_soft').geometry if f.exists() else []),
                                                verge(r), *(getattr(W, k) for k in ('rest', 'path', 'bike', 'side', 'plaza', 'gravel', 'trail')))]+[np.zeros(0, object)])
    on = np.ones(len(m), bool); on[shapely.STRtree(off).query(shapely.linestrings(np.stack([m-v*DEEP/2, m+v*DEEP/2], 1)), predicate='dwithin', distance=.1)[0]] = False; m, v = m[on], v[on]
    at = np.linspace(-.5, .5, 9); q = m[:, None]+v[:, None]*at[None, :, None]*DEEP; z = G(q.reshape(-1, 2)).reshape(-1, 9); k = np.abs(np.diff(z, axis=1)).max(1) < .15; m, v, q, z = m[k], v[k], q[k], z[k]; P, cuts = [], np.full(len(m), 8)
    for step in (2, 4, 8): i = np.arange(9); a = i//step*step; b = np.minimum(a+step, 8); cuts[np.abs(z-(z[:, a]+(z[:, b]-z[:, a])*(i-a)/step)).max(1) < tol] = 8//step
    for k in (1, 2, 4, 8):
        w = cuts == k; s = np.arange(0, 9, 8//k); e = q[w][:, s]; h = np.c_[-v[w][:, 1], v[w][:, 0]][:, None]*half; e = np.stack([e-h, e+h], 2); e = np.concatenate([e, (G(e.reshape(-1, 2))+lift).reshape(*e.shape[:3], 1)], 3)      # line, cut, side, xyz
        P.append(np.stack([e[:, :-1, 0], e[:, 1:, 0], e[:, 1:, 1], e[:, :-1, 0], e[:, 1:, 1], e[:, :-1, 1]], 2).reshape(-1, 3))
    P = np.concatenate(P); t = P.reshape(-1, 3, 3); a, b = t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]; turn = a[:, 0]*b[:, 1] < a[:, 1]*b[:, 0]; t[turn] = t[turn][:, ::-1]
    return P, np.tile([0, 0, 1.], (len(P), 1)), colour('white', len(P)), np.arange(len(P)).reshape(-1, 3)

def pack(src, chunks):
    """chunks: (map xyz, map normal, linear colour + class, triangles). One merged, welded mesh per leaf."""
    k = 0; P, Nn, K, I = [], [], [], []
    for p, n, c, i in chunks: P.append(p); Nn.append(n); K.append(c); I.append(i+k); k += len(p)
    P, Nn, lin, I = map(np.concatenate, (P, Nn, K, I))
    mid = P[I].mean(1)[:, :2]; count = 0
    def write(out):
        nonlocal count; names = []; (out/'0').mkdir()
        for name in leaves(src):
            e, n = parse(name); m = (mid[:, 0] >= e) & (mid[:, 0] < e+LEAF) & (mid[:, 1] >= n) & (mid[:, 1] < n+LEAF)
            if not m.any(): continue
            v = I[m].ravel().astype(int); local = np.c_[P[v, 0]-e, P[v, 2], -(P[v, 1]-n)]; nrm = np.c_[Nn[v, 0], Nn[v, 2], -Nn[v, 1]]
            key = np.c_[np.round(local*1000), np.round(nrm*127), lin[v]].astype('i8'); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            mesh = {'POSITION': local[first].astype('f4'), 'NORMAL': np.round(nrm[first]*127).astype('i1'), 'COLOR_0': lin[v][first].astype('u1'), 'indices': inv.ravel().astype('u4')}
            tiles.glb(out/'0'/f'{name}.glb', [mesh], name); count += int(m.sum()); names.append((name, mesh['POSITION'].min(0)+corner(name), mesh['POSITION'].max(0)+corner(name)))
        if not names: return None
        subprocess.run(['node', str(ROOT/'pipeline/streets/compress.mjs'), str(out/'0')], check=True)
        # an empty parent with error 4 m over each leaf: the viewer turns that into "load within 500 m"
        kids = [tiles.node(lo, hi, 4, children=[tiles.node(lo, hi, 0, f'0/{name}.glb')]) for name, lo, hi in names]
        return tiles.node(np.min([x[1] for x in names], 0), np.max([x[2] for x in names], 0), 1000, children=kids, refine='ADD')
    size = tiles.publish('streets', src, write); return count, size

def run(src):
    from pipeline.bridges.over import carried
    t = time.time(); load, r = vectors(src); G = Ground(src); G.land = drawn(G, src); W = of(src); marks, stats = paint(load, r, W.road, W.closed, carried(src, r));          # a highway over a street has its lines on the slab above (bridges/pack.py)
    lift = Lift(W.low)
    edge = shapely.box(G.e0, G.n0, G.e0+SRC, G.n0+SRC); own = lambda g: area(g.intersection(edge)); M = {}
    hole = pits(src, W)
    for k, cls, g in (('paved', 'sidewalk', W.paved.difference(hole)), ('boulevard', 'boulevard', W.boulevard), ('track', 'bike', W.track)):
        g = own(g); M[k] = flat_layer(G, g.difference(lift.near), KERB, cls, .05); M[k+' ramps'] = flat_layer(G, g.intersection(lift.near), lift, cls, .03)
    M['pits'] = flat_layer(G, own(hole), KERB-.02, 'pit', .05); M['kerb'] = kerbs(G, W.walk, lift, gutter=W.closed)
    M['apron'] = flat_layer(G, own(W.apron), .015, 'apron', .03); M['curb'] = flat_layer(G, own(W.curb), .11, 'kerb', .05); M['curb sides'] = kerbs(G, W.curb, .11)
    # asphalt without a kerb gets a crisp edge of its own; earth and gravel are left to the ground picture
    for k, cls, g in (('drive', 'drive', W.drive), ('path', 'path', W.path), ('bike', 'bike', W.bike), ('side', 'sidewalk', W.side)): M[k] = flat_layer(G, own(g.simplify(.04)), .02 if k == 'side' else Walk(src, G, .012), cls, .02)
    M['steps'] = stairs(G, W.steps); divide, dash = marks_on_paths(r, W); clear = W.walk.buffer(STRIP+.02, quad_segs=2).intersection(W.closed)          # no paint on the concrete along the kerb
    marks = {k: g if k == 'wall' or g.is_empty else area(g.difference(clear)) for k, g in marks.items()}
    for name, level, g in (('green', .02, marks['green']), ('white', .03, U([marks['white'], divide])), ('yellow', .03, U([marks['yellow'], dash]))): M[name] = flat_layer(G, own(g), Walk(src, G, level), name, .008)
    M['stalls'] = stalls(load, r, W, G)
    if not marks['wall'].is_empty: w = own(marks['wall']); M['wall'] = flat_layer(G, w, .85, 'kerb', .05); M['wall sides'] = kerbs(G, w, .85)
    count, size = pack(src, M.values())
    print(stats, {k: len(v[3]) for k, v in M.items() if len(v[3])}, f'tris {count}, {size/1e6:.2f} MB, {time.time()-t:.0f} s')

if __name__ == '__main__': run(sys.argv[1])
