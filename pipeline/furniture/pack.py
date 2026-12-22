"""Street furniture for the whole city: python -m pipeline.furniture.pack
data/work/G14/all.parquet holds every item; y = NaN there means no LiDAR for that spot yet. Only items with a
known height are shipped. Ground comes from data/raw/slice_las/E_N.las (the slice uses the relabelled copy)."""
import json, time, numpy as np, pandas as pd, geopandas as gpd, shapely, laspy
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from pipeline.common.grid import RAW, WORK, OUT, SRC, SLICE, parse, world

ORIGIN, SCALE = (-7600, -10, -6800), 0.02
KINDS = ['lamp', 'post', 'signal', 'beacon', 'hydrant', 'bench', 'bus_stop', 'waste_basket', 'bicycle_parking', 'bollard', 'post_box']
CAPS = {'Blue': 1, 'Green': 2, 'Yellow': 3, 'Red': 4, 'White/Blue': 5}
HALF = dict(motorway=7, trunk=8, primary=8, secondary=7, tertiary=6.5, residential=5, unclassified=5, living_street=4, service=2.5)

def vec(name): return gpd.read_parquet(WORK/f'vec/{name}.parquet')

def roads():
    """Vehicle roads with a carriageway half-width estimate (OSM width tag where sane, else by class)."""
    r = vec('osm_roads'); r = r[r['class'].isin(HALF) & ~r.is_tunnel & ~r.is_under_construction].reset_index(drop=True)
    w = pd.to_numeric(r.width, errors='coerce')
    r['half'] = np.where((w >= 4) & (w <= 30), w/2, r['class'].map(HALF))
    r.loc[r.subclass == 'alley', 'half'] = 2.0
    return r

def toward(xy, lines, tree):
    """Nearest road for each point: (index, nearest point on it, distance)."""
    p = shapely.points(xy); i = tree.nearest(p); sl = shapely.shortest_line(p, lines[i])
    near = shapely.get_coordinates(sl).reshape(-1, 2, 2)[:, 1]
    return i, near, np.hypot(*(near-xy).T)

def compass(d): return np.degrees(np.arctan2(d[:, 0], d[:, 1])) % 360

def signals(r):
    """A pole and mast arm per approach, on the far right corner as the approaching driver sees it."""
    s = vec('city_traffic_signals'); major = r[~r['class'].isin(['service'])].reset_index(drop=True)
    lines, tree = major.geometry.values, shapely.STRtree(major.geometry.values); out = []
    for c, typ in zip(shapely.get_coordinates(s.geometry), s['type'].fillna('').astype(str)):   # ~1000 intersections
        ring = shapely.LineString(shapely.get_coordinates(shapely.Point(c).buffer(18, 8).exterior))
        legs = []   # [unit vector outward, half width]
        for k in tree.query(ring, predicate='intersects'):
            for q in shapely.get_coordinates(shapely.intersection(lines[k], ring)):
                u = (q-c)/np.linalg.norm(q-c); h = major.half[k]
                same = next((l for l in legs if l[0] @ u > 0.85), None)
                if same is None: legs.append([u, h])
                else: same[1] = max(same[1], h)
        if not legs: continue
        if typ == 'RRFB' or typ.startswith(('Pedestrian', 'Special')):   # only the main road is signalled
            top = max(l[1] for l in legs); main = [l for l in legs if l[1] == top][:2]
        else: main = legs
        for u, h in main:
            d = -u; right = np.array([d[1], -d[0]])
            cross = max([l[1] for l in legs if abs(l[0] @ u) < 0.75], default=4)
            p = c + d*(cross+1.0) + right*(h+0.8)
            arm = min(max(h*1.2, 3), 12)
            kind = 'beacon' if typ == 'RRFB' else 'signal'
            out.append((p[0], p[1], kind, compass(-right[None])[0], 3.0 if kind == 'beacon' else 6.5, round(arm*10)))
    return pd.DataFrame(out, columns=['e', 'n', 'kind', 'heading', 'height', 'seed'])

