"""Label the roof points, run roofer, and build stacked flat blocks where roofer can't or is wrong."""
import os, json, subprocess, shutil, numpy as np, laspy, shapely
from mapbox_earcut import triangulate_float64
from scipy import ndimage as ndi
from rasterio.transform import from_origin
from shapely.geometry.polygon import orient
from pipeline.common.grid import ROOT, WORK
from concurrent.futures import ThreadPoolExecutor
from pipeline.buildings.footprints import R, N, FOOT, raster, trace, polys, read

def label(s, fp, all_fp):
    """LAS classes for roofer: 6 roof, 5 other high (trees, walls), 1 low, 2 ground. Sets s['roof'] = top roof point per cell."""
    B = raster(all_fp.geometry, np.arange(1, len(all_fp)+1), tr=s['tr'])
    n = len(all_fp)+1; inn = B > 0
    share = np.bincount(B[inn], s['veg'][inn], n)/np.maximum(np.bincount(B[inn], (s['hgt'] > 2)[inn], n), 1)
    veg = s['veg'] & (share < .75)[B]                       # if nearly all of it looks like a tree, it's a glass or ragged roof: keep
    cell, z = s['cell'], s['z']; isb = inn.ravel()[cell] & (s['hag'] > 2) & (s['c'] < 2) & (s['hag'] < 250)
    tree = veg.ravel()[cell]
    wall = z < s['top'].ravel()[cell]-1                      # below the roof in the same cell
    edge = (inn & ~ndi.binary_erosion(inn, iterations=2)) & ~s['planar']
    wall |= edge.ravel()[cell] & (s['rn'] < s['nr'])
    roof = isb & ~tree & ~wall
    c = s['c'].copy(); c[(s['c'] < 2) & (s['hag'] > 2)] = 5; c[(s['c'] < 2) & (s['hag'] <= 2)] = 1; c[roof] = 6
    top = np.full(N*N, -np.inf, 'f4'); np.maximum.at(top, cell[roof], z[roof]); s['roof'] = top.reshape(N, N)
    gr = np.zeros(N*N, 'f4'); gr[cell[s['c'] == 2]] = 1
    s['open'] = ndi.binary_opening(ndi.uniform_filter(gr.reshape(N, N), 5) > .25)          # the ground is seen here
    s['cls'] = c

def write_las(s, path):
    k = (s['cls'] == 6) | (s['cls'] == 2)
    h = laspy.LasHeader(point_format=6, version='1.4'); h.offsets = [s['x0'], s['y1']-N*R, 0]; h.scales = [.001]*3
    f = laspy.LasData(h); f.x, f.y, f.z = s['x'][k], s['y'][k], s['z'][k]; f.classification = s['cls'][k]
    f.return_number, f.number_of_returns = s['rn'][k], s['nr'][k]; f.write(path)

def tri(rings):
    p = np.concatenate(rings); r = rings[0]-rings[0][0]; n = np.cross(r, np.roll(r, -1, 0)).sum(0); l = np.linalg.norm(n)
    if l < 1e-6: return None
    n /= l; a = int(np.argmax(abs(n))); q = np.delete(p-p[0], a, 1); t = triangulate_float64(q, np.cumsum([len(x) for x in rings]).astype('uint32')).reshape(-1, 3)
    if len(t) == 0: return None
    if np.dot(np.cross(p[t[:, 1]]-p[t[:, 0]], p[t[:, 2]]-p[t[:, 0]]).sum(0), n) < 0: t = t[:, ::-1]
    return p, t, n

def parse_roofer(path):
    """CityJSONSeq -> {bid: (ground, {lod: [(is_wall, points, triangles, normal)]})}."""
    head, out = None, {}
    for line in open(path):
        d = json.loads(line)
        if head is None: head = d['transform']; continue
        s = d.get('transform', head); V = np.array(d['vertices'], float).reshape(-1, 3)*s['scale']+s['translate']; at, lods = {}, {'1.2': [], '2.2': []}
        for o in d['CityObjects'].values():
            at |= o.get('attributes', {})
            for g in o.get('geometry', []):
                if g['lod'] not in lods: continue
                for f, sv in zip(g['boundaries'][0], g['semantics']['values'][0]):
                    ty = g['semantics']['surfaces'][sv]['type']
                    if ty != 'GroundSurface' and (r := tri([V[x] for x in f])): lods[g['lod']].append((ty == 'WallSurface', *r))
        if lods['2.2'] and lods['1.2']: out[at['bid']] = (at['rf_h_ground'], lods)
    return out

