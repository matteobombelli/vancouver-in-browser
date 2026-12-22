"""Four Stanley Park buildings: the Teahouse at Ferguson Point, the Third Beach concession, the Second Beach concession and pool house, and the
Vancouver Rowing Club on its piles. usage: python landmarks/stanley-park-pavilions/build.py
Outlines from OSM, heights from the 2022 scan; windows, trim and colours from memory of the real ones."""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('wall', .85, 0, None), ('roof', .8, 0, None), ('glass', .12, .35, (.35, .24, .11)), ('wood', .9, 0, None))
CREAM, WHITE, TEAL, TIMBER, GLASS, CONC = (228, 218, 194), (236, 234, 226), (46, 108, 104), (78, 54, 42), (70, 92, 104), (150, 146, 138)
def windows(a, b, o, L, z, h, pitch, w, frame, mullion=True):
    for s in bays(L, pitch)[0]:
        panel(M, a, b, o, s-w/2-.09, s+w/2+.09, z-.09, z+h+.09, frame, 'wall', .04)
        panel(M, a, b, o, s-w/2, s+w/2, z, z+h, GLASS, 'glass', .07)
        if mullion: panel(M, a, b, o, s-.035, s+.035, z, z+h, frame, 'wall', .09)
def shell(poly, z0, z1, col):
    for a, b, o, L in walls(poly): panel(M, a, b, o, 0, L, z0, z1, col, 'wall')

# ---------------- Teahouse: a low cream cottage with a steep dark roof and a rounded glass conservatory ----------------
E0, N0 = 488572.9, 5460931.6; P = lambda x, y: (E0+x, N0+y); g = ground(E0+10, N0+17)
head = shapely.Polygon([P(*p) for p in ((5.4, 34), (20.4, 28), (15.6, 16.2), (12.6, 15), (6.8, 21.9), (1.6, 24.2))])
stem = shapely.Polygon([P(*p) for p in ((6.8, 21.9), (12.6, 15), (15.6, 16.2), (10.3, 10.7), (7.1, 2.5), (1.6, 7.5), (0.1, 5.4))])
apse = shapely.Polygon([P(*p) for p in ((1.6, 7.5), (0.1, 5.4), (0, 2.4), (1, 1.1), (3.5, 0), (5.8, 1.2), (7.1, 2.5))])
base = g(*P(10, 17))-.4; ROOF = (64, 78, 70)
for poly in (head, stem):
    shell(poly, base, 21.3, CREAM)
    for a, b, o, L in walls(poly):
        if L > 3: windows(a, b, o, L, 19.3, 1.5, 2.1, 1.25, WHITE)
        panel(M, a, b, o, 0, L, 21.05, 21.3, TEAL, 'wall', .1)
hip(M, P(11.2, 25.2), 16.5, 10.0, -22, 21.3, 24.4, ROOF, 'roof')
hip(M, P(7.8, 14.0), 17.0, 7.6, 68, 21.3, 23.4, ROOF, 'roof', .5)
for a, b, o, L in walls(apse):                                                    # conservatory
    panel(M, a, b, o, 0, L, base, 19.0, CREAM, 'wall'); panel(M, a, b, o, 0, L, 19.0, 21.0, GLASS, 'glass')
    panel(M, a, b, o, 0, .09, 19.0, 21.0, WHITE, 'wall', .04); panel(M, a, b, o, 0, L, 20.9, 21.15, WHITE, 'wall', .05)
    M.tri((*a, 21.1), (*b, 21.1), (*P(4.2, 5.6), 22.4), (140, 168, 176), 'glass', (0, 0, 1))
for x, y in ((9, 27), (14, 23)): box(M, P(x, y), .9, .9, 22.5, 25.4, -22, (150, 90, 70), 'wall')

