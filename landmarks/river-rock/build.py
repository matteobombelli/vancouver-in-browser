"""River Rock casino resort beside Bridgeport station: three hotel towers under steep roofs with cross gables, the casino hall between them, the parkade under the third tower.
Plans from the map, heights from the scan; colours and the window pattern are invented.  usage: .venv/bin/python landmarks/river-rock/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); from kit import *
WALL, STONE, TRIM, GLASS, GREEN, FLAT, DARK = (206, 192, 166), (150, 138, 120), (228, 222, 208), (66, 80, 86), (104, 132, 122), (170, 168, 160), (46, 47, 50)
m = Mesh(('glass', .12, .35, None), ('steel', .5, .35, None), ('cast', .9, 0, None), ('membrane', .9, 0, None), ('lamp', .5, 0, (1.4, 1.2, .9)), ('glass', .12, .35, (.34, .27, .17)), ('stucco', .9, 0, None), ('metal', .6, .1, None), ('stone', .9, 0, None), ('grass', 1, 0, None)); HALL = 5
rect = lambda A, t0, t1, v0, v1: shapely.Polygon([A(t0, v0), A(t1, v0), A(t1, v1), A(t0, v1)])
def gable(A, t0, t1, v0, v1, z0, z1, vr, over=.9, ends=True, hip=0.):
    """A pitched roof between v0 and v1 with its ridge at vr, eaves standing out."""
    s0, s1 = (z1-z0)/(vr-v0), (z1-z0)/(v1-vr); a0, a1, u0, u1, w0, w1 = t0-over, t1+over, v0-over, v1+over, z0-over*s0, z0-over*s1; r0, r1 = a0+hip, a1-hip
    for u, w in ((u0, w0), (u1, w1)):
        n = np.array(A(0, u))-np.array(A(0, vr)); m.quad(A(a0, u, w), A(a1, u, w), A(r1, vr, z1), A(r0, vr, z1), GREEN, 'metal', (0, 0, 1)); m.quad(A(a0, u, w-.35), A(a1, u, w-.35), A(a1, vr, w-.35), A(a0, vr, w-.35), TRIM, 'stucco', (0, 0, -1)); m.quad(A(a0, u, w-.35), A(a1, u, w-.35), A(a1, u, w), A(a0, u, w), TRIM, 'steel', (*n, 0))
    for t, r, s in ((a0, r0, -1), (a1, r1, 1)):
        o = (np.array(A(1, 0))-np.array(A(0, 0)))*s
        if hip: m.tri(A(t, u0, w0), A(t, u1, w1), A(r, vr, z1), GREEN, 'metal', (*o, 1))
        else: x = t-s*over; m.tri(A(x, u0, w0), A(x, u1, w1), A(x, vr, z1-.1), WALL, 'stucco', (*o, 0)); [m.quad(A(t, u, w-.35), A(t, vr, z1-.35), A(t, vr, z1), A(t, u, w), TRIM, 'steel', (*o, 0)) for u, w in ((u0, w0), (u1, w1))]
def tower(a, b, t0, t1, v0, v1, foot, eave, ridge, vr, wings=(), k=3):
    """Hotel rooms: floors of 3.05 m, a window and a balcony in each bay, cross gables on both long sides."""
    L, A = along(a, b); n = int((eave-foot)/3.05); fl = [(foot+3.05*i+.75, foot+3.05*i+2.6) for i in range(n)]; block(m, rect(A, t0, t1, v0, v1), foot, eave, fl, WALL, GLASS, 3.6, 1.5, 0, mat='stucco', deep=.1); gable(A, t0, t1, v0, v1, eave, ridge, vr, hip=4)
    for (x0, x1, y0, y1, z) in wings: block(m, rect(A, x0, x1, y0, y1), foot, z, [f for f in fl if f[1] < z-.6], STONE if z < eave-3 else WALL, GLASS, 3.2, 1.2, .5, FLAT, mat='stucco', deep=.1); (x1-x0) > 9 and gable(A, x0+1, x1-1, y0+2, y1-2, z-.5, z+1.6, (y0+y1)/2, .3, hip=2)
    W = (t1-t0)/k
    for i in range(k):
        c = t0+W*(i+.5); w = W*.27
        for v, s in ((v0, -1), (v1, 1)):                    # bays that stand out, each under a gable of its own
            y0, y1 = sorted((v, v+s*1.1)); block(m, rect(A, c-w, c+w, y0, y1), foot, eave+.6, [f for f in fl if f[1] < eave], TRIM, GLASS, 2.6, .7, 0, mat='stucco', deep=.08)
            hz = eave+.6+(ridge-eave)*.62; e = np.array(A(0, s))-np.array(A(0, 0)); ve = v+s*1.9; vi = vr+(v-vr)*.25
            for q in (-1, 1): m.quad(A(c+q*(w+.7), ve, eave+.35), A(c, ve, hz), A(c, vi, hz), A(c+q*(w+.7), vi, eave+.35), GREEN, 'metal', (0, 0, 1)); m.quad(A(c+q*(w+.7), ve, eave), A(c, ve, hz-.35), A(c, ve, hz), A(c+q*(w+.7), ve, eave+.35), TRIM, 'steel', (*e, 0))
            m.tri(A(c-w, v+s*1.1, eave+.55), A(c+w, v+s*1.1, eave+.55), A(c, v+s*1.1, hz-.2), TRIM, 'stucco', (*e, 0))
            for f in fl[1:]:                                # balconies between the bays
                for x in (c-W*.39, c+W*.39): p = rect(A, x-1.1, x+1.1, *sorted((v, v+s*1.0))); block(m, p, f[0]-.85, f[0]-.7, (), TRIM, para=0, roof=TRIM, rmat='cast'); m.quad(A(x-1.1, v+s, f[0]-.7), A(x+1.1, v+s, f[0]-.7), A(x+1.1, v+s, f[0]+.35), A(x-1.1, v+s, f[0]+.35), (120, 132, 134), 'steel', (*e, 0))
    return A
TW = [((490655, 5449257.5), (490697.5, 5449302.5), 8, 50, -13.2, 9.8, 15.6, 39.6, 44.6, -1.6, ((1, 8.5, -9, 7, 34.4), (50, 61.5, -10.5, 9.5, 42.2))), ((490712.5, 5449321.4), (490746.3, 5449366.4), 6, 46, -10.5, 10.5, 16.6, 34.6, 39.5, 0, ((-4, 6.5, 0, 7, 33.9), (45.5, 56, -7.5, 8, 33.4))), ((490762.5, 5449216), (490821, 5449277.5), 9, 74, -12.2, 11.2, 17., 39.6, 43.2, -.4, ((-.5, 9.5, -10, 9, 36.2), (73.5, 87, -9.5, 10.5, 37.6)))]
for t in TW: tower(*t, k=5 if t is TW[2] else 3)
MAP = outlines('978b76eb', '375babf0', 'b39c6b70', 'b3b94899', '9708428a', 'f0199185', '0a6eba33'); by = lambda k: next(v for i, v in MAP.items() if i.startswith(k)); g = 3.1
up = shapely.union_all([rect(along(t[0], t[1])[1], t[2], t[3], t[4], t[5]) for t in TW]).buffer(.3)
# the casino: flat pieces of its roof as the scan has them, glass at street level; the arched entrance hall across it
arch = shapely.Polygon([(490682, 5449316), (490698, 5449329), (490740, 5449292), (490727, 5449281)]); _, G = along((490622, 5449200), (490712, 5449290)); halls = [(-1, 43, 9.2, 13.4), (43, 73, 10.4, 17.)]; hall = shapely.union_all([rect(G, a, b, -13, 21) for a, b, *_ in halls])
for a, b, z0, z1 in halls:                                  # the gaming floor under two long pitched roofs, a glazed gallery along the street
    block(m, rect(G, a, b, -13, 21), g-.5, z0+.05, [(g+.5, g+4.4)], WALL, GLASS, 5, 1.2, 0, mat='stucco', gmat=HALL); gable(G, a, b, -13, 21, z0, z1, 0, .8)
base = by('978b76eb').difference(arch.buffer(.2)).difference(hall.buffer(.1)).buffer(-.1)
for p, z in terraces(base, 43.4, step=2.6, least=130):
    z = min(z, 17.5) if p.intersection(up).area > .3*p.area else min(z, 22); p = p.simplify(.9)
    if z > 5 and p.is_valid and p.area > 20: block(m, p, g-.5, z, [(g+.5, g+4.2)]+([(g+6.2, z-1.8)] if z > 12 else []), WALL if z > 9 else STONE, GLASS, 4.6, 1.6, .7, FLAT, mat='stucco', gmat=HALL)
L, A = along((490690, 5449322.5), (490733.5, 5449286.5)); W = 10.6; H = lambda v: 24.4-7.5*abs(v/W)**2.2
surf(m, lambda u, v: (*A(-1+(L+2)*u, (2*v-1)*W), H((2*v-1)*W)), 1, 14, .4, GREEN, (196, 160, 112), TRIM, ('metal', 'stucco', 'steel'))
for t, s in ((.8, -1), (L-.8, 1)):
    o = (np.array(A(1, 0))-np.array(A(0, 0)))*s; vs = np.linspace(-W+.6, W-.6, 13); [m.quad(A(t, a, g-.4), A(t, b, g-.4), A(t, b, H(b)-.4), A(t, a, H(a)-.4), GLASS, HALL, (*o, 0)) for a, b in zip(vs[:-1], vs[1:])]; [m.tube(A(t+s*.1, v, g-.4), A(t+s*.1, v, H(v)-.4), .1, .1, TRIM, 'steel', 4) for v in vs]; [m.tube(A(t+s*.1, -W, z), A(t+s*.1, W, z), .09, .09, TRIM, 'steel', 4) for z in (8, 12.5)]
block(m, by('f0199185').buffer(-.1), g-.5, 8.9, [(g+.6, 7.4)], WALL, GLASS, 3, .5, .6, FLAT, mat='stucco', gmat=HALL)
# the parkade: open floors behind parapets, a garden deck on top
deck = by('375babf0').buffer(-.1).simplify(.6); block(m, deck, 1.6, 17.8, [(3+3.05*i+1.2, 3+3.05*i+2.75) for i in range(5)], (190, 184, 170), DARK, 8.4, .6, .9, (160, 158, 150), gmat='cast', rmat='cast', deep=.5)
for p, q in (((490683, 5449151), (490698, 5449167)), ((490704, 5449173), (490722, 5449190)), ((490726, 5449195), (490744, 5449213))):   # planting on the garden deck
    l = shapely.LineString([p, q]); block(m, l.buffer(3, cap_style='flat'), 16.9, 17.6, (), TRIM, para=0, roof=(96, 112, 62), rmat='grass'); rng = np.random.default_rng(int(p[0])); [lathe(m, (c.x+rng.normal(0, 1), c.y+rng.normal(0, 1)), [(.9, 17.5), (1.3, 18.4), (.7, 19.4), (0, 19.7)], (74, 96, 48), 'grass', 7) for c in (l.interpolate(t) for t in np.arange(1.5, l.length, 2.6))]
LL, B = along((490762.5, 5449216), (490821, 5449277.5)); block(m, rect(B, -6, 90, -14.5, 14).intersection(deck), 16.5, 20.4, [(17.2, 19.6)], WALL, GLASS, 4.2, 1.4, .6, FLAT, mat='stucco', gmat=HALL)
p, q = (490733, 5449281, 6.5), (490758, 5449256, 6.5); gallery(m, [p, q], 4, 3.4, (206, 192, 166), GREEN, mat='steel', lmat='steel')
card('river-rock', 'River Rock Casino Resort', 490740, 5449265, 230, [i for i in MAP if not i.startswith('0a6eba33')]); m.write('river-rock', '489000_5448000')
