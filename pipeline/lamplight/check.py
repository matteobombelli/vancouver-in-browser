"""python -m pipeline.lamplight.check SRC: seams with the built neighbours, how much is lit, lamps with no light under them."""
import sys, numpy as np, shapely
from PIL import Image
from pipeline.common.grid import OUT, SRC, parse
from pipeline.lamplight.pack import lamps, PX, M
from pipeline.streets.pack import vectors, surfaces

def load(e, n):
    f = OUT/'lamplight'/f'{e}_{n}.png'
    return np.asarray(Image.open(f), 'f8')/255 if f.exists() else None

def run(src):
    e0, n0 = parse(src); a = load(e0, n0)
    if a is None: return print(src, 'no map (no light on this tile)')
    # both maps of a pair hold the same two rows or columns of pixels along their edge
    for name, (de, dn), mine, theirs in (('east', (1, 0), a[1:-1, -2:], lambda b: b[1:-1, :2]), ('west', (-1, 0), a[1:-1, :2], lambda b: b[1:-1, -2:]),
                                         ('north', (0, 1), a[:2, 1:-1], lambda b: b[-2:, 1:-1]), ('south', (0, -1), a[-2:, 1:-1], lambda b: b[:2, 1:-1])):
        b = load(e0+de*SRC, n0+dn*SRC)
        if b is None: continue
        d = np.abs(mine[..., 0]-theirs(b)[..., 0])
        print(f'{src} seam {name}: light differs by at most {d.max():.3f}, over 0.02 on {(d > .02).mean():.2%} of the edge')
    v = a[1:-1, 1:-1, 0]
    pe = e0+(np.arange(M-2)+.5)*PX; pn = n0+SRC-(np.arange(M-2)+.5)*PX; PE, PN = np.meshgrid(pe, pn)
    road = surfaces(*vectors(src))[0]; shapely.prepare(road); on = shapely.contains_xy(road, PE, PN)
    print(f'{src} ground lit (over 0.05): {(v > .05).mean():.0%} of the tile, {(v[on] > .05).mean() if on.any() else 0:.0%} of the carriageway; median on the carriageway {np.median(v[on]) if on.any() else 0:.2f}')
    L = lamps(src); m = (L['e'] >= e0) & (L['e'] < e0+SRC) & (L['n'] >= n0) & (L['n'] < n0+SRC)
    j = np.clip(((L['he'][m]-e0)/PX).astype(int)+1, 0, M-1); i = np.clip(((n0+SRC-L['hn'][m])/PX).astype(int)+1, 0, M-1)
    dark = a[i, j, 0] < .1
    deck = dark & (a[i, j, 2]*200 > L['y'][m]+2.5)       # one height per pixel: under a lit bridge the map holds the deck
    rest = dark & ~deck; where = ', '.join(f'{e:.0f},{n:.0f}' for e, n in zip(L['he'][m][rest][:5], L['hn'][m][rest][:5]))
    print(f'{src} lamps with no light under them (under 0.1): {dark.sum()} of {m.sum()}, {deck.sum()} of them under a lit deck' + (f', others e.g. {where}' if rest.any() else ''))

if __name__ == '__main__':
    for s in sys.argv[1:]: run(s)
