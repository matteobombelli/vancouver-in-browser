"""Chan Centre for the Performing Arts, UBC (Bing Thom, 1997): the zinc-shingled drum of the concert hall with its white crown, the concrete drum of the small theatre covered in ivy, the glass lobby between.
usage: python landmarks/chan-centre/build.py      (outlines and heights from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, local, curtain, outlines, card
m = Mesh(('cast', .9, 0, None), ('zinc', .42, .45, None), ('white', .55, 0, None), ('glass', .08, .4, None), ('steel', .45, .4, None), ('leaves', .95, 0, None), ('warm', .6, 0, (1.0, .72, .38)), ('membrane', .9, 0, None))
C, HEAD = (481442.62, 5457477.17), 30; to, back = local(C, HEAD)
ZINC, ZINC2, SEAM, WHITE, CONC, CONC2, GLASS, DARK, ROOF = (122, 130, 138), (110, 118, 127), (146, 153, 160), (222, 222, 216), (168, 165, 157), (150, 147, 140), (74, 92, 96), (52, 54, 58), (150, 148, 142)
G = lambda v, u: ground(*back((v, u)))
def oval(c, a, b, turn, n):
    t = np.arange(n)*2*np.pi/n; r = np.radians(turn); x, y = a*np.cos(t), b*np.sin(t); return back(np.c_[c[0]+x*np.cos(r)-y*np.sin(r), c[1]+x*np.sin(r)+y*np.cos(r)])
# ---- the hall: an oval drum 104.8 high, shingled in lozenges, seams standing proud
HALL, HA, HB, HT = (5.6, -5.8), 18.6, 25.9, 2; g = min(G(5, 21), G(25, -5), G(3, -33), G(-14, -5))-1; WALL, TOP = 101.6, 104.8
p = oval(HALL, HA, HB, HT, 72); rows = np.linspace(88, WALL, 9)
for i in range(72):
    a, b = p[i], p[(i+1) % 72]; e = b-a; n = np.array([e[1], -e[0]])/np.linalg.norm(e); m.quad((*a, g), (*b, g), (*b, 88), (*a, 88), CONC2, 'cast', (*n, 0))
    for j, (z0, z1) in enumerate(zip(rows, rows[1:])):                                       # each cell two lozenges halves, two greys
        k = (i+j) % 2; c0, c1 = (ZINC, ZINC2) if k else (ZINC2, ZINC); A, B, D, E = (*a, z0), (*b, z0), (*b, z1), (*a, z1)
        (m.tri(A, B, D, c0, 'zinc', (*n, 0)), m.tri(A, D, E, c1, 'zinc', (*n, 0))) if k else (m.tri(A, B, E, c0, 'zinc', (*n, 0)), m.tri(B, D, E, c1, 'zinc', (*n, 0)))
        o = n*.05; u, v = ((*(a+o), z0), (*(b+o), z1)) if k else ((*(b+o), z0), (*(a+o), z1)); m.tube(u, v, .045, .045, SEAM, 'zinc', 3)
    m.tube((*(a+n*.05), 88), (*(a+n*.05), WALL), .05, .05, SEAM, 'zinc', 3)
for s, da, z0, z1 in ((1, .15, WALL, WALL+.5), (1, 1.35, 103.9, TOP)):                        # crown: a recess with glazing, then the wide white rim on brackets
    q = oval(HALL, HA+da, HB+da, HT, 72); prism(m, [tuple(x) for x in q], z0, z1, WHITE, 'white', topcol=(206, 206, 200)); m.cap(shapely.Polygon(q), z0+.0, (150, 150, 146), 'white') if False else None
q, r = oval(HALL, HA+1.35, HB+1.35, HT, 72), oval(HALL, HA-.5, HB-.5, HT, 72)
for i in range(72): j = (i+1) % 72; m.quad((*q[i], 103.9), (*q[j], 103.9), (*r[j], 103.7), (*r[i], 103.7), (188, 188, 182), 'white', (0, 0, -1)); e = r[j]-r[i]; m.quad((*r[i], WALL+.4), (*r[j], WALL+.4), (*r[j], 103.8), (*r[i], 103.8), (92, 104, 108), 'glass', (e[1], -e[0], 0))
rim, foot = oval(HALL, HA+1.1, HB+1.1, HT, 48), oval(HALL, HA+.1, HB+.1, HT, 48)
for a, b in zip(rim, foot): m.tube((*b, WALL+.3), (*a, 103.95), .09, .14, WHITE, 'white', 4)
m.cap(shapely.Polygon(oval(HALL, HA-2.2, HB-2.2, HT, 48)), TOP+.04, ROOF, 'membrane'); F = Frame(m, *back(HALL), HEAD)
for u, v, w, l in ((8, -4, 3, 5), (-9, 3, 2.5, 4)): F.box(u, u+l, v, v+w, TOP, TOP+1.3, (176, 178, 176), 'steel')
# ---- small theatre: a concrete drum to the south, ivy over its brow, the main doors cut into it
T, TA, TB = (-3.8, -45.6), 8.9, 11.4; q = oval(T, TA, TB, 8, 48); gd = min(G(-14, -50), G(-4, -58), G(-14, -40)); rng = np.random.default_rng(3)
door = to((481407, 5457434))
for i in range(48):
    a, b = q[i], q[(i+1) % 48]; e = b-a; L = np.linalg.norm(e); d = e/L; n = np.array([d[1], -d[0]]); mid = to((a+b)/2); near = np.hypot(*(mid-door)) < 5.2; zb = 88.6 if False else gd+3.9
    panel(m, a, d, n, 0, L, gd-1 if not near else zb, 90.3, CONC, 'cast')
    if near: panel(m, a-n*1.4, d, n, -.3, L+.3, gd-.5, zb, (96, 84, 62), 'warm' if i % 2 else 'glass'); m.quad((*a, zb), (*b, zb), (*(b-n*1.5), zb), (*(a-n*1.5), zb), CONC2, 'cast', (0, 0, -1)); block(m, a, d, n, -.04, .04, gd-.3, zb, -1.25, DARK, 'steel', -1.4); block(m, a, d, n, 0, L, gd+2.5, gd+2.62, -1.25, DARK, 'steel', -1.4)
    elif i % 6 == 0: block(m, a, d, n, 0, .05, gd, 90.3, .02, CONC2, 'cast')
    for k in range(5):                                                                        # ivy: a ragged curtain from the brow down
        t0 = L*k/5; h = 1.6+2.6*rng.random()+(1.2 if not near else 0); c = [(74, 96, 48), (88, 106, 54), (64, 84, 44)][rng.integers(3)]
        if near or mid[1] < T[1]+7: block(m, a, d, n, t0, t0+L/5+.03, 90.35-h, 90.42, .1+.1*rng.random(), c, 'leaves', 0)
m.cap(shapely.Polygon(q), 89.9, ROOF, 'membrane'); r = oval(T, TA-.35, TB-.35, 8, 48)
for i in range(48): j = (i+1) % 48; m.quad((*q[i], 90.3), (*q[j], 90.3), (*r[j], 90.3), (*r[i], 90.3), CONC, 'cast', UP); e = r[j]-r[i]; m.quad((*r[i], 89.9), (*r[j], 89.9), (*r[j], 90.3), (*r[i], 90.3), CONC, 'cast', (-e[1], e[0], 0))
o = back(door); w = back(T)-o; w /= -np.linalg.norm(w); D = Frame(m, *o, np.degrees(np.arctan2(w[0], w[1])))
D.box(-1.2, 3.2, -4.6, 4.6, gd+2.75, gd+2.95, DARK, 'steel', bottom=True)
for v in np.arange(-4.4, 4.5, 1.1): D.box(-1.2, 3.3, v-.05, v+.05, gd+2.95, gd+3.15, DARK, 'steel')
for v in (-3.6, 3.6): D.tube((2.6, v, gd-.3), (2.6, v, gd+2.8), .09, DARK, 'steel', 8)
# ---- the lobby: leaning glass wall round the west side, dark steel columns, a glass-and-steel roof
arc = [(-6.5, -34.5), (-10.5, -34.0), (-14.6, -30), (-18, -23.5), (-20, -15), (-21.2, -6), (-22.4, 1.5), (-20.5, 4)]; L_ = back(arc); zl = 88.4
for a, b in zip(L_[::-1], L_[:-1][::-1]):
    e = b-a; L = np.linalg.norm(e); d = e/L; n = np.array([d[1], -d[0]]); n, a, d = (n, a, d) if n@(np.array(C)-a) < 0 else (-n, b, -d); gz = min(ground(*a), ground(*b))
    k = max(2, round(L/1.7)); lean = 1.1; A = lambda t, z: (*(a+d*t+n*(lean*(z-gz)/(zl-gz))), z)
    m.quad(A(0, gz-.3), A(L, gz-.3), A(L, zl), A(0, zl), GLASS, 'glass', (*n, 0))
    for t in np.linspace(0, L, k+1): m.tube(np.add(A(t, gz-.2), (*n*.06, 0)), np.add(A(t, zl), (*n*.06, 0)), .05, .05, DARK, 'steel', 4)
    for z in (gz+.05, gz+2.3, gz+2.4+(zl-gz-2.4)/2, zl): m.tube(np.add(A(0, z), (*n*.06, 0)), np.add(A(L, z), (*n*.06, 0)), .05, .05, DARK, 'steel', 4)
    c = a+d*L/2-n*1.6; m.tube((*c, gz-.5), (*c, zl), .22, .22, DARK, 'steel', 8)
lobby = shapely.Polygon(back([(-6.5, -36), *arc[1:], (-14, 14), (-5, 21), (3, 8), (3, -30)])).buffer(1.2); m.cap(lobby.difference(shapely.Polygon(p)).difference(shapely.Polygon(q)), zl+.05, (120, 128, 130), 'membrane')
for s in np.linspace(.03, .97, 17):                                                           # roof ribs that reach over the glass
    P = shapely.LineString(L_); a = np.array(P.interpolate(s, normalized=True).coords[0]); w = a-back(HALL); w /= np.linalg.norm(w); m.tube((*(a-w*6), zl+.35), (*(a+w*2.4), zl+.2), .1, .06, DARK, 'steel', 4)
# ---- the stage house and studios behind: board-marked concrete boxes
osm = shapely.make_valid(list(outlines('94453627').values())[0]); poly = lambda *q: shapely.Polygon(back(q)).intersection(osm.buffer(.5))
for P, z, col in ((poly((-34, 18.5), (-18.2, 32.6), (-5.2, 21), (-6.5, 14), (-14.5, 7.5), (-19.2, 4), (-26, 4), (-29.8, 7), (-32, 13)), 93.6, CONC), (poly((-16.8, 31.8), (-10.5, 37), (17.6, 30.7), (20.3, 20.4), (17.5, 16), (4, 18.5), (-5, 18.5), (-5.2, 21)), 88.3, CONC), (poly((14.6, 24), (20.6, 36.2), (40.9, 23.7), (36.6, 14.1), (20.3, 20.4)), 90.6, CONC2)):
    P = max(shapely.get_parts(P), key=lambda g: g.area); base = min(ground(*c) for c in P.exterior.coords)-1; prism(m, P, base, z, col, 'cast', topcol=ROOF, topmat='membrane')
    for a, d, n, L in edges(P, 2):
        if shapely.Polygon(p).buffer(1).contains(shapely.Point(a+d*L/2)): continue
        block(m, a, d, n, 0, L, z-.1, z+.55, .06, CONC, 'cast', -.35)
        for t in np.arange(2.4, L-.4, 2.4): panel(m, a, d, n, t, t+.05, base, z, (138, 135, 128), 'cast', .012)
        for zz in np.arange(base+4, z-.5, 2.6): panel(m, a, d, n, 0, L, zz, zz+.05, (138, 135, 128), 'cast', .012)
        if L > 14: b0 = ground(*(a+d*L*.5+n*2)); curtain(m, a, d, n, L*.36, L*.62, b0+2.9, b0+5.6, GLASS, DARK, 1.5, [b0+4.2], bmat='steel'); panel(m, a, d, n, L*.7, L*.7+3.4, b0-.4, b0+3.4, (122, 112, 98), 'steel', .05); panel(m, a, d, n, L*.7+3.8, L*.7+7.2, b0-.4, b0+3.4, (122, 112, 98), 'steel', .05)
card('chan-centre', 'Chan Centre for the Performing Arts', *C, 90, outlines('94453627')); smooth(m); m.write('chan-centre', '481000_5457000')
