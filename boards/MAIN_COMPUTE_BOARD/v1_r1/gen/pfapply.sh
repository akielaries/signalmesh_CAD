#!/bin/bash
# pfapply.sh <result name> <src board, no ext> <out dir>: strip the cut pieces, add the new routes, real drc
S=/tmp/claude-1000/s/808217834692/scratchpad; cd $S/zs_1229; PY=$HOME/.venvs/mcb/bin/python; n=$1; src=$2; o=$3
$PY strip_items.py $src.kicad_pcb ${n}_src.kicad_pcb $n.json.removed 2>/dev/null | tail -1
mkdir -p $o; cp b/*.kicad_sch b/MAIN_COMPUTE_BOARD.kicad_sym b/sym-lib-table b/MAIN_COMPUTE_BOARD.kicad_dru $o/
python3 fixvias.py $n.json ${n}_f.json
python3 -c "
import json;d=json.load(open('${n}_f.json'));json.dump([i for k in d for i in d[k]],open('$o/items.json','w'))"
$PY apply.py ${n}_src.kicad_pcb $o/items.json $o/MAIN_COMPUTE_BOARD.kicad_pcb 2>/dev/null | tail -1
cp $S/pro.orig $o/MAIN_COMPUTE_BOARD.kicad_pro
(cd $o && timeout 600 kicad-cli pcb drc --refill-zones --schematic-parity --all-track-errors --format json -o try.json MAIN_COMPUTE_BOARD.kicad_pcb >/dev/null 2>&1)
cp $S/pro.orig $o/MAIN_COMPUTE_BOARD.kicad_pro
python3 $S/k1_0102/cmp.py $src.json $o/try.json 0 2>&1 | tail -1 | cut -c1-600
python3 - <<PYEOF
import json, re, collections
t = json.load(open('$o/try.json')); r = json.load(open('$src.json'))
key = lambda v: (v['type'], tuple(sorted(i['description'] for i in v['items'])))
old = collections.Counter(key(v) for v in r['violations']); c = collections.Counter()
for v in t['violations']:
    k = key(v)
    if old[k] > 0: old[k] -= 1; continue
    c[v['type']] += 1
    if c[v['type']] <= 6: print(v['type'], v['description'][:100], [(i['description'][:46], i['pos']['x'], i['pos']['y']) for i in v['items']][:2])
print('parity', len(t.get('schematic_parity', [])), 'new by type', dict(c))
PYEOF
