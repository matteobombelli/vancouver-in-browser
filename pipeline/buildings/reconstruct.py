"""Roof points of every building -> its shape: roofs of ordinary buildings (house.py), level parts of flat and tall ones (stack.py), bridges, and what was built after the scan."""
import os, numpy as np, pandas as pd, geopandas as gpd, shapely
from concurrent.futures import ProcessPoolExecutor
import rasterio.features as rf
from scipy import ndimage as ndi
from rasterio.transform import from_origin
from shapely.geometry import shape
from shapely.geometry.polygon import orient
from pipeline.buildings import house, stack
from pipeline.common.beneath import THICK
from pipeline.common.grid import SRC, parse
from pipeline.buildings.footprints import R, N, FOOT, HALF, raster, trace, read, number, blockers, hidden
from pipeline.buildings.shape import polys, biggest, bearing, turn, lines_of, tidy, honest, share_walls
from pipeline.buildings.solid import solid, placed, tri

def label(s, fp, all_fp):
    """Sets s['roof'] = the top roof point per cell (no trees, no walls) and s['open'] = the ground is seen there."""
    B = raster(all_fp.geometry, np.arange(1, len(all_fp)+1), tr=s['tr'])
    n = len(all_fp)+1; inn = B > 0
    share = np.bincount(B[inn], s['veg'][inn], n)/np.maximum(np.bincount(B[inn], (s['hgt'] > 2)[inn], n), 1)
    veg = s['veg'] & (share < .75)[B]                       # if nearly all of it looks like a tree, it's a glass or ragged roof: keep
    cell, z = s['cell'], s['z']; isb = inn.ravel()[cell] & (s['hag'] > 2) & (s['hag'] < 250)
    tree = veg.ravel()[cell]
    wall = z < s['top'].ravel()[cell]-1                      # below the roof in the same cell
    edge = (inn & ~ndi.binary_erosion(inn, iterations=2)) & ~s['planar']
    wall |= edge.ravel()[cell] & (s['rn'] < s['nr'])
    roof = isb & ~tree & ~wall
    top = np.full(N*N, -np.inf, 'f4'); np.maximum.at(top, cell[roof], z[roof]); s['roof'] = top.reshape(N, N)
    s['open'] = ndi.binary_opening(ndi.uniform_filter(s['bare'].astype('f4'), 5) > .25)          # the ground is seen here

def window(s, g):
    """Cells of a polygon's bounding box: (row, col, size, transform)."""
    x0, y0, x1, y1 = g.bounds; j = max(int((x0-s['x0'])/R), 0); i = max(int((s['y1']-y1)/R), 0); n = int(max(x1-x0, y1-y0)/R)+3
    n = min(n, N-i, N-j); return i, j, n, from_origin(s['x0']+j*R, s['y1']-i*R, R, R)

def samples(s, g):
    """Truth for one building: top roof point per cell, inside the footprint less 1 m (the whole footprint if that leaves little)."""
    i, j, n, tr = window(s, g); top = s['roof'][i:i+n, j:j+n]; ok = np.isfinite(top)
    inner = raster([g.buffer(-1)], n=n, tr=tr, dtype='uint8') > 0
    if (inner & ok).sum() < 20: inner = raster([g], n=n, tr=tr, dtype='uint8') > 0
    return i, j, n, tr, top, inner & ok

def surface(faces, s, i, j, n, tr):
    """Highest roof face over each cell of a window."""
    Z = np.full((n, n), -np.inf)
    X = s['x0']+(j+np.arange(n)+.5)*R; Y = s['y1']-(i+np.arange(n)+.5)*R
    for wall, p, t, nrm in faces:
        if wall or abs(nrm[2]) < .1: continue
        m = rf_tris(p, t, n, tr); ii, jj = np.nonzero(m)
        z = p[0, 2]-((X[jj]-p[0, 0])*nrm[0]+(Y[ii]-p[0, 1])*nrm[1])/nrm[2]; Z[ii, jj] = np.maximum(Z[ii, jj], np.clip(z, p[:, 2].min(), p[:, 2].max()))
    return Z

def rf_tris(p, t, n, tr):
    return raster([shapely.MultiPolygon([shapely.Polygon(p[x, :2]) for x in t])], n=n, tr=tr, dtype='uint8') > 0

def score(faces, s, g):
    """(median surface error, height error at the 95th percentile, cells scored, share of truth cells under a roof)"""
    i, j, n, tr, top, ok = samples(s, g)
    if not ok.any(): return np.nan, np.nan, 0, np.nan
    Z = surface(faces, s, i, j, n, tr); both = ok & np.isfinite(Z)
    if not both.any(): return np.inf, np.inf, 0, 0.
    return np.median(abs(top[both]-Z[both])), abs(np.percentile(top[both], 95)-np.percentile(Z[both], 95)), int(both.sum()), both.sum()/ok.sum()

