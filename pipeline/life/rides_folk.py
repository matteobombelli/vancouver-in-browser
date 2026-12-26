"""Where people wait for a train or the SeaBus, and the ways between its doors and the street, for pipeline/life/rides.py. Real: platforms, stairs, walls and what stands on them, as they are drawn (rides_ways.py); where the SeaBus lies (`berths`, `ways` in the cards of its two terminals); doors a station is left through on the level (`exits` in its card). Invented: who stands where. Who gets on and off, and when, is worked out in the page (layers-lib/life/rides/board.ts).
An EDGE is one side of a platform. u: metres along it from its middle, v: metres from the middle of the track (or boat) towards it. People go along a lane v = `off` when they got off and v = `on` when they come, and leave it for an EXIT: a way over the platform, down (or up) the stairs or through a door. From the foot of the stairs a TAIL goes on: over the floor to the nearest walkway and along it to the door of a shop or a house (rides_street.py), so that nobody vanishes on the way. Where no stairs can be reached it has no exit: then those who get off wait for the next one.
folk(T, D) -> edge i4 (n, 14): x, height, z cm; first line point, first spot, first exit; rhythm (a number in LINES); an earlier edge of the same station or -1; 1 = both, 2 = one only gets off here, 3 = only on; from, to u cm where the lane is clear; v of the door's sill, of `off` and of `on`, cm (2: they walk side by side, in rows from `off` to `on`)
line i2 (m, 3): the middle of the track beside it every 8 m from u = -48 on, x, height of the floor, z cm from the edge        spot i2 (p, 5): x, z, height cm from the edge, yaw as three's rotation.y in 1/100 radian, act (ACT)
exit i2 (q, 3): first way point; cm that the two directions keep left and right of it; from how many metres its end can be seen (0 = by nobody, or it goes on with tails)        way i2 (w, 3): x, height, z cm from the edge, from the lane to the end
tail i4 (t, 4): exit, first point, cm left and right of it, 1 = ends behind a door        go i2 (g, 3): x, height, z cm from the point before, the first from the end of the exit's way"""
import json, numpy as np, shapely
from pipeline.common.grid import ROOT
from pipeline.life.rides_cast import Drawn, world
from pipeline.life.rides_move import lean
from pipeline.life.rides_rail import platforms
from pipeline.life.rides_street import Street, seen
from pipeline.life.rides_ways import RISE, STEP, Floor
ACT = ['stand', 'phone', 'talk', 'listen', 'read', 'drink']          # as in folk.ts
LINES = ['kg', 'mi', 'br', 'w', 'seabus']; LINE = dict(ea=0, eb=0, ec=0, ed=0, ma=1, mb=1, ca=2, cb=2, cc=2, cd=2, w=3)
BUSY = ('Waterfront', 'Commercial', 'Metrotown', 'Main Street', 'Stadium', 'Lougheed', 'Brentwood', 'New Westminster', 'Joyce', 'Bridgeport', 'Production Way', 'Brighouse')
LONG, HIDDEN, BOAT, ROUND = 48., 2.6, 6.45, 40.          # ROUND: metres round the platforms in which a way to the street is looked for; half a platform; metres below (or above) the platform where nobody on it sees them; from the middle of the SeaBus to the quay
def cards(key): return [(p.parent.name, c) for p in sorted((ROOT/'landmarks').glob('*/landmark.json')) if key in (c := json.loads(p.read_text()))]
class Edge:
    """name, side of the platform: points on the track's middle every STEP along it, the way out over the platform, the height of its floor. The platform lies to the right of the way u runs."""
    def __init__(s, name, u, p, out, y, line, sill, n, kind=1, land=None):
        t = p[-1]-p[0]; w = 1 if t[1]*out[0, 0]-t[0]*out[0, 1] > 0 else -1; p, out, y, s.land = p[::w], out[::w], y[::w], land
        s.name, s.u, s.p, s.out, s.y, s.line, s.sill, s.n, s.kind, s.ways, s.lane = name, u, p, out, y, line, sill, n, kind, [], None; s.reach = LONG if sill < 3 else 14.          # beside the SeaBus only as far as its doors
    def at(s, u, v): return np.stack([np.interp(u, s.u, s.p[:, i])+np.interp(u, s.u, s.out[:, i])*v for i in (0, 1)], -1)
    def h(s, u): return np.interp(u, s.u, s.y)
    def clear(s, F):
        """The lane: the row that is free on both sides for the longest stretch."""
        V = np.arange(s.sill, s.sill+(5 if s.kind < 2 else 8), STEP); P = np.stack([s.at(s.u, v) for v in V], 1); ok = F.at(P.reshape(-1, 2), np.repeat(s.h(s.u), len(V))).reshape(len(s.u), len(V)) >= 0; best = (0,)
        for wide in (.3, .2, 0):
            for v in np.arange(s.sill+(.85 if s.sill < 3 else 2.8), s.sill+(1.8 if s.sill < 3 else 3.6), STEP/2):
                j = np.abs(V-v) < wide+.31; e = np.flatnonzero(np.diff(np.r_[0, ok[:, j].all(1), 0])); a, b = e[::2], e[1::2]
                if len(a) and (m := (b-a).max()*STEP*(1+wide)) > best[0]+2: i = int((b-a).argmax()); best = (m, v, wide, s.u[a[i]], s.u[b[i]-1])
        if best[0] < 14: return False
        _, v, wide, a, b = best; s.lane = (max(a+.4, -s.reach), min(b-.4, s.reach), v-wide, v+wide); k = (s.u >= a) & (s.u <= b); s.fan = next((w for w in (2.4, 1.6, .8) if ok[np.ix_(k, (V > v-wide-.31) & (V < v-wide+w+.31))].all()), 0.) if s.kind == 2 else 0.; j = F.at(s.at(s.u[k], v), s.h(s.u[k])); s.y = s.y+np.median((F.h[j]-s.h(s.u[k]))[j >= 0]); return True
    def leave(s, F, gap, more, S, near, goals=None, doors=()):
        """The ways from the lane to the stairs and through the nearest two doors (a place before it, its height, a place behind it), or only to the goals: places that are given. gap: how far from the platform's edge every place is; they keep `more` from it. S, near: the walkways, and which of their points each place lies on (-1: none): there the way goes on."""
        a, b, x, y = s.lane; k = (s.u >= a) & (s.u <= b); start = F.at(s.at(s.u[k], (x+y)/2), s.h(s.u[k])); start = np.unique(start[start >= 0]); d, back = F.flood(start, gap > more); y0 = float(np.median(s.y)); got = np.isfinite(d)
        if goals is not None: ends = [(j, s.land*1.4) for j in F.at(goals[:, :2], goals[:, 2]) if j >= 0 and got[j]]; street = np.zeros(len(d), bool)
        else:
            down = got & (np.abs(F.h-y0) > HIDDEN); street = got & (near >= 0); long = np.where(street, d+(S.on_[near] if S.n else 0), np.inf); top = np.full(len(d), -1); level = got & (np.abs(F.h-y0) < .3)          # where each way leaves the platform
            for i in np.argsort(np.where(got, d, np.inf))[:got.sum()]: top[i] = i if level[i] else top[back[i]] if back[i] >= 0 else i
            ends = []; left = np.flatnonzero(down)
            while len(left) and len(ends) < 3 and d[left].min() < max(70, 2*d[down].min()):          # no way round half the station
                t = top[left[np.argmin(d[left])]]; own = np.hypot(*(F.xy[top[left]]-F.xy[t]).T) < 5; g = left[own]; left = left[~own]
                if street[g].any(): ends.append((g[np.argmin(long[g])], None)); continue
                g = g[np.sign(F.h[g]-y0) == np.sign(F.h[g[np.argmin(d[g])]]-y0)]; far = np.abs(F.h[g]-y0); foot = g[far > far.max()-.3 if far.max() < 4 else far > np.percentile(far, 60)-.3]; foot = next((x for more in (9, 35) if len(x := foot[(d[foot] < d[foot].min()+more) & F.roof[foot]])), foot[d[foot] < d[foot].min()+9]); ends.append((foot[np.argmax(d[foot])], None))          # rather under something than in the open, where he would vanish before everybody's eyes
            by = sorted(((j, x[3:]-F.xy[j]) for x in doors if (j := F.at(x[None, :2], x[2])[0]) >= 0 and got[j]), key=lambda e: d[e[0]])[:2]; ends += [e for e in by if d[e[0]] < 2*d[by[0][0]]+15]          # not the door of the other platform
            good = [e for e in ends if street[e[0]] or e[1] is not None]; j = int(np.argmin(long)); ends = good or ([(j, None)] if street[j] and d[j] < min((d[e] for e, _ in ends), default=0)+150 else ends)          # those where nobody vanishes, if there are any, or else a longer way
        for e, on in ends:
            w = F.way(back, e); tails = []
            if street[e]:          # at the foot of the stairs its first part ends
                k = min(int(np.flatnonzero(np.abs(np.diff(F.h[w])) > .05).max(initial=0))+6, len(w)-1); c, z = F.straight(w[k:]) if k < len(w)-1 else (F.xy[w[-1:]], F.h[w[-1:]]); r = max(F.room(c, z), .16) if len(c) > 1 else .32; w = w[:k+1]; tails = [(np.r_[np.c_[c, z], p[np.hypot(*(p[:, :2]-c[-1]).T).argmin():]], min(r, max(q, .1)), door) for p, q, door in S.on(near[e])]
            c, z = F.straight(w)
            if len(c) > 1:
                r = min(F.room(c, z), max(float(gap[w].min())-.3, 0))
                if on is not None: c, z = np.r_[c, [c[-1]+on]], np.r_[z, z[-1]]          # on into the dark behind the door
                s.ways.append((c, z, r, tails, on is not None))
