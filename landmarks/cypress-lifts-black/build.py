"""Cypress Mountain, the lifts on Black Mountain's side of the valley and at the base: Eagle Express, Raven Ridge, Easy Rider and the old double chair Midway. Pylons and lines as mapped, arm heights from the 2022 scan.
usage: python landmarks/cypress-lifts-black/build.py"""
from lift import *
m = Mesh(*MATS)
L = [Lift(m, 'Eagle Express Quad', 2.45, 4, 28.6, ('hood', -6, 13.5), ('hood', -.5, 13.5)), Lift(m, 'Raven Ridge Quad', 2.35, 4, 18., ('wheel', -6, 5), ('wheel', -2.5, 3), .3), Lift(m, 'Easy Rider Quad', 2.35, 4, 22.3, ('wheel', 0, 8), ('wheel', -4, 2)), Lift(m, 'Midway Chair', 2., 2, 18., ('wheel', -1.5, 4), ('wheel', -5, 1))]
if __name__ == '__main__':
    print([(l.seen, [round(z-ground(*l.xy(a)), 1) for a, z in l.N]) for l in L]); print({x[0]: len(T) for x, T in zip(m.mat, m.T)})
    card('cypress-lifts-black', 'Cypress Mountain chair lifts', 485080, 5471240, 1180, list(mapped((485041, 5471626))), covers=[p for l in L for p in l.plans()]); smooth(m); m.write('cypress-lifts-black', '485000_5471000')
