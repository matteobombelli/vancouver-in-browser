#!/bin/sh
# street photos -> signs and sheets for the shopfronts names.build has put up; run again after it, only what is new is fetched
set -e; P=.venv/bin/python; D=data/work/photos; mkdir -p $D
[ -x $D/read ] || swiftc -O pipeline/photos/read.swift -o $D/read
$P -m pipeline.photos.pick 5
$P -c "import pandas as pd; from pipeline.photos.get import get; get(pd.read_parquet('$D/pick.parquet').sort_values('rank').id)"
$P -m pipeline.photos.strip
touch $D/lines.tsv; $P -c "import pandas as pd; n = pd.read_parquet('$D/strips.parquet').name; n = n[~n.isin({l.split(chr(9))[0] for l in open('$D/lines.tsv')})]; [open(f'$D/ids_{k}.txt', 'w').write(''.join(x+chr(10) for x in n[k::2])) for k in (0, 1)]"
$D/read $D/strip < $D/ids_0.txt > $D/lines_0.tsv & $D/read $D/strip < $D/ids_1.txt > $D/lines_1.tsv & wait
cat $D/lines_0.tsv $D/lines_1.tsv >> $D/lines.tsv
$P -m pipeline.photos.signs; $P -m pipeline.photos.sheets
