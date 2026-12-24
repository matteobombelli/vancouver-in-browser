"""Rooms behind the doors: python -m pipeline.interiors.pack 490500_5458500   (after pipeline.shops.pack of the same tile)
One record a shop, lobby or house hall: a rectangle inside the real outline, behind the glass that layers-lib/facade.ts paints on that wall, so that the
real opening stands exactly where the painted one was. Real: outline, wall, trade, name, floor level, storey height, most door places. INVENTED: party walls, depth, contents.
-> tiles/interiors/SRC.bin (records, then all names as UTF-8), index.json. The viewer half is viewer/src/layers/interiors.ts, which furnishes the rooms."""
import sys, re, time, zlib, pickle, numpy as np, pandas as pd, shapely
from pipeline.common.grid import WORK, parse, world
from pipeline.common.footprints import footprints
from pipeline.common import parts
from pipeline.shops.pack import windows

KINDS = '''cafe restaurant noodle fastfood bar bakery grocery supermarket clothes shoes books pharmacy bank salon barber florist hardware electronics gallery clinic
gym laundry office goods optician hotel flats offices hall library worship house vacant garage pets cannabis liquor travel furniture sports jewels'''.split()   # new ones at the end: tiles packed earlier keep their numbers
#             widest, deepest room (metres)
SIZE = dict(cafe=(11, 13), restaurant=(13, 16), noodle=(10, 14), fastfood=(11, 13), bar=(12, 16), bakery=(9, 10), grocery=(13, 18), supermarket=(26, 34), clothes=(14, 18), shoes=(11, 13), books=(12, 18), pharmacy=(14, 18),
            bank=(12, 11), salon=(9, 13), barber=(7, 12), florist=(8, 10), hardware=(14, 20), electronics=(12, 14), gallery=(10, 12), clinic=(8, 8), gym=(13, 15), laundry=(9, 14), office=(12, 12), goods=(11, 14), optician=(9, 11),
            hotel=(14, 12), flats=(7, 7.5), offices=(11, 9.5), hall=(10, 11), library=(20, 22), worship=(16, 24), house=(9.5, 7), vacant=(11, 13), garage=(13, 12), pets=(10, 13), cannabis=(8, 9), liquor=(13, 16), travel=(8, 10),
            furniture=(16, 18), sports=(13, 16), jewels=(9, 9))
