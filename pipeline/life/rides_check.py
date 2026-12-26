"""Proves tiles/rides as it is on disk, read as the viewer reads it: python -m pipeline.life.rides_check          only part 5, 2 to 4 minutes for each hour of the day: python -m pipeline.life.rides_check boarding [hour,hour]
1 wheels on the drawn rails (within 5 cm)  2 room for cars and hulls beside buildings, landmarks, bridges, piers, trees  3 no two trains or boats touch at any second of the hour, nor does anything jump when the hour wraps  4 room between all that flies  5 who gets on and off: never closer than 40 cm to each other, through a door only while it is open, never past the edge, feet on the drawn floor and nothing standing in the way (rides_board.mjs runs the page's own code)"""
import json, subprocess, sys, tempfile, time, warnings, numpy as np, shapely
from pipeline.common import parts
from pipeline.common.grid import ORIGIN, OUT, ROOT, SRC, parse
from pipeline.life import table
from pipeline.life.rides_cast import Drawn, Rails, world
from pipeline.life.rides_clash import WIDE
from pipeline.life.rides_move import hermite
from pipeline.life.rides_sea import Sea
from pipeline.life.rides_track import region
from pipeline.life.rides_ways import Floor
METRO, TRAIN = ('v_', 'iii_', 'i_', 'can_'), ('wce', 'loco', 'well', 'hopper', 'tank', 'box', 'lumber')
class C: pass
def load():
    """-> runs [dict(name, trip, start, every, T, gang [(kind, off, long, wide)], legs [(course, face, knots)], doors)], courses"""
    f = table.read('rides', 'all'); note = json.loads((OUT/'rides/index.json').read_text())['tiles']['all']; cs = []; U = [0, 0]
    for c in range(len(f['fly'])):
        o = C(); a, b = f['course0'][c:c+2]; kind = f['fly'][c]; to = np.insert(f['to'][a:b].astype('i8'), 1, 0, 1)
        if kind: col, u = ('rise', 0) if kind == 1 else ('up', 1); to[:, 1] = f[col][U[u]:U[u]+b-a]; U[u] += b-a
        w = (f['at'][c]+np.cumsum(to, 0))/100; o.fly = kind == 1; o.i = c
        o.d = np.cumsum(np.linalg.norm(to[:, [0, 1, 2] if o.fly else [0, 2]], axis=1))/100; o.p = np.c_[w[:, 0]+ORIGIN[0], ORIGIN[1]-w[:, 2]]; o.y = w[:, 1]; o.dark = f['dark'][f['dark0'][c]:f['dark0'][c+1]]/10; o.ring = not o.fly and np.hypot(*(o.p[0]-o.p[-1])) < .5; cs.append(o)
    legs = [(cs[c], int(d), np.c_[f['kt'][a:b]/10, (s+np.cumsum(f['ks'][a:b].astype('i8')))/10, f['kv'][a:b]/100]) for (c, d), s, a, b in zip(f['leg'], f['from'], f['knot0'][:-1], f['knot0'][1:])]; out = []
    for i, (t, s, g, paint, rank, busy) in enumerate(f['run']):
        T, every = f['trip'][t]; out.append(dict(name=note['runs'][i], trip=int(t), start=float(s), every=int(every), T=T/100, legs=legs[f['leg0'][t]:f['leg0'][t+1]], gang=[(note['kinds'][k][0], o/10, *note['kinds'][k][1:]) for k, o in f['gang'][f['gang0'][g]:f['gang0'][g+1]]], busy=note['busy'][busy]))
    return out, cs, f, note
def where(r, times):
    """-> leg and place of every copy of a run (copies, times); leg -1 where it isn't out."""
    n = max(1, int(np.ceil(r['T']/r['every']-1e-6))); t = np.concatenate([(times-r['start']) % r['every']+r['every']*j for j in range(n)]); i, x = np.full(len(t), -1), np.zeros(len(t))
    for j, (_, _, k) in enumerate(r['legs']): m = (t >= k[0, 0]) & (t < (k[-1, 0] if j == len(r['legs'])-1 else r['legs'][j+1][2][0, 0])); i[m] = j; x[m] = hermite(k, np.minimum(t[m], k[-1, 0]))[0]
    return i.reshape(n, -1), x.reshape(n, -1)
def dark(c, s):
    m = np.zeros(np.shape(s), bool)
    for a, b in c.dark: m |= (s > a) & (s < b)
    return m
