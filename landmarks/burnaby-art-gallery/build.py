"""Fairacres / Ceperley House (1911), now the Burnaby Art Gallery, Deer Lake: a big Arts and Crafts house, white stucco and dark half-timbering over a stone base, steep cedar roofs with cross
gables, a long verandah to the lake. Plan, ridges and eaves from the 2022 scan; timbers, windows, chimneys and colours from general knowledge.
usage: python landmarks/burnaby-art-gallery/build.py"""
import sys, pathlib
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-village-museum'), str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes')]
from shapes import *
from kit import smooth, ground, lathe, card, mapped
import houses; m = houses.m = Mesh(*houses.KINDS, ('stone', .95, 0, None), ('stucco', .95, 0, None)); from houses import *; m = houses.m
STUCCO, TIMBER, ROOF, STONE, TRIM = (224, 218, 202), (66, 54, 44), (104, 88, 74), (140, 136, 128), (236, 232, 220); G = 40.3
F0 = Frame(m, 502000, 5454000, 0)                                                  # u north, v east
def body(c, head, L, W, eave, ridge, over=.55, sides=(1, 1), low=G): return house(c, head, L, W, eave, ridge, STUCCO, ROOF, over=over, z=low, windows=False, mat='stucco', trim=TIMBER)
def gable_timbers(w, half, base, top, inset=.05):
    """Dark posts and rails on a gable's face."""
    slope = lambda t: base+(top-base)*(1-abs(t)/half)
    w.rect(-half, half, base-.12, base+.12, inset, TIMBER, 'wood')
    for t in np.linspace(-half, half, 9)[1:-1]:
        if slope(t)-.35 > base: w.rect(t-.08, t+.08, base, slope(t)-.3, inset, TIMBER, 'wood')
    w.rect(-half*.48, half*.48, base+(top-base)*.5-.09, base+(top-base)*.5+.09, inset+.01, TIMBER, 'wood')
def storey(w, half, z, n, h=1.55, wide=1.05, posts=True):
    """A row of windows in pairs with timbers between."""
    for i in range(n):
        t = -half+2*half*(i+.5)/n; w.window(t-wide*.55, z, wide*.92, h, TRIM); w.window(t+wide*.55, z, wide*.92, h, TRIM)
        if posts and i: w.rect(-half+2*half*i/n-.09, -half+2*half*i/n+.09, z-1., z+h+.6, .04, TIMBER, 'wood')
F, g, W = body((502092.2, 5454241), 0, 22.4, 13.1, 8.6, 12.8)                       # the main house, ridge north to south
for half, w in ((6.4, W[0]), (6.4, W[1])): gable_timbers(w, 6.55, G+8.6, G+12.6); storey(w, 5.6, G+5.4, 2)
F.box(-11.25, 11.25, -6.6, 6.6, G-.8, G+1.3, STONE, 'stone', top=False)
for w, s in ((W[2], 1), (W[3], -1)):
    w.rect(-11.2, 11.2, G+4.45, G+4.7, .04, TIMBER, 'wood')
for n, r in ((5454247, 11.75), (5454234.4, 11.8)):                                   # cross gables to the lake
    _, _, w = body((502095.6, n), 90, 6.8, 6.4, 8.5, r); gable_timbers(w[0], 3.2, G+8.5, G+r-.1); storey(w[0], 2.6, G+5.3, 1, 1.7, 1.3)
storey(Wall((502098.72, 5454240.7), 90), 1.6, G+5.4, 1, 1.5, 1.1, False)
_, _, w = body((502088.2, 5454247), 90, 5.6, 5.6, 8.2, 11.1); gable_timbers(w[1], 2.8, G+8.2, G+11); storey(w[1], 2.4, G+5.3, 1)
_, _, w = body((502088.2, 5454234.6), 90, 10., 9.4, 7.9, 11.5); gable_timbers(w[1], 4.7, G+7.9, G+11.4); storey(w[1], 4.2, G+5., 2); storey(w[1], 4.2, G+1.7, 2, 1.7, posts=False); w[1].rect(-4.7, 4.7, G+4.3, G+4.55, .04, TIMBER, 'wood')
storey(Wall((502085.6, 5454240.6), 270), 1.4, G+5.3, 1, 1.5, 1., False)
_, _, w = body((502093.9, 5454255.3), 90, 9.6, 7.4, 5.1, 6.9, .4, low=G+.6); storey(w[2], 4.2, G+2.2, 3, 1.4); storey(w[3], 4.2, G+2.2, 3, 1.4); storey(w[0], 3, G+2.2, 2, 1.4)   # kitchen wing
_, _, w = body((502086.8, 5454227.4), 0, 5., 6.8, 4., 5.9, .4, low=G-.2); storey(w[1], 3, G+1.4, 2, 1.7)                                                    # south porch room
# the carriage porch on the west, open, on stone piers
for u in (241.9, 248.3):
    for v in (80.3, 84.9): F0.box(u-.45, u+.45, v-.45, v+.45, G-.6, G+3.7, STONE, 'stone')
