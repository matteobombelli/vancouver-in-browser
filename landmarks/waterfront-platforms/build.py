"""Waterfront's platforms on the tracks behind the station of 1914: Expo Line and West Coast Express, the concourse over them, and the covered walkway from it to the SeaBus.
usage: python landmarks/waterfront-platforms/build.py
Frame: t metres along the tracks to the east, v to the right (towards the old station), z above sea level.
From the scan of 2022: the roofs of the concourse and the heights of its parts, the flat roof west of it, the long V-shaped roof of the West Coast Express, the slanting roofs over its two stairs, the height of the tracks and of that platform, edges and roof of the walkway.
Invented, nothing shows it: the Expo Line's platform (only that it lies between the two tracks, which are 10 m apart just here, and ends where they come together), its stairs, all columns, the fronts of the concourse, the doors.
Granville Square west of it stays with the buildings; where the tracks go in under it, its wall gets dark mouths."""
import pathlib, sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from skytrain import *
class Place(Station):
    """The parts of a station for tracks that lie on the ground. Its railings are less metallic than elsewhere: from .2 on the viewer takes smooth glass for windows with lit rooms behind."""
    def __init__(s, e, n, d, tracks, bed, span, plats):
        s.o = np.array([e, n], float); s.d = np.array(d, float)/np.hypot(*d); s.n = np.array([s.d[1], -s.d[0]]); s.m = Mesh(*[(k, r, .19 if k == 'glass' else m, e) for k, r, m, e in MATS]); s.tracks, s.span, s.plats, s.exits, s.line = tracks, span, plats, [], np.array([0., bed]); s.pa, s.pb = plats[0][:2]
s = Place(491853.4, 5459267.1, (.846379, -.532581), (-5.07, 5.07), 5.12, (-75, 53), [(-56, 26, -3.57, 3.57)]); F, HALL, SOFFIT, SILL, HEAD = s.floor(0), 13.2, 12.9, 13.9, 16.4; SLEEPER = (78, 66, 54)
up = lambda p: shapely.transform(p, lambda q: s.o+q[:, :1]*s.d+q[:, 1:]*s.n)
def face(p, z, col, mat, side=1):
    """A flat polygon (t, v), seen from above or (side -1) from below."""
    for q in shapely.get_parts(up(p)):
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(q)): s.m.tri(*[(x, y, z) for x, y in t.exterior.coords[:3]], col, mat, (0, 0, side))
def rails(T, V, z, sleepers):
    """Two rails along the points (T, V); sleepers: from which t on they are drawn."""
    for a, b, va, vb in zip(T[:-1], T[1:], V[:-1], V[1:]):
        for o in (-.7475, .7475): s.quad([(a, va+o-.04, z(a)), (b, vb+o-.04, z(b)), (b, vb+o+.04, z(b)), (a, va+o+.04, z(a))], RAILS, 'steel', (0, 0, 1)); [s.quad([(a, va+o+k*.04, z(a)-.17), (b, vb+o+k*.04, z(b)-.17), (b, vb+o+k*.04, z(b)), (a, va+o+k*.04, z(a))], RAILS, 'steel', (0, k, 0)) for k in (-1, 1)]
    for t in np.arange(max(sleepers, T[0]+.3), T[-1], .65): v = float(np.interp(t, T, V)); s.flat(t-.13, t+.13, v-1.25, v+1.25, z(t)-.15, z(t)-.15, SLEEPER, 'cast')

