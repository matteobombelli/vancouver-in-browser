"""Names as a sign would show them, street names in one spelling, and what kind of place it is."""
import re

WORD = {'WEST': 'W', 'EAST': 'E', 'NORTH': 'N', 'SOUTH': 'S', 'STREET': 'ST', 'AVENUE': 'AV', 'AVE': 'AV', 'DR': 'DRIVE', 'BOULEVARD': 'BLVD',
        'PLACE': 'PL', 'ROAD': 'RD', 'COURT': 'CRT', 'CRESCENT': 'CR', 'CRES': 'CR', 'HIGHWAY': 'HWY', 'SQUARE': 'SQ'}
def street(s):
    w = [WORD.get(x, x) for x in re.sub(r'[.,]', ' ', str(s or '')).upper().split()]
    return ' '.join(w)
def pretty(s):
    return ' '.join(x.lower() if x[0].isdigit() else x if len(x) == 1 else x.capitalize() for x in s.split())
def address(s):
    """'1000 W Pender St, Vancouver' -> (1000, 'W PENDER ST')."""
    m = re.match(r'\s*(?:[\w]+\s*-\s*)?(\d+)[A-Za-z]?\s+([^,]+)', str(s or ''))
    return (int(m[1]), street(m[2])) if m else (0, '')

ACRONYM = set('BC UPS TD RBC CIBC HSBC BMO KFC IGA YYOGA YMCA YWCA SFU UBC USA DHL ICBC VCC BCIT II III IV H&M A&W H&R M&M BBQ DJ TV PC IT'.split())
SMALL = {'of', 'the', 'and', 'at', 'on', 'in', 'for', 'de', 'la', 'du', 'by', 'to'}
def capitals(s):
    letters = [c for c in s if c.isalpha()]
    if not letters or not (s.islower() or (len(letters) > 4 and sum(c.isupper() for c in letters) > .8*len(letters))): return s
    out = []
    for i, w in enumerate(s.split()):
        if w.upper() in ACRONYM: out.append(w.upper())
        elif i and w.lower() in SMALL: out.append(w.lower())
        else: out.append(re.sub(r"[^\W\d_]+(?:['’][^\W\d_]+)?", lambda m: m[0].capitalize(), w.lower()) if not w[0].isdigit() else w.lower())
    return ' '.join(out)

LEGAL = r'[,\s]+(Ltd|Limited|Inc|Incorporated|Corp|Corporation|ULC|LLP|LLC|Co\. Ltd|Law Corporation)\b\.?'
DOS = str.maketrans('‚‡¢¡£¤…Š', 'éçóíúñàè')       # DOS code page bytes read as Windows ones
def clean(name):
    """-> sign text of at most 28 characters, or '' when there is nothing fit to show."""
    s = str(name or '').translate(DOS).replace('�', '').replace("'", '’')
    if re.match(r'\s*(B\.?C\.? )?\d{5,}', s) or '?' in s: return ''
    s = re.sub(r'\([^)]*\)?', ' ', s)
    s = re.sub(r'#\s*\d+\w*|\bNo\. ?\d{3,}', ' ', s)
    s = re.sub(r'\b(d\.?b\.?a\.?|o/a)\b.*$', '', s, flags=re.I)
    s = re.sub(LEGAL, '', s, flags=re.I)
    s = capitals(' '.join(s.split()).strip(' ,-&|/.'))
    if len(s) > 28: s = re.split(r'\s+[-–—|]\s+|\s*[|:;,]\s*|\s+/\s+', s)[0]
    if len(s) > 28: s = re.sub(r'\s+(of )?(Vancouver|Canada|British Columbia|B\.?C\.?)$', '', s)
    if len(s) > 28: s = re.sub(r'^The\s+', '', s)
    if len(s) > 28: s = re.sub(r'\s+(Restaurant|Services|Service|Company|Enterprises|Association|Society|Store|Shop)$', '', s)
    while len(s) > 28 and ' ' in s: s = s.rsplit(' ', 1)[0]
    s = re.sub(r'(\s+(&|and|of|the|at|for|de|\+|-|–))+$', '', s, flags=re.I).strip(' ,-&|/')
    return s if 1 < len(s) <= 28 else ''

