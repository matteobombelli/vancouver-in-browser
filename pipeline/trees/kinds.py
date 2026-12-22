"""Genus and cultivar -> the `kind` byte of trees.bin."""
NAMES = ['broadleaf', 'conifer', 'maple', 'yellow', 'cherry_plum', 'columnar', 'narrow_conifer']
GENUS = {
    **dict.fromkeys('PSEUDOTSUGA PINUS PICEA ABIES TSUGA CEDRUS SEQUOIA SEQUOIADENDRON METASEQUOIA TAXODIUM LARIX ARAUCARIA CRYPTOMERIA'.split(), 1),
    **dict.fromkeys('THUJA CHAMAECYPARIS CUPRESSUS CUPRESSOCYPARIS CALLITROPSIS CALOCEDRUS JUNIPERUS TAXUS'.split(), 6),
    'ACER': 2,
    **dict.fromkeys('BETULA CERCIDIPHYLLUM LIRIODENDRON FRAXINUS GLEDITSIA GINKGO'.split(), 3),
    'PRUNUS': 4,
}
# upright cultivars of any genus (Bowhall, Armstrong, Karpick and Scarlet Sentinel are columnar maples)
COLUMNAR = ('FASTIGIAT', 'COLUMNAR', 'PYRAMIDAL', 'DAWYCK', 'BOWHALL', 'ARMSTRONG', 'KARPICK', 'SCARLET SENTINEL',
            'PERSIAN SPIRE', 'AMANOGAWA', 'PRINCETON SENTRY', 'FRANS FONTAINE')

def kind_of(genus, cultivar=''):
    """-1 = the record does not say."""
    genus = str(genus or '').upper().split(' ')[-1]
    if genus in ('', 'NONE', 'NAN', 'UNIDENTIFIED'): return -1
    k = GENUS.get(genus, 0)
    if any(c in str(cultivar or '').upper() for c in COLUMNAR): return 6 if k in (1, 6) else 5
    return k
