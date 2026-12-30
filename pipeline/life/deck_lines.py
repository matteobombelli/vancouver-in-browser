"""The lines between the lanes on bridge decks: lines(src) -> [(points (n, 3), kind, width)], one entry a painted stripe (each dash, each of two yellow lines), map metres, cut off at the tile's edge, at the height of the drawn deck, without lift. kind: 'white', 'yellow', 'green'.
usage: python -m pipeline.life.deck_lines --toy OUT.png                  made-up bridges, without any data: checks by numbers, and a picture from above
       python -m pipeline.life.deck_lines SRC [OUT.png E,N,SIZE]         what a tile would get, and the same checks; writes nothing but the picture. Needs data/work/G9/SRC.pkl
Drawn by pipeline/bridges/pack.py, in place of the two yellow lines that every wide deck would have down its middle. On the streets the lines are those of streets/pack.py; here the same dashes and widths, between the lanes that lanes.strips() gives the cars.
near(src)     the strips on the tile's decks and those they meet: the only part that reads files          paint(R, D)     strips and decks -> stripes, and known(points): is that a road whose lanes are known?
join(R)       where one strip goes on in another the lanes of both meet half way                          own(S)          the lines of one strip          between(A, ..)     the double line between two one-way halves
clear(A, ..)  what lies on another road: nothing across a ramp's mouth                                    surface(D)      the decks' own triangles, for the heights"""
import sys, numpy as np, shapely
from functools import lru_cache
from types import SimpleNamespace
from pipeline.common.grid import SRC, parse
from pipeline.life.heights import Cast, thin
from pipeline.life.lanes import FOOT, calm, ease, give, middle, spans
from pipeline.life.ways import STREET
ON, EVERY = 3., 9.                    # a dash, and from one to the next
ROOM, NARROW, LEAST = 2.4, 5.5, 1.9   # lanes closer than this have no line between them (it would lie under a car's wheels); a road this narrow has no middle line, as on the streets; lanes narrower than this are a mistake: that deck keeps what it has
SAME, SHARE = 1.2, 45.                # m in height within which two decks are one level; how far from a common node a road on the ground counts as on the deck's level
unit = lambda v: v/np.maximum(np.hypot(*v.T), 1e-9)[..., None]
dist = lambda a, b: np.hypot(*(a-b).T)

# ---- strips as lines on the ground
def ready(S):
    """Its direction t, its lanes from left to right (S.order: (direction, number)) and bicycle lanes as points at its stations (S.at)."""
    S.t = np.c_[S.n[:, 1], -S.n[:, 0]]; S.g = shapely.linestrings(S.p); S.s = np.r_[0, np.cumsum(dist(S.p[1:], S.p[:-1]))]; S.on = np.isfinite(S.guide); S.at, S.ride, S.moves, S.mates, S.through = {}, {}, [], set(), set(); S.twin = [False]*2
    line = lambda o: S.p+S.n*calm(np.asarray(o, float), S.d)[:, None]; S.order = [(-1, k) for k in range(len(S.b))][::-1]+[(1, k) for k in range(len(S.f))]
    for way, lanes in ((1, S.f), (-1, S.b)): S.at.update({(way, k): line(o) for k, o in enumerate(lanes)})
    for b in S.bikes:
        k = np.isfinite(b['off'])
        if k.any(): S.at['bike', b['side']] = line(np.interp(S.d, S.d[k], np.asarray(b['off'])[k])); S.ride[b['side']] = 3. if b['two'] else 1.6, k
    S.wide = float(np.median(S.hi-S.lo)); S.sane = bool(S.order) and S.wide/len(S.order) >= LEAST; return S
def ways(a, out): k = -1 if (a.e == 1) == out else 1; return [(k, n) for n in range(9) if (k, n) in a.S.at]          # the lanes of a strip's end that lead away from the node, or to it, from left to right as their drivers see them
def legs(R):
    """node -> the ends of strips there, each with its heading away from the node"""
    out = {}
    for S in R:
        for e, n in ((0, S.node0), (1, S.node1)): k = min(7, len(S.p)-1); out.setdefault(n, []).append(SimpleNamespace(S=S, e=e, u=unit(S.p[k]-S.p[0] if not e else S.p[-1-k]-S.p[-1]), key=(S.chain, S.no, e)))
    return out
def straight(L):
    """[(leg in, leg out)]: who goes straight on at a node, each direction of a road once. Those left over are ramps and side roads. Judged as in turns.moves."""
    C = []
    for a in L:
        for b in L:
            if a.S is b.S or not ways(a, False) or not ways(b, True): continue
            v, w = a.S.w, b.S.w; d = float(np.degrees(np.arccos(np.clip(-a.u@b.u, -1, 1))))
            if d < 45: C.append((d-25*(v['name'] != '' and v['name'] == w['name'])-8*(v.cls == w.cls)+12*(v.link != w.link)+30*((v.cls == 'service') != (w.cls == 'service')), a.key, b.key, a, b))
    out, seen = [], set()
    for _, i, j, a, b in sorted(C, key=lambda c: c[:3]):
        if ('in', i) not in seen and ('out', j) not in seen: seen |= {('in', i), ('out', j)}; out.append((a, b))
    return out
def pairs(y, z, left=False):
    """Which lanes go on in which, by how they lie abreast (y, z: how far to the left; as in turns.pair). left: the leftmost lies on a middle line, so lanes come and go at the kerb. -> [(here, there)], [(one that ends here, beside which there)], [(one that begins there, beside which here)]"""
    n, m = len(y), len(z)
    if n > m: a, b, c = pairs(z, y, left); return [(j, i) for i, j in a], c, b
    s = 0 if left else min(range(m-n+1), key=lambda s: sum(abs(y[k]-z[k+s]) for k in range(n))+.3*s); return [(k, k+s) for k in range(n)], [], [(j, 0 if j < s else n-1) for j in range(m) if not s <= j < s+n]
