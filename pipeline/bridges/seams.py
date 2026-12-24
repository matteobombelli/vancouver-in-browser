"""The same bridge in two tiles: each tile fits its decks to its own cut of the scan, so at the border they may lie up to a metre apart. `python -m pipeline.bridges.seams` compares all tiles in data/work/G9 and writes
data/work/G9/seams.json: {tile: [[x, y, class, metres to add]]}, half of the step for each side; bridges/pack.py then calls ease(). Prints the tiles whose bridges have to be packed again.
Rails are left out (guideways have their own rules in decks.py), and so are steps over 1.5 m: there one of the two has taken something else for the deck."""
import json, pickle, numpy as np, shapely
from pipeline.common.grid import WORK, SRC, parse
from pipeline.common.region import region
FILE = WORK/'G9/seams.json'; LEAST, MOST, REACH = .03, 1.5, 40.
def load(s):
    f = WORK/'G9'/f'{s}.pkl'
    return [(o['cls'], shapely.transform(o['line'], lambda c: c+parse(s)), o['d'], o.get('raw', o['z'])) for o in pickle.loads(f.read_bytes()) if o['cls'] != 'rail' and not o['enclosed'] and o['d'][-1] > 6] if f.exists() else []
def steps():
    D = {s: L for s in sorted(region()) if (L := load(s))}; out = {}
    for s, L in D.items():
        e, n = parse(s)
        for t, B in ((f'{e+SRC}_{n}', [(e+SRC, n), (e+SRC, n+SRC)]), (f'{e}_{n+SRC}', [(e, n+SRC), (e+SRC, n+SRC)])):
            for cls, g, d, z in L if t in D else ():
                for q in shapely.get_parts(g.intersection(shapely.LineString(B))):
                    if q.geom_type != 'Point': continue
                    h = np.interp(g.project(q), d, z); m = [np.interp(G.project(q), dd, zz)-h for c, G, dd, zz in D[t] if c == cls and G.distance(q) < .5]
                    if m and LEAST < abs(k := min(m, key=abs)) < MOST:
                        for a, v in ((s, k/2), (t, -k/2)): out.setdefault(a, []).append([round(q.x, 2), round(q.y, 2), cls, round(float(v), 3)])
    return out
def ease(src, D):
    """Move the decks of a tile by their share of the step, all of it at the border, nothing 40 m away or where the deck ends; an end within 8 m of the border moves along."""
    S = json.loads(FILE.read_text()).get(src, []) if FILE.exists() else []; c = parse(src)
    for o in D: o['raw'] = o['z']
    for x, y, cls, v in S:
        q = shapely.Point(x-c[0], y-c[1])
        for o in D:
            if o['cls'] != cls or o['enclosed'] or o['line'].distance(q) > .5: continue
            s = o['line'].project(q); u = o['d']-s; room = lambda r: REACH if r < 8 else min(r, REACH); far = np.where(u < 0, room(s), room(o['d'][-1]-s)); k = np.clip(1-np.abs(u)/far, 0, 1); o['z'] = o['z']+v*k*k*(3-2*k)
if __name__ == '__main__':
    out = steps(); FILE.write_text(json.dumps(out)); print(len(out), 'tiles,', sum(map(len, out.values()))//2, 'steps; worst', max((abs(r[3])*2 for L in out.values() for r in L), default=0)); print(*sorted(out))
