"""Is a published tile of walks right? One line a tile, ending in ok or in what fails.
usage: python -m pipeline.life.walks_check SRC ... [--list]           --list: where the worst of each kind is, for walks_look
Looks at the file only, with fresh eyes: every way each half metre, on its line and at both sides of its band, against all that stands about, the carriageway, the water and the drawn meshes."""
import sys, numpy as np, shapely
from collections import defaultdict
from pipeline.common.grid import OUT, SRC, parse
from pipeline.life import table
from pipeline.common.ground import Ground
from pipeline.common.scan import city
from pipeline.life.walks import LOW, XZ, Y, curls, load, near, stamps
from pipeline.furniture.read import records
from pipeline.life.walks_ground import Cast, things
from pipeline.life.walks_net import CROSSING, RAIL, STAIRS, Site, along
SPARE = .1                                                           # a person's half width is 0.25; heights and lines are thinned to a few cm
def sample(ways, step=.5):
    """Points, heights, band and way of every half metre."""
    P, Z, B, W, D, N = [], [], [], [], [], []
    for w in ways:
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(w.xy, axis=0).T))]; s = np.linspace(0, d[-1], max(int(np.ceil(d[-1]/step)), 1)+1); k = np.clip(np.searchsorted(d, s, 'right')-1, 0, len(d)-2); t = np.diff(w.xy, axis=0)[k]; t = t/np.maximum(np.hypot(*t.T), 1e-9)[:, None]
        f = lambda v: np.interp(s, d, v); P.append(np.c_[f(w.xy[:, 0]), f(w.xy[:, 1])]); Z.append(f(w.z)); B.append(np.c_[f(w.band[:, 0]), f(w.band[:, 1])]); W.append(np.full(len(s), w.row)); D.append(np.minimum(s, d[-1]-s)); N.append(np.c_[-t[:, 1], t[:, 0]])
    return [np.concatenate(v) for v in (P, Z, B, W, D, N)]
class Look:
    def __init__(s, src):
        g, z, k, up = things(src); s.g, s.k = np.r_[g[~up], g[up]], np.r_[k[~up], k[up]]; s.low = int((~up).sum()); s.T = shapely.STRtree(s.g); s.S = Site(src); s.G = Ground(src); s.cast = Cast(src)
    def hit(s, p, spare, high):
        """Index of a thing nearer than `spare` to each point, or -1. high: up on a deck, where only what stands up there counts."""
        out = np.full(len(p), -1); i, j = s.T.query(shapely.points(p), predicate='dwithin', distance=spare); k = (j >= s.low) == high[i]; out[i[k]] = j[k]; return out
    def road(s, p, inside=.1):
        out = np.zeros(len(p), bool); q = shapely.points(p); i, j = s.S.road_.query(q, predicate='intersects'); out[i] = True
        if out.any(): k = np.flatnonzero(out); out[k] = shapely.distance(q[k], s.S.W.closed.boundary) > inside
        return out
