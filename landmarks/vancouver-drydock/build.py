"""Vancouver Drydock at the foot of St Georges: the 211 m floating dock with its wing-wall cranes and a ship inside, the small dock beside it, and the tall repair hall.
usage: python landmarks/vancouver-drydock/build.py      (docks, hall and cranes measured in the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import plan, smooth, called, grime, ground, bar, rail, mapped, card
m = Mesh(('sheet', .6, .1, None), ('hull', .6, .1, None), ('lamp', .5, 0, (1.0, .94, .82)), ('metal', .45, .4, None), ('glass', .08, .4, None), ('blue', .5, .1, None), ('board', .9, 0, None))
STEEL, STEEL2, DECK, WHITE, BLUE, RED, YEL, DARK, ROOF = (92, 102, 112), (76, 86, 96), (104, 98, 92), (214, 215, 212), (36, 84, 150), (182, 48, 38), (222, 186, 48), (56, 60, 66), (188, 192, 192)
F = Frame(m, 494346.3, 5461520, 33.5)
def dock(F, L, w0, w1, wall, top_, floor, rib=6.):
    """A floating dock: pontoon, two wing walls with ribs and a walkway on top."""
    F.box(-L/2, L/2, w0, w1, -1.5, floor, STEEL2, 'hull', topcol=DECK)
    for a, b, inn in ((w0, w0+wall, w0+wall), (w1-wall, w1, w1-wall)):
        F.box(-L/2, L/2, a, b, floor, top_, STEEL, 'hull', topcol=STEEL2); [F.box(u, u+.3, a-.18, b+.18, floor, top_-.6, STEEL2, 'hull', top=False) for u in np.arange(-L/2+rib, L/2, rib)]
        for v in (a+.15, b-.15): rail(m, [F.at(-L/2, v, top_), F.at(L/2, v, top_)], (196, 198, 196), 'metal', 1.1, 6, 1)
        for u in np.linspace(-L/2+14, L/2-14, max(2, int(L/30))): m.tube(F.at(u, (a+b)/2, top_), F.at(u, (a+b)/2, top_+6), .1, .08, DARK, 'metal', 5); F.box(u-.5, u+.5, (a+b)/2-.3, (a+b)/2+.3, top_+5.8, top_+6.2, (255, 244, 220), 'lamp', bottom=True)
        for u0, u1 in ((-L/2+4, -L/2+12), (L*.12, L*.12+9)): F.box(u0, u1, a+1, b-1, top_, top_+2.8, WHITE, 'sheet', topcol=ROOF)
dock(F, 211, -33.6, 29.6, 7.4, 17.2, 3.4)
S = [(-78, 9), (-60, 11.4), (40, 11.4), (58, 8), (72, .6)]; ring = [(u, v-3) for u, v in S]+[(u, -v-3) for u, v in S[::-1]]; P = ccw([F.xy(*x) for x in ring]); prism(m, P, 4.4, 6.6, (128, 44, 38), 'hull', top=False); prism(m, P, 6.6, 10.6, (38, 52, 84), 'hull', topcol=(120, 74, 62))           # the ship in dock
F.box(-70, -14, -12.4, 6.4, 10.6, 13.0, WHITE, 'sheet', topcol=ROOF); F.box(-66, -40, -11, 5, 13, 15.6, WHITE, 'sheet', topcol=ROOF); F.box(-66.05, -39.95, -11.05, 5.05, 13.9, 14.9, DARK, 'glass', top=False); F.box(-60, -52, -6, 0, 15.6, 19, BLUE, 'blue')
for u in np.arange(-6, 40, 11): F.box(u, u+8, -9.5, 3.5, 10.6, 11.9, (146, 80, 62), 'hull')
for u in np.arange(-70, 60, 7): F.box(u, u+1.6, -6, 0, 3.4, 4.5, (112, 94, 72), 'board')
def wallcrane(F, u, v, z, h, reach, head, col=YEL):
    """A travelling crane on a dock wall: portal, slewing house, lattice jib."""
    for a in (-3, 3):
        for b in (-2.6, 2.6): bar(m, F.at(u+a, v+b, z), F.at(u+a*.6, v+b*.7, z+h*.45), .28, col, 'metal')
    F.box(u-3, u+3, v-2.6, v+2.6, z+h*.45, z+h*.45+.6, col, 'metal', bottom=True); m.tube(F.at(u, v, z+h*.45), F.at(u, v, z+h), 1.2, 1.0, col, 'metal', 10); q = F.xy(u, v); K = Frame(m, *q, head); K.box(-5, 2.4, -1.8, 1.8, z+h, z+h+3.4, col, 'metal', bottom=True, topcol=ROOF); K.box(2.4, 2.45, -1.4, 1.4, z+h+1.4, z+h+2.8, DARK, 'glass')
    A, B = np.array((2.2, z+h+.8)), np.array((2.2+reach*.72, z+h+.8+reach*.68)); n = 9
    for s in (-1, 1): bar(m, K.at(A[0], s*1.1, A[1]), K.at(B[0], s*.35, B[1]), .16, col, 'metal'); [bar(m, K.at(*(lambda t: (A[0]+(B[0]-A[0])*t, s*(1.1-.75*t), A[1]+(B[1]-A[1])*t))(i/n)), K.at(*(lambda t: (A[0]+(B[0]-A[0])*t, -s*(1.1-.75*t), A[1]+(B[1]-A[1])*t))((i+1)/n)), .08, col, 'metal') for i in range(n)]
    bar(m, K.at(-3.5, 0, z+h+3.4), K.at(-2, 0, z+h+9), .16, col, 'metal'); bar(m, K.at(-2, 0, z+h+9), K.at(B[0], 0, B[1]), .05, DARK, 'metal'); m.tube(K.at(B[0], 0, B[1]), K.at(B[0], 0, B[1]-reach*.5), .04, .04, DARK, 'metal', 3)
wallcrane(F, 92, 25.6, 17.2, 14, 24, 215, RED); wallcrane(F, -30, -30, 17.2, 10, 20, 60)
wallcrane(F, 81, -42, 4.25, 18.75, 22, 200, YEL)      # on the mapped pier beside the dock (deck 4.29 m), which shoreworks draws
D = Frame(m, 494453, 5461518, 33.5); dock(D, 64, -13, 13, 3.4, 15.6, 2.6, 5.)                    # small dock
D.box(-26, 24, -5, 5, 4.4, 9.4, (120, 126, 130), 'hull', topcol=(134, 100, 84)); D.box(-22, -8, -4, 4, 9.4, 14.4, WHITE, 'sheet', topcol=ROOF); D.box(-22.05, -7.95, -4.05, 4.05, 11.8, 12.8, DARK, 'glass', top=False)
# ---- the repair hall and its neighbours
def hall(e, n, head, L, W, eave, ridge, g=4.2, doors=3, vents=0):
    H = Frame(m, e, n, head); a, b = L/2, W/2
    for s in (-1, 1):
        m.quad(H.at(-a-.4, s*(b+.4), eave), H.at(a+.4, s*(b+.4), eave), H.at(a+.4, 0, ridge), H.at(-a-.4, 0, ridge), ROOF, 'sheet', (*(H.v*s*.25), 1)); A = np.array(H.xy(-a*s, s*b)); d = H.u*s; N = H.v*s; panel(m, A, d, N, 0, L, g-1, eave, WHITE, 'sheet'); panel(m, A, d, N, 0, L, eave-3, eave-1, BLUE, 'blue', .04); [panel(m, A, d, N, t, t+.14, g, eave-3, (180, 184, 184), 'sheet', .05) for t in np.arange(4, L, 7)]; panel(m, A, d, N, 2, L-2, eave*.55, eave*.55+1.6, (140, 162, 172), 'glass', .05)
        A = np.array(H.xy(s*a, b*s)); d = -H.v*s; N = H.u*s; panel(m, A, d, N, 0, W, g-1, eave, WHITE, 'sheet'); m.tri(H.at(s*a, -b, eave), H.at(s*a, b, eave), H.at(s*a, 0, ridge), WHITE, 'sheet', (*N, 0)); panel(m, A, d, N, 0, W, eave-3, eave-1, BLUE, 'blue', .04)
        for i in range(doors): w = W/doors; block(m, A, d, N, i*w+w*.1, i*w+w*.9, g-.5, eave-5, .15, BLUE, 'blue'); [panel(m, A, d, N, i*w+w*.1, i*w+w*.9, z, z+.1, (60, 108, 176), 'blue', .17) for z in np.arange(g+3, eave-5.2, 3)]; block(m, A, d, N, i*w+w*.4, i*w+w*.6, eave-4.4, eave-4, .6, (255, 240, 212), 'lamp')
    for t in np.linspace(-a+10, a-10, vents) if vents else (): [H.box(t-1.6, t+1.6, v-1.2, v+1.2, eave+.2, ridge+.9, (170, 174, 174), 'metal') for v in (-b*.5, b*.5)]
hall(494538, 5461662.3, 33.5, 135, 44, 28.6, 31.0, vents=6); hall(494494.8, 5461720.7, 124.6, 73, 43, 20.6, 21.6, doors=2); H = Frame(m, 494633.6, 5461626.6, 33.3); H2 = H.xy(0, 15); H1 = H.xy(-6, -15); hall(*H2, 33.3, 74, 30, 10.5, 15.6, doors=2); hall(*H1, 33.3, 62, 30, 10.5, 15.2, doors=2)
# (494297, 5461580): a 135 m shed on the map of which the 2022 scan shows nothing: left out
rep = mapped((494480, 5461710), (494465, 5461721), (494472, 5461715), (494297, 5461580), (494380, 5461560), (494538, 5461662), (494495, 5461721), (494634, 5461627)); card('vancouver-drydock', 'Vancouver Drydock', 494450, 5461590, 330, rep, covers=plan(m)); grime(m, ('sheet',), 120, .7); grime(m, ('hull',), 420, 1., .8); smooth(m); called(m, metal='steel', sheet='metal', blue='steel', coal='gravel', sulphur='sand'); m.write('vancouver-drydock', '494000_5461500')
