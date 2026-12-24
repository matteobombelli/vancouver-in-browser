"""Cypress Mountain, the lifts on Mount Strachan: Lions Express from the base and, above it, the Sky Quad, which is newer than the 2022 scan: its pylons stand where OpenStreetMap has them, their height is estimated.
usage: python landmarks/cypress-lifts-strachan/build.py"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]/'cypress-lifts-black'))
from lift import *
m = Mesh(*MATS)
L = [Lift(m, 'Lions Express Quad', 2.45, 4, 28.5, ('hood', -14, 7.5), ('hood', -.5, 20.5)), Lift(m, 'Sky Quad', 2.4, 4, 18., ('wheel', -5, 5), ('wheel', -3, 3), new=True)]
print([(l.seen, [round(z-ground(*l.xy(a)), 1) for a, z in l.N]) for l in L]); print({x[0]: len(T) for x, T in zip(m.mat, m.T)})
card('cypress-lifts-strachan', 'Cypress Mountain chair lifts, Mount Strachan', 485550, 5472350, 1500, list(mapped((485225, 5471635), (485870, 5472404))), covers=[p for l in L for p in l.plans()]); smooth(m); m.write('cypress-lifts-strachan', '485500_5472000')