def join(R):
    """The lanes of both strips at a joint move until they meet, over 12 m, 20 m where their number changes (as cars do, turns.glue), more for a big step. A street's lanes stay where its paint is; those of a two-way road stay where it divides into two halves."""
    for node, L in legs(R).items():
        for a, b in straight(L):
            for x, y in ((a, b), (b, a)): x.S.mates.add(id(y.S)); x.S.through.add(node)
            h = unit(b.u-a.u); left = np.array([-h[1], h[0]]); I, O = ways(a, False), ways(b, True); P, Q = ([x.S.at[k][-x.e] for k in K] for x, K in ((a, I), (b, O))); go = [give(x.S, y.S)*x.S.w.bridge for x, y in ((a, b), (b, a))]          # a street keeps its paint in any case
            both, end, begin = pairs([p@left for p in P], [q@left for q in Q], a.S.f and a.S.b and b.S.f and b.S.b or a.S.twin[a.e] and b.S.twin[b.e]); reach = 12. if len(I) == len(O) else 20.
            for i, j in both: a.S.moves.append((I[i], a.e, go[0]*(Q[j]-P[i]), reach)); b.S.moves.append((O[j], b.e, go[1]*(P[i]-Q[j]), reach))
            for x, some, mine, theirs, K, out in ((a, end, P, Q, I, True), (b, begin, Q, P, O, False)):          # a lane more on one side: it grows out of the one beside it, unless a ramp brings or takes it
                for i, j in some:
                    v = theirs[j]-mine[i]; side = np.sign(-v@left)
                    if x.S.w.bridge and np.hypot(*v) < 7 and not any(c.S is not a.S and c.S is not b.S and c.S.w.cls != 'service' and c.u@left*side > .03 and ways(c, out) for c in L): x.S.moves.append((K[i], x.e, v/2, reach))
            i, j = ('bike', -1 if a.e else 1), ('bike', 1 if b.e else -1)          # the bicycle lane on the right
            if i in a.S.at and j in b.S.at: v = b.S.at[j][-b.e]-a.S.at[i][-a.e]; a.S.moves.append((i, a.e, go[0]*v, reach)); b.S.moves.append((j, b.e, -go[1]*v, reach))
    for S in R:
        for k, e, v, r in S.moves: r = min(max(r, 8*np.hypot(*v)), S.d[-1]-S.d[0]); S.at[k] = S.at[k]+ease(np.clip(1-np.abs(S.d-S.d[-e])/r, 0, 1))[:, None]*v
def aside(A, others):
    """In the wedge where a road divides, the lanes of its two halves lie on each other: those of A keep to their side of the middle."""
    much = np.zeros(len(A.d)); y = ((A.at[1, 0]-A.p)*A.n).sum(1)
    for B in others:
        if B is not A and halves(B): read, o, t, by = lies(B, A.p); much = np.maximum(much, np.where(by & ((t*A.t).sum(1) < -.7) & (o > -.5) & level(A, B, A.guide, read(B.guide), A.p), y-o/2+ROOM/2+.1, 0))
    if much.any():
        for k in A.order: A.at[k] = A.at[k]-A.n*much[:, None]

# ---- which lines
def own(S):
    """[(points at the stations, where there is room for it, kind, width, dashed?, does it lie at the road's edge?)]"""
    out = []; full = np.ones(len(S.d), bool); two = bool(S.f and S.b); turns = two and S.w.cls == 'trunk' and len(S.order) == 3          # Lions Gate: the middle lane changes direction
    for u, v in zip(S.order[:-1], S.order[1:]):
        P, Q = S.at[u], S.at[v]; c = (P+Q)/2; ok = dist(P, Q) >= ROOM
        if turns: out.append((c, ok, 'yellow', .12, True, False))
        elif u[0] == v[0]: out.append((c, ok, 'white', .12, True, False))
        elif S.wide >= NARROW: out += [(c+S.n*d, ok, 'yellow', .11, False, False) for d in (-.14, .14)]
    if S.w.cls == 'motorway' and S.w.one: out.append((S.p+S.n*np.asarray(S.hi)[:, None], full, 'yellow', .13, False, True))
    for side, (w, on) in S.ride.items():
        c = S.at['bike', side]; o = c-S.n*side*(w/2+.06); ok = on & (((o-S.at[S.order[0 if side > 0 else -1]])*S.n).sum(1)*side >= 1.1); out += [(c, ok, 'green', w, False, True), (o, ok, 'white', .12, False, True)]
    for o in getattr(S, 'rides', ()):                                # a path of its own on this deck: a line between it and the cars
        side = np.sign(np.median(o-(S.lo+S.hi)/2)); out.append((S.p+S.n*(calm(np.asarray(o, float), S.d)-side*1.7)[:, None], (o > S.kr+.8) & (o < S.kl-.8), 'white', .12, False, True))
    return out
def lies(B, q):
    """Points as strip B sees them: read(values at its stations), metres to the left of it, its direction there, beside it rather than before or behind it?"""
    x = shapely.line_locate_point(B.g, shapely.points(q)); read = lambda a: np.interp(x, B.s, a); n = unit(np.c_[read(B.n[:, 0]), read(B.n[:, 1])]); t = np.c_[n[:, 1], -n[:, 0]]; v = q-np.c_[read(B.p[:, 0]), read(B.p[:, 1])]; return read, (v*n).sum(1), t, (x > 0) & (x < B.s[-1]) | (np.abs((v*t).sum(1)) < .5)
def level(A, B, a, b, q):
    """Is that one level? By the decks' heights a, b; where one of the two lies on the ground, near a node that both have."""
    near = np.zeros(len(q), bool)
    for e, n in ((0, A.node0), (-1, A.node1)):
        if n in (B.node0, B.node1): near |= dist(q, A.p[e]) < SHARE
    return np.where(np.isfinite(a) & np.isfinite(b), np.abs(a-b) < SAME, near)
def first(A, B):
    """Does A keep its lines where the two lie on each other? The one that goes straight on at their common node, else the bigger road."""
    for n in {A.node0, A.node1} & {B.node0, B.node1}:
        if (n in A.through) != (n in B.through): return n in A.through
    rank = lambda S: (STREET.index(S.w.cls)+.5*bool(S.w.link) if S.w.cls in STREET else 9, -len(S.order), S.chain, S.no); return rank(A) < rank(B)
def clear(A, q, x, edge, others):
    """Which points q (x metres along A) of a line are not on another road at the same level. A road that crosses: no line runs through. One that goes the same way, a ramp: lines at the edge stop at it, those between lanes go on if A does. The other half of a divided road: the middle divides them."""
    ok = np.ones(len(q), bool); f = lambda a: np.interp(x, A.d, a); t = np.c_[f(A.t[:, 0]), f(A.t[:, 1])]; y = ((q-np.c_[f(A.p[:, 0]), f(A.p[:, 1])])*np.c_[-t[:, 1], t[:, 0]]).sum(1)
    for B in others:
        if B is A or B.chain == A.chain or id(B) in A.mates or B.w.cls == 'service' and A.w.cls != 'service': continue
        read, o, u, by = lies(B, q); by &= level(A, B, f(A.guide), read(B.guide), q)
        if not by.any(): continue
        c = (t*u).sum(1); on = lambda g, r=B.lo, l=B.hi: by & (o > read(r)-g) & (o < read(l)+g); over = np.abs(c) < .82
        if B.w.link and not A.w.link: over &= False                  # a ramp that leaves with a sharp bend is still a ramp
        half = ~over & (c < 0) & bool(A.w.one and B.w.one); ok &= ~(over & on(1.))
        if edge is None: continue                                    # the line between two halves
        ok &= ~(half & on(0.) & (np.abs(o) < np.abs(y)))
        if edge: ok &= ~(~over & ~half & on(.25, B.kr, B.kl))          # as far as its bicycle lane
        elif not first(A, B): ok &= ~(~over & ~half & on(.3))
    return ok