def roofer(s, fp, src):
    """Four quarters of the tile, two at a time on one thread each."""
    d = WORK/'G5'; d.mkdir(parents=True, exist_ok=True); rf = d/f'rf_{src}'; shutil.rmtree(rf, ignore_errors=True)
    write_las(s, d/f'{src}_roofer.las.tmp.las'); os.replace(d/f'{src}_roofer.las.tmp.las', d/f'{src}_roofer.las')
    c = fp.geometry.centroid; q = 2*(c.x > c.x.median())+(c.y > c.y.median())
    def run(k):
        f = d/f'{src}_fp{k}.gpkg'; f.unlink(missing_ok=True); fp[q == k][['bid', 'geometry']].to_file(f, driver='GPKG')
        subprocess.run([str(ROOT/'tools/bin/roofer/bin/roofer'), '--jobs', '1', '--lod12', '--lod22', '--srs', 'EPSG:26910', '--id-attribute', 'bid', '--complexity-factor', '0.6', '--lod11-fallback-time', '15000',
                        f'{src}_roofer.las', f.name, f'rf_{src}/{k}'], cwd=d, check=True, stdout=subprocess.DEVNULL)
        f.unlink()
    with ThreadPoolExecutor(2) as pool: list(pool.map(run, sorted(q.unique())))
    out = {k: v for p in rf.rglob('*.city.jsonl') for k, v in parse_roofer(p).items()}; shutil.rmtree(rf, ignore_errors=True); (d/f'{src}_roofer.las').unlink(missing_ok=True); return out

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

def fit(faces, s, g):
    """Share of the truth cells the model is within 1.5 m of."""
    i, j, n, tr, top, ok = samples(s, g)
    return float((abs(surface(faces, s, i, j, n, tr)[ok]-top[ok]) < 1.5).mean())

def prism(g, z0, z1, under=False):
    """Vertical walls and a flat top; under=True closes the bottom too, for things that stand clear of the ground."""
    g = orient(g, 1.0); rings = [np.asarray(r.coords)[:-1] for r in (g.exterior, *g.interiors)]; faces = []
    for r in rings:
        for a, b in zip(r, np.roll(r, -1, 0)):
            if (q := tri([np.array([[*a, z0], [*b, z0], [*b, z1], [*a, z1]])])): faces.append((True, *q))
    if (q := tri([np.c_[r, np.full(len(r), z1)] for r in rings])): faces.append((False, *q))
    if under and (q := tri([np.c_[r[::-1], np.full(len(r), z0)] for r in rings])): faces.append((False, *q))
    return faces

def levels_of(h, flat):
    """Roof heights of one building: the flat regions grown on the roof raster (25 m2 or more), then whatever is left over, levels 2 m or more apart."""
    lab, n = ndi.label(flat); found = [(float(np.median(h[lab == k])), int((lab == k).sum())) for k in range(1, n+1) if (lab == k).sum()*R*R >= 25]
    rest = h[~np.isnan(h)]
    for v, _ in found: rest = rest[abs(rest-v) > 1.5]
    while len(rest)*R*R >= 25:                                                      # sloped or broken roofs
        c, e = np.histogram(rest, bins=np.arange(rest.min(), rest.max()+4, 2.)); k = int(c.argmax()); v = float(np.median(rest[(rest >= e[k]) & (rest <= e[k+1])]))
        if c[k]*R*R < 12: break
        found.append((v, int(c[k]))); rest = rest[abs(rest-v) > 1.5]
    out = []
    for v, m in sorted(found, key=lambda f: -f[1]):                                 # biggest first; near ones join it
        if all(abs(v-w) >= 2 for w in out): out.append(v)
    return sorted(out) or [float(np.nanmedian(h))]

def blocks(s, g, ground, beside):
    """Stacked flat parts, one step per roof level, each inside the one below. None without enough points."""
    i, j, n, tr, top, ok = samples(s, g)
    if ok.sum() < 8: return None
    inside = raster([g], n=n, tr=tr, dtype='uint8') > 0
    ix = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True); filled = ndi.median_filter(top[tuple(ix)], 3)
    flat = (ndi.maximum_filter(filled, 3)-ndi.minimum_filter(filled, 3) < .8) & inside
    lv = levels_of(np.where(inside, filled, np.nan), flat)
    lv[0] = max(lv[0], ground+2.5); faces = prism(g, ground, lv[0]); below, prev = g, lv[0]
    for v in lv[1:]:
        if v <= prev+1: continue
        m = ndi.binary_opening(inside & (filled > (prev+v)/2))
        here = [q.simplify(.1) for p in trace(m, s, i, j) for q in polys(shapely.make_valid(p).intersection(below)) if q.area >= 25
                and (2*q.area/q.length >= 3 or q.distance(beside) > 3)]                  # a thin step against a neighbour is its overhang
        if not here: continue
        for q in here: faces += prism(q, prev, v)
        below, prev = shapely.union_all(here), v
    return faces

