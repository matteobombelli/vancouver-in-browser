"""What is on the road bridges, measured on the finished tiles themselves: sidewalks, railings, street lights, and the lights under the decks. Run bridges.pack and furniture.pack first.
usage: python -m pipeline.bridges.dressed SRC [SRC ...] [--places]   one line per tile and the sum; metres are metres of road deck that stands more than 1 m over the ground
  walk     sides where people walk by the map (a path along the bridge, or sidewalks at both of its ends): wanted, there and joined to the road, there with a slit between
  bare     edges with a drop of more than 1 m and no wall or railing      dark  deck with no light on it within 35 m (or 3.5 times its height)
  air, sunk, lane   lights near a bridge with no surface under their foot, below the surface, between the kerbs      tall  lights that reach through the deck above them      under  street below a deck with no light within 30 m"""
import sys, json, pickle, numpy as np, geopandas as gpd, shapely
from collections import Counter
from scipy.spatial import cKDTree
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.ground import Ground
from pipeline.bridges import edges
from pipeline.bridges.decks import FOOT
from pipeline.furniture.read import records
from pipeline.life.heights import Cast, triangles
STREET = ['primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'trunk', 'living_street']
X = np.arange(-27, 27, .15)

def near(src): e, n = parse(src); return [f'{e+i*SRC}_{n+j*SRC}' for i in (-1, 0, 1) for j in (-1, 0, 1)]
def own(src):
    e, n = parse(src); out = []
    for p in sorted((WORK.parents[1]/'landmarks').glob('*/landmark.json')):
        l = json.loads(p.read_text())
        if max(e-l['e'], l['e']-e-SRC, n-l['n'], l['n']-n-SRC) < l['size']+20: out.append(p.parent.name)
    return out
def wanted(o, c, D):
    """-> {side: where people should have a sidewalk}, by the map alone"""
    g, up, _, T = edges.paths(); hw = o['width']/2; lim = edges.limits(o, D); k = T.query(shapely.transform(o['line'], lambda q: q+c), predicate='dwithin', distance=hw+9); F = edges.mapped(o, c, g[k[up[k]]], hw+8); out = {}
    for s in (1, -1):
        far = F[s][0]; w = np.isfinite(far) & (far < np.minimum(edges.reach(o, s)+5, lim[s]+1))
        for i, j in edges.runs(~w):
            if w.any() and o['d'][j]-o['d'][i] < 80: w[i:j+1] = True
        for i, j in edges.runs(w):
            if o['d'][j]-o['d'][i] < 10: w[i:j+1] = False
        if not w.any() and o['cls'] not in edges.NOBODY and not (lim[s] < hw+1).mean() > .5: w[:] = edges.arrives(o, c, s)
        out[s] = w & ~(lim[s] < hw+1) & ~edges.covered(o, s, edges.reach(o, s)-.6, D)
    return out

def tile(src, places=False):
    f = WORK/'G9'/f'{src}.pkl'
    if not f.exists(): return Counter()
    e0, n0 = parse(src); c = np.array([e0, n0], float); D = pickle.loads(f.read_bytes()); road = [o for o in D if o['cls'] not in (*FOOT, 'rail') and not o['enclosed']]; N = Counter(); say = []
    if not road: return N
    T = np.concatenate([triangles('bridges', [f'{e0+i*500}_{n0+j*500}' for i in range(-1, 4) for j in range(-1, 4)]), triangles('landmarks', own(src))]); up, down = Cast(T), Cast(T[:, [0, 2, 1]]); G = Ground(src)
    R = [records(t) for t in near(src)]; kind, e, n, y, hd, h, _ = (np.concatenate(v) for v in zip(*R)); k = np.isin(kind, ['lamp', 'post', 'soffit']) & (np.abs(e-e0-750) < 850) & (np.abs(n-n0-750) < 850); kind, e, n, y, hd, h = (v[k] for v in (kind, e, n, y, hd, h)); L = np.c_[e, n]; tree = cKDTree(L if len(L) else [[0., 0.]]); y_ = y if len(L) else np.zeros(1)
    for o in road:
        p, z, d, nn = o['p']+c, o['z'], o['d'], o['n']; inside = ((o['p'] >= 0) & (o['p'] < SRC)).all(1); high = inside & (z-o['gz'] > 1); step = float(np.median(np.diff(d)))
        if not o['marked'] or d[-1] < 25 or not high.any(): continue
        N['bridges'] += 1; N['m'] += high.sum()*step; want = wanted(o, c, D); k = np.flatnonzero(high)[::2]; w = 2*step; full = {}
        q = p[k][:, None]+.13*o['t'][k][:, None]+nn[k][:, None]*X[None, :, None]          # not right on a station, where the edges of the triangles run
        H = up(q.reshape(-1, 2)).reshape(len(k), len(X), 4); H[(H < z[k][:, None, None]-.8) | (H > z[k][:, None, None]+1.6)] = np.nan; low = np.nanmin(np.where(np.isfinite(H), H, 99), 2); top = np.nanmax(np.where(np.isfinite(H), H, -99), 2); mid = len(X)//2
        for s in (1, -1):
            col = np.arange(mid, len(X)) if s > 0 else np.arange(mid, -1, -1); a, b = low[:, col], top[:, col]; there = joined = 0; miss = np.zeros(len(k), bool)
            for i, r in enumerate(k):
                has = a[i] < 90; gap = np.flatnonzero(~has); j = gap[gap > 6][0] if (gap > 6).any() else len(col); x = np.abs(X[col])
                rise = np.flatnonzero((np.diff(a[i, :j]) > .07) & (np.diff(a[i, :j]) < .35)) if j > 8 else []          # a kerb, and what follows it is level for .8 m
                walk = any(q+6 < j and np.ptp(a[i, q+1:q+6]) < .06 and x[q] > 1.2 for q in rise)
                if want[s][r]:
                    N['want'] += w; joined += walk
                    miss[i] = not walk
                    if not walk: there += any(abs(((v := p[r]-u['p']-c) @ u['n'].T).min(initial=99)) < 0 for u in ()) or apart(D, o, r, s)
                if 8 < j < len(col)-3 and G.land((p[r]+nn[r]*s*(x[j-1]+.6))[None])[0] < z[r]-1 and not (a[i, j:j+6] < 90).any() and b[i, max(j-5, 0):j].max() < np.median(a[i, max(j-9, 0):j])+.3: N['bare'] += w; say.append(('bare', p[r], s)) if places else None
            N['walk'] += joined*w; N['apart'] += there*w; m = want[s][k].sum(); full[s] = not m or joined > .95*m
            if m: N['sides'] += 1; N['sides_whole'] += full[s]
            if places and m and not full[s]: say += [(f'no walk for {w*(j-i+1):.0f} of {m*w:.0f} m, {o["cls"]}', p[k[(i+j)//2]], s) for i, j in edges.runs(miss)]
        near_ = tree.query_ball_point(p[k], 55); dark = np.array([not ((np.abs(y_[i]-z[r]) < 1.7) & (kind[i] != 'soffit') & (np.hypot(*(L[i]-p[r]).T) < np.maximum(35, 3.5*h[i]))).any() if len(i) and len(L) else True for i, r in zip(near_, k)]); N['dark'] += dark.sum()*w
        if places and dark.any(): say += [('dark %.0f m, %s' % (w*(j-i+1), o['cls']), p[k[(i+j)//2]], 0) for i, j in edges.runs(dark)]
    mine = ((L >= c) & (L < c+SRC)).all(1) if len(L) else np.zeros(0, bool); lines = [o['line'] for o in road if o['marked']]
    if mine.any() and lines:
        mine &= shapely.distance(shapely.union_all(lines), shapely.points(L-c)) < 30; i = np.flatnonzero(mine & (kind != 'soffit')); q = L[i]; land = G.land(q); S = np.c_[land, land+.15, up(q)]; S = np.where(np.isfinite(S), S, -99); ok = (np.abs(S-y[i, None]) < .4).any(1); under = np.where(S < y[i, None]+.4, S, -99).max(1); N['lights'] += len(i); air = ~ok & (y[i] > under+.4) & (y[i] > land); N['air'] += air.sum(); N['sunk'] += (~ok & ~air).sum()
        v = np.radians(hd[i]); head = q+np.c_[np.sin(v), np.cos(v)]*2.; U = np.concatenate([down(q), np.where((kind[i] == 'lamp')[:, None], down(head), np.nan)], 1); tall = ((U > y[i, None]+1) & (U < (y+h)[i, None]+.1)).any(1); N['tall'] += tall.sum(); lane = np.zeros(len(i), bool)
        for o in road:
            x, k, by = edges.beside(o, q-c); kl, kr = edges.road(o); m = by & (np.abs(o['z'][k]-y[i]) < 1.2) & (x < kl[k]-.45) & (x > -kr[k]+.45); lane |= m & ~((o['width'] > 13) & (np.abs(x-(kl-kr)[k]/2) < 2.6))
        N['lane'] += lane.sum()
        if places: say += [(w, q[j], round(float(y[i[j]]-land[j]), 1)) for w, m in (('air', air), ('sunk', ~ok & ~air), ('tall', tall), ('lane', lane)) for j in np.flatnonzero(m)]
    r = roads(); r = r[1][r[0].query(shapely.box(e0, n0, e0+SRC, n0+SRC))]; high = shapely.union_all([shapely.Polygon(np.r_[p[k0:k1+1]+m[k0:k1+1]*a[k0:k1+1, None], (p-m*b[:, None])[k0:k1+1][::-1]]).buffer(0) for o in road if o['marked'] for p, m, a, b in [(o['p']+c, o['n'], edges.reach(o, 1), edges.reach(o, -1))] for k0, k1 in edges.runs(o['z']-o['gz'] > 4.2) if k1 > k0])
    if len(r) and not high.is_empty:
        part = [g for g in shapely.get_parts(shapely.intersection(r, high.intersection(shapely.box(e0, n0, e0+SRC, n0+SRC)))) if g.length > 4]; q = shapely.get_coordinates([shapely.line_interpolate_point(g, x) for g in part for x in np.arange(2.5, g.length, 5.)]) if part else np.zeros((0, 2))
        if len(q): N['below'] += 5*len(q); land = G.land(q); b = np.array([not (np.abs(y_[i]-g) < (np.where(kind[i] == 'soffit', 25, 1.5))).any() if len(i) and len(L) else True for i, g in zip(tree.query_ball_point(q, 30), land)]); N['under'] += 5*b.sum(); say += [('under', q[j], 0) for j in np.flatnonzero(b)[::4]] if places else []
    if places: [print('  ', w, *np.round(q).astype(int), s) for w, q, s in say]
    return N
def apart(D, o, r, s):
    """Does a footbridge of its own run beside this station?"""
    for q in D:
        if q['cls'] in FOOT and not q['enclosed']:
            x, k, by = edges.beside(q, o['p'][[r]]); v = q['p'][k[0]]-o['p'][r]; side = v@o['n'][r]*s
            if by[0] and 0 < side < edges.reach(o, s)[r]+6 and abs(q['z'][k[0]]-o['z'][r]) < 1.5: return True
    return False
_R = []
def roads():
    if not _R:
        r = gpd.read_parquet(WORK/'vec/osm_roads.parquet', columns=['class', 'is_bridge', 'is_tunnel', 'geometry']); g = np.asarray(r[r['class'].isin(STREET) & ~r.is_bridge.astype(str).eq('True') & ~r.is_tunnel.astype(str).eq('True')].geometry.values, object); _R.extend((shapely.STRtree(g), g))
    return _R
def line(N): return ' '.join(f'{k} {N[k]:.0f}' for k in ('bridges', 'm', 'sides', 'sides_whole', 'want', 'walk', 'apart', 'bare', 'dark', 'lights', 'air', 'sunk', 'lane', 'tall', 'below', 'under'))
if __name__ == '__main__':
    A = Counter()
    for t in [a for a in sys.argv[1:] if a[0] != '-']:
        N = tile(t, '--places' in sys.argv); A.update(N)
        if N: print(t, line(N), flush=True)
    print('ALL', line(A))
