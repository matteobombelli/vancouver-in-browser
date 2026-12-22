"""Marine Building (355 Burrard): Art Deco shaft, stepped terracotta crown, green pyramid, arched entrance. usage: python landmarks/marine-building/build.py
Local frame (kit.py): u along Burrard (north-east), v into the block; the Burrard front is v = -13.2. Heights and setbacks measured from the 2022 LiDAR."""
import numpy as np
from kit import Model, rect, inset, WALL, GLASS, METAL, LIT

m = Model('marine-building', 491490.18, 5459421.24, 44.4)
BRICK, SPAN, TERRA, CREAM, STONE, GRANITE, GREEN, BRASS = (166, 130, 94), (138, 108, 80), (192, 162, 118), (216, 201, 166), (176, 152, 118), (78, 66, 60), (94, 148, 120), (180, 146, 78)
F = 3.36; BASE = 24.8
rows = lambda z0, n: [(z0+F*k+1.0, z0+F*k+2.85) for k in range(n)]

def shaft(p0, p1, z0, n, ztop, bays, fins=True):
    s = m.side(p0, p1)
    s.windows(rows(z0, n), bays, BRICK, z0=z0, z1=ztop, pier=1.15, depth=.45, span=SPAN, mullion=BRICK, lit=.2)
    if fins:   # piers carry on through the parapet: the Deco verticals
        w = (s.L-2*1.15+1.15)/bays
        for i in range(1, bays):
            a = i*w; s.block(a+.1, a+1.05, ztop-2.2, ztop+1.1, .18, CREAM, o0=-.2); s.block(a+.35, a+.8, ztop+1.1, ztop+1.9, .1, CREAM, o0=-.15)
    s.block(.02, s.L-.02, ztop-.45, ztop+.15, .06, TERRA, o0=-.1, faces='ftb')
    return s

# ---- tower (u -21..-3, v -12.8..17) and the Burrard-side leg (u -3..6), 16 floors over the base
n = 16; top = 80.0
shaft((-21, -13), (6, -13), BASE, n, top, 9)
shaft((6, -13), (6, 3.6), BASE, n, top, 5)
shaft((6, 3.6), (-3, 3.6), BASE, n, top, 3)
shaft((-3, 3.6), (-3, 17), BASE, n, top, 4)
shaft((-3, 17), (-21, 17), BASE, n, top, 6)
shaft((-21, 17), (-21, -13), BASE, n, top, 10)
L = [(-21, -13), (6, -13), (6, 3.6), (-3, 3.6), (-3, 17), (-21, 17)]
m.cap(inset(L, .2), top-.3, STONE)
# ---- the crown: four steps of terracotta, each with slim windows and raised piers
def tier(u0, u1, v0, v1, z0, z1, col, bays, pinn):
    p = rect(u0, u1, v0, v1)
    for a, b, k in zip(p, p[1:]+p[:1], (bays[0], bays[1], bays[0], bays[1])):
        s = m.side(a, b)
        s.windows([(z0+1.1, z1-1.1)], k, col, z0=z0-.3, z1=z1, pier=(s.L/k)*.55, end=1.3, depth=.45, span=col, lit=.2)
        w = (s.L-2*1.3+(s.L/k)*.55)/k
        for i in range(k+1):
            c = max(.35, min(s.L-.35, 1.3+i*w-(s.L/k)*.27))
            s.block(c-.32, c+.32, z1-2.0, z1+pinn, .22, CREAM, o0=-.15); s.block(c-.18, c+.18, z1+pinn, z1+pinn+.7, .12, CREAM, o0=-.1)
        s.block(.02, s.L-.02, z1-.35, z1+.1, .08, TERRA, o0=-.1, faces='ftb')
    m.cap(p, z1-.15, STONE)
# the leg's own cap, then the tower steps
for u0, u1, v0, v1, z0, z1 in [(-20.6, 5.6, -12.6, 3.2, 80, 84.0), (-20.6, -3.4, 3.2, 16.6, 80, 84.0)]:
    for a, b in zip(rect(u0, u1, v0, v1), rect(u0, u1, v0, v1)[1:]+rect(u0, u1, v0, v1)[:1]):
        if abs(a[1]-b[1]) < .1 and abs(a[1]-3.2) < .1 and a[0] < -3: continue
        s = m.side(a, b); k = max(1, round(s.L/3))
        s.windows([(z0+.9, z1-1.0)], k, TERRA, z0=z0-.3, z1=z1, pier=1.3, depth=.4, span=CREAM)
        s.block(.02, s.L-.02, z1-.4, z1+.3, .15, CREAM, o0=-.1)
    m.cap(rect(u0, u1, v0, v1), z1-.1, STONE)
