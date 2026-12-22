"""Buildings we are sure of. Key: OSM name, or (east, north) of a point inside the footprint.
value: style, wall sRGB, roof sRGB or None (keep the measured one), floor height."""
COPPER, SLATE, GREEN = (108, 152, 132), (78, 78, 84), (106, 118, 74)
KNOWN = {
    'Marine Building': (4, (188, 162, 122), None, 4.0),
    'Fairmont Hotel Vancouver': (4, (166, 154, 130), COPPER, 3.6),
    'Hyatt Vancouver Downtown Alberni': (1, (116, 146, 158), None, 3.3),     # Living Shangri-La
    'Paradox Vancouver': (1, (120, 144, 160), None, 3.1),
    'One Wall Centre': (1, (46, 56, 66), None, 3.1),
    'Simon Fraser University Harbour Centre': (3, (190, 182, 168), None, 3.8),
    'Bentall 1': (3, (96, 82, 70), None, 3.8),
    'Bentall 2 - WeWork Building': (3, (96, 82, 70), None, 3.8),
    'Bentall 3 - BMO Building': (3, (92, 80, 68), None, 3.8),
    'Bentall 4 - Deloitte Building': (3, (88, 78, 68), None, 3.8),
    'Bentall 5': (1, (100, 136, 142), None, 3.9),
    'TD Tower': (1, (42, 46, 50), None, 3.9),
    'MNP Tower': (1, (104, 132, 162), None, 4.0),
    'MacMillan Bloedel Building': (3, (166, 160, 148), None, 3.7),
    'Christ Church Cathedral': (4, (150, 130, 108), SLATE, 4.0),
    'Holy Rosary Cathedral': (4, (136, 126, 108), SLATE, 4.0),
    "Saint Andrew's Wesley Church": (4, (142, 136, 124), None, 4.0),
    'Cathedral Place': (3, (188, 176, 154), COPPER, 3.7),
    'Rosewood Hotel Georgia': (4, (176, 150, 118), None, 3.4),
    'Waterfront Station': (4, (150, 82, 62), None, 4.5),
    'The Vancouver Club': (4, (138, 82, 62), None, 4.0),
    'Former Vancouver Law Courts National Historic Site of Canada': (4, (178, 172, 160), None, 4.5),
    'Law Courts': (3, (170, 166, 156), (146, 170, 176), 4.5),
    'VPL: Central Library': (3, (174, 132, 108), None, 4.2),
    'Canada Place': (3, (216, 214, 206), (236, 236, 232), 4.5),
    'Vancouver Convention Centre West': (1, (126, 158, 166), GREEN, 5.0),
    'The Post': (1, (124, 146, 160), None, 4.0),                             # 1958 block, rebuilt with glass towers
    (491789, 5459481): (3, (212, 210, 202), None, 3.2),                      # Pan Pacific hotel on Canada Place
    (491430, 5459526): (2, (120, 154, 150), None, 3.3),                      # Shaw Tower, 1067 W Cordova
    (491523, 5459491): (2, (204, 208, 206), None, 3.1),                      # Fairmont Pacific Rim, 1038 Canada Place
}
