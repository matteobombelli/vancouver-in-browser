"""Label the roof points, run roofer, and build stacked flat blocks where roofer can't or is wrong."""
import json, subprocess, shutil, numpy as np, laspy, shapely
from mapbox_earcut import triangulate_float64
from scipy import ndimage as ndi
from rasterio.transform import from_origin
from shapely.geometry.polygon import orient
from pipeline.common.grid import ROOT, WORK
from pipeline.buildings.footprints import R, N, raster, trace, polys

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
    d = WORK/'G5'; d.mkdir(parents=True, exist_ok=True); shutil.rmtree(d/'rf', ignore_errors=True)
    write_las(s, d/f'{src}_roofer.las'); (d/f'{src}_fp.gpkg').unlink(missing_ok=True); fp[['bid', 'geometry']].to_file(d/f'{src}_fp.gpkg', driver='GPKG')
    subprocess.run([str(ROOT/'tools/bin/roofer/bin/roofer'), '--lod12', '--lod22', '--srs', 'EPSG:26910', '--id-attribute', 'bid', '--complexity-factor', '0.6', '--lod11-fallback-time', '15000',
                    f'{src}_roofer.las', f'{src}_fp.gpkg', 'rf'], cwd=d, check=True, stdout=subprocess.DEVNULL)
    return {k: v for p in (d/'rf').glob('*.city.jsonl') for k, v in parse_roofer(p).items()}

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

def prism(g, z0, z1):
    g = orient(g, 1.0); rings = [np.asarray(r.coords)[:-1] for r in (g.exterior, *g.interiors)]; faces = []
    for r in rings:
        for a, b in zip(r, np.roll(r, -1, 0)):
            if (q := tri([np.array([[*a, z0], [*b, z0], [*b, z1], [*a, z1]])])): faces.append((True, *q))
    if (q := tri([np.c_[r, np.full(len(r), z1)] for r in rings])): faces.append((False, *q))
    return faces

def blocks(s, g, ground):
    """Up to 3 stacked flat blocks from the height histogram of the roof points. None without enough points."""
    i, j, n, tr, top, ok = samples(s, g)
    if ok.sum() < 8: return None
    h = top[ok]; c = np.percentile(h, [20, 60, 95])
    for _ in range(12):
        k = np.argmin(abs(h[:, None]-c), 1); c = np.array([np.median(h[k == a]) if (k == a).any() else c[a] for a in range(3)])
    levels = []
    for a in np.argsort(c):
        m = int((k == a).sum())
        if m < 8: continue
        if levels and c[a]-levels[-1][0] < 3: levels[-1] = ((levels[-1][0]*levels[-1][1]+c[a]*m)/(levels[-1][1]+m), levels[-1][1]+m)
        elif not levels or m >= min(80, .2*len(h)): levels.append((c[a], m))
    levels = levels or [(np.median(h), len(h))]
    faces = prism(g, ground, max(levels[0][0], ground+2.5)); prev = levels[0][0]
    inside = raster([g], n=n, tr=tr, dtype='uint8') > 0
    ix = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True); filled = top[tuple(ix)]
    for lv, _ in levels[1:]:
        m = ndi.binary_opening(inside & (filled > (prev+lv)/2))
        for p in trace(m, s, i, j):
            for q in polys(shapely.make_valid(p).intersection(g)):
                if q.area >= 12: faces += prism(q.simplify(.1), max(prev, ground), lv)
        prev = lv
    return faces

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

def reconstruct(s, fp, all_fp):
    """-> list of dicts per footprint: bid, method, ground, lod {'1.2': faces, '2.2': faces}."""
    label(s, fp, all_fp); rfd = roofer(s, fp, s['src']); out = []
    for row in fp.itertuples():
        g, r = row.geometry, rfd.get(row.bid); ground = r[0] if r else ground_of(s, g); method = None
        if r:
            med, he, _, cov = score(r[1]['2.2'], s, g)
            if np.isnan(med) or (med <= 1 and he <= 2 and cov > .9): method, lods = 'roofer', r[1]
        if method is None:
            b = blocks(s, g, ground)
            if b is not None:
                bm, bh, _, bc = score(b, s, g)
                # keep roofer unless it is off by more than the limits and the blocks are closer
                if r and med <= 1 and not (bh < he and bm <= max(med, .5)) and cov > .9: method, lods = 'roofer', r[1]
                elif r and med > 1 and bm > med: method, lods = 'roofer', r[1]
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
    return out
