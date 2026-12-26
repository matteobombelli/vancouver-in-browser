"""Waterfront's SeaBus terminal (1977): a low roof folded over two slips, at the end of the covered walkway from the station.
usage: python landmarks/seabus-terminal/build.py      (outline from the map, roof and slots measured in the 2022 scan, slips from the mapped pier, which pipeline/shoreworks draws below the floor; parts in berths.py)"""
import sys, pathlib
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[1]/'port-cranes')]
from shapes import *
from kit import smooth, mapped, card
from berths import terminal
m = Mesh(('panels', .7, 0, None), ('glass', .08, .4, None), ('metal', .45, .4, None), ('paint', .6, 0, None), ('warm', .6, 0, (1.0, .8, .52)), ('cast', .9, 0, None), ('board', .9, 0, None))
(slug, plan), = [(k, g) for k, g in mapped((492050, 5459365)).items() if g.area > 3000]
notes, F, hat = terminal(m, (492040, 5459376), 61.7, plan, [((7.2, 4.6), 1), ((7.2, 40.05), -1)], -26.9, [(19., 'out'), (22.7, 'in'), (26.4, 'out')], (72, 92, 104))
card('seabus-terminal', 'Waterfront SeaBus terminal', *F.xy(3, 22), 110, [slug], **notes); smooth(m); m.write('seabus-terminal', '492000_5459000')
