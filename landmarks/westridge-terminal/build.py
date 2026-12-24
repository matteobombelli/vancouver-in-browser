"""Westridge Marine Terminal: its three tanks, the new berths' pipe racks, loading arms and mooring dolphins' gear, and the old dock, from the 2022 scan and OSM.
usage: python landmarks/westridge-terminal/build.py      (in 2022 the new berths were still a building site: their loading arms, gangway towers and lamps are drawn finished, from general knowledge)"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-mountain-terminal'))
from tanks import *
m = mesh(); T = resolve(site((503200, 5459430, 503500, 5459640))); F = [f for _, _, f in T]; L = []; K = []; YEL = (214, 176, 60)
for i, q, f in T: draw(m, f, pipe=200); print(i[:8], {k: round(float(v), 1) for k, v in f.items()})
water = lambda e, n: max(ground(e, n), 0.)
def arm(A, u, v, z, s, col=YEL):
    """A loading arm at (u, v) in frame A, folded up, reaching out to side s."""
    A.box(u-.5, u+.5, v-.5, v+.5, z, z+1.1, CONC, 'cast'); A.tube((u, v, z+1), (u, v, z+9.5), .3, col, 'paint', 7); A.tube((u, v-s*1.6, z+8), (u, v+s*4.6, z+17.5), .22, col, 'paint', 6); A.tube((u, v+s*4.6, z+17.5), (u, v+s*5.6, z+9), .18, col, 'paint', 6); A.box(u-.45, u+.45, *sorted((v-s*1.3, v-s*2.6)), z+6.8, z+8.4, (96, 100, 102), 'steel')
def lamp(e, n, z, h=11.):
    m.tube((e, n, z), (e, n, z+h), .13, .08, STEEL, 'steel', 6); A = Frame(m, e, n, 0); A.box(-.6, .6, -.25, .25, z+h, z+h+.25, (255, 230, 180), 'lamp', bottom=True); L.append([round(e, 1), round(n, 1), round(z+h, 1)])
def platform(c, head, half, z, sides=(-1, 1)):
    """What stands on a loading platform: arms and a gangway tower at each berth, manifold, shelter, crane, lamps."""
    A = Frame(m, *c, head); hu, hv = half
    for s in sides:
        for u in (-6, -1.5, 3): arm(A, u, s*(hv-3), z, s)
        A.box(8.4, 11.4, *sorted((s*(hv-5), s*(hv-2))), z, z+.4, CONC, 'cast')
        for u in (8.5, 11.3):
            for v in (hv-4.9, hv-2.1): A.tube((u, s*v, z), (u, s*v, z+13), .13, STEEL, 'steel', 4)
        for k in range(5): A.box(8.4, 11.4, *sorted((s*(hv-5), s*(hv-2))), z+2.5*k+2.4, z+2.5*k+2.5, STEEL, 'steel', bottom=True)
        A.tube((9.9, s*(hv-2), z+10.2), (9.9, s*(hv+5), z+12.5), .3, (206, 210, 208), 'paint', 5)
        for u in (-hu+1, hu-1): lamp(*A.xy(u, s*(hv-1.4)), z)
        for q in range(4): A.tube((-9, s*(hv-6-q*.7), z+1.1+.25*(q % 2)), (6, s*(hv-6-q*.7), z+1.1+.25*(q % 2)), .24, (200, 204, 204), 'pipe', 6)
    A.box(-hu+2, -hu+9, -3, 3, z, z+3.6, (206, 210, 208), 'paint', topcol=(150, 154, 156)); A.box(-hu+1.95, -hu+9.05, -3.05, 3.05, z+1.4, z+2.6, (44, 54, 62), 'glass', top=False); K.append(shapely.Polygon([A.xy(-hu, -hv), A.xy(hu, -hv), A.xy(hu, hv), A.xy(-hu, hv)]))
platform((503265.5, 5459878), 107, (17.5, 27), 6.15); platform((503589, 5459947), 107, (12, 20.5), 5.95)
# pipes: from the west platform up the trestle, down the causeway to the shore; and to the east platform
R1 = [(503279, 5459869.5, 10.6), (503330, 5459853.5, 12.6), (503421, 5459825.5, 13.6)]; R2 = [(503421, 5459825.5, 13.6), (503410, 5459791, 13), (503392, 5459735, 11.4), (503386, 5459712, 10.4)]; R3 = [(503428, 5459832, 12.4), (503455, 5459916, 9.6), (503508, 5459929, 9.4), (503576, 5459945, 9.6)]
for r, w in ((R1, 5.4), (R2, 5.4), (R3, 4.2)): rack(m, r, w, (-2.3, 0), 4, 9, foot=water, brace=2); K.append(shapely.LineString([q[:2] for q in r]).buffer(w/2+.4))
for r in (R1, R3):
    for a, b in zip(r, r[1:]):
        for t in np.arange(.15, 1, 40/np.hypot(b[0]-a[0], b[1]-a[1])): x = np.array(a)+(np.array(b)-a)*t; lamp(x[0]+1.2, x[1]+3.4, 5.5, 9)
G = vec('osm_infrastructure', (503090, 5459830, 503330, 5459940)); D = [q for q in G[G['class'].eq('pier')].geometry if 120 < q.area < 180]    # mooring and breasting dolphins: hooks, a rail, a lamp; catwalks between them
for q in D: c = q.centroid; A = Frame(m, c.x, c.y, 107); A.box(-1.1, 1.1, -.6, .6, 5.1, 6.1, (196, 70, 48), 'paint'); [A.tube((u, v, 5.1), (u, v, 6.2), .05, YEL, 'paint', 4) for u in (-5, 0, 5) for v in (-5, 5)]; [A.tube((-5, v, 6.2), (5, v, 6.2), .05, YEL, 'paint', 4) for v in (-5, 5)]; lamp(*A.xy(4, 0), 5.1, 5)
def walk(p, q, z=5.6):
    p, q = np.array(p, float), np.array(q, float); d = (q-p)/np.hypot(*(q-p)); A = Frame(m, *((p+q)/2), np.degrees(np.arctan2(*d))); h = np.hypot(*(q-p))/2; A.box(-h, h, -.7, .7, z-.12, z, STEEL, 'steel', bottom=True)
    for v in (-.7, .7): [A.tube((-h, v, z+t), (h, v, z+t), .05, YEL, 'paint', 4) for t in (.55, 1.1)]; [A.tube((-h+2*h*i/6, v, z), (-h+2*h*i/6, v, z+1.1), .05, YEL, 'paint', 3) for i in range(7)]
C = sorted([(q.centroid.x, q.centroid.y) for q in D]); N = [c for c in C if c[1] > 5459900-(c[0]-503178)*.31+8 or c[0] < 503180]; S_ = [c for c in C if c not in N]
for row, start in ((N, None), (S_, N[2] if len(N) > 2 else None)):
    row = ([start] if start else [])+row
    for p, q in zip(row, row[1:]):
        d = np.array(q)-p; l = np.hypot(*d); d = d/l
        if 14 < l < 75 and not K[0].buffer(-2).crosses(shapely.LineString([p, q])): walk(np.array(p)+d*6, np.array(q)-d*6)
A = Frame(m, 503612, 5459787, 76)                                                  # the old dock
arm(A, 4, -3, 4.5, -1); arm(A, -1, -3, 4.5, -1); A.box(-19, -12, -2.6, 2.4, 4.5, 7.7, (206, 210, 208), 'paint', topcol=(150, 154, 156)); [lamp(*A.xy(u, 5), 4.5, 9) for u in (-36, 0, 36)]
rack(m, [(503608, 5459776, 6.6), (503597, 5459734, 6.6), (503594, 5459712, 7.4)], 2.4, (0,), 3, 8, foot=water, brace=0)
R = discs(F, 1.)+K; card('westridge-terminal', 'Westridge Marine Terminal', 503420, 5459720, 640, outlines_in(*discs(F, 1.)), covers=rings(R), lights=L); smooth(m, mats=('paint', 'cast', 'pipe')); m.write('westridge-terminal', leaf(503420, 5459720)); print(len(D), 'dolphins', len(N), len(S_))
