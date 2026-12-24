"""The Central Valley Greenway's overpass over the railway by Burnaby Lake (Winston Street): a long ramp in two bends and, over the tracks, a slightly arched steel tube of hoops and mesh that one
rides through. Line from OSM, deck, hoops' height and extent from the 2022 scan; spacing, colour and piers from general knowledge.
usage: python landmarks/central-valley-greenway-overpass/build.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, card, grime
from pipeline.common.grid import WORK
import geopandas as gpd
m = Mesh(('cast', .93, 0, None), ('steel', .5, .4, None), ('paint', .5, .05, None), ('concrete', .95, 0, None), ('lamp', .5, 0, (1.6, 1.3, .9)))
CONC, STEEL, RED, DECK = (176, 172, 164), (156, 162, 164), (168, 176, 176), (150, 148, 142)
g_ = gpd.read_parquet(WORK/'vec'/'osm_infrastructure.parquet', columns=['id', 'geometry']); line = g_.geometry[g_.id.str.startswith('228f0aa7')].iloc[0]; L = line.length
S = [0, 9, 15, 27, 39, 51, 57, 69, 81, 93, 105, 117, 129, 141, 153, 165, 177, 189, 201, 213, 219, 231, 243]; Zs = [16.55, 17.1, 17.7, 18.7, 19.7, 20.7, 21.1, 21.95, 22.95, 23.8, 24.1, 23.6, 22.75, 21.65, 20.75, 19.85, 18.9, 18.0, 17.05, 16.2, 15.8, 14.9, 14.3]   # deck in the scan
T0, T1 = 53.5, 139.5; zd = lambda s: float(np.interp(s, S, Zs)); at = lambda s: np.array(line.interpolate(s).coords[0])
def fr(s): d = at(min(s+1, L))-at(max(s-1, 0)); d = d/np.hypot(*d); return at(s), d, np.array([d[1], -d[0]])
P = np.unique(np.r_[np.arange(0, L, 3.), T0, T1, L]); W = 2.32
for a, b in zip(P, P[1:]):                                                         # deck, edge beams
    (p, d, v), (q, e, w) = fr(a), fr(b); za, zb = zd(a), zd(b); X = lambda c, n, o, z: (*(c+n*o), z)
    m.quad(X(p, v, -W, za), X(q, w, -W, zb), X(q, w, W, zb), X(p, v, W, za), DECK, 'concrete', UP); m.quad(X(p, v, -W, za-.45), X(q, w, -W, zb-.45), X(q, w, W, zb-.45), X(p, v, W, za-.45), (120, 118, 112), 'cast', (0, 0, -1))
    for s in (-1, 1): m.quad(X(p, v, s*W, za-.45), X(q, w, s*W, zb-.45), X(q, w, s*W, zb+.12), X(p, v, s*W, za+.12), CONC, 'cast', (*(v*s), 0))
for s in np.arange(0, L-8, 3.):                                                    # rails on the ramps
    if T0-1 < s+1.5 < T1+1: continue
    (p, d, v), (q, e, w) = fr(s), fr(min(s+3, L))
    for k in (-1, 1):
        for h in (.35, .75, 1.15): m.tube((*(p+v*k*(W-.1)), zd(s)+h), (*(q+w*k*(W-.1)), zd(s+3)+h), .03, .03, STEEL, 'steel', 3)
        m.tube((*(p+v*k*(W-.1)), zd(s)), (*(p+v*k*(W-.1)), zd(s)+1.2), .04, .04, STEEL, 'steel', 4)
N = 44; H = np.linspace(T0, T1, N+1); half = 2.35; A = [(half, .05), (half+.12, 1.3), (half+.1, 2.6), (half-.12, 3.8), (half-.75, 4.7), (half-1.55, 5.05), (0, 5.15)]; A = A+[(-x, z) for x, z in A[-2::-1]]   # the hoop's outline: upright sides, rounded top
R = []
for s in H: p, d, v = fr(s); z = zd(s); R.append([(*(p+v*o), z+h) for o, h in A])
for i, r in enumerate(R):
    for a, b in zip(r, r[1:]): m.tube(a, b, .075, .075, RED, 'paint', 4)
    if i < N:
        for j in range(len(A)): m.tube(r[j], R[i+1][j], .05 if j not in (0, len(A)-1) else .16, .05 if j not in (0, len(A)-1) else .16, RED, 'paint', 3 if j not in (0, len(A)-1) else 5)
        for j in (0, 2, len(A)-3, len(A)-1): k = j+(1 if j in (0, 2) else -1); m.tube(r[j if i % 2 else k], R[i+1][k if i % 2 else j], .04, .04, RED, 'paint', 3)
        for j in list(range(0, 4))+list(range(len(A)-5, len(A)-1)):               # mesh, drawn as thin wires
            for t in (.33, .67): m.tube(tuple(np.array(r[j])*(1-t)+np.array(R[i+1][j])*t), tuple(np.array(r[j+1])*(1-t)+np.array(R[i+1][j+1])*t), .014, .014, STEEL, 'steel', 3)
for s in np.arange(T0+5, T1, 12.): p, d, v = fr(s); F = Frame(m, *p, np.degrees(np.arctan2(*d))); F.box(-.35, .35, -.1, .1, zd(s)+4.95, zd(s)+5.03, (255, 236, 200), 'lamp', bottom=True)
for s in [*np.arange(24, T0, 12.), T0+.8, 82, 110.5, T1-.8, *np.arange(T1+11, L-22, 12.)]:                                                # piers; none on the tracks
    p, d, v = fr(s); g = ground(*p); F = Frame(m, *p, np.degrees(np.arctan2(*d))); z = zd(s)-.45
    if z-g > .6: F.box(-.45, .45, -W, W, z-.7 if z-g > 1.6 else g, z, CONC, 'cast', bottom=True); z-g > 1.6 and m.tube((*p, g-.6), (*p, z-.6), .5, .5, CONC, 'cast', 12)
for a, b in ((0, 24), (L-22, L)):                                                  # walls under the low ends
    for s in np.arange(a, b, 3.):
        (p, d, v), (q, e, w) = fr(s), fr(min(s+3, L)); [m.quad((*(p+v*k*(W-.1)), ground(*p)-.7), (*(q+w*k*(W-.1)), ground(*q)-.7), (*(q+w*k*(W-.1)), zd(s+3)-.4), (*(p+v*k*(W-.1)), zd(s)-.4), CONC, 'cast', (*(v*k), 0)) for k in (-1, 1)]
Q = [at(s) for s in np.arange(0, L+3, 6.).clip(0, L)]
card('central-valley-greenway-overpass', 'Central Valley Greenway overpass', *at(97), 160, decks=[[round(float(x), 1) for x in (*a, *b)] for a, b in zip(Q, Q[1:])]); smooth(m, mats=('steel',)); m.write('central-valley-greenway-overpass', leaf(*at(97)))