# ---- the Expo Line's tracks, level at 5.3 as the scan has them on both sides; from where the streets draw them (t 13 and 53) they go on in under the square
rails([-75, -40, -19, 13.2], [5.07]*4, lambda t: 5.31, -19.5); rails([-75, -40, -19, 20, 26, 29, 33, 37, 41, 45, 49, 53], [-5.07]*4+[-5., -4.8, -4.35, -3.8, -3.35, -2.9, -2.45, -2.], lambda t: 5.31, -19.5)
s.box3(-19.4, 52, -7.05, 8.2, 2.6, 5.1, (128, 122, 114), 'cast', bottom=False)          # the bed they lie on, 2 m over the railway's yard
# ---- its platform and the flat roof
s.platform(0); s.glaze((26, -3.4), (26, 3.4), F, F+1.15, 1.7, mat='glass'); s.box3(-18.6, 1.1, -4.4, 7.4, 9.72, 10., CONC, top=PALE)
for t in (-14.5, -9., -4.2): s.tube((t, 0, F), (t, 0, 9.5), .2, WHITE, sides=10); s.box3(t-.2, t+.2, -4.2, 7.2, 9.42, 9.74, CONC)
for t in (-14.5, -7, .5): s.tube((t, 7.1, 5), (t, 7.1, 9.5), .22, CONC, 'cast', 8)
for t in (-11.8, -6.6): s.bench(t, 0)
for v in (-2.3, 2.3): s.lamps(-17.5, .5, v, lambda t, w: 9.7, 6.); s.lamps(1.5, 25.5, v, lambda t, w: SOFFIT-.03, 6.)
# ---- the West Coast Express: rail 3.3 in the west, 3.7 in the east; the platform .6 m over it, as high as the cars' floor (the scan has it at .3)
rail = lambda t: 3.335+.0027*t; W = lambda t, v=0: rail(t)+.6; track = lambda t: -19.885-.0053*t; edge = lambda t: track(t)+1.6; T0, T1, BACK = -16., 136., -12.4
rails([-35, -19, -3.2], [track(t) for t in (-35, -19, -3.2)], rail, -12.); q = lambda z: [(t, v, z(t)) for t, v in ((T0, edge(T0)), (T1, edge(T1)), (T1, BACK), (T0, BACK))]; s.quad(q(W), FLOOR, 'sidewalk', (0, 0, 1))
for (a, b), out in zip(((0, 1), (1, 2), (2, 3), (3, 0)), ((0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0))): p = q(W); s.quad([(*p[a][:2], 2.7), (*p[b][:2], 2.7), p[b], p[a]], EDGE, 'cast', out)
s.quad([(t, edge(t)+x, W(t)+.035) for t, x in ((T0, .12), (T1, .12), (T1, .72), (T0, .72))], YELLOW, 'paint', (0, 0, 1)); s.glaze((T1, edge(T1)+.3), (T1, BACK), W(T1), W(T1)+1.15, 1.6, mat='glass'); s.glaze((46.5, BACK+.1), (T1, BACK+.1), W, lambda t, v: W(t)+1.15, 3., mat='glass')
R = ((-18.2, 7.75), (-15.2, 7.47), (-12.2, 7.75))
for (v0, z0), (v1, z1) in zip(R[:-1], R[1:]):          # its roof: two halves that fall to a gutter in the middle
    for h, col, mat, f in ((0, ZINC, 'metal', 1), (-.18, WHITE, 'metal', -1)): s.quad([(44.5, v0, z0+h), (135.5, v0, z0+h), (135.5, v1, z1+h), (44.5, v1, z1+h)], col, mat, (0, 0, f))
    for t, f in ((44.5, -1), (135.5, 1)): s.quad([(t, v0, z0-.18), (t, v1, z1-.18), (t, v1, z1), (t, v0, z0)], FRAME, 'steel', (f, 0, 0))
for v, f in ((-18.2, -1), (-12.2, 1)): s.side(44.5, 135.5, v, 7.57, 7.75, FRAME, 'steel', f)
for t in np.arange(50.5, 134, 9.): s.tube((t, -15.2, W(t)), (t, -15.2, 7.3), .16, WHITE, sides=8); [s.tube((t, -15.2, 6.3), (t, v, 7.5), .08, WHITE) for v in (-17.6, -12.8)]
for t in np.arange(55, 134, 9.): s.bench(t, -14.6, W(t))
for v in (-16.9, -13.6): s.lamps(45, 135, v, lambda t, w: 7.38, 9.)

