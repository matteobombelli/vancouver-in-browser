"""The PNE grounds at Hastings Park: the Pacific Coliseum's white drum, Playland's wooden coaster (1958) on its white timber trestle, the two steel
coasters and the tall tower rides. usage: python landmarks/pne/build.py
From the 2022 scan: drum 57 m in radius about (496893, 5459241.5), eaves 55.5 m, roof 60 to 61 m, annex 42 m; towers 104, 94 and 82 m. The coaster
tracks follow the mapped lines with their heights read from the scan along them (every 2 m), so the layout and hills are the real ones; the trestle
bents, braces, ride details and colours are invented."""
import sys, pathlib, numpy as np, shapely
from scipy.ndimage import median_filter, gaussian_filter1d
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'city-hall'))
from l6 import Build, Frame, outline, UP, WORK
import geopandas as gpd
from pipeline.common.scan import read

M = Build(497200, 5459050, ('white', .75, 0, (.06, .06, .055)), ('roof', .6, 0, None), ('glass', .15, .35, None), ('lit', .6, 0, (.9, .7, .4)), ('steel', .45, .4, None),
          ('bulb', .5, 0, (2.2, 1.7, .8)), ('neon', .5, 0, (.2, .6, 1.8)), ('pink', .5, 0, (1.8, .2, .5)))
WHITE, CREAM, ROOF, GL, TIMBER = (232, 230, 222), (214, 210, 198), (196, 198, 196), (60, 78, 92), (234, 232, 224)

# ---------------- Pacific Coliseum
C, R = np.array((496893.0, 5459241.5)), 57.3
g = min(M.gz(C+R*np.array((np.cos(a), np.sin(a)))) for a in np.linspace(0, 6.3, 24))-.4
M.revolve(C, [(R-1.2, g), (R-1.2, 42.0), (R-1.2, 45.0, GL, 'glass'), (R+.4, 45.0), (R+.4, 46.0), (R-1.0, 46.0), (R-1.0, 55.0), (R, 55.0), (R, 55.8)], WHITE, 'white', seg=72)
M.revolve(C, [(R, 55.8), (50.6, 57.6), (50.6, 60.2), (49.8, 60.4)], CREAM, 'white', seg=72)
M.revolve(C, [(49.8, 60.3), (30, 61.0), (8, 61.3), (.1, 61.4)], ROOF, 'roof', seg=72)
M.revolve(C, [(8, 61.3), (8, 62.0), (.1, 62.3)], CREAM, 'white', seg=24)
for k in range(56):                                                     # the slim fins round the drum
    a = k*2*np.pi/56; d = np.array((np.cos(a), np.sin(a))); s = np.array((-d[1], d[0]))*.45; p = C+d*(R-.4)
    M.box(Frame(*p, np.degrees(a)), -.6, .7, -.4, .4, 46.0, 55.6, WHITE, 'white')
    b = C+d*50.6
    M.tube((*(C+d*(R-.2)), 55.9), (*b, 57.8), .18, .18, WHITE, 'white', 3)
    if k % 2 == 0:
        q = C+d*(R-1.14)
        M.quad((*(q-s*2.5), 42.3), (*(q+s*2.5), 42.3), (*(q+s*2.5), 44.7), (*(q-s*2.5), 44.7), (232, 205, 150), 'lit', (*d, 0))
# the low annex on the south side
poly = outline('3629f137')[0][1].difference(shapely.Point(*C).buffer(R-1.5, 24))
for part in shapely.get_parts(poly):
    if part.area < 100: continue
    ring = [np.array(p) for p in shapely.geometry.polygon.orient(part.simplify(1.2)).exterior.coords[:-1]]
    M.walls(ring, min(M.gz(p) for p in ring)-.4, 42.0, [(38.4, 40.8)], CREAM, GL, bay=7, roof=ROOF, pier=3.0, m='white', lit=.3)

