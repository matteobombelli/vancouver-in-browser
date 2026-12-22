"""Vanier Park: the Museum of Vancouver and H.R. MacMillan Space Centre under their white woven-hat roof, the stainless steel crab in its pool,
and the Maritime Museum's steep A-frame over the St. Roch. usage: python landmarks/vanier-park-museums/build.py
From the 2022 scan: hat rim 21.5 m in radius at 21.8 m, rising to 31.8 m, knob to 34.4 m; blocks 17.2 and 19.6 m; crab 5 m tall on ground 10.2 m;
A-frame ridge 26.4 m, walls of the hall 10 m. The crab is a simple stand-in for George Norris's sculpture, not a copy of it."""
import sys, pathlib, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'city-hall'))
from l6 import Build, Frame, outline, UP

M = Build(489400, 5458240, ('concrete', .85, 0, None), ('roof', .55, 0, (.09, .09, .09)), ('glass', .12, .4, None), ('lit', .6, 0, (.65, .48, .24)), ('steel', .28, .75, (.05, .06, .07)), ('water', .08, .2, None))
CONC, CONC2, WHITE, ROOF, GL, STEEL = (172, 164, 148), (196, 188, 172), (236, 236, 230), (140, 138, 132), (56, 74, 88), (200, 206, 210)

# ---------------- the museum blocks
def block(prefix, z1, rows, col=CONC, bay=4.2):
    poly = shapely.geometry.polygon.orient(outline(prefix)[0][1].simplify(.6))
    ring = [np.array(p) for p in poly.exterior.coords[:-1]]
    z0 = min(M.gz(p) for p in ring)-.5
    M.walls(ring, z0, z1, rows, col, GL, bay=bay, roof=ROOF, pier=2.2, depth=.35, lit=.3, m='concrete')
    M.prism(ring, z1-.9, z1+.3, CONC2, 'concrete', top=False)
block('369f839a', 17.2, [(11.2, 13.8), (14.8, 16.0)])
block('ffa19809', 19.6, [])
block('ce13c7ad', 19.6, [])

# ---------------- the round hall and the hat
c = (489495.3, 5458175.8)
M.revolve(c, [(18.6, 17.0), (18.6, 17.8), (18.6, 21.7, GL, 'glass')], CONC2, 'concrete', seg=48)
for k in range(24):
    a = k*np.pi/12; d = np.array((np.cos(a), np.sin(a))); p = np.array(c)+d*18.9
    M.tube((*p, 17), (*p, 21.9), .3, .3, WHITE, 'concrete', 4)
    if M.rng.random() < .5:
        q = [np.array(c)+19.0*np.array((np.cos(a+t), np.sin(a+t))) for t in (.04, .22)]
        M.quad((*q[0], 18.2), (*q[1], 18.2), (*q[1], 21.0), (*q[0], 21.0), (232, 205, 150), 'lit', (*d, 0))
hat = [(21.7, 21.5), (21.7, 22.0), (19, 23.2), (15.5, 25.0), (12, 26.9), (9, 28.6), (6.5, 30.2), (4.6, 31.7)]
M.revolve(c, [(18.6, 21.6), (21.7, 21.5)], (170, 170, 164), 'concrete', seg=48)
M.revolve(c, hat, WHITE, 'roof', seg=48)
for k in range(48):                                                    # the weave: ribs down the roof and a scalloped edge
    a = k*np.pi/24; d = np.array((np.cos(a), np.sin(a))); s = np.array((-d[1], d[0]))
    for (r0, z0), (r1, z1) in zip(hat[1:], hat[2:]):
        a0, a1 = c+d*r0, c+d*r1; w0, w1 = s*.18*r0/21.7+s*.06, s*.18*r1/21.7+s*.06
        M.tri((*(a0-w0), z0+.04), (*(a0+w0), z0+.04), (*(a1), z1+.35), (222, 222, 214), 'roof', (*(d-s), 2))
        M.tri((*(a0+w0), z0+.04), (*(a1+w1), z1+.04), (*(a1), z1+.35), (222, 222, 214), 'roof', (*(d+s), 2))
    m = c+np.array((np.cos(a+np.pi/48), np.sin(a+np.pi/48)))*22.3
    e0 = c+d*21.7; e1 = c+np.array((np.cos(a+np.pi/24), np.sin(a+np.pi/24)))*21.7
    M.tri((*e0, 22.02), (*m, 21.75), (*e1, 22.02), WHITE, 'roof', UP)
    M.tri((*e0, 21.5), (*e1, 21.5), (*m, 21.75), (190, 190, 184), 'concrete', (*d, -.3))