# the first pattern that fits the name decides, as far as the recorded trade allows it; then the trade itself
NAMED = [(k, re.compile(p, re.I)) for k, p in [
    ('clinic', r'dental|dentist|denture|orthodon|physio|chiro(?!n)|acupunct|veterin|animal (hosp|clin|emerg|med|well|derm)|pet hosp|pet clinic|cat clinic|\bclinic\b(?!al)|medical|hearing|imaging|\blab\b.*blood|lifelabs|health care'),
    ('gym', r'fitness|\bgym(?!bor)|yoga|pilates|cross ?fit|martial|jiu|tae ?kwon|karate|judo|\bmma\b|boxing|\bkrav\b|capoeira|kung.?fu|wing chun|fencing|ballet|\bdance|\bbarre\b|spinco|\bf45|workout|athletics?\b|9 ?round|30 minute hit|fit ?4 ?less|barry.s\b|orangetheory|gracie|lagree|conditioning|personal train'),
    ('gym', r'\b(tennis|golf|curling|badminton|squash|climbing|bowl(s|ing)|billiard|rowing|swim)\w*\b.*\b(club|centre|center|academy|gym)|racquet'), ('goods', r'\bgifts?\b|souvenir|cigar|miniso|\bdollar|stationer|\btoys?\b|hobb(y|ies)'), ('laundry', r'laundr|dry ?clean|\bcleaners|fabricare|\btailor|alteration'), ('pets', r'\bpets?\b|petsmart|bosley|tisol|\bdog(s|go)?\b|\bcats?\b|groom(?!ing)|\bpaws?\b'),
    ('shoes', r'\bshoes?\b|bootery'), ('supermarket', r'\biga\b|safeway|save.on|whole foods|no frills|superstore|costco|t ?& ?t super|supermarket|stong|choices market|nesters|real canadian|h.?mart|urban fare|fresh ?st|thrifty foods|buy.low|donald.s market'),
    ('liquor', r'liquor|\bwines?\b(?! bar)|beer (and|&)|brewery store|spirits'), ('cannabis', r'cannabis|dispensar|\bvape|smoke shop|\bcannt|\bweed|\bcanna\b|canapa|value buds|vapor|smoke city|\bbong|\bkush\b'), ('bar', r'tasting (room|bar)|distill|brew(ing|ery|pub)|\bpub\b|tavern|\bwine bar'),
    ('noodle', r'pho\b|phở|ramen|noodle|sushi|izakaya|wok\b|szechuan|sichuan|dumpling|dim sum|wonton|hot ?pot|udon|bbq house|congee'),
    ('cafe', r'bubble|boba|\btea\b|gelat|ice cream|creamery|juice|coffee|espresso|caf[eé]\b|starbucks|tim horton|blenz|waffle'),
    ('fastfood', r'mcdonald|subway|a&w|burger|pizza|slice|donair|shawarma|falafel|falafal|taco|kfc|wendy|popeyes|dairy queen|five guys|japadog|quesada|freshii|chicken|sandwich|poke\b|hot dog|fries|salad'),
    ('barber', r'barber'), ('salon', r'hair|nails?\b|salon|beauty|lash|\bbrows?\b|\bspa\b|\bwax|\baesthet|\besthet|tattoo|massage|skin ?care|tanning|grooming'), ('florist', r'\bflor(al|ist|a$)|flower|garden (cent|suppl|works)|plant shop|bouquet'),
    ('jewels', r'jewel|goldsmith|\bgold$|watch(es)?\b|\bbirks|tiffany(?! br)|cartier|rolex|hublot|breitling|bvlgari|ben bridge|chow tai fook|^graff$|yurman|swarovski|pandora$|montecristo|\bdiamonds?$'),
    ('optician', r'optic|optom|eye ?wear|eye ?care|eye ?glass|glasses|spectacle|specsaver|sunglass|vision\b|^clearly|warby parker|bailey nelson|oliver peoples|ollie quinn'),
    ('sports', r'\bbikes?\b|bicycl|\bcycles?\b|cycling|cyclery|velo\b|\bskis?\b|snowboard|skate|\bsurf|kayak|sporting|\bsports?\b|sport ?chek|(?<!urban )outfitters|scuba|diving|golf|hockey|tennis|soccer|\bmec\b|mountain equipment|running room|\bcomor\b'),
    ('furniture', r'furnitur|furnish|\bsofas?|\bcouch|mattress|sleep country|\bbeds?\b|bedding|interiors?\b|west elm|crate (&|and) barrel|pottery barn|\bikea|structube|^the brick$|\beq3|carpets?\b(?!.*(clean|floor))|\brugs?\b|\bblinds\b|closets|kitchens\b|cabinets?\b|upholster|antiques?\b|h[aä]stens|roche bobois|ligne roset|avenue road|lazzoni|appliance|home ?(decor|wares)|house ?wares'),
    ('books', r'books?\b|bookstore|\bindigo\b(?! pharm)|chapters|comics?\b|records\b|vinyl'), ('shoes', r'shoe|footwear|sneaker|boots?\b|adidas|nike|foot locker|softmoc|fluevog|new balance'),
    ('electronics', r'telus|rogers(?!.{0,2} choc)|\bbell\b|\bfido\b|freedom mobile|\bmobile|wireless|(?<!franco)phones?\b|computer|electronic|best buy|apple store|camera|\baudio|hi.?fi\b|the source$|digital|koodo|virgin plus|gadget|game ?stop'),
    ('hardware', r'hardware|home depot|rona\b|paints?\b|lumber|plywood|tools?\b|plumb|electric(al)? supply|lighting|lock ?smith|\blocks?\b|benjamin moore|sherwin|\bhilti|flooring|\btiles?\b'),
    ('travel', r'travel|flight centre|tours\b|insurance|realty|real estate|(cald|cold)well banker|currency|exchange|immigration|\btax\b|postal|ups store|parcel|courier|\b(im)?print(ing|ers?|s)?(\b|\d)|cop(y|ies)|canada post'),
    ('library', r'library(?!.*tool)|reading room'), ('pharmacy', r'pharm|drugs?\b|shoppers|rexall|vitasave|vitamin|nutrition|herbal|ginseng|chinese med'), ('hall', r'food bank|funeral|memorial|theat(re|er)|cinema|cineplex|playhouse'),
    ('bank', r'\bbank\b|\bcredit union|vancity$|\btd\b|\brbc\b|cibc|scotia|\bbmo\b|hsbc|coast capital|money ?mart|blueshore'),
    ('clothes', r'cloth|fashion|boutique|apparel|denim|lululemon|aritzia|wear\b|thrift|vintage|old navy|\bgap\b|zara|roots|bridal|\bh ?& ?m\b|uniqlo|winners|marshalls|nordstrom|simons\b|holt renfrew|hudson.?s bay|helly hansen|fjallraven|arc.?teryx|patagonia|value village|salvation army|team store|brooks brothers|abercrombie|lingerie'),
    ('bakery', r'bak(ery|e|eshop|ehouse)\b|boulang|patisser|bread|donut|bagel|cakes?\b|cookie|chocola'), ('grocery', r'grocer|market|convenience|7-eleven|circle k|produce|\bmeats?\b|butcher|seafood|fish\b|\bdeli\b|general store|corner store|mini ?mart|\bfoods?\b(?! (hall|equip))|fruit|\bcheese|jerky|organics?$'),
    ('gallery', r'galler(y|ies)|fine art|studio art|art ?(box|works)|framing'), ('clinic', r'wellness|health\b|therap')]]
