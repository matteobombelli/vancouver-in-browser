"""Collect landmarks/<slug>/landmark.json into the viewer's index. usage: python -m pipeline.common.landmarks"""
import json
from .grid import ROOT, OUT, WORK, world
def all(): return [json.loads(p.read_text()) | {'slug': p.parent.name} for p in sorted((ROOT/'landmarks').glob('*/landmark.json'))]
def replaced(): """Overture building ids (and part ids) that the generic building tiles must leave out."""; return {i for l in all() for i in l['replaces']}
def outline():
    """Union of the mapped outlines the landmarks stand in for."""
    import geopandas as gpd, pandas as pd
    g = pd.concat([gpd.read_parquet(WORK/'vec'/f'osm_{t}.parquet', columns=['id', 'geometry']) for t in ('buildings', 'building_parts')]); return g.geometry[g.id.isin(replaced())].union_all()
if __name__ == '__main__':
    L = [l for l in all() if (OUT/'landmarks'/f"{l['slug']}.glb").exists()]; (OUT/'landmarks').mkdir(parents=True, exist_ok=True)
    (OUT/'landmarks/index.json').write_text(json.dumps([{'slug': l['slug'], 'size': l['size'], **dict(zip('xyz', world(l['e'], l['n'], 0)))} for l in L])); print(len(L), 'landmarks')