def prism(g, z0, z1, under=False):
    """Vertical walls and a flat top; under=True closes the bottom too, for things that stand clear of the ground."""
    g = orient(g, 1.0); rings = [np.asarray(r.coords)[:-1] for r in (g.exterior, *g.interiors)]; faces = []
    for r in rings:
        for a, b in zip(r, np.roll(r, -1, 0)):
            if (q := tri([np.array([[*a, z0], [*b, z0], [*b, z1], [*a, z1]])])): faces.append((True, *q))
    if (q := tri([np.c_[r, np.full(len(r), z1)] for r in rings])): faces.append((False, *q))
    if under and (q := tri([np.c_[r[::-1], np.full(len(r), z0)] for r in rings])): faces.append((False, *q))
    return faces

def bridges(s, fp):
    """-> {bid: (underside, top)} for footprints that stand clear of the ground: mapped so, over a street, or with the ground seen beneath."""
    box = shapely.box(*fp.total_bounds); roads = read('osm_roads', box); roads = roads[~roads.is_tunnel.fillna(False).astype(bool)]
    foot = roads['class'].isin(FOOT); street = roads[~foot & ~roads['class'].isin(['unknown', 'service']) & ~roads.is_bridge.fillna(False).astype(bool)]; walk = roads[foot & roads.is_bridge.fillna(False).astype(bool)]
    under = lambda t, g: any(x.intersection(g).length >= 5 for x in t.geometry)
    out = {}; hid = hidden(fp.geometry.values, s)          # where a deck hides what stands there, open ground beside it is no sign of anything
    for row, hid_ in zip(fp.itertuples(), hid):
        g = row.geometry; i, j, n, tr = window(s, g); inside = raster([g.buffer(-.7)], n=n, tr=tr, dtype='uint8') > 0
        if not inside.any(): continue
        ground, high = s['g'][i:i+n, j:j+n][inside], s['hgt'][i:i+n, j:j+n][inside]
        seen = s['open'][i:i+n, j:j+n][inside]; solid = (s['planar'][i:i+n, j:j+n][inside] & (high > 3) & ~seen).mean()
        mapped = row.base > 2 and g.area < 1000 and g.buffer(2).difference(g).intersection(shapely.union_all(fp.geometry[fp.bid != row.bid].values[fp[fp.bid != row.bid].sindex.query(g.buffer(2))])).area < .5*(g.buffer(2).area-g.area)
        core = g.buffer(-1.5)
        scanned = hid_ < .1 and g.area < 1000 and seen.mean() < .65 and ((seen.mean() > .2 and solid < .15 and (seen & (high > 5)).sum()*R*R >= 25) or (row.deck and seen.mean() > .15) or under(street, core) or (seen.mean() > .1 and under(walk, core)))
        if not (mapped or scanned): continue
        st = float(np.median(ground)); roof = samples(s, g); z = roof[4][roof[5]]; z = z[z > st+3]
        if len(z) < 8: continue
        top = float(np.median(z)); z0 = float(ground.min())+row.base if mapped else max(st+4, top-4)
        if mapped: top = max(top, float(np.percentile(z, 80)))
        out[row.bid] = (min(z0, top-1.5), top)
    return out

def agree(faces, s, g):
    """Share of the footprint where model and scan are within 1.5 m, with open ground counted as ground (fit() looks at roof points only)."""
    i, j, n, tr = window(s, g)
    if n < 1: return np.nan
    w = np.s_[i:i+n, j:j+n]; inside = raster([g.buffer(-.5)], n=n, tr=tr, dtype='uint8') > 0; Z = surface(faces, s, i, j, n, tr); G, top = s['g'][w], s['roof'][w]
    T = np.where(np.isfinite(top), top, np.where(s['open'][w] & (s['hgt'][w] < 1.5), G, np.nan)); k = inside & np.isfinite(T)
    return float((abs(np.where(np.isfinite(Z), Z, G)-T)[k] < 1.5).mean()) if k.any() else np.nan

