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
R = (np.roll(R, 1, 1)+2*R+np.roll(R, -1, 1))/4; R[0] = R[1]*1.15; R[-1] *= .55; R = np.clip(R*(1+rng.uniform(-.09, .09, R.shape)), .5, 5.6)
a = (np.arange(NA)+.5)*2*np.pi/NA
rings = [[np.array([E+R[i, j]*np.cos(a[j]), N+R[i, j]*np.sin(a[j]), h+rng.uniform(-.3, .3)]) for j in range(NA)] for i, h in enumerate(Z)]
ROCK = [(72, 68, 62), (88, 82, 72), (60, 58, 56), (102, 94, 80), (80, 76, 70)]; MOSS = [(84, 92, 46), (104, 104, 58), (66, 80, 40)]; TIDE = (46, 42, 36)
def col(i, j):
    if Z[i] < .8: return TIDE
    if i >= len(Z)-3 or rng.random() < .07: return MOSS[rng.integers(3)]
    return ROCK[(j*3+i//3+rng.integers(2)) % 5]
loft(M, rings, None, 'rock', False, True, cols=col)
for _ in range(34):                                                       # boulders at the foot and ledges up the sides
    i = int(rng.integers(1, len(Z)-1)) if _ % 2 else 1; j = int(rng.integers(NA)); q = rings[i][j]; r = rng.uniform(.3, .9)
    ball(M, q+(0, 0, rng.uniform(-.3, .3)), r, r*.8, r*.7, ROCK[rng.integers(5)], 'rock', rng.uniform(0, 360), 6, 3, .25, _)
    if _ % 4 == 1 and Z[i] > 5: ball(M, q+(0, 0, r*.6), r*.7, r*.7, r*.45, MOSS[rng.integers(3)], 'leaf', 0, 6, 3, .3, _)
# the fir: a short leaning trunk and ragged tiers of boughs
t = k & (p.z > 15.5); tx, ty = (float(np.median(p.x[t])), float(np.median(p.y[t]))) if t.sum() else (E, N)
M.tube((tx, ty, TREE-.6), (tx+.2, ty, TIP-.4), .3, .06, (80, 62, 46), 'rock', 6)
GREEN = [(38, 68, 40), (48, 82, 44), (32, 58, 36)]
for h, r in ((15.3, 2.2), (16.2, 2.7), (16.9, 2.3), (17.6, 1.6), (18.2, 1.0)):
    q = ring((tx+rng.uniform(-.3, .3), ty+rng.uniform(-.3, .3), h), r, r, rng.uniform(0, 360), 11)
    c = np.mean(q, 0); q = [c+(s-c)*(1 if i % 2 else .55)+(0, 0, rng.uniform(-.3, .2)) for i, s in enumerate(q)]
    for i in range(11):
        M.tri(q[i], q[(i+1) % 11], c+(0, 0, .95), GREEN[i % 3], 'leaf', q[i]-c+(0, 0, 1))
        M.tri(q[i], q[(i+1) % 11], c+(0, 0, .15), (26, 46, 30), 'leaf', (0, 0, -1))
M.tube((tx+.2, ty, TIP-.7), (tx+.2, ty, TIP), .28, .02, GREEN[0], 'leaf', 6)
for s, h in ((1.6, 14.7), (-1.3, 14.5), (.6, 14.9)):                       # shrubs on the crown of the rock
    ball(M, (tx+s, ty-s*.5, h), .9, .8, .7, GREEN[1], 'leaf', 0, 7, 3, .35, int(h*10))
save(M, 'siwash-rock', 'Siwash Rock', E, N, 20)