def bridges(s, fp):
    """-> {bid: (underside, top)} for footprints that stand clear of the ground: mapped so, over a street, or with the ground seen beneath."""
    box = shapely.box(*fp.total_bounds); roads = read('osm_roads', box); roads = roads[~roads.is_tunnel.fillna(False).astype(bool)]
    foot = roads['class'].isin(FOOT); street = roads[~foot & ~roads['class'].isin(['unknown', 'service'])]; walk = roads[foot & roads.is_bridge.fillna(False).astype(bool)]
    under = lambda t, g: any(x.intersection(g).length >= 5 for x in t.geometry)
    out = {}
    for row in fp.itertuples():
        g = row.geometry; i, j, n, tr = window(s, g); inside = raster([g.buffer(-.7)], n=n, tr=tr, dtype='uint8') > 0
        if not inside.any(): continue
        ground, high = s['g'][i:i+n, j:j+n][inside], s['hgt'][i:i+n, j:j+n][inside]
        seen = s['open'][i:i+n, j:j+n][inside]; solid = (s['planar'][i:i+n, j:j+n][inside] & (high > 3) & ~seen).mean()
        mapped = row.base > 2 and g.area < 1000 and g.buffer(2).difference(g).intersection(shapely.union_all(fp.geometry[fp.bid != row.bid].values[fp[fp.bid != row.bid].sindex.query(g.buffer(2))])).area < .5*(g.buffer(2).area-g.area)
        core = g.buffer(-1.5)
        scanned = g.area < 1000 and ((seen.mean() > .2 and solid < .15 and (seen & (high > 5)).sum()*R*R >= 25) or (row.deck and seen.mean() > .15) or under(street, core) or (seen.mean() > .1 and under(walk, core)))
        if not (mapped or scanned): continue
        st = float(np.median(ground)); roof = samples(s, g); z = roof[4][roof[5]]; z = z[z > st+3]
        if len(z) < 8: continue
        top = float(np.median(z)); z0 = float(ground.min())+row.base if mapped else max(st+4, top-4)
        if mapped: top = max(top, float(np.percentile(z, 80)))
        out[row.bid] = (min(z0, top-1.5), top)
    return out

def caps(s, g, faces, ground):
    """Small flat blocks where the scan stands over 3 m above the model: tower crowns, penthouses, setbacks."""
    added = []
    for _ in range(2):
        i, j, n, tr, top, ok = samples(s, g)
        Z = np.maximum(surface(faces+added, s, i, j, n, tr), ground); inside = raster([g.buffer(-1.5)], n=n, tr=tr, dtype='uint8') > 0
        m = ndi.binary_opening(ndi.binary_closing(ok & (top-Z > 3), np.ones((3, 3))) & inside, np.ones((3, 3)))
        for p in trace(m, s, i, j):
            for q in polys(shapely.make_valid(p).intersection(g)):
                sel = (raster([q], n=n, tr=tr, dtype='uint8') > 0) & ok
                if q.area >= 12 and sel.sum() >= 8: added += prism(q.simplify(.1), float(np.percentile(Z[sel], 20)), float(np.percentile(top[sel], 70)))
    return added

def ground_of(s, g):
    i, j, n, tr = window(s, g.buffer(3)); m = raster([g.buffer(3)], n=n, tr=tr, dtype='uint8') > 0
    return float(np.percentile(s['g'][i:i+n, j:j+n][m], 5)) if m.any() else float(s['g'][i, j])

def ramps(faces, s):
    """Roof faces that run from the street up to a roof: a plane fitted across a plaza or a canopy, seldom a real roof."""
    for wall, p, t, n in faces:
        if wall or n[2] < .1 or np.hypot(*n[:2])/n[2] < .12 or np.ptp(p[:, 2]) < 1: continue
        k = p[:, 2].argmin(); i, j = np.clip([int((s['y1']-p[k, 1])/R), int((p[k, 0]-s['x0'])/R)], 0, N-1)
        if p[k, 2]-s['g'][i, j] < (3 if np.ptp(p[:, 2]) > 2.5 else 2.2): return True
    return False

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

