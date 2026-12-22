"""Beaty Biodiversity Museum and the Aquatic Ecosystems labs: the long glass pavilion on Main Mall with the 26 m blue whale skeleton hanging in it.
usage: python landmarks/beaty-museum/build.py      (plan and heights from the 2022 scan; the panes in front of the whale are left out so that it can be seen)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, curtain, parapet, bar, mapped, card
m = Mesh(('cast', .9, 0, None), ('metal', .45, .4, None), ('glass', .08, .4, None), ('lamp', .5, 0, (1.0, .92, .78)), ('board', .9, 0, (.085, .07, .05)), ('bone', .7, 0, (.42, .36, .25)), ('water', .1, 0, None), ('membrane', .9, 0, None))
CONC, CONC2, WHITE, DARK, BONE, GLASS, ROOF, BAR = (182, 179, 170), (160, 157, 149), (226, 226, 221), (40, 42, 46), (222, 200, 158), (76, 96, 104), (196, 197, 193), (70, 74, 78)
C = (481786.46, 5456764.1); F = Frame(m, *C, 332); g = 93.75
# ---- the pavilion: concrete piers, clear bays, a thin white roof that reaches past them
U0, U1, V0, V1, Z = -22., 34., -52., -38.5, 99.0
F.box(U0, U1, V0, V1, 91.5, g, CONC, 'cast', topcol=(150, 147, 140)); F.box(U0-1.2, U1+2.6, V0-1.7, V1+.4, Z, Z+.55, WHITE, 'membrane', bottom=True, topcol=ROOF); F.box(U0, 27, V1-.3, V1, g, Z, (34, 34, 36), 'board'); F.box(U0, U0+.3, V0, V1, g, Z, CONC, 'cast'); F.box(26.7, 27, V0+4, V1, g, Z, CONC, 'cast')
PU = np.linspace(U0+.3, U1-.3, 11)
for u in PU: F.box(u-.3, u+.3, V0-.1, V0+.75, 92, Z, CONC, 'cast')
for a, b in zip(PU, PU[1:]):
    if b > 28: continue
    a, b = a+.3, b-.3; k = np.linspace(a, b, 4)
    for x in k[1:-1]: F.box(x-.035, x+.035, V0+.25, V0+.4, g, Z, BAR, 'metal')
    for h in (g+.05, g+2.6, Z-.1): F.box(a, b, V0+.25, V0+.4, h-.05, h+.05, BAR, 'metal', bottom=True)
for h in (g+2.6, Z-.1): F.box(26.8, 27, V0+.4, V0+4, h-.05, h+.05, BAR, 'metal', bottom=True)
for u in np.arange(U0+3, 27, 3.): F.box(u-.12, u+.12, -51.4, -39, Z-.5, Z, (206, 206, 202), 'cast', bottom=True); [F.box(u+1.3, u+1.6, v-.15, v+.15, Z-.12, Z-.02, (255, 238, 206), 'lamp', bottom=True) for v in (-49, -45, -41)]
for v in (-46, -40.6): F.box(U1-.9, U1-.3, v-.3, v+.3, 92, Z, CONC, 'cast')                 # the open porch at the north end
F.box(27, 27.1, -47.4, -44.6, g, g+2.5, DARK, 'metal'); F.box(27.1, 27.14, -47.2, -46.05, g+.1, g+2.4, GLASS, 'glass'); F.box(27.1, 27.14, -45.95, -44.8, g+.1, g+2.4, GLASS, 'glass'); gs = ground(*F.xy(38, -53)); F.box(31, 41, -54.6, -54.2, gs-.5, gs+1.0, CONC, 'cast'); F.box(24, 33.5, -38.3, -35, gs-.8, gs+.05, CONC2, 'cast', topcol=(40, 48, 46))
# ---- the whale: skull with its long upper jaw, two bowed lower jaws, spine, ribs, flippers, tail
S = lambda t: (14.5-26*t, -45.2+.5*np.sin(t*5), 97.4+.35*np.sin(np.pi*t*1.1)-(.9*max(0, t-.75)/.25)); K = lambda t, dv=0., dz=0.: (lambda s: F.at(s[0], s[1]+dv, s[2]+dz))(S(t))
for i in range(52):
    t = .24+.76*i/52; r = .21*(1-.72*((t-.24)/.76)**1.5); m.tube(K(t), K(t+.0105), r, r, BONE, 'bone', 7, True)
    if t < .86: m.tube(K(t), K(t+.012, 0, .55*(1-t)+.16), .07, .04, BONE, 'bone', 4); [m.tube(K(t), K(t, s*(.75*(1-t)+.08)), .06, .035, BONE, 'bone', 4) for s in (-1, 1)]
for i in range(15):
    t = .27+.021*i; w = 1.25*np.sin(np.pi*min(1, (i+2.5)/10))*(1 if i < 8 else 1-.06*(i-8)); L = 2.5*(1-.045*i)*(.7 if i == 0 else 1)
    for s in (-1, 1):
        q = [K(t+.012*x, s*w*np.sin(np.pi*x*.72), -L*x) for x in np.linspace(0, 1, 7)]; [m.tube(a, b, .06, .06, BONE, 'bone', 4) for a, b in zip(q, q[1:])]
def slab(pts, col=BONE):                                                                       # a flat bone: outline once from above, once from below
    p = np.array(pts); n = np.cross(p[1]-p[0], p[2]-p[0]); n = n/np.linalg.norm(n); [m.tri(p[0]+n*.06*s, p[i]+n*.06*s, p[i+1]+n*.06*s, col, 'bone', n*s) for i in range(1, len(p)-1) for s in (-1, 1)]
slab([K(.235, 0, .3), K(.21, 1.35, -.1), K(.15, .95, -.1), K(0, .06, -.75), K(0, -.06, -.75), K(.15, -.95, -.1), K(.21, -1.35, -.1)]); m.tube(K(.22), K(.15, 0, .05), .75, .3, BONE, 'bone', 8, True)
for s in (-1, 1):
    q = [K(.22-.225*x, s*(1.3*np.sin(np.pi*(.28+.72*x))+.15), -.9-.55*np.sin(np.pi*x*.8)) for x in np.linspace(0, 1, 11)]; [m.tube(a, b, .15, .15, BONE, 'bone', 6) for a, b in zip(q, q[1:])]
    slab([K(.27, s*1.1, -.5), K(.31, s*1.5, -.4), K(.335, s*1.55, -1.15), K(.30, s*1.45, -1.25)]); q = [K(.30, s*1.5, -1.2), K(.325, s*1.8, -1.9), K(.36, s*2.0, -2.5), K(.40, s*2.1, -2.8)]; [m.tube(a, b, r, r*.7, BONE, 'bone', 5) for a, b, r in zip(q, q[1:], (.13, .1, .07))]
for t in (.12, .3, .5, .7, .9): m.tube(K(t), (*K(t)[:2], Z), .012, .012, (90, 92, 94), 'metal', 3)
# ---- the labs: white bands and ribbon windows
def labs(u0, u1, v0, v1, z, floors, ground_):
    F.box(u0, u1, v0, v1, ground_-1.5, z, WHITE, 'cast', topcol=ROOF); parapet(m, shapely.Polygon([F.xy(*q) for q in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]), z, .6, .3, WHITE, 'cast'); q = [np.array(F.xy(*x)) for x in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]; q = q if shapely.LinearRing(q).is_ccw else q[::-1]
    for a, b in zip(q, q[1:]+q[:1]):
        L = np.hypot(*(b-a)); d = (b-a)/L; n = np.array([d[1], -d[0]]); H = (z-.4-ground_)/floors
        for f in range(floors): zf = ground_+f*H; curtain(m, a, d, n, 1.0, L-1.0, zf+(1.15 if f else .3), zf+H-.75, GLASS, (150, 154, 156), 1.7, (zf+H-1.5,), .06, .1, bmat='metal'); block(m, a, d, n, .8, L-.8, zf+H-.75, zf+H-.6, .55, WHITE, 'cast')
labs(-13, 3, -33, 22, 104.4, 3, 92.2); labs(-30, 55, 21, 43, 104.5, 4, 90.4); F.box(-9, 0, -26, 12, 104.4, 106, CONC2, 'metal', topcol=ROOF); F.box(-20, 44, 27, 37, 104.5, 108.2, CONC2, 'metal', topcol=ROOF); [F.box(u, u+.12, 26.95, 37.05, 104.6, 108.1, (140, 144, 146), 'metal', top=False) for u in np.arange(-18, 44, 2.5)]
F.box(3, 27, -38.4, -34, 92, 96.6, CONC, 'cast', topcol=ROOF); F.box(-4, 0, -38.5, -33, 92, 97.4, WHITE, 'cast', topcol=ROOF)      # links between pavilion and labs
rep = mapped((481741, 5456760), (481773, 5456758), (481810, 5456790), inside=shapely.Polygon([F.xy(*x) for x in ((-32, -56), (57, -56), (57, 46), (-32, 46))])); card('beaty-museum', 'Beaty Biodiversity Museum', *C, 110, rep); smooth(m); m.write('beaty-museum', '481500_5456500')