def at(c, s): s = s % c.d[-1] if c.ring else s; return np.stack([np.interp(s, c.d, v) for v in (c.p[:, 0], c.p[:, 1], c.y)], -1)
def rows(r, times, step, every):
    """Discs along every body of a run -> places (discs, times, 3), radius of each; nan where nothing is drawn."""
    P, R = [], []; i, x = where(r, times)
    for kind, off, long, wide in r['gang']:
        n = max(int(np.ceil((long-wide)/every))+1, 1); spots = off+(np.linspace(-1, 1, n)*(long-wide)/2 if n > 1 else np.zeros(1))
        for a, b in zip(i, x):
            q = np.full((n, len(times), 3), np.nan)
            for l, (c, face, _) in enumerate(r['legs']):
                m = a == l
                if not m.any(): continue
                s = b[m][None]+spots[:, None]*face; v = at(c, s); gone = dark(c, s)
                if not c.ring and not c.fly: gone |= (s < -30) | (s > c.d[-1]+30)
                assert gone.dtype == bool; v[gone] = np.nan; q[:, m] = v
            if np.isfinite(q).any(): P.append(q); R += [wide/2]*n
    return (np.concatenate(P), np.array(R)) if P else (np.zeros((0, len(times), 3)), np.zeros(0))
def touching(runs, f, note, say=print, t0=0.):
    """3: every second of the hour -> how many pairs touch, and how many things jump when it wraps."""
    bad = 0
    times = np.arange(0, 3600, 1.)
    for what, pick in (('trains', lambda r: r['gang'][0][0].startswith(METRO+TRAIN)), ('boats', lambda r: not r['gang'][0][0].startswith(METRO+TRAIN) and (not r['legs'][0][0].fly or r['gang'][0][0] == 'float'))):
        L = [r for r in runs if pick(r)]; every = 6. if what == 'trains' else 4.; G = [rows(r, times, 1, every) for r in L]; names = [r['name'] for r in L]
        if what == 'boats':
            for k, x, y, z, h, _ in f['still']: kind, long, wide = note['kinds'][k]; q = np.linspace(-1, 1, int(long/8))*(long-wide)/2; a = np.radians(h); P = np.c_[x/100+ORIGIN[0]+np.sin(a)*q, ORIGIN[1]-z/100+np.cos(a)*q, np.full(len(q), y/100)]; G.append((np.repeat(P[:, None], 3600, 1), np.full(len(q), wide/2))); names.append(kind+' at anchor')
        ID = np.concatenate([np.full(len(p), i) for i, (p, _) in enumerate(G)]); P = np.concatenate([p for p, _ in G]); W = np.concatenate([w for _, w in G]); pair = {}
        for t in range(0, 3600):
            k = np.flatnonzero(np.isfinite(P[:, t, 0]) & (P[:, t, 2] < (1e9 if what == 'trains' else 20))); q = P[k, t]; T = shapely.STRtree(shapely.points(q[:, 0], q[:, 1])); a, b = T.query(shapely.points(q[:, 0], q[:, 1]), predicate='dwithin', distance=16.); m = (ID[k[a]] < ID[k[b]]) & (np.abs(q[a, 2]-q[b, 2]) < 4); a, b = a[m], b[m]
            if not len(a): continue
            g = np.hypot(*(q[a, :2]-q[b, :2]).T); g = g-(WIDE if what == 'trains' else W[k[a]]+W[k[b]])
            for i in np.flatnonzero(g < (0 if what == 'trains' else 1)): e = (int(ID[k[a[i]]]), int(ID[k[b[i]]])); pair.setdefault(e, []).append((t, float(g[i]), *np.round(q[a[i], :2])))
        go = lambda i: np.array(note['hours'].get(L[i]['busy'], [1]*24) if i < len(L) else [1]*24) > 0; pair = {k: v for k, v in pair.items() if (go(k[0]) & go(k[1])).any()}          # never out in the same hour: no matter
        hard = {k: v for k, v in pair.items() if min(g for _, g, *_ in v) < 0}; bad += len(hard); say(f'{what}: {len(L)} runs, 3600 seconds looked at: {len(hard)} pairs that touch, {len(pair)-len(hard)} more nearer than 1 m; {time.time()-t0:.0f} s')
        for (i, j), v in sorted(hard.items(), key=lambda x: min(g for _, g, *_ in x[1]))[:15]: w = min(v, key=lambda x: x[1]); say(f'    {names[i]} / {names[j]}: {len(v)} times, second {w[0]}, {w[1]:.1f} m, at {w[2]:.0f} {w[3]:.0f}')
        # the wrap: where is everything at second 3600 and at 0, and is anything ever faster than it may be
        jump = 0
        for r in L:
            i, x = where(r, np.array([3599.999, 0.])); 
            for a in range(len(i)):
                if i[a, 0] >= 0:
                    p = at(r['legs'][i[a, 0]][0], x[a, :1])[0]; q = [at(r['legs'][i[b, 1]][0], x[b, 1:])[0] for b in range(len(i)) if i[b, 1] >= 0]; jump += not any(np.linalg.norm(p-v) < .5 for v in q) and r['T']-((3599.999-r['start']) % r['every']+a*r['every']) > .01
        bad += jump; say(f'  when the hour wraps {jump} of them jump')
    return bad
