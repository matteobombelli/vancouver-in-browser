"""Museum of Anthropology (Arthur Erickson, 1976; Great Hall rebuilt 2024): six concrete frames with hollow beams, the tallest and narrowest in front, glass between them,
the low galleries behind, and outside the two Haida houses and the poles as plain shapes (the carvings are not copied).
usage: python landmarks/museum-of-anthropology/build.py
Roof heights, houses and poles from the 2022 scan; the scan was made while the Great Hall was down, so that part stands on the mapped outline, 15 m high as built."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *
from kit import smooth, ground, local, walls, curtain, rail, parapet, outlines, card
import geopandas as gpd
m = Mesh(('cast', .9, 0, None), ('glass', .08, .4, None), ('metal', .5, .35, None), ('board', .9, 0, None), ('gravel', .95, 0, None), ('warm', .6, 0, (.75, .5, .24)), ('hall', .08, .4, (.46, .33, .18)))
CONC, PALE, DARK, ROOF, GLASS, BRONZE = (178, 170, 154), (192, 184, 168), (120, 114, 104), (150, 146, 138), (70, 88, 92), (66, 60, 54)
O, HEAD = (481131.31, 5457446.65), 22.5; to, back = local(O, HEAD); F = Frame(m, *O, HEAD)      # u = along the frames (north-north-east), v = away from the sea
box = lambda v0, v1, u0, u1: shapely.Polygon(back([(v0, u0), (v1, u0), (v1, u1), (v0, u1)]))

# ---- the Great Hall: frames from front to back: v of the front plate, half length of the beam, centre u, top above the floor
FLOOR = 69.6; FR = [(-52.6, 9.6, -36.4, 15.0), (-49.4, 13.1, -36.2, 13.1), (-46.1, 16.7, -36.0, 11.4), (-42.7, 20.2, -35.9, 9.9), (-39.4, 23.4, -35.8, 8.6), (-36.0, 25.0, -35.6, 7.5)]
def beam(v, h, c, top):
    """A hollow beam, open below and at the ends, its lid sloping back from the front edge."""
    T = .32; sec = [(0, -2.35), (0, 0), (2.5, -1.15), (2.5, -2.75), (2.5-T, -2.75), (2.5-T, -1.15-T*.7), (T, -T*1.1), (T, -2.35)]
    q = [(v+a, FLOOR+top+z) for a, z in sec]
    for (a, za), (b, zb) in zip(q, q[1:]+q[:1]): m.quad(F.at(c-h, a, za), F.at(c+h, a, za), F.at(c+h, b, zb), F.at(c-h, b, zb), PALE, 'cast', (*(F.v*(za-zb)), b-a))
    for s in (-1, 1):                                                                         # the two ends: a U standing on its head
        P = [F.at(c+s*h, a, z) for a, z in q]
        for a, b, d, e in ((0, 1, 6, 7), (1, 2, 5, 6), (2, 3, 4, 5)): m.quad(P[a], P[b], P[d], P[e], CONC, 'cast', (*(F.u*s), 0))
for k, (v, h, c, top) in enumerate(FR):
    beam(v, h, c, top); w = h-2.1; soffit = FLOOR+top-2.3
    for s in (-1, 1): F.box(c+s*w-.5, c+s*w+.5, v+.25, v+2.1, FLOOR-2.6, soffit+.5, CONC, 'cast', top=False)
    rows = [FLOOR+z for z in (5.6, 8.2, 10.8) if z < top-3]                                     # glass in the plane of this frame, where it stands out beyond the one before
    for u0, u1 in [(c+w-.5, c-w+.5)] if not k else [(c+w-.5, FR[k-1][2]+FR[k-1][1]-2.1), (FR[k-1][2]-FR[k-1][1]+2.1, c-w+.5)]:
        curtain(m, np.array(F.xy(u0, v+1.0)), -F.u, -F.v, 0, u0-u1, FLOOR, soffit+.3, GLASS, BRONZE, 2.9 if not k else 1.7, rows, wide=.05, deep=.22, mat='hall')
    if not k: F.box(c-w+.5, c+w-.5, v+.55, v+1.0, FLOOR+2.75, FLOOR+3.3, PALE, 'cast', bottom=True)
    nxt = FR[k+1][0]+1.0 if k < 5 else v+4
    for s in (-1, 1):                                                                         # glass returning to the next frame
        a = np.array(F.xy(c+s*(w-.1), v+1.9 if s < 0 else nxt)); d = F.v*(1 if s < 0 else -1); curtain(m, a, d, F.u*s, 0, nxt-v-1.9, FLOOR, soffit-.2, GLASS, BRONZE, 1.4, [FLOOR+3, FLOOR+5.6, FLOOR+8.2], wide=.05, deep=.1, mat='hall')
    if k < 5:                                                                                 # skylight down to the next beam
        v2, top2, h2 = FR[k+1][0], FR[k+1][3], min(h, FR[k+1][1]); m.quad(F.at(c-h+.4, v+2.45, FLOOR+top-1.7), F.at(c+h-.4, v+2.45, FLOOR+top-1.7), F.at(c+h-.4, v2+.9, FLOOR+top2-.35), F.at(c-h+.4, v2+.9, FLOOR+top2-.35), GLASS, 'hall', UP)
# gravel shore round the hall, over the pit of the building works the scan shows
pond = gpd.read_parquet(ROOT/'data/work/vec/ubc_water.parquet'); pond = pond[pond.name == 'MOA Pond'].geometry.union_all()
shore = shapely.union_all([box(-57.5, -30, -58, -13), box(-50, -30, -66, -3), box(-60, -40, -50, -22)]).buffer(3).buffer(-3).difference(pond.buffer(.4)); shore = max(shapely.get_parts(shore), key=lambda g: g.area)
for p in [shapely.segmentize(shore.simplify(.4), 6)]:
    m.cap(p, FLOOR-.12, (150, 146, 136), 'gravel'); C = ccw(p)
    for a, b in zip(C, np.roll(C, -1, 0)): d = b-a; e = np.array([d[1], -d[0]])/np.linalg.norm(d); m.quad((*(a+e*2.2), FLOOR-2.6), (*(b+e*2.2), FLOOR-2.6), (*b, FLOOR-.12), (*a, FLOOR-.12), (138, 134, 124), 'gravel', (*e, 1))
m.cap(box(-51.5, -31, -50, -22), FLOOR, (150, 142, 130), 'cast')

# ---- the galleries behind, roof by roof (v0, v1, u0, u1, height)
R = [(4.5, 24.5, -28, 31, 78.1), (4.5, 12.6, -67, -28, 78.1), (12.6, 21.8, -40, -28, 77.2), (24.5, 45.4, 1.6, 74.9, 78.8), (4, 21, 31, 63.4, 74.6), (21, 24.5, 31, 63.4, 78.2), (-12.5, 4.5, -28, 46.4, 75.1), (-18, -12.5, 20, 46.4, 75.3),
     (-22, -12.5, -62, 20, 75.5), (-33.4, -18, 16, 38.5, 75.3), (-40.6, -33, 0, 22, 74.6), (-33, -22, 0, 4, 76.4), (-33, -22, 4, 16, 73.2), (-40.6, -22, -15, 0, 76.4), (-33.4, -22, -49, -15, 77.1), (-33.4, -22, -62, -49, 72.6), (-12.5, 4.5, -67, -28, 76.8), (22, 45.4, -13.8, 1.6, 74.6)]
roofs = [(box(*r[:4]), r[4]) for r in R]
for g, z in roofs: m.cap(g, z, ROOF, 'gravel')
for p, d, n, L, foot, top, ground_ in walls(roofs):
    a = p; fas = min(1.9, top-foot); sea = n@-F.v > .7 or n@F.u > .7
    block(m, a, d, n, 0, L, top-fas, top+.45, .45, PALE, 'cast', -.35)                          # the deep concrete edge beam
    if top-fas-foot < .6: continue
    z0 = foot; z1 = top-fas
    if ground_ and L > 4 and sea:                                                             # galleries: dark glass between piers
        panel(m, a, d, n, 0, L, z0, z0+1.6, CONC, 'cast'); g0 = z0+1.6; k = max(1, round(L/6.2)); curtain(m, a, d, n, 0, L, g0, z1, GLASS, BRONZE, 2.05, [g0+1.0], out=-.25)
        for t in np.linspace(.45, L-.45, k+1): block(m, a, d, n, t-.45, t+.45, z0, z1, .3, CONC, 'cast', -.3)
    else:
        panel(m, a, d, n, 0, L, z0, z1, CONC, 'cast')
        if ground_ and L > 5:
            for t in np.arange(3, L-1.5, 6.2): block(m, a, d, n, t-.35, t+.35, z0, z1, .22, PALE, 'cast')
# skylights over the big galleries, courtyard glass
for v in (29, 33.5, 38): F.box(12, 60, v, v+1.4, 78.8, 79.7, (170, 186, 188), 'glass')
for v in (7, 14): F.box(36, 58, v, v+2, 74.6, 75.9, PALE, 'cast'); F.box(36.2, 57.8, v+.2, v+1.8, 75.9, 76.0, GLASS, 'glass')
for i in range(3): F.box(-13+i*4.2, -11.6+i*4.2, -39, -23.5, 76.4, 77.3-.25*i, PALE, 'cast')     # the stepped roof beams next to the hall
F.box(19, 30, 23, 27, 78.1, 79.8, CONC, 'cast')
# entrance on the south-east: three nested frames down to the doors, facing the drive
D = np.array([481138, 5457407.]); dv, du = to(D); gz = ground(*F.xy(du, dv+6))
E = Frame(m, *F.xy(du, dv), HEAD+90)                                                          # u out of the building, v along the wall (south-south-west)
for i, (o, w, h) in enumerate([(6.5, 6.6, 4.9), (3.6, 5.4, 4.2), (1.0, 4.2, 3.5)]):
    E.box(o-1.5, o, -w, w, gz+h-1.7, gz+h, PALE, 'cast', bottom=True)
    for s in (-1, 1): E.box(o-1.2, o-.2, s*(w-1.2)-.45, s*(w-1.2)+.45, gz-.5, gz+h-1.6, CONC, 'cast', top=False)
    if i < 2: E.box(o-3.2, o-1.4, -w+1, w-1, gz+h-1.0, gz+h-.8, DARK, 'cast', bottom=True)
E.box(-4, .2, -4.6, 4.6, gz-.5, gz+3.6, CONC, 'cast'); a = np.array(E.xy(.24, 3)); curtain(m, a, -E.v, E.u, 0, 6, gz, gz+2.7, (92, 82, 66), BRONZE, 1.0, [gz+2.2])
E.box(-.2, 5, -2.6, 2.6, gz+2.62, gz+2.7, (255, 226, 176), 'warm', bottom=True)

# ---- outside: the Haida houses and poles, plain weathered timber in the places and sizes the scan gives
WOOD, OLD, BEAM = (128, 116, 100), (146, 136, 122), (108, 96, 82)
def house(e0, n0, e1, n1, eave, ridge):
    """A gabled plank house, gable to the north, round beams showing at the front."""
    g = min(ground(e0, n1), ground(e1, n0)); c = (e0+e1)/2; H = Frame(m, c, n1, 180); w = (e1-e0)/2; L = n1-n0
    prism(m, [(e0, n0), (e1, n0), (e1, n1), (e0, n1)], g-.4, eave, WOOD, 'board', top=False)
    for y, s in ((n1, 1), (n0, -1)): m.tri((e0, y, eave), (e1, y, eave), (c, y, ridge), WOOD, 'board', (0, s, 0))
    for s in (-1, 1):
        x = c+s*(w+.5); ze = eave-(ridge-eave)*.5/w; m.quad((c, n0-.4, ridge+.12), (c, n1+.8, ridge+.12), (x, n1+.8, ze+.12), (x, n0-.4, ze+.12), OLD, 'board', (0, 0, 1))
        m.quad((c, n1+.8, ridge+.12), (x, n1+.8, ze+.12), (x, n1+.8, ze-.1), (c, n1+.8, ridge-.1), BEAM, 'board', (0, 1, 0)); m.quad((x, n0-.4, ze-.1), (x, n1+.8, ze-.1), (x, n1+.8, ze+.12), (x, n0-.4, ze+.12), BEAM, 'board', (s, 0, 0)); m.quad((c, n0-.4, ridge-.1), (c, n1+.8, ridge-.1), (x, n1+.8, ze-.1), (x, n0-.4, ze-.1), BEAM, 'board', (0, 0, -1))
        for f in (.3, .72): x = c+s*w*f; z = ridge-(ridge-eave)*f-.35; m.tube((x, n0-.9, z), (x, n1+1.5, z), .26, .26, OLD, 'board', 8, True)
        m.tube((c+s*(w-.1), n1+.12, g-.3), (c+s*(w-.1), n1+.12, eave+.1), .24, .24, OLD, 'board', 6, True)
    for x in np.arange(e0+.55, e1, .62): m.quad((x, n1+.03, g), (x+.07, n1+.03, g), (x+.07, n1+.03, ridge-(ridge-eave)*abs(x-c)/w-.2), (x, n1+.03, ridge-(ridge-eave)*abs(x-c)/w-.2), (92, 82, 70), 'board', (0, 1, 0))
def pole(e, n, top, r0, r1, col=OLD):
    """A plain tapering pole: the size of the carved one, not its figures."""
    g = ground(e, n); m.tube((e, n, g-.5), (e, n, top), r0, r1, col, 'board', 10, True)

house(481028.7, 5457387.2, 481041.0, 5457398.9, 74.4, 76.2); house(481043.8, 5457392.3, 481050.6, 5457398.6, 72.6, 73.9)
pole(481034.7, 5457399.6, 85.8, .55, .4); pole(481050.7, 5457406.8, 85.4, .5, .38); pole(481050.5, 5457417.8, 76, .4, .3); pole(481047.2, 5457399.2, 76.6, .32, .25); pole(481029, 5457446.8, 76, .32, .26)
for x in (481041.0, 481043.3): pole(x, 5457408.2, 75.0, .42, .4)                                # the double mortuary post and its box
prism(m, [(481040.2, 5457407.6), (481044.1, 5457407.6), (481044.1, 5457408.9), (481040.2, 5457408.9)], 74.2, 76.0, OLD, 'board')
pole(481026.4, 5457415.7, 76.4, .5, .6); prism(m, [(481024.9, 5457415.2), (481027.9, 5457414.9), (481028.0, 5457416.2), (481025.0, 5457416.5)], 76.1, 77.7, OLD, 'board')
card('museum-of-anthropology', 'Museum of Anthropology', 481110, 5457440, 200, outlines('94049ffa', '7a43ad09', 'f6ff07cc')); smooth(m); m.write('museum-of-anthropology', '481000_5457000')
