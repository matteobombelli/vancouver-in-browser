"""Shell's Shellburn terminal: the tanks left on the hill, the two low ones at the shore, and what stands on its jetty, from the 2022 scan.
usage: python landmarks/shellburn-terminal/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-mountain-terminal'))
from tanks import *
m = mesh(); T = [t for t in resolve(site((502090, 5459020, 502800, 5459260), ('storage_tank', 'gasometer', 'silo'))) if t[2]['rim']-t[2]['foot'] > 3]; F = [f for _, _, f in T]; L = []; YEL = (214, 176, 60)
for f in F:
    if not np.isfinite(f['mid']): f['mid'], f['half'] = f['edge']+1.2, f['edge']+.7          # only the ribs of this roof were seen
for i, q, f in T: draw(m, f, pipe=(i.encode()[0]*40) % 360, sides=40); print(i[:8], {k: round(float(v), 1) for k, v in f.items()})
Z = 4.4; A = Frame(m, 502625, 5459622, 90)                                         # the jetty: deck at 4.4 m in the scan
for u in (-6, 0, 6): A.box(u-.5, u+.5, -4.5, -3.5, Z, Z+1, CONC, 'cast'); A.tube((u, -4, Z+1), (u, -4, Z+7), .26, YEL, 'paint', 6); A.tube((u, -2.6, Z+6), (u, -8, Z+12), .18, YEL, 'paint', 5); A.tube((u, -8, Z+12), (u, -9, Z+6), .15, YEL, 'paint', 5)
A.box(-24, -17, -1.6, 3, Z, Z+3.2, (206, 210, 208), 'paint', topcol=(150, 154, 156)); A.box(-24.05, -16.95, -1.65, 3.05, Z+1.3, Z+2.3, (44, 54, 62), 'glass', top=False)
for q in range(3): A.tube((-10, 3+q*.7, Z+.7), (52, 3+q*.7, Z+.7), .2, (196, 200, 200), 'pipe', 5)
for e, n in ((502582, 5459618), (502630, 5459616), (502680, 5459600), (502683, 5459530), (502683, 5459460)): m.tube((e, n, Z-.4), (e, n, Z+9), .12, .08, STEEL, 'steel', 6); B = Frame(m, e, n, 0); B.box(-.5, .5, -.25, .25, Z+9, Z+9.25, (255, 230, 180), 'lamp', bottom=True); L.append([e, n, round(Z+9, 1)])
rack(m, [(502682.3, 5459600, 6.), (502682.3, 5459392, 6.2), (502682.3, 5459372, 7.)], 2.2, (0,), 3, 8, foot=lambda e, n: max(0., ground(e, n)), brace=0)
R = discs(F, 1.); card('shellburn-terminal', 'Shellburn terminal', 502440, 5459300, 760, outlines_in(*R), covers=rings(R), lights=L); smooth(m, mats=('paint', 'cast', 'pipe')); m.write('shellburn-terminal', leaf(502440, 5459300))
