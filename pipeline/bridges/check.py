"""Deck height against the scan, steps where decks meet the ground, supports standing in a road. Run pack first. usage: python -m pipeline.bridges.check SRC"""
import sys, pickle, numpy as np, shapely
from pipeline.common.grid import WORK, OUT, leaves
from pipeline.bridges.decks import Scene, window, FOOT, WIDTH

def run(src):
    S = Scene(src); D = pickle.load(open(WORK/'G9'/f'{src}.pkl', 'rb')); err, cut, steps, bad, piers = [], 0, [], [], 0
    for o in D:
        p, z = o['p'], o['z']; inside = (p > 0).all(1) & (p < 1500).all(1)
        e = []
        for k, (off, zz) in enumerate(window(S, p, o['t'], o['n'], min(o['width']*.35, 2.5), along=1.)):
            if not inside[k] or z[k]-o['gz'][k] < 1.5: continue                    # raised parts only
            dz = zz-z[k]; on = (dz > -.7) & (dz < .5); e += list(np.abs(dz[on])); cut += int((~on).sum())   # above: vehicles, rails; below: what is under the edge
        if len(e) > 20: c = o['line'].centroid; print(f"  {o['cls']} L={o['d'][-1]:.0f} E{S.e0+c.x:.0f} N{S.n0+c.y:.0f}: p50 {np.median(e):.2f} p95 {np.percentile(e, 95):.2f} m, {len(e)} returns")
        err += e
        for k, end in zip((0, -1), o['ends']):
            if end == 'ground' and inside[k]: steps.append(abs(z[k]-S.terrain(p[[k]])[0]))
        for q, r in o.get('piers', []):
            if not ((q > 0) & (q < 1500)).all(): continue                       # the next tile's, and only half its roads are known here
            piers += 1
            if S.below.distance(shapely.Point(q)) < r: bad.append(q.round())
    size = sum(f.stat().st_size for s in '0r' for f in (OUT/'bridges'/s).glob('*.glb') if f.stem in leaves(src))
    if err: print(f"height error p50 {np.median(err):.3f} m p95 {np.percentile(err, 95):.3f} m ({len(err)} returns, {cut} excluded as vehicles/below)")
    if steps: print(f"ground joins {len(steps)}: max step {max(steps):.3f} m, over 0.1 m: {sum(s > .1 for s in steps)}")
    print(f"supports {piers}, in a road or track: {len(bad)} {bad}")
    print(f"{size/1e6:.2f} MB")
if __name__ == '__main__': run(sys.argv[1])
