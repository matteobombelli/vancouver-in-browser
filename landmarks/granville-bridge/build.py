"""Granville Street Bridge (1954): the steel cantilever truss under the main spans over False Creek and the big concrete piers.
The deck is the generic bridges step's. usage: python landmarks/granville-bridge/build.py. Stations and deck heights from the 2022 LiDAR."""
import sys, pathlib, numpy as np, pandas as pd, geopandas as gpd, shapely
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]/'burrard-bridge'))
from kit import *

F = Frame((489968, 5457411), (490575, 5458022))   # along the mapped main span
Z = profile([(0, 27.2), (75, 28.7), (165, 30.8), (255, 32.9), (345, 35.3), (390, 36.8), (435, 38.4), (480, 40.0), (525, 40.0), (570, 38.6), (660, 35.4), (750, 32.3), (800, 30.7)])
C = 1.3                                            # the deck's centre line, left of the mapped one
CONC, TRIM, FOOT, STEELC = (184, 178, 164), (198, 193, 180), (146, 140, 128), (110, 134, 120)
M0, M1, E0, E1 = 440.0, 561.6, 349.0, 653.0        # main piers (the mapped one is at s = 561.6) and the ends of the truss

# ---- the truss: shallow at mid-span and ends, deepest over the two main piers
depth = profile([(E0, 6.5), (395, 8.5), (M0, 14.5), (470, 8.5), ((M0+M1)/2, 6.2), (531, 8.5), (M1, 14.5), (608, 8.5), (E1, 6.5)])
S = list(np.r_[np.linspace(E0, M0, 9)[:-1], np.linspace(M0, M1, 11)[:-1], np.linspace(M1, E1, 9)])
top, bot = lambda s: Z(s)-1.3, lambda s: Z(s)-1.3-depth(s)
for t in (C-12.2, C, C+12.2): F.truss(S, t, top, bot, .55 if t != C else .45, STEELC, chord=.9)
for i, s in enumerate(S):
    F.strut((s, C-12.2, bot(s)), (s, C+12.2, bot(s)), .45, STEELC)
    for a, b in ((-12.2, 0), (0, 12.2)): F.strut((s, C+a, bot(s)), (s, C+b, top(s)), .3, STEELC)
for i, (a, b) in enumerate(zip(S[:-1], S[1:])): F.strut((a, C+(-12.2 if i % 2 else 12.2), bot(a)), (b, C+(12.2 if i % 2 else -12.2), bot(b)), .3, STEELC)

# ---- piers: two heavy tapered columns under a deep cap, clear of streets and buildings
box = shapely.box(489800, 5457200, 490800, 5458200)
r = gpd.read_parquet(ROOT/'data/work/vec/osm_roads.parquet'); r = r[r.intersects(box)]
r = r[~r.is_bridge.astype(str).eq('True') & ~r['class'].isin(['footway', 'path', 'cycleway', 'pedestrian', 'steps'])]
fp = [ROOT/'data/work/G5'/f'{t}_buildings.parquet' for t in ('489000_5457000', '490500_5457000')]
busy = shapely.union_all([*r.geometry.buffer(4.5).values, *[g for p in fp if p.exists() for g in gpd.read_parquet(p).geometry.values if g.intersects(box)]])
def clear(s): return not any(busy.intersects(shapely.LineString([F.map((s+a, C+t-3, 0))[:2], F.map((s+a, C+t+3, 0))[:2]])) for t in (-9, 9) for a in (-2.5, 0, 2.5))
def ring(s, t, z, ls, lt): return [(s-ls/2, t-lt/2, z), (s+ls/2, t-lt/2, z), (s+ls/2, t+lt/2, z), (s-ls/2, t+lt/2, z)]
def pier(s, head, ls, lt, main=False):
    g = min(ground(*F.map((s, C+t, 0))[:2]) for t in (-9, 9)); wet = g < 1.5; low = -5 if wet else g-1
    for t in (C-9, C+9):
        F.loft(ring(s, t, low, ls*1.25, lt*1.2), ring(s, t, head-2.6, ls, lt), CONC, caps=(False, False))
        for end in (-1, 1): F.box(*sorted((s+end*ls*.5, s+end*(ls*.5+.45))), t-.5, t+.5, max(g, 0)+4, head-4, TRIM)   # pilaster
    F.box(s-ls*.55, s+ls*.55, C-12.8, C+12.8, head-2.6, head, TRIM, caps=(True, True))
    F.box(s-ls*.3, s+ls*.3, C-9, C+9, (head+max(g, 0))*.5, (head+max(g, 0))*.5+2.2, CONC, caps=(True, True))             # tie beam
    if main: F.box(s-6.5, s+6.5, C-16, C+16, -5, 2.8, FOOT, top=CONC)
for s in (M0, M1): pier(s, bot(s), 6.0, 6.5, main=True)
for s in (E0, E1): pier(s, bot(s), 4.2, 5.0)
placed = []
for want in (120, 177, 234, 291, 710):
    s = next((s for s in sorted(np.arange(want-18, want+19, 2.0), key=lambda s: abs(s-want)) if clear(s)), None)
    if s is not None: placed.append(float(s)); pier(float(s), Z(s)-1.4, 3.4, 4.2)
print('approach piers at', placed)

print('in lanes:', intrusions(F, Z, 14, C))
write('granville-bridge', 490281, 5457725, 800)
