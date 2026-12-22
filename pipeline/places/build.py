"""Street names and neighbourhoods for the whole city, for the HUD: viewer/public/tiles/places/places.bin
   python -m pipeline.places.build

Layout: u32 header length, header JSON {names, areas, lineWords, junctions} (space-padded to even), then int16:
lines as [name, n, x,z * n], then junctions as [x, z, nameA, nameB]. x,z are world metres."""
import json, re
import numpy as np, geopandas as gpd, shapely
from ..common.grid import WORK, OUT, ORIGIN

SUFFIX = {'AV': 'Ave'}

def pretty(s):
    def word(w):
        if w in ('N', 'S', 'E', 'W', 'NE', 'NW', 'SE', 'SW'): return w
        if re.match(r'\d', w): return w.lower()
        if w.startswith('MC') and len(w) > 2: return 'Mc' + w[2:].capitalize()
        return SUFFIX.get(w, w.title())
    return ' '.join(map(word, s.split()))

def xz(g):
    c = shapely.get_coordinates(g)
    return np.round(np.c_[c[:, 0] - ORIGIN[0], ORIGIN[1] - c[:, 1]]).astype(int)

def main():
    st = gpd.read_parquet(WORK/'vec/city_public_streets.parquet').explode(index_parts=False)
    st['name'] = st.hblock.str.replace(r'^\d+(-\d+)?\s+', '', regex=True).str.strip()
    st = st[~st.name.isin(['UNNAMED ST', 'ST', ''])]
    names = sorted(st.name.unique()); idx = {n: i for i, n in enumerate(names)}
    lines = []
    for name, g in st.groupby('name'):
        m = shapely.line_merge(shapely.multilinestrings(g.geometry.values))
        for part in shapely.get_parts(shapely.simplify(m, 2)):
            p = xz(part)
            p = p[np.r_[True, np.any(np.diff(p, axis=0) != 0, axis=1)]]
            if len(p) > 1: lines += [idx[name], len(p), *p.ravel().tolist()]
    # junctions: where two differently named streets meet; one per pair per 40 m (dual carriageways)
    geom, ids = st.geometry.values, st.name.map(idx).values
    a, b = shapely.STRtree(geom).query(geom, predicate='dwithin', distance=2)
    keep = ids[a] < ids[b]; a, b = a[keep], b[keep]
    pts = xz(shapely.get_point(shapely.shortest_line(geom[a], geom[b]), 0))
    seen, junctions = {}, []
    for (x, z), i, j in zip(pts.tolist(), ids[a].tolist(), ids[b].tolist()):
        near = seen.setdefault((i, j), [])
        if all(abs(x - u) + abs(z - v) > 40 for u, v in near):
            near.append((x, z)); junctions += [x, z, i, j]
    areas = gpd.read_parquet(WORK/'vec/city_local_area_boundary.parquet')
    areas = [[r['name'], xz(r.geometry.simplify(8).exterior).ravel().tolist()] for _, r in areas.iterrows()]
    head = json.dumps(dict(names=[pretty(n) for n in names], areas=areas, lineWords=len(lines), junctions=len(junctions) // 4),
                      separators=(',', ':')).encode()
    head += b' ' * (len(head) % 2)
    body = np.array(lines + junctions)
    assert np.abs(body).max() < 32768
    out = OUT/'places'; out.mkdir(parents=True, exist_ok=True)
    data = len(head).to_bytes(4, 'little') + head + body.astype('<i2').tobytes()
    (out/'places.bin').write_bytes(data)
    print(f'{len(names)} names, {len(junctions)//4} junctions, {len(areas)} areas, {len(data)/1000:.0f} KB')

if __name__ == '__main__': main()
