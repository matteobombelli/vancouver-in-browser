"""How high the drawn surface lies under a road: the terrain, or the bridge, slab or landmark deck that carries it.
over(t)(xy) -> (n, k) heights of what is drawn at each point, the terrain first, nan where there is nothing more;   profile(S): along a strip;   lay(l): on every point of a lane or turn"""
import json, os, subprocess, numpy as np, shapely
from functools import lru_cache
from pipeline.common.grid import ROOT, OUT, WORK, ORIGIN, SRC, leaves, parse
from pipeline.common.ground import Ground
from pipeline.life.lanes import REGION, tile_of
from pipeline.life.painted import DIR
def triangles(layer, names):
    """Finished GLBs as triangles in map metres (n, 3, 3); unpacked into data/work/life/roads/glb."""
    a, b = DIR/'glb'/layer, DIR/'tri'/layer; a.mkdir(parents=True, exist_ok=True); b.mkdir(parents=True, exist_ok=True); src = OUT/layer/'0' if layer != 'landmarks' else OUT/layer; out = [np.zeros((0, 3, 3))]; job = a/str(os.getpid()); job.mkdir(exist_ok=True); old = [n for n in names if (src/f'{n}.glb').exists() and not ((b/f'{n}.f32').exists() and (b/f'{n}.f32').stat().st_mtime > (src/f'{n}.glb').stat().st_mtime)]
    for n in old: (job/f'{n}.glb').symlink_to(src/f'{n}.glb')
    if old: subprocess.run(['node', 'tools/triangles.mjs', str(job), str(b)], cwd=ROOT/'viewer', check=True)
    for n in old: (job/f'{n}.glb').unlink()
    job.rmdir()
    for n in names:
        if (src/f'{n}.glb').exists(): T = np.fromfile(b/f'{n}.f32', 'f4').reshape(-1, 3, 3).astype(float); out.append(np.stack([T[..., 0]+ORIGIN[0], ORIGIN[1]-T[..., 2], T[..., 1]], -1))
    return np.concatenate(out)
class Cast:
    """Straight down onto the triangles that face up."""
    def __init__(s, T):
        n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); L = np.maximum(np.linalg.norm(n, axis=1), 1e-9); s.T = T = T[n[:, 2]/L > .9]; s.tree = shapely.STRtree(shapely.box(*T[:, :, :2].min(1).T, *T[:, :, :2].max(1).T)) if len(T) else None
    def __call__(s, xy):
        """-> (n, 4), highest first."""
        out = np.full((len(xy), 4), np.nan)
        if s.tree is None or not len(xy): return out
        i, k = s.tree.query(shapely.points(xy))          # the triangles' boxes; whether a point lies in the triangle itself: below
        if not len(i): return out
        A = s.T[k, 0]; b, c, q = s.T[k, 1]-A, s.T[k, 2]-A, xy[i]-A[:, :2]; w = b[:, 0]*c[:, 1]-b[:, 1]*c[:, 0]; ok = np.abs(w) > 1e-5; w[~ok] = 1; u, v = (q[:, 0]*c[:, 1]-q[:, 1]*c[:, 0])/w, (b[:, 0]*q[:, 1]-b[:, 1]*q[:, 0])/w; ok &= (u > -1e-9) & (v > -1e-9) & (u+v < 1+1e-9); z = A[:, 2]+u*b[:, 2]+v*c[:, 2]; i, z = i[ok], z[ok]
        if not len(i): return out
        o = np.lexsort((-z, i)); i, z = i[o], z[o]; new = np.r_[True, (i[1:] != i[:-1]) | (z[:-1]-z[1:] > .25)]; i, z = i[new], z[new]; first = np.r_[True, i[1:] != i[:-1]]; r = np.arange(len(i))-np.maximum.accumulate(np.where(first, np.arange(len(i)), 0)); m = r < 4; out[i[m], r[m]] = z[m]; return out
