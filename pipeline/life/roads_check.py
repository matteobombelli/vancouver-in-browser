"""Proves the tiles built by roads.py right, before they are published.  usage: python -m pipeline.life.roads_check SRC ... [--all: every find with its place]      one line a tile, ending in ok or what fails
       python -m pipeline.life.roads_check --region      TransLink's lines and stops over all tiles built
Reads only what is built (the tile, those around it, the drawn meshes, parked cars, furniture) and streets/ways.py for the carriageway. The few finds that a tile may have are in LIMIT, a share of its lanes; parked cars in the way are only counted (cars/clear.py takes them away afterwards)."""
import json, sys, numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from pipeline.common.grid import SRC, WORK, leaves, parse
from pipeline.life import table
from pipeline.life.heights import Cast, over, triangles
from pipeline.life.lanes import REGION, parked_near
from pipeline.life.roads import notes, staged
notes = lru_cache(1)(notes)
NONE = 0xffffffff
LIMIT = dict(offroad=.004, height=.004, next=.002, dead=.002, noway=.002, signal=0, bus=0, parked=1, stands=.004, sharp=.004, ref=0, pair=0, across=.003, step=0, loose=.004, touch=.01, kerb=.006, halves=0, mouth=1, light=.0004)
@lru_cache(None if '--region' in sys.argv else 12)
def tile(t):
    A = staged(lambda: table.read('roads', t))
    if not A: return None
    e, n = parse(t); A = dict(A); A['xy'] = A['xz']*.05*[1, -1]+[e+SRC/2, n+SRC/2]; A['h'] = A['y']*.025-50; f = A['first'].astype(int); A['f'] = f; A['n'] = len(f)-1; A['near'] = [t, *notes()[t]['near']]; A['ends'] = np.stack([head(A['xy'][f[i]:f[i+1]]) for i in range(A['n'])]); return A
def head(c, r=1.):
    """x, y, heading at the start and at the end of a line."""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; at = lambda x: np.array([np.interp(x, s, c[:, 0]), np.interp(x, s, c[:, 1])]); a, b = at(min(r, s[-1]))-c[0], c[-1]-at(max(s[-1]-r, 0)); return np.array([[*c[0], np.arctan2(a[1], a[0])], [*c[-1], np.arctan2(b[1], b[0])]])
def sample(A, step, rows):
    """Points every `step` metres along lanes: xy, h, row, metres along."""
    out = []
    for i in rows:
        c = A['xy'][A['f'][i]:A['f'][i+1]]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; x = np.arange(step/2, s[-1], step) if s[-1] > step else np.array([s[-1]/2]); h = A['h'][A['f'][i]:A['f'][i+1]]; out.append(np.c_[np.interp(x, s, c[:, 0]), np.interp(x, s, c[:, 1]), np.interp(x, s, h), np.full(len(x), i), x])
    return np.concatenate(out)
def lines():
    """TransLink's ways, those of lines that run less than four times a day left out."""
    from pipeline.life.buses import timetable
    t = timetable(); n = t.starts.map(len); return t[n.groupby([t.ref, t.way, t.to]).transform('sum') >= 4].assign(n=n)
def served(tiles, box):
    """TransLink's lines against the lanes of these tiles, inside box. For every way: (line, to, trips, metres, metres that one unbroken chain of its lanes covers within 20 m, stops, stops that have a halt within 40 m, where the first hole is, stops missed)"""
    S = gpd.read_parquet(WORK/'vec/gtfs_stops.parquet'); stops = dict(zip(S.id, S.geometry)); on, at, up = {}, {}, {}
    def top(a):
        while up.setdefault(a, a) != a: up[a] = a = up[up[a]]
        return a
    for t in tiles:
        if (A := tile(t)) is None: continue
        N = [(q['ref'], q['to']) for q in notes()[t]['routes']]; f = A['f']
        for i, r, g in A['bus'].tolist():
            on.setdefault(N[r], {})[t, i] = A['xy'][f[i]:f[i+1]]
            if g != NONE: up[top((N[r], t, i))] = top((N[r], A['near'][g >> 24], g & 0xffffff))
        for i, s in enumerate(A['stop'].tolist()):
            p = shapely.linestrings(A['xy'][f[s[0]]:f[s[0]+1]]).interpolate(s[1]/10)
            for r in A['stop_for'][A['stop_for0'][i]:A['stop_for0'][i+1]]: at.setdefault(N[r], []).append(p)
    out = []
    for q in lines().itertuples():
        k = q.ref, q.to; full = good = 0; hole = None; chain = {}
        for i, c in on.get(k, {}).items(): chain.setdefault(top((k, *i)), []).append(c)
        chain = [shapely.multilinestrings([shapely.linestrings(c) for c in v]) for v in chain.values()]
        for g in shapely.get_parts(shapely.intersection(q.geometry, box)):
            if g.length < 40: continue
            p = shapely.points(shapely.get_coordinates(shapely.segmentize(g, 10))); m = [shapely.distance(p, v) < 20 for v in chain if g.dwithin(v, 20)]; b = max(m, key=np.sum) if m else np.zeros(len(p), bool); full += g.length; good += g.length*b.mean()
            if not b.all() and hole is None: hole = shapely.get_coordinates(p[np.argmin(b)])[0].round().tolist()
        want = [x for x in q.stops if x in stops and box.contains(stops[x])]; miss = [x for x in want if not any(stops[x].distance(p) < 40 for p in at.get(k, []))]
        if full or want: out.append((*k, q.n, full, good, len(want), len(want)-len(miss), hole, miss))
    return out
