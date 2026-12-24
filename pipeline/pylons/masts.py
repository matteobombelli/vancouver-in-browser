"""Radio masts that stand on the ground, from OpenStreetMap and the scan. Those on a roof are left out: they are part of the building there."""
import numpy as np, geopandas as gpd, shapely
from functools import lru_cache
from types import SimpleNamespace
from pipeline.common.footprints import footprints
from pipeline.common.grid import WORK
from pipeline.pylons.fit import cloud
from pipeline.pylons.lines import tags, tile
LATTICE, POLE = 'mast', 'monopole'
@lru_cache(1)
def known():
    g = gpd.read_parquet(WORK/'vec/osm_infrastructure.parquet', columns=['id', 'class', 'source_tags', 'geometry']); g = g[g['class'].isin(['communication_tower', 'mobile_phone_tower'])].sort_values('id')
    return [(q.id, np.array(q.geometry.centroid.coords[0]), t) for q in g.itertuples() if not (t := tags(q.source_tags)).get('power') and t.get('location') != 'roof' and t.get('man_made') != 'chimney' and t.get('tower:construction') != 'building']

def fit(xy, t):
    """The slender thing nearest to xy that the scan shows -> place, height, half widths at the foot and near the top, levels where antennas stand out; None if there is none.
    The shaft gives few points and the antennas at its head many, so it is found by a top that is narrow and stands free of what is round it."""
    c = cloud(xy, 16)
    if c is None: return None
    x, y, z, a, base = c; best = None; k = a > 5; x, y, a = x[k], y[k], a[k]
    if len(x) < 15: return None
    for cx in np.arange(-10, 10.1, .5):
        for cy in np.arange(-10, 10.1, .5):
            r = np.hypot(x-cx, y-cy)
            for wide in (1.6, 2.7):                            # antennas on the pole itself, or on a platform round it
                h = np.sort(a[r < wide])
                if np.hypot(cx, cy) > 10 or len(h) < 8 or h[-3] < 12: continue
                top = h[-3]; free = ((r > wide+1.2) & (r < wide+4.2) & (a > .62*top) & (a < top+4)).sum(); head = (r < wide+.7) & (a > .62*top) & (a < top+4); shaft = np.count_nonzero(np.bincount(a[(r < 1.) & (a <= top)].astype(int)))
                s = shaft+min(head.sum(), 40)*.4+.3*top-max(1.2*free, 0 if wide < 2 else 3)-.35*np.hypot(cx, cy)
                if best is None or s > best[0]: best = (s, cx, cy, top)
    if best is None or best[0] < 14: return None
    s, cx, cy, top = best; r = np.hypot(x-cx, y-cy); m = (r < 3.2) & (a > .5*top); cx, cy = float((np.percentile(x[m], 10)+np.percentile(x[m], 90))/2), float((np.percentile(y[m], 10)+np.percentile(y[m], 90))/2)
    r = np.hypot(x-cx, y-cy); q = np.maximum(np.abs(x-cx), np.abs(y-cy)); top = float(a[(r < 3) & (a < top+4)].max()); part = lambda lo, hi, far: (lambda v: float(np.percentile(v, 75)) if len(v) > 7 else 0.)(q[(a > lo*top) & (a < hi*top) & (r < far)])
    out = np.bincount((a[(r > .6) & (r < 3.4) & (a > .4*top) & (a < top+.5)]/1.5).astype(int), minlength=90); levels = []
    while len(levels) < 4 and out.max() >= 7: j = int(out.argmax()); levels.append((round(min(j*1.5+.75, top-.9), 1), int(out[j]))); out[max(j-1, 0):j+2] = 0
    return SimpleNamespace(at=xy+[cx, cy], ground=base, top=top, foot=part(.2, .45, 3.), neck=part(.5, .75, 2.), levels=sorted(levels, reverse=True), score=round(float(s), 1))

@lru_cache(None)
def masts(src):
    """The masts of a tile, as pack.py draws them."""
    F = footprints(src).geometry.values; out = []
    for id_, xy, t in known():
        if tile(xy) != src or shapely.contains_xy(F, *xy).any(): continue
        m = fit(xy, t)
        if m is None or shapely.contains_xy(F, *m.at).any() or any(np.hypot(*(m.at-q.at)) < 3 for q in out): continue
        con = t.get('tower:construction', '')
        if not con and m.neck > 1.6: continue                                          # a conifer beside a mapped mast that the scan does not show
        m.id = id_; m.guyed = 'guyed' in con; m.plain = con == 'concealed'; m.kind = LATTICE if 'lattice' in con or (con not in ('freestanding', 'tube', 'monopole', 'concealed') and m.neck > .6 and m.foot > .9) else POLE
        usual = .35 if m.guyed else np.clip(m.top*.045, .8, 3.); m.foot = usual if not usual*.6 < m.foot < usual*1.6 else m.foot; m.neck = .35 if m.guyed else float(np.clip(m.neck, .35, min(1.1, m.foot*.7))); out.append(m)
    return out
