"""The high-voltage lines as OpenStreetMap has them: supports (nodes) and the spans between them. Small tables, read whole."""
import json, numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from types import SimpleNamespace
from scipy.spatial import cKDTree
from pipeline.common.grid import SRC, WORK
TOWER, POLE, GANTRY = 'tower', 'pole', 'gantry'
KIND = {'power_tower': TOWER, 'communication_tower': TOWER, 'mobile_phone_tower': TOWER, 'power_pole': POLE, 'portal': GANTRY, 'terminal': GANTRY}
tile = lambda p: f'{int(p[0]//SRC)*SRC}_{int(p[1]//SRC)*SRC}'
tags = lambda s: json.loads(s) if isinstance(s, str) else dict(s or {})

def circuits(t):
    """Voltages of the three-wire circuits of a line, without the town's low-voltage wires that hang on the same poles."""
    v = [int(x) for x in (t.get('voltage') or '').split(';') if x.strip().isdigit()]; cables = [int(x) for x in (t.get('cables') or '').split(';') if x.strip().isdigit()]
    if len(v) == 1 and sum(cables) >= 6: v = v*(sum(cables)//3)
    return [x for x in v if x >= 25000]

@lru_cache(1)
def graph():
    """-> nodes (list: xy, kind, id, tags, near = {other node: volts of each circuit between them}, line = names of its lines)."""
    g = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet', columns=['id', 'class', 'source_tags', 'geometry'])
    p = g[g['class'].isin(KIND)].sort_values('id'); xy = shapely.get_coordinates(shapely.centroid(p.geometry.values)); kd = cKDTree(xy); cls, pid, ptags = p['class'].values, p['id'].values, p.source_tags.values
    L = g[g['class'] == 'power_line'].sort_values('id'); nodes, at = [], {}
    def node(v, end, gap, volts):
        d, k = kd.query(v); key = int(k) if d < .3 else (round(v[0], 1), round(v[1], 1))
        if d >= .3 and not end and (gap < 40 or volts > 100000): return None           # a bend in the drawing, not a support
        if key not in at:
            at[key] = len(nodes); t = tags(ptags[k]) if d < .3 else {}
            nodes.append(SimpleNamespace(i=len(nodes), xy=xy[k] if d < .3 else v, kind=KIND[cls[k]] if d < .3 else GANTRY if end else POLE, id=str(pid[k]) if d < .3 else f'{v[0]:.1f}_{v[1]:.1f}', tags=t, near={}, line=set()))
        return at[key]
    for s, q in zip(L.source_tags, L.geometry):
        t = tags(s); C = circuits(t); known = 'voltage' in t
        if t.get('line') or t.get('location') == 'underground' or (known and not C): continue
        for part in shapely.get_parts(q):
            c = shapely.get_coordinates(part); held = kd.query(c)[0] < .3
            if not known:
                k = kd.query(c)[1][held]
                if not (cls[k] == 'power_tower').any(): continue                     # wires inside a yard
                C = [69000]
            S = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; on = S[held] if held.any() else np.array([-1e9])
            gaps = [min([abs(x-S[j]) for x in on] or [1e9]) for j in range(len(c))]
            ids = [node(v, j in (0, len(c)-1), gaps[j], max(C)) for j, v in enumerate(c)]; ids = [i for i in ids if i is not None]
            for a, b in zip(ids[:-1], ids[1:]):
                if a == b or np.hypot(*(nodes[a].xy-nodes[b].xy)) < 5: continue
                for x, y in ((a, b), (b, a)): nodes[x].near.setdefault(y, []).extend(C); nodes[x].line.add(t.get('ref') or '?')
    for n in nodes:                                                                  # across the line: at right angles to the two spans that run on most nearly straight
        U = [(nodes[k].xy-n.xy)/np.hypot(*(nodes[k].xy-n.xy)) for k in sorted(n.near)]
        if not U: n.along = np.array([1., 0]); n.bend = 0.; continue
        best = min(((u@v, i, j) for i, u in enumerate(U) for j, v in enumerate(U[:i])), default=None)
        d = U[best[1]]-U[best[2]] if best and best[0] < -.2 else U[0]; d = d/np.hypot(*d); n.along = d if d[0] > 0 or (d[0] == 0 and d[1] > 0) else -d; n.bend = 180-np.degrees(np.arccos(np.clip(best[0], -1, 1))) if best else 0.
        n.volts = max(max(v) for v in n.near.values())
    return [n for n in nodes]
