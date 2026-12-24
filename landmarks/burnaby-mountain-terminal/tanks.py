"""Storage tanks for the oil terminals of Burnaby (also used by burnaby-refinery, shellburn-terminal, westridge-terminal): circle, rim, roof and kind of roof of each tank read from the scan."""
import pathlib, sys, numpy as np, shapely
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes')]
from shapes import *
from kit import smooth, ground, bar, rail, card, plan, gallery, lathe, called, grime, top
def vec(name, box, columns=None):
    """Rows of a map table inside a box (e0, n0, e1, n1)."""
    import geopandas as gpd
    g = gpd.read_parquet(ROOT/f'data/work/vec/{name}.parquet', columns=columns); return g[g.intersects(shapely.box(*box))]

def ring_of(q):
    """Centre and radius of a mapped round outline."""
    x0, y0, x1, y1 = q.bounds; return (x0+x1)/2, (y0+y1)/2, (x1-x0+y1-y0)/4
def fit(e, n, r, seek=None):
    """The tank near (e, n) with radius about r as the scan has it -> dict(e, n, r, foot, rim, edge, mid) or None. Mapped outlines lie up to 8 m off."""
    w = seek or max(4., .45*r)+2; p = read((e-r-w-6, n-r-w-6, e+r+w+6, n+r+w+6)); d = np.hypot(p.x-e, p.y-n); g = p.classification == 2
    if g.sum() < 20: return None
    foot = float(np.median(p.z[g & (d < r+w+4)])); k = (d < r+w) & (p.z > foot+1.6); x, y, z = p.x[k], p.y[k], p.z[k]
    if k.sum() < 40: return None
    a = np.hypot(x-e, y-n) < r*1.05; hi = float(np.percentile(z[a], 97)) if a.sum() > 20 else float(np.percentile(z, 97)); up = z > foot+.5*(hi-foot); q = np.c_[x, y][up]
    # outermost high point of every direction, then the circle most of them lie on
    best = (0, None); rng = np.random.default_rng(1); c = np.array([e, n])
    for turn in range(3):
        t = np.arctan2(q[:, 1]-c[1], q[:, 0]-c[0]); s = ((t+np.pi)/(2*np.pi)*90).astype(int) % 90; rr = np.hypot(*(q-c).T); far = [np.flatnonzero(s == i)[rr[s == i].argmax()] for i in np.unique(s)]; E = q[far]
        for _ in range(600):
            A = E[rng.choice(len(E), 3, replace=False)]; M = np.c_[2*A, np.ones(3)]
            if abs(np.linalg.det(M)) < 1e-6: continue
            u = np.linalg.solve(M, (A**2).sum(1)); R = np.sqrt(max(u[2]+u[0]**2+u[1]**2, 0))
            if not .8*r-1 < R < 1.25*r+1.5 or np.hypot(u[0]-e, u[1]-n) > w: continue
            m = (abs(np.hypot(*(E-u[:2]).T)-R) < .35).sum()
            if m > best[0]: best = (m, (*u[:2], R), E, u[:2])
        if best[1] is None: return None
        c = np.array(best[1][:2])
    E = best[2]; cx, cy, R = best[1]
    for _ in range(5):
        k = abs(np.hypot(E[:, 0]-cx, E[:, 1]-cy)-R) < .4; A = E[k]
        if k.sum() < 6: break
        u = np.linalg.lstsq(np.c_[2*A, np.ones(len(A))], (A**2).sum(1), rcond=None)[0]; cx, cy, R = u[0], u[1], np.sqrt(u[2]+u[0]**2+u[1]**2)
    d = np.hypot(p.x-cx, p.y-cy); at = lambda a, b, s: (lambda v: float(np.percentile(v, s)) if len(v) else np.nan)(p.z[(d >= a*R) & (d < b*R)])
    base = p.z[g & (d > R+.5) & (d < R+5)]
    return dict(e=float(cx), n=float(cy), r=float(R), foot=float(np.percentile(base, 20)) if len(base) else foot, rim=at(.93, 1.03, 93), edge=at(.72, .9, 50), mid=at(0, .22, 50), half=at(.45, .6, 50), share=best[0]/90)
