"""Lumberman's Arch: the great peeled log resting aslant on two pairs of leaning log legs, on the lawn east of the aquarium.
usage: python landmarks/lumbermans-arch/build.py
2022 scan: the log's top climbs from 7.7 m at 490499, 5461102 to 10.8 m at 490518, 5461096; lawn 4.5 m."""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('wood', .85, 0, None))
A0, A1 = np.array([490499.3, 5461102.2, 7.05]), np.array([490518.2, 5461096.1, 10.0]); g = ground(*A0[:2]); rng = np.random.default_rng(2)
WOOD = [(146, 108, 74), (132, 96, 66), (160, 122, 86)]; END = (188, 150, 108); HEART = (138, 98, 64)
def log(a, b, r0, r1, sides=14, parts=6):
    a, b = np.asarray(a, float), np.asarray(b, float); w = (b-a)/np.linalg.norm(b-a); x = np.cross(w, (0, 0, 1) if abs(w[2]) < .9 else (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(w, x)
    R = []
    for t in np.linspace(0, 1, parts+1):
        r = r0+(r1-r0)*t
        R.append([a+(b-a)*t+(x*np.cos(q)+y*np.sin(q))*r*(1+.04*np.sin(q*5+t*3)) for q in np.arange(sides)*2*np.pi/sides])
    tone = [int(rng.integers(3)) for _ in range(sides)]
    loft(M, R, None, 0, False, False, cols=lambda k, i: WOOD[tone[i]])
    for c, rr, out in ((a, R[0], -w), (b, R[-1], w)):
        for i in range(sides):
            p, q = rr[i], rr[(i+1) % sides]; mp, mq = c+(p-c)*.55, c+(q-c)*.55
            M.quad(mp, mq, q, p, END, 0, out); M.tri(c, mp, mq, HEART, 0, out)
log(A0, A1, .72, .56, 16, 10)
d = (A1-A0)/np.linalg.norm(A1-A0); side = np.cross(d, (0, 0, 1)); side /= np.linalg.norm(side)
for t, spread in ((.2, 2.0), (.8, 2.6)):
    top = A0+(A1-A0)*t
    for s in (1, -1):
        foot = top+side*s*spread; foot[2] = g(*foot[:2])-.3
        log(foot, top-side*s*.35+(0, 0, .15), .5, .38, 12, 3)
    cross = top-(0, 0, 1.5)
    log(cross-side*spread*.75, cross+side*spread*.75, .24, .24, 8, 1)
save(M, 'lumbermans-arch', "Lumberman's Arch", *((A0+A1)/2)[:2], 22)
