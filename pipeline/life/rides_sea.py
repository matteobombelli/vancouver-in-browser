"""Where a boat can go: a map of the drawn water with everything that stands in it, and ways through it. For pipeline/life/rides*.py."""
import subprocess, numpy as np, shapely
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, label
from skimage.graph import MCP_Geometric
from rasterio.features import rasterize
from rasterio.transform import from_origin
from pipeline.common.grid import ROOT, WORK, SRC, ORIGIN, parse
from pipeline.common.scan import city
from pipeline.life.rides_cast import TMP, files
from pipeline.life.rides_track import region
E0, N0, E1, N1, K = 470000, 5444000, 511500, 5474500, 3        # the map: west, south, east, north; metres a cell
FILE = WORK/'life/rides/sea.npz'
def chart():
    """-> bool grid (row 0 = south): water where a hull can lie. Kept until a drawn file is newer."""
    F = files(region(), ['shoreworks', 'landmarks', 'bridges']); new = max(f.stat().st_mtime for _, f in F)
    if FILE.exists() and FILE.stat().st_mtime > new: return np.load(FILE)['free']
    free = plot((E0, N0, E1, N1), K, F); np.savez_compressed(FILE, free=free); return free
def plot(box, k, F):
    """Open water in a box (map), k metres a cell, less all of the files F that stands in it from 0.5 m under the surface to 3.2 m over it."""
    e0, n0, e1, n1 = box; H, W = (n1-n0)//k, (e1-e0)//k; free = np.ones((H, W), bool); name = lambda f: TMP/f'{f.parent.parent.name}_{f.parent.name}_{f.stem}'; TMP.mkdir(parents=True, exist_ok=True); G = []
    for t in city():
        e, n = parse(t); y0, y1, x0, x1 = max(n, n0), min(n+SRC, n1), max(e, e0), min(e+SRC, e1)
        if y0 < y1 and x0 < x1: w = np.load(WORK/'water'/f'{t}.npz')['water'][1:-1, 1:-1]; w = np.pad(w, [(0, SRC-x) for x in w.shape], 'edge')[y0-n:y1-n:k, x0-e:x1-e:k]; free[(y0-n0)//k:(y0-n0)//k+w.shape[0], (x0-e0)//k:(x0-e0)//k+w.shape[1]] = w
    subprocess.run(['node', str(ROOT/'pipeline/life/rides_mesh.mjs')], input='\n'.join(f'{f} {name(f)}' for _, f in F), text=True, check=True)
    for l, f in F:
        t = np.fromfile(f'{name(f)}.f32', 'f4').reshape(-1, 3, 3); y = t[..., 1]; t = t[(y.min(1) < 3.5) & (y.max(1) > -.2)]; q = np.concatenate([t, t[:, :1]], 1); G.append(shapely.polygons(np.stack([q[..., 0]+ORIGIN[0], ORIGIN[1]-q[..., 2]], -1).astype('f8')))
    G = np.concatenate(G) if G else np.array([], object)
    if len(G): G = G[shapely.intersects(G, shapely.box(e0, n0, e1, n1))]
    return free & ~rasterize(G, (H, W), transform=from_origin(e0, n1, k, k), dtype='uint8', all_touched=True)[::-1].astype(bool) if len(G) else free
class Sea:
    """The water of the whole region, or of a box (map) in finer cells."""
    def __init__(s, box=None, k=1):
        s.e, s.n, s.k = (E0, N0, K) if box is None else (int(box[0]), int(box[1]), k)
        s.free = chart() if box is None else plot(tuple(int(x) for x in box), k, files(shapely.box(*box), ['shoreworks', 'landmarks', 'bridges']))
    def cut(s, p, pad): p = np.atleast_2d(p); lo, hi = p.min(0)-pad, p.max(0)+pad; j0, i0 = max(int((lo[0]-s.e)//s.k), 0), max(int((lo[1]-s.n)//s.k), 0); return i0, j0, s.free[i0:int((hi[1]-s.n)//s.k)+1, j0:int((hi[0]-s.e)//s.k)+1]
    def stamp(s, polygon): """Takes a polygon (map) out of the water."""; s.free &= ~rasterize([polygon], s.free.shape, transform=from_origin(s.e, s.n+s.free.shape[0]*s.k, s.k, s.k), dtype='uint8', all_touched=True)[::-1].astype(bool)
    def room(s, p):
        """Metres from points (map) to the nearest thing that is not open water, up to 200."""
        p = np.atleast_2d(p); i0, j0, f = s.cut(p, 210); d = distance_transform_edt(np.pad(f, 0))*s.k; i = np.clip(((p[:, 1]-s.n)/s.k).astype(int)-i0, 0, d.shape[0]-1); j = np.clip(((p[:, 0]-s.e)/s.k).astype(int)-j0, 0, d.shape[1]-1); return np.minimum(d[i, j], 200)
    def way(s, points, half, shy=25., pad=400, off=30):
        """The way by water through the points (map), `half` metres clear of everything and rather `shy` metres -> polyline."""
        P = np.asarray(points, float); i0, j0, f = s.cut(P, pad); d = distance_transform_edt(f)*s.k; ok = d > half; c = np.where(ok, 1+4*np.maximum(1-d/shy, 0)**2*4, -1); out = []
        cell = lambda p: (int((p[1]-s.n)//s.k)-i0, int((p[0]-s.e)//s.k)-j0); I = np.argwhere(ok); near = lambda q: tuple(I[((I-q)**2).sum(1).argmin()]); q = [near(cell(p)) for p in P]
        lab = label(ok, np.ones((3, 3)))[0]; big = np.bincount(lab.ravel()); one = max({lab[k] for k in q}, key=lambda k: big[k]); I = np.argwhere(lab == one); q = [near(cell(p)) for p in P]
        for p, k in zip(P, q):
            if (m := np.hypot(*(np.subtract(k, cell(p))))*s.k) > off: print(f'    {p.round()} is not open water: {m:.0f} m off')
        for a, b in zip(q, q[1:]):
            m = MCP_Geometric(c); m.find_costs([a], [b]); r = np.array(m.traceback(b), float); r = pull(r, d, half); out.append(r if not out else r[1:])
        r = np.concatenate(out); return np.c_[(r[:, 1]+j0+.5)*s.k+s.e, (r[:, 0]+i0+.5)*s.k+s.n]
def pull(r, d, half):
    """Straight lines instead of a way along the grid: every next corner is the farthest one that keeps about as much room as the way itself has there."""
    n = len(r); own = d[tuple(r.astype(int).T)]; i, out = 0, [0]
    while i < n-1:
        j = n-1
        def clear(j):
            m = int(np.abs(r[j]-r[i]).max()*1.5)+2; q = np.round(np.linspace(r[i], r[j], m)).astype(int); return d[tuple(q.T)].min() >= max(min(own[i:j+1].min(), 60)*.8, half)
        while j > i+1 and not clear(j): j = max(i+1, j-max((j-i)//8, 1))
        i = j; out.append(i)
    return r[out]
def even(p, step):
    """The same line with points every `step` m -> points, distances."""
    g = shapely.LineString(p); n = max(int(round(g.length/step)), 2); q = shapely.get_coordinates(shapely.line_interpolate_point(g, np.linspace(0, g.length, n+1))); return q, np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
def soft(p, over, step=3., closed=False):
    """A line with its corners rounded over about `over` metres; the ends stay."""
    q, _ = even(p, step); w = over/step
    if closed: q = q[:-1]; q = np.c_[gaussian_filter1d(q[:, 0], w, mode='wrap'), gaussian_filter1d(q[:, 1], w, mode='wrap')]; return np.r_[q, q[:1]]
    m = int(4*w)+1; a, b = 2*q[0]-q[m:0:-1] if len(q) > m else np.repeat(q[:1], m, 0), 2*q[-1]-q[-2:-m-2:-1] if len(q) > m else np.repeat(q[-1:], m, 0); r = np.r_[a, q, b]; r = np.c_[gaussian_filter1d(r[:, 0], w), gaussian_filter1d(r[:, 1], w)][len(a):len(a)+len(q)]; r[0], r[-1] = q[0], q[-1]; return r