def aloft(runs, f, note, say=print):
    """Whoever flies: how near do two come to each other, and to a ship at anchor? 1 = 600 m aside or 150 m over each other in the air, 40 m on the water."""
    T = np.arange(0, 3600, 2.); P = []; ship = [(s[1]/100+ORIGIN[0], ORIGIN[1]-s[3]/100) for s in f['still'].reshape(-1, 6) if note['kinds'][s[0]][0] == 'bulker']; near, off = (9e9, ''), 9e9
    for r in runs:
        if r['gang'][0][0] not in ('narrow', 'wide', 'prop', 'float', 'heli'): continue
        for i, x in zip(*where(r, T)):
            p = np.full((len(T), 3), np.nan)
            for l, (c, _, _) in enumerate(r['legs']): m = i == l; p[m] = at(c, x[m])
            if np.isfinite(p).any(): P.append((r['name'], p)); d = np.hypot(p[:, None, 0]-np.array(ship)[None, :, 0], p[:, None, 1]-np.array(ship)[None, :, 1]).min(1); off = min(off, np.nanmin(np.where(p[:, 2] < 70, d, np.nan), initial=9e9))
    for i, (a, p) in enumerate(P):
        for b, q in P[:i]:
            d = p-q; h = np.hypot(d[:, 0], d[:, 1]); k = np.where(np.maximum(p[:, 2], q[:, 2]) > 12, np.maximum(h/600, np.abs(d[:, 2])/150), h/40); k = np.where(np.isfinite(k), k, 9e9); j = int(k.argmin()); near = min(near, (float(k[j]), f'{a} and {b} at {T[j]:.0f} s: {h[j]:.0f} m aside, {abs(d[j, 2]):.0f} m in height'))
    say(f'    in the air: the least room is {near[0]:.2f} of what it should be, {near[1]}; {off:.0f} m from a ship at anchor when low'); return near[0] < .9 or off < 150