M.revolve(c, [(4.6, 31.6), (3.4, 32.0), (3.2, 33.6), (3.6, 33.8), (3.3, 34.2), (1.4, 34.6), (.2, 34.7)], WHITE, 'roof', seg=24)
M.revolve(c, [(.12, 34.6), (.05, 35.9)], (90, 90, 92), 'steel', seg=4)

# ---------------- the entrance: glass doors in the south wall, by the crab
f = Frame(489488.9, 5458155.9, -18)
g = M.gz(f(0, 0))
M.box(f, -7, 7, -.5, 2, g-.4, g+4.4, CONC2, 'concrete', top=ROOF)
M.box(f, -7.8, 7.8, -1.6, 2, g+4.4, g+5.0, WHITE, 'concrete')
for u in np.arange(-5.4, 5.5, 1.8):
    M.quad(f(u-.75, -.55, g+.1), f(u+.75, -.55, g+.1), f(u+.75, -.55, g+3.6), f(u-.75, -.55, g+3.6), (222, 196, 140), 'lit', f.d(0, -1))

# ---------------- the crab
c = np.array((489487.2, 5458150.2)); g = M.gz(c)
M.revolve(c, [(5.1, g-.6), (5.1, g+.5), (4.6, g+.5), (4.6, g+.1)], CONC2, 'concrete', seg=32)
M.revolve(c, [(4.6, g+.3), (.1, g+.3)], (34, 62, 70), 'water', seg=32)
f = Frame(*c, -8)                                                       # it faces -v, away from the museum
shell = [(-1.9, -.4), (-1.3, -1.4), (0, -1.7), (1.3, -1.4), (1.9, -.4), (1.4, 1.0), (0, 1.4), (-1.4, 1.0)]
ring = lambda s: [f(u*s*.85, v*s*.85)[:2] for u, v in shell]
M.loft(ring(.7), g+1.7, ring(1), g+2.3, STEEL, 'steel'); M.loft(ring(1), g+2.3, ring(.55), g+3.1, STEEL, 'steel', top=(214, 218, 222)); M.cap(shapely.Polygon(ring(.7)), g+1.7, STEEL, 'steel')
def limb(pts, radii, col=STEEL):
    for (a, b), (r0, r1) in zip(zip(pts, pts[1:]), zip(radii, radii[1:])): M.tube(f(a[0]*.85, a[1]*.85, g+a[2]), f(b[0]*.85, b[1]*.85, g+b[2]), r0, r1, col, 'steel', 4, cap=True)
for s in (-1, 1):
    for k, v in enumerate((-.3, .25, .75, 1.15)):
        limb([(s*1.4, v, 2.3), (s*(2.9+.15*(k % 2)), v*1.6, 3.2-.15*k), (s*(3.8-.2*k), v*2.3, 1.6), (s*(4.2-.25*k), v*2.7, .25)], [.3, .26, .17, .05])
    limb([(s*.9, -1.2, 2.4), (s*2.3, -2.4, 3.2), (s*1.9, -3.0, 4.0)], [.34, .36, .3])
    for du, top in ((-.75, 5.3), (.65, 4.9)):                              # the pincer
        limb([(s*1.9, -3.0, 4.0), (s*(1.9+du*s*.9), -3.1, 4.4), (s*(1.75+du*s*.25), -3.2, top)], [.34, .34, .03], (216, 220, 224))
    limb([(s*.45, -1.5, 2.6), (s*.6, -1.9, 3.5)], [.07, .07]); M.revolve(f(s*.51, -1.6)[:2], [(.02, g+3.4), (.18, g+3.55), (.02, g+3.75)], (40, 42, 46), 'steel', seg=8)

