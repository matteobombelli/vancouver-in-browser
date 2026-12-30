"""Raised decks, footbridges, guideways and railway track -> one GLB per 500 m leaf. usage: python -m pipeline.bridges.pack SRC [--decks | --lines]
The lines between the lanes (life/deck_lines.py) go on where the road goes on, so they need the decks (data/work/G9) and streets of the tiles around. For many tiles it is therefore done in two halves, as pipeline/follow.py does:
--decks fits the decks and keeps them, for all tiles; then --lines paints and publishes. Without either it does both, with what is there of the tiles around."""
import os, sys, json, time, pickle, numpy as np, shapely
from pipeline.bridges.seams import ease
from shapely import Point
from scipy.ndimage import binary_closing, map_coordinates
from pipeline.common.grid import WORK, SRC, LEAF, parse, leaves, corner
from pipeline.common import tiles
from pipeline.common.cuts import marked, places
from pipeline.common.ground import lids, PAD
from pipeline.common.landmarks import all as landmarks
from pipeline.bridges.decks import Scene, decks, frame, FOOT, owned
from pipeline.bridges.edges import NOBODY, WALL, beside, land, reach, road as kerbs, runs, sides
from pipeline.bridges.over import carried, slab
from pipeline.bridges.posts import posts
from pipeline.streets.pack import highway, vectors

def rgb(r, g, b): return tuple((np.array([r, g, b])/255)**2.2*255)        # vertex colours are linear in glTF
BALLAST = rgb(92, 79, 69)
ASPHALT, CONCRETE, PARAPET, FASCIA, UNDER, PIER = rgb(108, 108, 108), rgb(172, 169, 160), rgb(184, 181, 172), rgb(146, 142, 132), rgb(100, 97, 90), rgb(150, 146, 136)
WHITE, YELLOW, GLASS, ROOF, RAIL, SLEEPER, STEEL = rgb(222, 222, 216), rgb(214, 170, 44), rgb(62, 82, 96), rgb(160, 160, 156), rgb(92, 80, 72), rgb(78, 66, 54), rgb(118, 126, 122)

def few(V, d, tol=.012, most=24.):
    """Stations that are enough to draw a deck: between two of them every column of V runs straight to within `tol`."""
    keep, todo = {0, len(d)-1}, [(0, len(d)-1)]
    while todo:
        i, j = todo.pop()
        if j-i < 2: continue
        f = ((d[i+1:j]-d[i])/max(d[j]-d[i], 1e-9))[:, None]; e = np.abs(V[i+1:j]-V[i]-(V[j]-V[i])*f).max(1); k = int(e.argmax())
        if e[k] > tol or d[j]-d[i] > most: k = i+1+k if e[k] > tol else (i+j)//2; keep.add(k); todo += [(i, k), (k, j)]
    return np.array(sorted(keep))