tier(-20, 4.5, -10.8, 15, 84, 89.0, TERRA, (7, 7), .9)
tier(-15.2, 1.0, -7.0, 10.6, 89, 94.0, CREAM, (5, 5), 1.0)
tier(-12.8, -2.6, -4.8, 8.4, 94, 99.4, CREAM, (3, 4), 1.1)
# ---- green pyramid roof and finial
base = rect(-12.9, -2.5, -4.9, 8.5); c = (-7.7, 1.8)
m.prism(inset(base, -.25), 99.4, 100.0, CREAM)
tip = rect(c[0]-.9, c[0]+.9, c[1]-1.1, c[1]+1.1)
m.loft(base, 100.0, tip, 108.0, GREEN, METAL, top=GREEN)
for a, b in zip(base, tip):   # ribs on the hips
    a3, b3 = np.array((*a, 100.0)), np.array((*b, 108.0)); d = np.array((c[0]-a[0], c[1]-a[1], 0)); d = d/np.linalg.norm(d); s = np.array((-d[1], d[0], 0))*.22
    for q in (s, -s): m.quad(a3+q, a3-d*.3, b3-d*.3, b3+q, (128, 176, 148), METAL, out=(*(q[:2]-d[:2]), .3))
m.revolve(c, [(1.0, 108.0), (.55, 108.9), (.15, 109.9)], GREEN, METAL, seg=8)

# ---- the lower wing toward Hastings Street's far end (north-east), ten floors
wing = [(6, -13), (28.8, -13), (24.4, 3.6), (6, 3.6)]
for a, b, k in [(wing[0], wing[1], 8), (wing[1], wing[2], 6), (wing[2], wing[3], 6)]:
    s = shaft(a, b, BASE, 9, 55.9, k, fins=True)
    s.band(55.4, 56.3, .25, CREAM, t0=0, t1=s.L)
m.cap(wing, 55.3, (150, 146, 138))
m.box(11, 22, -9, 0, 55.3, 58.0, STONE, top=(120, 118, 112))

# ---- base: the whole lot to 24.8 at the front, 24.3 behind
P = [(-22.7, -13.2), (33.5, -13.2), (10.1, 31.0), (-32.4, 13.9)]
def shopfront(s, t0, t1, bays):
    """Ground floor shop glass and two floors of windows above, between stone piers."""
    w = (t1-t0-.9)/bays
    for i in range(bays):   # every bay sits on its own bit of pavement
        a, b = t0+i*w, t0+(i+1)*w+.9; g = [s.ground(t) for t in (a+.1, (a+b)/2, b-.1)]
        s.windows([(max(g)+.25, 19.9), (20.9, 23.3)], 1, TERRA, a, b, z0=min(g)-1.2, z1=BASE, pier=.9, depth=.45, span=TERRA, mullion=FRAMEC, lit=.3, pierc=TERRA, skip0=i > 0)
    for i in range(bays+1):
        a = t0+i*w; g = s.ground(a+.45)
        s.block(a, a+.9, g-1.2, g+.9, .12, GRANITE, o0=-.05, faces='flrt')
        s.block(a+.15, a+.75, BASE-1.3, BASE+1.0, .28, CREAM, o0=-.05)
FRAMEC = (90, 74, 52)
front = m.side(P[0], P[1]); E = 15.2+0   # entrance centre along the front
tc = 22.7-7.6; R = 4.0; o0 = tc-R-1.2; o1 = tc+R+1.2
shopfront(front, 0, o0, 3); shopfront(front, o1, front.L, 11)
# the entrance: a tall round arch in three stepped orders of terracotta, doors and a sunburst fanlight 1.6 m inside
zf = front.ground(tc); zs = zf+4.2
front.arch_fill(tc, R, zs, BASE, TERRA, n=14)
for t0, t1 in ((o0, tc-R), (tc+R, o1)):
    front.panel(t0, t1, zf-.6, BASE, TERRA)
    front.block(t0+.15, t1-.15, zf-.4, zs+.2, .18, CREAM); front.block(t0+.05, t1-.05, zs+.2, zs+.7, .28, BRASS, mat=METAL)
def annulus(r0, r1, o, col):
    p, q = front.arc(tc, r0, zs, 14), front.arc(tc, r1, zs, 14)
    for i in range(14): m.quad(front.at(p[i][0], o, p[i][1]), front.at(p[i+1][0], o, p[i+1][1]), front.at(q[i+1][0], o, q[i+1][1]), front.at(q[i][0], o, q[i][1]), col, WALL, (*front.n, 0))