def trimmed(s, g):
    """The footprint without its open plazas: 20 m2 or more where the scan sees the ground and nothing above it."""
    i, j, n, tr = window(s, g); inside = raster([g], n=n, tr=tr, dtype='uint8') > 0
    low = ndi.binary_opening(inside & s['open'][i:i+n, j:j+n] & (s['hgt'][i:i+n, j:j+n] < 1.5), iterations=2); low = ndi.binary_dilation(low, iterations=2) & inside
    cut = [q for p in trace(low, s, i, j) for q in polys(shapely.make_valid(p)) if q.area >= 20]
    if not cut: return g
    left = g.difference(shapely.union_all(cut).buffer(.2)).buffer(-.6).buffer(.6, join_style='mitre').simplify(.3).intersection(g)
    return shapely.union_all([q for q in polys(left) if q.area >= 20])

def roofed(s, q):
    """The clean outline of a piece cut off a larger one if it is a building of its own: 120 m2 or more without its narrow ends, higher than a site hut, a smooth roof in the scan; not a heap of earth, a crane's arm or trees."""
    q = max(polys(q.buffer(-2.5).buffer(2.6, join_style='mitre', mitre_limit=1.5).intersection(q)), key=lambda x: x.area, default=None)
    if q is None or q.area < 120: return None
    q = tidy(q); i, j, n, tr = window(s, q); w = np.s_[i:i+n, j:j+n]; m = raster([q.buffer(-1)], n=n, tr=tr, dtype='uint8') > 0
    return q if np.median(s['hgt'][w][m]) > 3.2 and (s['even'][w] & (s['hgt'][w] > 2.2))[m].mean() > .3 and s['veg'][w][m].mean() < .2 and s['open'][w][m].mean() < .3 else None

def left_out(s, all_fp):
    """The towns' outlines in this tile that no kept building stands for, with the scan's points on them and the roof cells they would have: [(row, points)], roof."""
    t = s.pop('town'); e, n = parse(s['src']); c = t.geometry.centroid; t = t[(t.area > 40) & (c.x >= e) & (c.x < e+SRC) & (c.y >= n) & (c.y < n+SRC)]; g, k = t.geometry.values, all_fp.geometry.values; i, j = shapely.STRtree(k).query(g, 'intersects'); both = shapely.area(shapely.intersection(g[i], k[j])); same = np.zeros(len(g)); np.maximum.at(same, i, both/(shapely.area(g)[i]+shapely.area(k)[j]-both)); t = t[same < .8].explode(index_parts=False); t = t.iloc[np.argsort(-t.area.values, kind='stable')]
    if not len(t): return [], None
    roof, P = s['roof'], points(s, list(t.geometry)); label(s, None, t); mine, s['roof'] = s['roof'], roof; return list(zip(t.to_dict('records'), P)), mine

def beside(s, town, kept):
    """Those of them that are buildings of their own: 40 m2 or more and four fifths of the outline stand free of the kept buildings (less is mostly a kept house drawn too small), with a roof in the scan over most of it, and not on a street, a bridge or a railway: [(row, outline, points, neighbours)]."""
    box = shapely.box(s['x0'], s['y1']-N*R, s['x0']+N*R, s['y1']); r = read('osm_roads', box); r = r[r['class'].isin(HALF) & ~r.is_tunnel.fillna(False).astype(bool)]; no = shapely.STRtree([*blockers(box), *(g.buffer(HALF[c]+.8, cap_style='flat') for g, c in zip(r.geometry, r['class']))]); tree = shapely.STRtree(kept); roof = (s['hgt'] > 2.5) & s['planar'] & ~s['veg']; out = []
    for row, P in town:
        g = row['geometry']; near = [kept[k] for k in tree.query(g, 'dwithin', distance=1)]+[q for _, q, *_ in out if q.distance(g) < 1]; rest = g.difference(shapely.union_all(near).buffer(.1)) if near else g
        for q in polys(rest.buffer(-1.25).buffer(1.25, join_style='mitre', mitre_limit=1.5).intersection(rest)):
            if q.area < max(40, .8*g.area): continue
            q = biggest(share_walls([*near, tidy(q)])[-1]); i, j, n, tr = window(s, q); m = raster([q], n=n, tr=tr, dtype='uint8') > 0
            if q.area >= 40 and roof[i:i+n, j:j+n][m].mean() > .6 and shapely.area(shapely.intersection(shapely.union_all(no.geometries[no.query(q)]), q)) < .05*q.area: out.append((row, q, P, near))
    return out

def base_of(s, g):
    """The lowest ground around a building (less a twentieth: a pit or a stair well)."""
    c = shapely.get_coordinates(shapely.segmentize(biggest(g.buffer(.8, join_style='mitre')).exterior, 1.5)); i = np.clip(((s['y1']-c[:, 1])/R).astype(int), 0, N-1); j = np.clip(((c[:, 0]-s['x0'])/R).astype(int), 0, N-1)
    return float(np.percentile(s['g'][i, j], 5))

