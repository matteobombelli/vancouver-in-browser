"""The south-shore grain elevators (Alliance, Pacific, Cascadia): silo batteries, head houses, conveyor galleries, loading spouts
and the bulk carrier at Cascadia's berth, placed and sized from the 2022 scan and the mapped silo outlines.
usage: python landmarks/grain-elevators/build.py"""
import sys, pathlib, numpy as np, shapely, geopandas as gpd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes'))
from shapes import *

m = Mesh(('concrete', .92, 0, None), ('metal', .55, .3, None), ('lamp', .5, 0, (1., .82, .5)), ('beacon', .5, 0, (1.5, .05, .02)), ('paint', .65, .1, None))
DUCT, STEEL, DARK, WIN, RUST = (150, 154, 156), (112, 118, 124), (70, 74, 80), (52, 62, 72), (150, 96, 70)

def rect(e, n, head, L, W):
    F = Frame(m, e, n, head); return [F.xy(u, v) for u, v in ((-L/2, -W/2), (L/2, -W/2), (L/2, W/2), (-L/2, W/2))]

def battery(a, b, width, ground, top, col, gallery=True):
    """Two ranks of round bins along the line a -> b, the flat bin floor on top and the conveyor house along its ridge."""
    a, b = np.array(a, float), np.array(b, float); d = b-a; L = np.linalg.norm(d); head = np.degrees(np.arctan2(d[0], d[1]))
    F = Frame(m, *a, head); n = max(2, int(round(L/6.6))); r = L/n/2
    shade = [col, tuple(int(c*.94) for c in col)]
    for i in range(n):
        for k, v in enumerate((-width/2+r, width/2-r)): cylinder(m, F.xy(r+2*r*i, v), r*1.06, ground, top, shade[(i//5) % 2], sides=10, roofcol=DUCT)
    F.box(r, L-r, -width/2+r*1.3, width/2-r*1.3, ground, top+.25, shade[1], topcol=DUCT)
    F.box(0, L, -width/2-.2, width/2+.2, top, top+1.2, col, topcol=DUCT, bottom=True)
    if gallery:
        F.box(2, L-2, -4, 4, top+1.2, top+4.2, (206, 204, 196), topcol=STEEL)
        for u in np.arange(6, L-6, 6.): F.box(u, u+2.4, -4.06, 4.06, top+2.2, top+3.4, WIN, top=False)
    for u in np.arange(10, L-5, 30):                                                          # a light on the eaves
        for v in (-width/2-.5, width/2+.5): F.box(u-.3, u+.3, v-.3, v+.3, top-1.2, top-.6, (255, 220, 160), 2, bottom=True)

def house(e, n, head, L, W, z0, z1, col, rows=True, cap=True):
    """A head house: concrete tower with bands of small windows and a smaller storey on top."""
    F = Frame(m, e, n, head); F.box(-L/2, L/2, -W/2, W/2, z0, z1, col, topcol=DUCT)
    F.box(-L/2-.25, L/2+.25, -W/2-.25, W/2+.25, z1-.8, z1+.4, (214, 210, 200), topcol=DUCT, bottom=True)
    if rows:
        for z in np.arange(z0+8, z1-3, 7.):
            for u in np.arange(-L/2+2.5, L/2-2.5, 5.): F.box(u, u+1.6, -W/2-.07, W/2+.07, z, z+2.2, (255, 214, 150) if (int(u*7+z) % 11 == 0) else WIN, 2 if (int(u*7+z) % 11 == 0) else 0, top=False)
    if cap: F.box(-L/4, L/4, -W/3, W/3, z1, z1+4, col, topcol=STEEL)

def gallery(pts, w=4.5, h=3.2, posts=38, base=.3, col=STEEL):
    """An enclosed conveyor through 3D points (e, n, z of its floor), on trestle legs."""
    for p, q in zip(pts, pts[1:]):
        p, q = np.array(p, float), np.array(q, float); d = q-p; L = np.linalg.norm(d[:2]); s = np.array([d[1], -d[0], 0])/L*w/2; up = np.array([0, 0, h])
        for side in (-1, 1): m.quad(p+s*side, q+s*side, q+s*side+up, p+s*side+up, col, 1, s*side)
        m.quad(p+s+up, q+s+up, q-s+up, p-s+up, (170, 174, 176), 1, (0, 0, 1)); m.quad(p+s, q+s, q-s, p-s, DARK, 1, (0, 0, -1))
        for o, a, out in ((p, p, -d), (q, q, d)): m.quad(a-s, a+s, a+s+up, a-s+up, col, 1, out)
        for i in range(int(L//posts)+1):
            c = p+d*((i+.5)/(int(L//posts)+1))
            for side in (-1, 1): m.tube((*(c+s*side*.9)[:2], base), (*(c+s*side*.9)[:2], c[2]), .45, .45, DARK, 1)
            m.tube(c+s*.9+(0, 0, -.3), c-s*.9+(0, 0, -.3), .35, .35, DARK, 1)
            m.tube((*(c+s*.9)[:2], base+4), c-s*.9+(0, 0, -.5), .22, .22, DARK, 1)

def spout(e, n, z, de, dn, drop):
    """A loading spout: a boom out over the berth and its telescoping chute."""
    tip = (e+de, n+dn, z-3)
    m.tube((e, n, z+1), tip, .8, .6, STEEL, 1, sides=6)
    m.tube((e, n, z+9), tip, .18, .18, DARK, 1); m.tube((e, n, z), (e, n, z+9), .5, .35, STEEL, 1)
    m.tube(tip, (e+de, n+dn, z-drop), .9, .55, RUST, 1, sides=6, cap=True)

def alliance():
    c = (196, 190, 176)
    battery((494272.2, 5459043), (494272.2, 5459200), 29, 4, 34.6, c)
    battery((494271.5, 5459248), (494271.5, 5459342), 29, 4, 33.8, c)
    F = Frame(m, 494272, 5459224, 0); F.box(-26, 24, -13, 13, 4, 36, c, topcol=DUCT)
    house(494273, 5459234, 0, 29, 22, 36, 61.5, (204, 198, 184))
    house(494263.5, 5459197, 3, 26, 11, 36, 52.5, c, cap=False)
    house(494270, 5459342, 88, 19, 14, 34, 51.5, c, cap=False)
    Frame(m, 494271, 5459162, 0).box(-30, 30, -6, 6, 38.8, 43, (180, 182, 180), 1, topcol=DUCT)
    for y in np.arange(5459140, 5459178, 7.5): cylinder(m, (494271, y), 2.6, 43, 47, DUCT, 1, sides=8, roof=1)
    gallery([(494256, 5459343, 20), (494253, 5459425, 30), (494253, 5459620, 30)], 7, 3.6)
    for y, z in ((5459450, 30), (5459515, 30)):
        Frame(m, 494253, y, 0).box(-4, 4, -8, 8, z+3.6, z+7.5, (188, 190, 186), 1, topcol=STEEL)
    for side in (-1, 1): spout(494253+side*7, 5459515, 33, side*13, 0, 19)
    spout(494246, 5459590, 31, -12, 0, 17); spout(494260, 5459590, 31, 12, 0, 17)

def pacific():
    c = (206, 196, 172)
    battery((495036.7, 5459155), (495036.7, 5459283), 31.5, 4, 38.2, c)
    battery((495082, 5459185), (495082, 5459268), 35, 4, 37.6, c)
    house(495085, 5459286, 178, 38, 34, 4, 61, (212, 202, 178))
    house(495040, 5459291, 116, 34, 17, 4, 50, c, cap=False)
    gallery([(495055, 5459292, 42), (495070, 5459289, 42)], 5, 4, posts=1000, base=38)
    gallery([(495020, 5459296, 16), (495012, 5459320, 15), (495014, 5459460, 27)], 4.5, 3, posts=34)
    gallery([(495012, 5459305, 15), (495019, 5459612, 15)], 6, 3, posts=30)
    gallery([(494982, 5459460, 24), (495036, 5459459, 24)], 6, 4, posts=26)
    Frame(m, 495014, 5459461, 0).box(-7, 7, -7, 7, 26, 33, (188, 190, 186), 1, topcol=STEEL)
    for y in (5459380, 5459461, 5459540): spout(495018, y, 19, 14, 0, 11)

def cascadia(B):
    c, ids = (214, 212, 206), []
    for i, top in (('5927f0d7', 38.4), ('9c67b33d', 38.7), ('1ac38a5a', 38.8), ('de252107', 48.2)):
        g = B[B.id.str.startswith(i)].iloc[0].geometry.minimum_rotated_rectangle; p = np.array(g.exterior.coords[:4])
        if np.linalg.norm(p[1]-p[0]) > np.linalg.norm(p[2]-p[1]): p = np.roll(p, 1, 0)        # p0-p1 is now a short end
        a, b = (p[0]+p[1])/2, (p[2]+p[3])/2
        if a[0] > b[0]: a, b = b, a
        battery(a, b, np.linalg.norm(p[1]-p[0]), 3, top, c, gallery=i != 'de252107')
    Frame(m, 497752, 5459778, 47).box(-30, 30, -15, 15, 3, 39, c, topcol=DUCT)
    house(497685, 5459718, 47, 33, 30, 3, 64.5, (222, 220, 212))
    house(497793, 5459812, 47, 52, 25, 3, 61, (222, 220, 212))
    house(497897, 5459929, 47, 18, 26, 3, 50, c, cap=False)
    gallery([(497478, 5459835, 38), (497686, 5459899, 38)], 6.5, 3.6, posts=28)
    gallery([(497686, 5459899, 40), (497756, 5459814, 16), (497780, 5459800, 16)], 4.5, 3.2, posts=30)
    house(497686, 5459899, 17, 9, 9, .3, 43, (190, 192, 188), rows=False, cap=False)
    d = np.array([208, 64])/np.hypot(208, 64); n = np.array([-d[1], d[0]])
    for f in (.12, .37, .62, .85):
        p = np.array([497478, 5459835])+d*f*217; spout(*p, 37, *(n*15), 19)
    deck, ht = ship(m, [(497470, 5459858), (497478, 5459878), (497665, 5459938), (497705, 5459928), (497705, 5459910), (497665, 5459906), (497495, 5459852)],
                    (152, 52, 40), cargo=False, bow=-1, low=7)
    print('carrier deck', deck, 'house top', ht)

if __name__ == '__main__':
    B = gpd.read_parquet(ROOT/'data/work/vec/osm_buildings.parquet').cx[494200:498100, 5459000:5460000]
    alliance(); pacific(); cascadia(B)
    foot = shapely.union_all([shapely.box(494250, 5459035, 494293, 5459350), shapely.box(495018, 5459150, 495104, 5459312),
                              B[B.id.str[:8].isin(['5927f0d7', '9c67b33d', '0b36c3fb', '1ac38a5a', 'de252107'])].union_all().buffer(3)])
    ids = sorted(B.id[foot.buffer(1).contains(B.geometry.representative_point())])
    print(len(ids), 'outlines replaced')
    landmark('grain-elevators', 'Grain elevators on Burrard Inlet', 495600, 5459500, 1500, ids)
    m.write('grain-elevators', leaf(495600, 5459500))