PAINT, ALU, DECK, STEEL, CONC, PIPE = (224, 229, 229), (168, 176, 182), (150, 150, 146), (150, 154, 156), (166, 162, 152), (196, 198, 196)
def mesh(): return Mesh(('paint', .55, .08, None), ('alu', .38, .55, None), ('steel', .55, .4, None), ('cast', .92, 0, None), ('lamp', .5, 0, (1.6, 1.3, .85)), ('pipe', .45, .35, None), ('glass', .1, .4, None))
def shade(c, k): return tuple(min(255, int(x*k)) for x in c)
def tank(m, e, n, r, foot, rim, roof='cone', peak=None, deck=None, col=PAINT, top_col=None, stair=None, sides=None, pipe=None, small=False):
    """One upright tank. foot, rim: heights of its base and of the top of its wall. roof: 'cone' (flat cone with its peak at `peak`), 'dome' (faceted aluminium) or 'float' (a deck at height `deck` that rides on the oil inside an open wall).
    stair, pipe: direction in degrees (0 = east, anticlockwise) where the stairs start and where the pipes leave."""
    s = sides or (44 if r > 16 else 32 if r > 8 else 20 if r > 3.5 else 12); A = np.arange(s+1)*2*np.pi/s; X = lambda a, q, z: (e+q*np.cos(a), n+q*np.sin(a), z); z0 = min(foot, *(ground(*X(a, r+.3, 0)[:2]) for a in A[:-1:max(1, s//8)]))-.6
    top_col = top_col or col; w = shade(col, .97)
    for i, (a, b) in enumerate(zip(A, A[1:])):
        o = (np.cos((a+b)/2), np.sin((a+b)/2), 0); m.quad(X(a, r, z0), X(b, r, z0), X(b, r, rim), X(a, r, rim), w, 'paint', o)
        if r > 8 and i % 2 == 0: c = A[i+2]; q = r+.55; m.quad(X(a, q, z0), X(c, q, z0), X(c, q, foot+.25), X(a, q, foot+.25), CONC, 'cast', o); m.quad(X(a, r-.3, foot+.25), X(c, r-.3, foot+.25), X(c, q, foot+.25), X(a, q, foot+.25), CONC, 'cast', UP)
        if roof == 'float':
            m.quad(X(a, r-.06, deck), X(b, r-.06, deck), X(b, r-.06, rim), X(a, r-.06, rim), shade(col, .78), 'paint', (-o[0], -o[1], 0)); m.quad(X(a, r-.06, rim), X(b, r-.06, rim), X(b, r+.5, rim), X(a, r+.5, rim), STEEL, 'steel', UP)
            m.quad(X(a, r+.5, rim-.25), X(b, r+.5, rim-.25), X(b, r+.5, rim), X(a, r+.5, rim), STEEL, 'steel', o); m.quad(X(a, r-1.6, deck+.45), X(b, r-1.6, deck+.45), X(b, r-.06, deck+.45), X(a, r-.06, deck+.45), shade(DECK, 1.12), 'paint', UP)
            m.quad(X(a, r-1.6, deck), X(b, r-1.6, deck), X(b, r-1.6, deck+.45), X(a, r-1.6, deck+.45), shade(DECK, .8), 'paint', (-o[0], -o[1], 0)); m.tri(X(a, r-1.6, deck), X(b, r-1.6, deck), (e, n, deck), DECK, 'paint', UP)
        elif roof == 'cone':
            q = r+.12; m.quad(X(a, q, rim), X(b, q, rim), X(b, q, rim+.18), X(a, q, rim+.18), STEEL, 'steel', o); m.tri(X(a, q, rim+.18), X(b, q, rim+.18), (e, n, peak), shade(top_col, 1 if i % 4 < 2 else .985), 'paint', UP)
        else:
            q = r+.2; m.quad(X(a, q, rim-.3), X(b, q, rim-.3), X(b, q, rim+.25), X(a, q, rim+.25), STEEL, 'steel', o)
    if roof == 'dome':                                                             # flat aluminium triangles between struts, part of a ball
        H = peak-rim; R = (r*r+H*H)/2/H; k = max(12, s//2); rows = 6; ring = lambda j: [(lambda a, q: X(a, q, peak-R+np.sqrt(max(R*R-q*q, 0))))((i+(j % 2)/2)*2*np.pi/k, r*np.sin(j/rows*np.arcsin(min(r/R, 1)))/min(r/R, 1)) for i in range(k)]
        Z = [ring(j) for j in range(rows+1)]
        for j in range(1, rows):
            for i in range(k):
                u, v = Z[j], Z[j+1]; h = (i+1) % k; f = (i if j % 2 else i-1) % k; tint = lambda q: shade(top_col, .93+.12*((q*7+j*5+i*3) % 5)/4)
                m.tri(v[i], v[h], u[i] if j % 2 == 0 else u[h], tint(0), 'alu', UP); m.tri(u[i], u[h], v[(i+1) % k] if j % 2 == 0 else v[i], tint(1), 'alu', UP) if j % 2 == 0 else m.tri(u[i], u[h], v[i], tint(1), 'alu', UP)
        for i in range(k): m.tri(Z[1][i], Z[1][(i+1) % k], (e, n, peak), top_col, 'alu', UP); 
        if s > k: c = [X(a, r+.05, rim+.02) for a in A]; m.cap(shapely.Polygon([q[:2] for q in c]), rim+.02, STEEL, 'steel')
        cylinder(m, (e, n), 1.1, peak-.3, peak+.8, STEEL, 'steel', 8, .3)
    elif roof == 'cone' and r > 3:
        for t, q in ((.7, .12), (2.3, .62), (4.1, .66)): x = X(t, r*q, 0); z = rim+.18+(peak-rim-.18)*(1-q); cylinder(m, x[:2], .35, z-.1, z+.9, STEEL, 'steel', 6, .2)
    h = rim-foot
    if stair is None: stair = (e*7+n*3) % 360
    if h > 6 and not (small or r < 4):                                             # stairs that wind up the wall to a landing at the rim
        L = h/.84; a0 = np.radians(stair); turn = L/(r+.5); k = max(5, round(L/1.9)); P = lambda i, q, d=0: X(a0+turn*i/k, r+q, foot+h*i/k+d); TR = (120, 126, 128)
        for i in range(k):
            mid = P(i+.5, 1); o = (np.cos(a0+turn*(i+.5)/k), np.sin(a0+turn*(i+.5)/k), 0); m.quad(P(i, .1), P(i+1, .1), P(i+1, .95), P(i, .95), TR, 'steel', UP); m.quad(P(i, .1, -.2), P(i+1, .1, -.2), P(i+1, .95, -.2), P(i, .95, -.2), shade(TR, .7), 'steel', (0, 0, -1))
            m.quad(P(i, .95, -.25), P(i+1, .95, -.25), P(i+1, .95, .08), P(i, .95, .08), TR, 'steel', o); m.tube(P(i, .95, 1.1), P(i+1, .95, 1.1), .04, .04, STEEL, 'steel', 3); i % 2 or m.tube(P(i, .95), P(i, .95, 1.1), .035, .035, STEEL, 'steel', 3)
        a1 = a0+turn; g = 4; B = [a1+i*3.2/r/g for i in range(g+1)]
        for a, b in zip(B, B[1:]): m.quad(X(a, r-.6, rim+.2), X(b, r-.6, rim+.2), X(b, r+1.1, rim+.2), X(a, r+1.1, rim+.2), TR, 'steel', UP); m.quad(X(a, r+.1, rim+.05), X(b, r+.1, rim+.05), X(b, r+1.1, rim+.05), X(a, r+1.1, rim+.05), shade(TR, .7), 'steel', (0, 0, -1)); m.tube(X(a, r+1.1, rim+1.3), X(b, r+1.1, rim+1.3), .04, .04, STEEL, 'steel', 3); m.tube(X(a, r+1.1, rim+.1), X(a, r+1.1, rim+1.3), .03, .03, STEEL, 'steel', 3)
        if roof == 'float' and rim-deck > 1.5:                                     # the ladder that rolls on the floating deck
            u = np.array([np.cos(a1), np.sin(a1)]); v = np.array([-u[1], u[0]]); q = max(r-np.sqrt(max((min(r*1.5, 24))**2-(rim-deck)**2, 1)), -r*.6); G = lambda q, o, z: (e+u[0]*q+v[0]*o, n+u[1]*q+v[1]*o, z)
            m.quad(G(r-.3, -.45, rim+.1), G(r-.3, .45, rim+.1), G(q, .45, deck+.5), G(q, -.45, deck+.5), TR, 'steel', UP); m.quad(G(r-.3, -.45, rim-.1), G(r-.3, .45, rim-.1), G(q, .45, deck+.3), G(q, -.45, deck+.3), shade(TR, .7), 'steel', (0, 0, -1))
            for o in (-.45, .45): m.tube(G(r-.3, o, rim+1.1), G(q, o, deck+1.5), .04, .04, STEEL, 'steel', 3); m.quad(G(r-.3, o, rim-.12), G(q, o, deck+.28), G(q, o, deck+.55), G(r-.3, o, rim+.15), TR, 'steel', (*(v*np.sign(o)), 0))
    elif h > 4 and r > 1.5:                                                        # a caged ladder on a small one
        u = np.array([np.cos(np.radians(stair)), np.sin(np.radians(stair))]); v = np.array([-u[1], u[0]]); c = np.array((e, n))+u*(r+.35)
        for o in (-.3, .3): m.tube((*(c+v*o), foot), (*(c+v*o), rim+1), .05, .05, STEEL, 'steel', 3)
        for z in np.arange(foot+2.5, rim+.5, 1.6): [m.tube((*(c+v*np.sin(t)*.45+u*(1-np.cos(t))*.4), z), (*(c+v*np.sin(t+1.57)*.45+u*(1-np.cos(t+1.57))*.4), z), .03, .03, STEEL, 'steel', 3) for t in (-3.14/2, 0)]
    if pipe is not None:                                                           # filling lines with a valve, off through the bund
        u = np.array([np.cos(np.radians(pipe)), np.sin(np.radians(pipe))]); v = np.array([-u[1], u[0]])
        for o, q in ((-1.1, .38), (.9, .3)):
            a, b = np.array((e, n))+u*(r-.1)+v*o, np.array((e, n))+u*(r+7)+v*o; z = foot+1.0; m.tube((*a, z), (*b, z), q, q, PIPE, 'paint', 6); m.tube((*b, z), (*(b+u*.01), ground(*b)-.5), q, q, PIPE, 'paint', 6); c = a+u*2.2; cylinder(m, c, q*1.7, z-q*1.6, z+q*1.6, (70, 110, 150), 'steel', 8); m.tube((*c, z), (*c, z+1.5), .07, .07, STEEL, 'steel', 4)
def bullet(m, a, b, r, z, col=PAINT, sides=10, legs=True):
    """A lying pressure tank from a to b (map points), its axis at height z, on two concrete saddles."""
    a, b = np.array(a, float), np.array(b, float); d = (b-a)/np.hypot(*(b-a)); L = np.hypot(*(b-a)); st = [(0, .02), (.35*r, .72), (r, 1), (L-r, 1), (L-.35*r, .72), (L, .02)]; T = np.arange(sides+1)*2*np.pi/sides; v = np.array([d[1], -d[0]]); X = lambda t, k, u: (*(a+d*u+v*r*k*np.cos(t)), z+r*k*np.sin(t))
    for (u0, k0), (u1, k1) in zip(st, st[1:]):
        for t0, t1 in zip(T, T[1:]): t = (t0+t1)/2; m.quad(X(t0, k0, u0), X(t1, k0, u0), X(t1, k1, u1), X(t0, k1, u1), col, 'paint', (*(v*np.cos(t)+d*(k0-k1)), np.sin(t)))
    for u in (L*.22, L*.78) if legs else (): c = a+d*u; F = Frame(m, *c, np.degrees(np.arctan2(*d))); F.box(-.35, .35, -r*.8, r*.8, ground(*c)-.6, z-r*.55, CONC, 'cast')
def rack(m, pts, w=5., tiers=(-2.4, 0), pipes=5, step=7., high=None, r=(.16, .3, .22, .12, .26), col=(140, 146, 148), hue=None, foot=None, brace=3):
    """A pipe rack: steel bents every `step` metres along map points with pipes on every tier. tiers: heights below its top; high: its height over the ground (else read from the scan)."""
    hue = hue or [(188, 192, 192), (170, 176, 178), (206, 206, 200), (150, 128, 104), (178, 184, 186)]; P = [np.array(q[:2], float) for q in pts]; Z = [q[2] if len(q) > 2 else ground(*q[:2])+high if high else (top(*q[:2], w*.45, 60, 1.5) or ground(*q[:2])+4.5) for q in pts]; k = 0
    for a, b, za, zb in zip(P, P[1:], Z, Z[1:]):
        L = np.hypot(*(b-a)); d = (b-a)/L; v = np.array([d[1], -d[0]]); n = max(1, round(L/step))
        for i in range(n+(b is P[-1])):
            c = a+(b-a)*i/n; z = za+(zb-za)*i/n; g = (foot(*c) if foot else ground(*c))-.4; A, B = c-v*w/2, c+v*w/2
            for q in (A, B): m.tube((*q, g), (*q, z+.2), .13, .13, col, 'steel', 4)
            for t in tiers: m.tube((*A, z+t-.35), (*B, z+t-.35), .14, .14, col, 'steel', 4)
            if brace and i % brace == 1: m.tube((*A, g+.5), (*B, z+min(tiers)-.4), .06, .06, col, 'steel', 3)
        for t in tiers:
            for j in range(pipes): k += 1; o = v*(w*(j+.5+.2*np.sin(k*2.7))/pipes-w/2); q = r[k % len(r)]; m.tube((*(a+o), za+t+q-.2), (*(b+o), zb+t+q-.2), q, q, hue[(k*7) % len(hue)], 'pipe', 4 if q < .25 else 5)
def barge(m, e, n, head, L, W, deck, hull=(58, 62, 70), house=None, low=.2, top_=(120, 78, 62), gear=True):
    """A flat oil barge with raked ends, a coaming, pipes and hatches on deck."""
    F = Frame(m, e, n, head); q = [(-L/2, -W/2*.8), (-L/2+4, -W/2), (L/2-4, -W/2), (L/2, -W/2*.8), (L/2, W/2*.8), (L/2-4, W/2), (-L/2+4, W/2), (-L/2, W/2*.8)]; prism(m, [F.xy(*x) for x in q], low, low+.7, (122, 46, 38), 'paint', top=False); prism(m, [F.xy(*x) for x in q], low+.7, deck, hull, 'paint', topcol=top_)
    for v in (-W/2*.62, 0, W/2*.62) if gear else (): F.tube((-L/2+6, v, deck+.6), (L/2-6, v, deck+.6), .22, PIPE, 'paint', 5)
    for u in np.arange(-L/2+9, L/2-8, 9.) if gear else (): F.box(u, u+1.4, -W/4-.7, -W/4+.7, deck, deck+1.1, (190, 190, 184), 'paint'); F.box(u, u+1.4, W/4-.7, W/4+.7, deck, deck+1.1, (190, 190, 184), 'paint'); F.tube((u+4, -W/2*.7, deck+.6), (u+4, W/2*.7, deck+.6), .15, PIPE, 'paint', 4)
    for s in (-1, 1): F.tube((-L/2+4, s*W/2*.96, deck+1), (L/2-4, s*W/2*.96, deck+1), .05, STEEL, 'steel', 3); [F.tube((u, s*W/2*.96, deck), (u, s*W/2*.96, deck+1), .04, STEEL, 'steel', 3) for u in np.arange(-L/2+4, L/2-3, 6)]
    if house: u, l, w, h = house; F.box(u-l/2, u+l/2, -w/2, w/2, deck, deck+h, (226, 228, 226), 'paint', topcol=(150, 154, 156)); F.box(u-l/2-.05, u+l/2+.05, -w/2-.05, w/2+.05, deck+h-1.6, deck+h-.8, (44, 54, 62), 'glass', top=False)
def draw(m, f, plan_=None, **more):
    """A fitted tank with the roof the scan shows; `floor`: an empty shell in the scan (being built then) gets this finished rim and roof instead."""
    rim, edge, mid = f['rim'], f['edge'], f['mid']; odd = f.get('half', mid) < rim+.03*f['r'] and mid > edge+.12*f['r']; mid = edge+.5 if odd else mid
    if edge < rim-1.2: kind = dict(roof='float', deck=edge)
    elif mid-rim > .14*f['r']: kind = dict(roof='dome', peak=mid+.3, top_col=ALU)
    else: rim = min(rim, edge) if edge > rim-1.2 else rim; kind = dict(roof='cone', peak=max(mid+.1, rim+.4))
    tank(m, f['e'], f['n'], f['r'], f['foot'], rim, **{**kind, **more})
def site(box, classes=('storage_tank', 'gasometer')):
    """[(id, fitted tank)] of all mapped tanks in a box, best fits first; None where the scan does not show one."""
    g = vec('osm_infrastructure', box); g = g[g['class'].isin(classes) & g.geom_type.str.contains('Polygon')]; B = vec('osm_buildings', box, ['id', 'geometry']); C = np.array([ring_of(b) for b in B.geometry]) if len(B) else np.zeros((0, 3)); out = []
    for i, q in zip(g.id, g.geometry):                                              # the same outline among the buildings has been moved onto the scan already
        c = np.array(ring_of(q)); k = np.flatnonzero((abs(C[:, 2]-c[2]) < .12*c[2]+.4) & (np.hypot(*(C[:, :2]-c[:2]).T) < 9)); q = B.geometry.iloc[k[np.hypot(*(C[k, :2]-c[:2]).T).argmin()]] if len(k) else q; out.append((i, q, fit(*ring_of(q))))
    return out
def resolve(T, good=.5):
    """The same with a tank for every outline: where the fit is poor (small ones between pipes and trees), the outline moved like its neighbours, with the heights the scan has inside it."""
    poor = lambda f, r: not f or f['share'] < (good if r < 12 else .4) or abs(f['r']-r) > .3*r+.8; ok = [(ring_of(q), f) for _, q, f in T if not poor(f, ring_of(q)[2])]; out = []
    for i, q, f in T:
        e, n, r = ring_of(q)
        if poor(f, r):
            near = sorted(ok, key=lambda x: np.hypot(x[0][0]-e, x[0][1]-n))[:5]; de, dn = (np.median([(g['e']-c[0], g['n']-c[1]) for c, g in near], 0) if near else (0, 0)); e, n = e+de, n+dn
            p = read((e-r-6, n-r-6, e+r+6, n+r+6)); d = np.hypot(p.x-e, p.y-n); k = p.classification == 2; g = float(np.percentile(p.z[k], 25)) if k.sum() > 5 else ground(e, n); at = lambda a, b, s: (lambda v: float(np.percentile(v, s)) if len(v) > 3 else np.nan)(p.z[(d >= a*r) & (d < b*r) & (p.z > g+1)])
            mid = at(0, .6, 60); f = dict(e=float(e), n=float(n), r=float(r), foot=g, rim=at(.9, 1.06, 90), edge=at(.5, .85, 50), mid=mid, half=mid, share=0)
            if not np.isfinite([f['rim'], f['edge'], mid]).all() or f['rim']-g < 1.5: continue
        out.append((i, q, f))
    return out
def discs(F, grow=1.5): return [shapely.Point(f['e'], f['n']).buffer(f['r']+grow) for f in F]
def rings(P, tol=.4): return [[[round(x, 1), round(y, 1)] for x, y in q.simplify(tol).exterior.coords[:-1]] for p in P for q in shapely.get_parts(p)]
def lying(q):
    """A lying tank from its mapped outline: its ends and radius."""
    c = np.array(q.minimum_rotated_rectangle.exterior.coords[:4]); a, b = np.linalg.norm(c[1]-c[0]), np.linalg.norm(c[2]-c[1]); return ((c[0]+c[3])/2, (c[1]+c[2])/2, b/2) if a > b else ((c[0]+c[1])/2, (c[2]+c[3])/2, a/2)
def outlines_in(*polys, share=.5):
    """Ids of the mapped buildings that lie in these polygons."""
    P = shapely.union_all(polys); g = vec('osm_buildings', P.bounds, ['id', 'geometry']); s = shapely.make_valid(g.geometry.values); return sorted(g.id[shapely.area(shapely.intersection(s, P)) > share*shapely.area(s)])
if __name__ == '__main__':
    import geopandas as gpd
    for box in ((504200, 5455700, 505900, 5457900), (499100, 5459400, 499800, 5459950), (500300, 5459700, 501500, 5460300), (502500, 5459000, 503600, 5459800), (506200, 5459500, 506500, 5459700)):
        g = vec('osm_infrastructure', box); g = g[g['class'].isin(['storage_tank', 'gasometer']) & g.geom_type.str.contains('Polygon')]; print(box, len(g))
        for i, q in zip(g.id, g.geometry):
            e, n, r = ring_of(q); f = fit(e, n, r)
            print(i[:8], f'{e:.0f} {n:.0f} {r:5.1f}', 'NONE' if f is None else f"-> {f['e']-e:5.1f} {f['n']-n:5.1f} r {f['r']:5.2f} foot {f['foot']:6.1f} rim +{f['rim']-f['foot']:5.1f} edge +{f['edge']-f['foot']:5.1f} mid +{f['mid']-f['foot']:5.1f} share {f['share']:.2f}")
