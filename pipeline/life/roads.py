"""The road network moving traffic drives on -> viewer/public/tiles/roads/SRC.bin (docs/LIFE.md says what is in it).
usage: python -m pipeline.life.roads SRC ...      after streets, bridges, furniture and cars of the tile and those around it; written to data/work/life/roads/tiles
       python -m pipeline.life.roads --lanes SRC  only the first half, the tile's lanes: nearly all the work. A lane names the next tile's lanes by their number, so the second half needs the first of the tiles around:
       python -m pipeline.life.roads --number SRC only the second half, from the first halves as they were last made, however old: what is published was numbered by them. pipeline/follow.py does all tiles in these two rounds, so nothing is worked out twice
       python -m pipeline.life.roads --publish    moves all that is there to the viewer at once, in place of what was there
ways.py       which mapped roads carry traffic, joined up (once for the region)          painted.py    the lanes, stop bars and crosswalks streets/pack.py paints
lanes.py      where one drives along a road, between the parked cars                    turns.py      junctions: stops, signals, ways through, who gives way
bikes.py      bicycle lanes and paths                                                 buses.py      routes and stops on the lanes
heights.py    how high the drawn surface lies                                           roads_check.py, roads_look.py      proof and pictures"""
import json, pickle, sys, time, geopandas, numpy as np, shapely
from functools import lru_cache
from pipeline.common import parts
from pipeline.common.grid import OUT, SRC, WORK, parse
from pipeline.life import table
from pipeline.life.buses import columns
from pipeline.life.heights import agree, lay
from pipeline.life.lanes import tile_of
from pipeline.life.painted import DIR, kept
from pipeline.life.turns import network, near, along, past, touch
from pathlib import Path
from types import SimpleNamespace
NONE, STAGE = 0xffffffff, DIR/'tiles'
def order(k):
    """The order of a tile's rows: ways through junctions behind the lanes they start from. The same in every process."""
    return (*rank(k[1]), 1, *rank(k[2])) if k[0] == 'w' else (*rank(k), 0)
def rank(k): return (1, *k[1:]) if k[0] == 'b' else (0, k[0], k[1], len(k[2]), *(k[2] or (0,)), k[3], k[4], k[5])
def sources(src):
    here = Path(__file__).parent; e, n = parse(src); t = near(src)
    return [here/f'{f}.py' for f in ('ways', 'painted', 'lanes', 'turns', 'bikes', 'buses', 'roads')]+[WORK/'vec'/f'{f}.parquet' for f in ('osm_roads', 'osm_routes', 'gtfs_lines', 'gtfs_stops')]+[here.parent/'streets/pack.py']+[WORK/'ways'/f'{q}.parquet' for q in t]+[WORK/'G9'/f'{q}.pkl' for q in t]+[OUT/l/f'{q}.bin' for l in ('cars', 'furniture') for q in t]
def own(src, lanes):
    """The keys of a tile's rows: roads that lie near each other come one after the other, which zips better."""
    where = place(0), place(1); at = lambda k: at(k[1]) if k[0] == 'w' else int(where[1][k[1]] if k[0] == 'b' else where[0][k[0]])
    return sorted((k for k, l in lanes.items() if l.owner == src), key=lambda k: (at(k), order(k)))
@lru_cache(2)
def place(which): from pipeline.life import bikes, ways; g = (ways.net, bikes.net)[which]()['geo']; c = shapely.get_coordinates(shapely.line_interpolate_point(g, .5, normalized=True)); return geopandas.GeoSeries(shapely.points(c)).hilbert_distance(total_bounds=(470000, 5430000, 530000, 5490000), level=14).to_numpy()
def rows(src): return kept('rows', src, sources(src), lambda: half(src)['keys'])
def half(src):
    """All of a tile's lanes but the numbers of the neighbours' lanes, as it was last made. sources() leaves out the drawn surfaces its heights come from, which no number hangs on: who wants a tile's own lanes makes them anew (fresh)."""
    def make():
        lanes, S, C = network(src); keys = own(src, lanes); cliffs = agree(C); (DIR/'cliffs').mkdir(exist_ok=True); (DIR/f'cliffs/{src}.json').write_text(json.dumps([c for c in cliffs if tile_of(*c[:2]) == src])); touch(lanes, src); L = [lanes[k] for k in keys]; past(L, src); P = [lay(l) for l in L]; who = {k: l.owner for k, l in lanes.items()}
        steep = {k for k, l, p in zip(keys, L, P) if l.kind == 1 and l.allow == 8 and abs(p[-1, 2]-p[0, 2]) > .6+.15*along(p[:, :2])[-1]}          # from a street up to the path on the bridge above it: on the map they only lie near each other
        keys, L, P = zip(*[x for x in zip(keys, L, P) if x[0] not in steep]) if len(steep) < len(keys) else ((), (), ())
        for l in L:
            l.next, l.foes = [x for x in l.next if x[0] not in steep], [x for x in l.foes if x[0] not in steep]
            if not l.next and l.allow == 8: l.end = 5
        for l in L: l.leg = l.way = None; l.strip = SimpleNamespace(chain=getattr(l.strip, 'chain', None))          # all buses.columns asks for, and only of lanes along roads
        return dict(keys=list(keys), lanes=L, laid=P, who=who)
    return kept('half', src, sources(src), make)
