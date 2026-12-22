"""Centerm and Vanterm: 14 ship-to-shore cranes, yard gantries, container stacks and the three ships alongside, all as the 2022 scan has them.
usage: python landmarks/port-cranes/build.py"""
import numpy as np, shapely, geopandas as gpd
from scipy import ndimage
from shapes import *
from pipeline.common.scan import read

m = Mesh(('paint', .65, .1, None), ('metal', .5, .4, None), ('lamp', .5, 0, (1., .9, .65)), ('beacon', .5, 0, (1.5, .05, .02)))
DARK, WIRE, YELLOW = (48, 50, 54), (90, 92, 96), (222, 170, 40)
RED, ORANGE = (196, 52, 38), (226, 106, 32)

# terminal: quay frame origin, boom heading, land/water rail t, colour, cranes (s, girder height, stowed back end, boom tip t, tip height if raised, A-frame top)
TERM = {
 'Centerm': ((492620, 5459420), 22.5, 296, 320, RED, [
    (-10, 58.5, 265, 392, None, 88), (202, 58.5, 264, 391, None, 88), (230, 51.5, 265, 330, 121, 77), (313, 49.5, 265, 387, None, 77),
    (403, 49.5, 264, 387, None, 77), (564, 55.5, 263, 389, None, 84), (604, 49.5, 256, 324, 104, 70)]),
 'Vanterm': ((494380, 5459380), 18, 232, 256, ORANGE, [
    (15, 59.5, 197, 328, None, 90), (109, 60, 197, 328, None, 90), (165, 49.5, 197, 325, None, 77.5), (360, 49.5, 199, 326, None, 77.5),
    (388, 52, 212, 268, 119, 77), (440, 49, 214, 266, 102, 70), (468, 47, 220, 266, 97, 69)])}
GROUND = 3.9