# ---------------- Third Beach concession: flat-roofed, serving windows under an overhang ----------------
E0, N0 = 488662.4, 5461154.5
third = shapely.Polygon([(E0+x, N0+y) for x, y in ((9.1, 21.5), (8.6, 28), (0, 27.5), (1.1, 10.9), (15.4, 0), (20.6, 6.1), (17, 8.8), (19.6, 12), (16.9, 17.1), (15.7, 16.9), (13.1, 21.8))])
g = ground(E0+10, N0+14); base = g(E0+10, N0+14)-.3
shell(third, base, 13.9, (214, 204, 182))
for a, b, o, L in walls(third):
    if L > 3.5: windows(a, b, o, L, 11.9, 1.2, 2.4, 1.8, TIMBER)
    panel(M, a, b, o, 0, L, 11.6, 11.85, TIMBER, 'wall', .25)
over = third.buffer(.9, join_style=2)
for a, b, o, L in walls(over): panel(M, a, b, o, 0, L, 13.85, 14.3, TEAL, 'roof')
M.cap(over, 14.3, (176, 170, 158), 'roof')
for p in shapely.get_parts(shapely.constrained_delaunay_triangles(over)): M.tri(*[(x, y, 13.85) for x, y in p.exterior.coords[:3]], CREAM, 'roof', (0, 0, -1))

# ---------------- Second Beach: the curved concession and change house by the pool ----------------
E0, N0 = 489032.9, 5460312.0
second = shapely.Polygon([(E0+x, N0+y) for x, y in ((26.6, 0), (30.8, 13.3), (22.3, 18.4), (18.9, 22.1), (14.8, 29.5), (13.2, 40), (1.3, 41.8), (1.3, 31.4), (0, 31.3), (1.3, 26.4), (.2, 25.9), (5.8, 14.5), (3.6, 12.8), (8.3, 6.9), (15.7, 1.1), (17.6, 4.3))])
g = ground(E0+15, N0+20); base = g(E0+15, N0+20)-.3
shell(second, base, 6.3, CREAM)
for a, b, o, L in walls(second):
    if L > 3: windows(a, b, o, L, 4.2, 1.35, 2.3, 1.7, TEAL)
    panel(M, a, b, o, 0, L, 5.95, 6.65, TEAL, 'wall', .12)
M.cap(second, 6.5, (168, 164, 156), 'roof')
c = (489045.0, 5460331.0); box(M, c, 14, 5.2, 6.4, 8.2, -55, CREAM, 'wall', top=False)
u, v = turn(-55)
for s in (1, -1):
    for t in np.arange(-5.6, 5.7, 1.6):
        q = np.array([*c, 0])+v*s*2.62+u*t; M.quad(q-u*.55+(0, 0, 6.9), q+u*.55+(0, 0, 6.9), q+u*.55+(0, 0, 7.8), q-u*.55+(0, 0, 7.8), GLASS, 'glass', v*s)
hip(M, c, 14, 5.2, -55, 8.2, 9.0, TEAL, 'roof', .5)

# ---------------- Vancouver Rowing Club: a timber-trimmed clubhouse on a piled deck over Coal Harbour ----------------
C = np.array([490244.0, 5460439.0]); A = 7.0; u, v = turn(A); DECK, EAVE = 3.9, 8.6
R = lambda x, y: np.array([*C, 0])+u*x+v*y
box(M, C, 37, 33, DECK-.45, DECK, A, (136, 120, 100), 'wood', bottom=True)
for x in np.linspace(-17.8, 17.8, 9):
    for y in np.linspace(-15.8, 15.8, 8):
        if abs(x) < 13 and -8 < y < 8: continue
        M.tube(R(x, y)+(0, 0, -1.2), R(x, y)+(0, 0, DECK-.4), .22, .2, (72, 58, 44), 'wood', 4)
def rail(pts, z):
    for a, b in zip(pts, pts[1:]+pts[:1]):
        M.tube(a+(0, 0, z+1.05), b+(0, 0, z+1.05), .06, .06, WHITE, 'wall', 3)
        L = np.linalg.norm(b-a)
        for t in np.arange(0, L, 2.2): M.tube(a+(b-a)*t/L+(0, 0, z), a+(b-a)*t/L+(0, 0, z+1.05), .05, .05, WHITE, 'wall', 3)