# A private person's name: credentials, or a professional's licence with no word that says "business"
PERSON = re.compile(r'\b(Dr|Doctor|Mr|Mrs|Ms|MD|ND|DMD|DDS|PhD|Ph\.D|RMT|RCC|RAc|R\.? ?Psych|Registered|Realtor|CPA|PREC|Barrister|Notary)\b\.?|\bwith [A-Z][a-z]+ [A-Z]|Personal Real Estate', re.I)
TRADE = re.compile(r'clinic|cent(re|er)|studio|dental|dentist|health|wellness|group|law|legal|service|medical|care|physio|chiro|massage|optom|optical|eye|vision|insurance|financ|wealth|capital|realty|properties|consult|solution|association|society|institute|academy|school|college|salon|spa\b|beauty|hair|nail|skin|laser|therap|counsel|psycholog|acupunct|herbal|pharm|lab|design|architect|engineer|tech|media|agency|account|tax|immigration|travel|education|learning|tutor|yoga|fitness|pilates|animal|pet|vet|bank|credit|money|exchange|notar|foundation|club|church|integrative|family|natural|denture|hearing|smile|orthodont|tower|house|shop|store|market', re.I)
def personal(name, professional):
    if PERSON.search(name): return True
    w = name.split()
    return professional and 1 < len(w) < 5 and not TRADE.search(name) and all(re.match(r"[A-Z][\w’\-]*\.?$", x) for x in w)

NAMED = [('bank', r'\b(RBC|CIBC|BMO|HSBC|TD|Scotiabank|Vancity|Coast Capital)\b|bank of|royal bank|credit union'),
         ('pharmacy', r'pharm|drug ?mart|rexall|london drugs'),
         ('cafe', r'jj bean|caf[eé]|coffee|espresso|\btea\b|starbucks|blenz|tim hortons|bubble|gelat|ice cream|creamery|juice'),
         ('bakery', r'bak(ery|e shop|ehouse)|boulang|patisser|breads?\b|donut|bagel|cake'),
         ('restaurant', r'\bthai\b|street food|restaurant|pizz|sushi|ramen|grill|kitchen|eatery|bistro|noodle|pho\b|taco|burger|cuisine|dim sum|shawarma|donair|d[oö]ner|sandwich|subway|mcdonald|izakaya|trattoria|diner|bbq|poke\b|curry|chicken'),
         ('health', r'dental|dentist|denture|orthodon|clinic|medical|physio|chiro|optom|optical|eyewear|acupunct|counsel|psycholog|hearing|veterinar|animal hospital|health'),
         ('beauty', r'salon|\bhair|barber|nails?\b|beauty|\bspa\b|lash|brow|tattoo|esthetic|laser|skin'),
         ('bar', r'\bpub\b|\bbar\b|brew(ing|ery)|tavern|lounge|taphouse|night ?club'),
         ('grocery', r'urban fare|grocer|market\b|foods?\b|produce|meats?\b|butcher|seafood|7-eleven|convenience|liquor|wine|safeway|save-on|no frills|t&t'),
         ('clothing', r'clothing|apparel|fashion|boutique|shoes?\b|footwear|bridal|menswear|lingerie|denim'),
         ('sport', r'lagree|fitness|\bgym\b|yoga|pilates|martial|boxing|climbing|crossfit'),
         ('auto', r'\bauto|\bcar\b|\bcars\b|tires?\b|collision|muffler|motors?\b|lube|esso|chevron|petro|shell\b|husky'),
         ('hotel', r'\bhotel|\bhostel|\binn\b'),
         ('office', r'\blaw\b|lawyer|notary|accounting|consult|insurance|realty|real estate')]
def by_name(n):
    for k, rx in NAMED:
        if re.search(rx, n, re.I): return k