for k in range(3):   # the orders: each smaller and deeper
    r = R-.5*k; o = -.5*k
    front.reveal(tc, r, zf-.3, zs, o, o-.5, (CREAM, STONE, TERRA)[k], n=14)
    if k < 2:
        annulus(r-.5, r, o-.5, (STONE, TERRA)[k])
        for a, b in ((tc-r, tc-r+.5), (tc+r-.5, tc+r)): front.panel(a, b, zf-.3, zs, (STONE, TERRA)[k], o-.5)
for k, (w, o, col) in enumerate([(.45, .3, CREAM), (.3, .45, BRASS)]): front.ring(tc, R+k*.45, zs, w, o, col, n=14)
for a in np.linspace(.12, np.pi-.12, 13):   # carved rays above the arch
    for r in (R+1.0,):
        t, z = tc+r*np.cos(a), zs+r*np.sin(a)
        if z+.3 < BASE: front.block(t-.14, t+.14, z-.25, z+.35, .2, CREAM, o0=0)
ri = R-1.5; back = -1.55
front.arched_glass(tc, ri, zf+3.5, zs, back, share=1.0, n=14)
for a in np.linspace(0, np.pi, 9)[1:-1]:   # sunburst glazing bars
    p, q = np.array((tc, zs)), np.array((tc+ri*np.cos(a), zs+ri*np.sin(a))); d = (q-p)/ri; s_ = np.array((-d[1], d[0]))*.07
    m.quad(*[front.at(x, back+.05, z) for x, z in (p+s_, p-s_, q-s_, q+s_)], BRASS, METAL, (*front.n, 0))
annulus(ri, R-1.0, back, STONE)
for a, b in ((tc-R+1.0, tc-ri), (tc+ri, tc+R-1.0)): front.panel(a, b, zf-.3, zs, STONE, back)
front.ring(tc, ri*.35, zs, .18, back+.1, BRASS, n=10)
front.panel(tc-ri, tc+ri, zf-.3, zf+3.5, (54, 40, 28), back)
for x in (-1.45, 1.45): front.door(tc+x, 2.4, zf, 3.0, back, frame=BRASS, leaf=(92, 66, 34))
front.block(tc-ri, tc+ri, zf+3.25, zf+3.8, back+.3, BRASS, o0=back, mat=METAL)
m.cap([front.at(tc-R, 0, 0)[:2], front.at(tc+R, 0, 0)[:2], front.at(tc+R, back-.1, 0)[:2], front.at(tc-R, back-.1, 0)[:2]][::-1], zf, (120, 108, 96))
# other three sides
for a, b, k in [(P[1], P[2], 10), (P[2], P[3], 9), (P[3], P[0], 6)]:
    s = m.side(a, b); gs = [s.ground(t) for t in np.linspace(.3, s.L-.3, 9)]; lo = min(gs)
    s.windows([(float(np.median(gs))+.8, 19.9), (20.9, 23.3)], k, STONE, z0=lo-1.5, z1=BASE, pier=1.6, depth=.35, span=STONE, lit=.2)
for a, b in zip(P, P[1:]+P[:1]):
    s = m.side(a, b); s.block(-.1, s.L+.1, BASE-.5, BASE+.25, .3, CREAM, o0=-.3)
    for t0, t1 in ([(0, o0+.1), (o1-.1, s.L)] if a == P[0] else [(0, s.L)]): s.block(t0, t1, 19.95, 20.45, .1, STONE, o0=-.1, faces='ftb')
m.cap(inset(P, .3), 24.2, (132, 128, 120))
# ---- the taller south-west block behind (to 35.5)
W = [(-32.3, 13.8), (-25.6, -5.0), (-21, -5.0), (-21, 18.4)]
for a, b, k in [(W[0], W[1], 6), (W[1], W[2], 2), (W[3], W[0], 3)]:
    s = m.side(a, b); s.windows([(z+1.0, z+2.8) for z in (24.8, 28.2, 31.5)], k, BRICK, z0=24.2, z1=36.0, pier=1.3, depth=.35, span=SPAN)
    s.block(.02, s.L-.02, 35.5, 36.3, .15, TERRA, o0=-.2)
m.cap(W, 35.4, (140, 136, 128))

m.write('Marine Building', 110, ['8b8a444f-ef6e-4bc1-8204-5664a2107fbb', '12edf6de-59c8-38e5-a5a7-7b2de72a1909', '16349ba2-83d7-33fe-9f73-4e9959f8272b', '1dc25add-cf82-3739-ba80-67b109740025', '21261c17-181b-3924-b34b-ce3a7feda132', 'a9eb4af6-aefd-3c37-af3c-5d49293520b6', 'b079c18b-9752-3864-8c76-c8defecbeff6', 'dc5e4580-e8e4-3d73-8e22-c99be7ffb359', 'f25d172d-3e52-33c5-abae-ae053fa22c85'])