# ---------------- coasters
S = read((497270, 5458700, 497500, 5459080))
lines = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet')
def track(*ids, step=2.5):
    """Points along the mapped lines `ids` (joined in that order) with the height of the highest thing the scan sees there."""
    out = []
    for i in ids:
        L = lines[lines.id.str.startswith(i)].geometry.iloc[0]; s = np.arange(0, L.length, step)
        P = np.array([L.interpolate(t).coords[0] for t in s]); z = []
        for x, y in P:
            m = (np.abs(S.x-x) < 1) & (np.abs(S.y-y) < 1); z.append(np.percentile(S.z[m], 92) if m.sum() else np.nan)
        z = np.array(z); z[np.isnan(z)] = np.nanmedian(z); z = gaussian_filter1d(median_filter(z, 5), .8)
        out += [(x, y, max(h, M.gz((x, y))+1.2)) for (x, y), h in zip(P, z)]
    return np.array(out)

def flat(a, b, w, side, col, m='white'):
    """A thin member as a flat strip seen from both sides, w wide, facing +-side."""
    a, b = np.array(a, float), np.array(b, float); t = np.cross(b-a, side); l = np.linalg.norm(t)
    if l < 1e-6: return
    t *= w/2/l
    for o in (side, -side): M.quad(a-t, a+t, b+t, b-t, col, m, o)

def normals(P):
    d = np.gradient(P[:, :2], axis=0); d /= np.linalg.norm(d, axis=1)[:, None]+1e-9
    return np.c_[-d[:, 1], d[:, 0], np.zeros(len(d))]

# the wooden one: deck, two white fascias, a handrail on one side, and a bent under every point
P = track('e38b9b95'); N = normals(P); HW = .75
floor = np.array([M.gz(p) for p in P])-.2
for i in range(len(P)-1):
    a, b, na, nb = P[i], P[i+1], N[i]*HW, N[i+1]*HW; dz = np.array((0, 0, .55))
    M.quad(a-na, b-nb, b+nb, a+na, (120, 104, 88), 'white', UP)
    M.quad(a-na-dz, b-nb-dz, b+nb-dz, a+na-dz, (168, 160, 148), 'white', (0, 0, -1))
    for s in (-1, 1): M.quad(a+na*s-dz, b+nb*s-dz, b+nb*s+(0, 0, .12), a+na*s+(0, 0, .12), TIMBER, 'white', N[i]*s)
    flat(a+na+(0, 0, 1.15), b+nb+(0, 0, 1.15), .14, N[i], TIMBER)
    if i % 2 == 0: flat(a+na, a+na+(0, 0, 1.15), .1, N[i], TIMBER)
for i in range(len(P)):
    p, n = P[i], N[i]; t = np.array((n[1], -n[0], 0)); top = p[2]-.55; base = floor[i]; h = top-base
    if h < .6: continue
    splay = min(2.2, h*.12)
    feet = [np.r_[(p+n*s*(HW+splay))[:2], base] for s in (-1, 1)]; heads = [np.r_[(p+n*s*HW)[:2], top] for s in (-1, 1)]
    for f, q in zip(feet, heads): flat(f, q, .26, t, TIMBER)
    lv = max(1, int(np.ceil(h/5.5))); at = lambda s, k: feet[s]+(heads[s]-feet[s])*k/lv
    for k in range(lv):
        flat(at(0, k+1), at(1, k+1), .18, t, TIMBER)
        if (i+k) % 2 == 0: flat(at(0, k), at(1, k+1), .12, t, TIMBER)
        else: flat(at(1, k), at(0, k+1), .12, t, TIMBER)
    if i+1 < len(P) and floor[i+1] < P[i+1][2]-2:                              # ties along the structure to the next bent
        q, m = P[i+1], N[i+1]; h2 = q[2]-.55-floor[i+1]
        for s in (-1, 1):
            f2 = np.r_[(q+m*s*(HW+min(2.2, h2*.12)))[:2], floor[i+1]]; q2 = np.r_[(q+m*s*HW)[:2], q[2]-.55]; j = (s+1)//2
            for k in range(1, int(h/5.5)+1):
                u = min(1, k*5.5/h); u2 = min(1, k*5.5/max(h2, .1))
                flat(feet[j]+(heads[j]-feet[j])*u, f2+(q2-f2)*u2, .14, n, TIMBER)
            if i % 3 == 0 and h > 5: flat(feet[j], q2, .1, n, TIMBER)
    if i % 2 == 0:                                                              # the bulbs along the track at night
        for s in (-1, 1):
            o = p+n*s*(HW+.05)+(0, 0, .2)
            M.quad(o-t*.3, o+t*.3, o+t*.3+(0, 0, .45), o-t*.3+(0, 0, .45), (255, 226, 150), 'bulb', n*s)

