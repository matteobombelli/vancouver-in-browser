"""Capilano Suspension Bridge Park: the bridge over the canyon, the Cliffwalk on its steel stays, the treetop bridges between Douglas firs.
usage: python landmarks/capilano-suspension-bridge/build.py      (deck heights of bridge and Cliffwalk from the 2022 scan)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, bar, rail, footbridge, sag, card
m = Mesh(('wood', .85, 0, None), ('metal', .45, .4, None), ('cedar', .8, 0, None), ('glass', .08, .4, None), ('lamp', .5, 0, (1.0, .84, .56)), ('board', .9, 0, None), ('bark', .95, 0, None))
WOOD, WOOD2, STEEL, DARK, RED, ROOF, BARK = (136, 104, 72), (104, 78, 54), (152, 156, 158), (62, 64, 66), (142, 44, 36), (86, 80, 72), (98, 78, 62)
A, B = np.array((491584., 5465599.2)), np.array((491703., 5465561.2)); d = (B-A)/np.hypot(*(B-A)); n = np.array([d[1], -d[0]]); L = float(np.hypot(*(B-A)))
ZE = max(83.6, max(ground(*(B+d*u+n*v)) for u in (.5, 4, 8) for v in (-4, 0, 5))+.06)       # the east deck lies on the ground there
t = np.linspace(0, L, 61); z = np.interp(t, [0, 7, 12, 18, 30, 42, 54, 66, 72, 84, 96, 108, 116, L], [80.6, 79.2, 77.9, 76.8, 75.2, 74.2, 73.9, 73.9, 74.1, 74.8, 75.8, 78.2, 80.7, ZE]); z = np.convolve(np.r_[z[:1], z, z[-1:]], [.25, .5, .25], 'valid')
footbridge(m, [(*(A+d*a), h) for a, h in zip(t, z)], 1.5, 1.3, WOOD, STEEL, 1.6, cable=.06)
def deck(c, u0, u1, v0, v1, z, foot=None):
    """A timber platform on posts at a bridge end: planks, joists, rails on the free sides."""
    F = Frame(m, *c, np.degrees(np.arctan2(*d))); F.box(u0, u1, v0, v1, z-.3, z, WOOD, 'wood', bottom=True); [F.box(u, u+.03, v0, v1, z, z+.012, WOOD2, 'wood') for u in np.arange(u0+.4, u1, .6)]
    for u in np.arange(u0+.3, u1, 2.6):
        for v in (v0+.3, v1-.3): e, k = F.xy(u, v); g = ground(e, k); m.tube((e, k, min(g, z)-.6), (e, k, z-.2), .16, .16, WOOD2, 'wood', 6)
    return F
def portal(F, u, z, w=1.55, h=3.4):
    """Log gateway over the bridge head, the cables running over it to their anchor blocks."""
    for s in (-1, 1): m.tube(F.at(u, s*w, z-.4), F.at(u, s*w*.94, z+h), .24, .2, WOOD2, 'wood', 10); bar(m, F.at(u, s*w*.96, z+h-.9), F.at(u, s*w*.4, z+h-.05), .1, WOOD2, 'wood')
    m.tube(F.at(u, -w-.7, z+h), F.at(u, w+.7, z+h), .2, .2, WOOD2, 'wood', 10, True)
W = deck(A, -7, 0, -3.6, 3.6, 80.6); portal(W, -.6, 80.6); E = deck(B, 0, 8, -4.2, 5.4, ZE); portal(E, .6, ZE)
for F, u0, u1, v0, v1, h in ((W, -7, 0, -3.6, 3.6, 80.6), (E, 0, 8, -4.2, 5.4, ZE)):
    x = u1 if F is W else u0; rail(m, [F.at(x, v0, h), F.at(x, -1.7, h)], WOOD2, 'wood', 1.15, 1.2, 4, .05); rail(m, [F.at(x, 1.7, h), F.at(x, v1, h)], WOOD2, 'wood', 1.15, 1.2, 4, .05); [rail(m, [F.at(u0, v, h), F.at(u1, v, h)], WOOD2, 'wood', 1.15, 1.8, 4, .05) for v in (v0, v1)]
    s = -1 if F is W else 1
    for v in (-.87, .87): a = F.at(x-s*0+s*.6, v, h+1.35); b = F.at(x+s*6.4, v*1.4, h+.1); m.tube(a, b, .06, .06, STEEL, 'metal', 5); q = F.xy(x+s*6.6, v*1.4); Frame(m, *q, np.degrees(np.arctan2(*d))).box(-.7, .7, -.6, .6, h-.4, h+.55, (166, 162, 154), 'board')
# ticket hut style shelter at the east head: red posts, shingle roof
q = B+d*12+n*6.2; F = Frame(m, *q, np.degrees(np.arctan2(*d))); g = ground(*q); [m.tube(F.at(u, v, g-.5), F.at(u, v, g+2.8), .16, .16, RED, 'wood', 8) for u in (-2.6, 2.6) for v in (-2, 2)]
for s in (-1, 1): m.quad(F.at(-3.5, s*3, g+2.6), F.at(3.5, s*3, g+2.6), F.at(3.5, 0, g+4.4), F.at(-3.5, 0, g+4.4), ROOF, 'cedar', (*(F.v*s*.5), .8)); m.quad(F.at(-3.5, s*3, g+2.5), F.at(3.5, s*3, g+2.5), F.at(3.5, 0, g+4.3), F.at(-3.5, 0, g+4.3), WOOD, 'wood', (0, 0, -1))
for s in (-1, 1): m.tri(F.at(s*3.3, -2.8, g+2.6), F.at(s*3.3, 2.8, g+2.6), F.at(s*3.3, 0, g+4.3), WOOD, 'wood', (*(F.u*s), 0))
m.tube(F.at(0, 0, g+3.3), F.at(0, 0, g+3), .12, .2, (255, 232, 190), 'lamp', 8, True)
# plain poles by the entrance, in the size and rough place of the carved ones; no carving is copied
for i, (e, k, h) in enumerate(((491718, 5465556, 6.5), (491724, 5465549, 5.2), (491729, 5465567, 7.4), (491734, 5465553, 6.0), (491713, 5465549, 4.8))): g = ground(e, k); m.tube((e, k, g-.5), (e, k, g+h), .42, .34, (128, 92, 64), 'cedar', 10, True)
# ---- the Cliffwalk: down stairs from the cliff top, a half ring held by stays off one mast, then on along the rock
P = np.array([(491711.5, 5465616, 82.4), (491712.5, 5465621, 78.6), (491713.8, 5465626, 74.7)]); footbridge(m, P, .95, 1.2, STEEL, DARK, .8, 'metal', wires=4)
C = np.array((491728.5, 5465632.5)); r = 15.2; a = np.radians(np.linspace(247, 366, 22)); arc = np.c_[C[0]+r*np.sin(a), C[1]+r*np.cos(a)]; arc = np.c_[arc, np.full(len(arc), 74.6)]; rest = np.array([(491732.4, 5465647.6, 74.7), (491735.6, 5465651.4, 74.9), (491738, 5465656, 75.3), (491740, 5465660, 75.8)])
Q = footbridge(m, np.r_[[(491713.8, 5465626, 74.7)], arc, rest], .95, 1.25, (170, 168, 158), DARK, 1.25, 'metal', wires=4)
top_ = (491724.5, 5465630.5, 96.); g = max(ground(491724.5, 5465630.5), 79); m.tube((491724.5, 5465630.5, 70), top_, .28, .2, STEEL, 'metal', 10, True)
for i in range(0, len(arc), 2): p = arc[i]; w = np.array((*(p[:2]-C), 0)); w /= np.linalg.norm(w); bar(m, top_, p+w*.55+(0, 0, 1.3), .03, STEEL, 'metal'); bar(m, p+w*.5+(0, 0, -.15), np.array((*(C+(p[:2]-C)*.62), 66.)), .055, DARK, 'metal')
for s in (-1, 1): bar(m, top_, (491739, 5465634+s*9, ground(491739, 5465634+s*9)), .05, STEEL, 'metal')
# ---- treetop walk: platforms round the trunks, short bridges from one to the next
T = [(491531, 5465685), (491556, 5465664), (491567, 5465665), (491583, 5465678), (491596, 5465662), (491589, 5465642), (491546, 5465638), (491550, 5465625), (491538, 5465628), (491525, 5465635)]; top2 = [ground(*q)+h for q, h in zip(T, (3, 9.5, 13, 18, 20.5, 17, 7.5, 9.5, 9, 6))]
for (e, k), z in zip(T, top2):
    g = ground(e, k); m.tube((e, k, g-1), (e, k, g+36), .8, .34, BARK, 'bark', 12); m.tube((e, k, g+36), (e, k, g+44), .34, .05, BARK, 'bark', 8); c = [(e+2.3*np.cos(q), k+2.3*np.sin(q)) for q in np.arange(8)*np.pi/4+np.pi/8]; prism(m, c, z-.25, z, WOOD, 'wood'); m.cap(shapely.Polygon(c), z-.25, WOOD2, 'wood') if False else None
    [bar(m, (*q, z-.2), (e, k, z-3.4), .07, WOOD2, 'wood') for q in c]; [rail(m, [(*c[i], z), (*c[(i+1) % 8], z)], WOOD2, 'wood', 1.15, 3, 3, .035) for i in (0, 1, 2, 3, 4, 5, 6, 7) if i % 3]
for a, b, za, zb in zip(T, T[1:], top2, top2[1:]): a, b = np.array(a, float), np.array(b, float); u = (b-a)/np.hypot(*(b-a)); footbridge(m, sag((*(a+u*2.2), za), (*(b-u*2.2), zb), .6, 10), .8, 1.15, WOOD, STEEL, 2.4, wires=2)
card('capilano-suspension-bridge', 'Capilano Suspension Bridge', 491645, 5465600, 230); smooth(m); m.write('capilano-suspension-bridge', '491500_5465500')