def boarding(say=print, hours='8,13,23'):
    """Every opening of doors in these hours; the floor under everybody's way, station by station."""
    t0 = time.time(); f = table.read('rides', 'all'); E = f['edge'][:, :3]/100
    with tempfile.NamedTemporaryFile(suffix='.f32') as tmp:
        r = subprocess.run(['node', str(ROOT/'pipeline/life/rides_board.mjs'), tmp.name, hours], capture_output=True, text=True); assert not r.returncode, r.stderr; *lines, last = r.stdout.strip().splitlines(); [say(x) for x in lines]; b = json.loads(last); P = np.fromfile(tmp.name, 'f4').reshape(-1, 4)
    off = wall = n = 0; worst = []
    for a in {tuple(np.round(e/150).astype(int)) for e in E[:, [0, 2]]}:          # places 150 m wide, one after the other
        m = (np.round(E[:, [0, 2]]/150).astype(int) == a).all(1)[P[:, 0].astype(int)]; q = P[m]
        if not len(q): continue
        k = np.unique(np.round(q[:, 1:]/.2).astype(int), axis=0, return_index=True)[1]; q = q[k]; e, y, no = q[:, 1]+ORIGIN[0], q[:, 2], ORIGIN[1]-q[:, 3]; area = shapely.box(e.min()-2, no.min()-2, e.max()+2, no.max()+2); F = Floor(Drawn(area, ['landmarks', 'bridges', 'streets', 'terrain', 'buildings']), area, y.min()-2, y.max()+2); c = np.stack([e, no], 1); cell = np.round((c-F.o)/.2).astype(int); at_ = cell[:, 1]*F.nx+cell[:, 0]
        o = np.argsort(F.all[0], kind='stable'); qs, hs = F.all[0][o], F.all[1][o]; d = np.full(len(y), 9.)
        for by in (a+b*F.nx for a in (-1, 0, 1) for b in (-1, 0, 1)): i0, i1 = np.searchsorted(qs, at_+by), np.searchsorted(qs, at_+by, 'right'); d = np.minimum(d, [np.abs(hs[i:j]-h).min(initial=9) for i, j, h in zip(i0, i1, y)])          # the cells around it too: a steep stair climbs .3 m from one to the next
        free = F.at(c, y, .35) >= 0; off += (d > .25).sum(); wall += ((d <= .25) & ~free).sum(); n += len(q); j = np.flatnonzero((d > .25) | ~free)
        if len(j): worst.append((len(j), tuple(int(x) for x in np.round(c[j].mean(0))), round(float(np.median(d[j])), 2)))
    say(f'boarding: {b["events"]} openings of doors, {b["off"]} got off, {b["on"]} got on ({(b["off"]+b["on"])/max(b["wanted"], 1):.0%} of those wanted); least distance {b["least"]:.2f} m, {b["close"]} times nearer than .4; {b["door"]} times through what is not an open door, {b["edge"]} past the edge; {sum(1 for x in b["stops"] if not x)} of {len(E)} platform sides without a train, {sum(1 for x in b["exits"] if not x)} without a way out')
    say('    ways out: '+', '.join(f'{b["ends"].count(i)} {t}' for i, t in enumerate(('through a dark door', 'along the street to the door of a house', 'on along the street', 'ending in the open')))); say(f'    {n} places under their feet: {off} not on a drawn floor, {wall} with something in the way'+''.join(f'; {k} near {e} {no} ({d} m)' for k, (e, no), d in sorted(worst, reverse=True)[:6])); say(f'    plans: {b["ms"]/max(b["events"], 1):.1f} ms each, in slices of {b["ms"]/max(b["slices"], 1):.2f} ms, the longest {b["worst"]:.1f}; {time.time()-t0:.0f} s')
    return int(b['close'] > 0)+int(b['door'] > 0)+int(b['edge'] > 0)+int(off+wall > .015*n)