def points(s, geoms):
    """The scan's points on every building: [(n, 4) x, y, z, weight]. Echoes from inside a crown weigh little, walls are left out."""
    lab = raster(list(geoms), np.arange(1, len(geoms)+1), tr=s['tr'], touched=True).ravel(); cell = s['cell']; k = np.flatnonzero(lab[cell] > 0); c = cell[k]; z = s['z'][k]
    w = np.where(s['nr'][k] == 1, 1., np.where(s['rn'][k] == s['nr'][k], .5, .15)); top = np.full(N*N, -np.inf, 'f4'); q = w > .4; np.maximum.at(top, c[q], z[q]); w = np.where(s['veg'].ravel()[c], w*.4, w); q = z > top[c]-1; k, w = k[q], w[q]
    o = np.argsort(lab[cell[k]], kind='stable'); l = lab[cell[k]][o]; P = np.c_[s['x0']+s['x'][k].astype('f8').round(2), s['y1']-s['y'][k].astype('f8').round(2), s['z'][k].astype('f8').round(2), w][o]; at = np.searchsorted(l, np.arange(1, len(geoms)+2)); return [P[a:b] for a, b in zip(at[:-1], at[1:])]

def shared(O, near):
    """Which walls of an outline stand against a neighbour (its outline in the same frame)."""
    a, b, d, l = lines_of(O); return shapely.dwithin(shapely.points((a+b)/2), near, .35) if near is not None else np.zeros(len(a), bool)

def porch_of(O, parts, z0, front, built, bid):
    """The low roof in front of a house, if it is one that stands on posts: as good as always before 1950, often later."""
    b = O.bounds; ax = int(abs(front[1]) > abs(front[0])); s = int(front[ax] > 0); edge = b[ax+2*s]
    if abs(front[ax]) < .8: return None
    for p in parts:
        w = p.box[3-2*ax]-p.box[2-2*ax]; deep = p.box[2*ax+1]-p.box[2*ax]; m = [0, 0]; m[ax] = edge; m[1-ax] = (p.box[2-2*ax]+p.box[3-2*ax])/2; z = p.z(*(np.array([v]) for v in m))[0]-z0; m[ax] = p.box[2*ax+1-s]-(.6 if s else -.6)
        if p.top or p.poly is not None or abs(p.box[2*ax+s]-edge) > .1 or not 1.1 < deep < 3.9 or w < 2. or not 2.6 < z < 5.3: continue
        up = house.height([q for q in parts if q is not p], *(np.array([v]) for v in m))[0]
        if up-z0 > z+.9 and (bid*2654435761 >> 9) % 100 < (92 if built < 1950 else 80 if not np.isfinite(built) else 60): return p

def floor_of(g, p, front, a, c):
    """The porch's floor as a rectangle, its first side the front, and the underside of its roof, in map coordinates."""
    b = g.bounds; r = np.array([[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]]); ax = int(abs(front[1]) > abs(front[0])); r = np.roll(r, -(({(1, 0): 0, (0, 1): 1, (1, 1): 2, (0, 0): 3})[(ax, int(front[ax] > 0))]), 0); q = turn(r, -a)+c
    m = np.array([(b[0]+b[2])/2, (b[1]+b[3])/2]); f = p.planes[np.argmin(p.planes[:, 0]+p.planes[:, 1:]@m)]; g_ = turn(f[1:], -a); return dict(ring=q, plane=np.array([f[0]-g_@c-.16, *g_]))

def honest_tops(O, parts, S, z0, near):
    """Upper parts at the outer edge that are not this building's: a treetop or a crane's arm (hardly one sure point), or a slice of the tower next door (far too thin for its height). They go down to the roof beside them."""
    area = {id(p): p.poly if p.poly is not None else O.intersection(shapely.box(p.box[0], p.box[2], p.box[1], p.box[3])) for p in parts}
    for p in sorted(parts, key=lambda p: -area[id(p)].area):
        q = area[id(p)]
        if p.top or p.pitch >= .3 or not any(p is r for r in parts) or not 0 < q.area < min(80, .5*O.area) or q.distance(O.exterior) > .5: continue
        big = q.buffer(.2); own = [r for r in parts if area[id(r)].within(big)]; rest = [r for r in parts if not any(r is o for o in own)]; m = shapely.contains_xy(q, S[:, 0], S[:, 1])
        if not rest or m.sum() < 3: continue
        z = np.median(house.height(own, S[m, 0], S[m, 1])); low = house.height(rest, S[m, 0], S[m, 1]); low = low[np.isfinite(low)]; under = len(low) > .5*m.sum()
        if not under: c = shapely.get_coordinates(shapely.segmentize(q.buffer(.4, join_style='mitre').exterior if q.geom_type == 'Polygon' else q.buffer(.4).envelope.exterior, .5)); low = house.height(rest, *c.T); low = low[np.isfinite(low)]
        if not len(low): continue
        rise = z-np.median(low)
        air = (S[m, 3] > .4).mean() < .35
        if air and q.area < 60 and rise > 7 and z-z0 < 40 or q.area < 80 and rise > 4*np.sqrt(q.area) and (air or near is not None and q.distance(near) < 3):
            new = [] if under else [house.Part((x[0], x[2], x[1], x[3]), np.array([[float(np.median(low)), 0, 0]]), poly=orient(g, 1.)) for g in polys(q) for x in [g.bounds]]
            parts = rest+new; area |= {id(r): r.poly for r in new}
    return parts

