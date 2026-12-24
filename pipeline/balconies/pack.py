"""Balconies of the residential towers. usage: python -m pipeline.balconies.pack SRC
Three kinds of building. Towers (and anything downtown) get the tower rule; low apartment blocks of 3 to 4 floors get small balconies
in a regular row on their long sides; ordinary houses get none.
Where the laser scan sees slab edges repeating up a wall the balconies are MEASURED (position, depth); elsewhere they are
INVENTED, seeded by building. Slabs always sit on the floor lines the wall shader draws."""
import sys, pickle, numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio.features as rf
from rasterio.transform import from_origin
from shapely.ops import unary_union
from pipeline.common.scan import read as scan_read
from pipeline.common import parts
from pipeline.common.grid import WORK, SRC, parse, world
from pipeline.common.landmarks import outline
from pipeline.buildings.build import landmark_bids
from pipeline.buildings.fronts import Fronts
from pipeline.streets.pack import Ground
from pipeline.streets.ways import of
from pipeline.style import assign

R, M = .25, 60                                   # raster of drawn roof heights
SLAB, RAIL = .2, 1.07
APTS = {'apartments', 'residential', 'terrace', 'dormitory'}
HOUSES = {'house', 'detached', 'semidetached_house', 'bungalow', 'garage', 'garages', 'shed'}
# x, y, z: cm from the tile's corner (x, z signed: a wall of an own building may reach past the edge, at most OUTSIDE)
OUTSIDE = 100
REC = np.dtype([('x', '<i4'), ('y', '<u2'), ('z', '<i4'), ('yaw', '<u2'), ('pitch', '<u2'), ('width', '<u2'), ('depth', 'u1'), ('n', 'u1'),
                ('rail', 'u1'), ('flags', 'u1'), ('seed', 'u1'), ('shade', 'u1')])   # one run of balconies above each other
LEFT, RIGHT, MEASURED, WRAP = 1, 2, 4, 8                # side panels; from the scan; runs past the wall's end by its depth, round a corner
GLASS, TINT, PICKET, SOLID = 0, 1, 2, 3

def lines(style, fh, top, high, ground=None):
    """The floor lines facade.ts draws, above the building's base: (first line, floor height, number of storeys above it).
    Floors are level and counted from `high`, the pavement on the building's highest side."""
    ground = high+(ground or {5: .3, 6: 0.}.get(style, 4.6))
    f = float(np.clip(min(round(fh/.025), 255)*.025, 2.2, 8))
    win = {2: 2.96*f/3, 3: 2.9*f/3.8, 4: 2.6*f/3.4, 5: 2.25*f/2.9}.get(style, f)
    return ground, f, max(0, int(np.floor((top-(.2 if style <= 2 else .5)-ground-min(win, f))/f))+1)

class Wall:
    """Coplanar wall faces of one building: a line in plan, u along it, and the drawn area in (u, v above base)."""
    def __init__(s, p, n, base):
        s.n = n[:2]/np.hypot(*n[:2]); s.t = np.array([-s.n[1], s.n[0]]); s.off = float((p[:, :2]@s.n).mean()); s.base = base; s.polys = []
    def add(s, p, t):
        uv = np.c_[p[:, :2]@s.t, p[:, 2]-s.base]; s.polys += [shapely.Polygon(uv[i]) for i in t]
    def done(s):
        s.area = unary_union([g for g in s.polys if g.area > 1e-4]).buffer(.02, join_style='mitre').buffer(-.01, join_style='mitre'); shapely.prepare(s.area)
        if not s.area.is_empty: s.u0, s.v0, s.u1, s.v1 = s.area.bounds
        return not s.area.is_empty
    def xy(s, u, d): return np.multiply.outer(u, s.t)+np.multiply.outer(np.asarray(d)+s.off, s.n)

def walls_of(x):
    faces = [(p, t, n) for w, p, t, n in x['lod']['2.2'] if w and np.hypot(*n[:2]) > .9]
    faces.sort(key=lambda f: -np.ptp(f[0][:, 0])-np.ptp(f[0][:, 1]))   # long faces set the planes
    W = []
    for p, t, n in faces:
        for w in W:
            if w.n@n[:2] > .999 and np.abs(p[:, :2]@w.n-w.off).max() < .04: w.add(p, t); break
        else:
            W.append(Wall(p, n, x['ground'])); W[-1].add(p, t)
    return [w for w in W if w.done()]

