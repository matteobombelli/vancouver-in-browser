"""The road network moving traffic drives on -> viewer/public/tiles/roads/SRC.bin (docs/LIFE.md says what is in it).
usage: python -m pipeline.life.roads SRC ...      after streets, bridges, furniture and cars of the tile and those around it; written to data/work/life/roads/tiles
       python -m pipeline.life.roads --publish    moves all that is there to the viewer at once, in place of what was there
ways.py       which mapped roads carry traffic, joined up (once for the region)          painted.py    the lanes, stop bars and crosswalks streets/pack.py paints
lanes.py      where one drives along a road, between the parked cars                    turns.py      junctions: stops, signals, ways through, who gives way
bikes.py      bicycle lanes and paths                                                 buses.py      routes and stops on the lanes
heights.py    how high the drawn surface lies                                           roads_check.py, roads_look.py      proof and pictures"""
import json, sys, time, geopandas, numpy as np, shapely
from functools import lru_cache
from pipeline.common import parts
from pipeline.common.grid import OUT, SRC, WORK, parse
from pipeline.life import table
from pipeline.life.buses import columns
from pipeline.life.heights import agree, lay
from pipeline.life.lanes import tile_of
from pipeline.life.painted import DIR, kept
from pipeline.life.turns import network, near, along, touch
from pathlib import Path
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
def rows(src): return kept('rows', src, sources(src), lambda: own(src, network(src)[0]))
def encode(src, lanes, keys):
    e0, n0 = parse(src); mid = np.array([e0+SRC/2, n0+SRC/2]); slot = {src: 0}; numbers = {src: {k: i for i, k in enumerate(keys)}}; lost = 0
    def ref(k):
        nonlocal lost
        if k is None: return NONE
        t = lanes[k].owner
        if t not in slot: slot[t] = len(slot); numbers[t] = {k: i for i, k in enumerate(rows(t))}
        i = numbers[t].get(k)
        if i is None: lost += 1; return NONE
        return slot[t] << 24 | i
    L = [lanes[k] for k in keys]; P = [lay(l) for l in L]; first = np.cumsum([0]+[len(p) for p in P]); P = np.concatenate(P); q = np.round((P[:, :2]-mid)/.05); assert np.abs(q).max() < 32767, 'a lane leaves the range of the format'
    u1 = lambda v: np.clip(np.round(np.array(v, float)), 0, 255).astype('u1'); u4 = lambda v: np.array(v, 'u4'); start = lambda a: np.cumsum([0]+[len(x) for x in a]).astype('u4'); nx = [[(ref(k), f/sum(g for _, g in l.next)) for k, f in l.next] for l in L]; nx = [[x for x in a if x[0] != NONE] for a in nx]; foes = [[(ref(k), f) for k, _, _, f in l.foes] for l in L]
    more, routes = columns(L, ref)
    A = dict(first=first.astype('u4'), xz=np.c_[q[:, 0], -q[:, 1]].astype('i2'), y=np.round((P[:, 2]+50)/.025).astype('u2'), kind=u1([l.kind for l in L]), allow=u1([l.allow for l in L]), speed=u1([l.speed for l in L]), width=u1([l.width*10 for l in L]),
             left=u4([ref(l.left) for l in L]), right=u4([ref(l.right) for l in L]), against=u4([ref(l.against) for l in L]), next0=start(nx), next=u4([r for a in nx for r, _ in a]), share=u1([max(1, f*255) for a in nx for _, f in a]), end=u1([l.end for l in L]), sig=u1([l.sig for l in L]).reshape(-1, 3), turn=u1([l.turn for l in L]),
             foe0=start(foes), foe=u4([f[0] for a in foes for f in a]), foe_first=u1([f[1] for a in foes for f in a]), flow=u1([max(l.flow/10, 1) for l in L]), **more)
    return A, dict(near=list(slot)[1:], routes=routes), lost
def build(src):
    t = time.time(); lanes, S, C = network(src); keys = own(src, lanes)
    if keys != kept('rows', src, sources(src), lambda: keys): raise SystemExit(f'{src}: numbers its lanes otherwise than its neighbours were told')
    if not keys: stage(src, None); return print(src, 'no roads')
    cliffs = agree(C); (DIR/'cliffs').mkdir(exist_ok=True); (DIR/f'cliffs/{src}.json').write_text(json.dumps([c for c in cliffs if tile_of(*c[:2]) == src])); touch(lanes, src); A, note, lost = encode(src, lanes, keys); size = stage(src, A, note)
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
    for s in sys.argv[1:]: publish() if s == '--publish' else build(s)