def between(A, others):
    """Two one-way halves side by side: midway between the inner lane of A and that of the other one, at A's stations, where they are at most 9 m apart. -> points, where, the chain on the other side"""
    q = A.at[1, 0]; best = np.full(len(q), 99.); out = q.copy(); who = np.full(len(q), -1)
    for B in others:
        if B is A or not (B.w.one and B.f and B.on.any()) or B.w.cls in ('motorway', 'service'): continue
        read, _, t, _ = lies(B, q); g = shapely.linestrings(B.at[1, 0]); v = shapely.get_coordinates(shapely.line_interpolate_point(g, shapely.line_locate_point(g, shapely.points(q))))-q; far = (v*A.n).sum(1)
        k = (np.abs((v*A.t).sum(1)) < np.maximum(1, .7*far)) & (far >= ROOM) & (far <= 9) & (far < best) & ((t*A.t).sum(1) < -.7) & level(A, B, A.guide, read(B.guide), q); out[k] = (q+v/2)[k]; best[k] = far[k]; who[k] = B.chain
    for C in others:                                                 # a ramp that is still beside its road: that one lies next to the middle
        if C is not A and C.w.one and C.f: read, o, t, by = lies(C, q); y = read(((C.at[1, 0]-C.p)*C.n).sum(1))-o; who[by & ((t*A.t).sum(1) > .7) & (y > .5) & (y < best) & level(A, C, A.guide, read(C.guide), q)] = -1
    return out, who >= 0, who
halves = lambda S: S.w.one and len(S.f) and S.on.any() and S.w.cls not in ('motorway', 'service')          # motorways have a yellow line at the left edge of each half

# ---- how high, and in pieces
def grid(o): return (o['xs'], np.asarray(o['zs'], float)) if 'xs' in o else (np.array([-.5, .5])*o['width'], np.tile(o['z'], (2, 1)))
def roads(D): return [o for o in D if o['cls'] not in FOOT and not o['enclosed']]
def surface(D, c):
    """What bridges/pack.py draws of the road decks, the very same triangles: heights straight down onto them. c: corner of their tile."""
    T = [np.zeros((0, 3, 3))]
    for o in roads(D): xs, zs = grid(o); E = np.stack([np.c_[o['p']+c+o['n']*x, z] for x, z in zip(xs, zs)]); P, Q, U, V = E[:-1, :-1], E[:-1, 1:], E[1:, 1:], E[1:, :-1]; T += [np.stack(v, 2).reshape(-1, 3, 3) for v in ((P, Q, U), (P, U, V))]
    return Cast(np.concatenate(T))
def high(H, q, guide, near=.8):
    """The highest of the decks at these points that lies near the height guide; nan where there is none."""
    Z = H(q); Z[~(np.abs(Z-np.asarray(guide)[:, None]) < near)] = -np.inf; z = Z.max(1, initial=-np.inf); return np.where(np.isfinite(z), z, np.nan)
from pipeline.bridges.edges import beside, road as kerbs
def asphalt(D, c):
    """-> f(points, heights): is that on the roadway of a deck, not on its walk or parapet?"""
    D = roads(D); L = [shapely.linestrings(o['p']+c) for o in D]; half = [kerbs(o) for o in D]
    def on(q, z):
        out = np.zeros(len(q), bool); P = shapely.points(q)
        for o, g, h in zip(D, L, half): x = shapely.line_locate_point(g, P); y, k, by = beside(o, q-c); out |= by & (y < h[0][k]-.25) & (y > .25-h[1][k]) & (np.abs(np.interp(x, np.linspace(0, g.length, len(o['z'])), middle(o))-z) < SAME)
        return out
    return on
def denser(a): a = np.asarray(a, float); out = np.repeat(a, 2, 0)[:-1]; out[1::2] = (a[1:]+a[:-1])/2; return out          # a point between any two: every metre
def dashes(S, q, x, ok):
    """3 m on, 6 m off, abreast on all lanes, counted along the whole road between two nodes, so that the next tile goes on where this one stops. What is left over at its end is shared out among the gaps (5 cm each on 200 m): each road ends with half a gap, and no two dashes meet where a ramp cuts a bridge in two. Only whole ones, as on the streets."""
    s = np.r_[0, np.cumsum(dist(q[1:], q[:-1]))]; n = int(round(S.long/EVERY)); every = S.long/max(n, 1); a = (every-ON)/2+every*np.arange(n); a = a[(a > x[0]-ON+.3) & (a < x[-1]-.3)]
    for u in np.where(a < x[0], a-x[0], np.interp(a, x, s)):
        w = np.linspace(max(u, 0), min(u+ON, s[-1]), 4)
        if np.interp(w, s, ok).min() > .99: yield np.c_[np.interp(w, s, q[:, 0]), np.interp(w, s, q[:, 1])], np.interp(w, s, x)
def clip(P, box):
    """The pieces of a line inside a box, cut exactly at its edge."""
    out = [P]
    for k, lim, sign in ((0, box[0], 1), (1, box[1], 1), (0, box[2], -1), (1, box[3], -1)):
        todo, out = out, []
        for P in todo:
            f = (P[:, k]-lim)*sign; c = np.flatnonzero((f[1:] > 0) != (f[:-1] > 0))
            if len(c): P = np.insert(P, c+1, P[c]+(f[c]/(f[c]-f[c+1]))[:, None]*(P[c+1]-P[c]), axis=0); f = np.insert(f, c+1, 0.)
            out += [P[i:j+2] for i, j in spans(f[1:]+f[:-1] > 0)]
    return out
