"""Score built tiles against the scan and against common sense. usage: python -m pipeline.buildings.check SRC ... [--in FOLDER]   (after build; FOLDER: another copy of data/work/G5, e.g. an older build)
One row per tile: heights and roof surface against the scan, buildings the scan sees and we lack, and what makes a shape unbelievable: crooked corners, slivers, slightly tilted flat roofs, spikes, walls in the air, overlaps, paper-thin gaps, buildings on a street."""
import sys, pickle, pathlib, numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy import ndimage as ndi
from rasterio.transform import from_origin
from pipeline.common.grid import WORK, SRC, parse
from pipeline.buildings.footprints import R, N, HALF, raster, read
from pipeline.buildings.reconstruct import score
from pipeline.buildings.shape import polys, biggest
from pipeline.buildings.solid import open_edges

def corners(G):
    """-> corners, those within 2 degrees of a right angle, those that are square or belong to something round or slanted on purpose (over 12 degrees off)."""
    n = square = fine = 0
    for g in G:
        for q in polys(g):
            c = np.asarray(q.exterior.coords)[:-1]; a, b = c-np.roll(c, 1, 0), np.roll(c, -1, 0)-c; t = np.degrees(np.abs((np.arctan2(b[:, 1], b[:, 0])-np.arctan2(a[:, 1], a[:, 0])+np.pi) % (2*np.pi)-np.pi)); off = np.abs(t-90)
            n += len(t); square += (off < 2).sum(); fine += ((off < 2) | (off > 12) & (t > 3)).sum()
    return n, square, fine

def outside(geoms, s):
    """Flat things over 2.5 m that nobody claims, in this tile, off bridges and water: square metres in patches over 30 m2 -> [(area, height, e, n)]"""
    from pipeline.buildings.footprints import blockers
    e0, n1 = s['x0'], s['y1']; box = shapely.box(e0, n1-N*R, e0+N*R, n1); m = (s['hgt'] > 2.5) & s['planar'] & ~s['veg'] & (s['mf'] < .3) & ~ndi.binary_dilation(s['water'], iterations=6)
    m &= ~(raster([g.buffer(1.2) for g in geoms], tr=s['tr'], dtype='uint8') > 0) & ~(raster(blockers(box), tr=s['tr'], dtype='uint8') > 0); k = int(60/R); inner = np.zeros_like(m); inner[k:k+3000, k:k+3000] = True; m = ndi.binary_opening(m & inner, np.ones((3, 3)))
    lab, _ = ndi.label(m); out = []
    for t, sl in enumerate(ndi.find_objects(lab), 1):
        c = lab[sl] == t; a = c.sum()*R*R
        if a >= 30: i, j = np.nonzero(c); out.append((a, float(np.median(s['hgt'][sl][c])), e0+(sl[1].start+j.mean())*R, n1-(sl[0].start+i.mean())*R))
    return sorted(out, reverse=True)

def thin(faces):
    """Walls under half a metre wide, roof faces under 1 m2 or 0.3 m thin."""
    w = r = 0
    for wall, p, t, n in faces:
        a = np.linalg.norm(np.cross(p[t[:, 1]]-p[t[:, 0]], p[t[:, 2]]-p[t[:, 0]]), axis=1).sum()/2
        if wall: u = p[:, :2]@np.array([-n[1], n[0]]); w += np.ptp(u) < .5
        else: l = np.linalg.norm(np.roll(p, -1, 0)-p, axis=1).sum(); r += a < 1 or 2*a/max(l, 1e-6) < .3
    return w, r

def gaps(x):
    """Square metres of wall missing under the edges of the roofs: from every edge that drops more than a metre a wall must go down to the roof below it, or to the ground."""
    A, L, z0, drop, part = open_edges(x['lod']['2.2'], x['ground'], 1., .002); return float((L*drop*part).sum())