def items(r):
    lines, tree = r.geometry.values, shapely.STRtree(r.geometry.values); parts = []
    def add(g, kind, height, seed=None):
        xy = shapely.get_coordinates(g.geometry)
        _, near, _ = toward(xy, lines, tree)
        rnd = ((xy[:, 0]*73 + xy[:, 1]*151).astype(np.int64) % 256)
        parts.append(pd.DataFrame(dict(e=xy[:, 0], n=xy[:, 1], kind=kind, heading=compass(near-xy), height=height,
                                       seed=rnd if seed is None else seed)))
    lamp = vec('city_street_lighting_poles'); add(lamp, 'lamp', np.nan)
    h = vec('city_water_hydrants'); add(h, 'hydrant', 0.75, h.color.map(CAPS).fillna(0).to_numpy())
    o = vec('osm_infrastructure'); o = o[o.geom_type == 'Point']
    for cls, ht in dict(bench=0.85, bus_stop=2.7, waste_basket=1.0, bicycle_parking=0.85, bollard=0.9, post_box=1.2).items():
        add(o[o['class'] == cls], cls, ht)
    return pd.concat(parts + [signals(r)], ignore_index=True)

def defaults(t, r):
    """Lamp height where the LiDAR says nothing: 9 m on arterials, 7.5 m elsewhere; short posts on Water Street."""
    st = vec('city_public_streets'); m = (t.kind == 'lamp').to_numpy(); xy = t.loc[m, ['e', 'n']].to_numpy().copy()
    i, _, _ = toward(xy, st.geometry.values, shapely.STRtree(st.geometry.values))
    h = np.where(st.streetuse.to_numpy()[i] == 'Residential', 7.5, 9.0)
    water = r[r['name'] == 'Water Street']
    if len(water): h[toward(xy, water.geometry.values, shapely.STRtree(water.geometry.values))[2] < 14] = 4.2
    t.loc[m, 'height'] = h

def surfaces():
    for f in sorted((RAW/'slice_las').glob('*.las')):
        yield f.stem, (WORK/'slice/labelled.laz' if f.stem == SLICE else f)

def heights(t, r):
    """Fill y (ground or bridge deck) and measured lamp heights, one LiDAR tile at a time."""
    t['y'] = np.nan; t['measured'] = False
    bridges = r[r.is_bridge].reset_index(drop=True)
    for name, path in surfaces():
        e0, n0 = parse(name); N = SRC
        f = laspy.read(path); x, y, z = (np.asarray(v) for v in (f.x, f.y, f.z)); c = np.asarray(f.classification)
        cell = lambda px, py: (np.clip((py-n0).astype(int), 0, N-1), np.clip((px-e0).astype(int), 0, N-1))
        g = np.full((N, N), np.inf, 'f4'); m = c == 2; np.minimum.at(g, cell(x[m], y[m]), z[m].astype('f4'))
        dist, near = ndi.distance_transform_edt(~np.isfinite(g), return_indices=True); g = g[tuple(near)]
        inside = ((t.e >= e0) & (t.e < e0+N) & (t.n >= n0) & (t.n < n0+N)).to_numpy().copy()
        ids = np.flatnonzero(inside); xy = t.loc[ids, ['e', 'n']].to_numpy(); ij = cell(xy[:, 0], xy[:, 1])
        ground = g[ij].astype(float); ground[dist[ij] > 40] = np.nan     # open water, no ground for tens of metres
        live = (c != 7) & (c != 8); pts = np.c_[x, y][live]; pz = z[live]; pc = c[live]; kd = cKDTree(pts)
        # bridge decks: median return height over the nearest point of a bridge centreline
        if len(bridges):
            k, on, d = toward(xy, bridges.geometry.values, shapely.STRtree(bridges.geometry.values))
            for a in np.flatnonzero(d < bridges.half.to_numpy()[k]+2.5):
                q = kd.query_ball_point(on[a], 2.0)
                if len(q) > 5:
                    deck = np.percentile(pz[q], 50)
                    if not deck < ground[a]+3: ground[a] = deck
        t.loc[ids, 'y'] = ground
        # lamp height: top return within 1 m, unless there is canopy or wall around it
        lamp = np.flatnonzero((t.kind.to_numpy()[ids] == 'lamp') & np.isfinite(ground))
        tall = (pc != 6) & (pc != 2); tk = cKDTree(pts[tall]); tz = pz[tall]
        inner = tk.query_ball_point(xy[lamp], 1.2); outer = tk.query_ball_point(xy[lamp], 3.5)
        for a, q, o in zip(lamp, inner, outer):
            hag = tz[q]-ground[a]; hag = hag[(hag > 4) & (hag < 14)]
            if not len(hag): continue
            around = tz[o]-ground[a]
            if (around > 4).sum() - ((tz[q]-ground[a]) > 4).sum() > 8 or (around >= 14).any(): continue
            t.loc[ids[a], ['height', 'measured']] = [hag.max(), True]
    t.loc[(t.kind == 'lamp') & (t.height < 5), 'kind'] = 'post'