def paint(R, D, c=(0, 0), box=None):
    """R: strips (lanes.Strip with node0, node1 and long, the length of their road), D: decks as bridges/pack.py keeps them, in metres from the corner c. -> stripes, known(points (n, 3))"""
    R = [ready(S) for S in R if len(S.d) > 1]; T = shapely.STRtree([S.g for S in R]); near = lambda S: [R[j] for j in np.sort(T.query(S.g, predicate='dwithin', distance=30))]; H, paved = surface(D, c), asphalt(D, c); todo = []
    for S in R:
        if halves(S): m = between(S, near(S))[1]; S.twin = [m[:8].mean() > .5, m[-8:].mean() > .5]          # does the other half run beside it, at either end?
    join(R)
    for S in R:
        if halves(S): aside(S, near(S))
    for S in R:
        if not (S.on.any() and S.sane): continue
        others = near(S); L = own(S); x = denser(S.d); on = denser(S.on) == 1
        if halves(S): q, ok, who = between(S, others); ok &= (who > S.chain) & paved(q, S.guide); L += [(q+S.n*d, ok, 'yellow', .11, False, None) for d in (-.14, .14)]          # once, not from both sides
        for q, ok, kind, w, dash, edge in L:
            q = denser(q); ok = on & (denser(ok) == 1)
            if ok.any(): ok[ok] = clear(S, q[ok], x[ok], edge, others)
            todo += [(p, a, S, kind, w) for p, a in (dashes(S, q, x, ok) if dash else ((q[i:j+1], x[i:j+1]) for i, j in spans(ok) if j > i+1))]
    out = []
    if todo:
        cut = np.cumsum([0]+[len(p) for p, *_ in todo]); q = np.concatenate([p for p, *_ in todo]); guide = np.concatenate([np.interp(a, S.d, S.guide) for _, a, S, *_ in todo]); z = high(H, q, guide)
        for (p, a, S, kind, w), i, j in zip(todo, cut[:-1], cut[1:]):
            h = z[i:j].copy(); g = guide[i:j]
            for k in np.flatnonzero(np.isnan(h)):                    # on the very end of a deck, or over the slit where two of them meet at an angle
                for o in (k+1, k-1):
                    if 0 <= o < len(p) and np.isnan(h[k]): h[k] = high(H, p[k:k+1]+.06*unit((p[o]-p[k])[None]), g[k:k+1])[0]
                if np.isnan(h[k]) and 0 < k < len(h)-1 and abs(h[k+1]-h[k-1]) < .15: h[k] = (h[k+1]+h[k-1])/2
            ok = np.isfinite(h); far = dist(p[1:], p[:-1]); whole = ok[1:] & ok[:-1] & (np.abs(np.diff(np.where(ok, h, 0))) < .25*far+.05)          # not up or down a step in the deck
            if len(p) == 4 and not whole.all(): continue
            for i_, j_ in spans(whole):
                for P in clip(np.c_[p, h][i_:j_+2], box) if box else [np.c_[p, h][i_:j_+2]]:
                    s = np.r_[0, np.cumsum(dist(P[1:, :2], P[:-1, :2]))]
                    if s[-1] > .2: out.append((thin(P, s, .01, .004, 12.), kind, w))
    good = [S for S in R if S.on.any() and S.sane]
    def known(q):
        yes = np.zeros(len(q), bool); T = shapely.STRtree(shapely.points(q[:, :2]))
        for S in good:
            k = T.query(S.g, predicate='dwithin', distance=float(max(S.hi.max(), -S.lo.min()))+1)
            if len(k): read, o, _, by = lies(S, q[k, :2]); yes[k] |= by & (o > read(S.lo)-1) & (o < read(S.hi)+1) & (np.abs(read(S.guide)-q[k, 2]) < SAME)
        return yes
    return out, known

# ---- the real ones
def near(src):
    """The strips on the decks of a tile and the ones they meet. A deck that only the scan knows carries a road that the map calls no bridge: its lanes are those painted on the street that leads there."""
    from pipeline.life.lanes import all_chains, decks, joints, strips
    from pipeline.life.ways import net
    D, _ = decks(src); N = net(); w = N['way']; e, n = parse(src); T = all_chains(); k = T.query(shapely.box(e-60, n-60, e+SRC+60, n+SRC+60), predicate='intersects'); K = {int(i) for i in k if w.bridge[i]}; found = [o for o in D if not o['marked'] and o['cls'] != 'rail' and o['g'].intersects(shapely.box(e, n, e+SRC, n+SRC))]
    for o in found: K |= {int(i) for i in T.query(o['g'], predicate='dwithin', distance=1.6) if not (w.bridge[i] or w.tunnel[i]) and shapely.intersection(N['geo'][i], o['g'].buffer(1.6)).length > min(20, .5*o['g'].length)}
    R = []
    for i in sorted(K | {int(j) for i in K for v in (w.a[i], w.b[i]) for j, _ in joints()[v]}):
        for S in strips(i):
            S.long = float(N['geo'][i].length); S.node0 = int(w.a[i]) if S.first else ('t', i, S.no); S.node1 = int(w.b[i]) if S.last else ('t', i, S.no+1); R.append(S)
            for o in found if i in K and not S.w.bridge else ():
                P = shapely.points(S.p); x = shapely.line_locate_point(o['g'], P); m = (shapely.distance(o['g'], P) < 1.6) & (x > 0) & (x < o['g'].length); S.guide = np.where(m, np.interp(x, o['d'], middle(o)), S.guide)
    return R, D