@lru_cache(12)
def last(src): return pickle.loads((DIR/f'half/{src}.pkl').read_bytes())
def there(t, k, p):
    """The row of tile t that is lane k and starts at p. A tile sees 250 m around itself: a long street's far junction may lie out of its sight, and it then counts the street's pieces one off from what their own tile does."""
    bare = lambda k: ('w', bare(k[1]), bare(k[2])) if k[0] == 'w' else k[:-1]; h = last(t); return next((i for i, (q, c) in enumerate(zip(h['keys'], h['laid'])) if bare(q) == bare(k) and np.hypot(*(c[0, :2]-p)) < .3), None)
def encode(src, keys, L, P, who, rows=rows):
    e0, n0 = parse(src); mid = np.array([e0+SRC/2, n0+SRC/2]); slot = {src: 0}; numbers = {src: {k: i for i, k in enumerate(keys)}}; lost = 0
    def ref(k, p=None):
        nonlocal lost
        if k is None: return NONE
        t = who[k]
        if t not in slot: slot[t] = len(slot); numbers[t] = {k: i for i, k in enumerate(rows(t))}
        i = numbers[t].get(k)
        if i is None and p is not None: i = there(t, k, p)
        if i is None: lost += 1; return NONE
        numbers[t][k] = i          # the buses and who gives way ask for it again, without its place
        return slot[t] << 24 | i
    first = np.cumsum([0]+[len(p) for p in P]); ends = [p[-1, :2] for p in P]; P = np.concatenate(P); q = np.round((P[:, :2]-mid)/.05); assert np.abs(q).max() < 32767, 'a lane leaves the range of the format'
    u1 = lambda v: np.clip(np.round(np.array(v, float)), 0, 255).astype('u1'); u4 = lambda v: np.array(v, 'u4'); start = lambda a: np.cumsum([0]+[len(x) for x in a]).astype('u4'); nx = [[(ref(k, p), f/sum(g for _, g in l.next)) for k, f in l.next] for l, p in zip(L, ends)]; nx = [[x for x in a if x[0] != NONE] for a in nx]; foes = [[(r, f) for k, _, _, f in l.foes if (r := ref(k)) != NONE] for l in L]
    more, routes = columns(L, ref)
    A = dict(first=first.astype('u4'), xz=np.c_[q[:, 0], -q[:, 1]].astype('i2'), y=np.round((P[:, 2]+50)/.025).astype('u2'), kind=u1([l.kind for l in L]), allow=u1([l.allow for l in L]), speed=u1([l.speed for l in L]), width=u1([l.width*10 for l in L]),
             left=u4([ref(l.left) for l in L]), right=u4([ref(l.right) for l in L]), against=u4([ref(l.against) for l in L]), next0=start(nx), next=u4([r for a in nx for r, _ in a]), share=u1([max(1, f*255) for a in nx for _, f in a]), end=u1([l.end for l in L]), sig=u1([l.sig for l in L]).reshape(-1, 3), turn=u1([l.turn for l in L]),
             foe0=start(foes), foe=u4([f[0] for a in foes for f in a]), foe_first=u1([f[1] for a in foes for f in a]), flow=u1([max(l.flow/10, 1) for l in L]), **more)
    return A, dict(near=list(slot)[1:], routes=routes), lost
def fresh(src): (DIR/f'half/{src}.pkl').unlink(missing_ok=True); return half(src)
def build(src, known=False):
    t = time.time(); h = last(src) if known else fresh(src); keys = h['keys']
    if not known and keys != rows(src): raise SystemExit(f'{src}: numbers its lanes otherwise than its neighbours were told')
    if not keys: stage(src, None); return print(src, 'no roads')
    A, note, lost = encode(src, keys, h['lanes'], h['laid'], h['who'], (lambda t: last(t)['keys']) if known else rows); size = stage(src, A, note)
    print(src, f"{len(keys)} lanes, {len(A['xz'])} points, {len(A['next'])} next, {len(A['foe'])} foes, {lost} refs lost, {size/1e3:.0f} KB, {zipped(src)/1e3:.0f} KB zipped, {time.time()-t:.1f} s")
def zipped(src): import gzip; return len(gzip.compress((STAGE/'roads'/f'{src}.bin').read_bytes(), 9))
def staged(f):
    """Runs f with tiles written to and read from STAGE."""
    old = parts.OUT, parts.WORK, table.OUT; parts.OUT = table.OUT = STAGE; parts.WORK = STAGE/'notes'
    try: return f()
    finally: parts.OUT, parts.WORK, table.OUT = old
def stage(src, A, note=None): return staged(lambda: table.write('roads', src, A, note))
def notes(): return json.loads((STAGE/'roads/index.json').read_text())['tiles']
def publish():
    """The whole stage takes the place of the published layer: rows are numbered anew in every build, so tiles of two builds do not fit together."""
    N = notes(); old = json.loads((OUT/'roads/index.json').read_text())['tiles'] if (OUT/'roads/index.json').exists() else {}
    for s in sorted({*N, *old}): f = STAGE/'roads'/f'{s}.bin'; parts.publish('roads', s, f.read_bytes() if f.exists() else b'', {}, N.get(s))
    print(len(N), 'tiles published')
if __name__ == '__main__':
    if '--publish' in sys.argv: publish()
    for s in [a for a in sys.argv[1:] if a[0] != '-']: t = time.time(); print(s, len(fresh(s)['keys']), f'lanes, {time.time()-t:.1f} s') if '--lanes' in sys.argv else build(s, '--number' in sys.argv)