TRADE = dict(restaurant='restaurant', cafe='cafe', bar='bar', bakery='bakery', grocery='grocery', pharmacy='pharmacy', health='clinic', beauty='salon', bank='bank', clothing='clothes', sport='gym', office='office', services='office',
             auto='garage', culture='hall', public='hall', school='hall', worship='worship', hotel='hotel', industry='office', vacant='vacant', apartment='flats', other='goods')
# what a name may make of a recorded trade: "Flora Lee Physiotherapy" sells no flowers, "The Library" may well be a bar
MAY = dict(vacant='', hotel='', worship='', auto='', bar='cafe fastfood salon', restaurant='noodle cafe fastfood bakery salon', cafe='cafe bakery noodle fastfood books', health='clinic gym optician pharmacy salon laundry', beauty='salon barber clinic florist shoes clothes optician pets', public='library gym clinic hall travel florist', school='library gym', culture='gym gallery hall florist clothes books', sport='gym sports clothes shoes grocery cannabis')
MAY = {k: set(v.split()) for k, v in MAY.items()}; FUEL = re.compile(r'petro.?can|chevron|\besso\b|^shell\b|husky|^mobil\b|\bgas\b|^domo\b|fuel', re.I); ART = re.compile(r'\bart|museum|photo|print|studio', re.I)
def kind_of(name, trade):
    if trade == 'auto' and FUEL.search(name): return 'grocery'          # one pays for petrol in a small shop
    if trade == 'culture' and ART.search(name) and not NAMED[1][1].search(name): return 'gallery'
    return next((k for k, p in NAMED if (trade not in MAY or k in MAY[trade]) and p.search(name)), TRADE.get(trade, 'goods'))

REC = np.dtype([('x', '<u4'), ('z', '<u4'), ('y', '<u2'), ('yaw', '<u2'), ('w', '<u2'), ('d', '<u2'), ('h', 'u1'), ('kind', 'u1'), ('seed', '<u2'),
                ('px', '<i2'), ('pitch', '<u2'), ('n', 'u1'), ('lo', 'u1'), ('hi', 'u1'), ('y0', '<i2'), ('y1', '<i2'), ('s0', 'i1'), ('s1', 'i1'), ('back', 'u1'), ('look', 'u1'),
                ('dx', '<u2'), ('dw', 'u1'), ('dh', 'u1'), ('dcol', '<u2'), ('dkind', 'u1'), ('dform', 'u1'), ('wall', '<u2'), ('num', '<u2'), ('sl', 'u1'), ('sr', 'u1'), ('name', 'u1')])
# the second shop window of a room at a street corner, in its right or left side wall: these records follow the names. Bays run from the left as seen from that street
CORNER = np.dtype([('room', '<u2'), ('right', 'u1'), ('px', '<i2'), ('pitch', '<u2'), ('n', 'u1'), ('lo', 'u1'), ('hi', 'u1'), ('y0', '<i2'), ('y1', '<i2'), ('s0', '<i2'), ('s1', '<i2'), ('back', 'u1'), ('look', 'u1')])
VIEW = 4.                                              # so far a second shop window must look into the open, not at the next house
THICK = .22                                            # of a front wall, as T in layers-lib/interiors/plan.ts
PAD, WALL, STEP = 60, .1, .25                          # reach beyond the tile; half a party wall; grid in which the free floor is looked for
NODOOR, SINGLE, DOUBLE, MAIN, HOME = range(5)

def share(run, claims):
    """Party walls: where one room ends and the next begins, on the painted pier nearest the middle of what lies between two fronts."""
    piers = [w['x'] for f in run['faces'] if (w := run['win'].get(id(f)))]+[w['x']+w['B'] for f in run['faces'] if (w := run['win'].get(id(f)))]
    piers = np.unique(np.concatenate(piers)) if piers else np.zeros(0)
    def snap(m, lo, hi):
        p = piers[(piers >= lo) & (piers <= hi)]; return float(p[np.abs(p-m).argmin()]) if len(p) else m
    for c in claims: c['oa'], c['ob'] = next(((a, b) for a, b in run['open'] if a-.1 <= c['q'] <= b+.1), (run['a'], run['b']))
    for i, c in enumerate(claims):
        prev, nxt = (claims[i-1] if i else None), (claims[i+1] if i+1 < len(claims) else None); wide = SIZE[c['kind']][0]; grow = max((wide-(c['b']-c['a']))/2, .5)
        for side, other in ((-1, prev), (1, nxt)):
            edge, end = (c['a'], c['oa']) if side < 0 else (c['b'], c['ob'])
            if other is not None and (other['a']-c['b'] if side > 0 else c['a']-other['b']) < 2*grow+.6:
                far = other['a'] if side > 0 else other['b']; m = (edge+far)/2; lo, hi = sorted((edge-side*.8, far+side*.8))
                if c['door']: lo, hi = (max(lo, c['door'][1]+.25), hi) if side > 0 else (lo, min(hi, c['door'][0]-.25))
                if other['door']: lo, hi = (lo, min(hi, other['door'][0]-.25)) if side > 0 else (max(lo, other['door'][1]+.25), hi)
                m = snap(m, lo, hi) if lo < hi else m
            else:
                m = edge+side*grow
                m = snap(m, *sorted((edge-side*.3, m+side*.8))) if abs(m-edge) > .8 else m
                m = max(m, end) if side < 0 else min(m, end)
            c['l' if side < 0 else 'r'] = m
    for _ in range(12):                                # two shops pinned to one spot: the wall between them moves until neither is a corridor, as far as their doors allow
        for a, b in zip(claims, claims[1:]):
            if b['l']-a['r'] > .5 or min(a['r']-a['l'], b['r']-b['l']) > 2.8: continue
            lo = max(a['l'], a['door'][1]+.2 if a['door'] else -1e9); hi = min(b['r'], b['door'][0]-.2 if b['door'] else 1e9)
            if lo < hi: a['r'] = b['l'] = float(np.clip((a['l']+b['r'])/2, lo, hi))

