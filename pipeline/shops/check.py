"""python -m pipeline.shops.check [SRC]  Reads what was written (the .bin) and measures it against the drawn walls and streets."""
import sys, json, numpy as np, shapely
from pipeline.common.grid import OUT, WORK, ORIGIN, SLICE
from pipeline.shops.pack import World, REC, TEXT, CAFE, AWNING, street

CORNERS = ['robson/granville', 'robson/burrard', 'robson/thurlow', 'robson/bute', 'granville/smithe', 'granville/west pender', 'west pender/howe',
           'west hastings/granville', 'davie/thurlow', 'alberni/burrard', 'west georgia/howe', 'water/richards']
src = sys.argv[1] if len(sys.argv) > 1 else SLICE
W = World(src); meta = json.load(open(WORK/'S11'/f'{src}.json')); rec = np.fromfile(OUT/'shops'/f'{src}.bin', REC)
E, N, Y = rec['x']+ORIGIN[0], ORIGIN[1]-rec['z'].astype(float), rec['y'].astype(float); size = np.c_[rec['sx'], rec['sy'], rec['sz']]/1000
yaw = rec['yaw']/65536*2*np.pi; U = np.c_[np.cos(yaw), np.sin(yaw)]; Nn = np.c_[np.sin(yaw), -np.cos(yaw)]; P = np.c_[E, N]

# every drawn wall face with its own extent
F = []
for b in __import__('pickle').load(open(WORK/'G5'/f'{src}_built.pkl', 'rb')):
    for w, p, _, n in b['lod']['2.2']:
        L = np.hypot(n[0], n[1])
        if w and L > .9:
            n2 = n[:2]/L; a = p[:, :2]@[-n2[1], n2[0]]; F.append((*n2, np.mean(p[:, :2]@n2), a.min(), a.max(), min(p[:, 2].min(), b['ground']-3), p[:, 2].max()))
F = np.array(F)
def gaps(q, y, n):
    """Signed distance in front of every parallel wall face that reaches this spot."""
    m = (F[:, :2]@n > .998); f = F[m]; a = f[:, 1]*-q[0]+f[:, 0]*q[1]
    f = f[(a >= f[:, 3]-.06) & (a <= f[:, 4]+.06) & (y >= f[:, 5]-.05) & (y <= f[:, 6]+.05)]
    return f[:, :2]@q-f[:, 2]

floating = buried = road = low = 0; polys = []; i = 0; names_cut = []; worst = 0; clear_min = 9
for s, d in enumerate(meta['placed']):
    if d['cut']: names_cut.append((d['raw'], d['text']))
    for tag in d['tags']:
        r = rec[i]; sx, sy, sz = size[i]; u, n = U[i], Nn[i]; p = P[i]
        kind = r['kind']; y0, y1 = (Y[i], Y[i]+sy) if kind == AWNING else (Y[i]-sy/2, Y[i]+sy/2)
        back = p if kind == AWNING else p-n*sz/2
        if tag in ('board', 'door', 'flat', 'menu', 'awning', 'canopy') or (tag == 'blade' and False):
            for t in (-.48, 0, .48):
                for yy in (y0+.02, y1-.02) if tag != 'awning' else (y1-.02,):
                    g = gaps(back+u*t*sx, yy, n)
                    if not len(g) or np.abs(g).min() > .05: floating += 1
                    else: worst = max(worst, np.abs(g).min())
                    front = back+u*t*sx+n*(sz+.02)
                    if W.inside(front[None])[0] or ((g < -.05) & (g > -sz-.05)).any(): buried += 1
        if tag == 'cafe': sx, sz, y0, y1 = 1.5, .85, Y[i], Y[i]+.95
        o0, o1 = (0, sz) if kind == AWNING else (-sz/2, sz/2)
        poly = shapely.Polygon([p-u*sx/2+n*o0, p+u*sx/2+n*o0, p+u*sx/2+n*o1, p-u*sx/2+n*o1])
        if tag in ('board', 'valance', 'awning', 'canopy', 'blade', 'door', 'flat', 'menu', 'aboard', 'cafe'): polys.append((s, poly, y0, y1))
        if tag in ('awning', 'canopy', 'valance', 'blade'):
            road += bool(shapely.intersects(W.t.closed, poly))
            under = W.height(shapely.get_coordinates(poly)[:4]).max(); clear_min = min(clear_min, y0-under); low += y0-under < 2.39
        if tag in ('cafe', 'aboard'): road += bool(shapely.intersects(W.t.closed, poly))
        i += 1
assert i == len(rec)
geo = np.array([x[1] for x in polys], object); tree = shapely.STRtree(geo); over = []
for a, b in zip(*tree.query(geo, predicate='intersects')):
    A, B = polys[a], polys[b]
    if a < b and A[0] != B[0] and min(A[3], B[3])-max(A[2], B[2]) > .01 and A[1].intersection(B[1]).area > .003: over.append((A[0], B[0]))
P_ = meta['placed']; named = [d for d in P_ if d['name']]; mv = np.array([d['moved'] for d in named])
print(f"inventory {meta['shops']}, with a name {meta['named']}, placed {len(named)} ({100*len(named)/meta['named']:.1f}%), papered vacancies {len(P_)-len(named)}")
print(f"left out: no street wall within 45 m {meta['lost']['no_wall']}, wall full {meta['lost']['full']}, corner clashes / low walls {meta['clashed']}")
print(f"moved: median {np.median(mv):.1f} m, 95% {np.percentile(mv, 95):.1f} m, max {mv.max():.1f} m; on the address street {100*np.mean([d['street'] == d['faces'] for d in named]):.1f}%")
print(f'floating > 5 cm: {floating} (worst gap {worst*100:.1f} cm), buried: {buried}, overlaps: {len(over)}, over a carriageway: {road}, overhangs under 2.4 m: {low} (lowest {clear_min:.2f})')
print('styles', {k: sum(d['style'] == k for d in P_) for k in ('fascia', 'blade', 'awning', 'canopy', 'vacant')})
print('names cut:', len(names_cut), names_cut)
print('\nknown corners (name | address | wall faces):')
shown = 0
for c in CORNERS:
    a, b = (x+(' mews' if x == '' else ' street') for x in c.split('/'))
    ga = shapely.union_all(W.roads[W.names == a]); gb = shapely.union_all(W.roads[W.names == b])
    if ga.is_empty or gb.is_empty: continue
    x = ga.intersection(gb.buffer(2)).centroid
    if x.is_empty or shown == 10: continue
    near = sorted(named, key=lambda d: np.hypot(d['e']-x.x, d['n']-x.y))[:4]
    if np.hypot(near[0]['e']-x.x, near[0]['n']-x.y) > 70: continue
    shown += 1; print(f' {c}: ' + '; '.join(f"{d['name']} | {d['address']} | {d['faces']}" for d in near))