@lru_cache(24)
def surface(t):
    e, n = parse(t); G = Ground(t); own = []
    for p in sorted((ROOT/'landmarks').glob('*/landmark.json')):
        l = json.loads(p.read_text())
        if l.get('decks') and max(e-l['e'], l['e']-e-SRC, n-l['n'], l['n']-n-SRC) < l['size']+20: own.append(p.parent.name)
    around = [f'{e+i*500}_{n+j*500}' for i in range(3) for j in range(3)]; T = np.concatenate([triangles('bridges', around), triangles('landmarks', own)]); T = T[((T[:, :, :2] > [e-5, n-5]).any(1) & (T[:, :, :2] < [e+SRC+5, n+SRC+5]).any(1)).all(1)]; return G, Cast(T)
def over(xy):
    """All heights of drawn surfaces at map points: (n, 5), terrain first."""
    xy = np.asarray(xy, float); out = np.full((len(xy), 5), np.nan); t = np.array([tile_of(*q) for q in xy])
    for name in np.unique(t):
        k = np.flatnonzero(t == name)
        if name not in REGION: continue
        G, C = surface(name); out[k, 0] = G.land(xy[k]); out[k, 1:] = C(xy[k])
    return out
def path(Z, d, guide, bridge, pin={}):
    """The way through the candidate heights that never jumps. pin: heights it must have at its start (0) or end (-1)."""
    for e, h in pin.items():                                         # what the bridge's plan says of its ends is not always what is drawn there: 14 m for the difference, else this is another road's bridge
        far = np.abs(d-d[e]); m = np.isfinite(guide) & (far >= 14); k = np.flatnonzero(m)
        if np.isfinite(guide[e]) and abs(guide[e]-h) > 2:
            if len(k) and abs(guide[k[far[k].argmin()]]-h) < 6: guide = np.where(far < 14, np.nan, guide)
            else: guide, bridge = guide*np.nan, False
    if len(pin) == 2 and d[-1]-d[0] < 140: bridge = False
    n = len(d); ok = np.isfinite(Z[:, 1]); over_ = np.interp(d, d[ok], Z[ok, 1]) if ok.sum() > 1 else np.full(n, np.nan)
    if not bridge and ok.sum() > 1: k = np.flatnonzero(ok); a = np.searchsorted(k, np.arange(n)).clip(1, len(k)-1); wide = np.abs(d[k[a]]-d[k[a-1]]); over_[(wide > (25 if pin else 6)) | (np.abs(Z[k[a], 1]-Z[k[a-1], 1]) > .15*wide+.1) | (np.arange(n) < k[0]) | (np.arange(n) > k[-1])] = np.nan          # a road up to a bridge, on a deck the map does not know (Willingdon Avenue); a lid over a road below with a crack in it
    Z = np.c_[Z, np.where(np.isfinite(guide), guide, over_)]          # the last: across a joint in the deck where nothing is drawn
    none = np.isnan(Z); g = np.isfinite(guide); U = np.where(none, 1e6, .15); U[:, 0] = np.where(none[:, 0], 1e6, 0)
    if bridge: U[:, 0] = np.where((~none[:, 1:]).any(1), 1., U[:, 0]); U[:, 1:] = np.where(none[:, 1:], 1e6, 0); U = np.where(g[:, None] & ~none, np.minimum(np.abs(Z-np.where(g, guide, 0)[:, None])*3, 3), U)
    U[:, -1] = np.where(none[:, -1], 1e6, .3); Z[none] = 0
    for e, h in pin.items(): U[e] = np.where(none[e], 1e6, np.maximum(np.abs(Z[e]-h)-1, 0)*50)
    cost = U[0]; B = []
    for k in range(1, n): T = cost[:, None]+20*np.clip(np.abs(Z[k][None]-Z[k-1][:, None])-.14*(d[k]-d[k-1])-.06, 0, 2); B.append(T.argmin(0)); cost = T.min(0)+U[k]
    j = int(cost.argmin()); out = [j]
    for b in B[::-1]: j = int(b[j]); out.append(j)
    return Z[np.arange(n), out[::-1]]
