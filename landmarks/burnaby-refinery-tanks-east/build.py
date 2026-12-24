"""Tanks of the Burnaby refinery between its process units and Capitol Hill, and the six lying gas tanks beside the railway, from the 2022 scan.
usage: python landmarks/burnaby-refinery-tanks-east/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-mountain-terminal'))
from tanks import *
m = mesh(); A = site((500400, 5459850, 500850, 5460080)); long = lambda q: q.area < .4*np.pi*ring_of(q)[2]**2; T = resolve([t for t in A if not long(t[1])]); F = [f for _, _, f in T]; K = []
for i, q, f in T: draw(m, f, sides=36 if f['r'] > 12 else None, pipe=(i.encode()[0]*40) % 360 if f['r'] > 9 else None, small=f['r'] < 6); print(i[:8], {k: round(float(v), 1) for k, v in f.items()})
for i, q, _ in A:
    if long(q):
        a, b, r = lying(q); c = (a+b)/2; g = ground(*c); z = top(*c, 1.2, 80, 1) or g+4.5; bullet(m, a, b, r, z-r, legs=True); K.append(q.buffer(.6)); d = (b-a)/np.hypot(*(b-a)); v = np.array([d[1], -d[0]]); print('lying', np.round(c, 1), round(float(r), 1), 'top over ground', round(z-g, 1))
        for s in (-.18, .18): x = c+d*np.hypot(*(b-a))*s; m.tube((*x, z-.1), (*x, z+.9), .18, .18, STEEL, 'steel', 6); lathe(m, x+v*0, [(.8, z+.02), (.8, z+.1)], STEEL, 'steel', 6)
R = discs(F, 1.)+K; card('burnaby-refinery-tanks-east', 'Burnaby refinery, east tanks', 500620, 5459960, 460, outlines_in(*R), covers=rings(R)); smooth(m, mats=('paint', 'cast', 'pipe')); m.write('burnaby-refinery-tanks-east', leaf(500620, 5459960))