def lowered(O, parts, H, top):
    """Below a deck (outline H) no roof is higher than `top`: a part that would be goes down to there, cut off along the deck's edge."""
    H = O.intersection(H); out = []; make = lambda x, p, planes: house.Part((*x.bounds[::2], *x.bounds[1::2]), planes, p.kind, p.pitch, p.ridge, poly=orient(x, 1.))
    def peak(p, x): b = x.bounds; u, v = (a.ravel() for a in np.meshgrid(np.arange(b[0], b[2], .7), np.arange(b[1], b[3], .7))); k = shapely.contains_xy(x, u, v); c = shapely.get_coordinates(x); return p.z(np.r_[u[k], c[:, 0]], np.r_[v[k], c[:, 1]]).max()
    for p in parts:
        q = p.poly if p.poly is not None else O.intersection(shapely.box(p.box[0], p.box[2], p.box[1], p.box[3])); low = [x for x in polys(q.intersection(H)) if x.area > .5]
        if not low or max(peak(p, x) for x in low) <= top: out.append(p); continue
        out += [make(x, p, p.planes) for x in polys(q.difference(H)) if x.area > 1.]+[make(x, house.Part(p.box, p.planes), np.array([[top, 0, 0]])) for x in low]
    return out

def shape_of(job):
    """One building, in its own frame -> dict for the tile (see reconstruct)."""
    bid, g, P, z0, near, known, front, built, tall, lid, guess = job; a = bearing(g); c = np.array(g.centroid.coords[0]); to = lambda x: shapely.transform(x, lambda t: turn(t-c, a)); O = orient(to(g), 1.); S = np.c_[turn(P[:, :2]-c, a), P[:, 2:]]; shapely.prepare(O); known = [orient(to(k), 1.) for k in known]; S = S[shapely.contains_xy(O, S[:, 0], S[:, 1])]
    area = O.area; sure = S[S[:, 3] > .4]; method = 'roof'; n = len(sure); seen = len(np.unique(np.floor(sure[:, :2]), axis=0))/max(area, 1) if n else 0
    if isinstance(tall, list): parts, e, method = [house.Part((*b[::2], *b[1::2]), np.array([[z0+h, 0, 0]]), poly=orient(q, 1.)) for x, h in tall for q in polys(O.intersection(to(x)) if x is not tall[0][0] else O) if q.area > 5 for b in [q.bounds]], np.nan, 'post2022'          # the shape renew.py gives it
    elif tall:                                                                     # built after the scan: the height on record
        parts, e, method = (house.common(O, z0+max(tall-1.6, 2.6), guess) if tall < 11 and area < 400 else [house.Part((O.bounds[0], O.bounds[2], O.bounds[1], O.bounds[3]), np.array([[z0+tall, 0, 0]]), poly=O)]), np.nan, 'post2022'
    elif n < 8: parts, e, method = house.common(O, z0+(guess[2] if guess else 3.), guess), np.nan, 'guess'
    else:
        high = np.percentile(sure[:, 2], 95)-z0
        if area < 450 and high < 16:
            way = turn(front, a) if front is not None and 45 < area < 330 else None; low = house.strip(S, O.bounds, z0, way) if way is not None and np.abs(way).max() > .8 else None; parts, e = house.fit(O, S, low)
            if e > .2 and area > 120: q, f = stack.fit(O, S, known); parts, e, method = (q, f, 'levels') if f+.004*len(q) < e+.004*len(parts)-.03 else (parts, e, method)
            if guess and (e > .27 or seen < .25) and area < 330:                  # hardly seen: what stands around here, at the height the scan gives
                q = house.common(O, None, guess, S); f = stack.error(q, S)
                if f < e+.05+.15*(seen < .35 and e > .33): parts, e, method = q, f, 'guess'
        else:
            parts, e = stack.fit(O, S, known); method = 'levels'
            if e > .1 and high < 40: q, f = house.fit(O, S); parts, e, method = (q, f, 'roof') if f+.004*len(q) < e+.004*len(parts) else (parts, e, method)
        if method == 'levels' or method == 'roof' and area > 250:
            q = stack.huts(O, parts, S, high > 10); parts, e = (q, stack.error(q, S)) if len(q) > len(parts) else (parts, e)
        if len(parts) > 1: parts = honest_tops(O, parts, S, z0, to(near) if near is not None else None)
    for p in parts: p.planes[:, 0] += max(0., z0+2.2-p.planes[:, 0].max()) if p.kind == 'flat' else 0.
    if lid: q = lowered(O, parts, to(lid[0]), max(lid[1], z0+2.2)); parts, method = (parts, method) if len(q) == len(parts) and all(x is y for x, y in zip(q, parts)) else (q, method if method == 'post2022' else 'levels')
    size = lambda p: p.poly.area if p.poly is not None else (p.box[1]-p.box[0])*(p.box[3]-p.box[2]); steep = sum(size(p) for p in parts if p.pitch >= .1 and not p.top); rows = steep > .45*sum(size(p) for p in parts if not p.top) and method != 'levels'
    pitch = max([p.pitch for p in parts], default=0); over = (.25 if area < 60 else .4+.1*(pitch > .5)+.05*((bid*2654435761 >> 7) % 3-1)) if rows and area < 1500 else 0.
    if over: over = min(over, .09*min(O.bounds[2]-O.bounds[0], O.bounds[3]-O.bounds[1]))
    by = np.where(shared(O, to(near) if near is not None else None), 0., over); porch = porch_of(O, parts, z0, turn(front, a), built, bid) if front is not None and area < 330 and method == 'roof' else None; X = solid(O, parts, z0, by, porch); few = [p for p in parts if not p.top and (p.poly is None or p.poly is O or p.poly.area > .12*area or p.planes[0, 0]-z0 > 25)]
    far = X['faces'] if len(few) == len(parts) else solid(O, [house.Part(p.box, p.planes, p.kind, p.pitch, p.ridge, poly=p.poly) for p in few], z0, by)['faces']; back = lambda f: placed(f, a, c); wall = shapely.transform(X['outline'], lambda t: turn(t, -a)+c); wall = wall if wall.is_valid else honest(wall)
    hall = floor_of(X['open'], porch, turn(front, a), a, c) if X['open'] is not None else None
    main = max(parts, key=size); eave = float(np.median([f[1][:, 2].max() for f in X['faces'] if f[0]]+[z0])-z0)
    return dict(bid=bid, method=method, ground=z0, lod={'1.2': back(far), '2.2': back(X['faces'])}, outline=wall, over=over, eaves=dict(roof=back(X['roof']), trim=back(X['trim'])) if over else None, error=e, seen=float(seen), kind=main.kind, pitch=float(main.pitch), eave=eave, open=hall)