@lru_cache(1)
def plan(src):
    e, n = parse(src); R, D = near(src); L, known = paint(R, D, (e, n), (e, n, e+SRC, n+SRC)); bad = [S.p[len(S.p)//2].round().astype(int).tolist() for S in R if S.w.bridge and S.on.any() and not S.sane]
    if bad: print(f'{src}: lanes under {LEAST} m, no lines made, the deck keeps its two yellow ones:', bad)
    return L, known, R, D
def lines(src): return plan(src)[0]
def known(src): return plan(src)[1]

# ---- proof
def faults(cars, L, R):
    """cars: [(strip, direction, points (n, 2))] as they are driven. -> centres of lanes less than 1 m from a line [(e, n, metres)], but not where lanes run into each other or a ramp still lies on its road; yellow lines with lanes of one direction on both sides [(e, n)]; where lanes of opposite directions lie closer together than two cars are wide, so that no line fits: a matter of lanes.py [(e, n)]"""
    line = [(P, w) for P, k, w in L if k != 'green']; T = shapely.STRtree([shapely.linestrings(P[:, :2]) for P, _ in line]); near, wrong, tight = [], [], []; heading = lambda q, i: unit((q[np.minimum(i+1, len(q)-1)]-q[np.maximum(i-1, 0)])); full = [(S, way, q, np.array([S.guide[dist(S.p, p).argmin()] for p in q])) for S, way, q in cars if S.on.any()]
    for S, way, q, z in full:
        lone = np.isfinite(z)
        for V, _, r, u in full:
            if r is q: continue
            by = shapely.distance(shapely.points(q), shapely.linestrings(r)) < ROOM
            if V is S: lone &= ~by
            elif by.any(): i = np.flatnonzero(by); j = np.array([dist(r, p).argmin() for p in q[i]]); i = i[((heading(q, i)*heading(r, j)).sum(1) < -.7) & (np.abs(z[i]-u[j]) < SAME)]; lone[i] = False; tight += q[i].round(1).tolist()
        for B in R:
            if B is not S and B.chain != S.chain and id(B) not in S.mates and not first(S, B): read, o, _, by = lies(B, q); lone &= ~(by & (o > read(B.lo)-1) & (o < read(B.hi)+1) & level(S, B, z, read(B.guide), q))
        for i, j in zip(*T.query(shapely.points(q), predicate='dwithin', distance=1+.07)):
            P, w = line[j]; d = float(shapely.distance(shapely.Point(q[i]), T.geometries[j]))-w/2
            if lone[i] and d < 1 and abs(P[dist(P[:, :2], q[i]).argmin(), 2]-z[i]) < 2: near.append((*q[i].round(1).tolist(), round(d, 2)))
    for P, k, _ in L:
        if k != 'yellow': continue
        a = P[len(P)//2-1:len(P)//2+1]; m = a.mean(0); t = unit(a[1, :2]-a[0, :2]); side = {}
        for S, way, q, z in full:
            i = dist(q, m[:2]).argmin(); v = q[i]-m[:2]; o = t[0]*v[1]-t[1]*v[0]; u = q[min(i+1, len(q)-1)]-q[max(i-1, 0)]
            if abs(v@t) < 2 and abs(o) < 5 and abs(z[i]-m[2]) < SAME and abs(u@t) > .8*np.hypot(*u): s = o > 0; side[s] = min(side.get(s, (99,)), (abs(o), int(np.sign(u@t)), S.w.cls == 'trunk'))
        if len(side) == 2 and side[0][1] == side[1][1] and not side[0][2]: wrong.append(tuple(m[:2].round(1).tolist()))
    return near, wrong, tight
def look(M, cars, out, box, px=1800):
    """From above: the triangles that bridges/pack.py has made so far, the highest at each point; thin blue where cars drive."""
    from PIL import Image, ImageDraw
    e0, n0, e1, n1 = box; k = 2*px/(e1-e0); w, h = 2*px, int((n1-n0)*k); I = np.full((h, w, 3), (196, 206, 188), 'u1'); top = np.full((h, w), -np.inf); at = lambda c: np.c_[(c[:, 0]-e0)*k, (n1-c[:, 1])*k, c[:, 2:]]
    T = np.concatenate(M.Q)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3); C = np.repeat(np.round((np.concatenate(M.C)/255)**(1/2.2)*255), 2, 0); up = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0])[:, 2] > 1e-6
    for t, c in zip(T[up], C[up]):
        a, b, d = at(t); x0, y0 = np.maximum(np.floor(np.min((a, b, d), 0)[:2]), 0).astype(int); x1, y1 = np.minimum(np.ceil(np.max((a, b, d), 0)[:2]), (w, h)).astype(int)
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(np.arange(x0, x1)+.5-a[0], np.arange(y0, y1)+.5-a[1]); b, d = b-a, d-a; f = b[0]*d[1]-b[1]*d[0]; u, v = (X*d[1]-Y*d[0])/f, (Y*b[0]-X*b[1])/f; z = a[2]+u*b[2]+v*d[2]; s = (slice(y0, y1), slice(x0, x1)); m = (u >= -1e-6) & (v >= -1e-6) & (u+v <= 1+1e-6) & (z > top[s]); top[s] = np.where(m, z, top[s]); I[s][m] = c
    im = Image.fromarray(I); G = ImageDraw.Draw(im, 'RGBA')
    for *_, q in cars: G.line([tuple(p) for p in at(q)], fill=(40, 90, 255, 170), width=max(int(.1*k), 2))
    im = im.resize((px, im.height//2), Image.LANCZOS)
    if out: im.save(out)
    return im
# ---- made-up bridges
def made():
    """Decks as decks.fit gives them, and on them strips as lanes.strips and lanes.arrange make them. -> title, strips, decks, what the picture shows (x0, y0, x1, y1), chains that are ramps"""
    from pipeline.bridges.decks import frame
    from pipeline.life.lanes import even
    from pipeline.streets.ways import Line
    G = shapely.LineString; ew = lambda x0, x1, y=0.: G([(x0, y), (x1, y)]); bow = lambda x, k=1.: [(x+k*u, -v) for u, v in ((0, 0), (22, 3.2), (45, 8.5), (70, 17), (95, 28))]          # a ramp's line starts in the middle of the road it leaves, as on the map
    def deck(g, width, z=lambda d: 12+0*d, cls='primary', shift=0.): d, p, t, n = frame(g); return dict(cls=cls, line=g, d=d, p=p+n*shift, t=t, n=n, z=z(d), gz=0*d, seen=d > -1, width=width, ends=['open', 'open'], marked=True, enclosed=False)
    def road(chain, g, a, b, nf, nb, o=None, name='M', half=0., c=0., cut=(), bikes=(), most=99., cls='primary', link=False):
        """From node a to node b, nf lanes along it and nb against. o: its deck; without one a street of half width `half`, its middle c to the left. cut: where tiles end. most: how far to the left its half of a common deck reaches (f(points): as far as lanes.rival lets it)"""
        R = []; e = [0., *cut, g.length]; way = type('Way', (dict,), dict(__getattr__=dict.__getitem__))(cls=cls, link=link, one=not nb, bridge=o is not None, name=name)
        for no, (d0, d1) in enumerate(zip(e[:-1], e[1:])):
            S = SimpleNamespace(w=way, chain=chain, no=no, d=np.unique(np.r_[np.arange(d0, d1, 2.), d1]), long=g.length, node0=a if not no else ('t', chain, no), node1=b if no == len(cut) else ('t', chain, no+1), bikes=[]); S.p, _, S.n = Line(g, None, cls).at(S.d); m = len(S.d); lo, hi, S.guide = np.full(m, c-half), np.full(m, c+half), np.full(m, np.nan)
            if o: x = shapely.line_locate_point(o['line'], shapely.points(S.p)); y = np.c_[np.interp(x, o['d'], o['p'][:, 0]), np.interp(x, o['d'], o['p'][:, 1])]; S.guide = np.interp(x, o['d'], middle(o)); off = ((y-S.p)*S.n).sum(1); h = o['width']/2; h = max(h-.55-(1.8 if h > 4.5 else 0), 1.7); lo = off-h; hi = np.maximum(np.minimum(off+h, most(S.p) if callable(most) else most), lo+1.6)
            S.kr, S.kl = lo-.25, hi+.25
            for s in bikes:
                S.bikes.append(dict(side=s, off=hi-.95 if s > 0 else lo+.95, two=False))
                if s > 0: hi = hi-2.1
                else: lo = lo+2.1
            S.lo, S.hi = lo, hi; i = (lo+hi)/2; q = even(lo, hi, nf+nb); S.f, S.b = (q, []) if not nb else (even(lo, i, nf), [2*i-u for u in even(lo, i, nb)]) if nf == nb else (q[nb:], q[:nb][::-1]); R.append(S)
        return R
    o = deck(ew(0, 150), 12)
    yield 'a  two lanes; west of it a street whose middle lies 0.5 m further south; a tile ends at 83 m', [*road(1, ew(0, 150), 'A', 'B', 1, 1, o, cut=(83.,)), *road(2, ew(-40, 0), 'W', 'A', 1, 1, half=4.4, c=-.5)], [o], (-40, -16, 160, 16), ()
    o, q = deck(ew(0, 110), 26), deck(ew(110, 220), 19)
    yield 'b  six lanes, from 110 m on four', [*road(1, ew(0, 110), 'A', 'B', 3, 3, o), *road(2, ew(110, 220), 'B', 'C', 2, 2, q)], [o, q], (10, -18, 210, 18), ()
    g, h = ew(0, 180, -5.5), ew(180, 0, 5.5); o, q = (deck(k, 25, shift=2.) for k in (g, h))
    yield 'c  two one-way halves on one deck, whose whole width the scan gives to both', [*road(1, g, 'A', 'B', 3, 0, o, most=5.), *road(2, h, 'C', 'D', 3, 0, q, most=5.)], [o, q], (0, -20, 200, 20), ()
    g, h = ew(0, 180, -8), ew(180, 0, 8); o, q = deck(g, 12.4), deck(h, 12.4)
    yield 'c2 two halves on decks of their own, parapets between them', [*road(1, g, 'A', 'B', 2, 0, o), *road(2, h, 'C', 'D', 2, 0, q)], [o, q], (0, -20, 200, 20), ()
    g, h = lambda s: G([(60, 0), (90, s*1.2), (125, s*3), (160, s*5), (175, s*5.5), (240, s*5.5)]), ew(0, 60); a, b = g(-1), g(1).reverse(); o, q, r = deck(h, 19), deck(a, 17, shift=2.), deck(b, 17, shift=2.)
    yield 'c3 two lanes each way that divide slowly into two halves from 60 m on', [*road(1, h, 'A', 'B', 2, 2, o), *road(2, a, 'B', 'C', 2, 0, q, most=lambda p: np.abs(p[:, 1])-.5), *road(3, b, 'D', 'B', 2, 0, r, most=lambda p: np.abs(p[:, 1])-.5)], [o, q, r], (30, -18, 240, 18), ()
    down = lambda d: 12-.05*np.maximum(d-55, 0); g, h, m = G(bow(60)), G(bow(280, -1.)[::-1]), ew(0, 340); o, q, r = deck(m, 17.3), deck(g, 9, down, 'link'), deck(h, 9, lambda d: down(d[-1]-d), 'link')
    yield 'd  three lanes one way and one for bicycles, a ramp off at 60 m, with one too, and a ramp on at 280 m', [*road(1, ew(0, 60), 'A', 'B', 3, 0, o, bikes=(-1,)), *road(2, ew(60, 280), 'B', 'C', 3, 0, o, cut=(100.,), bikes=(-1,)), *road(3, ew(280, 340), 'C', 'D', 3, 0, o, bikes=(-1,)), *road(4, g, 'B', 'E', 1, 0, q, '', bikes=(-1,), link=True), *road(5, h, 'F', 'C', 1, 0, r, '', link=True)], [o, q, r], (0, -36, 340, 14), (4, 5)
    o, q = deck(ew(0, 200), 15.2, cls='motorway'), deck(g, 11.6, down, 'link')
    yield 'e  motorway of three lanes, a one-way ramp of two', [*road(1, ew(0, 60), 'A', 'B', 3, 0, o, cls='motorway'), *road(2, ew(60, 200), 'B', 'C', 3, 0, o, cls='motorway'), *road(3, g, 'B', 'E', 2, 0, q, '', cls='motorway', link=True)], [o, q], (0, -36, 200, 14), (3,)
    o = deck(ew(0, 180), 14, cls='trunk')
    yield 'f  Lions Gate: three lanes, the middle one changes direction', road(1, ew(0, 180), 'A', 'B', 1, 2, o, cls='trunk'), [o], (0, -14, 200, 14), ()
    o, q = deck(ew(0, 120), 22.5), deck(ew(140, 190), 12)
    yield 'g  bicycle lanes, west of it a street without; right: no room for lanes between them, that deck keeps its two yellow lines', [*road(1, ew(0, 120), 'A', 'B', 2, 2, o, bikes=(-1, 1)), *road(2, ew(-20, 0), 'W', 'A', 2, 2, half=6.6), *road(3, ew(140, 190), 'C', 'D', 1, 1, q, 'N', bikes=(-1, 1))], [o, q], (-10, -18, 190, 18), ()
    a = np.linspace(-.72, .72, 60); g, h = G(np.c_[150*np.sin(a), 150*np.cos(a)-140]), G([(20, -45), (-10, 40)]); o, q = deck(g, 19, lambda d: 20+.06*d-.0003*d*d), deck(h, 12)
    yield 'h  a curve of 150 m on a slope of 6 %, another bridge 8 m below', [*road(1, g, 'A', 'B', 2, 2, o), *road(2, h, 'C', 'D', 1, 1, q, 'N')], [q, o], (-105, -50, 105, 30), ()
def drive(R):
    """What cars follow: the lanes of lanes.py, cut back at the nodes and led into each other by turns.py. -> [(strip, direction, points)]"""
    from pipeline.life.turns import Leg, along, curve, cutline, cuts, ends, glue, pair, stay
    C = {(id(S), w): [SimpleNamespace(xy=(S.p+S.n*np.asarray(o)[:, None])[::w]) for o in L] for S in R for w, L in ((1, S.f), (-1, S.b))}; whole = {k: [l.xy for l in L] for k, L in C.items()}; more, at = [], {}; ins, outs = lambda a: C[id(a.S), 1 if a.e else -1], lambda a: C[id(a.S), -1 if a.e else 1]
    for S in R:
        for e, n in ((0, S.node0), (1, S.node1)): a = Leg(S, e, 0); a.node = n; at.setdefault(n, []).append(a)
    for L in at.values():
        cuts(L); go = [(a, b, ins(a), outs(b)) for a in L for b in L if a is not b and ins(a) and outs(b) and ends(ins(a)[0].xy, 4)[1]@ends(outs(b)[0].xy, 4)[0] > .7]
        if len(L) == 2 and all(len(x) == len(y) and max(dist(i.xy[-1:], j.xy[:1])[0] for i, j in zip(x, y)) < 1.3 for *_, x, y in go): [glue(i, j) for *_, x, y in go for i, j in zip(x, y)]; continue
        for a in L:
            far = min(20, .3*a.L) if len(L) == 2 else min(max(a.soft+1, 0 if a.hard else 15.), .45*a.L)          # turns.taper
            for l in ins(a): cutline(l, 0, along(l.xy)[-1]-far)
            for l in outs(a): cutline(l, far, along(l.xy)[-1])
        for a, b, x, y in go:
            off, on = b.w.link and not a.w.link, a.w.link and not b.w.link; main, extra = ({(len(x)-1, len(y)-1)}, set()) if off else pair(x, y, unit(ends(x[0].xy, 4)[1]+ends(y[0].xy, 4)[0]))          # onto a ramp from the outer lane only
            for i, j in main | extra: q = None if a.hard or b.hard or off or on else stay(x[i].xy[-1], y[j].xy[0], whole[id(a.S), 1 if a.e else -1][i], whole[id(b.S), -1 if b.e else 1][j], give(a.S, b.S)); q = curve(x[i].xy[-1], ends(x[i].xy, 1.2)[1], y[j].xy[0], ends(y[j].xy, 1.2)[0]) if q is None else q; q = shapely.get_coordinates(shapely.segmentize(shapely.linestrings(q), 1.)); P = shapely.points(q); k = np.full(len(q), on) if on or off else shapely.distance(P, shapely.linestrings(a.S.p)) <= shapely.distance(P, shapely.linestrings(b.S.p)); more += [(c.S, w, q[m]) for c, w, m in ((a, 1 if a.e else -1, k), (b, -1 if b.e else 1, ~k)) if m.sum() > 1]
    thick = lambda q: shapely.get_coordinates(shapely.segmentize(shapely.linestrings(q), 1.)); return [(S, w, thick(l.xy)) for S in R for w in (1, -1) for l in C[id(S), w]]+more
def measure(M, old, L, R, cars, ramps):
    """-> what is measured on a finished bridge, and what of it is wrong. old: how many of the pieces in M are from before the lines were laid"""
    from pipeline.bridges.pack import ASPHALT, WHITE, YELLOW
    say, bad = {}, []; line = lambda P: shapely.linestrings(P[:, :2]); length = [line(P).length for P, *_ in L]; of = lambda col, n=None: [q for q, c in zip(M.Q[:n], M.C[:n]) if len(q) and np.array_equal(c[0], col)]
    def tell(what, value, wrong): say[what] = value; bad.extend([what] if wrong else [])
    H = Cast(np.concatenate(of(ASPHALT))[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3, 3)); err = [0.]          # against the finished asphalt, every 25 cm along each line
    for (P, *_), l in zip(L, length): s = np.r_[0, np.cumsum(dist(P[1:, :2], P[:-1, :2]))]; x = np.arange(.1, l-.05, .25); q = np.c_[[np.interp(x, s, P[:, i]) for i in range(3)]].T; err.append(np.nanmin(np.abs(H(q[:, :2])-q[:, 2:]), 1).max())
    tell('off the deck', f'{max(err)*1000:.0f} mm', max(err) > .02)
    dash = [(P, l) for (P, _, w), l in zip(L, length) if w == .12 and l < 3.2]; whole = [l for _, l in dash if l > 2.9] or [0]; gaps = []
    for P, _ in dash:                                                # to the next one along the same line, whichever way its road is drawn
        u = unit(P[-1, :2]-P[0, :2]); v = np.array([q[i, :2] for q, _ in dash for i in (0, -1)])-P[-1, :2]; x, y = v@u, np.abs(v@[-u[1], u[0]]); k = (x > .05) & (x < 12) & (y < .9); gaps += [x[k].min()] if k.any() else []
    gaps = gaps or [0]
    if dash: tell('dashes', f'{len(dash)} of {min(whole):.2f} to {max(whole):.2f} m, gaps {min(gaps):.2f} to {max(gaps):.2f} m', max(abs(min(whole)-3), abs(max(whole)-3)) > .02 or max(6-min(gaps), max(gaps)-6) > .6)
    step = []
    for A in R:
        for B in R:
            for n in {A.node0, A.node1} & {B.node0, B.node1}:
                i, j = (-1 if S.node1 == n else 0 for S in (A, B))
                if A is B or not A.on.any() or A.w.name != B.w.name or (A.t[i]@B.t[j])*(1 if i == j else -1) > -.5: continue
                few, many = sorted(([(c[x], k) for c, ok, k, _, _, edge in own(S) if ok[x] and not edge] for S, x in ((A, i), (B, j))), key=len); step += [min([np.hypot(*(p-q)) for q, m in many if m == k] or [9]) for p, k in few]
    if step: tell('steps at joints', f'{max(step)*1000:.0f} mm', max(step) > .05)
    laid = {(k, d): shapely.union_all([line(P) for (P, q, w), l in zip(L, length) if q == k and (w == .12 and l < 3.2) == d] or [shapely.Point(-9e5, 0)]) for k in ('white', 'yellow', 'green') for d in (True, False)}; lost = []
    for S in R:                                                      # is there a line wherever there should be one? A ramp has its own once it is 14 m from the middle of any other road; as far from it a road has those at its edge
        if not (S.on.any() and S.sane): continue
        alone = np.min([shapely.distance(shapely.points(S.p), B.g) for B in R if B.chain != S.chain and id(B) not in S.mates] or [np.full(len(S.d), 99.)], 0) > 14
        for c, ok, k, w, d, edge in own(S): m = S.on & (alone | (S.chain not in ramps and not edge)) & np.array([ok[np.abs(S.d-x) < (9 if d else .1)].all() for x in S.d]); lost += c[m & (shapely.distance(shapely.points(c), laid[k, d]) > (3.7 if d else .1))].round(1).tolist()
        if all(S.twin): c = S.at[1, 0]; lost += c[S.on & (shapely.distance(shapely.points(c), laid['yellow', False]) > 4.7)].round(1).tolist()
    tell('lines missing', f'{len(lost)} {lost[:3] or ""}', lost)
    T = shapely.STRtree([line(P) for P, *_ in L]); mid = [shapely.line_interpolate_point(line(P), .5, normalized=True) for P, *_ in L]; n = sum(i != j and abs(L[i][0][:, 2].mean()-L[j][0][:, 2].mean()) < 4 for i, j in zip(*T.query(mid, predicate='dwithin', distance=.1))); tell('painted twice', n, n > 0)
    A = [line(P).buffer(w/2, cap_style='flat') for P, _, w in L]; n = [np.round(shapely.get_coordinates(A[i].centroid)[0], 1).tolist() for i, j in zip(*shapely.STRtree(A).query(A, predicate='intersects')) if i < j and abs(L[i][0][:, 2].mean()-L[j][0][:, 2].mean()) < 4 and shapely.intersection(A[i], A[j]).area > .05]; tell('stripes on each other', f'{len(n)} {n[:3] or ""}', n)
    edges = [q[[0, 1]] for Q in of(WHITE, old) for q in Q]; mine = [P for (P, k, w), l in zip(L, length) if k != 'green' and not (w == .12 and l < 3.2)]; solid = mine+edges; T = shapely.STRtree([line(P) for P in solid]); hit = {True: set(), False: set()}; near = lambda S, q, P: abs(S.guide[dist(S.p, q).argmin()]-P[dist(P[:, :2], q).argmin(), 2]) < 2
    for i, j in zip(*T.query([line(q) for *_, q in cars], predicate='intersects')): x = shapely.get_coordinates(shapely.intersection(line(cars[i][2]), line(solid[j])))[0]; hit[bool(j < len(mine))] |= {i} if near(cars[i][0], x, solid[j]) else set()
    tell('cars over a solid line', f'{len(hit[True])} (over an edge of pack.py: {len(hit[False])})', hit[True])
    for c in ramps:                                                  # a car 1.8 m wide on its way between the ramp and the lane next to it; into the lanes beyond it changes lanes, over the dashes
        V = {}; [V.setdefault(tuple(q[0].round(1)), q) for q in sorted((q for S, _, q in cars if S.chain == c), key=lambda q: line(q).length)]; W = shapely.union_all([line(q) for q in V.values()]).buffer(.9); n = [sum(W.intersects(line(P)) for P in some) for some in ([P for P, k, _ in L if k != 'green'], edges)]; tell(f'paint in the way to or from ramp {c}', f'{n[0]} (edges of pack.py: {n[1]})', n[0])
    yellow = shapely.union_all([line(P) for P, k, _ in L if k == 'yellow'] or [shapely.Point(-9e5, 0)]); n = sum(int((shapely.distance(shapely.points(Q.mean(1)[:, :2]), yellow) > .05).sum()) for Q in of(YELLOW)); tell('pieces left of the old yellow lines', n, n and all(S.sane for S in R))
    close, wrong, tight = faults(cars, L, R); tell('lane centres under 1 m from a line', f'{len(close)} of {sum(len(q) for *_, q in cars)} {close[:3] or ""}', close); tell('yellow inside one direction', f'{len(wrong)} {wrong[:3] or ""}', wrong)
    if tight: tell('not the paint: metres where lanes.py has cars of both directions less than 2.4 m apart', f'{len(tight)//2} {tight[:2]}', False)
    return say, bad
def toy(out):
    """The decks are drawn by bridges/pack.py itself, over flat ground."""
    from PIL import Image, ImageDraw
    from pipeline.bridges import pack
    pics, wrong, far = [], [], shapely.Point(-9e5, -9e5); ground = dict(terrain=lambda q: np.zeros(len(q)), wet=lambda q: np.zeros(len(q), bool), below=far, fp=far, span=far)
    for title, R, D, box, ramps in made():
        M = pack.Mesh(); [pack.build(M, SimpleNamespace(**ground, decks=D), o) for o in D]; old = len(M.Q); L, known = paint(R, D); pack.repaint(M, D, L, known, (0, 0)); cars = drive(R); say, bad = measure(M, old, L, R, cars, ramps); wrong += bad; pics.append((title, look(M, cars, None, box))); print(title); [print('     WRONG' if k in bad else '         ', k+':', v) for k, v in say.items()]
    im = Image.new('RGB', (1800, sum(p.height+34 for _, p in pics)), (255, 255, 255)); G = ImageDraw.Draw(im); y = 0
    for title, p in pics: G.text((8, y+4), title, fill=(0, 0, 0), font_size=22); im.paste(p, (0, y+34)); y += p.height+34
    im.save(out); print(f'{len(wrong)} things wrong' if wrong else 'all as it should be', '|', out); return int(bool(wrong))
if __name__ == '__main__':
    if '--toy' in sys.argv: sys.exit(toy(sys.argv[sys.argv.index('--toy')+1]))
    L, _, R, D = plan(sys.argv[1]); cars = drive(R); near_, wrong, tight = faults([c for c in cars if c[0].sane], L, R); print(sys.argv[1], {k: (sum(q == k for _, q, _ in L), f'{sum(shapely.length(shapely.linestrings(P[:, :2])) for P, q, _ in L if q == k):.0f} m') for k in ('white', 'yellow', 'green')}, f'| lane centres under 1 m from a line: {len(near_)}', near_[::max(len(near_)//6, 1)], f'| yellow inside one direction: {len(wrong)}', wrong[:6], f'| not the paint, metres where lanes.py has cars of both directions less than 2.4 m apart: {len(tight)//2}', tight[::max(len(tight)//6, 1)])
    if len(sys.argv) > 3:
        from pipeline.bridges.pack import ASPHALT, Mesh, stripes
        M = Mesh(); e, n, s = map(float, sys.argv[3].split(',')); c = np.array(parse(sys.argv[1])); M.Q, M.C = [np.zeros((0, 4, 3))], [np.zeros((0, 3))]
        for o in roads(D): xs, zs = grid(o); E = [np.c_[o['p']+o['n']*x, z] for x, z in zip(xs, zs)]; [M.band(a, b, ASPHALT) for a, b in zip(E[:-1], E[1:])]
        stripes(M, D, L, c); look(M, [(*k, q-c) for *k, q in cars], sys.argv[2], (e-s/2-c[0], n-s/2-c[1], e+s/2-c[0], n+s/2-c[1]))
