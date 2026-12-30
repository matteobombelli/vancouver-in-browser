"""Lions Gate Bridge: two steel towers, main cables and hangers, stiffening truss, the steel piers of the north viaduct and the two stone lions.
The deck with its walkways, railings and lamps is the generic bridges step's, from end to end ("clear": it stands no columns there; "rail": the colour of its railing). usage: python landmarks/lions-gate-bridge/build.py. Positions from the 2022 LiDAR."""
import sys, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]/'burrard-bridge'))
from kit import *

F = Frame((489688, 5462128), (490491, 5463459))   # the mapped centreline, s = 0 in Stanley Park
Z = profile([(0, 50.8), (40, 51.6), (80, 53.4), (120, 55.3), (160, 57.1), (200, 58.8), (240, 60.5), (280, 62.2), (320, 63.7), (360, 65.1), (400, 66.3), (460, 67.1),
             (520, 66.3), (560, 65.1), (600, 63.6), (640, 62.1), (680, 60.5), (720, 58.9), (760, 57.2), (800, 55.4), (840, 53.6), (880, 51.7), (920, 49.8), (960, 47.9),
             (1019, 45.), (F.L, 19.2)])
GREEN, DARK, PALE, STONE, ROAD, CONC = (112, 146, 124), (82, 108, 94), (150, 176, 156), (186, 180, 166), (108, 108, 108), (172, 169, 160)
T1, T2 = 224.1, 696.0             # tower centres
CT = 6.1                          # cable planes

# ---- cables: heights measured off the scan
south = [(40, 53), (80, 64.8), (120, 76.3), (160, 90.3), (200, 107), (T1, 119.6)]
main = [(s, 72.6+(119.6-72.6)*((s-460)/(460-T1 if s < 460 else T2-460))**2) for s in np.linspace(T1, T2, 33)]
north = [(T2, 119.6), (720, 107.6), (760, 90.8), (800, 76.7), (840, 65.5), (886, 55.6)]
cable = south+main[1:]+north[1:]
CZ = profile(cable); LIGHTS = []
for t in (-CT, CT):
    F.path([(s, t, z) for s, z in cable], .62, DARK)
    for s0, s1 in [(52, T1-6), (T1+9, T2-9), (T2+6, 872)]:
        for s in np.linspace(s0, s1, int((s1-s0)/13.5)+1):
            if CZ(s)-Z(s) > 1.5: F.strut((s, t, Z(s)-.3), (s, t, CZ(s)), .26, PALE)
    for s in np.arange(46, 884, 9.0):   # the string of lights on the cables; from afar pipeline.lamplight's glow
        z = CZ(s)+.55; LIGHTS.append(F.map((s, t, z)).round(2).tolist()); F.box(s-.4, s+.4, t-.4, t+.4, z-.35, z+.35, (250, 232, 190), LAMP, caps=(True, True))

# ---- towers: two legs leaning in, portal struts, X bracing, a concrete pier in the water
def leg_t(z): return float(np.interp(z, [11, 40, 61, 118], [10.3, 9.7, 8.9, 6.2]))
def ring(s, t, z, ls, lt): return [(s-ls/2, t-lt/2, z), (s+ls/2, t-lt/2, z), (s+ls/2, t+lt/2, z), (s-ls/2, t+lt/2, z)]
for c in (T1, T2):
    d = Z(c)
    for side in (-1, 1):
        H = [11, 40, d-5, 78, 98, 118]
        for a, b in zip(H[:-1], H[1:]):
            w = lambda z: (float(np.interp(z, [11, 118], [4.6, 3.0])), float(np.interp(z, [11, 118], [3.4, 2.2])))
            F.loft(ring(c, side*leg_t(a), a, *w(a)), ring(c, side*leg_t(b), b, *w(b)), GREEN, STEEL, caps=(False, False))
        F.loft(ring(c, side*CT, 117.6, 3.8, 2.6), ring(c, side*CT, 120.4, 3.0, 2.0), GREEN, STEEL, caps=(True, True))   # saddle
        F.loft(ring(c, side*CT, 120.4, 1.4, 1.2), ring(c, side*CT, 121.6, .2, .2), PALE, STEEL, caps=(False, True))
    beam = lambda z, h, ls: F.box(c-ls/2, c+ls/2, -leg_t(z), leg_t(z), z-h/2, z+h/2, GREEN, STEEL, caps=(True, True))
    for z, h in [(116.3, 3.0), (101, 2.0), (86.5, 1.6), (73.5, 1.6), (d-6.5, 2.4), (37, 1.8), (13, 1.8)]: beam(z, h, 2.4)
    for a, b in [(101, 116.3), (86.5, 101), (73.5, 86.5), (37, d-6.5), (13, 37)]:           # no brace across the roadway
        for u, v in ((-1, 1), (1, -1)): F.strut((c, u*leg_t(a), a), (c, v*leg_t(b), b), 1.0, GREEN)
    for side in (-1, 1): F.strut((c, side*leg_t(73.5), 68.8), (c, side*3.5, 73.0), .8, GREEN)   # knee braces of the portal over the road
    hexa = lambda z, hs, ht: [(c-hs, -ht+5, z), (c, -ht, z), (c+hs, -ht+5, z), (c+hs, ht-5, z), (c, ht, z), (c-hs, ht-5, z)]
    F.loft(hexa(-6, 11, 19), hexa(4, 10.4, 18), (150, 146, 136), top=STONE)
    F.loft(hexa(4, 7.5, 15), hexa(11.5, 6.6, 14), STONE, top=CONC)

