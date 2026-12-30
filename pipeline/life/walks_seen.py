"""What somebody who looks at the city sees: who is on a DRAWN roadway, and why. Reads what `node viewer/tools/life.mjs --dump F.f32` wrote, asks the drawn ground (streets/ways.py, the decks of bridges.pack, the painted crosswalks), never the walkways' own books.
usage: python -m pipeline.life.walks_seen F-E_N_HOUR.f32 ... [--walks FOLDER] [--list N]          FOLDER: the walks tiles the run used, if not the published ones
One line a place: people about; per 1,000 of them on a street (asphalt between kerbs, or the roadway of a deck) and not on a crossing; along a back lane, a service road or an aisle of a car park (not over its mouth); with a foot over the kerb; on a crossing, and on which; then the causes of the first."""
import json, pickle, sys, numpy as np, shapely
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from pipeline.bridges.edges import reach
from pipeline.common.grid import SRC, WORK, parse
from pipeline.common.ground import Ground
from pipeline.life import table
from pipeline.life.painted import painted
from pipeline.life.walks_ground import maps, pieces
from pipeline.life.walks_net import CROSSING
from pipeline.streets.ways import centre_lines, junctions, of
KEEP, DOG = WORK/'life/walks/drawn', 5
KINDS = 'sidewalk path trail crossing square stairs seawall beach pier platform'.split()
class Drawn:
    """The drawn roadways of one tile."""
    def __init__(s, src):
        s.src = src; W = of(src); load, r = maps(src); L = centre_lines(r); s.street = pieces(W.closed); s.edge = shapely.get_parts(shapely.boundary(W.closed)); s.lane = pieces([W.lanes, W.service]); s.drive = r.geometry.values[r.kind.isin(['lane', 'service']).to_numpy()]; s.walk = pieces([W.walk, W.side]); s.cross = np.array(painted(src)['cross'], object)
        s.line = np.array([l.g for l in L], object); s.cls = [l.cls for l in L]; J = junctions(L); s.corner = np.array([q.coords[0] for q, _, _ in J]).reshape(-1, 2); s.marks = np.array([p['g'] for p in painted(src)['lines'] if len(p['at']) or not p['quiet']], object)
        inf = load('osm_infrastructure'); s.lot = pieces(list(inf.geometry[inf['class'].eq('parking')].values)); f = WORK/'G9'/f'{src}.pkl'; s.deck = [(shapely.LineString(o['p']+np.array(parse(src))), o['p']+np.array(parse(src)), o['n'], np.maximum(reach(o, 1), reach(o, -1)), o['xs'] if o.get('xs') is not None else [0.], o['zs'] if o.get('xs') is not None else np.asarray(o['z'])[None]) for o in (pickle.load(open(f, 'rb')) if f.exists() else []) if o['marked'] and o['width'] > 6 and o['cls'] not in ('rail', 'footway', 'path', 'pedestrian', 'steps', 'cycleway')]
    def ready(s): s.T = {k: shapely.STRtree(getattr(s, k)) for k in ('street', 'edge', 'lane', 'walk', 'cross', 'line', 'marks', 'lot', 'drive')}; s.G = Ground(s.src); return s
    def on(s, what, p, far=0.):
        out = np.zeros(len(p), bool); q = shapely.points(p); out[(s.T[what].query(q, predicate='dwithin', distance=far) if far else s.T[what].query(q, predicate='intersects'))[0]] = True; return out
    def along(s, p, v, far=6.):
        """Do they go along a lane or service road, not over it?"""
        out = np.zeros(len(p), bool); i, j = s.T['drive'].query_nearest(shapely.points(p), max_distance=far, all_matches=False) if len(p) and len(s.drive) else np.zeros((2, 0), int); g = s.drive[j]; a = shapely.line_locate_point(g, shapely.points(p[i])); at = lambda d: shapely.get_coordinates(shapely.line_interpolate_point(g, np.maximum(d, 0))); t = at(a+1)-at(a-1); out[i] = np.abs((t*v[i]).sum(1)) > .8*np.hypot(*t.T)*np.hypot(*v[i].T); return out
    def deep(s, p): return s.T['edge'].query_nearest(shapely.points(p), return_distance=True, all_matches=False)[1] if len(p) and len(s.edge) else np.full(len(p), 9.)
    def decks(s, p, z):
        """On the roadway of a bridge: not on its raised strip, not at its edge."""
        out = np.zeros(len(p), bool); q = shapely.points(p)
        for l, c, n, hw, xs, zs in s.deck:
            k = np.flatnonzero(shapely.dwithin(q, l, hw.max()-.4))
            if len(k): x = shapely.line_locate_point(l, q[k]); i = np.hypot(*(p[k][:, None]-c[None]).transpose(2, 0, 1)).argmin(1); o = ((p[k]-c[i])*n[i]).sum(1); e = z[k]-np.array([np.interp(a, xs, zs[:, b]) for a, b in zip(o, i)]); out[k[(np.abs(o) < hw[i]-.4) & (np.abs(e) < 1.) & (e < .09) & (x > .5) & (x < l.length-.5)]] = True
        return out