def profile(S):
    """Heights along the middle of a strip (S.z) and which layer they are."""
    if hasattr(S, 'z'): return S.z
    m = (S.lo+S.hi)/2; q = S.p+S.n*m[:, None]; Z = over(q); Z[:, 0] += raised(q) if hasattr(S, 'path') else 0; S.z = path(Z, S.d, S.guide, S.w.bridge, getattr(S, 'pin', {})); S.under = False
    if S.w.tunnel and len(S.d) > 2:
        line = np.interp(S.d, S.d[[0, -1]], S.z[[0, -1]])
        if np.abs(S.z-line).max() > 1.5: S.z = line; S.under = True
    S.z = np.where(np.isnan(Z).all(1) & ~np.isfinite(S.guide), np.nan, S.z)          # past the region's edge there is no ground: on at the last height
    ok = np.isfinite(S.z); S.z = np.interp(S.d, S.d[ok], S.z[ok]) if ok.any() else np.zeros(len(S.d)); return S.z
def tunnels(J, levels):
    """At a tunnel's mouth the ground of a road's last points is that on top of the portal: the road keeps the height it comes with, and the tunnel runs in one line from mouth to mouth, also where a tile's edge cuts it."""
    T, H, free, far = {}, {}, set(), {}
    def wall(z, s): k = np.flatnonzero((np.abs(np.diff(z)) > .25*np.diff(s)) & (s[:-1] < 18)); return k[-1]+1 if len(k) and s[k[0]] < 6 and z[0]-z[k[-1]+1] > 1.5 else 0          # how many of a road's first points lie on the portal: no road is as steep as that by itself
    for n, L in enumerate(J):
        if not any(a.S.w.tunnel for a in L): continue
        h = levels(n)[0]; low = []
        for a in L:
            if a.S.w.tunnel: T.setdefault(id(a.S), (a.S, {}))[1][a.e] = n; continue
            v = slice(None, None, -1 if a.e else 1); z, s = a.S.z[v], np.abs(a.S.d-a.S.d[-a.e])[v]; j = 0 if a.S.w.bridge else wall(z, s); z[:j] = z[j]; low.append(float(z[0]))
        H[n] = min(low) if low else float(h.min())
        if not low: free.add(n)
    if not T: return
    for S, on in T.values():
        for e in {0, 1}-set(on):                                     # a mouth past what this tile looks at: the ground straight on from it
            p = S.p[-e]; u = p-S.p[-2 if e else 1]; s = np.arange(0, 21., 2); z = over(p+u/max(np.hypot(*u), .1)*s[:, None])[:, 0]; far[id(S), e] = float(z[wall(z, s)]) if np.isfinite(z).all() else float(S.z[-e])
    top = {n: H[n] for n in free}; end = lambda S, on, e: H[on[e]] if e in on else far[id(S), e]
    for _ in range(200):
        for n in free: m = [(end(S, on, 1-e), 1/max(S.d[-1]-S.d[0], 1)) for S, on in T.values() for e in on if on[e] == n]; H[n] = sum(x*y for x, y in m)/sum(y for _, y in m)
    for n in free: H[n] = min(H[n], top[n])                          # a dip that is dug open stays
    for S, on in T.values():
        line = np.interp(S.d, S.d[[0, -1]], [end(S, on, 0), end(S, on, 1)])
        if S.under or np.abs(S.z-line).max() > 1.5: S.z, S.under = line, True
