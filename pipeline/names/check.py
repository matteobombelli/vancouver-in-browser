"""python -m pipeline.names.check SRC [--sample N]: points on walls, normals to free ground, no overlapping frontages, no house called after a person;
a street door on nearly every building where anybody lives or works, with a number where one is recorded; then the counts."""
import sys, numpy as np, pandas as pd, geopandas as gpd, shapely
from pipeline.common.grid import WORK
from pipeline.names.build import Area
from pipeline.names.text import clean

def main(src, sample=0):
    A = Area(src); row = dict(zip(A.bid, range(len(A.bid))))
    n = pd.read_parquet(WORK/'names'/f'{src}_names.parquet'); d = pd.read_parquet(WORK/'names'/f'{src}_doors.parquet'); bad = []
    edge = shapely.boundary(A.geom)
    for what, t in (('names', n), ('doors', d)):
        if not len(t): continue
        assert t.bid.isin(A.bid[A.mine]).all(), f'{what}: a bid that is not this tile\'s'
        i = t.bid.map(row).to_numpy(); xy = t[['x', 'y']].to_numpy(); nv = t[['nx', 'ny']].to_numpy()
        off = shapely.distance(edge[i], shapely.points(xy)); out = shapely.points(xy+nv*1.5)
        shut = np.zeros(len(t), bool); shut[A.tree.query(out, predicate='intersects')[0]] = True
        inward = ~shapely.intersects(A.geom[i], shapely.points(xy-nv*.4))
        unit = np.abs(np.hypot(*nv.T)-1) > 1e-3
        for label, m in (('off the wall', off > .3), ('faces something', shut), ('normal not outward', inward), ('normal not unit', unit)):
            if m.any(): bad.append(f'{what}: {m.sum()} {label}')
    over = 0
    s = n[n.role == 'shop'].copy()
    s['off'] = s.x*s.nx+s.y*s.ny; s['t'] = -s.x*s.ny+s.y*s.nx
    for _, g in s.groupby([s.bid, s.nx.round(2), s.ny.round(2)]):
        g = g.sort_values('t')
        t, w, o = g.t.to_numpy(), g.width.to_numpy(), g.off.to_numpy()
        over += int(((np.diff(t) < (w[1:]+w[:-1])/2-.05) & (np.abs(np.diff(o)) < .3)).sum())
    if over: bad.append(f'{over} overlapping frontages')
    if len(n) and (n.name.str.len() > 28).any(): bad.append('a name over 28 characters')
    # where people live or work: a door, and a number on it
    lived = A.mine & (A.area >= 90) & (A.high > 2.5) & ~np.isin(A.cls, ['garage', 'garages', 'shed', 'roof', 'parking', 'greenhouse', 'carport', 'hangar', 'barn', 'farm_auxiliary', 'transportation', 'service', 'storage_tank', 'boathouse']); front = d[d.kind.isin(['home', 'main', 'shop'])]
    has, said = np.isin(A.bid[lived], front.bid), np.isin(A.bid[lived], front.bid[front.number > 0]); print(f'  {lived.sum()} buildings to live or work in: {has.mean() if len(has) else 1:.0%} have a street door, {said.mean() if len(said) else 1:.0%} with a number')
    if lived.sum() > 60 and has.mean() < .85: bad.append('too few buildings with a door')
    if (own := n.name.str.contains(r'\bResidence$') & n.source.eq('dnv')).any(): bad.append(f'{own.sum()} houses named after a person')
    # share of the survey's storefronts that made it onto a wall
    e, nn = map(int, src.split('_'))
    sf = A.load('city_storefronts_inventory').sort_values('year_recorded').drop_duplicates('store_id', keep='last')
    pts = sf.geometry.values; h = A.hits(pts, 10); mine = (h >= 0) & A.mine[h]
    inside = (sf.geometry.x >= e) & (sf.geometry.x < e+1500) & (sf.geometry.y >= nn) & (sf.geometry.y < nn+1500)
    kept = 0; total = int(mine.sum())
    have = n[n.source.str.contains('survey')]
    for b, name in zip(A.bid[h[mine]], sf.business_name.fillna('')[mine]):
        c = 'For Lease' if name.lower().startswith('vacant') else clean(name)
        x = have[have.bid == b]
        kept += bool(len(x)) and (c in set(x.name) or (x.role == 'shop').any())
    print(f'{src}: {len(n)} names, {len(d)} doors ({int(d.real.sum())} real)')
    print('  source', n.source.value_counts().to_dict()); print('  role', n.role.value_counts().to_dict()); print('  kind', n.kind.value_counts().to_dict())
    print('  doors', d.kind.value_counts().to_dict())
    shop = have[have.role == 'shop']
    listed = n[n.source.str.contains('osm')]; print(f'  mapped shops and offices: {len(listed)}, {(listed.role == "shop").sum()} with a sign of their own')
    print(f'  survey rows placed but not on the street: {(have.role != "shop").sum()}')
    print(f'  survey: {total} storefronts in this tile\'s buildings (of {int(inside.sum())} in the tile), {len(shop)} shop frontages from them ({len(shop)/max(total, 1):.0%})')
    if sample:
        print(n[n.role != 'upstairs'].sample(min(sample, (n.role != 'upstairs').sum()), random_state=5)[['name', 'kind', 'role', 'number', 'street', 'width', 'source']].to_string(index=False))
    print('  FAIL: '+'; '.join(bad) if bad else '  checks pass')
    return not bad

if __name__ == '__main__':
    a = sys.argv[1:]; sys.exit(0 if main(a[0], int(a[a.index('--sample')+1]) if '--sample' in a else 0) else 1)
