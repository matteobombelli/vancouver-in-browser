"""The pipe bridge from the Burnaby refinery over the railway and its wharf on Burrard Inlet with two oil barges and a tug, from the 2022 scan.
usage: python landmarks/burnaby-refinery-wharf/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'burnaby-mountain-terminal'))
from tanks import *
m = mesh()
# the pipe bridge over the railway, then the pipes along the wharf's approach (deck at 4.1 m) and what stands on it
Z = 4.1; H = [(499575, 5459655), (499577, 5459720), (499608, 5459774)]; z = [top(*q, 2., 92, 2) for q in H]; gallery(m, [(*q, h) for q, h in zip(H, z)], 3.4, 3.0, col=STEEL, roof=(120, 126, 128), mat='steel', lmat='steel', open_=True, span=26)
for a, b in zip([(*q, h-2.4) for q, h in zip(H, z)], [(*q, h-2.4) for q, h in zip(H[1:], z[1:])]): [m.tube((a[0]+o, a[1], a[2]), (b[0]+o, b[1], b[2]), .22, .22, (190, 194, 194), 'pipe', 5) for o in (-1.1, -.4, .3, 1.)]
W = [(499608, 5459774), (499634, 5459800), (499712, 5459882), (499726, 5459906)]; rack(m, [(*W[0], z[2]-1), (*W[1], 7.6), (*W[2], 7.8), (*W[3], 7.8)], 4.6, (-1.5, 0), 5, 7, foot=lambda e, n: Z, brace=0)
A = Frame(m, 499725, 5459915, 0); A.box(-4, 4, -4, 4, Z, Z+10.4, (206, 210, 208), 'paint', topcol=(160, 164, 164)); A.box(-4.05, 4.05, -4.05, 4.05, Z+7.4, Z+9, (44, 54, 62), 'glass', top=False)
for e in (499686, 499694, 499702):                                                 # loading arms, folded over the barge
    m.tube((e, 5459917, Z), (e, 5459917, Z+7), .28, .24, (214, 176, 60), 'paint', 6); m.tube((e, 5459917, Z+7), (e, 5459922, Z+10.5), .2, .16, (214, 176, 60), 'paint', 5); m.tube((e, 5459922, Z+10.5), (e, 5459924.5, Z+6), .16, .14, (214, 176, 60), 'paint', 5)
L = [(499672, 5459914), (499712, 5459915), (499640, 5459809), (499695, 5459867)]
for e, n in L: m.tube((e, n, Z), (e, n, Z+9), .1, .08, STEEL, 'steel', 5); A = Frame(m, e, n, 0); A.box(-.35, .35, -.35, .35, Z+9, Z+9.25, (255, 230, 180), 'lamp', bottom=True)
barge(m, 499692, 5459931.5, 90, 96, 22, 9.4, house=(-37, 7, 15, 3)); barge(m, 499670.5, 5459897, 90, 79, 19.5, 4.9, hull=(70, 74, 66), house=(28, 13, 10, 3.4)); barge(m, 499660, 5459953, 35, 24, 8.5, 3.6, hull=(38, 40, 46), house=(1, 9, 6, 8.2), top_=(150, 60, 46), gear=False)
K = [shapely.LineString(H).buffer(2.6), shapely.LineString(W).buffer(3.4), shapely.box(499640, 5459919.5, 499746, 5459944), shapely.box(499630, 5459886, 499711, 5459908), shapely.box(499720, 5459910, 499730, 5459920), shapely.Point(499660, 5459953).buffer(12)]
wharf = shapely.Polygon([(499557, 5459629), (499574, 5459629), (499577, 5459662), (499557, 5459662)])
card('burnaby-refinery-wharf', 'Burnaby refinery wharf', 499650, 5459800, 330, outlines_in(wharf), covers=rings(K+[wharf]), lights=[[e, n, 13.2] for e, n in L])
smooth(m, mats=('paint', 'cast', 'pipe')); m.write('burnaby-refinery-wharf', leaf(499650, 5459800))