# the steel ones: a tube of track on posts
for ids, col in ((('2246dc41', '4bfa2aca', 'bb51effd', 'c3286f36'), (196, 122, 44)), (('8af9cbd4', 'b29be407', '3731e84f', 'e4bf395c', 'f1f598f8'), (52, 112, 188))):
    for i in ids:
        if not lines.id.str.startswith(i).any(): continue
        P = track(i, step=3.0)
        if len(P) < 2: continue
        for k, (a, b) in enumerate(zip(P, P[1:])):
            M.tube(a, b, .34, .34, col, 'steel', 4)
            if k % 3 == 0:
                z = M.gz(a)-.2
                if a[2]-z > 1.5: M.tube((*a[:2], z), (*a[:2], a[2]-.2), .2, .16, (190, 194, 198), 'steel', 4)

# ---------------- the tower rides
def mast(x, y, top, w, col, trim, m, seats):
    g = M.gz((x, y))-.3; f = Frame(x, y, 20); C4 = [(-w, -w), (w, -w), (w, w), (-w, w)]; h = 3.2
    for u, v in C4: M.tube(f(u, v, g), f(u, v, top-2), .16, .16, col, 'steel', 4)
    for k, z in enumerate(np.arange(g, top-2-h, h)):
        for i in range(4):
            (u0, v0), (u1, v1) = C4[i], C4[(i+1) % 4]
            a, b = (f(u0, v0, z), f(u1, v1, z+h)) if k % 2 else (f(u1, v1, z), f(u0, v0, z+h))
            M.tube(a, b, .07, .07, col, 'steel', 3)
    for i in range(4):                                                  # a line of light up each corner
        u, v = C4[i]; M.tube(f(u*1.14, v*1.14, g+6), f(u*1.14, v*1.14, top-2), .07, .07, trim, m, 3)
    M.revolve((x, y), [(w*1.2, top-2.4), (w*1.7, top-1.6), (w*1.7, top-.6), (w*.7, top)], trim, 'steel', seg=12)
    M.revolve((x, y), [(w*1.75, top-1.3), (w*1.75, top-.9)], (255, 226, 150), 'bulb', seg=12)
    M.revolve((x, y), [(.1, top-.1), (.05, top+1.0)], col, 'steel', seg=5)
    M.revolve((x, y), [(w*1.3, g+4.2), (seats, g+4.6), (seats, g+5.4), (w*1.3, g+5.8)], trim, 'steel', seg=12)   # the carriage, waiting
    M.revolve((x, y), [(seats+1.6, g), (seats+1.6, g+.6), (.1, g+.6)], (150, 148, 140), 'white', seg=20)
    for a in np.arange(12)*np.pi/6:
        p = np.array((x, y))+seats*np.array((np.cos(a), np.sin(a)))
        M.box(Frame(*p, np.degrees(a)), -.3, .3, -.35, .35, g+3.3, g+4.6, (60, 64, 72), 'steel')

mast(497296, 5458903, 104.0, 1.6, (224, 224, 228), (214, 58, 52), 'pink', 5.0)      # AtmosFEAR
mast(497293, 5458840, 93.6, 2.2, (232, 232, 236), (48, 98, 186), 'neon', 4.2)       # Hellevator
x, y, top = 497378, 5458985, 82.3; g = M.gz((x, y))-.3; hub = np.array((x, y, g+24))  # the big swinging arm
for s in (-1, 1):
    for t in (-1, 1): M.tube((x+s*9, y+t*4, g), hub+(0, t*1.4, 0), .45, .35, (222, 184, 44), 'steel', 4)
M.tube(hub+(0, -2, 0), hub+(0, 2, 0), .8, .8, (196, 60, 48), 'steel', 8, cap=True)
M.tube(hub, (x, y, top), .55, .4, (196, 60, 48), 'steel', 4, cap=True); M.tube(hub, (x, y, g+4), .6, .5, (196, 60, 48), 'steel', 4)
M.box(Frame(x, y, 0), -3.2, 3.2, -1.1, 1.1, g+3, g+4.4, (48, 98, 186), 'steel')

M.save('pne', 'Pacific Coliseum and Playland', 750, [i for i, _ in outline('3629f137')])
