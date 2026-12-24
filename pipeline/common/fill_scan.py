"""Fills pieces of land the survey left out (the closed Capilano watershed behind West Vancouver): the ground from the 30 m heights of the backdrop, fitted to the scan along the seam, with the points of the nearest wooded
leaf standing on it. So the hills go on at their true height; every tree there is INVENTED. usage: python -m pipeline.common.fill_scan SRC [SRC ...]     run after fetch_scan; pieces with points of their own stay as they are"""
import os, sys, numpy as np, geopandas as gpd, shapely
from scipy import ndimage as nd
from pipeline.common.grid import LEAF, SRC, WORK, leaves, parse
from pipeline.common.scan import DIR, REC, TALL, read
CELL, LAND = 25, 15                      # metres: a cell without any point is filled where the land is higher than LAND
def coarse():
    from pipeline.backdrop.fetch import BOX, R
    z = nd.gaussian_filter(np.nan_to_num(np.load(WORK/'D8/dem.npz')['z'], nan=0.), .6); return lambda x, y: nd.map_coordinates(z, [(BOX[3]-np.asarray(y))/R-.5, (np.asarray(x)-BOX[0])/R-.5], order=1, mode='nearest')

def wooded(e, n):
    """Is this leaf surveyed all over, without water, and forest for the most part?"""
    f = DIR/f'{e}_{n}.npy'
    if not f.exists() or not len(q := np.load(f, mmap_mode='r')) or (q['c'] == 9).any(): return False
    k = np.bincount(np.minimum(q['y']//2500, 19).astype(int)*20+np.minimum(q['x']//2500, 19), minlength=400); return k.min() > 200 and (q['c'] == 2).mean() < .35

def main(src):
    H = coarse(); e0, n0 = parse(src); n = SRC//CELL; M = 4; N = n+2*M; c = lambda v, o: ((v-o)//CELL).astype(int)+M           # cells of the tile and M around it
    p = read(src, M*CELL-1); i, j = c(p.y, n0), c(p.x, e0); have = np.zeros((N, N), int); np.add.at(have, (i, j), 1); g = p.classification == 2
    s, k = np.zeros((N, N)), np.zeros((N, N)); np.add.at(s, (i[g], j[g]), p.z[g]-H(p.x[g], p.y[g])); np.add.at(k, (i[g], j[g]), 1); known = k > 20; off = s/np.maximum(k, 1)
    a = (np.arange(N)-M+.5)*CELL; X, Y = np.meshgrid(a+e0, a+n0); empty = (have == 0) & (H(X, Y) > LAND); 
    w = gpd.read_parquet(WORK/'vec/osm_water.parquet', columns=['geometry'], bbox=(e0-200, n0-200, e0+SRC+200, n0+SRC+200)).geometry; w = w[w.geom_type.str.contains('Polygon')].buffer(8).union_all()       # a lake has no points either
    if not w.is_empty: empty &= ~shapely.intersects(w, shapely.box(X-CELL/2, Y-CELL/2, X+CELL/2, Y+CELL/2))
    empty[:M] = empty[-M:] = False; empty[:, :M] = empty[:, -M:] = False
    if empty.sum() < 20: return print(src, 'nothing to fill')
    # what the scan's ground is off the coarse one: as at the seam, 250 m on the usual difference
    d, at = nd.distance_transform_edt(~known, return_indices=True); w = np.exp(-d*CELL/120); usual = np.median(off[known]); D = nd.gaussian_filter(off[tuple(at)]*w+usual*(1-w), 1.5)
    x0, y0 = next(o for o in sorted(((e0+i*LEAF, n0+j*LEAF) for i in range(-6, 9) for j in range(-6, 9)), key=lambda o: np.hypot(o[0]-e0-LEAF, o[1]-n0-LEAF)) if wooded(*o)); q = read((x0, y0, x0+LEAF, y0+LEAF)); from pipeline.common.ground import bare
    up = q.z-bare(f'{x0-(x0-e0) % SRC}_{y0-(y0-n0) % SRC}')(q.x, q.y)                                     # height over its own ground
    raw = np.load(DIR/f'{x0}_{y0}.npy', mmap_mode='r'); keep = up > -1
    for l in leaves(src):
        a, b = parse(l); m = empty[c(np.array([b+.1]), n0)[0]:c(np.array([b+LEAF-.1]), n0)[0]+1, c(np.array([a+.1]), e0)[0]:c(np.array([a+LEAF-.1]), e0)[0]+1]
        if m.mean() < .02: continue
        x, y = raw['x']/100, raw['y']/100; k = keep & m[np.minimum(y//CELL, m.shape[0]-1).astype(int), np.minimum(x//CELL, m.shape[1]-1).astype(int)]; r = np.zeros(int(k.sum()), TALL)
        for name in REC.names: r[name] = raw[name][k]
        X, Y = x[k]+a, y[k]+b; z = H(X, Y)+nd.map_coordinates(D, [(Y-n0)/CELL+M-.5, (X-e0)/CELL+M-.5], order=1, mode='nearest')+up[k]; r['z'] = np.clip(np.round((z+50)*100), 0, None)
        own = np.load(DIR/f'{l}.npy'); t = np.zeros(len(own), TALL)
        for name in REC.names: t[name] = own[name]
        r = np.concatenate([t, r]); r = r if r['z'].max() > 65535 else r.astype(REC); np.save(o := DIR/f'.{l}.tmp.npy', r); os.replace(o, DIR/f'{l}.npy'); print(l, f'{m.mean():.0%} filled, {k.sum()/1e6:.1f} M points, ground {z[raw["c"][k] == 2].min():.0f} to {z[raw["c"][k] == 2].max():.0f} m')
    print(src, f'trees from {x0}_{y0}; the coarse heights are {usual:.1f} m off there')
if __name__ == '__main__':
    for s in sys.argv[1:]: main(s)
