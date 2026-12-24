"""The white tent roof over the old Brentwood mall's cross of halls: a row of 14.5 m wide peaks with a high spire where the two halls meet. Shape from the 2022 scan; white fabric on a glazed curb is assumed.
usage: python landmarks/brentwood-mall-roof/build.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, card
m = Mesh(('fabric', .7, 0, (.10, .095, .085)), ('steel', .5, .4, None), ('glass', .12, .4, None)); WHITE, STEEL = (228, 229, 226), (150, 156, 158)
C = (499973.75, 5457281.25); F = Frame(m, *C, 135.2); Z = 61.66
def hall(a0, a1, b0, b1, r=9.5): return shapely.box(a0+r, b0+r, a1-r, b1-r).buffer(r, quad_segs=5)
A, B = hall(-89, 46, -11, 12.4), hall(-11, 12.4, -33, 33); X = shapely.union(A, B)
PU, PV = [-76, -62, -47, -32.5, -18, 19, 33.5], [-18, 18.6]
ridge = lambda t, P: 4.75+1.5*np.maximum(0, 1-np.abs(np.subtract.outer(t, P)).min(-1)/7.2)
def height(u, v):
    q = shapely.points(u, v); da, db = shapely.distance(q, A.exterior)*shapely.intersects(q, A.buffer(.01)), shapely.distance(q, B.exterior)*shapely.intersects(q, B.buffer(.01)); h = np.maximum(np.minimum(1.15+.47*da, ridge(u, PU)), np.minimum(1.15+.47*db, ridge(v, PV)))
    r = np.hypot(u-.8, v-.8); return Z+np.maximum(h, np.where(r < 9.5, 4.75+10.6*np.exp(-r/2.9), 0))
s = 1.45; U, V = np.arange(-89, 46+s, s), np.arange(-33, 33+s, s); n = 0
for a in U[:-1]:                                                                   # the skin: squares cut to the outline
    for b in V[:-1]:
        c = shapely.box(a, b, a+s, b+s)
        if not X.intersects(c): continue
        P = [np.array(c.exterior.coords[:4])] if X.contains(c) else [np.array(t.exterior.coords[:3]) for q in shapely.get_parts(X.intersection(c)) if q.geom_type == 'Polygon' and q.area > .02 for t in shapely.get_parts(shapely.constrained_delaunay_triangles(q))]
        for p in P:
            z = height(p[:, 0], p[:, 1]); k = [F.at(*q, h) for q, h in zip(p, z)]; (m.quad(*k, WHITE, 'fabric', UP) if len(k) == 4 else m.tri(*k, WHITE, 'fabric', UP)); n += 1
E_ = np.array(X.segmentize(1.45).exterior.coords)                                    # the glazed curb round it with a gutter
for p, q in zip(E_, E_[1:]):
    d = q-p; o = np.array([d[1], -d[0]]) if X.exterior.is_ccw else np.array([-d[1], d[0]]); w = (*(F.u*o[0]+F.v*o[1]), 0); m.quad(F.at(*p, Z-.3), F.at(*q, Z-.3), F.at(*q, Z+1.12), F.at(*p, Z+1.12), (120, 138, 142), 'glass', w); m.tube(F.at(*p, Z+1.15), F.at(*q, Z+1.15), .12, .12, STEEL, 'steel', 4)
z = float(height(np.array([.8]), np.array([.8]))[0]); m.tube(F.at(.8, .8, z-.6), F.at(.8, .8, z+2.2), .14, .05, STEEL, 'steel', 6)
for P, f in ((PU, lambda t: (t, .7)), (PV, lambda t: (.7, t))):                     # rings at the peaks
    for t in P: u, v = f(t); h = float(height(np.array([u]), np.array([v]))[0]); m.tube(F.at(u, v, h-.2), F.at(u, v, h+.35), .3, .22, STEEL, 'steel', 8, True)
card('brentwood-mall-roof', 'Brentwood mall roof', *F.xy(-21, 0), 140, roof=[[[round(float(v), 1) for v in F.xy(*q)] for q in X.buffer(.5).simplify(.2).exterior.coords]])   # roof: for pipeline/rooftops, no units in here
smooth(m, 60, ('fabric',)); m.write('brentwood-mall-roof', leaf(*F.xy(-21, 0)))