def whole():
    """All tiles built: how much of TransLink's lines they carry, which lines fall short and where; TransLink's stops at which nothing is drawn -> stops_missing.json"""
    from pipeline.life.buses import drawn, land
    S = gpd.read_parquet(WORK/'vec/gtfs_stops.parquet').set_index('id').geometry; T = sorted(notes()); box = shapely.union_all([shapely.box(e, n, e+SRC, n+SRC) for e, n in map(parse, T)]); shapely.prepare(box); L = served(T, box); w = np.array([r[2] for r in L]); V = np.array([r[3:7] for r in L], float)*w[:, None]; way, halt = V[:, 1].sum()/V[:, 0].sum(), V[:, 3].sum()/V[:, 2].sum(); by = {}
    for r, v in zip(L, V): by.setdefault(r[0], []).append((r, v))
    print(f'{len(by)} bus lines: {way:.2%} of the way on lanes without a gap, {halt:.2%} of the stops served')
    for ref, q in by.items():
        a = sum(v for _, v in q)
        if a[1] < .95*a[0] or a[3] < .95*a[2]: r = min((r for r, _ in q), key=lambda r: r[4]/max(r[3], 1)); print(f'   {ref} to {r[1]}: way {a[1]/max(a[0], 1):.0%}, stops {a[3]/max(a[2], 1):.0%}', 'first hole at', r[7], 'missed', [(x, *map(round, S[x].coords[0])) for x in r[8][:4]])
    use = sorted({x for q in lines().itertuples() for x in q.stops if x in S.index and box.contains(S[x])}); D = shapely.points(np.concatenate([drawn(t) for t in T])); far = shapely.STRtree(D).query(S[use].values, predicate='dwithin', distance=25)[0]; bare = [x for i, x in enumerate(use) if i not in set(far.tolist())]
    (WORK/'life/roads/stops_missing.json').write_text(json.dumps(bare)); print(f"{len(bare)} of {len(use)} stops have nothing drawn within 25 m: stops_missing.json"); return way > .99 and halt > .98
