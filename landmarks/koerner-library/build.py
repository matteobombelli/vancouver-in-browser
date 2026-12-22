"""Walter C. Koerner Library, UBC (1997): blue-green glass hall on a granite base, a barrel-vaulted atrium that breaks through the roof and fans out over the front.
usage: python landmarks/koerner-library/build.py      (outline and roof heights from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, curtain, parapet, outlines, card
m = Mesh(('granite', .85, 0, None), ('glass', .08, .45, None), ('metal', .4, .5, None), ('membrane', .9, 0, None), ('grass', .95, 0, None), ('warm', .6, 0, (.9, .72, .45)), ('hall', .08, .45, (.34, .36, .27)))
C, HEAD = (481440.5, 5457129.6), 332; F = Frame(m, *C, HEAD)                       # u along the front (north-north-west), v out to the plaza
GLASS, TEAL, MULL, STONE, STONE2, STEEL, ROOF = (62, 128, 140), (96, 168, 164), (168, 200, 196), (142, 142, 140), (122, 123, 124), (112, 118, 122), (150, 150, 146)
G = lambda u, v: ground(*F.xy(u, v)); g = G(0, 13)
def edge(u0, v0, u1, v1):
    """An edge of this building as (start, unit, normal, length), the normal away from its middle."""
    a, b = np.array(F.xy(u0, v0)), np.array(F.xy(u1, v1)); d = b-a; L = np.linalg.norm(d); d /= L; n = np.array([d[1], -d[0]])
    return (a, d, n, L) if n@((a+b)/2-np.array(C)) > 0 else (b, -d, -n, L)
def glazed(u0, v0, u1, v1, z0, z1, bay, floors, fins=True):
    a, d, n, L = edge(u0, v0, u1, v1); k = max(1, round(L/bay)); curtain(m, a, d, n, 0, L, z0, z1, GLASS, MULL, bay/3, [z0+(z1-z0)*(i+q)/floors for i in range(floors) for q in (.0, .28)], wide=.06, deep=.07, mat='hall')
    for i in range(floors): block(m, a, d, n, 0, L, z0+(z1-z0)*i/floors-.22, z0+(z1-z0)*i/floors+.22, .12, (92, 130, 134), 'metal')
    if fins:
        for t in np.linspace(.2, L-.2, k+1):                                          # steel masts in front of the glass, a glass blade on each
            for o in (.35, .95): block(m, a, d, n, t-.07, t+.07, z0, z1+.2, o+.14, STEEL, 'metal', o)
            for z in np.linspace(z0+.6, z1-.3, 9): block(m, a, d, n, t-.03, t+.03, z, z+.06, .95, STEEL, 'metal', .4)
            A = lambda o, z: (*(a+d*t+n*o), z); m.quad(A(1.1, z0+.4), A(1.6, z0+.4), A(1.6, z1), A(1.1, z1), TEAL, 'glass', (*d, 0)); m.quad(A(1.1, z0+.4), A(1.6, z0+.4), A(1.6, z1), A(1.1, z1), TEAL, 'glass', (*-d, 0))
Z1, Z2, Z3, B0, B1, V0, V1 = 93.9, 106.5, 110.4, -33.0, 34.6, -9.4, 5.4
# granite base: courses with shadow joints, a ribbon of slit windows above, planting along the edge
base = [(-31.2, V1+.4), (31.6, V1+.4), (31.6, 9.6), (-31.2, 9.6)]; ring = [F.xy(*p) for p in base]
prism(m, ring, g-1, Z1, STONE, 'granite', topcol=(96, 108, 70), topmat='grass')
for (u0, v0, u1, v1) in ((-31.2, 9.6, -5.5, 9.6), (5.5, 9.6, 31.6, 9.6), (-31.2, V1, -31.2, 9.6), (31.6, 9.6, 31.6, V1)):
    a, d, n, L = edge(u0, v0, u1, v1)
    for i, z in enumerate(np.arange(g, 92.3, .62)): block(m, a, d, n, 0, L, z, z+.56, .1+.05*(i % 2), STONE if i % 2 else STONE2, 'granite')
    panel(m, a, d, n, 0, L, 92.45, 93.35, (40, 52, 58), 'glass', .06)
    for t in np.arange(.4, L, .55): block(m, a, d, n, t, t+.3, 92.4, 93.4, .2, STONE, 'granite')
    block(m, a, d, n, 0, L, 93.35, 94.0, .35, STONE2, 'granite'); block(m, a, d, n, 0, L, 93.95, 94.5, .3, (88, 104, 62), 'grass', -1.0)
# the two glass wings, their top floor set back under a thin floating roof
for s in (-1, 1):
    u0, u1 = (9.6, B1) if s > 0 else (B0, -9.0)
    F.box(u0, u1, V0, V1, G(u0, V0)-1, Z1, STONE2, 'granite', top=False)
    glazed(u1, V1, u0, V1, Z1, Z2, 4.9, 3); glazed(u0, V0, u1, V0, Z1-3.6, Z2, 4.9, 4)
    e = u1 if s > 0 else u0
    # the ends: ribbed grey metal with a rounded corner, a strip of glass in the middle
    for v0, v1, col in ((V0, -4.6, STEEL), (-4.6, .8, None), (.8, V1, STEEL)):
        a, d, n, L = edge(e, v0, e, v1)
        if col is None: curtain(m, a, d, n, 0, L, Z1-3, Z2, GLASS, MULL, 1.8, list(np.arange(Z1-1, Z2, 2.1)), mat='hall')
        else:
            panel(m, a, d, n, 0, L, Z1-4, Z2, col, 'metal')
            for t in np.arange(.2, L, .45): block(m, a, d, n, t, t+.16, Z1-4, Z2, .08, (136, 142, 146), 'metal')
    r = [F.xy(u, v) for u, v in ((u0, V0), (u1, V0), (u1, V1+.5), (u0, V1+.5))]; prism(m, r, Z2, Z2+.45, (150, 158, 160), 'metal', topcol=ROOF, topmat='membrane'); m.quad(*[(*q, Z2) for q in r], (130, 138, 140), 'metal', (0, 0, -1))
    t0, t1 = (8, 26.6) if s > 0 else (-25.4, -7); a, d, n, L = edge(t1, 3.2, t0, 3.2); curtain(m, a, d, n, 0, L, Z2, Z3-.5, GLASS, MULL, 1.6, [Z2+2.2], mat='hall'); a, d, n, L = edge(t0, V0+.6, t1, V0+.6); curtain(m, a, d, n, 0, L, Z2, Z3-.5, GLASS, MULL, 1.6, [Z2+2.2], mat='hall')
    e = t1 if s > 0 else t0; a, d, n, L = edge(e, 3.2, e, V0+.6); curtain(m, a, d, n, 0, L, Z2, Z3-.5, GLASS, MULL, 1.6, [Z2+2.2], mat='hall')
    r = [F.xy(u, v) for u, v in ((t0-(1.6 if s < 0 else 0), V0), (t1+(1.6 if s > 0 else 0), V0), (t1+(1.6 if s > 0 else 0), 5.3), (t0-(1.6 if s < 0 else 0), 5.3))]
    prism(m, r, Z3-.45, Z3, STEEL, 'metal', topcol=ROOF, topmat='membrane'); m.quad(*[(*q, Z3-.45) for q in r], (120, 126, 128), 'metal', (0, 0, -1))
    F.box(*sorted((s*9.0, s*6.6)), V0-2, V1+1.3, g-1, Z3+.3, (104, 108, 112), 'metal', topcol=ROOF)            # solid piers beside the atrium
    for v in np.arange(V0-1.6, V1+1.2, .8): F.box(*sorted((s*9.06, s*9.0)), v, v+.3, Z2, Z3, (126, 132, 134), 'metal', top=False)
    for u in np.arange(6.75, 9, .45): F.box(*sorted((s*u, s*(u+.2))), V1+1.3, V1+1.38, Z1, Z3+.3, (130, 136, 138), 'metal', top=False)
# atrium: glass wall between the piers, bowed a little, under a barrel vault that fans out over the front
RAD, ZC = 9.6, 104.6; ang = np.linspace(-np.arcsin(6.9/RAD), np.arcsin(6.9/RAD), 13); arc = [(RAD*np.sin(t), ZC+RAD*np.cos(t)) for t in ang]
for v, s in ((V1+.9, 1), (V0-2.6, -1)):
    for (u0, z0), (u1, z1) in zip(arc, arc[1:]):
        m.quad(F.at(u0, v, Z1-(0 if s > 0 else 4)), F.at(u1, v, Z1-(0 if s > 0 else 4)), F.at(u1, v, z1), F.at(u0, v, z0), (88, 150, 156), 'hall', (*(F.v*s), 0))
        F.box(u0-.05, u0+.05, *sorted((v, v+s*.18)), Z1-(0 if s > 0 else 4), z0, MULL, 'metal', top=False)
    for z in np.arange(Z1+1.5, ZC+7, 1.55):
        w = min(6.9, np.sqrt(max(0, RAD**2-(z-ZC)**2)) if z > ZC else 6.9)
        if w > .5: F.box(-w, w, *sorted((v, v+s*.16)), z-.05, z+.05, MULL, 'metal', bottom=True)
vs = np.array([V0-2.6, -8, -3, 2, V1+.9, V1+2.6]); wide = [1, 1, 1, 1, 1.06, 1.26]; lift = [0, 0, 0, 0, .3, 1.1]
P = lambda i, j: F.at(arc[j][0]*wide[i], vs[i], ZC+(arc[j][1]-ZC)+lift[i])
for i in range(len(vs)-1):
    for j in range(len(arc)-1):
        q = [P(i, j), P(i, j+1), P(i+1, j+1), P(i+1, j)]; m.quad(*q, TEAL, 'glass', UP)
        if i >= 4: m.quad(*q, TEAL, 'glass', (0, 0, -1))
for i in range(len(vs)):
    for j in range(len(arc)-1): m.tube(np.array(P(i, j))+(0, 0, .06), np.array(P(i, j+1))+(0, 0, .06), .09, .09, (214, 224, 222), 'metal')
for j in range(len(arc)):
    for i in range(len(vs)-1): m.tube(np.array(P(i, j))+(0, 0, .05), np.array(P(i+1, j))+(0, 0, .05), .07, .07, (214, 224, 222), 'metal')
F.box(-6.6, 6.6, V0-2.6, V1+.9, g-1, Z1, STONE2, 'granite', topcol=ROOF); F.box(-6.8, 6.8, V0-2.6, V1, Z2, Z2+.1, ROOF, 'membrane')
# way in: glass doors under a white canopy
F.box(-5.6, 5.6, V1+.4, 9.7, g-.5, Z1, STONE, 'granite'); a, d, n, L = edge(5.2, 9.75, -5.2, 9.75); curtain(m, a, d, n, 0, L, g+.05, g+3.0, (74, 96, 98), (206, 210, 208), 1.3, [g+2.25])
F.box(-6.4, 6.4, 9.4, 13.4, g+3.15, g+3.55, (226, 228, 226), 'metal', bottom=True)
for u in (-5.6, 5.6): F.tube((u, 12.9, g-.3), (u, 12.9, g+3.2), .12, (206, 210, 208), 'metal', 8)
for u in (-4, 0, 4): F.box(u-.5, u+.5, 10.4, 11.4, g+3.1, g+3.14, (255, 236, 200), 'warm', bottom=True)
card('koerner-library', 'Koerner Library', *C, 76, outlines('6fb41fab')); smooth(m); m.write('koerner-library', '481000_5457000')
