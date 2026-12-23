"""What is drawn: the generic buildings' roofs as a 0.25 m raster, and the scan's points above them. Used by pack.py and check.py."""
import pickle, numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio.features as rf
from rasterio.transform import from_origin
from scipy import ndimage as ndi
from pipeline.common.scan import read as scan_read
from pipeline.common.grid import RAW, WORK, SRC, parse
from pipeline.buildings.build import landmark_bids
R, PAD = .25, 30
REC = np.dtype([('p', '<u2', 3), ('s', 'u1', 3), ('a', 'u1'), ('k', 'u1'), ('c', 'u1', 3)]); SCALE = [32, 200, 32]   # units.bin
NAMES = ['vent', 'duct', 'ahu', 'tower', 'hut', 'tank', 'mast', 'skylight', 'drain', 'hatch']

class Scene:
    def __init__(s, src):
        e0, n0 = parse(src); s.src = src; s.x0, s.y1 = e0-PAD, n0+SRC+PAD; s.n = int((SRC+2*PAD)/R); s.tr = from_origin(s.x0, s.y1, R, R)
        fp = gpd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet'); gone = landmark_bids(fp)
        s.built = [b for b in pickle.load(open(WORK/'G5'/f'{src}_built.pkl', 'rb')) if b['bid'] not in gone]
        s.fp = fp.set_index('bid'); s.style = pd.read_parquet(WORK/'G7'/f'{src}_style.parquet').set_index('bid')
        polys, planes = [], []                      # one per roof face; plane = z at (x, y): a + b(x-px) + c(y-py)
        for b in s.built:
            for wall, p, t, nr in b['lod']['2.2']:
                if wall or nr[2] < .1: continue
                polys.append(shapely.MultiPolygon([shapely.Polygon(p[k, :2]) for k in t])); planes.append((p[:, 2].max(), *p[0], -nr[0]/nr[2], -nr[1]/nr[2], p[:, 2].min(), b['bid']))
        P = np.array(planes, float).reshape(-1, 8); order = np.argsort(P[:, 0])   # higher faces are drawn last and win
        face = rf.rasterize(((polys[i], k+1) for k, i in enumerate(order)), out_shape=(s.n, s.n), transform=s.tr, dtype='int32') if polys else np.zeros((s.n, s.n), 'int32')
        P = np.r_[[[0]*8], P[order]]; ii, jj = np.nonzero(face); f = P[face[ii, jj]]
        x = s.x0+(jj+.5)*R; y = s.y1-(ii+.5)*R
        s.z = np.full((s.n, s.n), -np.inf, 'f4'); s.z[ii, jj] = np.clip(f[:, 3]+f[:, 4]*(x-f[:, 1])+f[:, 5]*(y-f[:, 2]), f[:, 6], f[:, 0])
        s.id = np.zeros((s.n, s.n), 'int64'); s.id[ii, jj] = f[:, 7].astype('int64')
        s.flat = np.zeros((s.n, s.n), bool); s.flat[ii, jj] = np.hypot(f[:, 4], f[:, 5]) < .15
        s.zmax = ndi.maximum_filter(s.z, 5)         # a wall edge a few decimetres off must not read as something standing on the lower roof
        s.inside = (s.id > 0) & (ndi.minimum_filter(s.id, 5) == s.id) & (ndi.maximum_filter(s.id, 5) == s.id)   # 0.6 m in from the edge

    def cells(s, x, y):
        return np.clip(((s.y1-y)/R).astype(int), 0, s.n-1), np.clip(((x-s.x0)/R).astype(int), 0, s.n-1)

    def points(s):
        """Scan points 0.4-5 m above the drawn roof and inside its edge, plus all roof-building points for the parapets."""
        f = scan_read(s.src); k = ~np.isin(f.classification, (2, 7, 8, 9))
        x, y, z = (np.asarray(v)[k] for v in (f.x, f.y, f.z)); multi = np.asarray(f.number_of_returns)[k] > 1
        i, j = s.cells(x, y); k = s.id[i, j] > 0; x, y, z, multi, i, j = (v[k] for v in (x, y, z, multi, i, j))
        post = s.fp.post2022.reindex(s.id[i, j]).to_numpy()
        h = z-s.zmax[i, j]; high = s.inside[i, j] & (h > .4) & (h < 5) & ~np.asarray(post, bool)
        s.all = (x, y, z, i, j)
        return pd.DataFrame(dict(x=x[high], y=y[high], z=z[high], h=h[high], multi=multi[high], bid=s.id[i[high], j[high]]))

def main_angle(g):
    g = max(getattr(g, 'geoms', [g]), key=lambda p: p.area); d = np.diff(np.asarray(g.simplify(.8).exterior.coords), axis=0)
    return np.angle((np.hypot(*d.T)*np.exp(4j*np.arctan2(d[:, 1], d[:, 0]))).sum())/4

def box_samples(x, y, w, d, a):
    """Grid of points over a rotated box (w along angle a)."""
    u, v = np.meshgrid(np.linspace(-w/2, w/2, max(int(w/.12)+2, 3)), np.linspace(-d/2, d/2, max(int(d/.12)+2, 3)))
    u, v = u.ravel(), v.ravel(); return x+u*np.cos(a)-v*np.sin(a), y+u*np.sin(a)+v*np.cos(a)
