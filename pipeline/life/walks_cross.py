"""Where people cross the roads, painted or not, for those who lay out lanes and stop bars: bands(tile) -> polygons from kerb to kerb, as wide as people walk there. From the finished tiles of life.walks, so that has to run before life.lanes; where a tile has none yet there are none."""
import numpy as np, shapely
from functools import lru_cache
from pipeline.common.grid import SRC, parse
from pipeline.life import table
CROSSING, LEAST = 3, .8          # as in walks_net.py; nobody's way is narrower than that to each side
@lru_cache(24)
def bands(t):
    T = table.read('walks', t)
    if not T: return np.zeros(0, object)
    e, n = parse(t); f = T['first'].astype(int); P = T['xz']*[.05, -.05]+[e+SRC/2, n+SRC/2]; b = T['band']/10.; out = []
    for i in np.flatnonzero(T['kind'] == CROSSING):
        p, w = P[f[i]:f[i+1]], b[f[i]:f[i+1]]; v = p[-1]-p[0]; L = np.hypot(*v)
        if L < 1: continue
        u = v/L; m = np.array([u[1], -u[0]]); l, r = min(-LEAST, np.median(w[:, 0])), max(LEAST, np.median(w[:, 1])); out.append(shapely.Polygon([p[0]+m*l, p[-1]+m*l, p[-1]+m*r, p[0]+m*r]))
    return np.array(out, object)
