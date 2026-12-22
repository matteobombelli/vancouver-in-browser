"""East Van Cross (Ken Lum's Monument for East Vancouver, 2010), Clark Drive at East 6th Avenue: EAST across and VAN down, sharing the A, lit white
on a tall pole. usage: python landmarks/east-van-cross/build.py
From the 2022 scan: ground 16.7 m, top 37.3 m, the cross arm along a bearing 15 degrees east of north (so it faces downtown). A stand-in: the letters
are plain block capitals, not the artwork's lettering."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'city-hall'))
from l6 import Build, Frame, FONT

FONT['V'] = [17, 17, 17, 10, 10, 4, 4]
M = Build(494354, 5456966, ('metal', .5, .4, None), ('letters', .5, 0, (1.5, 1.45, 1.3)), ('concrete', .9, 0, None))
f = Frame(494352.6, 5456966, -105)       # u runs to the right as seen from the west (downtown side), -v faces that viewer
g = M.gz(f(0, 0)); H, W = 2.3, 1.6; TOP = 37.3; GAP = .45; AZ = TOP-2*H-GAP     # foot of the shared A
def letter(ch, u, z):
    px, pz = W/5, H/7
    for row, bits in enumerate(FONT[ch]):
        c = 0
        while c < 5:
            if not bits >> (4-c) & 1: c += 1; continue
            e = c
            while e < 5 and bits >> (4-e) & 1: e += 1
            x0, x1, z0 = u-W/2+c*px, u-W/2+e*px, z+(6-row)*pz; c = e
            M.box(f, x0, x1, -.22, .22, z0, z0+pz, (246, 244, 236), 'letters')
            M.cap(__import__('shapely').Polygon(f.rect(x0, x1, -.22, .22)), z0, (200, 198, 190), 'metal')
letter('V', 0, AZ+H+GAP); letter('A', 0, AZ); letter('N', 0, AZ-H-GAP)
for k, ch in ((-1, 'E'), (1, 'S'), (2, 'T')): letter(ch, k*(W+GAP), AZ)
M.box(f, -W-GAP, 2*(W+GAP), -.08, .08, AZ+H/2-.1, AZ+H/2+.1, (110, 114, 118), 'metal')
M.box(f, -.1, .1, -.08, .08, AZ-H, TOP-.4, (110, 114, 118), 'metal')
M.revolve(f(0, 0)[:2], [(.42, g-.3), (.3, AZ-H-.25)], (188, 190, 192), 'metal', seg=10)
M.revolve(f(0, 0)[:2], [(1.1, g-.5), (1.1, g+.5), (.45, g+.7)], (150, 148, 140), 'concrete', seg=12)
M.save('east-van-cross', 'East Van Cross', 25, [])