def check(src, say=False):
    A = tile(src); e, m = parse(src)
    if A is None:                                                    # right only where the map has none either
        from pipeline.life.lanes import all_chains, net
        box = shapely.box(e, m, e+SRC, m+SRC); L = float(shapely.length(shapely.intersection(net()['geo'][all_chains().query(box, predicate='intersects')], box)).sum()); print(src, 'no roads, ok' if L < 60 else f'FAILS no roads, but the map has {L:.0f} m'); return L < 60
    n = A['n']; bad = {k: [] for k in LIMIT}; near = [q for i in (-1, 0, 1) for j in (-1, 0, 1) if (q := f'{e+i*SRC}_{m+j*SRC}') in REGION]; K, end = A['kind'], A['end']; cycle = A['allow'] == 8; note = lambda k, i, t='': bad[k].append((int(i), *A['ends'][int(i), 0, :2].round(1).tolist(), t))
    def ref(r): return (A['near'][r >> 24], int(r & 0xffffff))
    # refs, and that both sides mean the same
    for name in ('left', 'right', 'against', 'next', 'foe'):
        for i, r in enumerate(A[name].tolist()):
            if r == NONE and name not in ('next', 'foe'): continue
            if r >> 24 >= len(A['near']) or (B := tile(ref(r)[0])) is None or ref(r)[1] >= B['n']: note('ref', i if len(A[name]) == n else 0, f'{name} {r:x}'); continue
    for a, b in (('left', 'right'), ('against', 'against')):
        for i in np.flatnonzero(A[a] != NONE):
            if A[a][i] >> 24 or A[b][A[a][i]] != i: note('pair', i, a)
    # what follows starts where this one ends. 20 degrees: the tightest curve a car drives, 3.4 m, turns 17 between one metre and the next
    into = {}
    for t in near:
        B = tile(t)
        if B is None: continue
        lane = np.repeat(np.arange(B['n']), np.diff(B['next0'].astype(int)))
        for i, r in zip(lane.tolist(), B['next'].tolist()):
            if B['near'][r >> 24] == src: into.setdefault(r & 0xffffff, []).append((t, i))
    for j, L in into.items():
        for t, i in L:
            a, b = tile(t)['ends'][i, 1], A['ends'][j, 0]; d = np.hypot(*(a-b)[:2]); w = abs((a[2]-b[2]+np.pi) % (2*np.pi)-np.pi); z = abs(tile(t)['h'][tile(t)['f'][i+1]-1]-A['h'][A['f'][j]])
            if d > .3 or w > np.radians(25 if cycle[j] or K[j] in (3, 4) or tile(t)['kind'][i] in (3, 4) or tile(t)['allow'][i] == 8 else 20) or z > (.17 if cycle[j] else .06): note('next', j, f'{d:.2f} m {np.degrees(w):.0f} deg {z:.2f} up')
    deg = np.diff(A['next0'].astype(int)); street = np.isin(K, [0, 2, 6])
    edge = np.array([min((np.hypot(*np.maximum(np.maximum(np.array(parse(t))-p, p-np.array(parse(t))-SRC), 0)) for t in REGION if max(abs(parse(t)[0]+SRC/2-p[0]), abs(parse(t)[1]+SRC/2-p[1])) < 2300), default=0) == 0 for p in A['ends'][:, 1, :2]])
    starts = np.concatenate([np.c_[B['ends'][:, 0], B['kind'], np.arange(B['n']), np.full(B['n'], k)] for k, t in enumerate(near) if (B := tile(t)) is not None and (B['kind'] != 1).any()]); starts = starts[starts[:, 3] != 1]
    for i in np.flatnonzero(deg == 0):
        if end[i] not in (5, 6): note('dead', i, 'no next'); continue
        if end[i] == 5 and street[i]:
            v = starts[:, :2]-A['ends'][i, 1, :2]; h = A['ends'][i, 1, 2]; ahead = (np.hypot(*v.T) < 22) & (v@[np.cos(h), np.sin(h)] > 1) & (np.cos(starts[:, 2]-h) > .5) & np.isin(starts[:, 3], [0, 2])
            if ahead.any(): note('dead', i, 'a street goes on there')
    back = lambda i: (np.hypot(*(ends[:, :2]-A['ends'][i, 0, :2]).T) < 9).any(); ends = np.concatenate([B['ends'][np.isin(B['end'], [5, 6]), 1] for t in near if (B := tile(t)) is not None])
    for i in range(n):
        if i not in into and A['left'][i] == NONE and A['right'][i] == NONE and not back(i) and K[i] != 5: note('noway', i)
    # signals: whoever crosses must not have green together
    lane_in = {}; 
    for j, L in into.items():
        if K[j] == 1: lane_in[j] = L[0]
    for i in np.flatnonzero(K == 1):
        for k in range(A['foe0'][i], A['foe0'][i+1]):
            t, j = ref(int(A['foe'][k]))
            if t != src or j < i or i not in lane_in or j not in lane_in: continue
            (ta, a), (tb, b) = lane_in[i], lane_in[j]; P, Q = tile(ta), tile(tb)
            if (ta, a) == (tb, b) or P['end'][a] != 1 or Q['end'][b] != 1: continue
            w = abs(np.degrees((P['ends'][a, 1, 2]-Q['ends'][b, 1, 2]+np.pi) % (2*np.pi)-np.pi)); s, u = P['sig'][a], Q['sig'][b]
            if s[0] != u[0] or s[2] != u[2]:
                f = tile(t)['foe'][tile(t)['foe0'][j]:tile(t)['foe0'][j+1]].tolist()
                if not A['foe_first'][k] and not (i in f and A['foe_first'][A['foe0'][j]+f.index(i)]): note('signal', i, 'two clocks at one junction and nobody gives way')
            elif s[1] == u[1] and 55 < w < 125: note('signal', i, f'green together at {w:.0f} deg')
    # buses: from every lane on to one that follows it or lies beside it
    from pipeline.life.buses import routes
    from pipeline.life.ways import net
    note_ = notes()[src]['routes']; G = net()['geo']; same = lambda o, q: all(o[x] == q[x] for x in ('ref', 'to')); halts = [np.array([shapely.get_coordinates(G[x[k][0]])[-1 if x[k][1] == (k < 0) else 0] for o in routes() if same(o, q) for x in o['run'] for k in (0, -1)]).reshape(-1, 2) for q in note_]
    for l, r, g in A['bus'].tolist():
        if g == NONE and end[l] not in (5, 6) and np.hypot(*(halts[r]-A['ends'][l, 1, :2]).T).min() > 60: note('bus', l, f'route {note_[r]["ref"]} is left standing')
        elif g != NONE and g not in A['next'][A['next0'][l]:A['next0'][l+1]].tolist()+[A['left'][l], A['right'][l]]: note('bus', l, f'route {r}')
        elif g != NONE:
            t, j = ref(g); B = tile(t); name = lambda T, k: (notes()[T]['routes'][k]['ref'], notes()[T]['routes'][k]['to'])
            if B is None: continue
            if t == src and not ((A['bus'][:, 0] == j) & (A['bus'][:, 1] == r)).any() or t != src and name(src, r) not in {name(t, k) for k in B['bus'][B['bus'][:, 0] == j, 1]}: note('bus', l, f'route {r} breaks off')
    # on the carriageway, as high as what is drawn, clear of what stands there
    from pipeline.life.roads_look import ground
    P = sample(A, 2., range(n)); T = np.concatenate([triangles(l, [q for t in near for q in leaves(t) if max(abs(parse(q)[0]+250-e-SRC/2), abs(parse(q)[1]+250-m-SRC/2)) < SRC/2+260]) for l in ('terrain', 'streets', 'bridges')]); Z = Cast(T)(P[:, :2]); top = over(P[:, :2]); Z = np.c_[Z, top]; D = np.abs(Z-P[:, 2:3]); D[np.isnan(D)] = 99; D = D.min(1)
    G = np.fmax.reduce(top[:, :1], axis=1); deck = (P[:, 2] > G+.6) | (np.abs(top[:, 1:]-P[:, 2:3]) < .15).any(1); under = (P[:, 2] < G-.6) & (D > .06)
    high = (D > np.where(cycle[P[:, 3].astype(int)], .17, .065)) & ~under          # bicycles roll over kerbs
    for i in np.unique(P[high, 3]): note('height', i, f'{D[high & (P[:, 3] == i)].max():.2f} m')
    R = shapely.union_all([shapely.intersection(ground(t)['road'], shapely.box(e-300, m-300, e+SRC+300, m+SRC+300)) for t in near]).buffer(.25); shapely.prepare(R); on = np.isin(K[P[:, 3].astype(int)], [0, 1, 2, 6]) & ~deck & ~under & (P[:, 0] > e-250) & (P[:, 0] < e+SRC+250) & (P[:, 1] > m-250) & (P[:, 1] < m+SRC+250); off = np.zeros(len(P), bool); off[on] = ~shapely.contains_xy(R, P[on, :2])
    kind = lambda T, r: (B['kind'][r & 0xffffff] if (B := tile(T['near'][r >> 24])) is not None and (r & 0xffffff) < B['n'] else 4); drive = {i for i in np.flatnonzero(K == 1).tolist() if i not in into or tile(into[i][0][0])['kind'][into[i][0][1]] in (3, 4) or not deg[i] or kind(A, int(A['next'][A['next0'][i]])) in (3, 4)}
    for i in np.unique(P[off, 3]):
        if int(i) not in drive and not cycle[int(i)] and off[P[:, 3] == i].sum() > 1: note('offroad', i, f'{2*off[P[:, 3] == i].sum()} m')
    B, S = parked_near(src, True); ok = ~deck & ~under
    if S is not None: q = np.flatnonzero(ok); a, b = S.query(shapely.points(P[q, :2]), predicate='dwithin', distance=np.where(cycle[P[q, 3].astype(int)], .35, np.where(np.isin(K[P[q, 3].astype(int)], [3, 4]), .55, .75))); [note('parked', i, 'stands in the way') for i in np.unique(P[q[a], 3])]
    from pipeline.furniture.read import records
    F = []
    for t in near: k, x, y, z, *_ = records(t); u = ~np.isin(k, ['phase', 'signal', 'panel', 'blade', 'beacon']); F.append(np.c_[x, y, z][u])
    F = np.concatenate(F); a, b = shapely.STRtree(shapely.points(F[:, :2])).query(shapely.points(P[:, :2]), predicate='dwithin', distance=.75); c = (np.abs(F[b, 2]-P[a, 2]) < 1) & (~cycle[P[a, 3].astype(int)] | (np.hypot(*(F[b, :2]-P[a, :2]).T) < .45)); [note('stands', i) for i in np.unique(P[a[c], 3])]
    # bicycles that come to an end beside a lane; ways that touch and don't know it
    loose = np.flatnonzero((K == 5) & (end == 5)); first = starts[(starts[:, 3] != 1)]
    for i in loose:
        if i not in into: continue
        r = np.flatnonzero((K != 1) & (np.hypot(*(A['ends'][:, 0, :2]-A['ends'][i, 1, :2]).T) < 3) & (np.hypot(*(A['ends'][:, 1, :2]-A['ends'][i, 0, :2]).T) > 3) & (np.abs(A['h'][A['f'][:-1]]-A['h'][A['f'][i+1]-1]) < 1))          # its own other half is no way on
        if len(r): note('loose', i, f'{len(r)} within 3 m')
    # nobody waits, or drives outside a junction, on ground that a way through a junction crosses; no steps
    lines = shapely.linestrings(A['xy'], indices=np.repeat(np.arange(n), np.diff(A['f']))); follow = lambda i: {r for r in A['next'][A['next0'][i]:A['next0'][i+1]].tolist()}; prior = {j: {i if t == src else (t, i) for t, i in q} for j, q in into.items()}; L = shapely.length(lines)          # the lane before may be another tile's
    kin = [{int(A['left'][i]), int(A['right'][i]), int(A['against'][i]), *A['foe'][A['foe0'][i]:A['foe0'][i+1]].tolist(), *follow(i), *prior.get(i, ())} for i in range(n)]; Q = P[(P[:, 4] > 2.2) & (P[:, 4] < L[P[:, 3].astype(int)]-2.2)]; a, b = shapely.STRtree(lines).query(shapely.points(Q[:, :2]), predicate='dwithin', distance=1.4); i = Q[a, 3].astype(int); pair = {}
    ok = i != b; q = shapely.get_coordinates(shapely.get_point(shapely.shortest_line(shapely.points(Q[a[ok], :2]), lines[b[ok]]), 1)); off_ = np.hypot(*(Q[a[ok], :2]-q).T); o = np.argsort(-off_, kind='stable'); at = dict(zip(zip(i[ok][o].tolist(), b[ok][o].tolist()), zip(q[o].tolist(), Q[a[ok], 2][o].tolist(), off_[o].tolist())))          # the nearest place of each pair
    for (i, j), (q, h, far) in at.items():
        if far > (1.4, 1.15, 1.15 if K[i] == K[j] == 5 else .8)[int(cycle[i])+int(cycle[j])] or j in kin[i] or i in kin[j] or i in pair.get(j, ()) or follow(i) & follow(j) or prior.get(i, set()) & prior.get(j, set()) or any(x < n and int(A['against'][x]) in follow(j) for x in follow(i)): continue
        c = A['xy'][A['f'][j]:A['f'][j+1]]; k = int(np.hypot(*(c-q).T).argmin()); s_ = lines[j].project(shapely.Point(q))
        if s_ < 2.2 or s_ > L[j]-2.2 or abs(np.interp(s_, np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))], A['h'][A['f'][j]:A['f'][j+1]])-h) > 2.5: continue
        if K[i] == K[j] == 5 and np.cos(A['ends'][i, 0, 2]-A['ends'][j, 1, 2]) < -.5 and abs(A['ends'][i, 0, :2]-A['ends'][j, 1, :2]).max() < 6:                                            # the two halves of one path: riders who meet need 1.2 m
            if far < 1.15 and i < j: note('halves', i, f'{far:.2f} m')
            continue
        pair.setdefault(i, set()).add(j); note('across' if 1 not in (K[i], K[j]) or K[i] in (0, 2, 6) or K[j] in (0, 2, 6) else 'touch', i, f'{j} k{K[j]}')
    f = np.diff(A['h']); s = np.hypot(*np.diff(A['xy'], axis=0).T); g = np.flatnonzero((np.abs(f) > .27*s+.06)); lane = np.searchsorted(A['f'], g, 'right')-1; [note('step', i, f'{f[k]:.2f} m within {s[k]:.1f}') for i, k in zip(lane, g) if k+1 < A['f'][i+1]]
    # who waits before a narrow stretch stands clear of who comes out of it
    prior_ = {int(r): i for i in np.flatnonzero(K != 1) for r in A['next'][A['next0'][i]:A['next0'][i+1]] if r < n}
    for i in np.flatnonzero((A['against'] < n) & (K != 1)):
        p, j = prior_.get(int(i)), int(A['against'][i])
        if p is None or A['against'][p] < n: continue
        g = float(np.hypot(*(A['ends'][i, 0, :2]-A['ends'][j, 1, :2])))
        if g < 2.05: note('mouth', i, f'{g:.2f} m')
    # no way for cars leads over the stop line of a light it does not obey
    G_ = shapely.STRtree(lines)
    for i in np.flatnonzero(np.isin(end, [1, 7]) & (K != 1) & ~cycle):
        e_ = A['xy'][A['f'][i+1]-1]; u = e_-A['xy'][max(A['f'][i+1]-2, A['f'][i])]; p = shapely.Point(e_); side = {int(A[k][i]) for k in ('left', 'right', 'against')} | follow(i) | {int(i)}
        for j in G_.query(p, predicate='dwithin', distance=1.2).tolist():
            s = lines[j].project(p)
            if j in side or cycle[j] or not 1.2 < s < L[j]-1.2: continue
            c = shapely.get_coordinates(shapely.line_interpolate_point(lines[j], [s-.6, s+.6])); v = c[1]-c[0]; h = np.interp(s, np.r_[0, np.cumsum(np.hypot(*np.diff(A['xy'][A['f'][j]:A['f'][j+1]], axis=0).T))], A['h'][A['f'][j]:A['f'][j+1]])-A['h'][A['f'][i+1]-1]
            if u@v > .7*np.hypot(*u)*np.hypot(*v) and abs(h) < 2.5: note('light', i, f'{p.distance(lines[j]):.2f} m from way {j}'); break
    # wheels stay off the raised pavement: 0.9 m from the middle of a turn, except where it leads over a sidewalk into a lane or a drive
    from pipeline.life.turns import berth, kerbs
    for i in np.flatnonzero((K == 1) & ~cycle & (A['allow'] != 4)):
        if int(i) in drive or deck[P[:, 3] == i].any(): continue
        c = A['xy'][A['f'][i]:A['f'][i+1]]; r = berth(c, kerbs((*(c.min(0)-2), *(c.max(0)+2))))
        if r < .88: note('kerb', i, f'{r:.2f} m')
    # no car turns on less than 3.4 m
    for i in np.flatnonzero((K == 1) & (A['turn'] != 3) & ~cycle):
        from pipeline.life.turns import bend
        if (r := bend(A['xy'][A['f'][i]:A['f'][i+1]])) < 3.4: note('sharp', i, f'{r:.1f} m')
    L_ = served(near, shapely.box(e, m, e+SRC, m+SRC)); V = np.array([r[3:7] for r in L_], float).reshape(-1, 4)*np.array([r[2] for r in L_])[:, None]; long, on, want, found = V.sum(0) if len(V) else (0, 0, 0, 0); fails = {k: v for k, v in bad.items() if len(v) > LIMIT[k]*n}; lines_ = f'bus lines {on/max(long, 1):.1%}, stops {found/max(want, 1):.1%}' if long or want else 'no bus'; poor = found < .96*want or on < .97*long; few = ', '.join(f'{k} {len(v)}' for k, v in bad.items() if v and k not in fails)
    print(src, f'{n} lanes, {lines_};', f'few enough: {few};' if few else '', 'FAILS '+', '.join(f'{k} {len(v)} (e.g. at {v[0][1]},{v[0][2]} {v[0][3]})' for k, v in fails.items())+(' the bus lines' if poor else '') if fails or poor else 'ok', flush=True)
    if say: [print('  ', k, *x, f'k{K[x[0]]}', 'cycle' if cycle[x[0]] else '') for k, v in bad.items() for x in v]
    if say: [print('   bus', *r) for r in L_ if r[4] < .97*r[3] or r[6] < r[5]]
    return not (fails or poor)
if __name__ == '__main__' and '--region' in sys.argv: sys.exit(0 if whole() else 1)
if __name__ == '__main__': a = [s for s in sys.argv[1:] if s[0] != '-']; sys.exit(0 if all([check(s, '--all' in sys.argv) for s in a]) else 1)