def agree(C):
    """Where roads meet they lie on one level. A road that took a bridge above it or the ground below for its own at both ends is put right; so is one that can climb there. -> the cliffs that are drawn (a deck that ends in the air), over which the lanes slope: [(x, y, height of the one, of the other)]"""
    J = [L for c in C if len(L := [a for a in c['legs'] if len(a.S.d) > 1]) > 1]; P = [np.array([a.p[0] for a in L]) for L in J]; room = [1.2+.12*np.hypot(*(p[:, None]-p[None]).transpose(2, 0, 1)) for p in P]; Z = [over(p) for p in P]; size = lambda S: S.d[-1]-S.d[0]
    def levels(n): h = np.array([profile(a.S)[-a.e] for a in J[n]]); return h, np.abs(h[:, None]-h[None]) <= room[n]
    for turn in range(8):
        wish = {}
        for n, L in enumerate(J):
            h, same = levels(n)
            if same.all(): continue
            much = same@np.array([min(a.L, 400) for a in L])         # how much road agrees on each level
            for i, a in enumerate(L):
                m = [(much[k], z) for k in np.flatnonzero(~same[i]) for z in Z[n][i] if abs(z-h[k]) <= room[n][i, k]]
                if m: wish.setdefault(id(a.S), (a.S, {}))[1][-a.e] = float(max(m)[1]), n, max(m)[0] > much[i], (np.abs(Z[n][i, 1:]-h[i]) < .5).any() or abs(a.S.guide[-a.e]-h[i]) < 1
        both = [(size(S), S, w) for S, w in wish.values() if len(w) == 2]; one = [(size(S), S, w) for S, w in wish.values() if len(w) == 1 and all(more and not deck and abs(z-S.z[-1-e]) < .25*size(S)+1 for e, (z, _, more, deck) in w.items())]; done = set()
        for _, S, w in sorted(both or one, key=lambda x: x[0]):
            if done & {n for _, n, *_ in w.values()}: continue
            pin = {**getattr(S, 'pin', {}), **{e: z for e, (z, *_) in w.items()}}
            if pin != getattr(S, 'pin', {}): S.pin = pin; del S.z; done |= {n for _, n, *_ in w.values()}
        if not done: break
    tunnels(J, levels)
    cliffs = []
    for n, L in enumerate(J):                                        # a road that ends on the very edge of an abutment has the ground at the wall's foot for its last height: there it takes the bridge's
        h, same = levels(n)
        for i, a in enumerate(L):
            for k in np.flatnonzero(~same[i]):
                if a.S.w.bridge or not L[k].S.w.bridge: continue
                z, s = a.S.z[::-1 if a.e else 1], np.abs(a.S.d-a.S.d[-a.e])[::-1 if a.e else 1]; m = np.flatnonzero((s > 0) & (s < 6) & (np.abs(z-h[k]) < .6+.15*s))
                if len(m): z[:m[0]] = np.interp(s[:m[0]], [0, s[m[0]]], [h[k], z[m[0]]]); break
    for n, L in enumerate(J):
        h, same = levels(n); k = int(np.argmax(same@np.array([1 if a.S.w.bridge else 5 for a in L])))
        for i, a in enumerate(L):
            if not same[i, k]: a.S.z[-a.e] = h[k]; cliffs.append((*P[n][i].round().tolist(), round(float(h[i]), 1), round(float(h[k]), 1)))
    for S in {id(a.S): a.S for L in J for a in L}.values():
        cliffs += [(*S.p[k].round().tolist(), round(float(S.z[k]), 1), round(float(S.z[k+1]), 1)) for k in np.flatnonzero(np.abs(np.diff(S.z)) > .3*np.abs(np.diff(S.d))+1)[:4] if S.pin] if hasattr(S, 'pin') else []
        z = gentle(S.z, np.abs(S.d-S.d[0])); S.free = np.abs(z-S.z) > .3; S.z = z
    return cliffs
def lay(l):
    """Points and heights of a lane: (n, 3), thinned."""
    from pipeline.life.turns import along
    if l.z is None: l.z = laid(l, along)
    return l.z
