"""Numbers for the rooftop layer, read back from what the viewer loads. usage: python -m pipeline.rooftops.check 490500_5458500"""
import sys, json, numpy as np
from pipeline.common.grid import OUT, ORIGIN
from pipeline.rooftops.scene import Scene, NAMES, REC, box_samples

def main(src):
    d = OUT/'rooftops'; head = json.loads((d/'units.json').read_text()); rec = np.fromfile(d/'units.bin', REC); sc = Scene(src); pts = sc.points()
    P = rec['p']/head['scale']+head['offset']; x, y, base = P[:, 0]+ORIGIN[0], ORIGIN[1]-P[:, 2], P[:, 1]
    w, dp, h = (rec['s']/10).T; a = rec['a']/256*2*np.pi; real = rec['k'] >= 128
    px, py, pz = pts.x.to_numpy(), pts.y.to_numpy(), pts.z.to_numpy(); order = np.argsort(px); sx = px[order]; covered = np.zeros(len(pts), bool); hang = float_ = 0; worst = 0.
    for k in range(len(rec)):
        i, j = sc.cells(*box_samples(x[k], y[k], w[k], dp[k], a[k])); ids = sc.id[i, j]
        if (ids == 0).any() or ids.min() != ids.max(): hang += 1
        else:
            gap = base[k]-sc.z[i, j].min(); worst = max(worst, gap); float_ += gap > .15
        if real[k]:
            r = np.hypot(w[k], dp[k])/2+.3; q = order[np.searchsorted(sx, x[k]-r):np.searchsorted(sx, x[k]+r)]
            u = (px[q]-x[k])*np.cos(a[k])+(py[q]-y[k])*np.sin(a[k]); v = -(px[q]-x[k])*np.sin(a[k])+(py[q]-y[k])*np.cos(a[k])
            covered[q[(abs(u) < w[k]/2+.25) & (abs(v) < dp[k]/2+.25) & (pz[q] < base[k]+h[k]+.6)]] = True
    kinds = lambda m: {NAMES[t]: int(n) for t, n in zip(*np.unique(rec['k'][m] % 128, return_counts=True))}
    print(f'units {len(rec)}: measured {real.sum()} {kinds(real)}\n               invented {(~real).sum()} {kinds(~real)}')
    solid = ~pts.multi.to_numpy()
    print(f'high points (0.4-5 m over the drawn roof, 0.6 m in): {len(pts)}; under a measured unit {covered.mean():.0%}; of single-return ones (solid, not foliage) {covered[solid].mean():.0%}')
    print(f'hanging over an edge {hang}; floating > 0.15 m {float_} (worst gap {worst:.2f} m)')
    print(f'bytes {sum(f.stat().st_size for f in d.rglob("*.*"))}')
    assert hang == 0 and float_ == 0

if __name__ == '__main__': main(sys.argv[1])