class Site:
    """Everything a balcony must not hit: drawn roofs, neighbours, carriageways."""
    def __init__(s, src, built, fp):
        e0, n0 = parse(src); N = int((SRC+2*M)/R); s.x0, s.y1 = e0-M, n0+SRC+M; s.N = N
        roofs = [(p, t) for x in built for w, p, t, n in x['lod']['2.2'] if not w and n[2] > -.5]
        shapes = sorted([(shapely.Polygon(p[i, :2]), float(p[i, 2].max())) for p, t in roofs for i in t], key=lambda g: g[1])
        shapes += [(g, 999.) for g in [outline()] if not g.is_empty]
        s.H = rf.rasterize([(g, z) for g, z in shapes if g.area > 1e-4], out_shape=(N, N), transform=from_origin(s.x0, s.y1, R, R), fill=-99., dtype='float32')
        top = {x['bid']: max((p[:, 2].max() for w, p, t, n in x['lod']['2.2']), default=0) for x in built}
        around = gpd.read_parquet(WORK/'G5'/f'{src}_around.parquet'); around = around[~around.bid.isin(fp.bid)]
        s.bid = np.r_[fp.bid.values, around.bid.values, -1]; s.geo = np.r_[fp.geometry.values, around.geometry.values, [outline()]]
        # neighbours outside the tile have no roof here: take them as tall
        s.top = np.r_[[top.get(b, 999.) for b in fp.bid], np.full(len(around), 999.), 999.]; s.tree = shapely.STRtree(s.geo)
        s.road = of(src).closed; shapely.prepare(s.road); s.G = Ground(src)
    def height(s, xy):
        j = ((xy[..., 0]-s.x0)/R).astype(int).clip(0, s.N-1); i = ((s.y1-xy[..., 1])/R).astype(int).clip(0, s.N-1); return s.H[i, j]
    def free(s, w, bid, u0, u1, d):
        """-> (lowest z a slab may have, plan polygon): above every roof it would hang over, 3 m from neighbours, 5 m over a road."""
        U, D = np.meshgrid(np.linspace(u0+.05, u1-.05, int((u1-u0)/.2)+2), np.linspace(.3, d+.05, int(d/.2)+2))
        low = float(s.height(w.xy(U, D)).max())+.1
        poly = shapely.Polygon(w.xy(np.array([u0, u1, u1, u0]), np.array([.05, .05, d, d])))
        for k in s.tree.query(poly, predicate='dwithin', distance=3):
            if s.bid[k] != bid: low = max(low, s.top[k]+.1)
        xy = w.xy(np.array([u0, u1, (u0+u1)/2]), np.full(3, d)); g = s.G(xy)
        low = max(low, float(g.max())+2.6)
        if s.road.intersects(poly): low = max(low, float(g.max())+5.05)
        return low, poly