def crane(F, s, H, back, tip, raised, apex, tl, tw, col):
    """Legs on two rails, portal frames, the girder, boom and A-frame. F: u = towards the water, v = along the quay."""
    T = lambda a, b, r, c=col, k=0: F.tube((a[0], s+a[1], a[2]), (b[0], s+b[1], b[2]), r, c, k)
    box = lambda u0, u1, v0, v1, z0, z1, c, k=0, **kw: F.box(u0, u1, s+v0, s+v1, z0, z1, c, k, **kw)
    W = 10.5
    for v in (-W, W):
        for u in (tl, tw):
            box(u-.8, u+.8, v-.75, v+.75, GROUND+1.6, H-3, col)
            box(u-1.1, u+1.1, v-3.6, v+3.6, GROUND, GROUND+1.6, DARK, bottom=True)           # bogies
        box(tl, tw, v-.55, v+.55, 21.5, 23.5, col, bottom=True)                                # portal beam
        box(tl, tw, v-.6, v+.6, H-4.6, H-2.6, col, bottom=True)                                # top tie
        T((tw, v, H-4), (tl, v, 40), .55); T((tl, v, 40), (tw, v, 23), .55)                  # the zigzag seen from the side
        T((tl, v, 21.5), (tl+.01, v*.2, 9), .3)
    for u in (tl, tw):
        box(u-.6, u+.6, -W, W, H-4.6, H-2.8, col, bottom=True)
    box(tl-.5, tl+.5, -W, W, 21.6, 23.4, col, bottom=True)
    hinge = tw+3.5
    end = (hinge, H) if raised else (tip, H)
    def girder(a, b):
        """two box beams from a to b, (u, z), with a zigzag of braces between them."""
        for v in (-3.6, 3.6):
            d = np.subtract(b, a); n = np.array([-d[1], d[0]])/np.linalg.norm(d)*1.1
            q = [(a[0]-n[0], a[1]-n[1]), (b[0]-n[0], b[1]-n[1]), (b[0]+n[0], b[1]+n[1]), (a[0]+n[0], a[1]+n[1])]
            for w, o in ((v-.55, -1), (v+.55, 1)): m.quad(*[F.at(u, s+w, z) for u, z in q], col, 0, (*(F.v*o), 0))
            for i, j, o in ((0, 1, -1), (3, 2, 1)):
                m.quad(F.at(q[i][0], s+v-.55, q[i][1]), F.at(q[j][0], s+v-.55, q[j][1]), F.at(q[j][0], s+v+.55, q[j][1]), F.at(q[i][0], s+v+.55, q[i][1]), col, 0, (*(F.u*n[0]*o), n[1]*o))
        N = max(1, int(np.linalg.norm(np.subtract(b, a))//9)); P = [np.add(a, np.subtract(b, a)*i/N) for i in range(N+1)]
        for i, (p, q) in enumerate(zip(P, P[1:])):
            T((p[0], -3.6 if i % 2 else 3.6, p[1]+.5), (q[0], 3.6 if i % 2 else -3.6, q[1]+.5), .22)
        T((b[0], -4.2, b[1]), (b[0], 4.2, b[1]), .6)
    girder((back, H), end)
    if raised: girder((hinge, H), (tip, raised))
    A = (tw-1.5, apex)
    for v in (-3.6, 3.6):
        T((tw, v, H), (A[0], v*.55, A[1]), .65)
        T((tl+2, v, H), (A[0], v*.55, A[1]), .35)                                              # back leg of the A
        T((A[0], v*.55, A[1]), (back+3, v, H+1), .2, WIRE, 1)
        if raised: T((A[0], v*.55, A[1]), (hinge+(tip-hinge)*.45, v, H+(raised-H)*.45), .2, WIRE, 1)
        else:
            for f in (.45, .93): T((A[0], v*.55, A[1]), (hinge+(tip-hinge)*f, v, H+1), .2, WIRE, 1)
    T((A[0], -2.4, A[1]), (A[0], 2.4, A[1]), .7)
    box(back+3, tl-1, -5, 5, H+1.2, H+7, WHITE, bottom=True, topcol=GREY)                     # machinery house
    box(back+8, back+15, -3.5, 3.5, H+7, H+8.6, GREY)
    tu = tw+14 if not raised else (tl+tw)/2                                                    # trolley, cab and spreader
    box(tu-2.5, tu+2.5, -3, 3, H-2.4, H-1.1, DARK, bottom=True)
    box(tu+2.5, tu+5, -1.4, 1.4, H-4.6, H-1.4, WHITE, bottom=True)
    drop = 34 if not raised else 30
    for v in (-2.5, 2.5): T((tu, v, H-2.4), (tu, v*2, drop+.6), .09, WIRE, 1)
    box(tu-1.3, tu+1.3, -6.1, 6.1, drop, drop+.6, YELLOW, bottom=True)
    for v in (-4, 0, 4):                                                                       # floodlights under the sill and bridge
        for u in (tl+3, tw-3): box(u-.9, u+.9, v-.9, v+.9, H-5.6, H-4.7, (255, 240, 200), 2, bottom=True)
    top = (tip, raised) if raised else (A[0], A[1])
    for u, z in {top, (A[0], A[1]), (tip, raised or H+1.2)}: box(u-.45, u+.45, -.45, .45, z, z+.9, (220, 40, 30), 3)

# ---------------------------------------------------------------- yards and ships
land = gpd.read_parquet(ROOT/'data/work/vec/osm_land_use.parquet')
land = {'Centerm': land[land['name'] == 'Centerm'].union_all(), 'Vanterm': land[land['name'] == 'GCT Vanterm'].union_all()}
B = gpd.read_parquet(ROOT/'data/work/vec/osm_buildings.parquet').cx[492400:495300, 5459000:5460000]
built = B.union_all().buffer(2); shapely.prepare(built)
rng = np.random.default_rng(8)
stats = dict(boxes=0, gantries=0, masts=0)

def yard(name, F, s, t, z, p, tl):
    """Container stacks: the yard behind the cranes cut into two-abreast bays 12.5 m long, one box as high as the scan there."""
    a = land[name].buffer(-4); shapely.prepare(a)
    k = (p.classification != 2) & (p.classification != 9) & (z > 1.8) & (z < 30) & (t < tl-6) & shapely.contains_xy(a, p.x, p.y) & ~shapely.contains_xy(built, p.x, p.y)
    hi = k & (z > 19)                                                                          # rubber-tyred gantries over the stacks
    if hi.any():
        i = ((s[hi]-s[hi].min())/2).astype(int); j = ((t[hi]-t[hi].min())/2).astype(int); g = np.zeros((i.max()+1, j.max()+1), bool); g[i, j] = 1
        lab, _ = ndimage.label(ndimage.binary_dilation(g, iterations=2))
        for c, sl in enumerate(ndimage.find_objects(lab), 1):
            q = lab[i, j] == c; S, U, Z = s[hi][q], t[hi][q], z[hi][q]
            if q.sum() < 60 or np.ptp(U) < 14 or np.ptp(S) < 6: continue
            u0, u1 = np.percentile(U, [2, 98]); v0, v1 = np.percentile(S, [2, 98]); zt = np.percentile(Z, 95)+GROUND; v1 = max(v1, v0+9)
            for v in (v0, v1):
                for u in (u0, u1): F.box(u-.45, u+.45, v-.45, v+.45, GROUND, zt-1, YELLOW)
                F.box(u0, u1, v-.6, v+.6, zt-1.6, zt, YELLOW, bottom=True)
            F.box((u0+u1)/2-2, (u0+u1)/2+2, v0, v1, zt-.4, zt+1, WHITE, bottom=True)
            stats['gantries'] += 1
    k &= z < 19
    L, D = 12.6, 8.1
    i = np.floor(t[k]/D).astype(int); j = np.floor(s[k]/L).astype(int); Z = z[k]
    order = np.lexsort((Z, j, i)); i, j, Z = i[order], j[order], Z[order]
    cut = np.flatnonzero(np.diff(i) | np.diff(j))+1
    fine = (np.floor(t[k][order])*100000+np.floor(s[k][order]))
    bays = [(i[a_]*D, j[a_]*L, int(round(np.percentile(Z[a_:b_], 70)/2.7))) for a_, b_ in zip(np.r_[0, cut], np.r_[cut, len(i)]) if len(np.unique(fine[a_:b_])) >= .4*L*D]
    bays = [b for b in bays if b[2] >= 1]; print(name, len(bays), 'bays')
    at = {(round(u/D), round(v/L)): n for u, v, n in bays}; runs = []
    for i_, j_ in sorted(at):                                                                  # neighbours of equal height share one box (up to three)
        n = at.pop((i_, j_), 0)
        if not n: continue
        k_ = 1
        while k_ < 3 and at.get((i_, j_+k_)) == n: at.pop((i_, j_+k_)); k_ += 1
        runs.append((i_*D, j_*L, k_*L, n))
    print(name, len(runs), 'stacks')
    for u0, v0, ln, n in sorted(runs, key=lambda r: -r[2]*r[3])[:540]:                          # both yards within the triangle budget
        F.box(u0+.15, u0+D-.15, v0+.2, v0+ln-.2, GROUND, GROUND+n*2.7, BOXES[rng.integers(len(BOXES))]); stats['boxes'] += 1
    # the high lamp masts that show in the scan
    k = (p.classification != 2) & (z > 28) & (t < tl-35) & shapely.contains_xy(land[name], p.x, p.y) & ~shapely.contains_xy(built, p.x, p.y)
    cl = shapely.get_parts(shapely.union_all(shapely.buffer(shapely.points(p.x[k], p.y[k]), 4, quad_segs=2))) if k.any() else []
    for c in cl:
        if c.length > 70: continue
        x, y = c.centroid.x, c.centroid.y; top = float(np.percentile(z[k][shapely.contains_xy(c, p.x[k], p.y[k])], 95))+GROUND
        m.tube((x, y, GROUND), (x, y, top), .45, .25, GREY, 1)
        G = Frame(m, x, y, 0); G.box(-1.6, 1.6, -1.6, 1.6, top-.4, top+.5, (255, 236, 190), 2, bottom=True); stats['masts'] += 1

def build():
    for name, (o, head, tl, tw, col, cranes) in TERM.items():
        F = Frame(m, *o, head)
        for c in cranes: crane(F, *c, tl, tw, col)
        p = read(land[name].bounds); s = (p.x-o[0])*F.v[0]+(p.y-o[1])*F.v[1]; t = (p.x-o[0])*F.u[0]+(p.y-o[1])*F.u[1]
        yard(name, F, s, t, p.z-GROUND, p, tl)
    before = sum(map(len, m.T))
    print('ships', ship(m, [(492682, 5459772), (492722, 5459815), (493005, 5459668), (492985, 5459625), (492950, 5459626)], (28, 44, 72)),
          ship(m, [(493005, 5459636), (493022, 5459668), (493312, 5459535), (493308, 5459490), (493265, 5459500)], (40, 40, 44)),
          ship(m, [(494448, 5459642), (494462, 5459680), (494710, 5459590), (494700, 5459550), (494660, 5459560)], (30, 70, 60)))
    print('cranes 14, masts', stats['masts'], 'gantries', stats['gantries'], 'boxes', int(stats['boxes']), 'ship triangles', sum(map(len, m.T))-before)

if __name__ == '__main__':
    build()
    landmark('port-cranes', 'Port of Vancouver: Centerm and Vanterm', 493800, 5459600, 1500, [])
    m.write('port-cranes', leaf(493800, 5459600))
