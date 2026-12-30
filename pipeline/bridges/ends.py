"""Where the road decks of the map meet the road on the ground, measured on the finished tiles: every end in the tile at which no other deck goes on. Run bridges.pack first.
usage: python -m pipeline.bridges.ends SRC [SRC ...] [--places]   one line per tile and the sum; with --places each end that fails, worst first
  ends    how many        step   at the end the deck's surface lies more than 5 cm above or below the ground in front of it, on more than a tenth of the carriageway's width (step_m: the worst)
  poke    ends with ground through the deck over their last 15 m (m2)     lane   ends where a sidewalk, kerb or wall that stands on the deck ends in front of a carriageway (lane_m: metres of that)
  flat    decks that lie on the ground all along"""
import sys, pickle, numpy as np, geopandas as gpd, shapely
from collections import Counter
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.ground import Ground
from pipeline.bridges import edges
from pipeline.bridges.decks import FOOT
from pipeline.life.heights import Cast, triangles

def free(o, D, k):
    """Does the road come down to the ground at this end of a deck, or does another deck go on there?"""
    q = o['p'][k]
    for r in D:
        if r is o or r['cls'] in (*FOOT, 'rail') or r['enclosed']: continue
        i = np.hypot(*(r['p']-q).T).argmin(); v = q-r['p'][i]
        if abs(v@r['t'][i]) < 3 and abs(v@r['n'][i]) < r['width']/2 and abs(r['z'][i]-o['z'][k]) < 1.2: return False
    return True

def tile(src, places=False):
    f = WORK/'G9'/f'{src}.pkl'; N = Counter()
    if not f.exists(): return N
    e0, n0 = parse(src); c = np.array([e0, n0], float); D = pickle.loads(f.read_bytes()); road = [o for o in D if o['cls'] not in (*FOOT, 'rail') and not o['enclosed']]
    E = [(o, k) for o in road if o['marked'] for k in (0, -1) if ((o['p'][k] >= 0) & (o['p'][k] < SRC)).all() and free(o, D, k)]
    if not E: return N
    up = Cast(triangles('bridges', [f'{e0+i*500}_{n0+j*500}' for i in range(-1, 4) for j in range(-1, 4)])); G = Ground(src); say = []
    w = gpd.read_parquet(WORK/'ways'/f'{src}.parquet'); lanes = shapely.union_all(w.geometry[w.kind.eq('road')].values); shapely.prepare(lanes)
    for o, k in E:
        u = o['t'][k]*(1 if k else -1); d = np.abs(o['d']-o['d'][k]); L, R = (float(edges.reach(o, s)[k]) for s in (1, -1)); x = np.arange(-R+.15, L-.1, .2); a = np.r_[.12, .4, np.arange(1, min(15, o['d'][-1]/2), .5)]+.013; j = np.abs(d[:, None]-a).argmin(0)
        base = o['p'][j]+u*(np.sign(a-d[j])*0)[:, None]-u*((a-d[j]))[:, None]; q = (base[:, None]+o['n'][j][:, None]*x[None, :, None]+c); z = np.interp(a, d if k == 0 else d[::-1], o['z'] if k == 0 else o['z'][::-1])
        H = up(q.reshape(-1, 2)).reshape(len(a), len(x), 4); H[np.abs(H-z[:, None, None]) > 1.5] = np.nan; low, top = (g(np.where(np.isfinite(H), H, b), 2) for g, b in ((np.nanmin, 99), (np.nanmax, -99))); land = G.land(q.reshape(-1, 2)).reshape(low.shape); there = low < 90
        ahead = lambda m: o['p'][k]+u*m+o['n'][k]*x[:, None]+c; drive = shapely.contains_xy(lanes, *ahead(2.5).T) & shapely.contains_xy(lanes, *ahead(.8).T); gap = np.where(there[0], low[0], np.nan)-G.land(ahead(.15)); in_ = drive & (np.abs(x) < o['width']/2-.4) & (low[0] == top[0])
        step = float(np.nanpercentile(np.abs(gap[in_]), 90)) if in_.any() else 0.; poke = float((there & (land > low+.01))[a < 15].mean(1).sum()*(L+R)*.5) if len(a) > 2 else 0.
        X, Z = o['xs'], o['zs'][:, k]; flat = np.interp(x, X, Z)+np.where(x > X[-1], (x-X[-1])*(Z[-1]-Z[-2]), np.where(x < X[0], (x-X[0])*(Z[1]-Z[0]), 0))/(X[1]-X[0])          # the deck's surface as it leans
        up_ = (there[:4] & ((top[:4]-low[:4] > .3) | (top[:4]-flat > .3))).any(0) | there[1] & (low[1]-flat > .08); lane = float((up_ & drive).sum()*.2)
        N['ends'] += 1; N['step'] += step > .05; N['step_m'] = max(N['step_m'], step); N['poke'] += poke > .3; N['poke_m2'] += poke; N['lane'] += lane > .5; N['lane_m'] += lane
        if places: say.append((step*2+poke/5+lane, f"{o['cls']} {o['ends'][k]} E{q[0].mean(0)[0]:.0f} N{q[0].mean(0)[1]:.0f} step {step:.2f} poke {poke:.1f} m2 lane {lane:.1f} m width {L+R:.1f} road {drive.sum()*.2:.1f}"))
    G_ = [o for o in road if o['marked'] and (o['z']-o['gz']).max() < 1 and o['d'][-1] > 20]; N['flat'] += len(G_)
    for v, s in sorted(say, reverse=True):
        if v > .3: print('  ', s)
    if places: [print('   flat', o['cls'], *np.round(o['p'][len(o['p'])//2]+c).astype(int), f"{o['d'][-1]:.0f} m, highest {(o['z']-o['gz']).max():.2f}") for o in G_]
    return N
def line(N): return ' '.join(f'{k} {N[k]:.{2 if k == "step_m" else 0}f}' for k in ('ends', 'step', 'step_m', 'poke', 'poke_m2', 'lane', 'lane_m', 'flat'))
if __name__ == '__main__':
    A = Counter()
    for t in [a for a in sys.argv[1:] if a[0] != '-']:
        N = tile(t, '--places' in sys.argv); m = max(A['step_m'], N['step_m']); A.update(N); A['step_m'] = m
        if N: print(t, line(N), flush=True)
    print('ALL', line(A))