def main(say=print):
    warnings.filterwarnings('ignore'); t0 = time.time(); runs, cs, f, note = load(); bad = 0; rail = {}; sea = {}
    for r in runs:
        k = r['gang'][0][0]
        for c, _, _ in r['legs']: (rail if k.startswith(METRO+TRAIN) else {} if c.fly else sea).setdefault(c.i, (c, set()))[1].add(r['name'])
    say(f'{len(runs)} runs, {len(cs)} courses, {sum(c.d[-1] for c in cs)/1000:.0f} km, file {(OUT/"rides/all.bin").stat().st_size/1000:.0f} KB')
    # 1, 2: everything under and beside the tracks
    A = shapely.union_all([shapely.LineString(c.p).buffer(4) for c, _ in rail.values()]).intersection(region()); D = Drawn(A, ['bridges', 'landmarks', 'terrain', 'streets']); R = Rails(D); B = Drawn(A, ['buildings']); say(f'  drawn things read, {time.time()-t0:.0f} s'); tot = np.zeros(4); worst = []
    for c, names in rail.values():
        s = np.arange(2, c.d[-1]-2, 4.); s = s[~dark(c, s)]; q = at(c, s); u = at(c, s+1)-at(c, s-1); u = u[:, :2]/np.maximum(np.hypot(*u[:, :2].T), 1e-9)[:, None]; got = R.under(q[:, :2], u); e = np.array([min((np.hypot(o, h-y) for o, h in g if abs(o) < .8 and abs(h-y) < .8), default=np.nan) for g, y in zip(got, q[:, 2])]); has = np.isfinite(e); tot += [has.sum(), (e > .05).sum(), len(s), 0]
        # room: anything between .9 and 3.2 m above the rail, 1.2 m to either side of the middle
        hit = np.zeros(len(s), int); n = np.c_[u[:, 1], -u[:, 0]]
        for side in (-1.2, 0, 1.2):
            w = world(q[:, :2]+n*side)
            for K, X in enumerate((D, B)):
                i, t, y = X.pairs(w[:, 0], w[:, 1]); h = y-q[i, 2]; m = (h > .95) & (h < 3.1); hit[i[m]] |= 1 << K
        for a in np.flatnonzero((e > .05) | (hit > 0)): worst.append((sorted(names)[0], *np.round(q[a, :2]), float(np.nan_to_num(e[a])), int(hit[a])))
        say(f'  {"+".join(sorted(names)):8} {c.d[-1]/1000:5.1f} km  on drawn rails {has.mean():.0%}, off by p50 {np.nanmedian(e)*1000:.0f} p95 {np.nanpercentile(e, 95)*1000:.0f} mm, more than 5 cm {np.mean(e[has] > .05):.2%}; something in the way {np.mean(hit > 0):.2%} (buildings {np.mean(hit > 1):.2%})')
    say(f'rails: {tot[1]:.0f} of {tot[0]:.0f} places over drawn rails are more than 5 cm off ({tot[1]/tot[0]:.2%}); no rails drawn at {1-tot[0]/tot[2]:.0%} of the places above ground, {time.time()-t0:.0f} s')
    for what, pick in (('off the drawn rail by more than 5 cm [course e n m]', lambda w: w[3] > .05), ('a building in the way [course e n]', lambda w: w[4] > 1), ('a bridge or landmark in the way', lambda w: w[4] == 1)):
        near = []; [near.append(w) for w in sorted(filter(pick, worst), key=lambda w: (-w[3], w[0], w[1])) if not any(abs(w[1]-v[1])+abs(w[2]-v[2]) < 200 for v in near)]
        say(f'  {what}, {len(near)} stretches: '+'; '.join(f'{a} {e:.0f} {n:.0f}'+(f' {o:.2f}' if o > .05 else '') for a, e, n, o, _ in near[:24]))
    # trees with their stems in the way: not this job's to move, only told
    crowd = []
    for src in {f'{int(e//SRC)*SRC}_{int(n//SRC)*SRC}' for c, _ in rail.values() for e, n in at(c, np.arange(0, c.d[-1], 200.))[:, :2]}:
        v, h = parts.read('trees', src)
        if len(v): e, n = parse(src); crowd.append(np.c_[e+v['x']*h['scale'], n+SRC-v['z']*h['scale'], v['height']*.5])
    crowd = np.concatenate(crowd); G = shapely.STRtree(shapely.points(crowd[:, :2])); inway = {}
    for c, names in rail.values():
        g = shapely.LineString(c.p); k = G.query(g, predicate='dwithin', distance=1.7); s = g.project(shapely.points(crowd[k, :2])); k, s = k[~dark(c, s)], s[~dark(c, s)]; q = at(c, s); w = world(q[:, :2]); base = D.down(w[:, 0], w[:, 1], q[:, 2]+.6, D.of('terrain', 'streets'))[0]; up = q[:, 2]-base; m = (up < crowd[k, 2]) & (up < 20)
        for i in np.flatnonzero(m): inway[tuple(crowd[k[i], :2].round(1))] = float(up[i])
    low = [k for k, v in inway.items() if v < 1.5]; say(f'trees: {len(inway)} have their stem within 1.7 m of a track and reach the train, {len(low)} of them where the track lies on the ground; e.g. '+'; '.join(f'{a:.0f} {b:.0f}' for a, b in sorted(low)[::max(1, len(low)//6)][:6]))
    # 2 for boats: free water on both sides, as wide as the hull
    S = Sea(); tight = []
    for c, names in sea.values():
        wide = max(w for r in runs if r['name'] in names and any(l[0] is c for l in r['legs']) for _, _, _, w in r['gang']); s = np.arange(0, c.d[-1], 4.); q = at(c, s); room = S.room(q[:, :2])-wide/2; i = room.argmin(); e, n = q[i, :2]; least = float(room[i])
        if least < 0: least = float(Sea((e-30, n-30, e+30, n+30), 1).room(q[i:i+1, :2])[0])-wide/2          # the chart of the region has cells of 3 m: look again in cells of 1 m
        tight.append((least, sorted(names)[0], round(e), round(n)))
    tight.sort(); low = [v for v in tight if v[0] < 0]; say(f'boats: {len(tight)} courses, {len(low)} touch what is drawn; the tightest: '+'; '.join(f'{b} {a:.1f} m at {e:.0f} {n:.0f}' for a, b, e, n in tight[:5])); bad += sum(v[0] < -1 for v in low)
    bad += touching(runs, f, note, say, t0)
    bad += aloft(runs, f, note, say)
    bad += boarding(say)
    say(f'{"FAILED" if bad else "passed"}: {bad}; {time.time()-t0:.0f} s'); return bad
if __name__ == '__main__': sys.exit(1 if (boarding(print, *sys.argv[2:]) if sys.argv[1:2] == ['boarding'] else main()) else 0)