def steels(): return [STEEL]+[rgb(*l['rail']) for l in landmarks() if 'rail' in l]
class Mesh:
    def __init__(s): s.Q, s.C, s.K = [], [], None          # K: the stations of the deck at hand that few() leaves
    def quads(s, a, b, c, d, col):
        """(n, 3) corners as (x, y, height), counter-clockwise seen from the visible side."""
        if len(a): s.Q.append(np.stack([a, b, c, d], 1)); s.C.append(np.tile(col, (len(a), 1)))
    def band(s, A, B, col, keep=None, every=False):
        """Strip between two polylines; faces up when A is to the right of B. every: a piece for each station, for repaint() to take out."""
        k = np.ones(len(A)-1, bool) if keep is None else keep
        if every or s.K is None or s.K[-1] != len(A)-1: s.quads(A[:-1][k], A[1:][k], B[1:][k], B[:-1][k], col); return
        i = np.union1d(s.K, np.flatnonzero(np.diff(k.astype(int)))+1); i, j = i[:-1], i[1:]; g = k[i]; i, j = i[g], j[g]; s.quads(A[i], A[j], B[j], B[i], col)
    def box(s, c, t, n, hu, hv, z0, z1, col, top=True):
        Q = [c+t*a*hu+n*b*hv for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; at = lambda q, z: np.array([[*q, z]])
        for p, q in zip(Q, Q[1:]+Q[:1]): s.quads(at(p, z0), at(q, z0), at(q, z1), at(p, z1), col)
        if top: s.quads(*[at(q, z1) for q in Q], col)

def joins(o, D):
    """Other decks that lie on this one at its height (a ramp that joins, a path over the ramp): -> on(off), True for each piece whose line `off` m beside the middle lies on such a deck, where the edge stays open: parapets stood across the
    ramps of Granville Bridge. A path along a bridge does not open the bridge's parapet, one that crosses it does. And -> even(off): the surface there. Every deck is level from side to side, the real ones lean, so they
    met with a step of up to 0.3 m: where road decks overlap each counts the more the farther inside its own edge a point lies, so both have the same height there and each ends at the other's."""
    p, t, n, z = o['p'], o['t'], o['n'], o['z']; foot = o['cls'] in FOOT; most = max(reach(o, 1).max(), reach(o, -1).max()); me = o['line'].buffer(most+.5); hit = []; inside = lambda a: np.maximum(a, 0)+.12
    for q in D:
        if q is not o and q['cls'] != 'rail' and not q['enclosed'] and q['width'] >= 1.5 and me.distance(q['line']) <= max(reach(q, 1).max(), reach(q, -1).max()): hit.append((q, reach(q, 1), reach(q, -1)))
    def met(off):
        P = p+n*np.broadcast_to(off, len(p))[:, None]
        for q, L, R in hit:
            y, k, by = beside(q, P); r = np.minimum(L[k]-y, y+R[k])          # how far inside its edge
            if not (by & (r > 0)).any(): continue
            h = np.interp(q['d'][k]+((P-q['p'][k])*q['t'][k]).sum(1), q['d'], q['z']); yield q, r, (by & (r > 0))*np.clip((1.2-np.abs(z-h))/.5, 0, 1), h, k      # 1 = same deck; it fades where the two part in height
    def on(off):
        m = np.zeros(len(p), bool)
        for q, r, c, h, k in met(off):
            c = (c > .4) & (r > .4)
            if q['cls'] in FOOT and not foot: c &= np.abs(t[:, 0]*q['t'][k, 1]-t[:, 1]*q['t'][k, 0]) > .5
            m |= c
        return m[1:] | m[:-1]
    def even(off):
        if foot: return z
        off = np.broadcast_to(off, len(p)); w = inside(np.where(off > 0, reach(o, 1)-off, reach(o, -1)+off)); v = w*z
        for q, r, c, h, k in met(off):
            if q['cls'] not in FOOT: u = c*inside(r); w = w+u; v = v+u*h
        return v/w
    return on, even

def top_of(foot): return CONCRETE if foot else ASPHALT
def drawn(S, q): return np.maximum(S.terrain(q), S.G.land(q+[S.e0, S.n0]))          # the ground stands up to 10 cm above the level that sidewalks are lifted from
def tip(S, o, k):
    """How the street at a deck's end lies above or below the deck's level there: metres to the left of its middle, height. Not steeper than 1 in 5: beside the street a bank may begin."""
    x = np.arange(-24, 24.1, .5); v = drawn(S, o['p'][k]+o['n'][k]*x[:, None])+.025-o['z'][k]; m = len(x)//2; v[m] = np.clip(v[m], -.5, .5)
    for i in range(m+1, len(x)): v[i] = np.clip(v[i], v[i-1]-.1, v[i-1]+.1); j = 2*m-i; v[j] = np.clip(v[j], v[j+1]-.1, v[j+1]+.1)
    return x, v

def build(M, S, o):
    """One deck: surface, kerbs, parapets, sides, underside, supports."""
    p, t, n, z, gz, d = o['p'], o['t'], o['n'], o['z'], o['gz'], o['d']; hw = o['width']/2; cls = o['cls']; foot = cls in FOOT
    spot = lambda off: p+n*np.broadcast_to(off, len(p))[:, None]; at = lambda off, h: np.c_[spot(off), h]
    drop_of = lambda off: z-S.terrain(spot(off)); L, R = reach(o, 1), reach(o, -1)
    drop = np.maximum(drop_of(0), np.maximum(drop_of(-R), drop_of(L)))
    if o['enclosed']: return enclosed(M, S, o)
    x0, x1 = (-hw, hw) if cls == 'rail' or foot else (-max(hw, R.max()), max(hw, L.max())); xs = np.linspace(x0, x1, int(np.ceil((x1-x0)/(3 if foot or cls == 'rail' else 2)))+1); tips = [k for k, e in zip((0, -1), o['ends']) if e == 'ground']
    lean = [(k, tip(S, o, k), np.clip((14-np.abs(d-d[k]))/11.5, 0, 1)) for k in tips]          # where it meets the ground the surface leans as the street does there, 14 m before that not at all
    on, even = joins(o, S.decks) if cls != 'rail' else (lambda off: np.zeros(len(p)-1, bool), lambda off: z)
    lift = np.zeros((len(d), len(xs)))
    def Zs(off):      # and lies on ground that comes up to it (a ramp beside it that common/ramps.py filled in): grass grew across Cambie Street. Never down a bank: the deck of Hastings Street had a hole there
        off = np.broadcast_to(off, len(p)); g = drawn(S, spot(off))+.025; h = even(off)
        for k, (x, v), w in lean: h = h+w*w*(3-2*w)*np.interp(off, x, v)
        if cls == 'rail': return h
        for k, *_ in lean: h = np.where((np.abs(d-d[k]) < 2.2) & (np.abs(g-h) < .6), g, h)
        h = np.where((g > h) & (g < h+.8), g, h); j = np.clip(np.searchsorted(xs, off, 'right')-1, 0, len(xs)-2); f = np.clip((off-xs[j])/(xs[1]-xs[0]), 0, 1); i = np.arange(len(p)); return h+lift[i, j]*(1-f)+lift[i, j+1]*f
    least = np.minimum(drop_of(0), np.minimum(drop_of(-R), drop_of(L)))          # one edge may hang high over the street while the other lies on the bank
    if cls != 'rail' and (least < 2).any():      # between two stations too no ground comes through
        a = np.array([.25, .5, .75, 1.]); X = (xs[:-1, None]+(xs[1]-xs[0])*a).ravel()-(xs[1]-xs[0])/8; I = np.flatnonzero((least[1:] < 2) | (least[:-1] < 2)); H = np.array([Zs(x) for x in xs]).T; h = np.array([np.interp(X, xs, r) for r in H]); f = a-.125
        P = p[I][:, None]*(1-f[:, None])+p[I+1][:, None]*f[:, None]; N = n[I][:, None]*(1-f[:, None])+n[I+1][:, None]*f[:, None]; g = drawn(S, (P[:, :, None]+N[:, :, None]*X[:, None]).reshape(-1, 2)).reshape(len(I), 4, len(X)); over = g+.012-(h[I][:, None]*(1-f[:, None])+h[I+1][:, None]*f[:, None])
        over = np.where((over > 0) & (over < .8) & (X < L[I][:, None, None]) & (X > -R[I][:, None, None]), over, 0).max(1).reshape(len(I), len(xs)-1, 4).max(2)
        for u in (0, 1):
            for v in (0, 1): np.maximum.at(lift, (I[:, None]+u, np.arange(len(xs)-1)+v), over)
        for k, *_ in lean: lift[k] = np.minimum(lift[k], .015)          # no step at the end
    E = [at(q := np.clip(x, -R, L), Zs(q)) for x in xs]; o['xs'], o['zs'] = xs, np.array([Zs(x) for x in xs], 'f4')      # the surface as it is drawn, for the lanes
    low_ = z-np.minimum(1., np.maximum(drop, 0)); M.K = few(np.c_[p, z, low_, np.array([e[:, 2] for e in E]).T, L, R, *(np.nan_to_num(o['side'][s][a]) for s in (1, -1) if 'side' in o for a in ('kerb', 'seam') if a in o['side'][s])], d)
    for k in tips if cls != 'rail' else ():      # its front edge goes into the ground
        q = np.array([e[k] for e in E]); a, b = q[:-1], q[1:]; dn = np.array([0, 0, .3]); M.quads(*((a-dn, b-dn, b, a) if k else (b-dn, a-dn, a, b)), top_of(foot))
    top = top_of(foot); free = ~(on(-hw) & on(hw)) if foot else None      # a path is not drawn on a road's deck
    for a, b in zip(E[:-1], E[1:]): M.band(a, b, top if cls != 'rail' else CONCRETE, free)

    mid = lambda a: (a[1:]+a[:-1])/2
    close = lambda a: a | binary_closing(np.pad(a, 12), iterations=8)[12:-12]      # no 30 m hole in a parapet where the ground humps up
    raised = close(mid(drop) > 1.0); solid = close(mid(drop) > .25)
    road = not foot and cls != 'rail'; steel = next((c for g, c in S.paint if road and shapely.intersection(o['line'], g.buffer(12)).length > 60), STEEL)
    if road:
        kl, kr = kerbs(o)
        for side, own in ((-1, kr), (1, kl)):
            K = o['side'][side]['kerb'] if 'side' in o else np.full(len(p), np.nan); has = np.isfinite(K)
            if has.any():      # sidewalk: a kerb face and a slab 0.15 m up, from end to end; edges.py says where
                i, e = side*np.where(has, K, own), side*((L if side > 0 else R)-WALL); A, B, F = at(i, Zs(i)+.15), at(e, Zs(e)+.15), at(i, Zs(i)); up = has[1:] & has[:-1] & ~on((i+e)/2) & ~on(e)
                if side > 0: M.band(A, B, CONCRETE, up); M.band(F, A, PARAPET, up)
                else: M.band(B, A, CONCRETE, up); M.band(A, F, PARAPET, up)
                for a, b in runs(up):      # its two ends
                    for k, turn in ((a, side < 0), (b+1, side > 0)): q = [A[[k]]-[0, 0, .15], B[[k]]-[0, 0, .15], B[[k]], A[[k]]]; M.quads(*(q if turn else q[::-1]), PARAPET)
            x = side*(own-.25); M.band(at(x-.07, Zs(x)+.02), at(x+.07, Zs(x)+.02), WHITE, ~on(x), True)
        if hw > 3.5:
            a, b = np.where(o['more'] > 0, o['more']+3, -1) if 'more' in o and (o.get('half') or cls in NOBODY) else (-1, -1); two = (mid(d) > a) & (mid(d) < d[-1]-b)          # on the metres added to a one-way road the painter of the lanes knows nothing
            for x in (-.12, .12): x = (kl-kr)/2+x; M.band(at(x-.06, Zs(x)+.02), at(x+.06, Zs(x)+.02), YELLOW, two, True)
    thick = 1.9 if cls == 'rail' else .7 if foot else float(np.clip(hw*.22, 1.0, 1.5))
    low = o['low'] = z-np.minimum(thick, np.maximum(drop, 0)+.3)
    for side in (-1, 1):
        e = side*(L if side > 0 else R); A, B = at(e, low), at(e, Zs(e))
        if cls == 'rail':                                 # box girder: a thin edge, then a side that slopes in to a narrow foot
            X, Y = at(e, np.maximum(z-.3, low)), at(side*1.15, low); [M.band(*((Q, P) if side > 0 else (P, Q)), col, solid) for P, Q, col in ((X, B, FASCIA), (Y, X, UNDER))]
        elif side > 0: M.band(B, A, FASCIA, solid)          # faces out to the left
        else: M.band(A, B, FASCIA, solid)
        wall = .2 if foot else WALL; top_ = Zs(e) if road else z; up = raised & ~on(e); fall = np.ones(len(p))
        for a, b in runs(up) if road else ():      # where the road comes to the ground its parapets run down to a low end
            for k, j in ((0, a), (-1, b+1)): fall = np.minimum(fall, np.interp(np.abs(d-d[j]), [0, 6], [.45, 1])) if k in tips and abs(d[j]-d[k]) < 20 else fall
        if 'side' in o: o['side'][side].update(z=top_, wall=np.r_[up, up[-1:]])          # for what stands there
        def bar(a, b, thick, col, off=0., keep=up, cap=True):      # a wall or a rail along the edge, from a to b above the deck: outside, inside, top
            q = e-side*off; b, a = b*fall, a*fall; o1, i1, o0, i0 = at(q, top_+b), at(q-side*thick, top_+b), at(q, top_+a), at(q-side*thick, top_+a)
            if side > 0: M.band(o1, o0, col, keep); M.band(i0, i1, col, keep); cap and M.band(i1, o1, col, keep)
            else: M.band(o0, o1, col, keep); M.band(i1, i0, col, keep); cap and M.band(o1, i1, col, keep)
        if 'side' in o and 'seam' in o['side'][side]:          # half of the barrier between this half of the road and the other
            g = o['side'][side]['seam']; has = np.isfinite(g[1:]) & np.isfinite(g[:-1]) & (np.abs(np.diff(g)) < .5); g = side*np.where(np.isfinite(g), g, L if side > 0 else R); i1, i0, m1 = at(g-side*.2, Zs(g)+.8), at(g-side*.3, Zs(g)), at(g, Zs(g)+.8)
            if side > 0: M.band(i0, i1, PARAPET, has); M.band(i1, m1, PARAPET, has)
            else: M.band(i1, i0, PARAPET, has); M.band(m1, i1, PARAPET, has)
        rails = np.zeros(len(p)-1, bool) if not road or 'side' not in o else np.isfinite(o['side'][side]['kerb'][1:]) & np.isfinite(o['side'][side]['kerb'][:-1]) & up
        bar(0, .8 if cls == 'rail' else 1.0, wall, PARAPET, keep=up & ~rails)
        if rails.any():      # beside a sidewalk: a low wall with a steel railing on it
            bar(0, .6, wall, PARAPET, keep=rails); bar(1.14, 1.22, .08, steel, .1, rails); bar(.86, .91, .04, steel, .12, rails, False); k = np.flatnonzero((np.r_[rails, False] | np.r_[False, rails]) & (np.arange(len(p)) % 2 == 0)); q = spot(e-side*.14)[k]; u = t[k]*.04
            for w in (1, -1): M.quads(*(np.c_[q+u*s*w*side, top_[k]+h*fall[k]] for s, h in ((1, .6), (-1, .6), (-1, 1.15), (1, 1.15))), steel)
    M.band(at(1.15 if cls == 'rail' else L, low), at(-1.15 if cls == 'rail' else -R, low), UNDER, solid)
    caps(M, o, at, low, z, L, R, solid)
    if cls == 'rail':
        for side in (-.72, .72): rail(M, at(side, z+.02))
    M.K = None; supports(M, S, o, low, hw)
    if foot: towers(M, S, o, hw)

def towers(M, S, o, hw):
    """A footbridge that stops in the air goes down by stairs or a lift: a plain tower under its end."""
    for k, end in ((0, o['ends'][0]), (-1, o['ends'][1])):
        q = o['p'][k]; g = float(S.terrain(q[None])[0])
        if end != 'open' or o['z'][k]-g < 2.5 or S.below.distance(shapely.Point(q)) < 2: continue
        M.box(q, o['t'][k], o['n'][k], 1.6, max(hw, 1.6), g-(7 if S.wet(q[None])[0] else .6), o['z'][k]-.02, FASCIA)

def caps(M, o, at, low, z, L, R, solid):
    """Close the cut ends of a deck that stops in the air."""
    for k, sgn, end in ((0, -1, o['ends'][0]), (-1, 1, o['ends'][1])):
        if end == 'ground' or not solid[k]: continue
        a, b = at(-R, low)[[k]], at(L, low)[[k]]; c, d = at(L, z)[[k]], at(-R, z)[[k]]
        if sgn > 0: M.quads(a, b, c, d, FASCIA)
        else: M.quads(b, a, d, c, FASCIA)

def supports(M, S, o, low, hw):
    """Columns every ~28 m, slid along the deck until they stand clear of roads, tracks and buildings."""
    d, p, t, n = o['d'], o['p'], o['t'], o['n']; L = d[-1]; o['piers'] = []; r = .35 if o['cls'] in FOOT else .7
    clear = lambda g: np.interp(g, d, low)-np.interp(g, d, S.terrain(p)) > 2.0
    last = 0.
    while L-last > 25:
        g = None
        for want in sorted(np.arange(last+12, min(last+45, L-4), 1.), key=lambda g: abs(g-last-28)):
            c = np.array([np.interp(want, d, p[:, 0]), np.interp(want, d, p[:, 1])]); k = min(np.searchsorted(d, want), len(d)-1)
            off = [0.] if hw < 6 else [-hw*.5, hw*.5]
            spots = [c+n[k]*x for x in off]
            if not clear(want) or S.span.distance(Point(c)) < 25: continue
            if all(S.below.distance(shapely.Point(q)) > r+.5 and not shapely.contains_xy(S.fp, *q) for q in spots): g = want; break
        if g is None: last += 6; continue
        for q in spots:
            z0 = float(S.terrain(q[None])[0])-(7 if S.wet(q[None])[0] else .6); M.box(q, t[k], n[k], r, r, z0, float(np.interp(g, d, low))+.05, PIER, False); o['piers'].append((q, r))
        M.box(c, t[k], n[k], r*1.1, hw*.9, float(np.interp(g, d, low))-.6, float(np.interp(g, d, low))+.02, PIER)         # cross head
        M.quads(*[np.array([[*(c+t[k]*a*r*1.1+n[k]*b*hw*.9), np.interp(g, d, low)-.6]]) for a, b in ((-1, -1), (-1, 1), (1, 1), (1, -1))], UNDER)
        last = g

def enclosed(M, S, o):
    """A roofed walkway: the scan sees its roof; floor 4 m under it, glazed walls."""
    p, n, z = o['p'], o['n'], o['z']; hw = o['width']/2; at = lambda off, h: np.c_[p+n*off, h]
    floor = np.maximum(z-4., S.terrain(p)+.1)
    M.band(at(-hw-.3, z), at(hw+.3, z), ROOF)
    for side in (-1, 1):
        for a, b, col, w in ((-.55, 0, FASCIA, hw+.3), (-1.3, -.55, GLASS, hw), (-2.9, -1.3, GLASS, hw), (-4., -2.9, CONCRETE, hw)):
            A, B = at(side*w, np.maximum(z+a, floor)), at(side*w, np.maximum(z+b, floor))
            if side > 0: M.band(B, A, col)
            else: M.band(A, B, col)
        for k in range(1, len(p)-1, 2):      # mullions
            M.box(p[k]+n[k]*side*hw, o['t'][k], n[k], .09, .08, max(z[k]-2.9, floor[k]), z[k]-.55, PARAPET, False)
    M.band(at(hw, floor), at(-hw, floor), UNDER)
    for k, sgn in ((0, -1), (-1, 1)):
        a, b = at(-hw, floor)[[k]], at(hw, floor)[[k]]; c, d = at(hw, z)[[k]], at(-hw, z)[[k]]
        M.quads(*((a, b, c, d) if sgn > 0 else (b, a, d, c)), FASCIA)
    supports(M, S, o, floor, hw)
    towers(M, S, o, hw)

def rail(M, A):
    """A thin rail along a polyline of (x, y, railhead foot): head and two sides."""
    t = np.gradient(A[:, :2], axis=0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; n = np.c_[-t[:, 1], t[:, 0], np.zeros(len(A))]*.04; up = np.array([0, 0, .17])
    M.band(A-n+up, A+n+up, RAIL); M.band(A-n, A-n+up, RAIL); M.band(A+n+up, A+n, RAIL)

def track(M, S, lines, raised):
    """Ballast is already in the ground paint: two rails and sleepers on the terrain."""
    done = shapely.Polygon()
    for line in sorted(lines, key=lambda g: -g.length):
        for part in shapely.get_parts(line.difference(done.union(raised))):
            if part.geom_type != 'LineString' or part.length < 2: continue
            _, p, _, n = frame(part.simplify(.05), 5.); z = lambda q: S.terrain(q)+.04
            for side in (-.75, .75): q = p+n*side; rail(M, np.c_[q, z(q)])
            _, p, t, n = frame(part, .65); h = z(p)+.03
            c = lambda a, b: np.c_[p+t*a+n*b, h]; M.quads(c(-.13, -1.25), c(.13, -1.25), c(.13, 1.25), c(-.13, 1.25), SLEEPER)
        done = done.union(line.buffer(1.2, cap_style='flat'))

def by_hand(src): return shapely.transform(shapely.union_all([d for *_, D in places(src, PAD) for d in D]), lambda c: c-parse(src))
def on_lids(S, src):
    """A path that runs over such a hand-drawn deck lies on it, not high above the street below."""
    if (hand := by_hand(src)).is_empty: return
    g = lids(src, PAD)[0]; land = S.terrain; S.terrain = lambda q: np.where(shapely.contains_xy(hand, *np.asarray(q, float).T), map_coordinates(g, np.asarray(q, float).T[::-1]+PAD, order=1, mode='nearest')+.03, land(q))
def lid(M, src, D, top):
    """What lies over a street that common/cuts.py put back at its own level: a slab with the old ground on top. Its outline is the one drawn by hand (levels.json), else the scan's 1 m cells with the stairs along the edges taken out,
    less what a deck of the map covers at that height. Asphalt and lines where a road runs over it (over.py)."""
    g, over = lids(src)
    if not over.any(): return
    tile = shapely.box(0, 0, SRC, SRC); hand = by_hand(src); at = lambda c: map_coordinates(g, c.T[::-1], order=1, mode='nearest'); z = lambda c, dz: np.c_[c, at(c)+dz]; big = lambda a: shapely.union_all([q for q in shapely.get_parts(a) if q.area > 4])
    area = big(slab(over).simplify(1.).buffer(0).difference(hand.buffer(1.5))).union(hand).intersection(tile)
    plan = []
    for o in D:
        if o['cls'] in (*FOOT, 'rail') or o['enclosed'] or o['line'].distance(area) > 25: continue
        a, b = (o['p']+o['n']*(s*reach(o, s))[:, None] for s in (1, -1)); low = np.min([np.abs(o['z']-at(np.clip(q, 0, SRC))) for q in (o['p'], a, b)], 0) < 1.5
        plan += [(shapely.Polygon(np.r_[a[i:j+1], b[i:j+1][::-1]]).buffer(.02), o['marked']) for i, j in runs(low) if j > i]
    area = big(area.difference(shapely.union_all([q for q, _ in plan]))); near = shapely.union_all([q for q, m in plan if m]).buffer(6)
    area = shapely.union_all([q for q in shapely.get_parts(area) if q.difference(near).area > .3*q.area or q.intersection(hand).area > 1])          # beside a bridge of the map it is a scrap of that, or the gap between its two halves
    if area.is_empty: return
    road = top.intersection(area)
    def pieces(area):
        """-> corners of 2 m cells and of the triangles along the edge, (n, 4, 2)"""
        if area.is_empty: return []
        x0, y0, x1, y1 = np.array(area.bounds)//2; X, Y = (v.ravel()*2. for v in np.meshgrid(np.arange(x0, x1+1), np.arange(y0, y1+1))); B = shapely.box(X, Y, X+2, Y+2); shapely.prepare(area); k = shapely.intersects(area, B); whole = shapely.contains(area, B); C = shapely.get_coordinates(B[whole]).reshape(-1, 5, 2)[:, :4]
        part = shapely.get_parts(shapely.intersection(area, B[k & ~whole])); T = shapely.get_parts(shapely.constrained_delaunay_triangles(part[shapely.get_dimensions(part) == 2])); return C, shapely.get_coordinates(shapely.orient_polygons(T)).reshape(-1, 4, 2)[:, [0, 1, 2, 2]]
    def lay(area, col, dz=.03):
        for q in pieces(area): M.quads(*[z(q[:, i], dz) for i in range(4)], col)
    def side(area, lo, hi, col):          # the area is on the left of its outline
        for r in shapely.get_parts(shapely.boundary(shapely.orient_polygons(shapely.segmentize(shapely.get_parts(area), 2.)))): c = shapely.get_coordinates(r); a, b = c[:-1], c[1:]; M.quads(z(a, lo), z(b, lo), z(b, hi), z(a, hi), col)
    stones = shapely.transform(shapely.union_all([a for a, v in marked('top') if v == 'ballast']), lambda c: c-parse(src)).intersection(area)
    lay(area.difference(road).difference(stones), CONCRETE); lay(stones, BALLAST); lay(road, ASPHALT)
    for q in pieces(area): M.quads(*[z(q[:, i], -1.2) for i in (3, 2, 1, 0)], UNDER)
    side(area, -1.2, .03, FASCIA)
    if road.is_empty: return
    yellow, white, wall = (shapely.transform(q, lambda c: c-parse(src)).intersection(road.buffer(-.1)) for q in highway(vectors(src)[1]))
    lay(yellow, YELLOW, .05); lay(white, WHITE, .05); wall = shapely.union_all([q for q in shapely.get_parts(wall) if q.geom_type == 'Polygon']); lay(wall, PARAPET, .85); side(wall, .03, .85, PARAPET)

def repaint(M, D, L, known, o):
    """M: the decks as build() drew them. Out go the two yellow lines wherever the lanes are known, and the white edge where its line is yellow, also a shoulder's width further in; in come the stripes L of life/deck_lines.py. o: corner of the tile; L and known are in map metres."""
    edge = [P for P, kind, _ in L if kind == 'yellow']; T = shapely.STRtree([shapely.linestrings(P[:, :2]) for P in edge])
    for k, (Q, C) in enumerate(zip(M.Q, M.C)):
        if not (np.array_equal(C[0], YELLOW) or np.array_equal(C[0], WHITE)): continue
        q = Q.mean(1)+[*o, 0.]; gone = known(q) if np.array_equal(C[0], YELLOW) else np.zeros(len(q), bool)
        if np.array_equal(C[0], WHITE):
            for i, j in zip(*T.query(shapely.points(q[:, :2]), predicate='dwithin', distance=2.3)): P = edge[j]; gone[i] |= abs(P[np.hypot(*(P[:, :2]-q[i, :2]).T).argmin(), 2]-q[i, 2]) < .8
        M.Q[k], M.C[k] = Q[~gone], C[~gone]
    stripes(M, D, L, o)

def stripes(M, D, L, o):
    """Painted 2 cm above the deck, as its edge lines are; each side of a stripe at the height the deck has there."""
    from pipeline.ground.paint import C, RGB
    from pipeline.life.deck_lines import high, surface
    if not L: return
    col = dict(white=WHITE, yellow=YELLOW, green=rgb(*RGB[C['green']])); cut = np.cumsum([0]+[len(P) for P, *_ in L]); P = np.concatenate([P for P, *_ in L]); w = np.concatenate([np.full(len(P), w) for P, _, w in L]); H = surface(D, o); N = []
    for q, *_ in L: t = np.gradient(q[:, :2], axis=0); t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]; N.append(np.c_[-t[:, 1], t[:, 0]])
    def at(side): q = P[:, :2]+np.concatenate(N)*(side*w/2)[:, None]; z = high(H, q, P[:, 2], .3); return np.c_[q-o, np.where(np.isfinite(z), z, P[:, 2])+.02]
    E = {side: at(side) for side in (-1, 0, 1)}
    for (_, kind, width), i, j in zip(L, cut[:-1], cut[1:]):
        for a, b in ((-1, 0), (0, 1)) if width > .5 else ((-1, 1),): M.band(E[a][i:j], E[b][i:j], col[kind])

def split(M, src, sub, root):
    """One welded mesh per leaf of this source tile (by triangle centre) -> {leaf: mesh}."""
    if not M.Q: return {}
    Q = np.concatenate(M.Q); C = np.concatenate(M.C); V = Q[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3); C = np.repeat(C, 2, axis=0)
    N = np.cross(V[:, 1]-V[:, 0], V[:, 2]-V[:, 0]); L = np.linalg.norm(N, axis=1); keep = L > 1e-4; V, C, N = V[keep], C[keep], N[keep]/L[keep, None]
    mid = V.mean(1)[:, :2]; e0, n0 = parse(src); out = {}
    for name in leaves(src):
        o = np.subtract(parse(name), (e0, n0)); k = ((mid >= o) & (mid < o+LEAF)).all(1)
        if not k.any(): continue
        P = V[k].reshape(-1, 3)-[*o, 0]; nr = np.repeat(N[k], 3, 0)
        rows = np.c_[P[:, 0], P[:, 2], -P[:, 1], np.round(np.c_[nr[:, 0], nr[:, 2], -nr[:, 1]]*127), np.repeat(np.round(C[k]), 3, 0)]
        u, I = np.unique(rows.round(3), axis=0, return_inverse=True)
        m = {'POSITION': u[:, :3].astype('f4'), 'NORMAL': u[:, 3:6].astype('i1'), 'COLOR_0': np.c_[u[:, 6:], np.full(len(u), 255)].astype('u1'), 'indices': I.ravel().astype('u4')}
        tiles.glb(root/sub/f'{name}.glb', [m], name); out[name] = m
    return out

def node_of(src, A, B, D, out):
    """0/<leaf>.glb decks and footbridges within 700 m, 1/<tile>.glb the same, true to 0.5 m, as far as their width can be seen; r/<leaf>.glb track, within 450 m."""
    kids, tracks, far = [], [], []; S0 = np.array(parse(src)); C = np.array(corner(src))
    def around(m, name): o = np.array(corner(name)); return m['POSITION'].min(0)+o, m['POSITION'].max(0)+o
    for name, m in A.items():
        wide = max((o['width'] for o in D if o['line'].intersects(shapely.box(*(e0 := np.subtract(parse(name), S0)), *(e0+LEAF)))), default=8)
        kids.append(tiles.within(tiles.node(*around(m, name), 0, f'0/{name}.glb'), float(np.clip(wide*300, 1500, 7000)))); far.append({**m, 'POSITION': (m['POSITION']+np.array(corner(name))-C).astype('f4')})
    if far:
        k = np.cumsum([0]+[len(m['POSITION']) for m in far]); one = {a: np.concatenate([m[a] for m in far]) for a in ('POSITION', 'NORMAL', 'COLOR_0')} | {'indices': np.concatenate([m['indices']+j for m, j in zip(far, k)]).astype('u4')}
        i = one['indices'].reshape(-1, 3); fine = np.isin(one['COLOR_0'][i[:, 0], :3].astype(int)@[1, 256, 65536], [np.round(c).astype(int)@[1, 256, 65536] for c in steels()]); one['indices'] = i[~fine].ravel()          # no railings from afar
        tiles.glb(out/'1'/f'{src}.glb', [one], src, extras={'simplify': .5}); kids = [tiles.node(*around(one, src), 700/130, f'1/{src}.glb', kids) | {'extras': {'cells': 1}}]
    for name, m in B.items(): tracks.append(tiles.within(tiles.node(*around(m, name), 0, f'r/{name}.glb'), 450))
    kids += tracks
    if not kids: return None
    b = np.array([k['boundingVolume']['box'] for k in kids]); h = b[:, [3, 7, 11]]; return tiles.node((b[:, :3]-h).min(0), (b[:, :3]+h).max(0), 1000, None, kids, 'ADD')

def fitted(src):
    """The decks, and what is drawn of them, of the slabs over streets and of the track: all but the lines between the lanes. Writes data/work/G9."""
    S = Scene(src); part = lambda key: shapely.union_all([shapely.LineString(np.reshape(c, (2, 2))-parse(src)) for l in landmarks() for c in l.get(key, [])])
    S.owners = [([shapely.LineString(np.reshape(c, (2, 2))-parse(src)) for c in l['decks']], 'Bridge' in l['name']) for l in landmarks() if l.get('decks')]; S.span, S.own = part('clear'), part('decks').buffer(20, cap_style='flat')      # spans that a landmark's towers carry; decks that it draws itself
    S.paint = [(shapely.LineString(np.reshape(c, (2, 2))-parse(src)), rgb(*l['rail'])) for l in landmarks() if 'rail' in l for c in l['clear']]          # the colour of its railings
    on_lids(S, src); top = shapely.transform(carried(src, vectors(src)[1]), lambda c: c-parse(src)); D = [o for o in decks(S) if o['marked'] or shapely.intersection(o['line'], top).length < .4*o['line'].length]          # a road over a street that only the scan knows: lid() draws all of it
    ease(src, D); posts(src, sides(S, D)); land(src, D); main, lid_, near = Mesh(), Mesh(), Mesh(); S.decks = D; [o.pop('_c', None) for o in D]
    for o in D: build(main, S, o)
    write(WORK/'G9'/f'{src}.pkl', D); lid(lid_, src, D, top)
    rails = [o['line'].buffer(2.5) for o in D if o['cls'] == 'rail']
    track(near, S, S.track, shapely.union_all([*rails, owned(S, shapely.union_all(S.track))]))                   # nor under a deck that a landmark draws
    return D, [(M.Q, M.C) for M in (main, lid_, near)]
def write(f, x):
    """The tiles around may be reading these decks just now: whole or not at all; and not anew if they are the same, for life/roads.py goes by the file's date."""
    b = pickle.dumps(x); f.parent.mkdir(exist_ok=True)
    if not f.exists() or f.read_bytes() != b: t = f.with_suffix(f'.{os.getpid()}'); t.write_bytes(b); os.replace(t, f)

def run(src, half=None):
    from pipeline.life.deck_lines import known, lines
    t0 = time.time(); kept = WORK/'bridges'/f'{src}.pkl'                          # from --decks to --lines, no longer: it would grow old
    if half == '--decks': write(kept, fitted(src)); print(f'decks kept, {time.time()-t0:.1f} s'); return
    D, kinds = pickle.loads(kept.read_bytes()) if half == '--lines' and kept.exists() else fitted(src); main, lid_, near = Mesh(), Mesh(), Mesh(); A = B = {}
    for M, (Q, C) in zip((main, lid_, near), kinds): M.Q, M.C = Q, C
    repaint(main, D, lines(src), known(src), parse(src)); main.Q += lid_.Q; main.C += lid_.C
    def draw(out):
        nonlocal A, B
        A, B = split(main, src, '0', out), split(near, src, 'r', out); return node_of(src, A, B, D, out)
    size = tiles.publish('bridges', src, draw); kept.unlink(missing_ok=True); e0, n0 = parse(src)
    print(json.dumps(dict(map=sum(o['marked'] for o in D), scan=sum(not o['marked'] for o in D), deck_tris=sum(len(m['indices']) for m in A.values())//3,
                          track_tris=sum(len(m['indices']) for m in B.values())//3, piers=sum(len(o.get('piers', [])) for o in D), mb=round(size/1e6, 2), s=round(time.time()-t0, 1))))
    for o in sorted(D, key=lambda o: -o['line'].length*o['width']):
        c = o['line'].centroid
        print(o['cls'], 'map' if o['marked'] else 'SCAN', f"L={o['d'][-1]:.0f} w={o['width']:.1f} at E{e0+c.x:.0f} N{n0+c.y:.0f} z {o['z'].min():.1f}..{o['z'].max():.1f} over {(o['z']-o['gz']).max():.1f} seen {o['seen'].mean():.2f} {o['ends']} piers {len(o.get('piers', []))}{' enclosed' if o['enclosed'] else ''}")

if __name__ == '__main__': run(next(a for a in sys.argv[1:] if a[0] != '-'), next((a for a in sys.argv[1:] if a in ('--decks', '--lines')), None))
