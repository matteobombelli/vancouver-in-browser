"""Thunderbird Stadium, UBC (1967): one curved concrete stand whose roof hangs from twelve concrete masts.
usage: python landmarks/thunderbird-stadium/build.py      (masts, roof and field from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, rail, mapped, card
m = Mesh(('cast', .9, 0, None), ('white', .7, 0, None), ('seat', .6, 0, None), ('yellow', .7, 0, None), ('glass', .08, .4, None), ('dark', .5, .4, None), ('membrane', .9, 0, None), ('lamp', .5, 0, (1.0, .95, .85)))
M = np.array([(482182.5, 5455841), (482187.5, 5455836), (482193, 5455830.5), (482197.5, 5455824.5), (482202, 5455818.5), (482205.8, 5455812), (482209.3, 5455805), (482212.2, 5455798.5), (482214.8, 5455791.5), (482216.8, 5455784.5), (482218.5, 5455777), (482219.8, 5455769.5)])
s = np.linalg.lstsq(np.c_[2*M, np.ones(12)], (M**2).sum(1), rcond=None)[0]; O = s[:2]; R = float(np.hypot(*(M-O).T).mean()); ang = np.arctan2(*(M-O).T[::-1]); a0, a1 = ang.max(), ang.min(); st = (a0-a1)/11; a0 += st*.62; a1 -= st*.55; print('radius', round(R, 1))
CONC, CONC2, WHITE, BLUE, YEL, ROOF, DARK, SEAT = (176, 172, 162), (156, 152, 143), (214, 213, 206), (34, 62, 132), (226, 178, 44), (188, 187, 180), (54, 56, 60), (196, 194, 186)
FRONT, BACK, FIELD, DECK = R-17.6, R+16.6, 77.6, 86.7; P = lambda r, a, z: (O[0]+r*np.cos(a), O[1]+r*np.sin(a), z); N = 33; T = np.linspace(a0, a1, N+1)                      # a falls: left to right as seen from the field
rad = lambda a, s=1: (s*np.cos(a), s*np.sin(a), 0)
def ring(r0, z0, r1, z1, col, mat, out, ts=T):
    """A strip round the curve between two edges."""
    for a, b in zip(ts, ts[1:]): m.quad(P(r0, a, z0), P(r0, b, z0), P(r1, b, z1), P(r1, a, z1), col, mat, out if out[2] else rad((a+b)/2, out[0]))
TB, T = T, T[3:]                                                                             # the first bay stands on a grass bank: no seats there
# ---- seats: 17 rows from the deck down to the field, blue chairs in the middle, benches at the sides
ROWS = 17; dr, dz = 16.2/ROWS, (DECK-79.2)/ROWS; r0 = R-1.6-ROWS*dr
for i in range(ROWS):
    r, z = r0+i*dr, 79.2+i*dz; ring(r, z, r, z+dz, CONC2, 'cast', (-1, 0, 0)); ring(r, z+dz, r+dr, z+dz, CONC, 'cast', UP)
    for k in range(12):
        x0, x1 = T[0]+(T[-1]-T[0])*(k+.06)/12, T[0]+(T[-1]-T[0])*(k+.94)/12; mid = 3 <= k <= 8; ts = np.linspace(x0, x1, 3); col = BLUE if mid else SEAT; zz = z+dz
        ring(r+.18, zz+.40, r+.62, zz+.40, col, 'seat', UP, ts); ring(r+.18, zz+.30, r+.18, zz+.40, col, 'seat', (-1, 0, 0), ts)
        if mid: ring(r+.64, zz+.40, r+.72, zz+.82, tuple(int(c*.85) for c in col), 'seat', (-1, 0, 0), ts)
ring(r0, FIELD-1, r0, 79.2, CONC, 'cast', (-1, 0, 0)); ring(r0-.25, FIELD-1, r0-.25, 80.2, BLUE, 'seat', (-1, 0, 0)); ring(r0-.25, 80.2, r0, 80.2, BLUE, 'seat', UP); ring(r0, 79.2, r0, 80.2, BLUE, 'seat', (1, 0, 0))
ring(R-1.6, DECK, BACK, DECK, CONC, 'cast', UP, TB)
TS, T = T, TB
# (side walls follow with the roof)
# ---- press box along the back, yellow below and between the windows
for k in range(12):
    x0, x1 = T[0]+(T[-1]-T[0])*k/12, T[0]+(T[-1]-T[0])*(k+1)/12; ts = np.linspace(x0, x1, 3)
    if 2 <= k <= 9: ring(R-1.2, DECK, R-1.2, 88.5, YEL, 'yellow', (-1, 0, 0), ts); ring(R-1.7, 88.5, R-1.7, 90.9, YEL, 'yellow', (-1, 0, 0), ts); ring(R-1.2, 88.5, R-1.7, 88.5, YEL, 'yellow', (0, 0, -1), ts); ring(R-1.75, 89.1, R-1.75, 90.4, (74, 92, 98), 'glass', (-1, 0, 0), ts); [m.tube(P(R-1.8, a, 89.1), P(R-1.8, a, 90.4), .05, .05, DARK, 'dark', 4) for a in np.linspace(x0, x1, 5)]
# ---- the roof: flat over the deck, tilted up over the seats, thin white edge, concrete ribs
F0, F1 = 93.65, 91.25
ring(FRONT, F0, R, F1, ROOF, 'membrane', UP); ring(R, F1, BACK, F1, ROOF, 'membrane', UP); ring(FRONT, F0-.42, R, F1-.55, WHITE, 'white', (0, 0, -1)); ring(R, F1-.55, BACK, F1-.55, WHITE, 'white', (0, 0, -1)); ring(FRONT, F0-.42, FRONT, F0, WHITE, 'white', (-1, 0, 0)); ring(BACK, F1-.55, BACK, F1+.35, WHITE, 'white', (1, 0, 0)); ring(BACK-.3, F1, BACK-.3, F1+.35, WHITE, 'white', (-1, 0, 0)); ring(BACK-.3, F1+.35, BACK, F1+.35, WHITE, 'white', UP)
for a, s in ((T[0], 1), (T[-1], -1)):
    o = (-np.sin(a)*s, np.cos(a)*s, 0); m.quad(P(FRONT, a, F0-.42), P(R, a, F1-.55), P(R, a, F1), P(FRONT, a, F0), WHITE, 'white', o); m.quad(P(R, a, F1-.55), P(BACK, a, F1-.55), P(BACK, a, F1+.1), P(R, a, F1), WHITE, 'white', o)
    e = TS[0] if s > 0 else TS[-1]; m.quad(P(r0, e, FIELD-1), P(R-1.6, e, FIELD-1), P(R-1.6, e, DECK+.9), P(r0, e, 80.1), CONC, 'cast', o); m.quad(P(R-1.6, a, FIELD-1), P(BACK-1, a, FIELD+4), P(BACK-1, a, F1-.5), P(R-1.6, a, F1-.5), CONC, 'cast', o); i = (-o[0], -o[1], 0); m.quad(P(r0, e, FIELD-1), P(R-1.6, e, FIELD-1), P(R-1.6, e, DECK+.9), P(r0, e, 80.1), CONC, 'cast', i)
def beam(p, q, w, h, col, mat):
    """A square bar from p to q, h deep, w wide."""
    p, q = np.array(p, float), np.array(q, float); d = (q-p)/np.linalg.norm(q-p); s = np.cross(d, UP if abs(d[2]) < .9 else (np.cos(0), 0, 0)); s = s/np.linalg.norm(s); t = np.cross(s, d); c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; X = lambda o, i: tuple(o+s*c[i][0]*w/2+t*c[i][1]*h/2)
    for i, o in ((0, -t), (1, s), (2, t), (3, -s)): j = (i+1) % 4; m.quad(X(p, i), X(p, j), X(q, j), X(q, i), col, mat, tuple(o))
for a in sorted(ang)[::-1]:
    beam(P(FRONT+.3, a, F0-.65), P(R-.4, a, F1-.95), .35, .6, CONC, 'cast'); beam(P(R+.4, a, F1-.85), P(BACK-.6, a, F1-.85), .35, .6, CONC, 'cast'); t = np.array([-np.sin(a), np.cos(a), 0]); r = np.array([np.cos(a), np.sin(a), 0]); b, w = np.array(P(R, a, 0)), .32       # mast: a tall slab, narrower at the top
    q = lambda z, x, y: tuple(b+r*x+t*y+(0, 0, z))
    for z0, z1, h0, h1 in ((DECK-3, 96, .75, .7), (96, 107.4, .7, .4)):
        for A, B, o in (((-h0, -w), (-h0, w), -r), ((-h0, w), (h0, w), t), ((h0, w), (h0, -w), r), ((h0, -w), (-h0, -w), -t)): k = h1/h0; m.quad(q(z0, *A), q(z0, *B), q(z1, B[0]*k, B[1]), q(z1, A[0]*k, A[1]), CONC, 'cast', tuple(o))
    m.quad(q(107.4, -.4, -w), q(107.4, .4, -w), q(107.4, .4, w), q(107.4, -.4, w), CONC, 'cast', UP)
    for s_ in (-.16, .16): m.tube(q(106.9, -.3, s_), np.add(P(FRONT+2.2, a, F0-.25), t*s_), .06, .06, DARK, 'dark', 4); m.tube(q(106.9, .3, s_), np.add(P(BACK-1, a, F1), t*s_), .06, .06, DARK, 'dark', 4)
    m.quad(*[tuple(np.add(P(rr, a+x/R, F0-.5-(rr-FRONT)*.14), 0)) for rr, x in ((FRONT+3, 1.6), (FRONT+3, 2.8), (FRONT+3.4, 2.8), (FRONT+3.4, 1.6))], (255, 246, 226), 'lamp', (0, 0, -1))
# ---- the street side: concrete piers, blue doors and ticket windows between them
gb = [ground(*P(BACK+1, a, 0)[:2]) for a in T]; g = min(gb)-1
ring(BACK-1.0, g, BACK-1.0, F1-.5, CONC, 'cast', (1, 0, 0))
for i, (a, b) in enumerate(zip(T, T[1:])):
    c = (a+b)/2; z = ground(*P(BACK, c, 0)[:2]); w = .32*st
    if i % 3 != 2:
        for x0, x1 in ((c-w*.9, c), (c, c+w*.9)): m.quad(P(BACK-.94, x0, z-.1), P(BACK-.94, x1-.0006, z-.1), P(BACK-.94, x1-.0006, z+2.5), P(BACK-.94, x0, z+2.5), BLUE, 'seat', rad(c))
    else: m.quad(P(BACK-.94, c-w, z+1.0), P(BACK-.94, c+w, z+1.0), P(BACK-.94, c+w, z+2.6), P(BACK-.94, c-w, z+2.6), (72, 90, 96), 'glass', rad(c)); m.quad(P(BACK-.94, c-w, z+2.9), P(BACK-.94, c+w, z+2.9), P(BACK-.94, c+w, z+3.5), P(BACK-.94, c-w, z+3.5), YEL, 'yellow', rad(c))
    beam(P(BACK-.75, a, g), P(BACK-.75, a, F1-.5), .5, .5, CONC2, 'cast')
# ---- goal posts at both ends of the football field
A, B = np.array((482115.5, 5455698.)), np.array((482158., 5455845.)); d = (B-A)/np.hypot(*(B-A)); w = np.array([d[1], -d[0]])
for p, s in ((A, -1), (B, 1)):
    z = ground(*p); q = p+d*s*1.6; m.tube((*q, z), (*q, z+2.6), .09, .09, YEL, 'yellow', 8); m.tube((*q, z+2.6), (*p, z+3.05), .09, .09, YEL, 'yellow', 8); m.tube((*(p-w*2.8), z+3.05), (*(p+w*2.8), z+3.05), .07, .07, YEL, 'yellow', 8)
    for t in (-2.8, 2.8): m.tube((*(p+w*t), z+3.05), (*(p+w*t), z+12.2), .06, .05, YEL, 'yellow', 6)
c = P(R, float(ang.mean()), 0)[:2]; card('thunderbird-stadium', 'Thunderbird Stadium', *c, 180, mapped(c, P(R+8, float(ang.mean()), 0)[:2], P(R-9, float(ang.mean()), 0)[:2])); smooth(m); m.write('thunderbird-stadium', '482000_5455500')
