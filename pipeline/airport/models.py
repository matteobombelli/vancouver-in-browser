"""Shapes of aircraft, apron vehicles and floodlight masts, all by code. Each stands on y = 0 at the origin, nose along -z, x to the right; metres.
usage: python -m pipeline.airport.models   -> tiles/planes/models.glb, one mesh per name (<name>_near, <name>_far for aircraft)
The alpha of a vertex colour says what it is: 0 own colour, 1 body paint (livery stripes are worked out from the place on it), 2 fin, 3 engine cowl, 4 window, 5 lamp."""
import json, struct, numpy as np
from pipeline.common.grid import OUT
WHITE, GREY, LIGHT, DARK, GLASS, TYRE, METAL = (238, 239, 240), (176, 181, 186), (205, 208, 211), (58, 62, 67), (24, 31, 40), (26, 27, 29), (150, 155, 160)
YEL, ORG, RED, BLU = (222, 176, 40), (214, 108, 34), (176, 40, 34), (44, 86, 138)
class Shape:
    def __init__(s): s.T, s.C = [], []
    def tri(s, a, b, c, col, part=0): s.T.append((a, b, c)); s.C.append((*col, part))
    def quad(s, a, b, c, d, col, part=0): s.tri(a, b, c, col, part); s.tri(a, c, d, col, part)
    def grid(s, P, col, part=0, wrap=True, inside=False):
        """P: (rings, points, 3), drawn so that it is seen from outside (or from inside), whichever way the rings run."""
        P = np.asarray(P, float); n = P.shape[1]
        if wrap and len(P) > 1:
            Q = np.roll(P, -1, 1); f = np.cross(P[1:]-P[:-1], Q[:-1]-P[:-1])+np.cross(Q[1:]-P[1:], Q[1:]-Q[:-1]); o = (P[1:]+P[:-1]+Q[1:]+Q[:-1])/4-(P[1:].mean(1)+P[:-1].mean(1))[:, None]/2
            if ((f*o).sum() < 0) != inside: P = P[:, ::-1]
        for i in range(len(P)-1):
            for j in range(n if wrap else n-1):
                k = (j+1) % n; a, b, c, d = P[i, j], P[i+1, j], P[i+1, k], P[i, k]; c_, p = (col(i, j) if callable(col) else (col, part))
                if np.linalg.norm(a-d) > 1e-4: s.tri(a, b, d, c_, p)
                if np.linalg.norm(b-c) > 1e-4: s.tri(b, c, d, c_, p)
    def fan(s, ring, col, part=0, flip=False, mid=None):
        m = np.mean(ring, 0) if mid is None else np.asarray(mid, float)
        for a, b in zip(ring, np.roll(ring, -1, 0)): s.tri(*((m, b, a) if flip else (m, a, b)), col, part)
    def box(s, x0, x1, y0, y1, z0, z1, col, part=0):
        p = lambda i, j, k: np.array([(x0, x1)[i], (y0, y1)[j], (z0, z1)[k]], float)
        for f in (((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))): s.quad(*[p(*q) for q in f], col, part)
    def tube(s, a, b, r0, r1, col, n=8, part=0, cap=True):
        a, b = np.asarray(a, float), np.asarray(b, float); w = (b-a)/np.linalg.norm(b-a); x = np.cross(w, (0, 1, 0) if abs(w[1]) < .9 else (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(w, x); t = np.arange(n)*2*np.pi/n
        R = lambda c, r: c+r*(np.cos(t)[:, None]*x+np.sin(t)[:, None]*y); A, B = R(a, r0), R(b, r1); s.grid(np.stack([A, B])[:, ::-1], col, part)
        if cap: s.fan(A, col, part, True); s.fan(B, col, part)
    def wheel(s, x, z, r, w, n=10):
        if n < 8: return s.box(x-w/2, x+w/2, 0, 2*r, z-r, z+r, TYRE)             # far off
        s.tube((x-w/2, r, z), (x+w/2, r, z), r, r, TYRE, n); s.tube((x-w/2-.01, r, z), (x+w/2+.01, r, z), r*.5, r*.5, METAL, 6)
    def arrays(s, crease=42):
        """Glued vertices with normals smoothed over edges flatter than `crease` degrees."""
        T = np.array(s.T, float); f = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); l = np.linalg.norm(f, axis=1); k = l > 1e-9; T, f, l = T[k], f[k], l[k]; C = np.array(s.C)[k]; u = f/l[:, None]
        _, at = np.unique(T.reshape(-1, 3).round(3), axis=0, return_inverse=True); at = at.ravel(); face = np.repeat(np.arange(len(T)), 3); o = np.argsort(at, kind='stable'); cut = np.searchsorted(at[o], np.arange(at.max()+2)); N = np.zeros((len(at), 3))
        for i in range(at.max()+1):
            q = o[cut[i]:cut[i+1]]; F = face[q]; near = u[F]@u[F].T > np.cos(np.radians(crease)); v = near@f[F]; N[q] = v/np.maximum(np.linalg.norm(v, axis=1), 1e-9)[:, None]
        V = np.c_[T.reshape(-1, 3).round(3), (N*127).round(), np.repeat(C, 3, 0)]; q, I = np.unique(V, axis=0, return_inverse=True); return q[:, :3].astype('f4'), q[:, 3:6].astype('i1'), q[:, 6:].astype('u1'), I.ravel().astype('u4')

def ring(z, r, rx, y, n, x=0): t = np.arange(n)*2*np.pi/n+np.pi/n; return np.c_[x+rx*np.sin(t), y+r*np.cos(t), np.full(n, z)]
def foil(le, chord, thick, up, span, fine, vertical=False, z0=0):
    """Section of a wing: `le` = z of its front edge, `up` = height (or for a fin: x), `span` = x (for a fin: y)."""
    f = np.array([0, .04, .3, .65, 1, .65, .3, .04]) if fine else np.array([0, .35, 1, .35]); h = np.array([0, .32, .58, .36, 0, -.22, -.38, -.22]) if fine else np.array([0, .5, 0, -.4])
    z, v = le+f*chord, h*thick; return np.c_[v, np.full(len(f), span), z] if vertical else np.c_[np.full(len(f), span), up+v, z]
def surface(s, secs, col, part=0, fine=True, both=True):
    """Wing through its sections, root to tip; mirrored to the other side."""
    P = np.array(secs); s.grid(P[:, ::-1] if P[-1, 0, 0] > P[0, 0, 0] else P, col, part); tip = P[-1]; s.fan(tip, col, part, True)
    if both: Q = P*[-1, 1, 1]; s.grid(Q, col, part); s.fan(Q[-1], col, part)

SPEC = dict(    # length, span, body radius, axis height, wing: height, front edge of the root and of the tip, chords root / kink / tip, kink (share), rise of the tip; tail; engines
    narrow=dict(L=37.6, S=35.8, r=1.98, ax=3.75, wy=2.75, w0=11.6, w1=20.6, c=(6.6, 3.9, 1.5), kink=.34, up=1.55, wing=2.3, fin=(29.6, 6.2, 2.1, 7.0), tp=(32.0, 4.0, 1.5, 6.25, 4.6), eng=dict(x=5.75, z=12.4, y=1.75, r=1.16, l=4.3), door=(5.0, 31.0), gear=(5.0, 18.6, 3.8, .57)),
    wide=dict(L=62.8, S=60.1, r=2.95, ax=5.35, wy=3.9, w0=19.0, w1=38.2, c=(12.2, 6.8, 1.4), kink=.33, up=3.6, wing=0, fin=(50.6, 8.9, 2.9, 9.0), tp=(54.2, 6.0, 2.0, 9.9, 6.3), eng=dict(x=9.9, z=21.0, y=2.55, r=1.85, l=6.2), door=(6.0, 18.5, 41, 52.0), gear=(7.0, 32.2, 5.0, .68)))
def body(s, L, r, ax, n, st, nose=.16, tail=.32, up=.55, drop=.30):
    """A tube with a nose and a tail that sweeps up. -> (z -> (radius, axis height))"""
    def at(f):
        a = np.clip(f/nose, 0, 1); b = np.clip((f-(1-tail))/tail, 0, 1); q = np.sqrt(np.maximum(1-(1-a)**2.1, 0))*(1-.90*b**1.7); return max(r*q, .02), ax-drop*r*(1-a)**1.6+up*r*b**1.6
    P = []
    for f in st: q, y = at(f); P.append(ring(f*L, q, q, y, n))
    s.grid(np.array(P)[:, ::-1], WHITE, 1); s.fan(P[-1], DARK); return at
def skin(at, L, f, t, d=.02):
    """Point on the body: share f of its length, angle t from the top (degrees, to the right)."""
    q, y = at(f); t = np.radians(t); return np.array([(q+d)*np.sin(t), y+(q+d)*np.cos(t), f*L])
def patch(s, at, L, f0, f1, t0, t1, col, part=0, d=.02, both=True):
    for m in ((1, -1) if both else (1,)):
        q = [skin(at, L, f, t*m, d) for f, t in ((f0, t0), (f1, t0), (f1, t1), (f0, t1))]; s.quad(*(q if m > 0 else q[::-1]), col, part)
def frame(s, at, L, z, w, t0, t1):
    """Outline of a door."""
    e = .05/L; a, b = z/L, (z+w)/L; k = .9
    for f0, f1, u0, u1 in ((a, a+e, t0, t1), (b, b+e, t0, t1), (a, b, t0, t0+k), (a, b, t1-k, t1)): patch(s, at, L, f0, f1, u0, u1, GREY, 0, .025)

def jetliner(kind, fine):
    s, q = Shape(), SPEC[kind]; L, S, r, ax = q['L'], q['S'], q['r'], q['ax']; big = kind == 'wide'
    st = [0, .004, .015, .035, .07, .115, .16, .3, .5, .68, .76, .83, .89, .945, .985, 1] if fine else [0, .012, .05, .15, .68, .84, .94, 1]; at = body(s, L, r, ax, 20 if fine else 8, st)
    if fine:
        for f0, f1, t0, t1 in ((.030, .058, 5, 32), (.034, .066, 34, 58), (.050, .078, 58, 75)): patch(s, at, L, f0*(37.6/L)**.55, f1*(37.6/L)**.55, t0, t1, GLASS, 4, .035)
        z, step = (L*.135, .53) if not big else (L*.105, .62); doors = q['door']; h = 9.5 if not big else 7.5
        while z < L*.83:
            if not any(d-.5 < z < d+1.4 for d in doors): patch(s, at, L, z/L, (z+(.26 if not big else .32))/L, 73-(3 if big else 0), 73+h*(1 if not big else .9), GLASS, 4, .022)
            z += step
        for d in doors: frame(s, at, L, d, .9 if not big else 1.1, 62, 62+(46 if not big else 38))
        for d in (L*.27, L*.68): patch(s, at, L, d/L, (d+1.7)/L, 112, 138, LIGHT, 0, .02, False)                        # hold doors on the right
    else: patch(s, at, L, .135, .83, 72, 82, (92, 98, 106), 0, .03); patch(s, at, L, .02, .055, 5, 60, GLASS, 4, .06)
    # wing: root, kink, tip, and what the tip bends into
    c0, ck, c1 = q['c']; k = q['kink']; W = S/2; z = lambda f: q['w0']+(q['w1']-q['w0'])*f; y = lambda f: q['wy']+q['up']*f**1.25; th = .125; fl = lambda f, c, t=1.: foil(z(f), c, c*th*t, y(f), W*f, fine)
    secs = [fl(.02, c0*1.08), fl(.11, c0*.93), fl(k, ck, .9), fl(.68, ck+(c1-ck)*.52, .8), fl(1, c1, .75)] if fine else [fl(.05, c0), fl(k, ck), fl(1, c1)]; surface(s, secs, GREY, 0, fine)
    if q['wing']:                                                                # turned-up tip
        P = foil(z(1)+.35, c1*.95, .16, y(1), W, fine); Q = foil(z(1)+2.0, .75, .1, y(1)+q['wing'], W+.75, fine); surface(s, [P, Q], WHITE, 2, fine)
    # belly fairing
    f0, f1 = (q['w0']-1.5)/L, (q['w0']+c0+2.5)/L; P = [ring((f0+(f1-f0)*t)*L, r*.55*np.sqrt(max(1-(2*t-1)**4, .02)), r*1.0*np.sqrt(max(1-(2*t-1)**4, .02)), ax-r*.70, 12 if fine else 6) for t in ((0, .12, .35, .65, .88, 1) if fine else (0, .2, .8, 1))]; s.grid(np.array(P)[:, ::-1], LIGHT)
    e = q['eng']; n = 18 if fine else 8
    for m in (-1, 1):
        x = m*e['x']; R = lambda f, g: ring(e['z']+f*e['l'], e['r']*g, e['r']*g, e['y']+(.35*e['r']), n, x)
        cowl = [R(f, g) for f, g in (((.09, .82), (0, .87), (0, .95), (.06, 1.02), (.3, 1.06), (.62, 1.0), (.80, .86)) if fine else ((0, .92), (.3, 1.05), (.8, .86)))]
        s.grid(np.array(cowl)[:, ::-1], lambda i, j: (METAL, 0) if fine and i < 3 else (WHITE, 3)); s.fan(R(.09 if fine else 0, .84), (30, 32, 36), 0, True)
        if fine:
            for a in range(18): t = a*2*np.pi/18; o = np.array([x, e['y']+.35*e['r'], e['z']+.085*e['l']]); d = lambda g, u: o+e['r']*g*np.array([np.sin(t+u), np.cos(t+u), 0]); s.tri(d(.22, 0), d(.80, .16), d(.80, -.02), (92, 96, 102))
            s.fan(R(.075, .24), LIGHT, 0, True, (x, e['y']+.35*e['r'], e['z']-.02*e['l']+.2))
            s.fan(R(.80, .86), DARK); s.grid(np.array([R(.76, .60), R(1.0, .44), R(1.0, .3), R(1.18, .06)])[:, ::-1], (120, 116, 112))
        else: s.fan(R(.8, .86), DARK, 0)
        f = e['x']/W; zz = e['z']; top = e['y']+e['r']*1.36; pw = .16*e['r']                                                                          # pylon
        a, b = np.array([x, top-.1, zz+.25*e['l']]), np.array([x, top-.35, zz+.95*e['l']]); c, d = np.array([x, y(f)-.05, z(f)+.4]), np.array([x, y(f)-.1, z(f)+ck*.75]); o = np.array([pw, 0, 0]); s.quad(a+o, c+o, d+o, b+o, LIGHT); s.quad(a-o, b-o, d-o, c-o, LIGHT); s.quad(a-o, c-o, c+o, a+o, LIGHT)
    # tail
    zf, cf, ct, hf = q['fin']; base = ax+r*.75; sw = hf*.86; surface(s, [foil(zf-1.6, cf+1.8, .62, 0, base-.6, fine, True), foil(zf, cf, .56, 0, base+.55, fine, True), foil(zf+sw, ct, .22, 0, base+hf, fine, True)], WHITE, 2, fine, False)
    zt, a, b, w, swt = q['tp']; ty = ax+r*.42; surface(s, [foil(zt, a, .42, ty, .5, fine), foil(zt+swt*.86, b, .16, ty+.75, w, fine)], LIGHT, 0, fine)
    gear(s, q, big, fine); return s
def gear(s, q, big, fine):
    zn, zm, x, rw = q['gear']; ax, r = q['ax'], q['r']; n = 12 if fine else 6
    s.tube((0, rw*.8, zn), (0, ax-r*.8, zn-.15), .11 if not big else .17, .13 if not big else .2, LIGHT, 6 if fine else 4, 0, False)
    for m in (-1, 1):
        if fine: s.wheel(m*.26*(1.4 if big else 1), zn, rw*.72, .22, n)
        s.tube((m*x, rw, zm), (m*x*.96, q['wy']-.1, zm-.2), .17 if not big else .28, .2 if not big else .34, LIGHT, 6 if fine else 4, 0, False)
        for dz in ((-.75, .75) if big else (0,)):
            for dx in (-.36, .36):
                if fine: s.wheel(m*x+dx*(1.5 if big else 1), zm+dz, rw, .32 if not big else .45, n)
            if not fine: s.box(m*x-.6, m*x+.6, 0, 2*rw, zm+dz-rw, zm+dz+rw, TYRE)
        if fine: s.quad(np.array([m*x*.72, q['wy']-.3, zm-.8]), np.array([m*x*.72, q['wy']-.3, zm+.7]), np.array([m*x*.72, 1.4*rw*2, zm+.6]), np.array([m*x*.72, 1.4*rw*2, zm-.7]), LIGHT); s.quad(np.array([m*x*.72, 1.4*rw*2, zm-.7]), np.array([m*x*.72, 1.4*rw*2, zm+.6]), np.array([m*x*.72, q['wy']-.3, zm+.7]), np.array([m*x*.72, q['wy']-.3, zm-.8]), LIGHT)
def propeller(s, x, y, z, R, blades, fine, turn=.3):
    s.tube((x, y, z+.28), (x, y, z-.30), .3*R/2, .04, LIGHT, 10 if fine else 5)
    for k in range(blades):
        t = turn+k*2*np.pi/blades; d = np.array([np.sin(t), np.cos(t), 0]); e = np.array([np.cos(t), -np.sin(t), .75])*.09*R/2*1.6; o = np.array([x, y, z]); a, b, c, f = o+d*R*.14-e*.8, o+d*R*.62-e*1.15, o+d*R-e*.5, o+d*R+e*.4; g, h = o+d*R*.62+e*1.15, o+d*R*.14+e*.8
        for P in ((a, b, g, h), (b, c, f, g)) if fine else ((a, c, f, h),): s.quad(*P, TYRE); s.quad(*P[::-1], TYRE)

def turboprop(fine):
    """High wing, long engine housings that hold the main wheels, T-tail: like a Dash 8."""
    s = Shape(); L, S, r, ax = 32.8, 28.4, 1.35, 2.42; at = body(s, L, r, ax, 18 if fine else 8, [0, .006, .02, .05, .09, .14, .3, .5, .66, .76, .86, .94, 1] if fine else [0, .02, .08, .14, .66, .85, 1], .14, .36, .6, .25)
    if fine:
        for f0, f1, t0, t1 in ((.038, .062, 4, 34), (.042, .070, 36, 66)): patch(s, at, L, f0, f1, t0, t1, GLASS, 4, .035)
        z = 6.4
        while z < 25.6: patch(s, at, L, z/L, (z+.3)/L, 66, 80, GLASS, 4, .02); z += .80
        frame(s, at, L, 4.7, .8, 60, 112); frame(s, at, L, 26.4, .8, 60, 110)
    else: patch(s, at, L, .19, .78, 66, 78, (92, 98, 106), 0, .03); patch(s, at, L, .035, .065, 4, 60, GLASS, 4, .06)
    wy = 3.78; W = S/2; surface(s, [foil(13.4, 2.95, .5, wy, 0, fine), foil(13.4, 2.95, .5, wy, 4.4, fine), foil(14.3, 1.45, .2, wy+.42, W, fine)], GREY, 0, fine); s.box(-1.1, 1.1, wy-.5, wy+.16, 12.6, 17.2, WHITE, 1)
    for m in (-1, 1):
        x = m*4.4; n = 12 if fine else 6; P = [ring(z, h, w, y, n, x) for z, h, w, y in ((10.5, .34, .34, 3.42), (11.1, .55, .52, 3.35), (12.6, .74, .60, 3.2), (15.5, .78, .62, 3.15), (17.8, .55, .48, 3.3), (19.6, .12, .12, 3.6))]; s.grid(np.array(P)[:, ::-1], WHITE, 3); s.fan(P[0], DARK, 0, True)
        propeller(s, x, 3.42, 10.35, 2.05, 6, fine, .25*m)
        s.tube((x, .5, 16.2), (x, 2.7, 15.7), .12, .16, LIGHT, 5, 0, False)
        for dx in (-.28, .28): s.wheel(x+dx, 16.2, .5, .26, 12 if fine else 6)
        if fine: s.wheel(m*.18, 2.9, .3, .16)
    s.tube((0, .3, 2.9), (0, 1.5, 2.8), .08, .1, LIGHT, 5, 0, False)
    surface(s, [foil(24.2, 6.8, .4, 0, 3.0, fine, True), foil(26.6, 4.3, .4, 0, 4.4, fine, True), foil(29.7, 2.9, .26, 0, 8.1, fine, True)], WHITE, 2, fine, False); surface(s, [foil(30.2, 2.4, .3, 8.15, 0, fine), foil(30.9, 1.4, .14, 8.2, 4.65, fine)], WHITE, 2, fine); return s
def bizjet(fine):
    s = Shape(); L, S, r, ax = 20.9, 19.6, 1.24, 1.95; at = body(s, L, r, ax, 16 if fine else 8, [0, .008, .03, .08, .14, .2, .4, .62, .75, .88, 1] if fine else [0, .03, .1, .2, .62, .85, 1], .2, .4, .5, .35)
    for f0, f1, t0, t1 in ((.085, .115, 5, 38), (.09, .125, 40, 68)): patch(s, at, L, f0, f1, t0, t1, GLASS, 4, .04)
    for z in np.arange(5.2, 12.8, 1.25 if fine else 2.5): patch(s, at, L, z/L, (z+.5)/L, 66, 86, GLASS, 4, .02)
    if fine: frame(s, at, L, 3.7, .9, 55, 120)
    surface(s, [foil(8.4, 4.9, .55, 1.2, 0, fine), foil(9.0, 3.8, .45, 1.25, 1.4, fine), foil(13.6, 1.2, .15, 1.75, S/2, fine)], LIGHT, 0, fine); surface(s, [foil(13.8, 1.1, .12, 1.75, S/2, fine), foil(14.7, .55, .08, 2.9, S/2+.5, fine)], WHITE, 2, fine)
    for m in (-1, 1):
        n = 12 if fine else 6; P = [ring(z, h, h, 2.45, n, m*2.05) for z, h in ((13.3, .52), (13.9, .64), (15.6, .62), (17.0, .42))]; s.grid(np.array(P)[:, ::-1], WHITE, 3); s.fan(P[0], DARK, 0, True); s.fan(P[-1], DARK); s.box(*sorted((m*1.0, m*1.6)), 2.3, 2.6, 14.0, 16.2, WHITE, 1); s.wheel(m*1.55, 11.9, .36, .5, 10 if fine else 6); s.box(m*1.55-.09, m*1.55+.09, .4, 1.25, 11.8, 12.0, LIGHT)
    s.wheel(0, 3.3, .24, .3, 10 if fine else 6); s.box(-.06, .06, .3, 1.1, 3.25, 3.4, LIGHT); surface(s, [foil(15.2, 4.6, .3, 0, 2.7, fine, True), foil(17.6, 2.6, .24, 0, 6.05, fine, True)], WHITE, 2, fine, False); surface(s, [foil(18.0, 2.2, .24, 6.1, 0, fine), foil(19.2, 1.0, .1, 6.1, 3.9, fine)], WHITE, 2, fine); return s
def light(fine):
    """Twin with a low wing and a T-tail: like a King Air."""
    s = Shape(); L, S, r, ax = 14.2, 17.7, .76, 1.62; at = body(s, L, r, ax, 14 if fine else 8, [0, .01, .05, .12, .2, .28, .45, .6, .75, .9, 1] if fine else [0, .05, .2, .28, .6, .85, 1], .27, .45, .4, .25)
    for f0, f1, t0, t1 in ((.20, .245, 5, 38), (.205, .26, 40, 72)): patch(s, at, L, f0, f1, t0, t1, GLASS, 4, .04)
    for z in np.arange(4.5, 8.8, .75): patch(s, at, L, z/L, (z+.36)/L, 62, 88, GLASS, 4, .02)
    surface(s, [foil(4.7, 2.5, .4, 1.15, 0, fine), foil(4.9, 2.2, .36, 1.25, 2.6, fine), foil(5.9, 1.05, .14, 1.9, S/2, fine)], WHITE, 1, fine)
    for m in (-1, 1):
        x = m*2.6; n = 10 if fine else 6; P = [ring(z, h, h*.85, 1.45, n, x) for z, h in ((3.0, .24), (3.4, .38), (5.0, .44), (6.6, .3), (7.6, .08))]; s.grid(np.array(P)[:, ::-1], WHITE, 3); propeller(s, x, 1.45, 2.9, 1.3, 4, fine, .4*m); s.wheel(x, 5.9, .3, .34, 10 if fine else 6); s.box(x-.05, x+.05, .3, 1.3, 5.85, 5.95, LIGHT)
    s.wheel(0, 1.7, .22, .16, 10 if fine else 6); s.box(-.05, .05, .25, 1.1, 1.65, 1.75, LIGHT); surface(s, [foil(10.2, 3.4, .24, 0, 1.9, fine, True), foil(12.0, 2.0, .2, 0, 4.2, fine, True)], WHITE, 2, fine, False); surface(s, [foil(12.4, 1.6, .18, 4.25, 0, fine), foil(13.1, .85, .1, 4.25, 2.8, fine)], WHITE, 2, fine); return s
def floatplane(fine):
    """High wing on struts, one propeller, two floats: like an Otter. Its water line is .35 m above y = 0."""
    s = Shape(); L, S, r, ax = 12.8, 17.7, .78, 2.35; at = body(s, L, r, ax, 14 if fine else 8, [0, .02, .06, .12, .24, .4, .55, .75, .9, 1] if fine else [0, .04, .12, .4, .55, .8, 1], .12, .62, .35, .1); propeller(s, 0, ax-.05, -.12, 1.35, 3, fine)
    for f0, f1, t0, t1 in ((.175, .215, 4, 42), (.18, .27, 44, 84)): patch(s, at, L, f0, f1, t0, t1, GLASS, 4, .05)
    for z in np.arange(4.0, 7.4, .85): patch(s, at, L, z/L, (z+.5)/L, 60, 92, GLASS, 4, .03)
    wy = ax+r+.08; surface(s, [foil(3.1, 1.95, .3, wy, 0, fine), foil(3.15, 1.9, .28, wy+.03, S*.3, fine), foil(3.3, 1.55, .16, wy+.28, S/2, fine)], WHITE, 1, fine); s.box(-.62, .62, wy-.35, wy+.02, 3.0, 5.4, WHITE, 1)
    for m in (-1, 1):
        s.tube((m*.62, ax-.55, 3.9), (m*S*.27, wy, 4.0), .06, .06, LIGHT, 5, 0, False); x = m*1.55
        P = [np.array([(x+w*a, y0+(h if b else 0), z) for a, b in ((-1, 1), (1, 1), (1, .0), (0, 0), (-1, .0))])-np.array([[0, 0, 0], [0, 0, 0], [0, -.18, 0], [0, .12, 0], [0, -.18, 0]]) for z, w, y0, h in ((-.2, .06, .55, .25), (.8, .36, .22, .52), (3.0, .42, .14, .62), (5.4, .42, .14, .62), (5.45, .40, .26, .5), (8.8, .22, .5, .22))]
        s.grid(np.array(P)[:, ::-1], METAL); s.fan(P[0], METAL, 0, True); s.fan(P[-1], METAL)
        for z0, z1 in ((1.6, 2.4), (4.7, 5.2)): s.tube((x, .72, z0), (m*.5, ax-.6, z1), .045, .045, LIGHT, 4, 0, False)
    for z in (1.6, 4.7): s.tube((-1.55, .74, z), (1.55, .74, z), .045, .045, LIGHT, 4, 0, False)
    surface(s, [foil(9.8, 2.6, .2, 0, ax+.3, fine, True), foil(11.2, 1.3, .14, 0, 4.7, fine, True)], WHITE, 2, fine, False); surface(s, [foil(10.6, 1.6, .16, ax+.45, 0, fine), foil(11.0, 1.0, .1, ax+.45, 3.2, fine)], WHITE, 2, fine); return s

# ------------ what stands about on an apron. z runs from the front (-) to the back
def wheels(s, x, zs, r=.32, w=.22):
    for z in zs:
        for m in (-1, 1): s.wheel(m*x, z, r, w, 8)
def tug():
    s = Shape(); s.box(-.7, .7, .3, .95, -1.35, 1.3, YEL); s.box(-.62, .62, .95, 1.0, -.2, 1.25, DARK); s.box(-.6, .6, .95, 1.9, -.12, -.06, GLASS, 4); s.box(-.62, .62, 1.88, 1.96, -.12, 1.0, WHITE)
    for m in (-1, 1): s.box(*sorted((m*.56, m*.62)), .95, 1.9, .92, 1.0, DARK)
    s.box(-.5, .5, .95, 1.35, .7, .85, DARK); wheels(s, .62, (-.9, .9)); s.box(-.45, .45, .55, .7, -1.38, -1.34, (255, 240, 200), 5); return s
def cart():
    s = Shape(); s.box(-.75, .75, .42, .52, -1.5, 1.5, METAL); s.box(-.75, .75, 1.75, 1.8, -1.5, 1.5, BLU); s.box(-.72, .72, .52, 1.3, -1.35, 1.35, (86, 74, 66)); s.box(-.6, .6, 1.3, 1.5, -.9, .7, (60, 66, 82))
    for x in (-.72, .72):
        for z in (-1.45, 0, 1.45): s.box(x-.03, x+.03, .5, 1.76, z-.03, z+.03, METAL)
    wheels(s, .6, (-1.05, 1.05), .22, .14); s.box(-.04, .04, .35, .41, -2.2, -1.5, DARK); return s
def loader():
    s = Shape(); s.box(-1, 1, .35, 1.0, -3.6, 3.4, WHITE); s.box(-.95, -.1, 1.0, 1.9, -2.9, -1.6, WHITE); s.box(-.97, -.08, 1.35, 1.8, -2.92, -1.9, GLASS, 4); a, b = 1.15, 2.9
    for x0, x1, c in ((.0, .9, DARK),): s.quad(*[np.array(p, float) for p in ((x0, b, -4.3), (x1, b, -4.3), (x1, a, 3.9), (x0, a, 3.9))][::-1], c); s.quad(*[np.array(p, float) for p in ((x0, b-.25, -4.3), (x1, b-.25, -4.3), (x1, a-.25, 3.9), (x0, a-.25, 3.9))], METAL); s.quad(*[np.array(p, float) for p in ((x1, b, -4.3), (x1, b-.25, -4.3), (x1, a-.25, 3.9), (x1, a, 3.9))][::-1], YEL); s.quad(*[np.array(p, float) for p in ((x0, b, -4.3), (x0, b-.25, -4.3), (x0, a-.25, 3.9), (x0, a, 3.9))], YEL)
    wheels(s, .85, (-2.3, 2.2)); return s
def catering():
    s = Shape(); s.box(-1.15, 1.15, .55, .85, -4.1, 3.9, DARK); s.box(-1.1, 1.1, .7, 2.5, -4.1, -2.3, WHITE); s.box(-1.02, 1.02, 1.55, 2.3, -4.14, -4.09, GLASS, 4); s.box(-1.12, 1.12, 1.55, 2.25, -3.7, -2.9, GLASS, 4); s.box(-1.2, 1.2, 1.3, 3.7, -2.1, 3.9, LIGHT); s.box(-1.21, 1.21, 1.5, 2.0, -2.11, 3.91, BLU)
    for z in (-1.4, 3.0):
        for m in (-1, 1): s.tube((m*.9, .8, z), (m*.9, 1.4, z+1.0 if z < 0 else z-1.0), .06, .06, METAL, 4)
    wheels(s, 1.0, (-3.1, 2.4), .48, .3); return s
def fueler():
    s = Shape(); s.box(-1.15, 1.15, .6, .95, -5.2, 5, DARK); s.box(-1.15, 1.15, .75, 2.7, -5.3, -3.4, WHITE); s.box(-1.05, 1.05, 1.6, 2.5, -5.34, -5.28, GLASS, 4); s.box(-1.17, 1.17, 1.6, 2.45, -4.9, -4.0, GLASS, 4); s.tube((0, 1.95, -3.1), (0, 1.95, 4.9), 1.12, 1.12, LIGHT, 14); s.box(-1.17, 1.17, .95, 1.5, -.2, 2.2, RED); wheels(s, 1.0, (-4.3, 2.4, 3.7), .5, .32); return s
def stairs():
    s = Shape(); s.box(-1, 1, .4, .8, -1.6, 3.4, WHITE); s.box(-.9, .9, .8, 1.9, 2.0, 3.4, WHITE); s.box(-.92, .92, 1.2, 1.8, 2.1, 3.0, GLASS, 4); n = 11
    for i in range(n): y, z = .55+i*.24, 2.6-i*.38; s.box(-.75, .75, y-.08, y, z-.4, z, METAL)
    y = .55+(n-1)*.24; s.box(-.9, .9, y-.15, y, -2.9, -1.4, METAL)
    for m in (-1, 1): a, b = np.array([m*.8, .55, 2.7]), np.array([m*.8, y, -1.4]); s.tube(a+[0, .95, 0], b+[0, .95, 0], .04, .04, YEL, 4); s.tube(b+[0, .95, 0], b+[0, .95, -1.5], .04, .04, YEL, 4); s.quad(a, a+[0, .7, 0], b+[0, .7, 0], b, LIGHT); s.quad(b, b+[0, .7, 0], a+[0, .7, 0], a, LIGHT); s.tube((m*.75, .5, -1.5), (m*.75, y, -1.5), .06, .06, METAL, 4)
    wheels(s, .85, (-1.1, 2.8)); return s
def pusher():
    s = Shape(); s.box(-1.4, 1.4, .35, 1.35, -3.6, 3.6, YEL); s.box(-1.1, .1, 1.35, 2.2, -1.2, .4, WHITE); s.box(-1.12, .12, 1.6, 2.1, -1.22, .1, GLASS, 4); wheels(s, 1.2, (-2.3, 2.3), .6, .45); s.box(-1.2, 1.2, .6, .9, -3.64, -3.59, DARK); return s
def pallet():
    s = Shape(); s.box(-1.35, 1.35, .32, .5, -1.8, 1.8, METAL); c = (188, 193, 197); s.box(-1.25, 1.25, .5, 1.95, -1.55, 1.55, c); s.box(-1.26, 1.26, .9, 1.0, -1.56, 1.56, GREY); wheels(s, 1.1, (-1.2, 1.2), .2, .14); return s
def van():
    s = Shape(); s.box(-.95, .95, .35, 1.1, -2.6, 2.6, WHITE); s.box(-.9, .9, 1.1, 2.0, -1.5, 2.55, WHITE); s.box(-.8, .8, 1.15, 1.85, -1.62, -1.45, GLASS, 4); s.box(-.93, .93, 1.2, 1.75, -1.3, -.4, GLASS, 4); s.box(-.3, .3, 2.0, 2.12, -.6, -.4, ORG, 5); wheels(s, .85, (-1.7, 1.7)); return s
def box_container():
    s = Shape(); s.box(-1.22, 1.22, .15, 2.6, -3.05, 3.05, (120, 128, 134)); s.box(-1.24, 1.24, .15, .35, -3.07, 3.07, DARK); s.box(-1.24, 1.24, 2.5, 2.62, -3.07, 3.07, DARK); return s
def bus():
    s = Shape(); s.box(-1.45, 1.45, .35, 3.0, -6.5, 6.5, WHITE); s.box(-1.47, 1.47, 1.3, 2.5, -6.2, 6.2, GLASS, 4); s.box(-1.35, 1.35, 1.2, 2.6, -6.54, -6.45, GLASS, 4); s.box(-1.47, 1.47, .5, .8, -6.5, 6.5, (30, 110, 120)); wheels(s, 1.25, (-4.2, 4.2), .48, .3); return s
def mast():
    """Floodlight mast, 1 m of model height = 1 share of its real height (scaled when drawn): head at y = 20."""
    s = Shape(); s.tube((0, 0, 0), (0, 20, 0), .32, .16, METAL, 8); s.box(-1.7, 1.7, 19.6, 19.8, -.25, .25, METAL)
    for x in (-1.3, -.45, .45, 1.3): s.box(x-.3, x+.3, 19.8, 20.35, -.45, -.2, METAL); s.box(x-.26, x+.26, 19.83, 20.32, -.48, -.44, (255, 246, 226), 5); s.box(x-.3, x+.3, 19.8, 20.35, .2, .45, METAL); s.box(x-.26, x+.26, 19.83, 20.32, .44, .48, (255, 246, 226), 5)
    return s
def windsock():
    s = Shape(); s.tube((0, 0, 0), (0, 6, 0), .09, .06, WHITE, 6); P = []
    for i in range(6): P.append(ring(.1+i*.62, .5-.055*i, .5-.055*i, 5.8-.05*i*i, 10))
    s.grid(np.array(P)[:, ::-1], lambda i, j: ((ORG if i % 2 == 0 else WHITE), 0)); s.grid(np.array(P), lambda i, j: ((ORG if i % 2 == 0 else WHITE), 0), inside=True); return s

PLANES = {'narrow': lambda f: jetliner('narrow', f), 'wide': lambda f: jetliner('wide', f), 'prop': turboprop, 'jet': bizjet, 'light': light, 'float': floatplane}
GEAR = dict(tug=tug, cart=cart, loader=loader, catering=catering, fueler=fueler, stairs=stairs, pusher=pusher, pallet=pallet, van=van, container=box_container, bus=bus, mast=mast, windsock=windsock)
LENGTH = {'narrow': 37.6, 'wide': 62.8, 'prop': 32.8, 'jet': 20.9, 'light': 14.2, 'float': 12.8}
NAMES = [*PLANES, *GEAR]
def write():
    lin = lambda c: np.round(255*(c/255.)**2.2); buf, views, acc, meshes, nodes = bytearray(), [], [], [], []
    def add(a, kind, norm=False):
        a = np.ascontiguousarray(a)
        while len(buf) % 4: buf.append(0)
        v = {'buffer': 0, 'byteOffset': len(buf), 'byteLength': a.nbytes};
        if kind != 'SCALAR': v['byteStride'] = a.itemsize*a.shape[1]
        views.append(v); buf.extend(a.tobytes()); acc.append({'bufferView': len(views)-1, 'componentType': {'f4': 5126, 'u1': 5121, 'i1': 5120, 'u2': 5123}[a.dtype.str[1:]], 'count': len(a), 'type': kind, **({'normalized': True} if norm else {}), **({'min': a.min(0).tolist(), 'max': a.max(0).tolist()} if a.dtype.str[1:] == 'f4' else {})}); return len(acc)-1
    for name, s in [*[(f'{k}_{l}', f(l == 'near')) for k, f in PLANES.items() for l in ('near', 'far')], *[(k, f()) for k, f in GEAR.items()]]:
        P, N, C, I = s.arrays()
        if name.split('_')[0] in LENGTH: P[:, 2] -= LENGTH[name.split('_')[0]]/2                   # aircraft turn about their middle
        col = np.c_[lin(C[:, :3].astype(float)), C[:, 3]].astype('u1'); at = {'POSITION': add(P, 'VEC3'), 'NORMAL': add(np.c_[N, np.zeros(len(N), 'i1')][:, :4], 'VEC4', True), 'COLOR_0': add(col, 'VEC4', True)}; acc[at['NORMAL']]['type'] = 'VEC3'
        nodes.append({'name': name, 'mesh': len(meshes)}); meshes.append({'name': name, 'primitives': [{'attributes': at, 'indices': add(I.astype('u2'), 'SCALAR')}]}); print(name, len(I)//3, end='; ')
    j = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes, 'buffers': [{'byteLength': len(buf)}], 'bufferViews': views, 'accessors': acc}
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' '*(-len(js) % 4); buf.extend(b'\0'*(-len(buf) % 4)); f = OUT/'planes/models.glb'; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(struct.pack('<III', 0x46546C67, 2, 28+len(js)+len(buf))+struct.pack('<II', len(js), 0x4E4F534A)+js+struct.pack('<II', len(buf), 0x004E4942)+bytes(buf)); print(f.stat().st_size//1024, 'KB')
if __name__ == '__main__': write()
