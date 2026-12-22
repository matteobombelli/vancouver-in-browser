"""Waterfront Station (601 West Cordova), the 1914 Canadian Pacific station: red brick, a row of white Ionic columns, three big arches.
usage: python landmarks/waterfront-station/build.py
Local frame: u north-east (away from Cordova Street), v north-west along the front. Plan, roofs and levels measured from the 2022 LiDAR."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'marine-building'))
from kit import Model, rect, inset, WALL, GLASS, METAL, LIT, GLASSC

m = Model('waterfront-station', 491871.33, 5459224.07, 45.5)
BRICK, WHITE, TRIM, STONE, SLATE, ROOF = (158, 74, 54), (232, 226, 210), (214, 204, 182), (168, 158, 140), (98, 94, 92), (130, 124, 118)

def top_mouldings(s, t0=None, t1=None):
    """Entablature at the column tops, the attic cornice and the parapet: the same right along the front."""
    a, b = (-.02 if t0 is None else t0), (s.L+.02 if t1 is None else t1)
    s.block(a, b, 24.2, 25.1, .12, WHITE, o0=-.3); s.block(a, b, 25.1, 25.8, .04, TRIM, o0=-.3, faces='flr'); s.block(a-.1, b+.1, 25.8, 26.5, .75, WHITE, o0=-.3)
    s.block(a-.1, b+.1, 29.9, 30.5, .6, WHITE, o0=-.3); s.block(a, b, 30.5, 31.2, .08, BRICK, o0=-.4); s.block(a, b, 31.2, 31.45, .14, TRIM, o0=-.45)
    for t in np.arange(a+.4, b-.3, 1.1): s.block(t, t+.35, 25.4, 25.8, .55, WHITE, faces='flrb')
def attic(s, n, t0=0, t1=None):
    s.windows([(27.0, 29.2)], n, BRICK, t0, t1, z0=26.3, z1=30.0, pier=1.7, depth=.35, mullion=WHITE, sill=WHITE, lit=.3)
def quoins(s, ts):
    for t in ts:
        for z in np.arange(s.ground(t)+1.2, 23.6, 1.15): s.block(t, t+.7, z, z+.6, .1, WHITE, faces='flrtb')
def plinth(s, t0=0, t1=None):
    t1 = s.L if t1 is None else t1; g = [s.ground(t) for t in np.linspace(t0+.2, t1-.2, 5)]
    s.block(t0, t1, min(g)-.6, min(g)+.75, .14, STONE, o0=-.05, faces='flrt')
def column(s, t, o=1.25):
    g = s.ground(t, o); p = s.at(t, o, 0)[:2]
    s.block(t-.85, t+.85, g-.4, g+1.0, o+.8, STONE, o0=-.05, faces='flrt')
    m.revolve(p, [(.72, g+1.0), (.72, g+1.3), (.56, g+1.45), (.5, 16.5), (.45, 23.3), (.52, 23.45)], WHITE, seg=12)
    s.block(t-.62, t+.62, 23.45, 23.8, o+.6, WHITE, o0=o-.55, faces='flrtb')
    for d in (-.55, .55):   # the Ionic scrolls
        s.block(t+d-.24, t+d+.24, 23.15, 23.65, o+.68, WHITE, o0=o-.6, faces='flrb'); s.block(t+d-.09, t+d+.09, 23.31, 23.49, o+.74, TRIM, o0=o+.68, faces='flrtb')
    s.block(t-.8, t+.8, 23.8, 24.2, o+.75, WHITE, o0=-.3)

# ---- the Cordova Street front, north (high v) to south
def front(u, v0, v1): return m.side((u, v0), (u, v1))
# centre: 43.5 m; three arched doorways in the middle, two storeys of windows either side, ten columns
s = front(-16.1, 21.2, -22.6); L = s.L; mid = L/2
cols = [mid+d for d in (-20.4, -15.2, -9.9, -3.3, 3.3, 9.9, 15.2, 20.4)]
for tc in (mid-6.6, mid, mid+6.6):
    g = s.ground(tc); a, b = tc-3.3, tc+3.3; r = 2.55; zs = g+6.2
    for x, y in ((a, tc-r), (tc+r, b)): s.panel(x, y, g-.6, 24.3, BRICK)
    s.arch_fill(tc, r, zs, 24.3, BRICK, n=14); s.reveal(tc, r, g, zs, 0, -.8, WHITE, n=14); s.ring(tc, r, zs, .5, .16, WHITE, n=14)
    s.arched_glass(tc, r, g, zs, -.8, .7, n=14)
    for x in (-r*.45, 0, r*.45): s.block(tc+x-.06, tc+x+.06, g+3.6, zs+np.sqrt(r*r-x*x)-.05, -.72, WHITE, o0=-.8, faces='flr')
    s.block(tc-r, tc+r, g+3.35, g+3.75, -.55, WHITE, o0=-.8, faces='ftb'); s.block(tc-r, tc+r, zs-.1, zs+.1, -.7, WHITE, o0=-.8, faces='ftb')
    for x in (-1.25, 1.25): s.door(tc+x, 2.1, g, 3.1, -.8, frame=WHITE, leaf=(92, 58, 38))
    s.block(tc-.3, tc+.3, zs+r-.15, zs+r+.75, .3, WHITE, faces='flrtb')   # keystone
for a, b in ((0, mid-9.9), (mid+9.9, L)):
    g = s.ground((a+b)/2)
    s.windows([(g+1.2, g+4.9), (g+6.4, g+9.4)], 2, BRICK, a, b, z0=g-.6, z1=24.3, pier=2.0, end=1.5, mullion=WHITE, sill=WHITE, lit=.35)
for t in cols: column(s, t)
attic(s, 10); top_mouldings(s)
# pavilions, standing forward, each with a tall arched window over a doorway
for u, v0, v1 in ((-17.3, 33.5, 21.2), (-17.5, -22.6, -34.5)):
    s = front(u, v0, v1); tc = s.L/2; g = s.ground(tc); r = 2.6; zs = 20.6
    for a, b in ((0, tc-r), (tc+r, s.L)): s.panel(a, b, g-.6, 24.3, BRICK)
    s.arch_fill(tc, r, zs, 24.3, BRICK, n=12); s.reveal(tc, r, g, zs, 0, -.5, WHITE, n=12); s.ring(tc, r, zs, .45, .16, WHITE, n=12)
    s.arched_glass(tc, r, g, zs, -.5, .6, n=12, bars=WHITE); s.block(tc-r, tc+r, g+3.5, g+4.3, -.3, WHITE, o0=-.5, faces='ftb'); s.door(tc, 2.6, g, 3.3, -.5, frame=WHITE, leaf=(92, 58, 38))
    for t in (.15, 1.55, s.L-2.55, s.L-1.15): s.block(t, t+1.0, g+.8, 23.7, .28, WHITE, faces='flr'); s.block(t-.12, t+1.12, 23.4, 24.2, .42, WHITE, faces='flrtb')
    plinth(s, 0, tc-r); plinth(s, tc+r, s.L); attic(s, 3); top_mouldings(s)
# the plainer ends
for u, v0, v1 in ((-13.5, 58.6, 33.5), (-14.4, -34.5, -59.0)):
    s = front(u, v0, v1); g = s.ground(s.L/2)
    s.windows([(g+1.1, g+4.9), (g+6.4, g+9.6)], 5, BRICK, z0=g-.8, z1=24.3, pier=2.1, mullion=WHITE, sill=WHITE, lit=.3)
    plinth(s); quoins(s, (.05, s.L-.75)); attic(s, 5); top_mouldings(s)
# returns of the steps in the front
for u0, u1, v, sign in ((-17.3, -13.5, 33.5, 1), (-17.3, -16.1, 21.2, -1), (-17.5, -16.1, -22.6, 1), (-17.5, -14.4, -34.5, -1)):
    a, b = ((u1, v), (u0, v)) if sign > 0 else ((u0, v), (u1, v))
    s = m.side(a, b); s.panel(0, s.L, 12.4, 30.0, BRICK); top_mouldings(s, 0, s.L)

# ---- ends and back: brick with three or four rows of windows down to the tracks
B = [(-14.4, -59.0), (6.4, -59.4), (6.5, -48.3), (23.0, -43.9), (16.5, -5.9), (7.1, 58.7), (-13.5, 58.6)]
for i, (a, b) in enumerate(zip(B, B[1:])):
    s = m.side(a, b); n = max(1, round(s.L/4.4))
    lo = min(s.ground(t, 1.) for t in np.linspace(.3, s.L-.3, 9)); g = max(s.ground(t) for t in (.3, s.L-.3))
    r = [(14.3, 17.8), (19.4, 23.0), (27.0, 29.2)]
    if lo < 10: r = [(z, z+2.6) for z in np.arange(lo+1.4, 11.5, 3.8)]+r
    s.windows(r, n, BRICK, z0=lo-1, z1=30.0, pier=1.9, sill=WHITE, lit=.2)
    s.band(25.8, 26.5, .45, WHITE, t0=-.1, t1=s.L+.1); s.band(29.9, 30.5, .4, WHITE, t0=-.1, t1=s.L+.1); s.band(30.5, 31.3, .06, BRICK, t0=0, t1=s.L)

# ---- roofs: slate hips round a glazed light over the concourse
m.cap([(-13.4, -59), (6.4, -59.4), (6.5, -48.3), (23, -43.9), (16.5, -5.9), (7.1, 58.7), (-13.4, 58.6)], 30.4, ROOF)
for u, v0, v1 in ((-16.6, -34.5, 33.5),):
    m.cap(rect(u, -13.3, v0, v1), 30.3, ROOF)
def hip(u0, u1, v0, v1, z0, z1, col=SLATE):
    w = (u1-u0)/2-.2; m.loft(rect(u0, u1, v0, v1), z0, rect(u0+w, u1-w, v0+w, v1-w), z1, col, top=col)
hip(-14.0, -1.0, -34, 34, 30.5, 34.8); hip(-12.5, 3.5, 34, 56.5, 30.5, 34.6); hip(-13.0, 5.0, -56.5, -34, 30.5, 34.6); hip(3.0, 14.5, -40, -8, 30.5, 35.0)
hip(1.0, 11.0, -12, 42, 30.5, 34.6)
m.loft(rect(-2.5, 3.5, -18, 23), 30.5, rect(0, 1, -16, 21), 32.6, (110, 134, 146), GLASS, top=(120, 140, 150))
for v0, v1, u0, u1, z in ((23, 34, -14.5, -5, 34.0), (-46, -36, 1.0, 9.5, 35.5)):
    m.box(u0, u1, v0, v1, 30.4, z, BRICK, top=False); m.box(u0-.25, u1+.25, v0-.25, v1+.25, z, z+.6, WHITE); hip(u0, u1, v0, v1, z+.6, z+3.6)
# low eastern annex beside the tracks
A = [(16.5, -5.9), (23.0, -43.9), (26.6, -39.6), (21.5, -5.9)]
for a, b in zip(A[1:], A[2:]+A[:1]):
    s = m.side(a, b); lo = min(s.ground(t, 1.) for t in np.linspace(.3, s.L-.3, 5))
    s.windows([(z, z+2.4) for z in np.arange(lo+1.4, 18.5, 3.8)], max(1, round(s.L/4)), BRICK, z0=lo-1, z1=22.0, pier=1.6); s.band(21.6, 22.3, .25, WHITE, t0=0, t1=s.L)
m.cap(A, 22.0, ROOF)

m.write('Waterfront Station', 130, ['ed1c9037-3827-4f92-92a2-99b708a80fa1'])