def clear(t, r):
    """Move poles that fall in a carriageway back to the kerb, and anything inside a building just outside it."""
    have = t.y.notna().to_numpy().copy()
    ids = np.flatnonzero(have & t.kind.isin(['lamp', 'post', 'signal', 'beacon', 'hydrant']).to_numpy())
    major = r[(r['class'] != 'service') & ~r.is_bridge].reset_index(drop=True); tree = shapely.STRtree(major.geometry.values)
    for _ in range(3):   # a few passes: leaving one road can enter the next at corners
        xy = t.loc[ids, ['e', 'n']].to_numpy().copy()
        p = shapely.points(xy); a, b = tree.query(p, predicate='dwithin', distance=9)
        sl = shapely.shortest_line(p[a], major.geometry.values[b]); on = shapely.get_coordinates(sl).reshape(-1, 2, 2)[:, 1]
        v = xy[a]-on; d = np.hypot(*v.T); depth = major.half.to_numpy()[b]-d
        o = np.lexsort((-depth, a)); first = o[np.r_[True, np.diff(a[o]) > 0]] if len(o) else o
        first = first[(depth[first] > 0.3) & (depth[first] < 5) & (d[first] > 0.2)]
        xy[a[first]] += v[first]/d[first, None]*(depth[first]+0.4)[:, None]
        t.loc[ids, ['e', 'n']] = xy
    fp = gpd.read_file(WORK/'slice/fp.gpkg').geometry.values; ft = shapely.STRtree(fp)
    all_ = np.flatnonzero(have); xy = t.loc[all_, ['e', 'n']].to_numpy().copy(); a, b = ft.query(shapely.points(xy), predicate='within')
    sl = shapely.shortest_line(shapely.points(xy[a]), shapely.boundary(fp[b])); on = shapely.get_coordinates(sl).reshape(-1, 2, 2)[:, 1]
    v = on-xy[a]; d = np.hypot(*v.T); ok = (d > 0.02) & (d < 4)
    xy[a[ok]] = on[ok] + v[ok]/d[ok, None]*0.3; t.loc[all_, ['e', 'n']] = xy

def write(t):
    s = t[t.y.notna()]
    rec = np.zeros(len(s), np.dtype([('x', '<i4'), ('y', '<i4'), ('z', '<i4'), ('kind', 'u1'), ('heading', 'u1'), ('height', 'u1'), ('seed', 'u1')]))
    for k, v, o in zip('xyz', world(s.e.to_numpy(), s.n.to_numpy(), s.y.to_numpy()), ORIGIN): rec[k] = np.round((v-o)/SCALE)
    rec['kind'] = s.kind.map(KINDS.index); rec['heading'] = np.round(s.heading/360*256).astype(int) % 256
    rec['height'] = np.clip(np.round(s.height/0.1), 0, 255); rec['seed'] = s.seed
    d = OUT/'furniture'; d.mkdir(parents=True, exist_ok=True); (d/'furniture.bin').write_bytes(rec.tobytes())
    json.dump(dict(file='furniture.bin', count=len(rec), stride=rec.itemsize, origin=ORIGIN, scale=SCALE,
                   fields=[[k, rec.dtype[k].str, rec.dtype.fields[k][1]] for k in rec.dtype.names],
                   units=dict(kind=KINDS, height=0.1, heading='256 steps, compass, direction the front or arm points',
                              seed='signal: arm length in 0.1 m; hydrant: cap colour 0 none ' + str(CAPS) + '; else random')),
              open(d/'furniture.json', 'w'))

if __name__ == '__main__':
    start = time.time(); r = roads(); t = items(r); defaults(t, r); heights(t, r); clear(t, r)
    t.to_parquet(WORK/'G14/all.parquet'); write(t)
    s = t[t.y.notna()]
    print('citywide', len(t), 'shipped', len(s), s.kind.value_counts().to_dict())
    print('lamps measured', int(s.measured.sum()), f'in {time.time()-start:.0f}s')