F0.box(241.3, 248.9, 79.5, 85.6, G+3.7, G+4.4, TIMBER, 'wood', bottom=True)
for s in (-1, 1): m.quad(F0.at(245.1+s*4.2, 79.1, G+4.25), F0.at(245.1+s*4.2, 85.8, G+4.25), F0.at(245.1, 85.8, G+5.85), F0.at(245.1, 79.1, G+5.85), ROOF, 'shingle', (0, s, 2.2))
m.tri(F0.at(241.3, 79.5, G+4.4), F0.at(248.9, 79.5, G+4.4), F0.at(245.1, 79.5, G+5.8), STUCCO, 'stucco', (-1, 0, 0))
Wall((502085.55, 5454245), 270).door(0, G+.5, 1.5, 2.5, (92, 64, 44))
# the verandah to the lake: a floor on stone, timber posts in pairs, a flat roof at 5.2 m with a rail
F0.box(230.6, 250.6, 98.7, 102.2, G-1, G+.75, STONE, 'stone', topcol=(150, 126, 100)); F0.box(230.2, 251, 98.6, 102.7, G+4.45, G+5.2, TRIM, 'paint', bottom=True, topcol=(128, 126, 120))
for u in np.linspace(231, 250.2, 8):
    for d in (-.18, .18): F0.box(u+d-.11, u+d+.11, 101.7, 101.95, G+.75, G+4.45, TRIM, 'paint', top=False)
    F0.box(u-.4, u+.4, 101.5, 102.15, G-.6, G+1.65, STONE, 'stone')
for a, b in zip(np.linspace(231, 250.2, 8), np.linspace(231, 250.2, 8)[1:]):
    for z in (G+1.55, G+5.95): m.tube(F0.at(a+.4, 101.85, z), F0.at(b-.4, 101.85, z), .06, .06, TRIM, 'paint', 4)
    for k in range(1, 7): t = a+(b-a)*k/7; F0.box(t-.03, t+.03, 101.82, 101.88, G+.75, G+1.55, TRIM, 'paint', top=False); F0.box(t-.03, t+.03, 101.82, 101.88, G+5.2, G+5.95, TRIM, 'paint', top=False)
W_ = Wall((502098.72, 5454240.7), 90); [W_.window(t, G+1.3, 1.5, 2.2, TRIM) for t in (-8, -5.6, -2.6, 2.6, 5.6, 8)]; W_.door(0, G+.75, 1.7, 2.5, (92, 64, 44))
F0.box(239.2, 242.2, 102.2, 103.6, G-1, G+.35, STONE, 'stone')
for u, v, z in ((236.8, 92.6, 15.0), (246.5, 90.2, 14.6), (255.5, 96.5, 9.2)):          # chimneys with pots
    F0.box(u-.55, u+.55, v-.9, v+.9, G+6, G+z, (134, 74, 58), 'brick'); F0.box(u-.65, u+.65, v-1., v+1., G+z-.3, G+z, STONE, 'stone'); [lathe(m, F0.xy(u, v+d), [(.17, G+z), (.14, G+z+.55)], (160, 96, 72), 'brick', 8) for d in (-.45, .45)]
ids = [i for i, q in mapped((502092, 5454241)).items()]; print([i[:8] for i in ids])
card('burnaby-art-gallery', 'Burnaby Art Gallery (Ceperley House)', 502091, 5454242, 46, ids, lights=[[502100.5, 5454240.7, G+4]]); smooth(m, mats=('paint',)); m.write('burnaby-art-gallery', leaf(502091, 5454242))
