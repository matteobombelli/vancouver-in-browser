"""The same bridge in two tiles: each tile fits its decks to its own cut of the scan, so at the border they may lie up to a metre apart. `python -m pipeline.bridges.seams` compares all tiles in data/work/G9 and writes
data/work/G9/seams.json: {tile: [[x, y, class, metres to add, [[x, y, z] ...]]]}: half of the step for each side, and the heights of the other tile's deck beyond the border. A tile's own fit is worth nothing there (it dips
where its scan ends), and a deck that crosses the border at an angle is drawn from both sides up to it: Granville Bridge was torn open at 490500,5457920. bridges/pack.py then calls ease(). Prints the tiles whose bridges have
to be packed again. Rails are left out (guideways have their own rules in decks.py), and so are steps over 1.5 m: there one of the two has taken something else for the deck."""
import json, pickle, numpy as np, shapely
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.region import region
FILE = WORK/'G9/seams.json'; LEAST, MOST, REACH = .03, 1.5, 40.
def load(s):
    f = WORK/'G9'/f'{s}.pkl'
    return [dict(cls=o['cls'], line=shapely.transform(o['line'], lambda c: c+parse(s)), d=o['d'], z=o.get('raw', o['z']), p=o.get('p0', o['p'])+parse(s), w=o['width']) for o in pickle.loads(f.read_bytes()) if o['cls'] != 'rail' and not o['enclosed'] and o['d'][-1] > 6] if f.exists() else []
def move(line, d, z, q, v):
    """All of v at the border, nothing 40 m away or where the deck ends; an end within 8 m of the border moves along."""
    s = line.project(q); u = d-s; room = lambda r: REACH if r < 8 else min(r, REACH); far = np.where(u < 0, room(s), room(d[-1]-s)); k = np.clip(1-np.abs(u)/far, 0, 1); return z+v*k*k*(3-2*k)
def beyond(s, p, d, u): c = parse(s); return ((p < c) | (p > np.add(c, SRC))).any(1) & (np.abs(d-u) < REACH+4)
def steps():
    D = {s: L for s in sorted(region()) if (L := load(s))}; X = []; out = {}
    for s, L in D.items():
        e, n = parse(s)
        for t, B in ((f'{e+SRC}_{n}', [(e+SRC, n), (e+SRC, n+SRC)]), (f'{e}_{n+SRC}', [(e, n+SRC), (e+SRC, n+SRC)])):
            for o in L if t in D else ():
                for q in shapely.get_parts(o['line'].intersection(shapely.LineString(B))):
                    if q.geom_type != 'Point': continue
                    h = np.interp(o['line'].project(q), o['d'], o['z']); m = [(np.interp(O['line'].project(q), O['d'], O['z'])-h, i) for i, O in enumerate(D[t]) if O['cls'] == o['cls'] and O['line'].distance(q) < .5]
                    if m and abs((k := min(m, key=lambda r: abs(r[0])))[0]) < MOST: X.append((s, o, t, D[t][k[1]], q, k[0]))
    for L in D.values():
        for o in L: o['new'] = o['z']
    for s, o, t, O, q, k in X: o['new'], O['new'] = move(o['line'], o['d'], o['new'], q, k/2), move(O['line'], O['d'], O['new'], q, -k/2)
    for s, o, t, O, q, k in X:
        for a, A, B, v in ((s, o, O, k/2), (t, O, o, -k/2)):
            i = beyond(a, B['p'], B['d'], B['line'].project(q)); P = np.c_[B['p'], B['new']][i]; mine = beyond(a, A['p'], A['d'], u := A['line'].project(q)) & (np.abs(A['d']-u) < 15); gap = 0
            if len(P) > 1 and mine.any(): g = shapely.LineString(P[:, :2]); r = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]; gap = np.abs(np.interp(shapely.line_locate_point(g, shapely.points(A['p'][mine])), r, P[:, 2])-A['new'][mine]).max()
            if abs(k) > LEAST or gap > .05: out.setdefault(a, []).append([round(q.x, 2), round(q.y, 2), A['cls'], round(float(v), 3), P.round(2).tolist() if len(P) > 1 else []])
    return out
def ease(src, D):
    """Move the decks of a tile by their share of the step, and beyond the border onto the other tile's deck."""
    S = json.loads(FILE.read_text()).get(src, []) if FILE.exists() else []; c = parse(src)
    for o in D: o['raw'] = o['z']
    for last in (False, True):
        for x, y, cls, v, *P in S:
            q = shapely.Point(x-c[0], y-c[1]); P = np.array(P[0]) if P and P[0] else None
            for o in D:
                if o['cls'] != cls or o['enclosed'] or o['line'].distance(q) > .5: continue
                if not last: o['z'] = move(o['line'], o['d'], o['z'], q, v)
                elif P is not None:
                    g = shapely.LineString(P[:, :2]-c); r = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]; a = shapely.points(o['p'])
                    i = beyond(src, o['p']+c, o['d'], o['line'].project(q)) & (shapely.distance(a, g) < .5); o['z'] = np.where(i, np.interp(shapely.line_locate_point(g, a), r, P[:, 2]), o['z'])
if __name__ == '__main__':
    out = steps(); was = json.loads(FILE.read_text()) if FILE.exists() else {}; FILE.write_text(json.dumps(out)); print(len(out), 'tiles,', sum(map(len, out.values())), 'sides of a border; worst step', max((abs(r[3])*2 for L in out.values() for r in L), default=0)); print(*sorted(s for s in out.keys() | was.keys() if out.get(s) != was.get(s)))
