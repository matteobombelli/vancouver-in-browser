"""A SeaBus terminal, shared by seabus-terminal (Waterfront) and lonsdale-quay: an E with two slips; people wait on the wide platform between them and get off over the two outer arms.
Real: the plan, the roof with its slots (scan), the slips, where the boats lie. Invented: gates, posts, benches, lamps; which side one gets on is taken from the shape. pipeline/life/rides_*.py reads `berths` and `ways` of the cards, so boats, gates and passengers fit."""
import numpy as np, shapely
from scipy.spatial import cKDTree
from kit import local
from shapes import Frame, prism, ccw, UP
from pipeline.common.scan import read
HALF, LONG, DOORS, FLOOR = 6.45, 17.7, (-8.5, -3., 3., 8.5), 2.93          # of a slip: half its width, metres from the boat's middle to its head; doors of a boat (as rides_water.py); the floor beside a boat
CONC, PALE, STEEL, GLASS, GREY, WHITE, YELLOW, DARK = (168, 164, 156), (216, 216, 210), (200, 204, 206), (86, 112, 122), (112, 116, 120), (226, 226, 222), (228, 188, 44), (20, 22, 25)
def terminal(m, o, head, plan, slips, shore, ways, fascia, land=FLOOR, slope=(0, 1), clear=3.2, paint='paint', lamp='warm', deep=1.05):
    """o: a map point; head: out to sea; the rest in metres ahead (u) and to the right (v) of o. plan: outline of the roof (map). slips: [(u, v) of the boat's middle, side with the waiting platform (1 = right)]. shore: u of the wall on the land side; ways: [(v, 'in', 'out' or 'both')], doors in it, each with a dark passage `deep` m long. land: height of the floor there, sloping to FLOOR between the two u of `slope`. -> what the card says about it"""
    F = Frame(m, *o, head); swap = lambda f: lambda c: f(np.asarray(c))[:, ::-1]; to, back = local(o, head); to, back = swap(to), (lambda c, b=back: b(np.asarray(c)[:, ::-1])); G = shapely.transform(shapely.geometry.polygon.orient(plan), to); box = shapely.box; P = lambda u, v, z: F.at(u, v, z); up = lambda u: land+(FLOOR-land)*float(np.clip((u-slope[0])/(slope[1]-slope[0]), 0, 1))
    # ---- the roof: its height from the scan
    b = plan.bounds; p = read(b); q = to(np.c_[p.x, p.y]); k = p.z > FLOOR+clear-1.2; q, z = q[k], p.z[k]; tree = cKDTree(q); u0, v0, u1, v1 = G.bounds; lo, hi = np.percentile(z, [1, 99.5]); U, V = np.arange(u0-1, u1+5, 4.), np.arange(v0-1, v1+3, 2.6); H = np.clip(np.median(z[tree.query(np.stack(np.meshgrid(U, V, indexing='ij'), -1).reshape(-1, 2), 14)[1]], 1).reshape(len(U), len(V)), lo, hi)
    def hat(u, v): i, j = np.clip((u-U[0])/4, 0, len(U)-1.001), np.clip((v-V[0])/2.6, 0, len(V)-1.001); a, c = int(i), int(j); s, t = i-a, j-c; return float(H[a, c]*(1-s)*(1-t)+H[a+1, c]*s*(1-t)+H[a, c+1]*(1-s)*t+H[a+1, c+1]*s*t)
    for u in U[:-1]:
        for v in V[:-1]:
            for t in (((u, v), (u+4, v), (u+4, v+2.6)), ((u, v), (u+4, v+2.6), (u, v+2.6))):
                for part in shapely.get_parts(shapely.intersection(shapely.Polygon(t), G)):
                    if part.geom_type != 'Polygon' or part.area < .03: continue
                    r = list(part.exterior.coords)[:-1]
                    for i in range(1, len(r)-1): X = [P(*x, hat(*x)) for x in (r[0], r[i], r[i+1])]; m.tri(*X, GREY, 'metal', UP); m.tri(*[(x, y, h-.32) for x, y, h in X], PALE, 'panels', (0, 0, -1))
    rim = np.array(ccw(G)); rim = np.array(shapely.Polygon(rim).exterior.segmentize(4).coords)
    for a, c in zip(rim, rim[1:]):
        e = c-a; L = np.hypot(*e)
        if L > .1: n = F.u*e[1]/L-F.v*e[0]/L; m.quad(P(*a, hat(*a)-.42), P(*c, hat(*c)-.42), P(*c, hat(*c)+.14), P(*a, hat(*a)+.14), fascia, paint, (*n, 0))
    # ---- the floor: down into the slips, a yellow line along every berth
    wet = shapely.union_all([box(u-LONG, v-HALF, u+60, v+HALF) for (u, v), _ in slips]); inner = G.buffer(-.35, join_style='mitre'); floor = inner.difference(wet); line = shapely.union_all([box(u-LONG-.55, v-HALF-.55, u+LONG, v+HALF+.55) for (u, v), _ in slips]).intersection(floor)
    def lay(g, col, mat):
        cuts = [-99, *slope, 99]
        for a, c in zip(cuts, cuts[1:]):
            for t in shapely.get_parts(shapely.intersection(g, box(a, -99, c, 99))):
                if t.geom_type == 'Polygon' and t.area > .02:
                    for x in shapely.get_parts(shapely.constrained_delaunay_triangles(t)): m.tri(*[P(u, v, up(u)) for u, v in x.exterior.coords[:3]], col, mat, UP)
    lay(floor.difference(line), CONC, 'cast'); lay(line, YELLOW, paint)
    for g in shapely.get_parts(floor):
        for ring in (g.exterior, *g.interiors):
            r = np.array(shapely.segmentize(ring, 6).coords); s = 1 if ring.is_ccw else -1
            for a, c in zip(r, r[1:]): e = (c-a)*s; m.quad(P(*a, -.9), P(*c, -.9), P(*c, up(c[0])), P(*a, up(a[0])), (138, 134, 126), 'cast', (*(F.u*e[1]-F.v*e[0]), 0))
    # ---- glass round the halls; along the berths a railing, with a gate for every door of a boat
    side = 1.75; hall = G.buffer(-1.2, join_style='mitre').difference(shapely.union_all([box(u-LONG-1.2, v-HALF-side, u+60, v+HALF+side) for (u, v), _ in slips])).intersection(box(shore, -99, 99, 99)); gates = [((u+d, v+s*(HALF+side)), s) for (u, v), _ in slips for d in DOORS for s in (-1, 1)]; doors = [(shore, v) for v, _ in ways]
    for g in shapely.get_parts(hall):
        if g.area < 30: continue
        r = ccw(g)
        for a, c in zip(r, np.roll(r, -1, 0)):
            e = c-a; L = np.hypot(*e); d = e/L; n = (*(F.u*d[1]-F.v*d[0]), 0); at = lambda t, h, a=a, d=d: P(*(a+d*t), h); glass = lambda t0, t1, z0=None: m.quad(at(t0, up((a+d*t0)[0])-.02 if z0 is None else z0), at(t1, up((a+d*t1)[0])-.02 if z0 is None else z0), at(t1, hat(*(a+d*t1))-.3), at(t0, hat(*(a+d*t0))-.3), GLASS, 'glass', n)
            if L < .3: continue
            quay = min((abs(abs((a+c)[1]/2-v)-HALF-side) for (_, v), _ in slips)) < .1 and abs(d[0]) > .9; holes = sorted((float((np.array(x)-a)@d), w) for x, w in [(x, 1.3) for x, _ in gates]+[(x, 1.35) for x in doors] if abs((np.array(x)-a)@np.array([-d[1], d[0]])) < .3 and w < (np.array(x)-a)@d < L-w); t = 0.
            for c_, w in [*holes, (L, 0)]:
                k = max(1, round((c_-w-t)/2.4)); T = np.linspace(t, c_-w, k+1)
                for x, y in zip(T, T[1:]):
                    if not quay: glass(x, y); continue
                    ga, gc = (up((a+d*w_)[0]) for w_ in (x, y)); m.quad(at(x+.06, ga+.1), at(y-.06, gc+.1), at(y-.06, gc+1.), at(x+.06, ga+1.), GLASS, 'glass', n); m.tube(at(x, ga+1.08), at(y, gc+1.08), .035, .035, STEEL, 'metal', 4)
                for x in T[1:-1] if len(T) > 2 else (): h = a+d*x; m.tube(at(x, up(h[0])), at(x, up(h[0])+1.08 if quay else hat(*h)-.3), .05, .05, STEEL, 'metal', 4)
                for x in ({t, c_-w} if holes else {t}): h = a+d*x; m.tube(at(x, up(h[0])), at(x, hat(*h)-.3), .08, .08, STEEL, 'metal', 6)
                if w: zf = up((a+d*c_)[0]); [glass(x, x+w, zf+2.45) for x in (c_-w, c_) if not quay]; m.tube(at(c_-w, zf+2.45), at(c_+w, zf+2.45), .09, .09, STEEL, 'metal', 6)
                t = c_+w
    for u, v in doors:          # the way on to the street: a dark passage behind each door
        z = up(u); a, c = u-deep, u; m.quad(P(a, v-1.35, z), P(a, v+1.35, z), P(a, v+1.35, z+2.45), P(a, v-1.35, z+2.45), DARK, 'panels', (*F.u, 0)); m.quad(P(a, v-1.35, z+2.45), P(c, v-1.35, z+2.45), P(c, v+1.35, z+2.45), P(a, v+1.35, z+2.45), DARK, 'panels', (0, 0, -1)); [m.quad(P(a, v+s*1.35, z), P(c, v+s*1.35, z), P(c, v+s*1.35, z+2.45), P(a, v+s*1.35, z+2.45), (70, 74, 78), 'panels', (*(F.v*-s), 0)) for s in (-1, 1)]
    # ---- posts, benches, lamps, fenders
    keep = shapely.union_all([box(u-LONG-4, v-HALF-6.2, u+60, v+HALF+6.2) for (u, v), _ in slips]); (ua, va), (ub, vb) = slips[0][0], slips[1][0]; mid = (va+vb)/2; ends = max(x for x, _ in G.exterior.coords)
    for u in np.arange(max(ua, ub)-LONG+3, ends-3, 7.5):
        for v in (mid-2.9, mid+2.9):
            if hall.buffer(-.6).contains(shapely.Point(u, v)): m.tube(P(u, v, up(u)), P(u, v, hat(u, v)-.3), .14, .14, WHITE, 'metal', 8)
        if hall.buffer(-1).contains(box(u+1.6, mid-.5, u+5.4, mid+.5)): F.box(u+1.6, u+5.4, mid-.46, mid+.46, up(u)+.36, up(u)+.45, (150, 112, 74), 'board', bottom=True); [F.box(x-.05, x+.05, mid-.4, mid+.4, up(u), up(u)+.36, STEEL, 'metal') for x in (u+2, u+5)]; F.box(u+1.6, u+5.4, mid-.03, mid+.03, up(u)+.45, up(u)+.85, (150, 112, 74), 'board')
    for u in np.arange(shore+3, ends-1.5, 5.):
        for v in np.arange(np.floor(v0)+3, v1-1.5, 4.6):
            if hall.contains(box(u-.9, v-.2, u+.9, v+.2)): X = [P(x, y, hat(x, y)-.36) for x, y in ((u-.8, v-.1), (u+.8, v-.1), (u+.8, v+.1), (u-.8, v+.1))]; m.quad(*X, (255, 240, 214), lamp, (0, 0, -1))
    for (u, v), _ in slips:
        for x in np.arange(u-LONG+2, u+LONG-1, 4.4):
            for s in (-1, 1):
                if floor.distance(shapely.Point(x, v+s*(HALF+.1))) < .1: m.tube(P(x, v+s*(HALF-.05), -.6), P(x, v+s*(HALF-.05), FLOOR-.25), .13, .13, (34, 36, 38), 'cast', 6)
    point = lambda u, v: [round(float(x), 2) for x in F.xy(u, v)]
    return dict(berths=[[*point(*c), round(head, 1), s] for c, s in slips], ways=[[*point(shore-.3, v), round(up(shore), 2), k] for v, k in ways]), F, hat