# ---- anchorages where the backstays come down
for s, a, b in [(40, 33, 47), (886, 879, 893)]:
    g = min(ground(*F.map((s, t, 0))[:2]) for t in (-7, 7))-1
    for side in (-1, 1):
        t0, t1 = sorted((side*4.6, side*9.4)); F.box(a, b, t0, t1, g, Z(s)-1.2, STONE, top=CONC)
        t0, t1 = sorted((side*5.85, side*7.0)); F.box(s-2, s+2, t0, t1, Z(s)-1.2, CZ(s)+.4, DARK, STEEL)

# ---- stiffening truss under the deck edges
S = list(np.linspace(40, 886, 117))
for t in (-8.35, 8.35): F.truss(S, t, lambda s: Z(s)-.9, lambda s: Z(s)-5.4, .34, GREEN, chord=.55)
for s in S[::4]: F.strut((s, -8.35, Z(s)-5.4), (s, 8.35, Z(s)-5.4), .35, DARK)
# ---- the north viaduct: plate girders under the generic deck, on steel piers that keep out of the streets below
E = [s for s in np.linspace(893, F.L-20, 34)]
for p, q in zip(E[:-1], E[1:]):
    for t in (-5.6, 5.6):
        for side in (-1, 1): u = t+side*.2; F.quad(*[(p, u, Z(p)-3.2), (q, u, Z(q)-3.2), (q, u, Z(q)-1.3), (p, u, Z(p)-1.3)][::-side], GREEN, STEEL)
        F.quad((q, t-.3, Z(q)-3.2), (p, t-.3, Z(p)-3.2), (p, t+.3, Z(p)-3.2), (q, t+.3, Z(q)-3.2), DARK, STEEL)
import geopandas as gpd, shapely
r = gpd.read_parquet(ROOT/'data/work/vec/osm_roads.parquet', columns=['class', 'level', 'is_bridge', 'geometry']).cx[489900:490600, 5462800:5463600]; r = r[~r.is_bridge.astype(str).eq('True') & r['class'].ne('trunk')]
STREETS = shapely.union_all(shapely.buffer(r.geometry.values, r['class'].map({'footway': 1.5, 'path': 1.5, 'cycleway': 1.8, 'service': 3.2}).fillna(5.5).to_numpy()))
free = lambda s: all(STREETS.distance(shapely.Point(F.map((s, t, 0))[:2])) > 1.8 for t in (-7.2, 7.2))
for s in np.arange(923., F.L-20, 38):
    s = next((s+k for k in sorted(range(-14, 15), key=abs) if free(s+k)), None)
    if s is None: continue
    d = Z(s); g = min(ground(*F.map((s, t, 0))[:2]) for t in (-6, 6))-.6
    if d-g < 5: continue
    for side in (-1, 1): F.loft(ring(s, side*7.2, g, 3.0, 2.0), ring(s, side*5.6, d-4.4, 2.2, 1.6), GREEN, STEEL, caps=(False, False))
    F.box(s-1.2, s+1.2, -7, 7, d-4.6, d-3.2, GREEN, STEEL, caps=(True, True))
    if d-g > 14: F.strut((s, -6.9, g+1), (s, 5.8, d-5), .5, GREEN); F.strut((s, 6.9, g+1), (s, -5.8, d-5), .5, GREEN)

# ---- the two stone lions at the south approach, seated, facing the traffic that arrives from the park
def lion(s, t):
    g = ground(*F.map((s, t, 0))[:2]); z = max(g, Z(s))
    F.box(s-2.1, s+2.1, t-1.25, t+1.25, g-1, z+.5, STONE, top=CONC)
    F.box(s-1.8, s+1.8, t-1.0, t+1.0, z+.5, z+1.7, (196, 190, 176), caps=(True, True))
    z += 1.7; M = (200, 194, 178); H = (178, 171, 154)
    def seg(a, b, col=M):   # a, b = (ds forward, dz, length along, width)
        F.loft(ring(s-a[0], t, z+a[1], a[2], a[3]), ring(s-b[0], t, z+b[1], b[2], b[3]), col, caps=(True, True))
    seg((-.7, 0, 1.8, 1.5), (-.6, 1.0, 1.3, 1.2))                  # haunches
    seg((-.35, .5, 1.3, 1.15), (.55, 2.1, .9, .95))                # back rising to the shoulders
    for side in (-.42, .42):
        F.box(s-1.0, s-.55, t+side-.2, t+side+.2, z, z+1.7, M)     # forelegs
        F.box(s-1.55, s-.55, t+side-.24, t+side+.24, z, z+.32, M)  # paws
        F.box(s+.1, s+1.0, t+side*1.9-.22, t+side*1.9+.22, z, z+.4, M)   # hind paws
        F.box(s-.65, s-.3, t+side*.8-.14, t+side*.8+.14, z+3.25, z+3.65, H)   # ears
    seg((.45, 1.35, 1.0, 1.0), (.55, 2.35, 1.35, 1.6), H)          # mane
    seg((.55, 2.35, 1.35, 1.6), (.55, 3.3, .9, 1.0), H)
    seg((1.15, 2.2, .55, .7), (1.15, 3.0, .6, .75))                # face
    F.box(s-1.65, s-1.3, t-.24, t+.24, z+2.25, z+2.6, (150, 143, 128))   # muzzle
for t in (-10.9, 10.9): lion(14, t)

print('in lanes:', intrusions(F, Z, 5.7))
write('lions-gate-bridge', 490090, 5462793, 1600)
card = pathlib.Path(__file__).with_name('landmark.json'); card.write_text(json.dumps(json.loads(card.read_text()) | {'lights': LIGHTS, 'clear': [[489709, 5462162, 490480, 5463441]], 'rail': GREEN})+'\n')
