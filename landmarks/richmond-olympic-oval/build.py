"""Richmond Olympic Oval: fourteen shallow waves of roof over one great hall, each ending in an upturned 'feather' over the river side, on slanting concrete buttresses.
Roof heights are read off the scan and averaged over the fourteen equal bays; walls and buttresses are drawn from knowledge.  usage: .venv/bin/python landmarks/richmond-olympic-oval/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import kit
from kit import *
from pipeline.common.scan import read
A0, A1 = np.array([488857.8, 5446817.5]), np.array([489053.7, 5446853.6]); D = (A1-A0)/np.hypot(*(A1-A0)); N = np.array([-D[1], D[0]]); BAY, U0, BAYS = 14.2, .9, 14; U1 = U0+BAY*BAYS
at = lambda u, v, z: (*(A0+D*u+N*v), z)
SKIN, WOOD, BEAM, CONC, GLASS, FRAME, STEEL = (206, 208, 207), (214, 168, 112), (196, 146, 90), (176, 173, 165), (58, 78, 84), (150, 156, 160), (120, 126, 130)
p = read((488800, 5446780, 489100, 5446990)); q = np.c_[p.x, p.y]-A0; k = (p.z > 14.5) & (p.number_of_returns <= 1); u, v, z = (q@D)[k], (q@N)[k], np.asarray(p.z)[k]; k = (u > U0+1) & (u < U1-1); u, v, z = u[k], v[k], z[k]
VS = np.r_[0, np.arange(3, 105, 3.), 106, 109, 112]; f = ((u-U0)/BAY) % 1; S = 8; PH = np.arange(S+1)/S; H = np.full((len(VS), S+1), np.nan)
for i, a in enumerate(VS):
    for j, b in enumerate(PH):
        c = (abs(v-a) < 1.6) & (np.minimum(abs(f-b), 1-abs(f-b)) < .07); H[i, j] = np.median(z[c]) if c.sum() > 8 else np.nan
H = (H+H[:, ::-1])/2; H[0] = H[1]-(H[2]-H[1]); idx = np.arange(S+1)
for i in range(len(VS)): ok = np.isfinite(H[i]); H[i] = np.interp(idx, idx[ok], H[i][ok]) if ok.any() else H[i-1]
roof = lambda u, v: float(np.interp(v, VS, [np.interp(((u-U0)/BAY) % 1, PH, h) for h in H])); g = min(ground(*at(u, v, 0)[:2]) for u in (0, 100, 199) for v in (0, 100))
m = Mesh(('glass', .1, .35, None), ('steel', .45, .4, None), ('cast', .9, 0, None), ('membrane', .75, 0, None), ('oak', .7, 0, None), ('lamp', .5, 0, (1.3, 1.15, .9)), ('sidewalk', .92, 0, None))
# the roof: skin on top, wood below, open bays between the feathers
last = list(VS).index(102.)
for b in range(BAYS):
    for i in range(len(VS)-1):
        for j in range(S):
            tip = i >= last; lo, hi = (1.9, BAY-1.9) if tip else (0, BAY); w0, w1 = (lo+(hi-lo)*PH[j], lo+(hi-lo)*PH[j+1]); X = [U0+b*BAY+w for w in (w0, w1)]; h = lambda i, w: float(np.interp(w/BAY, PH, H[i]))
            Q = [at(X[0], VS[i], h(i, w0)), at(X[1], VS[i], h(i, w1)), at(X[1], VS[i+1], h(i+1, w1)), at(X[0], VS[i+1], h(i+1, w0))]; m.quad(*Q, SKIN, 'membrane', (0, 0, 1)); T = lambda q, i: (q[0], q[1], q[2]-(.5+.7*np.clip((VS[last+1]-VS[i])/12, 0, 1)))
            L = [T(Q[0], i), T(Q[1], i), T(Q[2], i+1), T(Q[3], i+1)]; (i < 2 or i >= last-3) and m.quad(*L, WOOD if (j//2) % 2 else (206, 158, 102), 'oak', (0, 0, -1))
            if i == len(VS)-2: m.quad(Q[3], Q[2], L[2], L[3], STEEL, 'steel', (*N, 0))
            if i == 0: m.quad(Q[0], Q[1], L[1], L[0], STEEL, 'steel', (*-N, 0))
            if tip and j in (0, S-1): e = (0, 3) if j == 0 else (1, 2); m.quad(Q[e[0]], Q[e[1]], L[e[1]], L[e[0]], STEEL, 'steel', (*(D*(-1 if j == 0 else 1)), 0))
    for s in (0, 1): w = (0, 1.9) if s == 0 else (BAY-1.9, BAY); m.quad(*[at(U0+b*BAY+x, 102, H[last, 0]+dz) for x, dz in ((w[0], 0), (w[1], .1), (w[1], -1), (w[0], -1.1))], STEEL, 'steel', (*N, 0))
for e, s in ((U0, -1), (U1, 1)):                            # gable edges, and the end walls under them
    for i in range(len(VS)-1):
        if i < last: m.quad(at(e, VS[i], H[i, 0]+.05), at(e, VS[i+1], H[i+1, 0]+.05), at(e, VS[i+1], H[i+1, 0]-1.5), at(e, VS[i], H[i, 0]-1.5), STEEL, 'steel', (*(D*s), 0))
        if 1 <= i < last-1:
            x = e-s*2.2; a, b, ha, hb = VS[i], VS[i+1], H[i, 0]-1.1, H[i+1, 0]-1.1; m.quad(at(x, a, g), at(x, b, g), at(x, b, 8.), at(x, a, 8.), CONC, 'cast', (*(D*s), 0)); m.quad(at(x, a, 8.), at(x, b, 8.), at(x, b, hb), at(x, a, ha), GLASS, 'glass', (*(D*s), 0)); m.tube(at(x+s*.12, a, 8), at(x+s*.12, a, ha), .09, .09, FRAME, 'steel', 4)
            m.quad(at(x, a, ha), at(x, b, hb), at(e, b, hb), at(e, a, ha), WOOD, 'oak', (0, 0, -1))
# long walls: river side all glass over a concrete base, street side metal over glass
for a, n_, lo, mid in ((99.2, N, 8.6, 13.4), (2.8, -N, 9.2, 13.)):
    d = D if n_ is not N else -D; o = np.array(at(U0+2 if n_ is not N else U1-2, a, 0)[:2]); L = U1-U0-4; t = min(roof(U0, a), roof(U0+BAY/2, a))-1.0; q = lambda t0, z0, z1, col, mat: m.quad((*o, z0), (*(o+d*t0), z0), (*(o+d*t0), z1), (*o, z1), col, mat, (*n_, 0))
    q(L, g-.3, lo-3.4, CONC, 'cast'); curtain(m, o, d, n_, 0, L, lo-3.4, t, GLASS, FRAME, 3.55, (lo, mid, (mid+t)/2), .12, .2, 'glass', 'steel')
    for b in range(BAYS):                                   # lit strips of the hall seen through the glass at night come from the glass itself; under the eaves small lamps
        c = U0+(b+.5)*BAY; s = 1 if n_ is N else -1; m.quad(*[at(c+x, a+s*y, roof(c, a+s*2)-1.32) for x, y in ((-.8, 1.6), (.8, 1.6), (.8, 2.), (-.8, 2.))], (255, 240, 214), 'lamp', (0, 0, -1))
# buttresses at the bay lines, leaning outward, each carrying the end of a double wooden arch
for b in range(BAYS+1):
    x = U0+b*BAY
    for v0, v1, vt, s in ((108.5, 101.2, 103.5, 1), (-2.2, 1.6, .6, -1)):
        zt = roof(min(max(x, U0+.1), U1-.1), min(max(vt, 0), 102))-1.4; zt = min(zt, 18.6 if s > 0 else 19.4); gg = ground(*at(x, v0, 0)[:2])-.4; w = .55
        F = [(v0, gg), (v1-s*1.2, gg), (vt-s*2.6, zt-3), (vt-s*1., zt-3)] if s < 0 else [(v0, gg), (v1, gg), (vt-3.2, zt-3.4), (vt-.6, zt-3.4)]
        for sd in (-1, 1): P = [at(x+sd*w, *f_) for f_ in F]; m.quad(*P, CONC, 'cast', (*(D*sd), 0))
        for i in range(4): a, c = F[i], F[(i+1) % 4]; cen = np.mean(F, 0); mid = (np.array(a)+c)/2-cen; m.quad(at(x-w, *a), at(x+w, *a), at(x+w, *c), at(x-w, *c), CONC, 'cast', (*(N*mid[0]), mid[1]))
        for sd in (-1, 1): m.tube(at(x, (F[2][0]+F[3][0])/2, F[2][1]), at(x+sd*1.25, vt+s*.6, zt+.35), .42, .34, BEAM, 'oak', 6)
        m.tube(at(x, (F[2][0]+F[3][0])/2, F[2][1]-.1), at(x, (F[2][0]+F[3][0])/2, F[2][1]+.35), .6, .5, STEEL, 'steel', 8, True)
# the low aisles at both ends and the entrance porch, from the scan
OV = outlines('0e4446c4')
for poly in OV.values():
    hall = shapely.Polygon([at(x, y, 0)[:2] for x, y in ((U0+2, -.5), (U1-2, -.5), (U1-2, 140), (U0+2, 140))])
    for part in shapely.get_parts(poly.difference(hall)):
        if part.area < 60: continue
        part = shapely.geometry.polygon.orient(shapely.segmentize(part.simplify(.4), 12)); c = np.array(part.representative_point().coords[0]); C = np.array(part.exterior.coords); r = read((*(c-26), *(c+26))); lv = (c-A0)@N
        if lv < 0: hgt = lambda e, n: 14.3
        else:
            I = shapely.contains_xy(part.buffer(-.8), r.x, r.y) & (r.z > g+6) & (r.z < 19.8); K = np.polyfit((np.c_[r.x, r.y][I]-A0)@N, np.asarray(r.z)[I], 1); hgt = lambda e, n, K=K: float(np.clip(np.polyval(K, (np.array([e, n])-A0)@N), 12.5, 19.3))      # it slopes along the hall's side only
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(part)): P = t.exterior.coords[:3]; m.tri(*[(x, y, hgt(x, y)) for x, y in P], SKIN, 'membrane', (0, 0, 1)); lv < 0 and m.tri(*[(x, y, hgt(x, y)-.8) for x, y in P], WOOD, 'oak', (0, 0, -1))
        for a, b in zip(C[:-1], C[1:]):
            e = b-a; L = np.hypot(*e)
            if L < .3: continue
            e /= L; n_ = np.array([e[1], -e[0]]); ha, hb = hgt(*a), hgt(*b); low = g-.3
            if lv < 0:                                      # porch: an open canopy on posts, glass doors behind
                m.quad((*a, ha), (*b, hb), (*b, hb-.8), (*a, ha-.8), STEEL, 'steel', (*n_, 0)); [m.tube((*(a+e*t-n_*.8), low), (*(a+e*t-n_*.8), ha-.8), .28, .28, CONC, 'cast', 8) for t in np.arange(1, L, 7.)]; continue
            m.quad((*a, low), (*b, low), (*b, g+3), (*a, g+3), CONC, 'cast', (*n_, 0)); m.quad((*a, g+3), (*b, g+3), (*b, hb-.7), (*a, ha-.7), GLASS, 'glass', (*n_, 0)); m.quad((*(a+n_*.1), ha-.7), (*(b+n_*.1), hb-.7), (*(b+n_*.1), hb+.1), (*(a+n_*.1), ha+.1), STEEL, 'steel', (*n_, 0))
            for t in np.linspace(0, L, max(2, int(L/3)+1)): m.tube((*(a+e*t+n_*.08), g+3), (*(a+e*t+n_*.08), ha+(hb-ha)*t/L-.7), .07, .07, FRAME, 'steel', 4)
smooth(m, 40, ('membrane', 'oak'), roofs=True)
card('richmond-olympic-oval', 'Richmond Olympic Oval', 488948, 5446888, 230, list(OV)); m.write('richmond-olympic-oval', '487500_5446500')
