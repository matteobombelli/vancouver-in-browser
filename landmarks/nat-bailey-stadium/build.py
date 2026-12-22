"""Nat Bailey Stadium (1951), home of the Canadians by Queen Elizabeth Park: the curved covered grandstand, its green seats, the open bleachers,
the painted outfield fence and the floodlight towers. usage: python landmarks/nat-bailey-stadium/build.py
From the 2022 scan: field 74.6 m, grandstand roof 86.5 m, floodlight tops 26 to 37 m above the field; outline from OSM. Rows, colours, fence panels
and lamp racks are invented."""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'city-hall'))
from l6 import Build, Frame, outline, UP

E, N, G = 492240.0, 5454443.0, 74.6
M = Build(E, N, ('wall', .85, 0, None), ('roof', .55, .3, None), ('seats', .7, 0, None), ('steel', .5, .5, None), ('lamps', .4, 0, (3.0, 2.9, 2.5)), ('glass', .15, .35, None))
p = lambda x, y: np.array((E+x, N+y))
GREEN, SEAT, CONC, CREAM, WHITE = (38, 92, 66), (46, 108, 80), (168, 164, 154), (214, 206, 184), (232, 232, 226)
# the seating band: stations along its inner (field) and outer edges, from the west end round to the first-base side
IN = [p(*q) for q in ((-75, 23), (-16, 43), (4, 50.5), (23, 56), (32, 51), (37, 42), (41, 5))]
OUT = [p(*q) for q in ((-82, 43), (-22, 62), (-2, 72), (22, 80), (45, 70), (57, 56), (63, 6))]
ROWS = 9
for s in range(len(IN)-1):
    tall = s >= 1                                                       # the west stretch is the low open bleacher
    lo, hi = G+1.4, G+(7.0 if tall else 4.2)
    at = lambda i, t: IN[i]+(OUT[i]-IN[i])*t
    for k in range(ROWS):
        t0, t1 = k/ROWS, (k+1)/ROWS; z0, z1 = lo+(hi-lo)*k/ROWS, lo+(hi-lo)*(k+1)/ROWS
        a, b, c, d = at(s, t0), at(s+1, t0), at(s+1, t1), at(s, t1)
        col = SEAT if tall else (170, 176, 180)
        M.quad((*a, z0), (*b, z0), (*b, z1), (*a, z1), CONC, 'wall', (*(a-d), 0))
        M.quad((*a, z1), (*b, z1), (*c, z1), (*d, z1), CONC, 'wall', UP)
        u, v, w, x = (at(i, t0+(t1-t0)*q) for i, q in ((s, .45), (s+1, .45), (s+1, .85), (s, .85)))
        for j in range(int(np.linalg.norm(v-u)//3.2)):                   # seats in blocks, an aisle between
            n = int(np.linalg.norm(v-u)//3.2); q0, q1 = j/n, (j+.86)/n
            M.quad((*(u+(v-u)*q0), z1+.42), (*(u+(v-u)*q1), z1+.42), (*(x+(w-x)*q1), z1+.42), (*(x+(w-x)*q0), z1+.42), col, 'seats', UP)
            M.quad((*(u+(v-u)*q0), z1), (*(u+(v-u)*q1), z1), (*(u+(v-u)*q1), z1+.42), (*(u+(v-u)*q0), z1+.42), col, 'seats', (*(a-d), 0))
    # the field wall and the back of the stand
    a, b = IN[s], IN[s+1]; o = OUT[s]-IN[s]
    M.quad((*a, G-.4), (*b, G-.4), (*b, lo), (*a, lo), GREEN, 'wall', (*-o, 0))
    a, b = OUT[s], OUT[s+1]; n = np.array(((b-a)[1], -(b-a)[0])); n = n if n@o > 0 else -n; n /= np.linalg.norm(n); L = np.linalg.norm(b-a)
    M.quad((*a, G-.4), (*b, G-.4), (*b, hi+.9), (*a, hi+.9), CREAM, 'wall', (*n, 0))
    M.quad((*a, hi+.2), (*b, hi+.2), (*b, hi+.9), (*a, hi+.9), CREAM, 'wall', (*-n, 0))
    for j in range(int(L//4)):
        q = a+(b-a)*(j+.5)/int(L//4)+n*.08; d = (b-a)/L
        M.quad((*(q-d*1.2), G+.2), (*(q+d*1.2), G+.2), (*(q+d*1.2), G+2.7), (*(q-d*1.2), G+2.7), GREEN, 'wall', (*n, 0))
    M.quad((*(a+n*.05), hi), (*(b+n*.05), hi), (*(b+n*.05), hi+.9), (*(a+n*.05), hi+.9), GREEN, 'wall', (*n, 0))
for i in (0, len(IN)-1):                                                  # the ends
    hi = G+(4.2 if i == 0 else 7.0); n = IN[i]-IN[1 if i == 0 else i-1]
    M.quad((*IN[i], G-.4), (*OUT[i], G-.4), (*OUT[i], hi), (*IN[i], G+1.4), CREAM, 'wall', (*n, 0))
# the roof over the grandstand, on thin posts, with its green fascia
roof = [p(*q) for q in ((-4, 70), (21, 80), (38, 74), (53, 61), (58, 57), (61, 29), (42, 28), (36, 48), (23, 57), (3, 52))]
ring = shapely.geometry.polygon.orient(shapely.Polygon(roof)); pts = [np.array(q) for q in ring.exterior.coords[:-1]]
M.cap(ring, 86.5, (188, 190, 188), 'roof')
for a, b in zip(pts, pts[1:]+pts[:1]):
    d = b-a; n = (d[1], -d[0], 0)
    M.quad((*a, 85.4), (*b, 85.4), (*b, 86.5), (*a, 86.5), GREEN, 'wall', n)
    M.quad((*a, 85.4), (*b, 85.4), (*b, 85.62), (*a, 85.62), WHITE, 'wall', (-n[0], -n[1], 0))
for t in shapely.get_parts(shapely.constrained_delaunay_triangles(ring)):
    M.tri(*[(x, y, 85.55) for x, y in t.exterior.coords[:3]], (96, 100, 100), 'roof', (0, 0, -1))
for a, b in (((3, 58), (-1, 68)), ((14, 63), (10, 74)), ((24, 66), (22, 77)), ((33, 63), (40, 71)), ((40, 56), (52, 61)), ((45, 44), (59, 45)), ((46, 31), (60, 31))):
    for q in (a, b): M.tube((*p(*q), G), (*p(*q), 85.5), .16, .16, WHITE, 'steel', 4)
M.box(Frame(E+18, N+72, 20), -7, 7, -3, 2.5, 82.4, 85.4, WHITE, 'wall')   # the press box, under the roof
M.quad(*[(*(p(18, 72)+np.array(q)), z) for q, z in (((-5.5, -5.45), 83.2), ((7.0, -.9), 83.2), ((7.0, -.9), 84.6), ((-5.5, -5.45), 84.6))], (70, 96, 116), 'glass', (.34, -.94, 0))
# the outfield fence, with its row of painted boards
fence = [p(*q) for q in ((-75, 23), (-78, 27), (-71, -4), (-65, -33), (-49, -51), (-33, -61), (-4, -71), (20, -67))]
BOARDS = [(30, 84, 62), (38, 66, 120), (170, 48, 40), (224, 182, 52), (30, 84, 62), (226, 224, 214), (30, 84, 62)]
k = 0
for a, b in zip(fence[1:], fence[2:]):
    L = np.linalg.norm(b-a); n = max(1, int(L//4)); d = b-a; o = np.array((d[1], -d[0], 0))/L
    if o[:2]@((a+b)/2-p(-10, -5)) < 0: o = -o
    for j in range(n):
        u, v = a+d*j/n, a+d*(j+1)/n; z0, z1 = M.gz(u)-.2, M.gz(v)-.2
        M.quad((*u, z0), (*v, z1), (*v, z1+2.7), (*u, z0+2.7), BOARDS[k % len(BOARDS)], 'wall', -o)
        M.quad((*u, z0), (*v, z1), (*v, z1+2.7), (*u, z0+2.7), GREEN, 'wall', o); k += 1
# the floodlight towers: a pole and a rack of lamps facing the diamond
for x, y, h in ((-11, -74, 36.6), (-66, -49, 37.0), (67, -8, 37.5), (29, -63, 28.5), (-72, -5, 28.2), (-36, 57, 26.6)):
    q = p(x, y); g = M.gz(q)-.3; top = G+h; d = p(0, 0)-q; d /= np.linalg.norm(d); s = np.array((-d[1], d[0]))
    M.tube((*q, g), (*q, top-1.5), .42, .22, (130, 136, 140), 'steel', 6)
    for r in range(3):
        z = top-2.6+r*.95
        M.tube((*(q-s*2.4), z-.1), (*(q+s*2.4), z-.1), .1, .1, (100, 106, 110), 'steel', 4)
        for j in range(6):
            c = q+s*(-2.1+j*.84)+d*.25
            M.quad((*(c-s*.32), z), (*(c+s*.32), z), (*(c+s*.32), z+.6), (*(c-s*.32), z+.6), (255, 250, 232), 'lamps', (*d, 0))
            M.quad((*(c-s*.32), z), (*(c+s*.32), z), (*(c+s*.32), z+.6), (*(c-s*.32), z+.6), (90, 94, 98), 'steel', (*-d, 0))

M.save('nat-bailey-stadium', 'Nat Bailey Stadium', 180, [i for i, _ in outline('5d3bdc44', '840dbe9e')])
