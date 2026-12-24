"""Collect landmarks/<slug>/landmark.json into the viewer's index. usage: python -m pipeline.common.landmarks"""
import json
from .grid import ROOT, OUT, WORK, world
def all(): return [json.loads(p.read_text()) | {'slug': p.parent.name} for p in sorted((ROOT/'landmarks').glob('*/landmark.json'))]
def replaced(): """Overture building ids (and part ids) that the generic building tiles must leave out."""; return {i for l in all() for i in l['replaces']}
def outline():
    """Union of the mapped outlines the landmarks stand in for, and of the plans in their "covers" (what the scan alone shows: heaps, ships, conveyors)."""
    import geopandas as gpd, pandas as pd, shapely
    g = pd.concat([gpd.read_parquet(WORK/'vec'/f'osm_{t}.parquet', columns=['id', 'geometry']) for t in ('buildings', 'building_parts')]); return shapely.union_all([*g.geometry[g.id.isin(replaced())], *[shapely.Polygon(c).buffer(0) for l in all() for c in l.get('covers', [])]])
def roofs(src):
    """Roofs a landmark draws on a building that stays generic (its "roof"): no unit, hatch or mast of rooftops.pack belongs there. Map polygons."""
    import shapely
    from .grid import parse, SRC
    e0, n0 = parse(src); return [p for l in all() for c in l.get('roof', []) if (p := shapely.Polygon(c).buffer(.5)).intersects(shapely.box(e0, n0, e0+SRC, n0+SRC))]
def over(src):
    """Where a landmark's own deck lies on what the scan took for ground (its "over"): the terrain stays below it and nothing grows there. In metres from the tile's corner."""
    import shapely
    from .grid import parse, SRC
    e0, n0 = parse(src); P = [shapely.Polygon(c).buffer(0) for l in all() for c in l.get('over', [])]; P = [shapely.transform(p, lambda c: c-[e0, n0]) for p in P if not p.is_empty]; return [p for p in P if p.intersects(shapely.box(0, 0, SRC, SRC))]
def low(src, reach=2.5):
    """What the landmarks in and around a source tile have within `reach` m of the ground, and the decks drawn by hand over a street (levels.json): no tree, car, lamp or bench belongs there (map polygon)."""
    import subprocess, numpy as np, shapely
    from .grid import parse, SRC, ORIGIN
    from .ground import height
    from .cuts import places
    subprocess.run(['node', 'tools/triangles.mjs', str(OUT/'landmarks'), str(WORK/'landmarks')], cwd=ROOT/'viewer', check=True)
    e0, n0 = parse(src); H = height(src); out = [d for *_, D in places(src, 20) for d in D]
    for l in all():
        p = WORK/'landmarks'/f"{l['slug']}.f32"
        if not p.exists() or max(e0-l['e'], l['e']-e0-SRC, n0-l['n'], l['n']-n0-SRC) > l['size']+20: continue
        T = np.fromfile(p, 'f4').reshape(-1, 3, 3).astype(float); T = np.stack([T[..., 0]+ORIGIN[0], ORIGIN[1]-T[..., 2], T[..., 1]], -1); c = T.mean(1)
        k = (c[:, 0] > e0-20) & (c[:, 0] < e0+SRC+20) & (c[:, 1] > n0-20) & (c[:, 1] < n0+SRC+20); T, c = T[k], c[k]
        if not len(T): continue
        g = H(c[:, 0], c[:, 1]); k = (T[..., 2].min(1) < g+reach) & (T[..., 2].max(1) > g+.12); out += list(shapely.buffer(shapely.convex_hull(shapely.multipoints(T[k][..., :2])), .1, quad_segs=1))
    return shapely.union_all(out) if out else shapely.Polygon()
if __name__ == '__main__':
    L = [l for l in all() if (OUT/'landmarks'/f"{l['slug']}.glb").exists()]; (OUT/'landmarks').mkdir(parents=True, exist_ok=True)
    (OUT/'landmarks/index.json').write_text(json.dumps([{'slug': l['slug'], 'size': l['size'], **dict(zip('xyz', world(l['e'], l['n'], 0)))} for l in L])); print(len(L), 'landmarks')
