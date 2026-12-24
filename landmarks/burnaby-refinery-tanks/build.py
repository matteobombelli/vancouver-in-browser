"""The tank farm of the Burnaby refinery on the slope above the railway, from the 2022 scan.
usage: python landmarks/burnaby-refinery-tanks/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-mountain-terminal'))
from tanks import *
m = mesh(); T = resolve(site((499160, 5459480, 499760, 5459880))); F = [f for _, _, f in T]
for i, q, f in T: draw(m, f, sides=30 if f['r'] > 12 else 22 if f['r'] > 7 else 14, pipe=(i.encode()[0]*40) % 360 if f['r'] > 9 else None, small=f['r'] < 6)
print(len(T), 'tanks')
for a, b in ((499310, 5459660), (499396, 5459618)), ((499396, 5459618), (499462, 5459568)), ((499462, 5459568), (499545, 5459545)), ((499545, 5459545), (499556, 5459622)): rack(m, [a, b], 2.4, (0,), 5, 9, high=1.1, brace=0)       # pipes on sleepers between the tanks
R = discs(F, 1.)
card('burnaby-refinery-tanks', 'Burnaby refinery tank farm', 499450, 5459680, 620, outlines_in(*R), covers=rings(R))
smooth(m, mats=('paint', 'cast', 'pipe')); m.write('burnaby-refinery-tanks', leaf(499450, 5459680))