@lru_cache(12)
def drawn(src):
    f = KEEP/f'{src}.pkl'; w = WORK/'ways'/f'{src}.parquet'; g = WORK/'G9'/f'{src}.pkl'
    if not f.exists() or any(q.exists() and q.stat().st_mtime > f.stat().st_mtime for q in (w, g, Path(__file__))): KEEP.mkdir(exist_ok=True); f.write_bytes(pickle.dumps(Drawn(src)))
    return pickle.loads(f.read_bytes()).ready()
def tiles(folder, src):
    """The walks table, from another folder if asked."""
    if folder is None: return table.read('walks', src)
    old = table.OUT
    try: table.OUT = Path(folder); return table.read('walks', src)
    finally: table.OUT = old
def crossings(D, T, src):
    """What each crossing of a tile is, by what is drawn: signal | painted | corner (plain, square, by a junction of small streets) | the bad ones: wide (over marked lanes, nothing painted), slant, middle (between junctions), mouth (of a lane)."""
    e, n = parse(src); f = T['first'].astype(int); P = T['xz']*[.05, -.05]+[e+SRC/2, n+SRC/2]; out = {}; k = np.flatnonzero(T['kind'] == CROSSING); a, b = P[f[k]], P[f[k+1]-1]; m = (a+b)/2; v = b-a; L = np.hypot(*v.T); v = v/np.maximum(L, 1e-6)[:, None]
    if not len(k): return out
    paint = D.on('cross', m, 1.2); real = D.on('street', m); near = np.hypot(*(m[:, None]-D.corner[None]).transpose(2, 0, 1)).min(1) if len(D.corner) else np.full(len(k), 99.); i, j = D.T['line'].query_nearest(shapely.points(m), max_distance=20, all_matches=False); along = np.zeros(len(k)); l = D.line[j]; at = shapely.line_locate_point(l, shapely.points(m[i])); t = shapely.get_coordinates(shapely.line_interpolate_point(l, at+1))-shapely.get_coordinates(shapely.line_interpolate_point(l, np.maximum(at-1, 0))); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; along[i] = np.abs((t*v[i]).sum(1)); marked = D.on('marks', m, 6.); mouth = T['mouth'][k] > 0
    for q, r in enumerate(k): out[int(r)] = 'signal' if T['guard'][r] == 1 else 'painted' if paint[q] else 'mouth' if mouth[q] and not real[q] else 'slant' if along[q] > .5 and L[q] > 4 else 'middle' if near[q] > 24 else 'wide' if marked[q] else 'corner'
    return out
