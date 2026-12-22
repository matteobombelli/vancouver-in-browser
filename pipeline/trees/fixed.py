"""Trees that a landmark hangs on or that everybody knows: fixed.json. at: map points; height and crown radius: the scan's, kept between two limits (m);
trunk: diameter (m); clear: no boughs below (m). Trees of the scan within NEAR of one go, and a tall one within SAME, which is this very tree seen from its top."""
import json, pathlib, numpy as np, pandas as pd
from pipeline.common.grid import ORIGIN
from pipeline.trees.kinds import CODE
from pipeline.trees.read import SCALE

NEAR, SAME, TALL = 3., 4., 30.
LIST = json.loads(pathlib.Path(__file__).with_name('fixed.json').read_text())

def upright(e, n):
    """The point within 15 cm where the shader's lean (material.ts: treeVertex, ra and rb from a hash of the place) is smallest: a trunk with a platform round it must not lean."""
    a = np.arange(-3, 4); x, z = (g.ravel() for g in np.meshgrid(round((e-ORIGIN[0])/SCALE)+a, round((ORIGIN[1]-n)/SCALE)+a)); u = np.uint32
    s = (x.astype('i8') & 0xffffffff).astype(u)*u(73856093) ^ (z.astype('i8') & 0xffffffff).astype(u)*u(19349663)
    s ^= s >> u(16); s = s*u(0x7feb352d); s ^= s >> u(15); s = s*u(0x846ca68b); s ^= s >> u(16)
    k = np.argmin(np.hypot((s & u(1023))/1023-.5, (s >> u(10) & u(1023))/1023-.5)); return ORIGIN[0]+x[k]*SCALE, ORIGIN[1]-z[k]*SCALE

def fixed(t, box, scan):
    """Puts those inside `box` (e0, n0, e1, n1) into the table of placed trees; `scan`: the table before anything was moved; new columns fix_d and fix_base hold the trunk and the bottom of the crown."""
    t = t.assign(fix_d=np.nan, fix_base=np.nan); new = []; gone = np.zeros(len(t), bool); P, S = (q[['e', 'n']].to_numpy(float) for q in (t, scan)); H, SH, SR = (a.to_numpy(float) for a in (t.height, scan.height, scan.radius))
    for q in LIST:
        for e, n in q['at']:
            if not (box[0] <= e < box[2] and box[1] < n <= box[3]): continue
            d = np.hypot(*(P-(e, n)).T); gone |= (d < NEAR) | (d < SAME) & (H > TALL); big = (np.hypot(*(S-(e, n)).T) < SAME) & (SH > .5*q['height'][0])
            h = np.clip(SH[big].max() if big.any() else np.mean(q['height']), *q['height']); r = np.clip(SR[big].max() if big.any() else np.mean(q['radius']), *q['radius']); e, n = upright(e, n)
            new.append(dict(e=e, n=n, height=h, radius=r, room=r, rec=CODE[q['kind']], dbh=q['trunk']*100, base=np.nan, src='fixed', city=True, wood=False, walk=False, street=False, stuck=False, kerb=99., deck=99., shift=0., fix_d=q['trunk'], fix_base=np.ceil(q['clear']/h*20)/20))
    return pd.concat([t[~gone], pd.DataFrame(new)], ignore_index=True) if new else t
