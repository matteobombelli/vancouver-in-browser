"""Hotel Vancouver (900 West Georgia): the chateau. Grey stone H-plan, two wings, a tall central block under a steep green copper roof with dormers and chimneys.
usage: python landmarks/hotel-vancouver/build.py
Local frame: u to Georgia Street (north-east), v to Burrard (north-west). Heights and setbacks measured from the 2022 LiDAR."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'marine-building'))
from kit import Model, rect, inset, WALL, GLASS, METAL, LIT, GLASSC

m = Model('hotel-vancouver', 491194.49, 5459004.16, 45.5)
STONE, LIGHT, TRIM, BASE, ROOF, RIB, GREY = (172, 164, 148), (188, 180, 164), (204, 196, 180), (152, 144, 130), (88, 146, 124), (128, 176, 152), (140, 136, 126)
F = 3.4
def rows(z0, n): return [(z0+F*k+.8, z0+F*k+2.8) for k in range(n)]

def wall(a, b, z0, floors, z1, col=STONE, pier=1.55, pitch=3.3, arched=False, **k):
    """A wall of regular windows from z0 to z1; arched: the top row is a row of round heads."""
    s = m.side(a, b); n = max(1, round(s.L/pitch)); w = (s.L-pier)/n; top = z1
    r = floors[:-1] if arched else floors
    zz = floors[-1][0]-.55 if arched else z1
    s.windows(r, n, col, z0=z0, z1=zz, pier=pier, lit=.2, **k)
    if arched:
        lo, hi = floors[-1]; rad = (w-pier)/2
        s.panel(0, pier/2, zz, top, col)
        for i in range(n):
            tc = pier+w*i+rad; s.arch_fill(tc, rad, hi-rad, top, col, n=6); s.reveal(tc, rad, zz, hi-rad, 0, -.4, TRIM, n=6)
            s.arched_glass(tc, rad, zz, hi-rad, -.4, .22, n=6)
            s.panel(tc+rad, tc+w-rad if i < n-1 else s.L, zz, top, col)
    return s

def cornice(poly, z, out=.45, h=.7, col=TRIM):
    for a, b in zip(poly, poly[1:]+poly[:1]): m.side(a, b).band(z, z+h, out, col, faces='ftb')

# ---- wings at both ends of the plan
for s in (-1, 1):
    R = lambda u0, u1, v0, v1: rect(u0, u1, min(s*v0, s*v1), max(s*v0, s*v1))
    lo = R(-17.4, 39.8, 18.5, 39.0)
    out_face = [((39.8, s*39), (-17.4, s*39))] if s > 0 else [((-17.4, s*39), (39.8, s*39))]
    def face(u0, u1, v):   # a wall along u at v, facing away from the plan when v is the outer one
        outward = 1 if abs(v) > 30 else -1
        return ((u1, s*v), (u0, s*v)) if s*outward > 0 else ((u0, s*v), (u1, s*v))
    low = rows(39.9, 8)
    for a, b in (face(-17.4, 0, 39), face(24, 39.8, 39)): wall(a, b, 39.2, low, 66.4, arched=True)
    for a, b in (face(23, 39.8, 18.5), face(-17.4, -1, 18.5)): wall(a, b, 46.6, rows(46.9, 6), 66.4)
    for u, a_, b_ in ((39.8, 18.5, 39), (-17.4, 39, 18.5)):
        v0, v1 = sorted((s*a_, s*b_)); wall((u, v0) if u > 0 else (u, v1), (u, v1) if u > 0 else (u, v0), 39.2 if u > 0 else 46.6, low if u > 0 else rows(46.9, 6), 66.4, arched=u > 0)
    m.cap(lo, 66.4, GREY); cornice(lo, 66.0, .55, .9)
    # middle of the end face: a pavilion standing 1.6 m forward with its own little copper roof
    a, b = face(0, 24, 40.6); wall(a, b, 39.2, low+[(68.0, 70.2)], 71.2, col=LIGHT, arched=False)
    for u in (0, 24): m.quad((u, s*39, 39.2), (u, s*40.6, 39.2), (u, s*40.6, 71.2), (u, s*39, 71.2), LIGHT, out=(u-12, 0, 0))
    m.loft(R(0, 24, 37, 40.6), 71.2, R(2.5, 21.5, 37, 37.6), 75.2, ROOF, METAL, top=ROOF); cornice(R(0, 24, 37, 40.6), 70.6, .35, .7)
    pf = m.side(a, b); pf.gablet(12, 5.5, 71.2, 73.6, 76.8, .1, 2.5, TRIM, ROOF)
    for t in (3.2, 20.8): pf.gablet(t, 2.6, 71.2, 72.8, 74.6, .05, 2.5, TRIM, ROOF)
    # upper storeys, set back
    up = R(-14, 36.5, 20.2, 37.0); high = rows(69.2, 4)+[(82.9, 84.6)]
    top_rows = [(69.8, 71.8), (73.2, 75.2), (76.6, 78.6), (80.0, 83.2)]
    for a, b in (face(-14, 36.5, 37.0),): wall(a, b, 66.4, top_rows, 84.4, arched=True)
    for a, b in (face(23, 36.5, 20.2), face(-14, -1, 20.2)): wall(a, b, 66.4, top_rows, 84.4, arched=True)
    for u, a_, b_ in ((36.5, 20.2, 37), (-14, 37, 20.2)):
        v0, v1 = sorted((s*a_, s*b_)); wall((u, v0) if u > 0 else (u, v1), (u, v1) if u > 0 else (u, v0), 66.4, top_rows, 84.4, arched=True)
    cornice(up, 84.2, .6, 1.0); cornice(up, 79.0, .25, .4)
    m.cap(up, 85.0, GREY)
    m.loft(inset(up, .7), 85.2, inset(up, 3.6), 86.9, ROOF, METAL, top=ROOF)
    for (a, b) in zip(up, up[1:]+up[:1]):   # stone gables breaking the eaves, corner pinnacles
        sd = m.side(a, b)
        for t in ([sd.L*.5] if sd.L < 25 else [sd.L*.2, sd.L*.5, sd.L*.8]): sd.gablet(t, 3.6, 85.2, 86.6, 89.4, .12, 1.8, TRIM, ROOF)
        for t in (.5, sd.L-.5):
            p = sd.at(t, -.5, 0)[:2]; m.box(p[0]-.55, p[0]+.55, p[1]-.55, p[1]+.55, 85.2, 87.2, TRIM, top=False); m.revolve(p, [(.75, 87.2), (.05, 89.4)], ROOF, METAL, seg=4, turn=np.pi/4)
    for u in (-2, 26):   # chimneys on the wing roofs
        m.box(u, u+1.6, s*29-1, s*29+1, 85.5, 90.5, LIGHT); m.box(u-.15, u+1.75, s*29-1.15, s*29+1.15, 90.5, 91.0, TRIM)

# ---- central block: tall walls, then the steep roof
for a, b in (((23, -18.5), (23, 18.5)), ((-1, 18.5), (-1, -18.5))): wall(a, b, 46.6, rows(46.9, 15)+[(99.0, 102.6)], 104.6, arched=True, pitch=3.4)
for s in (-1, 1):
    for u, v0, v1 in ((23, 18.5, 28), (-1, 18.5, 28)):
        a, b = sorted((s*v0, s*v1)); wall((u, a) if u > 0 else (u, b), (u, b) if u > 0 else (u, a), 85, rows(85.8, 4)+[(99.0, 102.6)], 104.6, arched=True)
    a, b = ((23, s*28), (-1, s*28)) if s > 0 else ((-1, s*28), (23, s*28))
    end = wall(a, b, 85, rows(85.8, 4)+[(99.0, 102.6)], 104.6, arched=True)
    cornice(rect(-1, 23, min(s*18.5, s*28), max(s*18.5, s*28)), 104.2, .55, 1.0)
    # great end gable with its copper roof, and two little turrets beside it
    end.gablet(12, 13.0, 105.0, 106.8, 115.2, .15, 11, TRIM, ROOF, window=False)
    for t in (9.6, 14.4): end.panel(t-.8, t+.8, 106.0, 108.6, GLASSC, .2, GLASS)
    end.block(10.9, 13.1, 115.0, 116.8, .3, TRIM, o0=-.6)
    for t in (1.0, 23.0):
        p = end.at(t, -.6, 0)[:2]
        m.revolve(p, [(1.5, 98.0), (1.5, 108.0)], LIGHT, seg=8); m.revolve(p, [(1.8, 108.0), (.1, 114.0)], ROOF, METAL, seg=8)
    # rounded bay below the gable, with a copper cap
    c = (12, s*28)
    for k in range(5):
        t0, t1 = np.radians(36*k), np.radians(36*(k+1))
        p0, p1 = [(12-7.2*np.cos(t), s*(28+7.6*np.sin(t))) for t in (t0, t1)]
        a, b = (p0, p1) if s < 0 else (p1, p0)
        wall(a, b, 85, [(86.2, 89.0)], 90.0, col=LIGHT, pier=1.2, pitch=2.6); m.side(a, b).band(89.6, 90.3, .3, TRIM, t0=-.1, t1=m.side(a, b).L+.1)
        m.tri((*a, 90.3), (*b, 90.3), (12, s*28, 95.0), ROOF, METAL, out=(*(np.array(a)-c), 6))

low_, high_ = rect(-1.6, 23.6, -19.0, 19.0), rect(10.3, 13.7, -9.0, 9.0)
m.cap(rect(-1, 23, -28, 28), 104.8, GREY)
m.loft(low_, 105.0, high_, 131.5, ROOF, METAL, top=ROOF); cornice(rect(-1, 23, -18.5, 18.5), 104.3, .65, 1.0)
for a, b in zip(low_, high_):   # hip rolls
    a, b = np.array((*a, 105.0)), np.array((*b, 131.5)); o = np.array((np.sign(a[0]-12), np.sign(a[1]), 0))
    for q in (np.array((o[0]*.35, -o[1]*.35, 0)), np.array((-o[0]*.35, o[1]*.35, 0))): m.quad(a+q, a+o*.3, b+o*.3, b+q, RIB, METAL, out=o+q)
m.box(10.4, 13.6, -9.2, 9.2, 131.4, 132.0, RIB, METAL)
# dormers in three rows on the long slopes
for side_u, (a, b) in ((23.6, ((23.6, -19), (23.6, 19))), (-1.6, ((-1.6, 19), (-1.6, -19)))):
    s = m.side(a, b)
    for z, ts, w, h in ((106.0, (6, 12.5, 19, 25.5, 32), 2.6, 2.6), (113.5, (12, 19, 26), 2.0, 2.0), (121.0, (15.5, 22.5), 1.4, 1.4)):
        o = -12.0*(z-105)/26.5-.1+.9
        for t in ts: s.gablet(t, w, z-.4, z+h, z+h+w*.75, o, 3.0, LIGHT if z < 110 else ROOF, ROOF)
def chimney(u, v, z0, z1, a=1.4, b=1.1):
    m.box(u-a, u+a, v-b, v+b, z0, z1, LIGHT, top=False); m.box(u-a-.25, u+a+.25, v-b-.25, v+b+.25, z1, z1+.7, TRIM)
    for du in (-.55*a, .55*a): m.box(u+du-.3, u+du+.3, v-.3, v+.3, z1+.7, z1+1.7, GREY)
for v in (-21.5, 21.5): chimney(12, v, 104, 117.5)
for v in (-9.6, 9.6): chimney(12, v, 122, 132.6, 1.3, .9)
chimney(12.2, 0, 129, 136.6, 2.0, 1.4)
m.revolve((12.2, 0), [(.3, 137.3), (.12, 140), (.04, 143)], ROOF, METAL, seg=6)

# ---- the base: two tall storeys right round, with the courts roofed at 47
def base_side(a, b, n, doors=(), canopy=()):
    s = m.side(a, b); w = s.L/n
    s.arcade(0, s.L, n, min(1.55, w*.34), 33.9, 36.2, BASE, doors=doors, ring=(.3, TRIM), share=.45)
    wall(a, b, 36.2, [(36.8, 38.9)], 39.6, col=BASE, pier=1.3, pitch=w, depth=.3)
    s.band(36.0, 36.5, .2, TRIM, faces='ftb'); s.band(39.2, 40.2, .5, TRIM)
    for i in canopy:   # copper and glass canopy over the doors
        tc = w*(i+.5); g = s.ground(tc)
        s.block(tc-w*.45, tc+w*.45, g+3.9, g+4.35, 2.8, ROOF, mat=METAL, faces='flrtb')
        for t in (tc-w*.38, tc+w*.38): m.quad(s.at(t-.05, 2.6, g+4.35), s.at(t+.05, 2.6, g+4.35), s.at(t+.05, .05, g+6.2), s.at(t-.05, .05, g+6.2), (60, 60, 56), METAL)
base_side((39.8, -39), (39.8, 39), 17, doors=(7, 8, 9), canopy=(7, 8, 9))
base_side((39.8, 39), (24, 39), 3); base_side((0, 39), (-17.4, 39), 4, doors=(0,))
base_side((-17.4, -39), (0, -39), 4); base_side((24, -39), (39.8, -39), 3)
for s in (-1, 1):   # the pavilion's base
    a, b = ((24, s*40.6), (0, s*40.6)) if s > 0 else ((0, s*40.6), (24, s*40.6))
    base_side(a, b, 5, doors=(2,), canopy=(2,) if s > 0 else ())
    for u in (0, 24): m.quad((u, s*39, 28), (u, s*40.6, 28), (u, s*40.6, 40), (u, s*39, 40), BASE, out=(u-12, 0, 0))
    m.cap(rect(0, 24, min(s*39, s*40.6), max(s*39, s*40.6)), 39.5, GREY)
# courts between the wings
for a, b in (((39.8, -18.5), (39.8, 18.5)), ((-17.4, 18.5), (-17.4, -18.5))):
    wall(a, b, 39.2, rows(39.9, 2), 47.0); cornice_ = m.side(a, b); cornice_.band(46.6, 47.5, .4, TRIM, t0=0, t1=cornice_.L)
m.cap(rect(-17.4, 39.8, -18.5, 18.5), 46.9, (120, 116, 108))
for u in (27, -13):
    m.loft(rect(u, u+9, -13, 13), 46.9, rect(u+2.5, u+6.5, -11, 11), 48.6, ROOF, METAL, top=ROOF)

# ---- the lower south-west block toward the Art Gallery side
W = [(-17.4, -31.5), (-17.4, 28.0), (-28.1, 28.0), (-28.3, 39.0), (-40.3, 39.0), (-40.0, 14.2), (-35.4, 14.2), (-34.8, -31.5)]
for a, b in zip(W[1:], W[2:]+W[:1]):
    s = m.side(a, b); n = max(1, round(s.L/3.6))
    s.arcade(0, s.L, n, min(1.3, s.L/n*.33), 33.6, 36.0, BASE, ring=(.25, TRIM))
    wall(a, b, 36.0, rows(36.2, 3), 46.6, pitch=s.L/n); s.band(46.2, 47.2, .35, TRIM, t0=0, t1=s.L); s.band(35.8, 36.3, .2, TRIM, t0=0, t1=s.L)
m.cap(W, 46.6, (126, 122, 112))
in_ = rect(-35, -19, -12, 20)
for a, b in zip(in_, in_[1:]+in_[:1]): wall(a, b, 46.6, [(47.6, 49.6)], 50.6, pitch=3.6)
m.cap(in_, 50.6, (120, 116, 108))
m.revolve((-27, 0), [(3.6, 50.6), (3.6, 52.0)], LIGHT, seg=12); m.revolve((-27, 0), [(3.9, 52.0), (3.2, 53.6), (1.6, 54.9), (.2, 55.6)], ROOF, METAL, seg=12)

m.write('Fairmont Hotel Vancouver', 150, ['98c78d8f-7673-498b-9172-25e8fa4472bf']+[l for l in '''06deb4c1-b978-3adf-9a45-c7183079bb6a 2a205c20-76c9-3dcd-9db7-557de1b6adea 2a847473-2158-3b62-a7dd-c72396b35010 301127c4-3112-3d3d-9d24-25b5cae2788b 351abc9e-d4e7-3e28-b45d-d00c2ccafd48 495eb1b2-0daf-3a09-a538-00e95a179f30 70d0993c-c132-3b48-9c9e-2e90e51e9bd8 7e7464ee-dfa5-32ce-83e2-d565163b73f1 a8aa7868-139f-354e-a7e5-bea6caa9583c d2cfc2b7-9b21-37fd-9ff7-8918c44534e6 d75fca66-d5d3-351a-af04-c870bc140c83 d9dc5fc8-b38d-3c20-9f08-f411d01e8977 e4a40434-8788-3a43-a3ef-71f0dd2209e3 ead6af0a-3363-304d-815e-ad49a04bdf45 fd10c449-a5ab-3848-b85a-9ed1e06ca1c7'''.split()])