# ---- stairs, all with an escalator, up to the concourse. The Expo Line's meet at a landing in the middle of the platform
D = [(-1.3, 9.8, F, -1.6, 1.6), (24.4, 13.3, F, -1.6, 1.6), (-9.5, 7.5, W(-9.5), -15.8, -12.6), (44.5, 28.4, W(44.5), -15.8, -12.6)]; at = lambda k, t: float(np.interp(t, *zip(*sorted(((D[k][0], D[k][2]), (D[k][1], HALL))))))
for a, b, z, v0, v1 in D: s.ways(a, z, b, HALL, v0, v1)
G = [(-1.75, 1.75, 5.2, 9.8), (-1.75, 1.75, 13.3, 17.9), (-15.95, -12.45, 4.5, 7.5), (-15.95, -12.45, 28.4, 29.5)]          # their openings in the floor
# ---- the concourse: its parts as the scan has their roofs, t0, t1, v0, v1, height
P = [(1.1, 18, -3.9, 7., 17.75), (18, 34, -3.9, 7., 17.8), (34, 48.4, -3.9, 7., 17.9), (18, 31, -11, -3.9, 17.25), (31, 46.2, -11, -3.9, 18.1), (35, 40, -10.9, 2, 18.6), (33, 46.2, -21, -11, 16.85), (4.5, 10.5, -19.8, -10.3, 18.7), (10.5, 15, -19.8, -10.3, 20.3), (15, 19.4, -19.8, -10.3, 18.6), (19.4, 24.6, -19.8, -10.3, 19.9), (24.6, 29.5, -19.8, -10.3, 18.6)]
B = shapely.union_all([shapely.box(a, x, b, y) for a, b, x, y, _ in P], grid_size=.01); floor = B.difference(shapely.union_all([shapely.box(a, x, b, y) for x, y, a, b in G])); face(floor, HALL, FLOOR, 'sidewalk'); face(floor, SOFFIT, UNDER, 'cast', -1); face(B, HEAD, PALE, 'membrane', -1)
for a, b, x, y, z in P: s.box3(a, b, x, y, HEAD, z, PALE, 'cast', top=PALE, bottom=False)
for x, y, a, b in G:
    for v, f in ((x, 1), (y, -1)): s.side(a, b, v, SOFFIT, HALL, EDGE, 'cast', f); s.glaze((a, v), (b, v), HALL, HALL+1.1, 2., mat='glass')
for t, a, b, x, y in ((5.2, 1, 0, -1.75, 1.75), (17.9, -1, 0, -1.75, 1.75)): s.quad([(t, x, SOFFIT), (t, y, SOFFIT), (t, y, HALL), (t, x, HALL)], EDGE, 'cast', (a, 0, 0)); s.glaze((t, x), (t, y), HALL, HALL+1.1, 1.75, mat='glass')
c = np.array(shapely.geometry.polygon.orient(B).exterior.coords)
for p, r in zip(c[:-1], c[1:]):          # its fronts: a band, windows, a band; open where a stair comes in
    L = np.hypot(*(r-p)); u = (r-p)/L; out = (u[1], -u[0], 0); cuts = [(0., L, 0)]
    if abs(u[0]) < .1 and any(abs(p[0]-t) < .05 for t in (4.5, 29.5)) and min(p[1], r[1]) < -15.9 and max(p[1], r[1]) > -12.5: x, y = sorted(abs(v-p[1]) for v in (-15.95, -12.45)); cuts = [(0., x, 0), (x, y, 1), (y, L, 0)]
    for x, y, gap in cuts:
        a, b = p+u*x, p+u*y; wall = lambda z0, z1, col=PALE: s.quad([(*a, z0), (*b, z0), (*b, z1), (*a, z1)], col, 'cast', out)
        if gap: wall(15.6, HEAD)
        else: wall(SOFFIT, SILL); s.glaze(a, b, SILL, HEAD, 2.4)