def check(src, many=False):
    n = load(src); W = n.ways
    if not W: return f'{src}: empty ok', True
    L = Look(src); P, Z, B, R, D, N = sample(W); kind = np.array([w.kind for w in W])[R]; road = np.array([w.road for w in W])[R]; size = len(P); bad = {}; where = defaultdict(list)
    def fail(name, rate, limit, at, why=None):
        bad[name] = (rate, rate <= limit)
        for q, x in list(zip(at, why if why is not None else ['']*len(at)))[::max(len(at)//12, 1)][:12]: where[name].append(f'{q[0]:.0f} {q[1]:.0f} {x}')
    high = Z-L.G(P) > .9; h = L.hit(P, .25-SPARE, high); fail('line in things', (h >= 0).mean()*1e2, .3, P[h >= 0], L.k[h[h >= 0]])
    l, r = P-N*B[:, :1], P-N*B[:, 1:]; hs = np.r_[L.hit(l, .25-SPARE, high), L.hit(r, .25-SPARE, high)]; q = np.r_[l, r]; fail('band in things', (hs >= 0).mean()*1e2, 1., q[hs >= 0], L.k[hs[hs >= 0]])
    walk = (kind != CROSSING) & ~road; o = walk & (D > .8) & ~high; on = np.zeros(size, bool); on[o] = L.road(P[o], .2); fail('on the carriageway', on.mean()*1e2, .3, P[on])
    wet = L.S.water_.query(shapely.points(P), predicate='intersects')[0]; w = np.zeros(size, bool); w[wet] = True; w[L.S.hard_.query(shapely.points(P), predicate='intersects')[0]] = False; z = L.cast.at(P, Z, .4, .8); w &= np.isnan(z) & ~high; fail('in the water', w.mean()*1e2, .1, P[w])
    e = np.abs(z-Z); limit = np.where(kind == STAIRS, .2, .06); off = (e > limit) | np.isnan(z); fail('height off', off.mean()*1e2, 1., P[off], np.round(e[off], 2)); lone = [np.isnan(z).mean()*1e2, np.nanpercentile(e, 50)*1e2, np.nanpercentile(e, 95)*1e2]
    o = np.flatnonzero(walk & ~high); o = o[along(L.S.rail, L.S.rail_, P[o], np.c_[N[o, 1], -N[o, 0]], RAIL-.3)]; o = o[np.concatenate([np.full(len(r), len(r) > 44) for r in np.split(o, np.flatnonzero((np.diff(o) > 1) | (np.diff(R[o]) != 0))+1)] or [[]]).astype(bool)]; fail('m along a railway', len(o)//2, 0, P[o])          # 22 m or more: a track may cut a sidewalk that slantingly
    # joints
    end = {(w.row, j): (w.xy[-j], w.z[-j]) for w in W for j in (0, 1)}; other = {}; wrong = []; loose = []; half = []; e0, n0 = parse(src)
    for w in W:
        for j in (0, 1):
            p, y = end[w.row, j]
            for x in w.links[j].tolist():
                slot, row = x >> 24, x & 0xffffff
                if slot:
                    q = n.near[slot-1]
                    if q not in other: other[q] = load(q)
                    V = other[q].ways
                    if not V: continue                                # not built yet
                    if row//2 >= len(V): wrong.append(p); continue
                    v = V[row//2]; back = any(s_ and other[q].near[s_-1] == src and (t & 0xffffff) == w.row*2+j for t in v.links[row % 2].tolist() for s_ in [t >> 24])
                    if np.hypot(*(v.xy[-(row % 2)]-p)) > .12 or abs(v.z[-(row % 2)]-y) > .08 or not back: wrong.append(p)
                else:
                    a, b = end[row//2, row % 2]
                    if np.hypot(*(a-p)) > .1 or abs(b-y) > .08 or (w.row*2+j) not in W[row//2].links[row % 2]: wrong.append(p)
            if not len(w.links[j]): loose.append((p, w, j))
            if w.kind == CROSSING and not w.mouth and not any((x >> 24) or W[(x & 0xffffff)//2].kind != CROSSING for x in w.links[j].tolist()): half.append(p)
    fail('joints wrong', len(wrong), 0, wrong); fail('crossings that end in the road', len(half), 0, half)
    g = np.array([w.g for w in W], object); k = np.flatnonzero(curls(g, 185) & (np.array([w.kind for w in W]) != STAIRS)); fail('lines that curl', len(k), 1+len(W)*.001, [W[i].xy[0] for i in k])
    drop = []
    for w in W:                                                       # what nobody can climb: up on a deck over .65 m within half a metre, on the ground (as drawn) it is only counted
        d = np.hypot(*np.diff(w.xy, axis=0).T); h = np.abs(np.diff(w.z)); drop += [w.xy[i] for i in np.flatnonzero((h > .7) & (h > d*1.15))]
    fail('jumps in height', len(drop), 0, drop)
    X = [w for w in W if w.kind == CROSSING and not w.mouth]; k = [w for w in X if w.L < 2.5]; fail('crossings under 2.5 m', len(k), 0, [w.xy[0] for w in k])
    # a crossing at a signal has the axis of the street it runs along: across the one that waits
    kind_, x, y, _, head, high, seed = records(src); ph = kind_ == 'phase'; A, a, code = np.c_[x, y][ph], (head[ph]+90) % 180, np.round(high[ph]*10).astype(int); lost, skew = [], []
    for w in X:
        if w.guard != 1 or not len(A): continue
        d = np.hypot(*(A-w.xy.mean(0)).T); v = w.xy[-1]-w.xy[0]; b = np.degrees(np.arctan2(v[0], v[1])) % 180; k = (d < 45) & (seed[ph] == w.sig[0]); m = k & (code//16 == w.sig[1])
        if not k.any(): lost.append(w.xy[0]); continue
        t = lambda q: np.abs((a[q]-b+90) % 180-90).min() if q.any() else 0
        if t(m) > 45 and t(k & ~m) < 45: skew.append(w.xy[0])
    fail('crossings with another axis', len(skew), 0, skew)
    ends_ = [w for w in W if w.kind != CROSSING and not w.road and w.L > .8 and any(not (x >> 24) and W[(x & 0xffffff)//2].kind == CROSSING and not W[(x & 0xffffff)//2].mouth for j in (0, 1) for x in w.links[j].tolist())]; k = np.isin(R, [w.row for w in ends_]) & (D < 3); narrow = k & (B[:, 1]-B[:, 0] < .8); bad['narrow at corners'] = (narrow.sum()/max(k.sum(), 1)*1e2, True); where['narrow at corners'] = [f'{q[0]:.0f} {q[1]:.0f}' for q in P[narrow][::max(narrow.sum()//12, 1)]]
    # a crossing's ends against the kerb's edge as drawn, and whether those who wait there (0.3 m behind it, anywhere in the band) stand on the sidewalk
    E = np.array([w.xy[-j] for w in X if abs(w.z.mean()-L.G(w.xy).mean()) < 1.5 for j in (0, 1)]).reshape(-1, 2); a = np.arange(8)*np.pi/4; q = (E[:, None]+.3*np.c_[np.cos(a), np.sin(a)]).reshape(-1, 2); on = np.isin(np.arange(len(q)), L.S.road_.query(shapely.points(q), predicate='intersects')[0]).reshape(-1, 8); off = (on.all(1) | ~on.any(1)) & (np.abs((E-parse(src)+SRC/2) % SRC-SRC/2).min(1) > .5); fail('crossing ends off the kerb', int(off.sum()), len(E)*.01, E[off])
    Q = []
    for w in ends_:
        m = np.r_[0, np.cumsum(np.hypot(*np.diff(w.xy, axis=0).T))]
        for j in (0, 1):
            if not any(not (x >> 24) and W[(x & 0xffffff)//2].kind == CROSSING and not W[(x & 0xffffff)//2].mouth for x in w.links[j].tolist()): continue
            x = m[-1]-.3 if j else .3; p, q = (shapely.get_coordinates(w.g.interpolate(y))[0] for y in (x-.1, x+.1)); t = (q-p)/max(np.hypot(*(q-p)), 1e-9); Q += [(p+q)/2+np.array([t[1], -t[0]])*np.interp(x, m, w.band[:, c]) for c in (0, 1)]
    Q = np.array(Q).reshape(-1, 2); G_ = shapely.points(Q); out = np.isin(np.arange(len(Q)), L.S.road_.query(G_, predicate='intersects')[0]) & ~np.isin(np.arange(len(Q)), L.S.hard_.query(G_, predicate='dwithin', distance=.15)[0]); fail('waiting places on the carriageway', out.mean()*1e2 if len(Q) else 0., 5., Q[out])
    # against the lanes, at the same height: walkways on a carriageway that are not marked `road` (metres; back lanes by themselves), and crossings that do not name a lane that runs through their middle
    lanes, T0 = table.read('roads', src), table.read('walks', src)
    if lanes and len(P):
        c = lanes['xz']*[XZ, -XZ]+[parse(src)[0]+SRC/2, parse(src)[1]+SRC/2]; h = lanes['y']*Y+LOW; f = lanes['first'].astype(int); own = np.repeat(np.arange(len(f)-1), np.diff(f)); i = np.flatnonzero(own[1:] == own[:-1]); g_ = shapely.STRtree(shapely.linestrings(np.stack([c[i], c[i+1]], 1))); lk = lanes['kind'][own[i]]
        k = np.flatnonzero((kind != CROSSING) & (kind != STAIRS) & ~road & (D > .8)); a, b = g_.query(shapely.points(P[k]), predicate='dwithin', distance=.9); q = (np.abs(h[i[b]]-Z[k[a]]) < .8) & (lk[b] != 5); step = np.array([w.L/max(np.ceil(w.L/.5), 1) for w in W])[R]
        for name, m in (('m on a carriageway', q & (lk[b] != 3)), ('m in a back lane', q & (lk[b] == 3))): hit = np.unique(k[a[m]]); fail(name, int(step[hit].sum()), 1e9 if 'back' in name else 20+step[k].sum()*.001, P[hit])
        cr = [w for w in W if w.kind == CROSSING]; M = np.array([shapely.get_coordinates(w.g.interpolate(.5, normalized=True))[0] for w in cr]).reshape(-1, 2); a, b = g_.query(shapely.points(M), predicate='dwithin', distance=.6); q = (np.abs(h[i[b]]-np.array([w.z.mean() for w in cr])[a]) < 1.) & (lk[b] != 5); o0, o = T0['over0'].astype(int), T0['over']; n0, bar = lanes['next0'].astype(int), np.isin(lanes['end'], (1, 2, 3, 4, 7)); has = lambda x, y: y in o[o0[cr[x].row]:o0[cr[x].row+1]]; on_ = lambda x, y: bar[y] and n0[y+1] > n0[y] and all(has(x, v) for v in lanes['next'][n0[y]:n0[y+1]])          # a lane ends at its stop bar, the crossing belongs to those that go on (LIFE.md)
        miss = {(x, y) for x, y in zip(a[q], own[i[b[q]]]) if not has(x, y) and not on_(x, y)}; fail('lanes through crossings not named', len(miss), 0, [M[x] for x, _ in sorted(miss)], [f'lane {y} kind {lanes["kind"][y]}' for _, y in sorted(miss)])
    T = shapely.STRtree(g); join = []
    for p, w, j in loose:                                              # a loose end with another way close by and nothing in between
        for i in T.query(shapely.Point(p), predicate='dwithin', distance=2.):
            v = W[i]
            if v is w or set(v.links[0].tolist()+v.links[1].tolist()) & {w.row*2, w.row*2+1}: continue
            q = shapely.shortest_line(shapely.Point(p), v.g); m = np.r_[0, np.cumsum(np.hypot(*np.diff(v.xy, axis=0).T))]
            if abs(np.interp(v.g.project(shapely.Point(p)), m, v.z)-w.z[-j]) > .5 or v.kind == CROSSING: continue
            if not len(L.T.query(q, predicate='dwithin', distance=.25)) and not (L.S.on('road', np.array([q]))[0] > .1 and not w.road): join.append(p); break
    fail('loose ends that should join', len(join), 2+len(W)*.002, join)
    if len(n.T['over']) or (OUT/'roads'/f'{src}.bin').exists():
        o = np.diff(n.T['over0'].astype(int))[[w.row for w in W if w.mouth]]; bad['mouths over no lane'] = (int((o == 0).sum()), True); c = np.array([w.row for w in X], int); o = np.diff(n.T['over0'].astype(int))[c]; bad['crossings over no lane'] = (int((o == 0).sum()), (o == 0).mean() < .1 if len(o) else True); where['crossings over no lane'] = [f'{X[i].xy[0][0]:.0f} {X[i].xy[0][1]:.0f}' for i in np.flatnonzero(o == 0)[:12]]
        if 'over_of' not in n.T or not np.array_equal(n.T['over_of'], stamps(n.near, src)): bad['roads newer than --over'] = (1, False)
    # places
    if n.spots and lanes:                                              # nobody waits where a bus swings (walks.LANE)
        from pipeline.life.walks import by_lanes
        v = lanes['xz']*[XZ, -XZ]+[parse(src)[0]+SRC/2, parse(src)[1]+SRC/2]; y_ = lanes['y']*Y+LOW; f = lanes['first'].astype(int); k = np.flatnonzero(np.diff(f) > 1); S = np.array([s.xy for s in n.spots])
        b = by_lanes(S, np.array([s.z for s in n.spots]), np.array([shapely.LineString(v[f[l]:f[l+1]]) for l in k], object), [y_[f[l]:f[l+1]] for l in k], lanes['kind'][k]); fail('spots too near a lane', int(b.sum()), 0, S[b])
    if n.spots:
        S = np.array([s.xy for s in n.spots]); seat = np.array([s.seat for s in n.spots]) > 0; sz = np.array([s.z for s in n.spots]); up = sz-L.G(S) > .9; act_ = np.array([s.act for s in n.spots]); sh = L.hit(S, .24, up); sh[seat | (act_ == 27)] = -1; rd = L.road(S, .1) & ~up; c = L.cast.at(S, sz, .4, .8); so = (np.abs(c-sz) > .06) | np.isnan(c)
        T = shapely.STRtree(g); i, j = T.query_nearest(shapely.points(S), max_distance=3, all_matches=False); way_, by = [], np.zeros(len(S), bool)
        for i, j in zip(i, j):                                        # whoever stands about leaves a metre to those who walk by
            w = W[j]; m = np.r_[0, np.cumsum(np.hypot(*np.diff(w.xy, axis=0).T))]; x = g[j].project(shapely.Point(S[i])); q = min(np.searchsorted(m, x, 'right')-1, len(m)-2); t = (w.xy[q+1]-w.xy[q])/max(m[q+1]-m[q], 1e-6); o = (S[i]-w.xy[q])@np.array([-t[1], t[0]]); r, l_ = np.interp(x, m, -w.band[:, 0]), np.interp(x, m, w.band[:, 1]); by[i] = not seat[i] and -l_ < o < r and max(o+l_, r-o) < .75
        fail('spots in the way', by.mean()*1e2, 2., S[by]); b = (sh >= 0) | rd | so; fail('spots', b.mean()*1e2, 1., S[b], [L.k[x] if x >= 0 else 'road' if y else 'height' for x, y in zip(sh[b], rd[b])])
    # what hangs together: with the ways of the neighbours that this tile's links lead to counted as one outside
    root = list(range(len(W)+1))
    def find(a):
        while root[a] != a: root[a] = root[root[a]]; a = root[a]
        return a
    for w in W:
        for x in w.links[0].tolist()+w.links[1].tolist(): root[find(w.row)] = find(len(W) if x >> 24 else (x & 0xffffff)//2)
    # out in the hills the streets have pavement only here and there: no fault
    c = np.array([find(w.row) for w in W]); l = np.array([w.L for w in W]); g = np.bincount(c, l, len(W)+1); share = g.max()/g.sum(); fine = share > .9 or sum(w.guard == 1 for w in X) < 20; small = [i for i in np.flatnonzero((g > 0) & (g < 80)) if i != find(len(W))]; fail('scraps', len(small), 0, [next(w.xy[0] for w in W if c[w.row] == i) for i in small]); ok = all(v[1] for v in bad.values()) and fine
    text = f'{src}: {len(W)} ways, {l.sum()/1e3:.1f} km, {len(X)} crossings, {sum(w.mouth for w in W)} mouths of lanes, {len(n.doors)} doors, {len(n.spots)} spots; in one piece {share*100:.0f}%, loose ends {len(loose)}; height off by {lone[1]:.1f} cm (half), {lone[2]:.1f} (95%); '+', '.join(f'{k} {v[0]:.2f}%' if isinstance(v[0], float) else f'{k} {v[0]}' for k, v in bad.items())+('; ok' if ok else '; FAILS: '+', '.join([k for k, v in bad.items() if not v[1]]+['in pieces']*(not fine)))
    if many: text += ''.join(f'\n   {k}: '+' | '.join(v) for k, v in where.items() if v)
    return text, ok
if __name__ == '__main__':
    fine = True
    for q in [a for a in sys.argv[1:] if a[:2] != '--']: t, ok = check(q, '--list' in sys.argv); fine &= ok; print(t, flush=True)
    sys.exit(not fine)