def stations(T, L_):
    """-> [(name, [Edge])] of the open platforms."""
    out = {}; seen = []
    for k, L in L_.items():
        c = T[k]; at = lambda u: np.c_[np.interp(u, c.d, c.p[:, 0]), np.interp(u, c.d, c.p[:, 1])]
        for name, s, side in L:
            if not side or np.interp(s, c.d, np.asarray(c.deep, float)) >= .5: continue
            u = np.arange(-LONG, LONG+.01, STEP); g = np.clip(s+u, 1.1, c.d[-1]-1.1); t = at(g+1)-at(g-1); t /= np.hypot(*t.T)[:, None]; o = np.c_[t[:, 1], -t[:, 0]]*side; p = at(np.clip(s+u, 0, c.d[-1]))+t*(s+u-np.clip(s+u, 0, c.d[-1]))[:, None]; here, way = p[len(u)//2], o[len(u)//2]
            if any(np.hypot(*(here-q)) < 9 and way @ a > .5 for q, a in seen): continue
            seen.append((here, way)); out.setdefault(name, []).append(Edge(f'{k} {name}', u, p, o, np.interp(s+u, c.d, c.y)+.82, LINE[k], c.half if hasattr(c, 'half') else 1.5, 40 if k == 'w' else 16 if any(b in name for b in BUSY) else 10))
    return list(out.items())
def quays():
    """The SeaBus: on one side one gets off, on the other one waits and gets on."""
    out = []
    for slug, c in cards('berths'):
        E = []
        for e, n, head, side in c['berths']:
            a = np.radians(head); d, r = np.array([np.sin(a), np.cos(a)]), np.array([np.cos(a), -np.sin(a)]); u = np.arange(-LONG, LONG+.01, STEP); p = np.array([e, n])+u[:, None]*d
            for f, kind, m in ((side, 3, 44), (-side, 2, 0)): E.append(Edge(f'{slug} {"on" if kind == 3 else "off"}', u, p, np.tile(r*f, (len(u), 1)), np.full(len(u), 2.93), 4, BOAT, m, kind, -d))
        out.append((slug, E, np.array([w[:3] for w in c['ways'] if w[3] != 'out'], float), np.array([w[:3] for w in c['ways'] if w[3] != 'in'], float)))
    return out
def folk(T, D, say=print, only=None):
    rng = np.random.default_rng(11); yaw = lambda a: np.arctan2(-a[0], -a[1]); A = {k: [] for k in ('edge', 'line', 'spot', 'exit', 'way', 'tail', 'go')}; tracks = [T[k] for k in T if k[0] in 'cem']
    doors = np.array([x for _, c in cards('exits') for x in c['exits']], float).reshape(-1, 5)
    for name, E, *goals in stations(T, platforms(T, D))+quays():
        if only and not any(w in name for w in only): continue
        area = shapely.union_all([shapely.LineString(e.at(e.u[::20], 3.)) for e in E]).buffer(ROUND); y = np.concatenate([e.y for e in E]); W = Drawn(area.buffer(1), ['landmarks']+([] if goals else ['bridges', 'streets', 'terrain', 'buildings'])); F = Floor(W, area, y.min()-12.5, y.max()+9); S = Street(area.buffer(230).bounds); near = S.near(F.xy, F.h)
        def gap(e):
            """How far every place is from the tracks (those at about the platform's height, others pass over or under it) and the platform's edge."""
            y = np.median(e.y); rails = shapely.union_all([shapely.LineString(c.p[k]) for c in tracks if (k := (np.abs(c.p-e.p[len(e.p)//2]) < 120).all(1) & (np.abs(c.y-y) < 4)).sum() > 1]+[shapely.LineString(e.p[np.abs(e.u) < 18][::20]) for e in E if goals]); return np.where(np.abs(F.h-y) > HIDDEN+.4, 9., shapely.distance(rails, shapely.points(F.xy))-e.sill if not rails.is_empty else 9.)          # one may walk under the tracks
        def sight(p, z):
            """From how many metres somebody at p is seen: from the platforms, the street, a train and the air."""
            k = np.unique(np.round(np.c_[F.xy/2, F.h/1.5]).astype(int), axis=0, return_index=True)[1]; a, r, u = (v.ravel() for v in np.meshgrid(np.arange(0, 6.28, .52), (25, 50), (.2, .5))); eyes = np.r_[np.c_[F.xy[k], F.h[k]+1.65], np.concatenate([np.c_[e.at(e.u[::20], 0.), e.y[::20]+1.] for e in E]), np.c_[p[0]+np.sin(a)*r, p[1]+np.cos(a)*r, z+1+r*np.sin(u)]]; far = np.hypot(*(eyes[:, :2]-p).T); eyes, far = eyes[(far > 1.5) & (far < 60)], far[(far > 1.5) & (far < 60)]; return float(far[seen(W, p, z, eyes)].max(initial=0))
        E = [e for e in E if e.clear(F) or say(f'    {e.name}: no clear way along the platform')]
        for e in E:
            g = gap(e); [e.ways or e.leave(F, g, m, S, near, None if not goals else goals[0] if e.kind == 3 else goals[1], doors[shapely.contains_xy(area, *doors[:, :2].T)]) for m in (.6, .35)]          # nearer to the edge only where there is no other way
        walk = shapely.union_all([shapely.LineString(c).buffer(r+.55) for e in E for c, _, r, *_ in e.ways]+[shapely.LineString(e.at(np.arange(e.lane[0], e.lane[1], 2.), v)).buffer(.6) for e in E for v in e.lane[2:]]); shapely.prepare(walk); taken = np.zeros((1, 2)); first = len(A['edge'])
        for e in E:
            mid = e.at(0., 0.); o = world(mid[None])[0]; base = float(np.median(e.y)); a, b, off, on = e.lane; on = off+e.fan if e.kind == 2 else on; U = np.arange(a+.6, b-.6, .4); V = np.arange(on+.6, on+(4.2 if e.kind == 1 else 8.4), .2); got = []; P = np.stack([e.at(U, v) for v in V], 1); N = F.at(P.reshape(-1, 2), np.repeat(e.h(U), len(V))).reshape(len(U), len(V)); path = np.stack([F.at(e.at(U, v), e.h(U)) >= 0 for v in np.arange(on, V[-1]+.01, .2)], 1); ok = (N >= 0) & ~shapely.contains_xy(walk, P[..., 0], P[..., 1]) & np.logical_and.accumulate(path, 1)[:, -len(V):]; I = np.argwhere(ok); I = I[np.argsort(-(rng.random(len(I))+.5*(V[I[:, 1]] < on+2.4)+.6*(np.abs(U[I[:, 0]]) < 30)), kind='stable')]; put = lambda q, face, act: got.append((q, face, act))
            for i, j in I:
                if len(got) >= e.n: break
                q = P[i, j]
                if np.hypot(*(taken-q).T).min() < 1.15: continue
                two = [m for m in (i+2, i-2) if 0 <= m < len(U) and ok[m, j] and np.hypot(*(taken-P[m, j]).T).min() > 1.15]
                if two and rng.random() < .28 and len(got) < e.n-1: r = P[two[0], j]; put(q, r-q, 2); put(r, q-r, 3); taken = np.r_[taken, [q, r]]
                else: c = rng.normal(0, .5); out = e.at(U[i], 1.)-e.at(U[i], 0.); face = -out*np.cos(c)+np.array([out[1], -out[0]])*np.sin(c); put(q, face, int(rng.choice([0, 1, 1, 1, 0, 4, 5]))); taken = np.r_[taken, [q]]
            cm = lambda p, h: np.round(np.c_[(world(p)[:, 0]-o[0])*100, (np.asarray(h)-base)*100, (world(p)[:, 1]-o[1])*100]).astype(int).tolist()
            A['edge'].append((*(round(x*100) for x in (o[0], base, o[1])), len(A['line']), len(A['spot']), len(A['exit']), e.line, len(A['edge'])-1 if len(A['edge']) > first else -1, e.kind, round(a*100), round(b*100), round(e.sill*100), round(off*100), round(on*100))); l = np.arange(-LONG, LONG+.1, 8.); A['line'] += cm(e.at(l, 0.), e.h(l)); A['spot'] += [(x, z, h, round(float(yaw(f))*100), t) for q, f, t in got for x, h, z in cm(q[None], [F.h[F.at(q[None], base, 1.)[0]]])]
            told = []
            for c, z, r, tails, door in e.ways:
                far = 0. if tails or door else sight(c[-1], z[-1]); told.append((round(float(shapely.LineString(c).length)), round(float(z[-1]-base), 1), round(r, 2), [f'{np.hypot(*np.diff(p[:, :2], axis=0).T).sum():.0f}{"" if d else " open"}' for p, _, d in tails] or ('door' if door else f'seen from {far:.0f} m')))
                for p, q, d in tails:
                    p = p[np.r_[True, np.hypot(*np.diff(p[:, :2], axis=0).T) > .1]]; p = p[lean(np.c_[p[:, 0], p[:, 2]*.8, p[:, 1]], np.full(len(p), .12))]; w = np.array(cm(p[:, :2], p[:, 2])); A['tail'].append((len(A['exit']), len(A['go']), round(q*100), int(d))); A['go'] += np.diff(np.r_[cm(c[-1:], z[-1:]), w], axis=0).tolist()
                A['exit'].append((len(A['way']), round(r*100), round(far))); A['way'] += cm(c, z)
            say(f'    {e.name}: {len(got)} places, lane {b-a:.0f} m at {off:.1f} and {on:.1f} m, exits {told or "none"}')
    S = dict(edge='i4', line='i2', spot='i2', exit='i2', way='i2', tail='i4', go='i2'); W = dict(edge=14, line=3, spot=5, exit=3, way=3, tail=4, go=3); return {k: np.array(A[k], t).reshape(-1, W[k]) for k, t in S.items()}
