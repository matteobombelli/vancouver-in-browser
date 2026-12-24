"""The Squamish Nation's welcome figure at Ambleside, on the end of the breakwater, arms open towards the water. Place, height and reach of the arms are from the 2022 scan. Only the plain standing figure is drawn:
its carving and painting belong to the carver and the Nation.  usage: python landmarks/ambleside-welcome-figure/build.py"""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'stanley-park-pavilions')); from shapes import *; import kit
M = kit.Mesh(('carved', .85, 0, None), ('rock', .95, 0, None)); E, N, G = 489046.6, 5463354.3, kit.ground(489046.6, 5463354.3); CEDAR, DARK, STONE = (150, 108, 72), (118, 82, 54), (132, 130, 124)
c = lambda z, rx, ry, dy=0., n=12: ring((E, N+dy, z), rx, ry, 0, n)
ball(M, (E, N, G+.35), 1.5, 1.3, .8, STONE, 'rock', n=11, k=5, jit=.1, seed=3); B = G+1.0
loft(M, [c(B, .62, .5), c(B+1.2, .56, .46), c(B+2.6, .5, .42), c(B+3.3, .5, .4), c(B+4.1, .6, .42), c(B+4.45, .5, .36), c(B+4.62, .24, .22)], CEDAR, 'carved'); loft(M, [c(B+.02, .66, .54), c(B+.3, .66, .54)], DARK, 'carved')
ball(M, (E, N-.02, B+5.0), .34, .34, .46, CEDAR, 'carved', n=12, k=7); loft(M, [c(B+5.2, .56, .56), c(B+5.27, .54, .54), c(B+5.62, .24, .24), c(B+5.72, .2, .2)], DARK, 'carved', bottom=True)              # a woven hat
for q in (-1, 1):
    P = [np.array(p) for p in ((E+q*.42, N, B+4.22), (E+q*1.0, N-.2, B+4.02), (E+q*1.62, N-.62, B+4.2))]; M.tube(P[0], P[1], .21, .18, CEDAR, 'carved', 8, True); M.tube(P[1], P[2], .18, .13, CEDAR, 'carved', 8, True); ball(M, P[1], .185, .185, .185, CEDAR, 'carved', n=8, k=4); ball(M, P[2]+(q*.12, -.14, .06), .2, .24, .07, CEDAR, 'carved', a=-30*q, n=8, k=3)
print(round(G, 2), 'top', round(B+5.72, 1)); kit.card('ambleside-welcome-figure', 'Welcome Figure, Ambleside', E, N, 12); M.write('ambleside-welcome-figure', '489000_5463000')