def cut(x, g, others):
    """A half gable: a steep slope over a good part of a house whose upper edge runs along a free outer wall, with nothing beyond it."""
    for w, p, t, n in x['lod']['2.2']:
        if w or n[2] < .05 or np.hypot(*n[:2])/n[2] < .27: continue
        a = np.linalg.norm(np.cross(p[t[:, 1]]-p[t[:, 0]], p[t[:, 2]]-p[t[:, 0]]), axis=1).sum()/2*n[2]; q = p[p[:, 2] > p[:, 2].max()-.08][:, :2]
        if a < max(.3*g.area, 14) or len(q) < 2 or np.ptp(q, 0).max() < 2.5: continue
        m = q.mean(0); up = -np.array(n[:2])/np.hypot(*n[:2])
        if g.exterior.distance(shapely.Point(m)) < .15 and not len(others.query(shapely.Point(m+up*.5), 'dwithin', distance=.3)): return True
    return False

def measure(src, d, show=0):
    s = dict(np.load(WORK/'G5'/f'{src}_scan.npz')); s['x0'], s['y1'] = float(s['x0']), float(s['y1']); s['tr'] = from_origin(s['x0'], s['y1'], R, R); e0, n0 = parse(src)
    fp = gpd.read_parquet(d/f'{src}_buildings.parquet'); around = gpd.read_parquet(d/f'{src}_around.parquet'); built = pickle.load(open(d/f'{src}_built.pkl', 'rb')); G = fp.geometry.values; out = dict(tile=src, buildings=len(fp)); bad = ~fp.is_valid | (fp.geom_type != 'Polygon') | fp.is_empty; fp['geometry'] = fp.geometry.make_valid().map(biggest); around['geometry'] = around.geometry.make_valid().map(biggest); G = fp.geometry.values; out['broken outlines'] = int(bad.sum())
    faces = [x['lod']['2.2'] for x in built]
    roofs = [[f for f in x if not f[0] and f[3][2] > .05] for x in faces]; res = np.array([score(r, s, g) if len(r) else (np.nan, np.nan, 0, 0) for r, g in zip(roofs, G)]).reshape(-1, 4); k = (res[:, 2] > 80) & ~fp.post2022.values.astype(bool); med, err = res[k, 0], res[k, 1]
    out |= {'roof surface error p50': np.median(med), 'p90': np.percentile(med, 90), 'over 1 m': int((med > 1).sum()), 'height error p50': np.median(err), 'height p95': np.percentile(err, 95), 'height over 2 m %': 100*(err > 2).mean()} if k.any() else {}
    n, sq, fine = corners(G); out |= {'corners': n, 'right angles %': 100*sq/max(n, 1), 'crooked corners %': 100-100*fine/max(n, 1)}
    near = shapely.STRtree(around.geometry.values); top = fp.roof_max.values-fp.ground.values; house = (fp.area.values > 45) & (fp.area.values < 400) & (top < 14); H = [f for f, h in zip(faces, house) if h]; tr = np.array([sum(len(f[2]) for f in x) for x in faces]); hung = np.array([sum(len(f[2]) for f in x['eaves']['trim']) if x.get('eaves') else 0 for x in built])
    W = np.array([sum(f[0] for f in x) for x in H]); Rf = np.array([sum(not f[0] for f in x) for x in H]); sl = np.array([thin(x) for x in faces]).reshape(-1, 2).sum(0)
    out |= {'houses': int(house.sum()), 'walls per house': W.mean() if len(W) else 0, 'roof faces per house': Rf.mean() if len(Rf) else 0, 'half gables': len(halves := [x['bid'] for x, g, h in zip(built, G, house) if h and cut(x, g, near)]), 'thin walls': int(sl[0]), 'thin roof faces': int(sl[1]), 'triangles': int(tr.sum()), 'trim triangles': int(hung.sum())}
    tilt = [np.hypot(*f[3][:2])/f[3][2] for x in roofs for f in x if len(f[1])]; out['roof faces tilted 0.5-3 deg'] = int(sum(.0087 < t < .052 for t in tilt)); q = np.array([np.nan if not len(r) else max(f[1][:, 2].max() for f in r) for r in roofs]); spike = 0; air = deep = 0
    for x, g, z, r in zip(built, G, q, res):
        if x['method'] in ('bridge', 'post2022'): continue
        i0, j0 = int((s['y1']-g.bounds[3])/R), int((g.bounds[0]-s['x0'])/R); i1, j1 = int((s['y1']-g.bounds[1])/R)+1, int((g.bounds[2]-s['x0'])/R)+1; t = s['roof'][max(i0, 0):i1, max(j0, 0):j1]; t = t[np.isfinite(t)]; spike += len(t) > 20 and z > np.percentile(t, 99)+1.2
        c = shapely.get_coordinates(shapely.segmentize(g.buffer(.7, join_style='mitre'), 1.5)); i = np.clip(((s['y1']-c[:, 1])/R).astype(int), 0, N-1); j = np.clip(((c[:, 0]-s['x0'])/R).astype(int), 0, N-1); lo = np.percentile(s['g'][i, j], 5); air += x['ground'] > lo+.3; deep += x['ground'] < lo-1.5
    out |= {'spikes': int(spike), 'base over lowest ground': int(air), 'floating (over 4 m2 of wall missing)': len(open_ := [x['bid'] for x in built if x['method'] != 'bridge' and gaps(x) > 4]), 'base 1.5 m under it': int(deep)}
    A = around.geometry.values; t = shapely.STRtree(A); a, b = t.query(A, 'dwithin', distance=.5); k = a < b; a, b = a[k], b[k]; over = shapely.area(shapely.intersection(A[a], A[b])); gap = shapely.distance(A[a], A[b]); out |= {'overlaps over 0.5 m2': int((over > .5).sum()), 'gaps of 2-50 cm': int((gap > .02).sum())}
    r = read('osm_roads', shapely.box(e0, n0, e0+SRC, n0+SRC)); r = r[r['class'].isin(HALF) & ~r.is_bridge.fillna(False).astype(bool) & ~r.is_tunnel.fillna(False).astype(bool) & (r.level.fillna(0) == 0)]; low = fp[~(fp.base > 2) & ~fp.method.eq('bridge')] if 'base' in fp else fp
    i, j = shapely.STRtree(r.geometry.values).query(low.geometry.buffer(-1.5).values, 'intersects'); L = shapely.length(shapely.intersection(low.geometry.buffer(-1.5).values[i], r.geometry.values[j])); out['on a street'] = len(np.unique(i[L > 5]))
    miss = outside(A, s); out |= {'missing patches over 30 m2': len(miss), 'missing m2': sum(x[0] for x in miss)}
    if show:
        w = fp.assign(med=res[:, 0], err=res[:, 1], cells=res[:, 2]); w = w[(w.cells > 80) & ~w.post2022]; w = w.assign(k=np.maximum(w.med, w.err/2)).sort_values('k', ascending=False).head(show); print('worst:', *[f'  {x.bid} E{x.geometry.centroid.x:.0f} N{x.geometry.centroid.y:.0f} {x.source}/{x.method} surface {x.med:.1f} height {x.err:.1f} m, {x.geometry.area:.0f} m2, {x.roof_max-x.ground:.0f} m tall {x.name or ""}' for x in w.itertuples()], sep='\n')
        print('half gables:', halves[:show]); print('floating:', open_[:show])
        print('missing:', *[f'  E{x:.0f} N{y:.0f} {a:.0f} m2, {h:.0f} m up' for a, h, x, y in miss[:show]], sep='\n')
    return out

if __name__ == '__main__':
    a = sys.argv[1:]; d = pathlib.Path(a[a.index('--in')+1]) if '--in' in a else WORK/'G5'; src = [x for x in a if '_' in x and '/' not in x]
    T = pd.DataFrame([measure(x, d, 10 if len(src) == 1 else 0) for x in src]).set_index('tile').T; print(T.to_string(float_format=lambda v: f'{v:.2f}'))
    assert '--in' in a or not T.loc['broken outlines'].any(), 'an outline is not one simple polygon'
