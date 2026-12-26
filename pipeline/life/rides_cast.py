"""What is drawn, as triangles, to cast onto: Drawn(area, layers) holds every triangle of these layers' finest meshes whose box touches `area` (a map polygon). For pipeline/life/rides.py and rides_check.py."""
import json, subprocess, numpy as np, shapely
from pipeline.common.grid import ROOT, OUT, WORK, LEAF, ORIGIN, parse
TMP = WORK/'life/rides/tris'
FOLDER = {'bridges': ['bridges/0', 'bridges/r'], 'terrain': ['terrain/0'], 'streets': ['streets/0'], 'buildings': ['buildings/0'], 'shoreworks': ['shoreworks/0'], 'airfield': ['airfield/0']}
def world(p): p = np.asarray(p, float); return np.stack([p[..., 0]-ORIGIN[0], ORIGIN[1]-p[..., 1]], -1)      # map (e, n) -> world (x, z)
def files(area, layers):
    """-> [(layer, glb)] of the leaves, and the landmarks, that touch the area."""
    x0, y0, x1, y1 = area.bounds; shapely.prepare(area); out = []
    L = [f'{e}_{n}' for e in range(int(x0//LEAF)*LEAF, int(x1)+1, LEAF) for n in range(int(y0//LEAF)*LEAF, int(y1)+1, LEAF) if area.intersects(shapely.box(e-60, n-60, e+LEAF+60, n+LEAF+60))]
    for l in layers:
        if l == 'landmarks': out += [(l, OUT/'landmarks'/f"{p.parent.name}.glb") for p in sorted((ROOT/'landmarks').glob('*/landmark.json')) if area.distance(shapely.Point((d := json.loads(p.read_text()))['e'], d['n'])) < d['size']+60]
        else: out += [(l, f) for d in FOLDER[l] for n in L if (f := OUT/d/f'{n}.glb').exists()]
    return [(l, f) for l, f in out if f.exists()]
class Drawn:
    def __init__(s, area, layers, cell=4.):
        F = files(area, layers); TMP.mkdir(parents=True, exist_ok=True); name = lambda f: TMP/f'{f.parent.parent.name}_{f.parent.name}_{f.stem}'
        subprocess.run(['node', str(ROOT/'pipeline/life/rides_mesh.mjs')], input='\n'.join(f'{f} {name(f)}' for _, f in F), text=True, check=True)
        T, C, K, W = [], [], [], []; s.names = [f'{l}/{f.stem}' for l, f in F]; s.layer = [l for l, _ in F]; w = shapely.transform(area, world); shapely.prepare(w)
        for i, (_, f) in enumerate(F):
            t = np.fromfile(f'{name(f)}.f32', 'f4').reshape(-1, 3, 3); c = np.fromfile(f'{name(f)}.u8', 'u1').reshape(-1, 3); lo, hi = t.min(1), t.max(1)
            k = shapely.intersects(w, shapely.box(lo[:, 0], lo[:, 2], hi[:, 0], hi[:, 2])); T.append(t[k]); C.append(c[k]); K.append(np.full(k.sum(), i, 'i4'))
        s.T = np.concatenate(T).astype('f8') if T else np.zeros((0, 3, 3)); s.C, s.K = np.concatenate(C or [np.zeros((0, 3), 'u1')]), np.concatenate(K or [np.zeros(0, 'i4')]); s.lo, s.hi = s.T.min(1), s.T.max(1); s.cell = cell
        s.tree = shapely.STRtree(shapely.box(s.lo[:, 0], s.lo[:, 2], s.hi[:, 0], s.hi[:, 2]))
    def of(s, *layers): return np.isin(np.array(s.layer)[s.K], layers)
    def pairs(s, x, z):
        """-> (query, triangle, height there) for every triangle over or under the points (world x, z)."""
        q, t = s.tree.query(shapely.points(x, z)); T = s.T[t]; a, b, c = T[:, 0], T[:, 1], T[:, 2]; px, pz = np.asarray(x)[q], np.asarray(z)[q]
        d = (b[:, 2]-c[:, 2])*(a[:, 0]-c[:, 0])+(c[:, 0]-b[:, 0])*(a[:, 2]-c[:, 2]); ok = abs(d) > 1e-9; q, t, a, b, c, px, pz, d = (v[ok] for v in (q, t, a, b, c, px, pz, d))
        u = ((b[:, 2]-c[:, 2])*(px-c[:, 0])+(c[:, 0]-b[:, 0])*(pz-c[:, 2]))/d; v = ((c[:, 2]-a[:, 2])*(px-c[:, 0])+(a[:, 0]-c[:, 0])*(pz-c[:, 2]))/d; k = (u > -1e-4) & (v > -1e-4) & (u+v < 1.0001)
        return q[k], t[k], (u*a[:, 1]+v*b[:, 1]+(1-u-v)*c[:, 1])[k]
    def down(s, x, z, top, keep=None):
        """Highest surface at or below `top` -> (height, triangle); nan and -1 where there is none."""
        q, t, y = s.pairs(x, z); k = y <= np.broadcast_to(top, len(x))[q]
        if keep is not None: k &= keep[t]
        q, t, y = q[k], t[k], y[k]; o = np.lexsort((y, q)); q, t, y = q[o], t[o], y[o]; last = np.r_[np.flatnonzero(np.diff(q)), len(q)-1] if len(q) else []; H, I = np.full(len(x), np.nan), np.full(len(x), -1); H[q[last]] = y[last]; I[q[last]] = t[last]; return H, I
def lines_of(g):
    """The parts of a route in the order they are driven, joined -> (n, 2) map coordinates."""
    out = None
    for p in shapely.get_parts(g):
        c = shapely.get_coordinates(p)
        if out is None: out = c; continue
        out = np.r_[out, c[1:]] if np.hypot(*(out[-1]-c[0])) < 1 else np.r_[out, c]
    return out[np.r_[True, np.hypot(*np.diff(out, axis=0).T) > .01]]
def along(c, step, keep=False):
    """Points every `step` m on a polyline (keep: and its corners) -> distance, points, unit tangents (over 4 m)."""
    g = shapely.LineString(c); d = np.linspace(0, g.length, max(int(np.ceil(g.length/step)), 1)+1)
    if keep: d = np.unique(np.r_[d, np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]].round(3)); d[-1] = g.length
    at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(g, np.clip(d, 0, g.length))); t = at(d+2)-at(d-2); return d, at(d), t/np.maximum(np.hypot(*t.T), 1e-9)[:, None]
GAUGE = (1.36, 1.58)
class Rails:
    """The rail heads as drawn: narrow strips that face up, two of them a gauge apart."""
    def __init__(s, D):
        T = D.T; n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); a = np.linalg.norm(n, axis=1); L = np.max([np.linalg.norm(T[:, i]-T[:, j], axis=1) for i, j in ((0, 1), (1, 2), (2, 0))], 0)
        k = (n[:, 1] > .97*a) & (a/np.maximum(L, 1e-9) > .02) & (a/np.maximum(L, 1e-9) < .16); s.T = T[k]; s.tree = shapely.STRtree(shapely.box(*s.T[..., 0::2].min(1).T, *s.T[..., 0::2].max(1).T))
    def under(s, p, t, wide=2.6, reach=1.7):
        """Points and tangents of a course (map) -> for each, all pairs of drawn rails there: [(how far to the RIGHT the middle between them is, their height)]."""
        p = world(p); t = np.c_[t[:, 0], -t[:, 1]]; r = np.c_[-t[:, 1], t[:, 0]]      # right of the way, in world x, z
        q, k = s.tree.query(shapely.linestrings(np.stack([p-r*wide, p+r*wide], 1)), predicate='intersects'); d = s.T[k][..., 0::2]-p[q][:, None]; a = (d*t[q][:, None]).sum(2); v = (d*r[q][:, None]).sum(2); y = s.T[k][..., 1]; V, Y = [], []
        for i, j in ((0, 1), (1, 2), (2, 0)): f = a[:, i]/np.where(abs(a[:, i]-a[:, j]) < 1e-9, 1, a[:, i]-a[:, j]); ok = a[:, i]*a[:, j] <= 0; V.append(np.where(ok, v[:, i]+(v[:, j]-v[:, i])*f, np.nan)); Y.append(np.where(ok, y[:, i]+(y[:, j]-y[:, i])*f, np.nan))
        with np.errstate(all='ignore'): lo, hi, yy = np.nanmin(V, 0), np.nanmax(V, 0), np.nanmean(Y, 0)
        o = np.argsort(q, kind='stable'); q, lo, hi, yy = q[o], lo[o], hi[o], yy[o]; cut = np.searchsorted(q, np.arange(len(p)+1)); out = []
        for i in range(len(p)):
            a, b = cut[i], cut[i+1]; heads = []; w = np.argsort(lo[a:b])
            for x0, x1, zz in zip(lo[a:b][w], hi[a:b][w], yy[a:b][w]):
                if not np.isfinite(x0): continue
                for e in heads:
                    if x0 < e[1]+.03 and abs(zz-e[2]) < .3: e[1] = max(e[1], x1); break
                else: heads.append([x0, x1, zz])
            c = [((x0+x1)/2, zz) for x0, x1, zz in heads]; out.append([((m[0]+n[0])/2, (m[1]+n[1])/2) for m in c for n in c if GAUGE[0] < n[0]-m[0] < GAUGE[1] and abs(m[1]-n[1]) < .15 and abs(m[0]+n[0]) < 2*reach])
        return out
