"""Siwash Rock (Slhx̱i7lsh): the basalt stack standing off the seawall, with the small Douglas fir on top. Its shape is read straight from the scan's points.
usage: python landmarks/siwash-rock/build.py"""
import pathlib, sys, numpy as np, shapely
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions'))
from shapes import *
from pipeline.common.scan import read

M = Mesh(('rock', .95, 0, None), ('leaf', .9, 0, None))
E, N = 488659.2, 5461791.4; TREE = 14.6; TIP = 19.0; rng = np.random.default_rng(5)
p = read((E-7, N-7, E+7, N+7)); k = (p.classification != 9) & (np.hypot(p.x-E, p.y-N) < 6.5)
x, y, z = p.x[k]-E, p.y[k]-N, p.z[k]; NA = 16; sec = ((np.arctan2(y, x) % (2*np.pi))/(2*np.pi)*NA).astype(int) % NA
Z = np.array([-1.5, .3, 1.7, 3.2, 4.7, 6.2, 7.7, 9.2, 10.6, 12.0, 13.3, 14.4, 15.0])
R = np.full((len(Z), NA), np.nan); d = np.hypot(x, y)
for i, h in enumerate(Z):
    band = np.abs(z-h) < 1.1
    for j in range(NA):
        q = d[band & np.isin(sec, [(j-1) % NA, j, (j+1) % NA])]
        if len(q) > 3: R[i, j] = np.percentile(q, 92)
good = ~np.isnan(R)
for j in range(NA): R[:, j] = np.interp(Z, Z[good[:, j]], R[good[:, j], j])
R = (np.roll(R, 1, 1)+2*R+np.roll(R, -1, 1))/4; R[0] = R[1]*1.12; R[-1] *= .5; R = np.clip(R, .5, 5.6)
# the scanned outline, drawn at 30 cm: steep ribs, ledges and cracks are noise on top of it
from scipy.interpolate import PchipInterpolator, CubicSpline
FA, H = 72, np.r_[np.arange(-1.5, 13.6, .33), 13.9, 14.2, 14.5, 14.75, 14.95]; a = np.arange(FA)*2*np.pi/FA
S = CubicSpline((np.arange(NA+1)+.5)*2*np.pi/NA, np.c_[R, R[:, :1]], axis=1, bc_type='periodic')(a, extrapolate='periodic'); S = PchipInterpolator(Z, S, axis=0)(H)
G = rng.uniform(-1, 1, (24, 24, 24))
def noise(p):
    i = np.floor(p).astype(int); f = p-i; f = f*f*(3-2*f); v = 0
    for c in np.ndindex(2, 2, 2): v = v+np.prod(np.where(c, f, 1-f), -1)*G[tuple(((i+c) % 24).T)].T
    return v
P = np.stack([S*np.cos(a), S*np.sin(a), np.repeat(H[:, None], FA, 1)], -1); q = lambda sx, sz, o: noise(P.reshape(-1, 3)/(sx, sx, sz)+o).reshape(S.shape)
rib = .42*(.5-np.abs(q(1.5, 6., 3)))+.22*(.4-np.abs(q(.7, 2.6, 9))); ledge = .20*q(3., .8, 5)+.13*q(.55, .5, 14); fade = np.clip((14.6-H)/2, .25, 1)[:, None]
r = np.maximum(S+(rib+ledge)*fade, .35); P[..., 0], P[..., 1] = r*np.cos(a), r*np.sin(a); P[..., 2] += .18*q(1.1, 1.1, 20)*fade
tone, damp = q(2.2, 3.5, 31), q(1.3, .9, 40); P += (E, N, 0)
ROCK, DARK, WARM, MOSS, TIDE = (np.array(c, float) for c in ((92, 89, 84), (66, 64, 62), (106, 98, 85), (88, 98, 52), (50, 47, 42)))
def paint(i, j, up):
    c = ROCK+(WARM-ROCK)*np.clip(tone[i, j]*1.6, 0, 1)+(DARK-ROCK)*np.clip(-tone[i, j]*1.6, 0, 1)
    c = c+(MOSS-c)*np.clip((up-.25)*1.6+damp[i, j]*.7+(H[i]-9)*.05, 0, .9)*np.clip((H[i]-2.2)/1.5, 0, 1)
    return tuple(c+(TIDE-c)*np.clip((1.5-H[i])/.9+damp[i, j]*.4, 0, 1))