# ---------------- the Maritime Museum: the low hall and the A-frame
f = Frame(489274, 5458316.6, -.9)
def hall(u0, u1, v0, v1, z1, rows, bay=4.5):
    ring = f.rect(u0, u1, v0, v1); z0 = min(M.gz(p) for p in ring)-.5
    M.walls(ring, z0, z1, rows, (206, 204, 196), GL, bay=bay, roof=ROOF, pier=2.4, depth=.3, lit=.3, m='concrete')
    for r in ((u0-.25, u1+.25, v0-.25, v0+.3), (u0-.25, u1+.25, v1-.3, v1+.25), (u0-.25, u0+.3, v0+.3, v1-.3), (u1-.3, u1+.25, v0+.3, v1-.3)):
        M.box(f, *r, z1-.3, z1+.3, (70, 96, 116), 'concrete')
hall(-40.8, 2.0, -7.4, 12.6, 10.0, [(5.4, 8.4)])
hall(2.0, 13.0, -1.0, 12.0, 12.4, [(5.4, 8.4), (9.4, 11.2)], 3.6)
UC, EAVE, RIDGE, HW = 21.2, 6.6, 26.4, 8.6
V0, V1 = -21.0, 15.5
g = min(M.gz(f(u, v)) for u in (13, 30) for v in (V0, V1))-.4
ROOFA, TRIM = (96, 112, 120), (232, 232, 226)
for s in (-1, 1):
    eu, ru = UC+s*HW, UC+s*1.0
    M.quad(f(eu, V0, EAVE), f(eu, V1, EAVE), f(ru, V1, RIDGE), f(ru, V0, RIDGE), ROOFA, 'concrete', f.d(s, 0, .4))
    for v in np.arange(V0, V1+.1, 2.6071):                              # standing seams
        M.quad(f(eu+s*.06, v-.08, EAVE), f(eu+s*.06, v+.08, EAVE), f(ru+s*.06, v+.08, RIDGE), f(ru+s*.06, v-.08, RIDGE), (130, 146, 152), 'concrete', f.d(s, 0, .4))
    for v, o in ((V0, -1), (V1, 1)):                                   # the white barge boards
        M.tube(f(eu+s*.25, v+o*.1, EAVE-.4), f(ru, v+o*.1, RIDGE+.3), .42, .42, TRIM, 'concrete', 4, cap=True)
    M.quad(f(eu, V0, g), f(eu, V1, g), f(eu, V1, EAVE), f(eu, V0, EAVE), (176, 174, 166), 'concrete', f.d(s, 0))
M.box(f, UC-1.1, UC+1.1, V0, V1, RIDGE-.3, RIDGE+.25, TRIM, 'concrete')
for v, o in ((V0+.5, -1), (V1-.5, 1)):                                 # glazed gables with their mullions
    out = f.d(0, o)
    M.quad(f(UC-HW, v, g), f(UC+HW, v, g), f(UC+HW, v, EAVE), f(UC-HW, v, EAVE), (70, 92, 104), 'glass', out)
    n = 8
    for i in range(n):
        u0, u1 = UC-HW+2*HW*i/n, UC-HW+2*HW*(i+1)/n
        top = lambda u: EAVE+(RIDGE-.1-EAVE)*min(1, (HW-abs(u-UC))/(HW-1.0))
        lit = i in (3, 4) or M.rng.random() < .35
        M.quad(f(u0, v, EAVE), f(u1, v, EAVE), f(u1, v, top(u1)), f(u0, v, top(u0)), (196, 168, 116) if lit else (78, 102, 116), 'lit' if lit else 'glass', out)
        if i: M.tube(f(u0, v+o*.08, g), f(u0, v+o*.08, top(u0)), .09, .09, TRIM, 'concrete', 4)
    for z in (EAVE, 11.6, 16.4, 21.2):
        hw = HW*(1 if z <= EAVE else 0)+(0 if z <= EAVE else 1.0+(HW-1.0)*(RIDGE-z)/(RIDGE-EAVE))
        M.tube(f(UC-hw, v+o*.12, z), f(UC+hw, v+o*.12, z), .12, .12, TRIM, 'concrete', 4)

M.save('vanier-park-museums', 'Museum of Vancouver, Space Centre and Maritime Museum', 320, [i for i, _ in outline('369f839a', 'fbbb1f0f', 'ffa19809', 'ce13c7ad', '303dd825', '6d2715e5', '79c50d0d', '8329a39f')])