rail([R(18.2, 16.2), R(-18.2, 16.2), R(-18.2, -16.2), R(18.2, -16.2)], DECK)
body = shapely.Polygon([R(x, y)[:2] for x, y in ((-15, -10.5), (16, -10.5), (16, 8), (-15, 8))])
for a, b, o, L in walls(body):
    panel(M, a, b, o, 0, L, DECK, EAVE, WHITE, 'wall')
    windows(a, b, o, L, DECK+.5, 1.8, 2.5, 1.7, TIMBER)
    windows(a, b, o, L, DECK+2.9, 1.3, 2.5, 1.7, TIMBER)
    for s in np.linspace(0, L-.18, int(L//2.5)+1): panel(M, a, b, o, s, s+.18, DECK+2.5, EAVE, TIMBER, 'wall', .1)
    for z in (DECK+2.4, EAVE-.25): panel(M, a, b, o, 0, L, z, z+.22, TIMBER, 'wall', .11)
gallery = shapely.Polygon([R(x, y)[:2] for x, y in ((-16.8, -13), (17.8, -13), (17.8, 9.6), (-16.8, 9.6))])
for a, b, o, L in walls(gallery): panel(M, a, b, o, 0, L, DECK+2.35, DECK+2.6, TIMBER, 'wood'); panel(M, a, b, o, 0, L, DECK+3.55, DECK+3.65, WHITE, 'wall')
M.cap(gallery.difference(body), DECK+2.6, (150, 132, 108), 'wood')
for p in shapely.get_parts(gallery):
    for s in np.arange(0, p.exterior.length, 3.1):
        q = p.exterior.interpolate(s); M.tube((q.x, q.y, DECK), (q.x, q.y, DECK+3.6), .09, .09, WHITE, 'wall', 4)
SHINGLE, BARGE = (96, 80, 68), (70, 50, 40)
for a, b, o, L in walls(shapely.Polygon([R(x, y)[:2] for x, y in ((-16, -11.7), (17, -11.7), (17, 9.3), (-16, 9.3))])): panel(M, a, b, o, 0, L, EAVE-.05, EAVE+.25, TIMBER, 'roof')
hip(M, R(.5, -1.2)[:2], 32, 20, A, EAVE+.2, 14.3, SHINGLE, 'roof', .7)            # the big hipped roof
def gable(x, y, span, length, head, eave, ridge):
    """A gable facing `head` degrees from the building's long side: half-timbered end."""
    a = A+head; hip(M, R(x, y)[:2], length, span, a, eave, ridge, SHINGLE, 'roof', .35, gable=True, gcol=WHITE)
    w, side = turn(a); e = R(x, y)+w*(length/2+.4)
    for sgn in (1, -1): M.tube(e+side*sgn*(span/2+.35)+(0, 0, eave), e+(0, 0, ridge+.05), .14, .14, BARGE, 'wood', 4)
    for t in (-.45, 0, .45): M.tube(e+side*t*span/2+(0, 0, eave), e+side*t*span/2+(0, 0, ridge-(ridge-eave)*abs(t)*.9-.1), .08, .08, BARGE, 'wood', 4)
    M.tube(e+side*-span*.3+(0, 0, eave+(ridge-eave)*.35), e+side*span*.3+(0, 0, eave+(ridge-eave)*.35), .09, .09, BARGE, 'wood', 4)
gable(.5, -4.5, 11, 15, -90, 11.0, 16.3)                                           # the tall front gable
gable(.5, 2.0, 9, 14, 90, 10.5, 15.4)
gable(-9.5, -5.5, 6.5, 8.5, -90, 9.3, 12.6); gable(10.5, -5.5, 6.5, 8.5, -90, 9.3, 12.6)

save(M, 'stanley-park-pavilions', 'Stanley Park pavilions', 489300, 5460800, 1800,
     ['989871c8-234b-450b-af79-20882b0f9076', '94bb881f-38dd-45c4-bd53-6a0b2b39015a', '0f078e4a-1b24-4ca8-b2d5-81f011b2297b', 'ce500537-2cc0-4283-8b01-6549094fe3cd'])