def honest(s, fp, all_fp, out):
    """Rebuild from flat blocks, without the open plazas, wherever that is nearer the scan than what we have. Sets x['outline'] where the footprint shrank."""
    for x, row in zip(out, fp.itertuples()):
        g = row.geometry
        if x['method'] in ('bridge', 'post2022'): continue
        tall = row.height if row.height > 0 else 3.2*row.floors if row.floors > 0 else 0; i, j, n, tr = window(s, g)
        if tall > 12 and n > 0:                                                     # a building site in the scan, a tower on the map: built since
            m = raster([g], n=n, tr=tr, dtype='uint8') > 0; w = np.s_[i:i+n, j:j+n]
            if (s['open'][w] & (s['hgt'][w] < 1.5))[m].mean() > .3 and tall > np.percentile(s['hgt'][w][m], 90)+8:
                b = prism(g, x['ground'], x['ground']+tall); x.update(method='post2022', lod={'1.2': b, '2.2': b}); continue
        old = x['lod']['2.2']; a = agree(old, s, g); ramp = ramps(old, s)
        if not (ramp or a < .85): continue
        left = trimmed(s, g); beside = shapely.union_all(all_fp.geometry.values[[k for k in all_fp.sindex.query(g.buffer(3)) if all_fp.bid.iat[k] != x['bid']]])
        new = [f for q in polys(left) for f in blocks(s, q, x['ground'], beside) or []]
        if not new: continue
        new += caps(s, g, new, x['ground']); b = agree(new, s, g)
        # clearly nearer, or about as near if there is a ramp to lose (a real pitched roof fits almost perfectly and stays); never at the price of the tower
        if b > a+(.05 if not ramp else -.05 if a < .95 else -.01) and score(new, s, g)[1] < max(score(old, s, g)[1]+1.5, 2):
            x.update(method=x['method']+'>open', lod={'1.2': new, '2.2': new}, agree=(a, b))
            if left.area < g.area-15: x['outline'] = left

def reconstruct(s, fp, all_fp):
    """-> list of dicts per footprint: bid, method, ground, lod {'1.2': faces, '2.2': faces}."""
    label(s, fp, all_fp); rfd = roofer(s, fp, s['src']); out = []; clear = bridges(s, fp)
    for row in fp.itertuples():
        g, r = row.geometry, rfd.get(row.bid); ground = r[0] if r else ground_of(s, g); method = None
        if row.bid in clear:
            b = prism(g, *clear[row.bid], under=True)
            out.append(dict(bid=int(row.bid), method='bridge', ground=ground, lod={'1.2': b, '2.2': b})); continue
        usable = False
        if r:
            med, he, _, cov = score(r[1]['2.2'], s, g); usable = med <= 1 and cov > .9
            if np.isnan(med) or (usable and he <= 2): method, lods = 'roofer', r[1]
        if method is None:
            beside = shapely.union_all(all_fp.geometry.values[[k for k in all_fp.sindex.query(g.buffer(3)) if all_fp.bid.iat[k] != row.bid]])
            b = blocks(s, g, ground, beside)
            if b is not None:
                # nearer the scan wins: first the height (95th percentile), then the share of cells that agree
                if r and not usable and not (med > 1 and score(b, s, g)[0] > med): r_ok = False
                else: r_ok = r is not None
                if r_ok and (score(r[1]['2.2'], s, g)[1] < 2, fit(r[1]['2.2'], s, g)+.05*usable) >= (score(b, s, g)[1] < 2, fit(b, s, g)): method, lods = 'roofer', r[1]
                else: method, lods = 'blocks', {'1.2': b, '2.2': b}
            elif r: method, lods = 'roofer', r[1]
            else:
                h = row.height if row.height > 0 else 3.2*(row.floors if row.floors > 0 else 1)
                b = prism(g, ground, ground+max(h, 2.5)); method, lods = 'post2022', {'1.2': b, '2.2': b}
        med, he, _, _ = score(lods['2.2'], s, g)
        if (med > .5 or he > 1) and (extra := caps(s, g, lods['2.2'], ground)):
            m2, h2, _, _ = score(lods['2.2']+extra, s, g)
            if m2 <= med+.1 and (h2 < he-.5 or m2 < med-.2): method, lods = method+'+caps', {k: v+extra for k, v in lods.items()}
        out.append(dict(bid=int(row.bid), method=method, ground=ground, lod=lods))
    honest(s, fp, all_fp, out)
    return out
