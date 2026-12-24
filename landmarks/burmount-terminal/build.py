"""The two small tank yards beside Underhill Avenue and Lougheed Highway, below Burnaby Mountain: white tanks sized from the 2022 scan.
usage: python landmarks/burmount-terminal/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-mountain-terminal'))
from tanks import *
m = mesh(); T = resolve(site((505060, 5456280, 505230, 5456440))+site((505460, 5455940, 505600, 5456090))); F = [f for _, _, f in T]
for i, q, f in T: draw(m, f, pipe=None if f['r'] < 5 else 90, sides=None if f['r'] > 5 else 16); print(i[:8], {k: round(v, 1) for k, v in f.items()})
lathe(m, (505088.5, 5456354), [(4.6, 89.6), (4.6, 92.6), (3.9, 94.4), (2.2, 95.4), (.05, 95.7)], PAINT, 'paint', 20)      # a small gas holder on the roof of one
R = discs(F, 1.); card('burmount-terminal', 'Tank yards on Underhill Avenue', 505320, 5456190, 620, outlines_in(*R), covers=rings(R)); smooth(m, mats=('paint', 'cast')); m.write('burmount-terminal', leaf(505320, 5456190))