def evidence(w, pts, lines, other):
    """Slab edges in the scan: stretches of this wall where returns off its face repeat every floor. -> [(u centre, width, depth, inside?)]"""
    g, fh, nf = lines; found = []
    u = pts[:, :2]@w.t; d = pts[:, :2]@w.n-w.off; v = pts[:, 2]-w.base
    base = (u > w.u0) & (u < w.u1) & (v > g-.6) & (v < w.v1-1.5) & (np.abs(d) < 2.5) & (np.abs(d) > .45)
    base[base] &= ~other(pts[base, :2])
    for sign in (1, -1):
        k = base & (np.sign(d) == sign); uu, vv, dd = u[k], v[k], np.abs(d[k])
        if len(uu) < 14: continue
        pitch = other.pitch                                              # candidate floor spacings
        z = np.exp(2j*np.pi*np.outer(vv, 1/pitch)); hits = []
        for a in np.arange(w.u0, w.u1-3.9, 1.):
            m = (uu >= a) & (uu < a+4); n = int(m.sum())
            if n < 14: continue
            mean = z[m].mean(0); j = int(np.abs(mean).argmax()); Rz = abs(mean[j]); f = pitch[j]
            if Rz < .65 or n*Rz*Rz < 11 or not 2.68 < f < 3.32: continue      # a best spacing at the end of the search is no spacing
            ph = (np.angle(mean[j])/(2*np.pi)*f) % f; res = (vv[m]-ph+f/2) % f-f/2; inph = np.abs(res) < .3
            storeys = np.unique(np.round((vv[m][inph]-ph)/f))
            if len(storeys) < 5 or inph.mean() < .75 or np.ptp(storeys) > 2*len(storeys): continue
            hits.append((a, a+4, float(np.quantile(dd[m][inph], .85)), float(f), np.flatnonzero(m)[inph]))
        runs = []
        for h in hits:
            if runs and h[0] <= runs[-1][-1][1]-1: runs[-1].append(h)
            else: runs.append([h])
        for run in runs:
            who = np.unique(np.concatenate([h[4] for h in run])); lo, hi = np.quantile(uu[who], [.02, .98])
            lo, hi = max(w.u0, lo-.3), min(w.u1, hi+.3)
            if hi-lo < 2: continue
            if hi-lo < 3: c = (lo+hi)/2; lo, hi = max(w.u0, c-1.5), min(w.u1, c+1.5)
            depth = float(np.median([h[2] for h in run])); f = float(np.median([h[3] for h in run])); parts = max(1, int(round((hi-lo)/4.5)))
            for i in range(parts):
                found.append(((lo+(hi-lo)*(i+.5)/parts), (hi-lo)/parts-(.35 if parts > 1 else 0), depth, sign < 0, f))
    return found