OSM = {'amenity=restaurant': 'restaurant', 'amenity=fast_food': 'restaurant', 'amenity=cafe': 'cafe', 'amenity=ice_cream': 'cafe', 'shop=coffee': 'cafe', 'shop=tea': 'cafe',
       'amenity=bar': 'bar', 'amenity=pub': 'bar', 'amenity=nightclub': 'bar', 'craft=brewery': 'bar', 'shop=bakery': 'bakery', 'shop=pastry': 'bakery',
       'amenity=pharmacy': 'pharmacy', 'shop=chemist': 'pharmacy', 'amenity=bank': 'bank', 'amenity=bureau_de_change': 'bank',
       'amenity=place_of_worship': 'worship', 'amenity=school': 'school', 'amenity=college': 'school', 'amenity=prep_school': 'school', 'amenity=kindergarten': 'school', 'amenity=childcare': 'school',
       'amenity=community_centre': 'public', 'amenity=library': 'public', 'amenity=fire_station': 'public', 'amenity=police': 'public', 'amenity=post_office': 'public', 'amenity=social_facility': 'public', 'amenity=social_centre': 'public',
       'amenity=theatre': 'culture', 'amenity=cinema': 'culture', 'amenity=arts_centre': 'culture', 'amenity=studio': 'culture', 'amenity=events_venue': 'culture', 'tourism=museum': 'culture', 'tourism=gallery': 'culture', 'shop=art': 'culture',
       'tourism=hotel': 'hotel', 'tourism=hostel': 'hotel', 'tourism=guest_house': 'hotel',
       'leisure=fitness_centre': 'sport', 'leisure=sports_centre': 'sport', 'leisure=dance': 'sport', 'amenity=dojo': 'sport',
       'amenity=dentist': 'health', 'amenity=clinic': 'health', 'amenity=doctors': 'health', 'amenity=veterinary': 'health', 'shop=optician': 'health',
       'shop=hairdresser': 'beauty', 'shop=beauty': 'beauty', 'shop=massage': 'beauty', 'shop=tattoo': 'beauty',
       'shop=clothes': 'clothing', 'shop=shoes': 'clothing', 'shop=boutique': 'clothing',
       'shop=supermarket': 'grocery', 'shop=convenience': 'grocery', 'shop=greengrocer': 'grocery', 'shop=butcher': 'grocery', 'shop=deli': 'grocery', 'shop=seafood': 'grocery', 'shop=alcohol': 'grocery',
       'shop=car_repair': 'auto', 'shop=car': 'auto', 'amenity=fuel': 'auto', 'amenity=car_wash': 'auto', 'amenity=car_rental': 'auto', 'shop=tyres': 'auto'}
def osm_kind(k):
    if k in OSM: return OSM[k]
    head = k.split('=')[0]
    return {'office': 'office', 'healthcare': 'health', 'shop': 'other', 'craft': 'services'}.get(head)
# City licence types -> (kind, has a street frontage, a person's own practice)
LICENCE = [(r'^Restaurant|Limited Service Food|Caterer', 'restaurant', True, False), (r'Liquor Establishment', 'bar', True, False), (r'Liquor Retail|Retail Dealer - Food|Grocery', 'grocery', True, False),
           (r'Pharmacy', 'pharmacy', True, False), (r'^Financial Institution', 'bank', True, False), (r'Money Services', 'bank', True, False), (r'Beauty', 'beauty', True, True),
           (r'Retail Dealer|Laundry|Printing|Rental Services|Animal|Repair and Maintenance', 'other', True, False), (r'Gas Station|Vehicle', 'auto', True, False),
           (r'Hotel', 'hotel', True, False), (r'Fitness|Sport', 'sport', True, False), (r'Theatre|Entertainment Facility|Venue|Exhibition', 'culture', True, False),
           (r'Arts and Creative|Artist|Studio', 'culture', False, True), (r'School|Instruction', 'school', False, False),
           (r'Health|Laboratory', 'health', False, True), (r'Legal|Consulting|Real Estate|Financial|Brokerage', 'office', False, True), (r'Insurance|Tourism|Design|Architect', 'office', False, False),
           (r'Personal Services', 'services', False, True), (r'Association', 'office', False, False), (r'Manufacturer|Wholesale|Warehouse|Logistics|Recycling', 'industry', False, False),
           (r'Information|Digital|Business Support|Marketing|Publishing|Mining|Security', 'office', False, False)]
def licence_kind(t):
    if re.search(r'Contractor|Long-term|Short-Term|Parking|Vendor|Special Event|Temp Liquor|Application|Soliciting|Waste|Transportation|Marina|Farm|Home Based', t, re.I): return None
    for rx, k, front, person in LICENCE:
        if re.search(rx, t, re.I): return k, front, person
    return 'other', False, True
SURVEY = {'Food & Beverage': 'restaurant', 'Service Commercial': 'services', 'Comparison Goods': 'other', 'Convenience Goods': 'other', 'Entertainment and Leisure': 'culture', 'Automotive Goods & Services': 'auto'}
GENERIC = {'health': 'Clinic', 'office': 'Office', 'beauty': 'Salon'}
