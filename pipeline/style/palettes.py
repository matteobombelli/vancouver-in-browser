"""Muted, photographic sRGB values. Walls by (style, era); bid picks the entry and a few percent of brightness."""
ERAS = [(1940, 'pre1940'), (1965, '1940-64'), (1990, '1965-89'), (2005, '1990-2004'), (9999, '2005+')]

GREEN_GLASS = [(112, 146, 138), (124, 156, 146), (103, 136, 132), (132, 160, 150)]
BLUE_GLASS = [(112, 138, 158), (130, 154, 168), (98, 120, 140), (146, 164, 174), (164, 178, 184)]
DARK_GLASS = [(52, 60, 66), (62, 56, 50), (44, 52, 60)]
PALE_CONCRETE = [(198, 192, 178), (210, 204, 190), (184, 180, 170), (204, 192, 170), (188, 190, 188)]  # West End 1950-75
DARK_CONCRETE = [(116, 106, 94), (96, 88, 80), (140, 132, 120), (84, 80, 78), (158, 148, 132)]
BRICK_STONE = [(146, 80, 60), (130, 70, 54), (158, 102, 72), (170, 140, 108), (184, 170, 144), (152, 144, 130)]
STUCCO_OLD = [(190, 180, 156), (164, 176, 170), (196, 168, 146), (176, 172, 164), (150, 158, 170), (168, 148, 118), (140, 96, 80)]
STUCCO_90S = [(188, 172, 150), (172, 160, 142), (156, 128, 108), (176, 176, 170), (140, 150, 140)]
NEW_HOUSE = [(86, 88, 90), (124, 126, 126), (214, 214, 208), (48, 50, 52), (150, 134, 114)]
WAREHOUSE = [(150, 146, 136), (128, 122, 112), (166, 158, 140), (120, 92, 76), (104, 112, 118)]
BLANK = [(150, 148, 142), (130, 128, 122), (170, 166, 156)]

def wall(style, era):
    old, mid = era == 'pre1940', era in ('1940-64', '1965-89')
    if style == 1: return DARK_GLASS if old or mid else GREEN_GLASS if era == '1990-2004' else BLUE_GLASS
    if style == 2: return PALE_CONCRETE if old or mid else GREEN_GLASS if era == '1990-2004' else BLUE_GLASS + GREEN_GLASS[:1]
    if style == 3: return DARK_CONCRETE if era == '1965-89' else PALE_CONCRETE
    if style == 4: return BRICK_STONE
    if style == 5: return STUCCO_OLD if old or mid else STUCCO_90S if era == '1990-2004' else NEW_HOUSE
    if style == 6: return WAREHOUSE
    return BLANK

ROOF = dict(membrane=(186, 186, 182), gravel=(148, 138, 120), tar=(84, 81, 78), shingle=(80, 76, 74), slate=(78, 78, 82))
