"""The English Bay inukshuk (Alvin Kanak): grey granite slabs, about 6 m, on the shore at the foot of Bidwell Street, arms along the shore, facing the bay.
usage: python landmarks/english-bay-inukshuk/build.py     (2022 scan: top 9.1 m on ground 3.2)"""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *

M = Mesh(('granite', .9, 0, None))
E, N = 489549.6, 5459070.8; g = ground(E, N)(E, N); TOP = 9.1; s = (TOP-g)/5.9; u, v = turn(135); rng = np.random.default_rng(7)
TONE = [(152, 150, 146), (138, 136, 134), (166, 162, 156), (124, 122, 122), (158, 150, 142)]
def stone(x, z0, z1, lx, ly, tone, tilt=0., y=0.):
    """A rough-hewn block: x along the arms, z above ground, tilt = rise of one end over the other."""
    def face(z, f):
        out = []
        for sx, sy in ((1, .55), (.6, 1), (-.62, 1), (-1, .5), (-1, -.6), (-.55, -1), (.6, -1), (1, -.5)):
            q = np.array([E, N, g+(z+tilt*sx/2)*s])+u*(x+sx*lx/2*f*rng.uniform(.88, 1.08))+v*(y+sy*ly/2*f*rng.uniform(.88, 1.08))
            out.append(q+(0, 0, rng.uniform(-.04, .04)))
        return out
    h = z1-z0
    loft(M, [face(z0, .86), face(z0+h*.18, 1), face(z1-h*.18, 1), face(z1, .84)], None, 0, True, True,
         cols=lambda k, i: tuple(int(c*rng.uniform(.92, 1.08)) for c in TONE[tone]))
for side in (1, -1):                                                                  # two legs
    stone(side*.62, -.25, .75, .80, .80, 1); stone(side*.60, .75, 1.6, .68, .7, 3); stone(side*.58, 1.6, 2.35, .72, .68, 0)
stone(0, 2.35, 2.85, 2.1, .9, 2)                                                      # hip slab
stone(-.1, 2.85, 3.35, 1.25, .8, 4); stone(.06, 3.35, 3.9, 1.5, .85, 1)                # chest
stone(0, 3.9, 4.45, 3.5, .75, 0, .07)                                                 # arms
stone(.02, 4.45, 4.95, 1.05, .7, 3)
stone(0, 4.95, 5.9, .95, .72, 2)                                                      # head
for i in range(9):                                                                    # bedding rocks
    q = np.array([E, N, g])+u*np.cos(i*.7)*1.5+v*np.sin(i*.7)*1.1
    ball(M, q, .45, .35, .26, TONE[i % 5], 0, i*40, 7, 3, .2, i)
save(M, 'english-bay-inukshuk', 'English Bay Inukshuk', E, N, 7)