def room(poly, others, run, c):
    """The largest rectangle behind the front l..r that stays in the building and out of the other rooms, and holds the door. -> (left, right, depth) or None. A door too near a corner loses up to 0.4 m on that side."""
    if not c['door']: return fit(poly, others, run, c, (c['q']-.6, c['q']+.6))
    a, b = c['door']; w = min(.4, (b-a-.85)/2)
    return next((got for u, v in ((0, 0), (w, 0), (0, w), (w, w))[:1 if c['kind'] == 'house' else 4] if (u+v < b-a-.8) and (got := fit(poly, others, run, c, (a+u, b-v)))), None)
def fit(poly, others, run, c, need):
    deep = SIZE[c['kind']][1]; l, r = min(c['l']+WALL+.02, need[0]-.05), max(c['r']-WALL-.02, need[1]+.05)
    q = np.append(np.arange(l, r-.1, STEP), r); d = np.arange(.2, deep+WALL, STEP); n = len(q)
    if n < 6: return None
    P = run['o']+np.multiply.outer(q, run['u'])[:, None]-np.multiply.outer(d, run['n'])[None]; free = shapely.contains_xy(poly, P[..., 0], P[..., 1])
    for (o, u, nn, l, r, dd) in others:
        v = P-o; a, b = v@u, -(v@nn); free &= ~((a > l-WALL) & (a < r+WALL) & (b > -.1) & (b < dd+2*WALL))
    reach = np.where(free.all(1), len(d), (~free).argmax(1))*STEP; best = None
    i0, i1 = max(np.searchsorted(q, need[0], 'right')-1, 0), min(np.searchsorted(q, need[1]), n-1)   # the last place left of the door, the first right of it
    glass = [(x0, x1) for f in run['faces'] if (win := run['win'].get(id(f))) for x0, x1, ok in zip(win['x']+win['lo']*win['B'], win['x']+win['hi']*win['B'], win['ok']) if ok]
    cuts = np.array([any(x0+.1 < v < x1-.1 for x0, x1 in glass) for v in q])                          # a party wall that would meet a window
    cost = .45 if c['kind'] == 'house' else .3
    left = np.minimum.accumulate(reach[:i1+1][::-1])[::-1]; right = np.minimum.accumulate(reach[i0:])
    for i in range(i0+1):
        for j in range(i1, n):
            dep = min(left[i], right[j-i0]); wide = q[j]-q[i]
            if dep < 2.2 or wide < 1.8: continue
            s = (wide*min(dep, deep*.6)+.15*wide*dep)*(1-cost*cuts[i]-cost*cuts[j])
            if best is None or s > best[0]: best = (s, i, j, dep)
    if best is None: return None
    _, i, j, dep = best; rng = np.random.default_rng(c['seed']); dep = min(dep-.05, deep*rng.uniform(.75, 1.), max(rng.uniform(2.2, 2.6)*(q[j]-q[i]), 6.))   # deeper than that is a tunnel: the rest is back of house
    return float(q[i]), float(q[j]), float(max(dep, 2.2))