def skin(P, paint):
    U, V = np.gradient(P, axis=0), np.roll(P, -1, 1)-np.roll(P, 1, 1); W = np.cross(V, U); W /= np.maximum(np.linalg.norm(W, axis=-1), 1e-9)[..., None]
    for i in range(len(P)-1):
        for j in range(P.shape[1]):
            k = (j+1) % P.shape[1]; A, B, C, D = (i, j), (i, k), (i+1, k), (i+1, j)
            for t in ((A, B, C), (A, C, D)) if (i+j) % 2 else ((A, B, D), (B, C, D)):
                a_, b_, c_ = (P[x] for x in t)
                if np.linalg.norm(np.cross(b_-a_, c_-a_)) > 1e-7: M.T[0].append((a_, b_, c_, np.array([W[x] for x in t]), [paint(*x, W[x][2]) for x in t]))
skin(P, paint); c = P[-1].mean(0)+(0, 0, .1)
for j in range(FA): M.tri(P[-1, j], P[-1, (j+1) % FA], c, tuple(MOSS), 'rock', (0, 0, 1))
for b in range(16):                                                      # fallen blocks round the foot, half in the water
    t, s = rng.uniform(0, 2*np.pi), rng.uniform(.35, 1.); m = np.array([E, N, 0])+np.r_[(np.interp(t, a, r[7], period=2*np.pi)+s*rng.uniform(.1, 1.1))*np.array((np.cos(t), np.sin(t))), rng.uniform(-.2, .25)]
    U, V = np.linspace(-np.pi/2, np.pi/2, 9)[:, None], np.arange(14)*2*np.pi/14; K = np.stack([np.cos(U)*np.cos(V), np.cos(U)*np.sin(V), np.sin(U)*np.ones(14)], -1)
    K = np.sign(K)*np.abs(K)**.75; K *= (1+.3*noise(K.reshape(-1, 3)*1.3+b*3.3).reshape(K.shape[:2]))[..., None]*s*(1, rng.uniform(.6, 1), rng.uniform(.5, .8)); w = rng.uniform(0, np.pi); K = K@np.array([[np.cos(w), np.sin(w), 0], [-np.sin(w), np.cos(w), 0], [0, 0, 1]])
    skin(K+m, lambda i, j, up: tuple(TIDE*(1.05+.35*max(up, 0))))
# the fir: a short leaning trunk and ragged tiers of boughs
t = k & (p.z > 15.5); tx, ty = (float(np.median(p.x[t])), float(np.median(p.y[t]))) if t.sum() else (E, N)
M.tube((tx, ty, TREE-.6), (tx+.2, ty, TIP-.4), .3, .06, (80, 62, 46), 'rock', 6)
GREEN = [(38, 66, 40), (46, 78, 44), (30, 54, 36)]
def bough(o, t, l, droop, g):                                            # a flat spray of needles, wider in the middle, with a darker underside
    d, w = np.array([np.cos(t), np.sin(t), 0]), np.array([-np.sin(t), np.cos(t), 0])*l*.3; m, e = o+d*l*.55-(0, 0, droop*.3), o+d*l-(0, 0, droop)
    for A, B, C in ((o, m+w, m-(0, 0, .05)), (o, m-(0, 0, .05), m-w), (m+w, e, m-(0, 0, .05)), (m-(0, 0, .05), e, m-w)): M.tri(A, B, C, g, 'leaf', (0, 0, 1)); M.tri(A, B, C, tuple(.8*np.array(g)), 'leaf', (0, 0, -1))
for n in range(120):
    f = (n+.5)/120; h = 15.1+(TIP-15.3)*f; l = (2.5*(1-f)**.8+.25)*rng.uniform(.6, 1.1)*(1 if h > 15.8 else .6)
    bough(np.array([tx+.2*(h-TREE)/(TIP-TREE), ty, h]), n*2.4+rng.uniform(-.3, .3), l, l*rng.uniform(.05, .3), GREEN[n % 3])
M.tube((tx+.2, ty, TIP-.5), (tx+.2, ty, TIP), .1, .01, GREEN[0], 'leaf', 5)
for s, h in ((1.4, 14.8), (-1.2, 14.6), (.5, 15.0)):                      # salal on the crown of the rock
    for n in range(26): t = n*2.4; u = (n % 5+1)/5; bough(np.array([tx+s+.35*u*np.cos(t), ty-s*.5+.35*u*np.sin(t), h+.35-.3*u]), t, .45, .1, ((62, 92, 44), (50, 80, 42), (74, 100, 50))[n % 3])
save(M, 'siwash-rock', 'Siwash Rock', E, N, 20)
