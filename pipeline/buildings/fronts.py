"""Ground floors of buildings with shops, from names.build (data/work/names/SRC_walls.parquet): side() says of a drawn wall whether it is a shopfront (1) or the back (2), floors() gives flats over shops
their tall ground floor. buildings.pack, balconies.pack and shops.pack ask here, facade.ts paints it (`front`): keep them together."""
import numpy as np, pandas as pd
from pipeline.common.grid import WORK
GROUND = 4.2                                          # of styles 5 and 6 over shops; the others have 4.6 anyway
class Fronts:
    def __init__(s, src):
        f = WORK/'names'/f'{src}_walls.parquet'; t = pd.read_parquet(f) if f.exists() else pd.DataFrame(columns='bid x y ux uy long side'.split())
        s.of = {b: g[['x', 'y', 'ux', 'uy', 'long', 'side']].to_numpy(float) for b, g in t.groupby('bid')}
    def shops(s, bid): return bid in s.of and (s.of[bid][:, 5] == 1).any()
    def side(s, bid, style, p, n):
        """p: the wall's corners on the map, n: outwards. The mapped wall in the same place that covers most of it. Every wall of flats over shops is one or the other: they share the floor lines."""
        W = s.of.get(bid); over = style in (5, 6) and s.shops(bid)
        if W is None or style > 6 or style > 4 and not over: return 0
        u = np.array([-n[1], n[0]])/max(np.hypot(*n[:2]), 1e-6); a = p[:, :2]@u; off = p[0, :2]@[u[1], -u[0]]; o = W[:, :2]; v = W[:, 2:4]
        ok = (v@u > .94) & (np.abs(o@[u[1], -u[0]]-off) < 1.3); a0 = o@u; most = np.minimum(a.max(), a0+W[:, 4])-np.maximum(a.min(), a0); most = np.where(ok, most, 0); k = int(most.argmax()); code = int(W[k, 5]) if most[k] > .25*np.ptp(a) else 0
        return (1 if code in (1, 3) else 2) if over else code if code in (1, 2) else 0
    def floors(s, x, style, fh, high):
        """-> (ground floor or None = the style's own, storey height above it). x: a building of built.pkl."""
        if style not in (5, 6) or not s.shops(x['bid']): return None, fh
        W = [(np.ptp(p[:, :2], axis=0).max(), p[:, 2].max()-x['ground']) for w, p, t, n in x['lod']['2.2'] if w and p[:, 2].min() < x['ground']+1]; wide, top = np.array(W or [(1, 3)]).T; i = np.argsort(top)
        T = top[i][np.searchsorted(np.cumsum(wide[i]), wide.sum()/2)]-high-GROUND-.55; up = np.floor(T/2.6+.224)
        return GROUND, float(np.floor(np.clip(T/(up-.224), 2.55, 3.4)*40)/40) if up >= 1 and style == 5 else fh
