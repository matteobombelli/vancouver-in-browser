"""Who waits for a train or for the SeaBus, for pipeline/life/rides.py. Real: the platforms and floats as they are drawn. Invented: who stands where and what they do. The page draws them with the people's own code (layers-lib/life/rides/folk.ts).
folk(T, D) -> edge i4 (n, 5): x, height, z in cm, first of its spots, rhythm (a number in LINES); spot i2 (m, 5): x, z from the edge and height from it in cm, yaw as three's rotation.y in 1/100 radian, act (ACT; + 8 = no clear way from here to the doors: stays). Those of an edge come in the order in which they fill it"""
import numpy as np, shapely
from scipy.ndimage import maximum_filter, minimum_filter1d
from pipeline.life.rides_cast import Drawn, world
from pipeline.life.rides_rail import platforms
ACT = ['stand', 'phone', 'talk', 'listen', 'read', 'drink']          # as in folk.ts
LINES = ['kg', 'mi', 'br', 'w', 'seabus']; LINE = dict(ea=0, eb=0, ec=0, ed=0, ma=1, mb=1, ca=2, cb=2, cc=2, cd=2, w=3)
BUSY = ('Waterfront', 'Commercial', 'Metrotown', 'Main Street', 'Stadium', 'Lougheed', 'Brentwood', 'New Westminster', 'Joyce', 'Bridgeport', 'Production Way', 'Brighouse')
FLOATS = [((492082, 5459394), 59, (-9, 5), (12.5, 24), 2.8), ((493878, 5461865), 212, (-46, 0), (-26, -9), 3.1)]          # SeaBus: where the boat's middle lies, the way out, the open deck beside it: along, across, height
def ground(D, x, z, y, off=.35):
    """What is drawn within `off` of the height y under each point, and whether 2 m over it are free."""
    q, t, h = D.pairs(x, z); f = np.full(len(x), np.nan); k = np.abs(h-y[q]) < off; np.fmax.at(f, q[k], h[k]); free = np.isfinite(f); free[q[(h > f[q]+.12) & (h < f[q]+2.05)]] = False; return f, free
def folk(T, D, say=print):
    E, S, near = [], [], []; rng = np.random.default_rng(11); taken = np.zeros((1, 2)); yaw = lambda a: np.arctan2(-a[0], -a[1])
    def edge(name, p, y, n, line, toward, along, good, step, doors=False):
        """p: a net of places (map; rows along the platform, the first column at its edge), y: the floor there, good: where they rather stand; toward: the way they look, along: the way of the rows. -> how many found a place"""
        nonlocal taken
        w = world(p.reshape(-1, 2)); f, free = ground(D, w[:, 0], w[:, 1], np.broadcast_to(y, p.shape[:2]).ravel()); f, free = f.reshape(p.shape[:2]), free.reshape(p.shape[:2]); free = ~maximum_filter(~free, 3, mode='constant', cval=0)
        lane = minimum_filter1d(free[:, 1], 2*round(4/step)+1, mode='constant', cval=False) if doors else np.zeros(len(p), bool); way = np.logical_and.accumulate(np.c_[np.ones(len(p), bool), free[:, 1:]], 1) & lane[:, None]          # straight to the edge, along it to a door
        if doors: free[:, :2] = False
        if free.any(1).sum()*step < (16 if doors else 8): return say(f'    {name}: nothing drawn to stand on')
        mid = p[len(p)//2, 0]; o = world(mid[None])[0]; base = float(np.nanmedian(f[free])); got = []; I = np.argwhere(free); I = I[np.argsort(-(rng.random(len(I))+.5*good[tuple(I.T)]+.6*way[tuple(I.T)]), kind='stable')]; pair = round(.8/step)
        for i, j in I:
            if len(got) >= n: break
            q = p[i, j]
            if np.hypot(*(taken-q).T).min() < 1.3: continue
            c = rng.normal(0, .5); face = toward[i]*np.cos(c)+along[i]*np.sin(c); two = [k for k in (i+pair, i-pair) if 0 <= k < len(p) and free[k, j]]
            if two and rng.random() < .28 and len(got) < n-1: r = p[two[0], j]; new = [(q, f[i, j], yaw(r-q), 2+8*(not way[i, j])), (r, f[two[0], j], yaw(q-r), 3+8*(not way[two[0], j]))]
            else: new = [(q, f[i, j], yaw(face), int(rng.choice([0, 1, 1, 1, 0, 4, 5]))+8*(not way[i, j]))]
            got += new; taken = np.r_[taken, [g[0] for g in new]]
        E.append((round(o[0]*100), round(base*100), round(o[1]*100), len(S), line)); S.extend((*np.round((world(q[None])[0]-o)*100).astype(int), round((h-base)*100), round(float(a)*100), b) for q, h, a, b in got); say(f'    {name}: {len(got)} wait, {sum(g[3] < 8 for g in got)} with a clear way to the doors')
    L_ = platforms(T, D); open_ = lambda c, s: np.interp(s, c.d, np.asarray(c.deep, float)) < .5; spot = lambda c, s: shapely.Point(np.interp(s, c.d, c.p[:, 0]), np.interp(s, c.d, c.p[:, 1]))
    D = Drawn(shapely.union_all([spot(T[k], s).buffer(60) for k, L in L_.items() for _, s, _ in L if open_(T[k], s)]+[shapely.Point(p).buffer(60) for p, *_ in FLOATS]), ['landmarks', 'bridges', 'streets', 'terrain', 'buildings', 'shoreworks'])
    for k, L in L_.items():
        c = T[k]; at = lambda u: np.c_[np.interp(u, c.d, c.p[:, 0]), np.interp(u, c.d, c.p[:, 1])]
        for name, s, side in L:
            if not open_(c, s): continue
            u = np.arange(max(s-48, 2), min(s+48, c.d[-1]-2), .4); t = at(u+1)-at(u-1); t /= np.hypot(*t.T)[:, None]; out = np.c_[t[:, 1], -t[:, 0]]*side; v = np.arange(1.6, 6.1, .4); here = at(np.array([s]))[0]
            if any(np.hypot(*(here-q)) < 9 and a @ out[len(u)//2] > .5 for q, a in near): continue
            near.append((here, out[len(u)//2])); edge(f'{k} {name}', at(u)[:, None]+out[:, None]*v[None, :, None], (np.interp(u, c.d, c.y)+.82)[:, None], 14 if any(b in name for b in BUSY) else 9, LINE[k], -out, t, (v < 4)[None]*(np.abs(u-s) < 32)[:, None]*1., .4, True)
    for p, a, l, w, y in FLOATS:
        a = np.radians(a); u, v = np.array([np.sin(a), np.cos(a)]), np.array([np.cos(a), -np.sin(a)]); i, j = np.arange(*l, .4), np.arange(*w, .4); net = np.array(p, float)+i[:, None, None]*u+j[None, :, None]*v; side = -np.sign(j.mean())
        edge(f'SeaBus {p}', net, np.array(y), 14, 4, np.tile(v*side, (len(i), 1)), np.tile(u, (len(i), 1)), np.broadcast_to(1.*(np.abs(j)[None] < np.abs(j).min()+6), net.shape[:2]), .4)
    return dict(edge=np.array(E, 'i4').reshape(-1, 5), spot=np.array(S, 'i2').reshape(-1, 5))
