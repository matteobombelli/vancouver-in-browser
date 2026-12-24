"""The small tanks at the chemical works by the inlet at Barnet, from the 2022 scan.
usage: python landmarks/barnet-tanks/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-mountain-terminal'))
from tanks import *
m = mesh(); T = resolve(site((506300, 5459590, 506400, 5459680))); F = [f for _, _, f in T]
for i, q, f in T:
    f['rim'] = max(f['edge'] if f['share'] == 0 else f['rim'], f['foot']+1.6); f['edge'] = f['mid'] = f['half'] = f['rim']+.2; draw(m, f, small=True); print(i[:8], {k: round(float(v), 1) for k, v in f.items()})
for x, y in ((0, 1), (2, 3)): m.tube((F[x]['e'], F[x]['n'], F[x]['rim']+.7), (F[y]['e'], F[y]['n'], F[y]['rim']+.7), .12, .12, STEEL, 'steel', 5) if len(F) > y and np.hypot(F[x]['e']-F[y]['e'], F[x]['n']-F[y]['n']) < 12 else None
R = discs(F, .6); card('barnet-tanks', 'Barnet tanks', 506349, 5459634, 80, outlines_in(*R), covers=rings(R)); smooth(m, mats=('paint', 'cast', 'pipe')); m.write('barnet-tanks', leaf(506349, 5459634))
