"""The one place that knows coordinates. Everything else imports from here.

Map space  : EPSG:3157 / 26910 (NAD83 UTM 10N), metres, heights as in the 2022 scan (CGVD28).
World space: what the viewer uses. x = east, y = up, z = SOUTH, metres, origin at ORIGIN.
Tiles      : SW corner names "E_N". Source tiles are 1500 m, leaves 500 m (3 x 3 per source tile)."""
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW, WORK, OUT = ROOT/'data/raw', ROOT/'data/work', ROOT/'viewer/public/tiles'
CRS, ORIGIN, SRC, LEAF = 26910, (491000, 5456000), 1500, 500
SLICE = '490500_5458500'
# metres to ADD to a source's coordinates (after reprojecting to CRS) so it sits on the 2022 scan. Measured on the slice.
SHIFT = {'overture': (2.24, -0.64), 'osm': (2.24, -0.64), 'city': (1.00, -0.13),
         'dnv': (1.33, -0.52), 'ubc': (1.13, -0.36),            # measured on 12 and 9 leaves with pipeline.towns.offset: they agree within 0.1 m
         'by': (1.15, -0.34),                                   # the same, on 12 leaves; its lamp posts say (1.00, -0.43)
         'landcover': (1.85, 0.15)}                             # the 5 m map: its tall classes over the scanned height, median of six places
def parse(name): e, n = name.split('_'); return int(e), int(n)
def leaves(src): e, n = parse(src); return [f'{e+i*LEAF}_{n+j*LEAF}' for j in range(3) for i in range(3)]
def world(e, n, h): return e-ORIGIN[0], h, -(n-ORIGIN[1])
def corner(name):
    """World position of a tile's SW corner at height 0: the translation of that tile."""
    e, n = parse(name); return world(e, n, 0)
def lock(name):
    """An open, locked file: keep the result in a variable for as long as only one process may go on."""
    import fcntl
    (WORK/'tmp').mkdir(parents=True, exist_ok=True); f = open(WORK/'tmp'/f'{name}.lock', 'w'); fcntl.flock(f, fcntl.LOCK_EX); return f