@lru_cache(24)
def walk(t): from pipeline.streets.ways import of; g = of(t).walk; shapely.prepare(g); return g
def raised(xy):
    """How far the ground behind a kerb stands above the terrain."""
    from pipeline.streets.ways import KERB
    t = np.array([tile_of(*q) for q in xy]); out = np.zeros(len(xy))
    for name in np.unique(t):
        if name in REGION: k = t == name; out[k] = shapely.contains_xy(walk(name), xy[k])*KERB
    return out
def laid(l, along):
    c = l.xy; s = along(c); x = np.unique(np.r_[s, np.arange(0, s[-1], 2.)]); x = x[np.r_[True, np.diff(x) > .3]]; x = np.r_[x[x < s[-1]-.4], s[-1]] if s[-1] > .5 else s[[0, -1]]; q = np.c_[np.interp(x, s, c[:, 0]), np.interp(x, s, c[:, 1])]
    if l.kind == 1 and l.way: a, b = l.way; u = height_at(a.strip, a.xy[-1]), height_at(b.strip, b.xy[0]); guide = np.interp(x, [0, s[-1]], u); under = getattr(a.strip, 'under', False) and getattr(b.strip, 'under', False)
    else: S = l.strip; profile(S); i = np.hypot(*(S.p[None]-q[:, None]).transpose(2, 0, 1)).argmin(1); guide = S.z[i]; under = S.under | (S.free[i] if hasattr(S, 'free') else False)
    if np.all(under): z = guide
    else:
        Z = over(q); Z[:, 0] += raised(q) if hasattr(l, 'path') or hasattr(l.strip, 'path') else 0; D = np.abs(Z-guide[:, None]); D[np.isnan(D)] = 1e6; k = D.argmin(1); z = Z[np.arange(len(q)), k]; bad = D.min(1) > 1.6
        z = gentle(np.where(bad | under, guide, z), x)
    return thin(np.c_[q, z], x, .08) if l.kind == 1 else thin(np.c_[q, z], x, .08, .03, 40.)
def gentle(z, x, g=.21):
    """The same heights with every step (a wall's edge, a deck's end) turned into a slope one can drive; the two ends stay, so that the next lane fits on."""
    if len(z) < 3 or (np.abs(np.diff(z)) <= g*np.diff(x)+.02).all(): return z
    D = g*np.abs(x[:, None]-x); m = ((z+D).min(1)+(z-D).max(1))/2; lo, hi = np.maximum(z[0]-g*x, z[-1]-g*(x[-1]-x)), np.minimum(z[0]+g*x, z[-1]+g*(x[-1]-x)); return np.where(lo <= hi, np.clip(m, np.minimum(lo, hi), hi), np.interp(x, x[[0, -1]], z[[0, -1]]))
def height_at(S, p): profile(S); return S.z[np.hypot(*(S.p-p).T).argmin()]
def thin(P, s, side=.045, up=.03, far=24.):
    keep = np.zeros(len(P), bool); keep[[0, -1]] = True; todo = [(0, len(P)-1)]
    while todo:
        a, b = todo.pop()
        if b-a < 2: continue
        q = P[a+1:b]; v = P[b]-P[a]; L = np.hypot(*v[:2]); f = (s[a+1:b]-s[a])/(s[b]-s[a]); e = np.maximum(np.hypot(*(q[:, :2]-P[a, :2]-f[:, None]*v[:2]).T)/side if L < .5 else np.abs((q[:, 0]-P[a, 0])*v[1]-(q[:, 1]-P[a, 1])*v[0])/L/side, np.abs(q[:, 2]-P[a, 2]-f*v[2])/up); k = int(e.argmax())
        if e[k] < 1:
            if s[b]-s[a] <= far: continue
            k = int(np.abs(s[a+1:b]-(s[a]+s[b])/2).argmin())
        keep[a+1+k] = True; todo += [(a, a+1+k), (a+1+k, b)]
    return P[keep]