def look(f, folder=None, many=0):
    h = json.loads(Path(f).with_suffix('.json').read_text()); R = np.fromfile(f, 'f4').reshape(-1, h['wide']).astype(float); t, x, y, z, slot, what, mode, why, act, tile, row, kind, u, o, hold, v = R.T; P = np.c_[x+h['e'], y+h['n']]; R = None; own = [f'{int(a)}_{int(b)}' for a, b in np.floor(P/SRC).astype(int)*SRC]; own = np.array(own); N = len(P)
    street, lane, lot, deck, mark = (np.zeros(N, bool) for _ in range(5)); go = np.zeros((N, 2)); o_ = np.lexsort([t, slot]); q = o_[1:][(slot[o_[1:]] == slot[o_[:-1]]) & (np.diff(t[o_]) < 5)]; b = o_[:-1][(slot[o_[1:]] == slot[o_[:-1]]) & (np.diff(t[o_]) < 5)]; go[q] = P[q]-P[b]; go[b] = np.where((np.hypot(*go[b].T) == 0)[:, None], P[q]-P[b], go[b]); far = np.hypot(*go.T) > 15; go[far] = 0; foot = np.zeros(N, bool); deep = np.zeros(N); sort = np.full(N, '', object); road = np.zeros(N, bool)
    for s in np.unique(own):
        k = np.flatnonzero(own == s)
        if not (WORK/'ways'/f'{s}.parquet').exists(): continue
        D = drawn(s); p = P[k]; g = np.abs(z[k]-D.G(p)) < 1.2; street[k] = D.on('street', p) & g; q = np.flatnonzero(street[k]); deep[k[q]] = D.deep(p[q]); lane[k] = D.on('lane', p) & g & ~street[k]; q = np.flatnonzero(lane[k]); lane[k[q]] = D.along(p[q], go[k[q]]) | (np.hypot(*go[k[q]].T) < .1); foot[k] = D.on('street', p, .22) & g; lot[k] = D.on('lot', p) & g; mark[k] = D.on('marks', p, 9.); deck[k] = D.decks(p, z[k]) & ~g
    X = {}; lines, kinds = [], []
    for i, s in enumerate(h['tiles']):
        T = tiles(folder, s)
        if not T: continue
        k = np.flatnonzero(tile == i); X[i] = crossings(drawn(s), T, s); r = row[k].astype(int); road[k] = T['road'][r] > 0
        c = k[kind[k] == CROSSING]; sort[c] = [X[i].get(int(q), 'island') for q in row[c]]; e, n = parse(s); Q = T['xz']*[.05, -.05]+[e+SRC/2, n+SRC/2]; F = T['first'].astype(int); lines += [shapely.LineString(Q[F[q]:F[q+1]]) for q, v in X[i].items() if v != 'mouth']; kinds += [v for v in X[i].values() if v != 'mouth']
    dog = what == DOG; walks = (mode == 1) | dog; cross = walks & (kind == CROSSING); fine = ~dog; k = np.flatnonzero((street | deck) & ~cross & walks); q, j = shapely.STRtree(lines).query_nearest(shapely.points(P[k]), max_distance=1.6, all_matches=False); cross[k[q]] = True; sort[k[q]] = np.array(kinds, object)[j]          # who steps on or off it beside its line is on it still
    # a body is half a metre wide: who treads the last .1 m has a foot on the kerb
    bus = (mode == 2) & np.isin(why, (2, 4)) & street & (deep < 2.5); out = (street & (deep > .1) | deck) & ~cross & ~bus          # who gets on or off a bus steps over the kerb
    foot &= ~cross & ~out & ~bus; bad = cross & (street | deck) & np.isin(sort, ('slant', 'middle', 'wide')); why_ = np.full(N, '', object)
    why_[lane & ~cross] = 'lane'
    for name, m in (('leg to a door or seat', mode == 2), ('stands or sits there', mode == 3), ('waits at the kerb', walks & (hold > 0)), ('way along the edge', walks & road & (hold == 0)), ('way on a deck', walks & deck), ('mouth or walkway on the road', walks & ~road & (hold == 0) & ~deck)): why_[out & m] = name
    n = max(int(fine.sum()), 1); per = lambda m: 1000*(m & fine).sum()/n; steps = len(np.unique(t)); res = dict(place=Path(f).stem, people=round(n/steps), street=per(out), marked=per(out & (mark | deck)), lane=per(lane & ~cross), lot=per(lane & ~cross & lot), foot=per(foot), crossing=per(cross & street), bad=per(bad), dogs=1000*(out & dog).sum()/max(dog.sum(), 1))
    c = Counter(sort[cross & street & fine]); res['sorts'] = {k: round(1000*w/n, 1) for k, w in c.most_common()}; c = Counter(why_[out & fine]); res['why'] = {k: round(1000*w/n, 1) for k, w in c.most_common()}; res['slow'] = round(float((v[cross & street & fine & (hold == 0)] < .5).mean()*100), 1) if (cross & street & fine).any() else 0.
    if many:
        for name, m in (('street', out & fine), ('bad crossing', bad & fine), ('lane', lane & ~cross & fine)):
            c = defaultdict(list)
            for i in np.flatnonzero(m): c[tile[i], row[i], why_[i] or sort[i]].append(i)
            res[name+' at'] = [f"{len(i)} x {P[i].mean(0)[0]:.0f},{P[i].mean(0)[1]:.0f} {w} {KINDS[int(kind[i[0]])] if kind[i[0]] >= 0 else ''} {h['tiles'][int(a)] if a >= 0 else ''} row {int(b)}" for (a, b, w), i in sorted(c.items(), key=lambda q: -len(q[1]))[:many]]
    return res
if __name__ == '__main__':
    from pipeline.life.walks_seen import look                        # so that what is kept can be read by others
    a = sys.argv[1:]; opt = lambda k, d=None: a[a.index(k)+1] if k in a else d; many = int(opt('--list', 0)); F = [q for q in a if q.endswith('.f32')]
    for f in F:
        r = look(f, opt('--walks'), many); print(f"{r['place']}: {r['people']} people; per 1000: street {r['street']:.1f} (marked {r['marked']:.1f}), lane {r['lane']:.1f} (car park {r['lot']:.1f}), foot over the kerb {r['foot']:.1f}, crossing {r['crossing']:.1f}, of it bad {r['bad']:.1f} {r['sorts']}, slow {r['slow']} %; dogs {r['dogs']:.0f}; why {r['why']}", flush=True)
        for k in ('street at', 'bad crossing at', 'lane at'):
            if k in r: print('  '+k+': '+'\n     '.join(r[k]))