def invented(W, lines, rng):
    """Stacks for the walls without measured ones: (wall, u0, u1, flags), corner wraps first."""
    wide, depth = rng.uniform(3.1, 4.4), rng.uniform(1.3, 1.8); cols = int(rng.integers(1, 4)); wrap = rng.random() < .7
    g = lines[0]; high = lambda w: w.v1 > g+5 and w.u1-w.u0 >= 6
    big = [w for w in W if high(w)]; out = []; used = {}
    if wrap:
        for a in big:
            end = a.xy(a.u1, 0)
            for b in big:
                if a.t[0]*b.t[1]-a.t[1]*b.t[0] < .9 or abs(a.t@b.t) > .2 or np.hypot(*(b.xy(b.u0, 0)-end)) > .25: continue
                wa = min(wide, (a.u1-a.u0)/2-.3); wb = min(wide, (b.u1-b.u0)/2-.3)
                out += [(a, a.u1-wa, a.u1+depth, depth, RIGHT | LEFT | WRAP), (b, b.u0, b.u0+wb, depth, RIGHT)]
                used.setdefault(id(a), []).append((a.u1-wa, a.u1)); used.setdefault(id(b), []).append((b.u0, b.u0+wb))
    for w in big:
        have = used.get(id(w), []); L = w.u1-w.u0
        n = min(cols, int((L-6)//6)+1)-len(have)
        if not wrap and not have and L > 9 and rng.random() < .5 and cols > 1:   # a pair at the ends
            out += [(w, w.u0+.15, w.u0+.15+wide, depth, LEFT | RIGHT), (w, w.u1-.15-wide, w.u1-.15, depth, LEFT | RIGHT)]; continue
        for i in range(max(0, n)):
            c = w.u0+L*(i+1)/(n+1); ww = min(wide, L-1.6)
            if all(c+ww/2+.6 < a or c-ww/2-.6 > b for a, b in have): out.append((w, c-ww/2, c+ww/2, depth, LEFT | RIGHT))
    return out

def low_rise(W, lines, rng):
    """A walk-up: one row of small balconies on each long side, evenly spaced."""
    g = lines[0]; wide, depth = rng.uniform(2.3, 3.2), rng.uniform(1.0, 1.35); bay = rng.uniform(6.2, 8.5); out = []
    good = [w for w in W if w.v1 > g+5 and w.u1-w.u0 >= 6]
    long = max((w.u1-w.u0 for w in good), default=0)
    for w in good:
        L = w.u1-w.u0
        if L < .55*long: continue
        n = max(1, int(L//bay)); ww = min(wide, L/n-1.6)
        out += [(w, c-ww/2, c+ww/2, depth, LEFT | RIGHT) for c in w.u0+L*(np.arange(n)+.5)/n]
    return out

def publish(src, recs):
    up = parts.up([q[1]/100-10 for q in recs]); r = np.array([(q[0], q[1]-up*100, *q[2:]) for q in recs], REC); return parts.publish('balconies', src, r, dict(scale=.01), parts.raised(up))

def main(src):
    f = WORK/'G5'/f'{src}_built.pkl'
    built = pickle.load(open(f, 'rb')) if f.exists() else []
    if not built:
        publish(src, []); print(src, 'no buildings' if f.exists() else 'no built buildings (run pipeline.buildings.build)', '-> no balconies'); return
    fp = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet').reset_index(drop=True)
    style = pd.read_parquet(WORK/'G7'/f'{src}_style.parquet').set_index('bid')
    b, _ = assign.buildings(src); b = b.reset_index(drop=True); o = assign.osm(b); par = assign.parcels(b)
    info = pd.DataFrame(dict(bid=b.bid, cls=b.cls, ocls=o['class'], sub=o.subtype, zone=par.zone, year=par.year, area=b.area)).set_index('bid')
    gone = landmark_bids(fp); site = Site(src, built, fp)
    highs = dict(zip(fp.bid, fp.high)) if 'high' in fp else {}                 # column written by buildings.build --pack
    f = scan_read(src); k = np.isin(f.label, (1, 5, 6))
    P = np.c_[np.asarray(f.x)[k], np.asarray(f.y)[k], np.asarray(f.z)[k]]; P = P[np.argsort(P[:, 0])]
    recs, rows, stats = [], [], dict(residential=0, buildings=0, low_rise=0, houses_left_bare=0, measured=0, invented=0); cx, cy, cz = parts.corner(src)
    fronts = Fronts(src)
    for x in built:
        bid = x['bid']
        if bid not in style.index or bid not in info.index or bid in gone: continue
        st, a = style.loc[bid], info.loc[bid]; sty = int(st['style'])
        tags = {str(a.cls), str(a.ocls)}
        apts = bool(tags & APTS) or str(a.zone).startswith('RM') and not tags & {'commercial', 'office', 'retail', 'church', 'school'}
        if not (sty == 2 or sty in (3, 4, 5) and apts): continue
        W = walls_of(x)
        if not W: continue
        h = max(w.v1 for w in W); high = float(np.nan_to_num(highs.get(bid, 0.))); tall, own = fronts.floors(x, sty, float(st.floor_height), high); g, fh, nf = lines(sty, own, h, high, tall)
        if h < 8: continue
        zone = str(a.zone)
        # downtown (DD) keeps the tower rule for everything but plain houses
        if tags & HOUSES or h < 15 and not zone.startswith('DD') and (a.area < 250 or zone.startswith('R') and not zone.startswith('RM') and 'apartments' not in tags and a.area < 450):
            stats['houses_left_bare'] += 1; continue
        low_block = h < 15 and not zone.startswith('DD') and sty != 2
        stats['residential'] += 1
        rng = np.random.default_rng(int(bid)); year = float(a.year) if np.isfinite(a.year) else (1995 if h > 60 else 1975)
        if year >= 1990: rail = GLASS if rng.random() < .65 else TINT
        elif year >= 1975: rail = [PICKET, GLASS, TINT, SOLID][rng.choice(4, p=[.45, .25, .2, .1])]
        else: rail = [SOLID, PICKET, TINT][rng.choice(3, p=[.55, .35, .1])]
        shade = int(rng.integers(0, 256)); seed = int(rng.integers(0, 256))
        # laser points and footprints near this building
        lo = np.min([w.xy([w.u0, w.u1], [0, 0]).min(0) for w in W], 0)-3; hi = np.max([w.xy([w.u0, w.u1], [0, 0]).max(0) for w in W], 0)+3
        q = P[np.searchsorted(P[:, 0], lo[0]):np.searchsorted(P[:, 0], hi[0])]; q = q[(q[:, 1] > lo[1]) & (q[:, 1] < hi[1])]
        near = [site.geo[i] for i in site.tree.query(shapely.box(*lo, *hi)) if site.bid[i] != bid]
        others = unary_union(near) if near else shapely.Polygon()
        other = lambda xy: shapely.contains_xy(others, xy[:, 0], xy[:, 1]) if len(xy) else np.zeros(0, bool)
        other.pitch = np.arange(2.55, 3.46, .025)
        cands = []
        for w in W:
            if low_block or w.u1-w.u0 < 6 or w.v1 < g+9: continue
            for uc, wd, dp, inside, pitch in evidence(w, q, (g, fh, nf), other):
                # behind the drawn wall (recessed) a balcony cannot be seen: it gets a shallow projection
                d = .7 if inside else float(np.clip(dp, .8, 2.2))
                u0, u1 = max(w.u0, uc-wd/2), min(w.u1, uc+wd/2)
                cands.append((w, u0, u1, d, LEFT | RIGHT | MEASURED, dict(scan_depth=-dp if inside else dp, scan_pitch=pitch)))
        have = {id(c[0]) for c in cands}
        cands += [(*c, {}) for c in (low_rise if low_block else invented)(W, (g, fh, nf), rng) if id(c[0]) not in have]
        mine, any_ = [], False
        for w, u0, u1, d, flags, scan in cands:
            back = min(u1, w.u1)                                         # a corner wrap sticks out past the end of its wall
            if back-u0 < 2: continue
            low, poly = site.free(w, bid, u0, u1, d)
            _, _, top_nf = lines(sty, own, w.v1, high, tall)   # this wall's own top, as the shader has it
            first = 1 if sty in (5, 6) else 0 if low_block else int(rng.random() < .25) if not flags & MEASURED else 0
            ok = []
            for i in range(first, top_nf if low_block else top_nf-1):
                v = g+i*fh
                if w.base+v-SLAB < low or not w.area.covers(shapely.box(u0+.01, v-SLAB, back-.01, v+RAIL)): continue
                z = (w.base+v-SLAB, w.base+v+RAIL)
                if any(z[0] < z1 and z0 < z[1] and poly.intersection(p).area > .05 for p, z0, z1 in mine): continue
                ok.append((i, z))
            if len(ok) < (1 if low_block else 2): continue
            mine += [(poly, *z) for _, z in ok]; any_ = True
            ks = np.array([i for i, _ in ok])
            for run in np.split(ks, np.flatnonzero(np.diff(ks) != 1)+1):
                xy = w.xy((u0+u1)/2, 0); y = w.base+g+run[0]*fh
                pos = world(xy[0], xy[1], y)
                yaw = np.arctan2(w.n[0], -w.n[1]) % (2*np.pi)
                q = np.round(np.subtract(pos, (cx, cy, cz))*100).astype(int)
                recs.append((*q, int(round(yaw/(2*np.pi)*65536)) % 65536, int(round(fh*1000)),
                             int(round((u1-u0)*100)), int(round(d*50)), len(run), rail, flags, seed, shade))
                stats['measured' if flags & MEASURED else 'invented'] += len(run)
                rows.append(dict(bid=bid, style=sty, nx=w.n[0], ny=w.n[1], offset=w.off, u0=u0, u1=u1, depth=d, z0=y, floor_height=fh, floors=len(run),
                                 base=w.base, measured=bool(flags & MEASURED), geometry=shapely.LineString(w.xy([u0, back], [0, 0])), **scan))
        stats['buildings'] += any_; stats['low_rise'] += any_ and low_block
    size = publish(src, recs)
    (WORK/'C4').mkdir(exist_ok=True)
    if rows: gpd.GeoDataFrame(rows, geometry='geometry', crs=26910).to_parquet(WORK/'C4'/f'{src}_balcony_walls.parquet')
    print(src, stats, 'balconies', stats['measured']+stats['invented'], 'runs', len(recs), f'{size/1e3:.0f} kB')

if __name__ == '__main__':
    import time; t = time.time()
    for src in sys.argv[1:]: main(src)
    print(f'{time.time()-t:.0f}s')