def place(poly, todo):
    """Rooms for all fronts of one building -> [(left, right, depth) or None]. One that finds no space although it fits alone goes first in the next try."""
    order = list(range(len(todo))); best = None; tried = set()
    for _ in range(12):
        got = [None]*len(todo); rects = []
        for n, i in enumerate(order):
            c, r = todo[i]
            # what is still to come keeps a shallow strip behind its own front, or a deep room would take all from the shop round the corner
            later = [(q['o'], q['u'], q['n'], o['l'], o['r'], 3.4) for o, q in (todo[j] for j in order[n+1:]) if q is not r]
            got[i] = room(poly, rects+later, r, c) or (room(poly, rects, r, c) if later else None)
            if got[i]: rects.append((r['o'], r['u'], r['n'], *got[i]))
        value = sum(3-min(todo[i][0]['rank'], 2)//1 for i in range(len(todo)) if got[i])
        if best is None or value > best[0]: best = (value, got)
        late = next((i for i in order if not got[i] and i not in tried and room(poly, [], todo[i][1], todo[i][0])), None)
        if late is None: break
        tried.add(late); order.remove(late); order.insert(0, late)
    return best[1]

def corner(r, sides, g, near, l, rr, deep, door):
    """Does the room end at a wall of the same building that has a shop window too? Then its side moves up to that wall and its back to a pier there. -> (left, right, depth, right?, windows, which, first bay's place) or None"""
    best = None; quad = lambda a, b, D: shapely.polygons([r['o']+r['u']*x-r['n']*d for x, d in ((a, 0), (a, D), (b, D), (b, 0))])
    for right, s in ((k, s) for k in (0, 1) for s in sides if s['n']@r['u']*(1 if k else -1) > .99):
        to = 1 if right else -1; x = rr if right else l; at = r['o']+r['u']*x; q0 = (at-s['o'])@s['u']                         # along that wall, where this room begins; from there it runs to the right or to the left
        for f in s['faces']:
            if not (w := windows(f)): continue
            a, b = w['x']+w['lo']*w['B'], w['x']+w['hi']*w['B']; shut = np.any([(p0 < b) & (p1 > a) for p0, p1 in s.get('leaf', [])], 0) if s.get('leaf') else np.zeros(len(a), bool)      # where another door stands the paint stays
            d0, d1 = (a-q0, b-q0) if right else (q0-b, q0-a); ends = w['x']+w['B']-q0 if right else q0-w['x']
            ends = ends[(ends <= deep+.05) & (ends >= max(3, .6*deep))]; D = float(ends.max()) if len(ends) else deep; ks = np.flatnonzero(w['ok'] & ~shut & (d0 > .1) & (d1 < D-.1)); ks = max(np.split(ks, np.flatnonzero(np.diff(ks) > 1)+1), key=len)
            if not len(ks) or best and len(ks)*w['B'] <= best[0]: continue
            mid = (d0[ks].min()+d1[ks].max())/2; gap = (s['o']-at+r['n']*mid)@s['n']; edge = x+to*(gap-THICK); a, b = (l, edge) if right else (edge, rr)      # the two streets need not meet at a right angle
            if not .04 < gap < 1.3 or abs(r['n']@s['n'])*len(ks)*w['B'] > .07 or door and (door[1] > edge-.03 if right else door[0] < edge+.03) or shapely.area(shapely.difference(quad(a, b, D), g)) > .15: continue
            see = s['o']+s['u']*(w['x'][ks[0]]+w['x'][ks[-1]]+w['B'])/2
            if len(near.query(shapely.linestrings([see+s['n']*.5, see+s['n']*VIEW]), predicate='intersects')): continue
            best = len(ks)*w['B'], (a, b, D, right, w, ks, w['x'][ks[0]]-q0+(0 if right else D), f['top'])
    return best and best[1]

def even(ks, w):
    """The longest stretch of these bays whose sills and heads rise or fall evenly: a record can say no more. On a steep street the shop window takes a step of a whole storey; what lies beyond the step stays painted."""
    best = ks[:1]; flat = lambda k: k[-1]-k[0] == len(k)-1 and all(np.abs(v[k]-np.linspace(v[k[0]], v[k[-1]], len(k))).max() < .04 and np.ptp(v[k[:2]]) < 1.2 for v in (w['sill'], w['head']))
    for i in range(len(ks)): best = max([best]+[ks[i:j] for j in range(i+2, len(ks)+1) if flat(ks[i:j])], key=len)
    return best

def rgb565(c): return (c >> 19 & 31) << 11 | (c >> 10 & 63) << 5 | (c >> 3 & 31)

def lobby(b, titles, shops):
    """What a building's main door leads into."""
    t = titles.get(b.Index); tall = np.nan_to_num(b.roof_max-b.ground); cls = b._asdict().get('cls') or ''
    if t is not None:
        k = 'library' if re.search('library', t.name_, re.I) else 'worship' if re.search(r'cathedral|church\b|synagogue|temple\b|mosque', t.name_, re.I) else dict(hotel='hotel', apartment='flats', office='offices', school='hall', public='hall', worship='worship', culture='gallery', health='clinic').get(t.kind)
        if k: return k
    k = dict(hotel='hotel', apartments='flats', residential='flats', dormitory='flats', house='flats', detached='flats', terrace='flats', office='offices', commercial='offices', retail='offices', industrial='offices', school='hall', university='hall', college='hall', church='worship', hospital='clinic', civic='hall', public='hall').get(cls)
    return k or ('flats' if b.style in (2, 5) or b.style in (3, 4) and tall > 7.5 and not shops else 'offices')

def outlines(src):
    """The ground each building takes up as it is drawn: what lies under its roofs. The footprint can be larger (a porch, a notch that the simplified walls left out), and a room there would stand in the street. -> {bid: polygon}"""
    foot = footprints(src); poly = {}; area = lambda g: shapely.make_valid(g).buffer(0)
    for b, g in zip(foot.bid, foot.geometry): poly[b] = g if b not in poly else poly[b].union(g)
    for b in pickle.load(open(WORK/'G5'/f'{src}_built.pkl', 'rb')):
        roof = [shapely.polygons(p[:, :2][np.asarray(t).reshape(-1, 3)]) for w, p, t, n in b['lod']['2.2'] if not w and n[2] > .05]
        if roof and b['bid'] in poly: g = np.concatenate(roof); g = shapely.union_all(g[shapely.area(g) > 1e-4], grid_size=.001).buffer(.2, join_style='mitre').buffer(-.2, join_style='mitre'); poly[b['bid']] = shapely.intersection(area(g), area(poly[b['bid']]).buffer(.1), grid_size=.001)   # hairline gaps between two roofs are no walls; on a millimetre grid, or some shapes cannot be cut
    return poly

def run(src):
    T = time.time(); e0, n0 = parse(src); g = WORK/'names'/f'{src}_names.parquet'; names = pd.read_parquet(g); f = WORK/'C6'/f'{src}_fronts.pkl'
    if g.stat().st_mtime > f.stat().st_mtime: sys.exit(f'{src}: its names are newer than its fronts, so rooms would get the wrong names: run pipeline.shops.pack first')
    F = pickle.load(open(f, 'rb')); runs = F['runs']; poly = outlines(src)
    B = pd.read_parquet(WORK/'G5'/f'{src}_buildings.parquet', columns=['bid', 'class', 'ground', 'roof_max']).drop_duplicates('bid').set_index('bid').rename(columns={'class': 'cls'})
    st = pd.read_parquet(WORK/'G7'/f'{src}_style.parquet').drop_duplicates('bid').set_index('bid'); B['style'] = st['style'].reindex(B.index).fillna(3).astype(int); B = {b.Index: b for b in B.itertuples()}
    titles = {b.bid: b for b in names[names.role == 'building'].rename(columns={'name': 'name_'}).itertuples()}

    claims = {}; tenants = {}
    for i, k, a, b in F['shops']:
        s = names.loc[i]; claims.setdefault(k, []).append(dict(a=a, b=b, q=(a+b)/2, kind=kind_of(s['name'], s.kind), name='' if s.kind == 'vacant' else s['name'], num=int(s.number), door=None, seed=zlib.crc32(f"{s['name']}{s.x:.0f}{s.y:.0f}".encode()) & 65535, rank=1-s.score))
        tenants[runs[k]['bid']] = 1
    lost = 0
    for kind, k, q, z, w, h, colour, form, num in F['doors']:
        d = dict(z=z, h=h, colour=colour, form=form, num=int(num), type={'shop': DOUBLE if form & 1 else SINGLE, 'main': MAIN, 'home': HOME}.get(kind, SINGLE)); bid = runs[k]['bid']; here = claims.setdefault(k, [])
        if kind == 'shop':
            c = min((c for c in here if not c['door'] and c['a']-.5 < q < c['b']+.5), key=lambda c: abs(c['q']-q), default=None)
            if c is None: lost += 1; continue
        else:
            t = titles.get(bid); c = dict(a=q-w/2-.35, b=q+w/2+.35, q=q, kind='house' if kind == 'home' else lobby(B[bid], titles, tenants.get(bid)) if bid in B else 'flats', name=t.name_ if t is not None and kind == 'main' else '', num=int(num), seed=zlib.crc32(f'{bid}{q:.0f}{k}'.encode()) & 65535, rank=2 if kind == 'main' else 3); here.append(c)
        c['door'] = (q-w/2, q+w/2); c['d'] = d; c['num'] = int(num); c['a'] = min(c['a'], q-w/2-.1); c['b'] = max(c['b'], q+w/2+.1)   # num: 0 where another door of the building carries the number
    todo = []
    for k, cs in claims.items():
        r = runs[k]; r['win'] = {id(f): w for f in r['faces'] if (w := windows(f))}
        for c in cs:                                   # a lobby inside a shop's front: the shop keeps the side with its own door, else the wider one
            for o in cs:
                if o['rank'] < 2 or c['rank'] >= 2 or o['b'] <= c['a'] or o['a'] >= c['b']: continue
                right = sum(c['door'])/2 > o['q'] if c['door'] else c['b']-o['b'] > o['a']-c['a']
                if right: c['a'] = min(o['b'], c['door'][0]-.1 if c['door'] else 1e9)
                else: c['b'] = max(o['a'], c['door'][1]+.1 if c['door'] else -1e9)
        cs = sorted((c for c in cs if c['b']-c['a'] > .7), key=lambda c: c['a']+c['b'])
        for c in cs: c['q'] = (c['a']+c['b'])/2 if c['rank'] < 2 else c['q']
        share(r, cs); todo += [(c, r) for c in cs]
        if len(cs) == 1 and r['b']-r['a'] < 3.6:       # a door in a sliver of wall: the room behind may be wider than what one sees of it
            c = cs[0]; c['l'], c['r'] = min(c['l'], c['q']-2.4), max(c['r'], c['q']+2.4)
    todo.sort(key=lambda t: (t[0]['rank'], t[0]['seed']))

    sides = {}; [sides.setdefault(r['bid'], []).append(r) for r in runs]; second, floors = [], []; near = shapely.STRtree([g for g in poly.values()])
    for _, k, q, _, w, *_ in F['doors']: runs[k].setdefault('leaf', []).append((q-w/2-.1, q+w/2+.1))
    out, blob, why, left, front = [], [], {}, [], {}; cx, cy, cz = parts.corner(src); area, wait = {}, {}
    for t in todo: wait.setdefault(t[1]['bid'], []).append(t)
    for c, r in todo:
        bid = r['bid']; g = poly.get(bid)
        if g is None: continue
        if bid not in area:
            area[bid] = g.buffer(-WALL); shapely.prepare(area[bid])
            for (o, _), rect in zip(wait[bid], place(area[bid], wait[bid])): o['got'] = rect
        got = c['got']
        if not got: why['no space'] = why.get('no space', 0)+1; left.append((c['rank'], c['name'], c['kind'], 'no space', c['b']-c['a'], r['b']-r['a'], bool(c['door']), *(r['o']+r['u']*c['q']))); continue
        l, rr, deep = got; two = c['kind'] != 'house' and corner(r, sides[bid], g.buffer(.1), near, *got, c['door']) or None
        if two: l, rr, deep = two[:3]
        W = rr-l; c['door'] = c['door'] and (max(c['door'][0], l+.03), min(c['door'][1], rr-.03)); mid = sum(c['door'])/2 if c['door'] else c['q']
        # the face that carries the door, and its painted windows inside this room
        face = min(r['faces'], key=lambda f: (max(f['a']-mid, mid-f['b'], 0), -f['top'])); w = r['win'].get(id(face)); ks = []
        if w:
            xa, xb = np.maximum(w['x']+w['lo']*w['B'], l+.12), np.minimum(w['x']+w['hi']*w['B'], rr-.12); ks = np.flatnonzero((xb-xa > .45) & w['ok'])
        d = c.get('d')
        if d: floor = d['z']
        elif len(ks): floor = float(w['sill'][ks].min()-.33)
        else: why['no way in'] = why.get('no way in', 0)+1; left.append((c['rank'], c['name'], c['kind'], 'no way in', c['b']-c['a'], r['b']-r['a'], False, *(r['o']+r['u']*c['q']))); continue
        if len(ks): ks = ks[(w['head'][ks] > floor+1.2) & (w['sill'][ks] < floor+2.4)]
        ks = even(ks, w) if len(ks) else ks
        if len(ks) and c['kind'] == 'house' and (w['head'][ks].max()-floor > min(3.6, face['top']-floor-.1) or w['sill'][ks].min() < floor-.1): ks = ks[:0]   # windows of the floor above the hall, or half a floor below it on a slope, stay painted
        if not len(ks) and not d: continue
        top = face['top']; H = (float(np.median(w['top'][ks]))-.35 if len(ks) else min(top-.3, floor+3.2))-floor
        if len(ks): H = max(H, float(w['head'][ks].max())-floor+.06)
        if two:                                        # its panes that a person sees through, on whatever slope that street has
            _, _, _, right, w2, k2, px, top2 = two; k2 = even(k2[(w2['head'][k2] > floor+1.2) & (w2['sill'][k2] < floor+2.4) & (w2['head'][k2] < min(top, top2)-.14)], w2)
            if len(k2):
                H = max(H, float(w2['head'][k2].max())-floor+.06); v = lambda a: (a[k2[-1]]-a[k2[0]])/max(len(k2)-1, 1)*100; k0 = two[5][0]
                second.append((len(out), right, *(int(round(float(q))) for q in ((px+(k2[0]-k0)*w2['B'])*100, w2['B']*100, len(k2), w2['lo']*250, w2['hi']*250, (w2['sill'][k2[0]]-floor)*100, (w2['head'][k2[0]]-floor)*100, v(w2['sill']), v(w2['head']), w2['back']*100, w2['look']))))
        H = float(np.clip(min(H, top-floor-.08), 2.3, 7.)) if c['kind'] != 'house' else float(np.clip(min(H, top-floor-.05), 2.25, max(2.9, float(w['head'][ks].max())-floor+.06) if len(ks) else 2.9))
        if d and d['h'] > H: H = d['h']+.05
        rec = np.zeros((), REC); p = r['o']+r['u']*l; x, _, z = world(p[0], p[1], 0.); yaw = np.arctan2(r['n'][0], -r['n'][1])
        put = dict(x=(x-cx+PAD)*1000, z=(z-cz+PAD)*1000, y=(floor+10)*100, yaw=yaw/(2*np.pi)*65536 % 65536, w=W*100, d=deep*100, h=H/.03, kind=KINDS.index(c['kind']), seed=c['seed'], wall=rgb565(face['wall']), num=c['num'] if 0 < c['num'] < 65536 else 0)
        if len(ks):
            k0, n = ks[0], len(ks); slope = lambda v: (v[ks[-1]]-v[k0])/max(n-1, 1)
            put |= dict(px=(w['x'][k0]-l)*100, pitch=w['B']*100, n=n, lo=w['lo']*250, hi=w['hi']*250, y0=(w['sill'][k0]-floor)*100, y1=(w['head'][k0]-floor)*100, s0=slope(w['sill'])*100, s1=slope(w['head'])*100, back=w['back']*100, look=w['look'])
        if d: put |= dict(dx=(mid-l)*100, dw=(c['door'][1]-c['door'][0])/.02, dh=d['h']/.02, dcol=rgb565(d['colour']), dkind=d['type'], dform=d['form'] & 255)
        name = c['name'].encode()[:60].decode(errors='ignore').encode(); put['name'] = len(name); blob.append(name)
        for key, v in put.items():
            info = np.iinfo(REC[key]); rec[key] = int(np.clip(round(float(v)), info.min, info.max))
        out.append(rec); floors.append(floor); front.setdefault(id(r), []).append((l, rr, len(out)-1, w if len(ks) else None))
    for row in front.values():                         # a room ends in the middle of a painted window: a pier as wide as what would stay painted between two shops
        row.sort(key=lambda t: t[0])
        for i, (l, rr, k, w) in enumerate(row):
            if w is None: continue
            xa, xb = w['x']+w['lo']*w['B'], w['x']+w['hi']*w['B']
            for key, at, side, near in (('sl', l, -1, l-row[i-1][1] if i else 9), ('sr', rr, 1, row[i+1][0]-rr if i+1 < len(row) else 9)):
                cut = [(at-a, b-at)[::-side] for a, b, ok in zip(xa, xb, w['ok']) if ok and a+.02 < at < b-.02]     # how much of it lies outside, inside
                if not cut: continue
                beyond, within = cut[0]; q = out[k]; s = min(beyond, near/2+.01) if near < 1.6 else min(beyond, .3); q[key] = int(np.clip(round(100*s), 0, 255))
                clear = not q['dkind'] or (q['dx']/100-q['dw']*.01 > within if side < 0 else q['dx']/100+q['dw']*.01 < rr-l-within)
                if clear and within < .85 and within+s < .9 and q['n'] > 1 and (q['px']/100+q['lo']/250*q['pitch']/100 < .02 if side < 0 else q['px']/100+(q['n']-1+q['hi']/250)*q['pitch']/100 > rr-l-.02):   # a mere slit of glass inside: the pier takes that too
                    q['n'] -= 1
                    if side < 0: q['px'] += q['pitch']; q['y0'] += q['s0']; q['y1'] += q['s1']
    up = parts.up(floors); rec = np.array(out, REC) if out else np.zeros(0, REC); rec['y'] = np.round((np.array(floors)-up+10)*100) if out else 0; names_ = b''.join(blob)
    head = dict(stride=REC.itemsize, fields=[[k, REC[k].str, REC.fields[k][1]] for k in REC.names], pad=PAD, kinds=KINDS, corner=[[k, CORNER[k].str, CORNER.fields[k][1]] for k in CORNER.names]+[['', '', CORNER.itemsize]])
    size = parts.publish('interiors', src, rec.tobytes()+names_+np.array(second, CORNER).tobytes() if len(rec) else b'', head, dict(n=len(rec), corners=len(second), **parts.raised(up)))
    (WORK/'I1').mkdir(exist_ok=True); pd.DataFrame(left, columns='rank name kind why wide wall door x y'.split()).to_parquet(WORK/'I1'/f'{src}_left.parquet') # fronts that stay painted, for check.py
    count = pd.Series([KINDS[k] for k in rec['kind']]).value_counts().to_dict() if len(rec) else {}
    print(f'{src}: {len(rec)} rooms of {len(todo)} fronts, {size//1024} KB ({REC.itemsize} bytes each + names), {(rec["dkind"] > 0).sum()} with a door, {(rec["n"] > 0).sum()} with glass, {len(second)} of them on two streets, {why}, {lost} spare doors, {time.time()-T:.1f} s\n  {count}')

if __name__ == '__main__': run(sys.argv[1])
