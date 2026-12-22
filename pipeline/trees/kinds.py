"""The kinds of tree the viewer can draw, and which one a City or OSM record means. The `kind` byte of the .bin is FIRST + the place in KINDS;
0-6 are the seven kinds of files made before this list (OLD). viewer/src/layers-lib/trees/species.ts says how each looks, in the same order."""
import numpy as np
FIRST = 8
KINDS = ('maple bigleaf red_maple columnar chestnut cherry plum birch plane oak ash linden beech small japanese_maple elm poplar sweetgum willow '
         'fir cedar hemlock spruce pine cypress sequoia puzzle palm laurel rhododendron').split()
CODE = {k: FIRST+i for i, k in enumerate(KINDS)}
CONIFER = [1, 6]+[CODE[k] for k in 'fir cedar hemlock spruce pine cypress sequoia puzzle'.split()]
OLD = dict(zip(range(7), ('linden', 'fir', 'maple', 'ash', 'cherry', 'columnar', 'cypress')))
conifer = lambda kind: np.isin(kind, CONIFER)

BY_GENUS = {g: k for k, gs in dict(
    maple='ACER', chestnut='AESCULUS', cherry='PRUNUS', birch='BETULA', plane='PLATANUS', oak='QUERCUS CASTANEA',
    ash='FRAXINUS GLEDITSIA ROBINIA JUGLANS SORBUS GYMNOCLADUS KOELREUTERIA LABURNUM SOPHORA STYPHNOLOBIUM CLADRASTIS PTEROCARYA CARYA AILANTHUS ALBIZIA RHUS MAACKIA',
    linden='TILIA CATALPA DAVIDIA PAULOWNIA CELTIS MORUS', beech='FAGUS CARPINUS PYRUS CERCIDIPHYLLUM NYSSA PARROTIA OSTRYA GINKGO CORYLUS EUCOMMIA',
    small='MAGNOLIA MALUS CRATAEGUS CORNUS STYRAX SYRINGA AMELANCHIER CERCIS STEWARTIA HIBISCUS COTINUS HALESIA OXYDENDRUM ARBUTUS CLERODENDRUM LAGERSTROEMIA',
    elm='ULMUS ZELKOVA', poplar='POPULUS ALNUS EUCALYPTUS', sweetgum='LIQUIDAMBAR LIRIODENDRON', willow='SALIX',
    fir='PSEUDOTSUGA', cedar='THUJA', hemlock='TSUGA CEDRUS', spruce='PICEA ABIES LARIX', pine='PINUS', sequoia='SEQUOIADENDRON SEQUOIA METASEQUOIA TAXODIUM CRYPTOMERIA',
    cypress='CHAMAECYPARIS CUPRESSUS CUPRESSOCYPARIS CALLITROPSIS CALOCEDRUS JUNIPERUS TAXUS', puzzle='ARAUCARIA', palm='TRACHYCARPUS',
    laurel='ILEX LAURUS PHOTINIA', rhododendron='RHODODENDRON CAMELLIA').items() for g in gs.split()}
BY_SPECIES = {'ACER MACROPHYLLUM': 'bigleaf', 'ACER RUBRUM': 'red_maple', 'ACER FREEMANII': 'red_maple', 'ACER SACCHARINUM': 'red_maple',
              **dict.fromkeys(['ACER PALMATUM', 'ACER CIRCINATUM', 'ACER GRISEUM', 'ACER JAPONICUM', 'ACER GINNALA'], 'japanese_maple'),
              'PRUNUS CERASIFERA': 'plum', 'PRUNUS BLIREIANA': 'plum', 'PRUNUS LAUROCERASUS': 'laurel', 'PRUNUS LUSITANICA': 'laurel', 'THUJA OCCIDENTALIS': 'cypress'}
# upright cultivars of any genus (Bowhall, Armstrong, Karpick and Scarlet Sentinel are columnar maples)
COLUMNAR = ('FASTIGIAT', 'COLUMNAR', 'PYRAMIDAL', 'DAWYCK', 'BOWHALL', 'ARMSTRONG', 'KARPICK', 'SCARLET SENTINEL',
            'PERSIAN SPIRE', 'AMANOGAWA', 'PRINCETON SENTRY', 'FRANS FONTAINE')

def kind_of(genus, species='', cultivar=''):
    """-1 = the record does not say."""
    clean = lambda s: ' '.join(w for w in str(s or '').upper().split() if w not in ('X', 'XX', 'NONE', 'NAN'))
    genus = clean(genus).split(' ')[-1]
    if genus in ('', 'UNIDENTIFIED'): return -1
    k = BY_SPECIES.get(f'{genus} {(clean(species).split() or [""])[0]}') or BY_GENUS.get(genus, 'linden')
    if any(c in str(cultivar or '').upper() for c in COLUMNAR): k = 'cypress' if CODE[k] in CONIFER else 'columnar'
    return CODE[k]

# trunk diameter (cm) = a * height ** b, fitted on the City's 180,000 measured trees; and the usual share of the height below the crown
TRUNK = dict(cherry=(1.4, 1.35), plum=(1.4, 1.35), chestnut=(1.0, 1.47), plane=(1.1, 1.37), oak=(1.32, 1.28), linden=(3.1, .95), beech=(1.2, 1.32), ash=(2.7, 1.04),
             birch=(1.9, 1.05), elm=(1.55, 1.25), poplar=(1.6, 1.11), small=(1.6, 1.12), japanese_maple=(1.6, 1.1), fir=(1.0, 1.28), cedar=(2.25, 1.1), hemlock=(1.6, 1.08),
             spruce=(1.5, 1.14), pine=(2.1, 1.08), sequoia=(1.2, 1.43), cypress=(2.0, 1.0), palm=(14, .12), laurel=(1.5, 1.), rhododendron=(1.5, 1.))
BASE = dict(maple=.26, bigleaf=.28, red_maple=.24, columnar=.14, chestnut=.24, cherry=.28, plum=.3, birch=.25, plane=.3, oak=.28, ash=.32, linden=.22, beech=.2, small=.28,
            japanese_maple=.22, elm=.3, poplar=.3, sweetgum=.2, willow=.2, fir=.3, cedar=.08, hemlock=.14, spruce=.08, pine=.4, cypress=.04, sequoia=.12, puzzle=.4, palm=.8, laurel=.04, rhododendron=.04)