# ---- the covered ways over the two outer stairs, their roofs as steep as in the scan
for k, T, roof in ((2, (-9.5, 4.5), [(-9.5, 8.35), (-4, 11.), (4.5, 15.7)]), (3, (29.5, 44.5), [(29.5, 15.65), (32.9, 15.5), (33., 12.95), (35.5, 12.85), (42, 8.6), (44.5, 7.95)])): s.slope(*T, -16.05, -12.35, roof, lambda t, v, k=k: at(k, t)-.4, ZINC, .15, 'lr', under=WOOD)
s.box3(-14.6, -9.5, -18.2, -12.2, (7.25, 8.2), (7.4, 8.35), ZINC, 'metal')
# ---- columns: frames across both lines under the concourse, others behind the platform of the West Coast Express
for t in (3., 11.55, 20, 27, 34, 41, 46.5): s.box3(t-.3, t+.3, -7.6, 7.2, SOFFIT-.5, SOFFIT+.02, CONC) if t != 20 else s.box3(t-.3, t+.3, -7.6, 7.2, SOFFIT-.3, SOFFIT+.02, CONC); [s.tube((t, v, 4.6 if v > 0 else 2.6), (t, v, SOFFIT-.2), .32, CONC, 'cast', 10) for v in (-7.35, 7.15)]
s.tube((11.55, 0, F), (11.55, 0, SOFFIT-.2), .32, CONC, 'cast', 10)
for t in (10, 16, 22, 26.5, 34, 45.5): s.tube((t, -11.8, 2.6), (t, -11.8, SOFFIT-.2), .3, CONC, 'cast', 10); s.box3(t-.3, t+.3, -20 if t < 30 else -21, -11.4, SOFFIT-.4, SOFFIT+.02, CONC)
for v, a, b in ((4.8, 4, 47), (-2.9, 4, 47), (-7.5, 20, 45), (-16.2, 35, 45)): s.lamps(a, b, v, lambda t, w: HEAD-.03, 5.)
# ---- the covered walkway to the SeaBus, as far as the house with its stairs (which stays with the buildings): edges and roof from the scan, falling to the water; underside, sides and columns invented. The columns keep 2.2 m from the middle of every track
top = lambda v: 16.8+.0232*(v+21); left, right = (lambda v: 37.66-.4013*(v+21)), (lambda v: 44.77-.4136*(v+21)); C = [(left(-21), -21.), (right(-21), -21.), (82.2, -111.5), (75.5, -115.2)]; band = lambda a, b, lo, hi, f: s.quad([(*a, top(a[1])+lo), (*b, top(b[1])+lo), (*b, top(b[1])+hi), (*a, top(a[1])+hi)], PALE, 'cast', f)
for h, col, mat, f in ((0, PALE, 'membrane', 1), (-3.6, FLOOR, 'sidewalk', 1), (-4.1, UNDER, 'cast', -1)): s.quad([(t, v, top(v)+h) for t, v in C], col, mat, (0, 0, f))
for a, b, f in ((C[3], C[0], (-1, 0, 0)), (C[1], C[2], (1, 0, 0))): band(a, b, -4.1, -2.9, f); band(a, b, -.45, 0, f); s.glaze(a, b, lambda t, v: top(v)-2.9, lambda t, v: top(v)-.45, 2.6, both=False)
band(C[0], C[1], -4.1, -3.6, (0, 1, 0))
for v in (-25.5, -40.2, -54.6, -63.4, -77., -89.5, -107.): z = top(v)-4.1; s.box3(left(v)+.3, right(v)-.3, v-.35, v+.35, z-.5, z+.02, CONC); [s.tube((t, v, 2.3), (t, v, z-.4), .33, CONC, 'cast', 10) for t in (left(v)+1.2, right(v)-1.2)]
# ---- the way out: into the old station's hall, and to the walkway over the yard
s.door(11.5, 6.95, 0, 1, HALL); s.door(40.5, -20.95, 0, -1, HALL)
# ---- the mouths in the wall of Granville Square: dark panels just before it
S = [(-20., 9.5), (-16.8, -6.4), (-16.1, -9.5), (-15.4, -12.9), (-10.2, -19.8), (-9., -21.6), (-5.7, -22.2)]; wall = lambda v: float(np.interp(-v, [-x[1] for x in S], [x[0] for x in S]))+.75
for v0, v1, z0, z1 in ((-7., 7.3, 5.1, 9.7), (-11.9, -8., 3., 9.), (-21.9, -12.6, 2.9, 7.2)):
    V = sorted({v0, v1, *[v for _, v in S if v0 < v < v1]}); [s.quad([(wall(a), a, z0), (wall(b), b, z0), (wall(b), b, z1), (wall(a), a, z1)], (14, 15, 17), 'cast', (1, 0, 0)) for a, b in zip(V[:-1], V[1:])]

if __name__ == '__main__':
    smooth(s.m, 35, ('membrane', 'oak', 'metal'), roofs=True); r = lambda P: [[round(float(x), 1) for x in s.A(*p)] for p in P]; slug = 'waterfront-platforms'; (ROOT/'landmarks'/slug).mkdir(exist_ok=True)
    covers = [r(P) for P in ([(-16, -4.6), (1.2, -4.6), (1.2, 7.4), (-17.5, 7.4)], [(-13.5, -18.4), (4.4, -18.4), (4.4, -12), (-13.5, -12)], [(29.6, -18.4), (136, -18.4), (136, -12), (29.6, -12)])]+[r([*shapely.union_all([B]).exterior.coords][:-1]), r([(left(-14.6)-.7, -14.6), (right(-14.6)+.7, -14.6), (right(-102.5)+.7, -102.5), (left(-102.5)-.7, -102.5)])]
    card(slug, 'Waterfront Station platforms (Expo Line, West Coast Express)', *s.A(40, -6), 210, list(outlines('cf362dbc')), covers=covers, exits=s.exits, invented='The Expo Line platform, its stairs, the columns, the fronts of the concourse and the doors are invented, and so are the underside, the sides and the columns of the walkway to the SeaBus: the scan sees only roofs there. The place of the platform between the tracks, all roofs, the West Coast Express platform and where its two stairs run are from the scan.')
    s.m.write(slug, '490500_5458500')
