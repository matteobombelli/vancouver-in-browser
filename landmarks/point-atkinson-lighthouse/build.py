"""Point Atkinson Lighthouse (1912): the white six-sided concrete tower with a buttress at every corner, its galleries and red lantern, the fog-signal building on the rocks below and the keepers' two houses, white with red roofs.
Places, sizes and roof heights are from the 2022 scan and OpenStreetMap; windows, doors and horns are drawn from knowledge.  usage: python landmarks/point-atkinson-lighthouse/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions')); from shapes import *; import kit
WHITE, RED, DARK, GLASS, GREY, SILL = (238, 236, 230), (158, 36, 30), (60, 62, 64), (58, 70, 78), (170, 167, 158), (206, 203, 196)
M = Mesh(('painted', .7, 0, None), ('siding', .8, 0, None), ('glass', .1, .4, None), ('shingle', .9, 0, None), ('lamp', .4, 0, (3., 2.7, 1.8)), ('steel', .5, .3, None), ('cast', .9, 0, None))
E, N, G = 480777.8, 5464216.5, 18.6; hexa = lambda r, z, a=0.: ring((E, N, z), r, r, a, 6)
# ---- tower: shaft, six buttresses that spread at the foot and carry the gallery
loft(M, [hexa(3.0, G-1.5), hexa(2.75, 20.), hexa(2.2, 25), hexa(1.95, 31.2)], WHITE, 'painted')
OUT = [(G-1.5, 4.7), (20., 4.15), (21.5, 3.6), (23.5, 3.15), (26, 2.8), (29, 2.6), (30.4, 2.65), (31.3, 2.9), (31.9, 3.15)]
for i in range(6):
    d, s = turn(60*(i+.5)); q = lambda r, y, z: np.array([E, N, z])+d*r+s*y
    for (z0, r0), (z1, r1) in zip(OUT[:-1], OUT[1:]):
        M.quad(q(r0, -.3, z0), q(r0, .3, z0), q(r1, .3, z1), q(r1, -.3, z1), WHITE, 'painted', d)
        for y in (-.3, .3): M.quad(q(1.2, y, z0), q(r0, y, z0), q(r1, y, z1), q(1.2, y, z1), WHITE, 'painted', s*np.sign(y))
    e, t = turn(60*(i+1)); w = lambda y, z, r: np.array([E, N, z])+e*r+t*y                                   # the flat side between two buttresses
    if i % 2 == 0:
        for z in (23.4, 27.9): r = float(np.interp(z, (20, 25, 31.2), (2.75, 2.2, 1.95)))*.866; k = [w(y, z+h, r+.06-(h*.02)) for y, h in ((-.36, 0), (.36, 0), (.36, 1.25), (-.36, 1.25))]; M.quad(*k, GLASS, 'glass', e); M.tube(w(-.5, z-.06, r+.08), w(.5, z-.06, r+.08), .08, .08, SILL, 'painted', 4)
    if i == 1: k = [w(y, z, r) for y, z, r in ((-.55, 19.0, 2.52), (.55, 19., 2.52), (.55, 21.2, 2.3), (-.55, 21.2, 2.3))]; M.quad(*k, RED, 'painted', e)
def slab(r, z0, z1, col): loft(M, [hexa(r-.15, z0), hexa(r, z0+.12), hexa(r, z1)], col, 'painted', bottom=True)
def rail(r, z, h, n=1):
    R = hexa(r, z)
    for a, b in zip(R, R[1:]+R[:1]):
        for k in (1., .55): M.tube(a+(0, 0, h*k), b+(0, 0, h*k), .035, .035, RED, 'steel', 4)
        for t in np.arange(0, 1, 1/(n+1)): p = a+(b-a)*t; M.tube(p, p+(0, 0, h), .03, .03, RED, 'steel', 4)
slab(3.25, 31.85, 32.2, WHITE); rail(3.1, 32.2, 1.1, 3)
cyl = lambda r, z: ring((E, N, z), r, r, 0, 12)
loft(M, [cyl(1.55, 32.2), cyl(1.5, 34.1)], RED, 'painted'); loft(M, [cyl(1.9, 34.1), cyl(1.95, 34.3)], RED, 'painted', bottom=True); rail(1.8, 34.3, .85, 1)
loft(M, [cyl(1.3, 34.3), cyl(1.3, 34.8)], RED, 'painted'); loft(M, [cyl(1.24, 34.8), cyl(1.24, 36.4)], (176, 196, 198), 'lamp', top=False)
for p in cyl(1.28, 34.8): M.tube(p, p+(0, 0, 1.6), .035, .035, RED, 'steel', 4)
loft(M, [cyl(1.55, 36.35), cyl(1.52, 36.55), cyl(1.15, 37.05), cyl(.5, 37.5), cyl(.22, 37.6)], RED, 'painted', bottom=True); ball(M, (E, N, 37.85), .3, .3, .32, RED, 'painted', n=8, k=4)
# ---- houses: white walls, red roof, windows. c, direction along the ridge, its length, the width across, floor, eaves, ridge
def house(c, d, L, W, z0, eave, ridge, rows, over=.45, shift=0., chimney=None, door=None):
    d = np.array([*d, 0.]); s = np.array([-d[1], d[0], 0.]); q = lambda x, y, z: np.array([*c, 0.])+d*x+s*y+(0, 0, z); hx, hy = L/2, W/2; top = lambda y: ridge-(ridge-eave)*abs(y-shift)/(hy+over+(abs(shift) if (y < shift) == (shift > 0) else -abs(shift)))-.12
    for t in (-1, 1):
        M.quad(q(-hx, t*hy, z0-1), q(hx, t*hy, z0-1), q(hx, t*hy, top(t*hy)), q(-hx, t*hy, top(t*hy)), WHITE, 'siding', s*t)
        P = [q(t*hx, -hy, z0-1), q(t*hx, hy, z0-1), q(t*hx, hy, top(hy)), q(t*hx, shift, ridge-.12), q(t*hx, -hy, top(-hy))]; [M.tri(P[0], P[i], P[i+1], WHITE, 'siding', d*t) for i in (1, 2, 3)]
        a, b, e, f = q(-hx-over, shift, ridge), q(hx+over, shift, ridge), q(hx+over, t*(hy+over), eave), q(-hx-over, t*(hy+over), eave); M.quad(a, b, e, f, RED, 'shingle', s*t*.4+(0, 0, 1)); u = (0, 0, -.14); M.quad(a+u, b+u, e+u, f+u, SILL, 'painted', (0, 0, -1)); M.quad(e, f, f+u, e+u, SILL, 'painted', s*t)
        for x in (-hx-over, hx+over): M.quad(q(x, shift, ridge), q(x, t*(hy+over), eave), q(x, t*(hy+over), eave-.14), q(x, shift, ridge-.14), SILL, 'painted', d*np.sign(x))
        for z in rows:
            for x in np.linspace(-hx+1.6, hx-1.6, max(2, round(L/3.4))): k = lambda e, g=0: [q(x+a*(.55+e), t*(hy+.03+g), z+b) for a, b in ((-1, -e), (1, -e), (1, 1.25+e), (-1, 1.25+e))]; M.quad(*k(.1), SILL, 'painted', s*t); M.quad(*k(0, .02), GLASS, 'glass', s*t)
            for y in (-hy*.45, hy*.45): k = lambda e, g=0: [q(t*(hx+.03+g), y+a*(.5+e), z+b) for a, b in ((-1, -e), (1, -e), (1, 1.25+e), (-1, 1.25+e))]; M.quad(*k(.1), SILL, 'painted', d*t); M.quad(*k(0, .02), GLASS, 'glass', d*t)
    if door: x, t = door; M.quad(*[q(x+a, t*(hy+.05), z0+b) for a, b in ((-.5, 0), (.5, 0), (.5, 2.1), (-.5, 2.1))], RED, 'painted', s*t)
    if chimney is not None: box(M, q(chimney, shift+.6, 0), .7, .7, ridge-.8, ridge+.9, np.degrees(np.arctan2(d[1], d[0])), (150, 84, 66), 'cast')
    return q
q = house((480770.18, 5464192.57), (.5451, .8384), 8.2, 11.6, 12.1, 14.55, 17.35, (12.9,), over=.45, door=(1.6, 1))                                                          # the fog-signal building: its ridge runs across the longer side
F = [q(x, y, z) for z in (10.2, 12.1) for x, y in ((-5.2, -7.), (5.2, -7.), (5.2, 7.), (-5.2, 7.))]; c = np.mean(F, 0)
for i in range(4): j = (i+1) % 4; lo = [np.array([*F[k][:2], 7.]) for k in (i, j)]; M.quad(lo[0], lo[1], F[j+4], F[i+4], WHITE, 'cast', (F[i]+F[j])/2-c); [M.tube(F[i+4]+(0, 0, h), F[j+4]+(0, 0, h), .03, .03, WHITE, 'steel', 4) for h in (.55, 1.05)]; [M.tube(p, p+(0, 0, 1.05), .035, .035, WHITE, 'steel', 4) for p in (F[i+4]+(F[j+4]-F[i+4])*t for t in np.linspace(0, .8, 5))]
M.quad(*F[4:], GREY, 'cast', (0, 0, 1))
for y in (-1.1, 0, 1.1): a = q(-4.1, y-2, 14.2); o = q(-5.5, y-2, 14.3)-a; M.tube(a, a+o*.45, .12, .16, RED, 'painted', 8); M.tube(a+o*.45, a+o, .16, .42, RED, "painted", 10); M.tube(a+o*.9, a+o*.92, .38, .38, DARK, "painted", 10, True)                         # three horns towards the sea
house((480811.86, 5464262.65), (-.4001, .9165), 13.0, 8.9, 10.6, 15.5, 17.35, (11.2, 13.7), chimney=2., door=(-1., -1)); house((480826.15, 5464295.41), (-.3938, .9192), 12.3, 8.1, 19.9, 25.0, 26.9, (20.6, 23.2), chimney=-2.5, door=(1., -1))
box(M, (480766.82, 5464242.63), 8.8, 7.2, 5.6, 10.85, 14.25, WHITE, 'cast'); box(M, (480766.82, 5464242.63), 9.1, 7.5, 10.85, 11.0, 14.25, GREY, 'cast')
ids = kit.mapped((480778, 5464217.1), (480770.2, 5464192.6), (480766.8, 5464242.6), (480811.9, 5464262.7), (480826, 5464295.5)); print(list(ids), {x[0]: len(t) for x, t in zip(M.mat, M.T)})
kit.card('point-atkinson-lighthouse', 'Point Atkinson Lighthouse', E, N, 130, list(ids), lights=[[E, N, 35.6]]); M.write('point-atkinson-lighthouse', '480500_5464000')