def safe(job):
    try: return shape_of(job)
    except Exception as err:                                                       # one odd outline must not stop a tile
        bid, g, P, z0, *_ = job; z = float(np.median(P[:, 2])) if len(P) else z0+3; f = prism(g, z0, max(z, z0+2.5)); return dict(bid=bid, method='plain', why=repr(err), ground=z0, lod={'1.2': f, '2.2': f}, outline=g, over=0., eaves=None, error=np.nan, seen=0., kind='flat', pitch=0., eave=z-z0)

def many(jobs, workers=2):
    if len(jobs) < 40: return [safe(j) for j in jobs]
    with ProcessPoolExecutor(workers) as pool: return list(pool.map(safe, jobs, chunksize=max(len(jobs)//40, 4)))

ROOM = 1.         # between a roof and the deck above it, m
def lid_of(s, i, j, n, tr, m):
    """The deck over a building -> (outline of it there, how high a roof may be); None where there is none, or only its edge."""
    k = ndi.binary_dilation(s['cover'][i:i+n, j:j+n], iterations=2) & m
    if k.sum()*R*R < 3: return None
    H = shapely.union_all([shape(g) for g, v in rf.shapes(k.astype('uint8'), k, transform=tr) if v]).buffer(.6).simplify(1.); return H, float(np.nanpercentile(s['deck'][i:i+n, j:j+n][k], 5))-THICK-ROOM

def reconstruct(s, fp, all_fp):
    """-> list of dicts per footprint: bid, method, ground, lod {'1.2': faces, '2.2': faces} (walls, then the roof within the walls), outline (the walls'), over (overhang), eaves (roof with overhang; fascias and soffits)."""
    label(s, fp, all_fp); plan = s.pop('plan', {}); clear = bridges(s, fp[~fp.bid.isin(plan)]); tree = shapely.STRtree(all_fp.geometry.values); jobs, out, lost = [], {}, []; geoms = []; e0, n0 = s['x0'], s['y1']-N*R; part = read('osm_building_parts', shapely.box(e0, n0, e0+N*R, n0+N*R)).geometry.explode(index_parts=False).values; ptree = shapely.STRtree(part); road = read('osm_roads', shapely.box(e0, n0, e0+N*R, n0+N*R)); road = road[road['class'].isin(HALF) & ~road.is_tunnel.fillna(False).astype(bool)].geometry.values; rtree = shapely.STRtree(road)
    for row in fp.itertuples():
        g = row.geometry
        if row.lid: i, j, n, tr, top, ok = samples(s, g); z0 = base_of(s, g); st = float(np.median(s['g'][i:i+n, j:j+n][raster([g], n=n, tr=tr, dtype='uint8') > 0])); z = top[ok & (top > st+5)]; b = prism(g, st+4.7, max(float(np.median(z)) if len(z) else 0., st+7.5), under=True); out[row.bid] = dict(bid=int(row.bid), method='bridge', ground=z0, lod={'1.2': b, '2.2': b}, over=0., eaves=None)
        elif row.bid in clear: b = prism(g, *clear[row.bid], under=True); out[row.bid] = dict(bid=int(row.bid), method='bridge', ground=base_of(s, g), lod={'1.2': b, '2.2': b}, over=0., eaves=None)
        geoms.append(g)
    pts = points(s, geoms); keep = {}; town, theirs = left_out(s, all_fp)
    for k in ('x', 'y', 'z', 'rn', 'nr', 'cell', 'hag'): s.pop(k)
    for row, g, P in zip(fp.itertuples(), geoms, pts):
        if row.bid in out: continue
        shape = plan.get(row.bid); tall = row.height if row.height > 0 else 3.2*row.floors if row.floors > 0 else 0; i, j, n, tr = window(s, g); w = np.s_[i:i+n, j:j+n]; m = raster([g], n=n, tr=tr, dtype='uint8') > 0; clear_ = m & ~s['over'][w]; bare = (s['open'][w] & (s['hgt'][w] < 1.5))[clear_].mean() if clear_.any() else 0; high = np.percentile(s['hgt'][w][clear_], 90) if clear_.any() else 0; lid = lid_of(s, i, j, n, tr, m)
        if not tall and bare > .6 and g.area > 300 and row.source != 'scan': tall = 6.                                         # no height on record: one tall storey
        site = tall > 5 and (bare > .3 and tall > max(12, high+8) or bare > .6 and (high < 2 or g.area > 300) or row.built > 2022 and tall > high+3)                 # a building site in the scan, a building on the map: built since
        if shape: site = True; tall = shape if len(shape) > 1 or shape[0][1] >= 11 or g.area >= 400 else shape[0][1]
        elif lid and clear_.sum() < .9*m.sum() and (np.isfinite(s['roof'][w]) & clear_).sum()*R*R < max(12, .12*g.area): site = True; tall = tall or (3.2 if g.area < 60 else 4.5 if g.area < 400 else 6.)                 # it stands under a deck, and the scan sees next to nothing of it: the height on record, or a usual one
        if lid and len(P): k = shapely.contains_xy(lid[0], P[:, 0], P[:, 1]); k[k] = P[k, 2] > np.percentile(P[k, 2], 80)+3 if k.any() else False; P = P[~k]          # the pier that goes up through it is no part of its roof
        if not site and bare > .1: g, *rest = sorted(polys(trimmed(s, g)), key=lambda q: -q.area) or [g]; rest = [q for q in map(lambda q: roofed(s, q), rest) if q is not None] if row.source != 'scan' else []
        else: rest = []
        q = [k for k in tree.query(g.buffer(1)) if all_fp.bid.iat[k] != row.bid]; near = shapely.union_all(all_fp.geometry.values[q]) if q else None; known = [biggest(tidy(x)) for k in ptree.query(g, 'intersects') for x in [part[k].intersection(g)] for x in polys(x) if x.area > 20 and x.area < .97*g.area]
        front = None
        if g.area < 330 and len(road):
            c = np.array(g.centroid.coords[0]); k = rtree.query_nearest(g.centroid, max_distance=60, all_matches=False)
            if len(k): v = shapely.get_coordinates(shapely.shortest_line(g.centroid, road[k[0]]))[1]-c; front = v/max(np.hypot(*v), 1e-6)
        jobs.append((int(row.bid), g, P, base_of(s, g), near, known, front, float(row.built), tall if site else 0, lid, None)); keep[row.bid] = jobs[-1]
        for q in rest:                                                              # cranes stand over a building site: nothing far above the roofs counts
            k = [k for k in tree.query(q.buffer(1)) if all_fp.bid.iat[k] != row.bid]; by = shapely.union_all([g, *all_fp.geometry.values[k]]); q = biggest(q.difference(by.buffer(.02))) if q.intersection(by).area > .05 else q; own = P[shapely.contains_xy(q, P[:, 0], P[:, 1])]; own = own[own[:, 2] < np.percentile(own[:, 2], 90)+15] if len(own) else own
            lost.append((row._asdict() | dict(id=f'{row.id}#c{len(lost)+2}', name=None), (0, q, own, base_of(s, q), shapely.union_all(all_fp.geometry.values[k]) if k else None, [], None, float(row.built), 0, None, None)))
    if town:                                                                       # what the towns have beside that
        done = {j[0]: j[1] for j in jobs}; kept = [done.get(b, g) for b, g in zip(all_fp.bid, all_fp.geometry)]+[j[1] for _, j in lost]; new = beside(s, town, kept); print('left out for a neighbour:', [(round(q.centroid.x), round(q.centroid.y), round(q.area)) for _, q, *_ in new])
        lost += [(row | dict(base=np.nan, deck=False, lid=False), (0, q, P, base_of(s, q), shapely.union_all(near) if near else None, [], None, float(row['built']), 0, None, None)) for row, q, P, near in new]
        if new: m = raster([q for _, q, *_ in new], tr=s['tr'], dtype='uint8') > 0; s['roof'] = np.where(m & ~np.isfinite(s['roof']), theirs, s['roof'])
    res = many(jobs); by = {x['bid']: x for x in res}
    # second look at the ones the scan hardly shows: the shape most neighbours have
    ok = [x for x in res if x['error'] < .22 and x['method'] == 'roof' and 45 < x['outline'].area < 330]; poor = [x for x in res if x['outline'].area < 330 and x['method'] != 'levels' and not (x['error'] < .27 and x['seen'] > .25)]
    if len(ok) > 5 and poor:
        T = shapely.STRtree([x['outline'].centroid for x in ok]); again = []
        for x in poor:
            c = x['outline'].centroid; near = [ok[k] for k in T.query(c, 'dwithin', 150)] or ok; same = [y for y in near if (y['outline'].area < 60) == (x['outline'].area < 60)] or near; pitched = [y for y in same if y['pitch'] > .1]; first = lambda v: v[len(v)//2]
            if not pitched or len(pitched) < .4*len(same): guess = ('flat', 0., first(sorted(y['eave'] for y in same)))
            else: kinds = [y['kind'] if y['kind'] in ('hip', 'hipflat') else 'gable' for y in pitched]; guess = (max(sorted(set(kinds)), key=kinds.count), first(sorted(y['pitch'] for y in pitched)), first(sorted(y['eave'] for y in same)))
            again.append(keep[x['bid']][:-1]+(guess,))
        for x in many(again): by[x['bid']] = x
    print('second look:', len(poor), '| shapes', {k: sum(x['method'] == k for x in by.values()) for k in ('roof', 'levels', 'guess', 'post2022', 'plain')}, '|', *sorted({x['why'][:90] for x in by.values() if 'why' in x})[:4])
    out |= by
    if lost:                                                                       # they come last and get numbers of their own: nothing else changes for them
        more = gpd.GeoDataFrame([{k: v for k, v in r.items() if k != 'Index'} | dict(geometry=j[1]) for r, j in lost], crs=fp.crs); more['bid'] = number(more, set(all_fp.bid)); new = [safe((int(k), *j[1:])) for k, (_, j) in zip(more.bid, lost)]
        ok = [x['method'] in ('roof', 'levels') and x['error'] < .6 for x in new]; more = more[ok]; out |= {x['bid']: x for x in new}; print('added buildings:', [(int(k), round(g.area)) for k, g in zip(more.bid, more.geometry)])
        fp, all_fp = (pd.concat([t, more[t.columns].astype(t.dtypes.to_dict())], ignore_index=True) for t in (fp, all_fp)) if len(more) else (fp, all_fp)
    return [out[k] for k in fp.bid], fp, all_fp
