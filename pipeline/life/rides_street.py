"""How a way out of a station goes on, for pipeline/life/rides_folk.py: Street = the walkways of pipeline/life/walks.py round a place, and from there to the doors of shops and houses; seen() = who can see somebody at a place.
Real: walkways and doors, as walks.py has them. Invented: who goes where. Nobody crosses a roadway: drivers would not wait for him, they only know the people of the walkways."""
import numpy as np, shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC
from pipeline.life import table
from pipeline.life.rides_cast import world
CROSSING, PLATFORM, HOME, NEAR, FAR, ENOUGH, ASIDE = 3, 9, 2, 8., 220., 130., 12.          # kinds in walks.py; metres of walkways without a door that count, metres along them to a door at most; how far one goes on where no door is; from the walkway to a door at most
class Street:
    def __init__(s, box):
        """box: map (e0, n0, e1, n1). Every walkway in it as points 2 m apart: p, height y; c, room: the middle of the free band there and how far one can walk to either side of it; on_: metres to the nearest door."""
        Q, A, B, W, D, E, n = [], [], [], [], [], [], 0
        for e, m in ((e, m) for e in range(int(box[0]//SRC)*SRC, int(box[2])+1, SRC) for m in range(int(box[1]//SRC)*SRC, int(box[3])+1, SRC)):
            w = table.read('walks', f'{e}_{m}')
            if not w: continue
            at = lambda q: np.array([e, m])+SRC/2+q*[.05, -.05]; f = w['first'].astype(int); own = np.repeat(np.arange(len(f)-1), np.diff(f)); p = at(w['xz']); d = np.hypot(*np.diff(p, axis=0).T); same = own[1:] == own[:-1]; t = np.diff(p, axis=0)/np.maximum(d, 1e-6)[:, None]
            k = np.repeat(np.arange(len(d)), np.where(same, np.maximum(np.ceil(d/2).astype(int), 1), 1)); first = np.flatnonzero(np.r_[True, k[1:] != k[:-1]]); u = (np.arange(len(k))-first[k])/np.diff(np.r_[first, len(k)])[k]; v = np.c_[p, w['y']*.025-50, w['band']*.1]; v = np.r_[v[k]+(v[k+1]-v[k])*np.where(same[k], u, 0)[:, None], v[-1:]]; r = np.r_[t[np.where(same[k], k, k-1)], t[-1:]]; i0 = np.r_[first, len(k)]; own = np.r_[own[k], own[-1]]; ok = ~np.isin(w['kind'][own], (CROSSING, PLATFORM))
            mid = (v[:, 3]+v[:, 4])/2; Q.append(np.c_[v[:, :3], v[:, :2]+np.c_[r[:, 1], -r[:, 0]]*mid[:, None], (v[:, 4]-v[:, 3])/2]); i = np.flatnonzero((own[1:] == own[:-1]) & ok[1:] & (np.abs(np.diff(v[:, 2])) < .3+np.hypot(*np.diff(v[:, :2], axis=0).T))); A.append(i+n); B.append(i+1+n); W.append(np.hypot(*(v[i+1, :2]-v[i, :2]).T)*np.where(w['road'][own[i]] > 0, 3, 1)); g = np.r_[i0[f[:-1]], i0[f[1:]-1]]; E.append(g[ok[g]]+n)          # along a lane without pavement only where there is no other way
            if len(w['door']):
                a, x = w['door'][:, 0].astype(int), at(w['door_xz']); k = np.flatnonzero(~np.isin(w['kind'][a], (CROSSING, PLATFORM))); near = [i0[f[a[j]]]+np.hypot(*(v[i0[f[a[j]]]:i0[f[a[j]+1]-1]+1, :2]-x[j]).T).argmin() for j in k]; D.append(np.c_[x[k], w['door_y'][k]*.025-50, np.array(near)+n, w['door_kind'][k]])
            n += len(v)
        s.n = n; s.door = np.concatenate(D or [np.zeros((0, 5))])
        if not n: return
        q = np.concatenate(Q); s.p, s.y, s.c, s.room = q[:, :2], q[:, 2], q[:, 3:5], q[:, 5]; e = np.concatenate(E); j = e[cKDTree(s.p[e]).query_pairs(.3, output_type='ndarray')]; j = j[np.abs(s.y[j[:, 0]]-s.y[j[:, 1]]) < .6]; a, b, w = np.r_[np.concatenate(A), j[:, 0]], np.r_[np.concatenate(B), j[:, 1]], np.r_[np.concatenate(W), np.zeros(len(j))]
        s.net = coo_matrix((np.maximum(np.r_[w, w], .001), (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr(); part = connected_components(s.net, False)[1]; long = np.bincount(part[a], w, part.max()+1); s.good = (long > ENOUGH)[part]; s.good |= np.isin(part, part[s.door[:, 3].astype(int)]) & (long > NEAR)[part]; q = s.door[:, 3].astype(int); s.on_ = np.minimum(dijkstra(s.net, indices=np.unique(q), min_only=True, limit=FAR), 2*FAR) if len(q) else np.full(n, 2*FAR); s.tree = cKDTree(s.p[s.good]); s.back = np.flatnonzero(s.good)
    def near(s, p, y, far=1.):
        """The point of a walkway that leads somewhere, within `far` m of map points and at their height -> its number, or -1."""
        if not s.n or not len(s.back): return np.full(len(p), -1)
        d, j = s.tree.query(p, 6, distance_upper_bound=far); ok = np.isfinite(d); j = s.back[np.where(ok, j, 0)]; ok &= np.abs(s.y[j]-np.asarray(y)[:, None]) < .45; return np.where(ok.any(1), j[np.arange(len(p)), ok.argmax(1)], -1)
    def on(s, i, most=3):
        """From point i to up to `most` doors, each in another direction or well beyond the last; without any, on along the longest way -> [(points (map e, n, height), metres they may keep left and right of it, does it end behind a door?)]."""
        d, back = dijkstra(s.net, indices=i, return_predecessors=True, limit=FAR); q = s.door[:, 3].astype(int); long = d[q]+np.hypot(*(s.door[:, :2]-s.p[q]).T) if len(q) else np.zeros(0); ok = np.flatnonzero((long < FAR) & (np.hypot(*(s.door[:, :2]-s.c[q]).T) < ASIDE)) if len(q) else []; out, ways = [], []
        def path(j):
            w = [j]
            while back[w[-1]] >= 0: w.append(back[w[-1]])
            return np.array(w[::-1])
        for k in sorted(ok, key=lambda k: long[k]+60*(s.door[k, 4] == HOME)+40*(long[k] < 20)):
            w = path(q[k]); alone = min((len(set(w) & set(v))/len(w) for v in ways), default=0)
            if len(out) < most and (not ways or alone < .7 and all(q[k] not in v for v in ways)):
                x = s.door[k, :2]; h = x-s.c[w[-1]]; h = h/max(np.hypot(*h), .1); ways.append(w); out.append((np.r_[np.c_[s.c[w], s.y[w]], [[*x, s.door[k, 2]], [*(x+h*.9), s.door[k, 2]]]], float(np.percentile(s.room[w], 10)), True))
        if not out: w = path(int(np.argmax(np.where(np.isfinite(d), d, -1)))); out.append((np.c_[s.c[w], s.y[w]], float(np.percentile(s.room[w], 10)), False))
        return out
def seen(D, p, y, eyes):
    """Which of the eyes (map e, n, height) see any of somebody who stands at p, his feet at height y? Nothing that is drawn can be seen through, glass neither."""
    x, z = world(np.asarray(p, float)[None])[0]; E = np.c_[world(eyes[:, :2]), eyes[:, 2]][:, [0, 2, 1]]; a = np.repeat(E, 3, 0); b = np.tile([[x, y+h, z] for h in (1.6, 1.1, .45)], (len(E), 1)); free = np.ones(len(a), bool)
    for k in np.array_split(np.arange(len(a)), max(len(a)//400, 1)):
        q, t = D.tree.query(shapely.linestrings(np.stack([a[k][:, [0, 2]], b[k][:, [0, 2]]], 1)), predicate='intersects'); low, high = np.minimum(a[k][:, 1], b[k][:, 1])[q], np.maximum(a[k][:, 1], b[k][:, 1])[q]; m = (D.hi[t, 1] > low) & (D.lo[t, 1] < high); q, t = q[m], t[m]
        V = D.T[t]; d = (b[k]-a[k])[q]; e, f = V[:, 1]-V[:, 0], V[:, 2]-V[:, 0]; h = np.cross(d, f); det = (e*h).sum(1); ok = np.abs(det) > 1e-9; det = np.where(ok, det, 1); r = a[k][q]-V[:, 0]; g = np.cross(r, e); u, v, w = (r*h).sum(1)/det, (d*g).sum(1)/det, (f*g).sum(1)/det
        free[k[q[ok & (u >= 0) & (v >= 0) & (u+v <= 1) & (w > .001) & (w < .999)]]] = False
    return free.reshape(-1, 3).any(1)
