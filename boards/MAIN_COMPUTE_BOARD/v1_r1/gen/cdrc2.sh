#!/bin/bash
# cdrc2.sh <work dir> <ref json> <pro.orig> [n] [new.json]: restore pro, real drc, compare against ref,
# list new violations and write their positions to new.json
cd "$1" || exit 1
cp "$3" MAIN_COMPUTE_BOARD.kicad_pro
timeout 900 kicad-cli pcb drc --refill-zones --schematic-parity --all-track-errors --format json -o try.json MAIN_COMPUTE_BOARD.kicad_pcb >/dev/null 2>&1
cp "$3" MAIN_COMPUTE_BOARD.kicad_pro
python3 - <<PYEOF
import json, collections, re
t = json.load(open('try.json')); r = json.load(open('$2'))
strip = lambda s: re.sub(r', length [0-9.]+ mm', '', s)
key = lambda v: (v['type'], tuple(sorted(strip(i['description']) for i in v['items'])))
old = collections.Counter(key(v) for v in r['violations']); c = collections.Counter(); pos = []
for v in t['violations'] + [dict(u, type='unconnected') for u in t['unconnected_items']]:
    k = key(v)
    if old[k] > 0: old[k] -= 1; continue
    c[v['type']] += 1; pos += [[i['pos']['x'], i['pos']['y']] for i in v['items']]
    if c[v['type']] <= int('${4:-4}'): print(v['type'], v['description'][:90], [(i['description'][:44], i['pos']['x'], i['pos']['y']) for i in v['items']][:2])
json.dump(pos, open('${5:-new.json}', 'w'))
print('unconnected', len(t['unconnected_items']), 'parity', len(t.get('schematic_parity', [])), 'new by type', dict(c))
print('totals', dict(collections.Counter(v['type'] for v in t['violations'])))
PYEOF
