import json
import sys

import pcbnew

# viadang.py <in> <out> <drc.json>: remove the vias the drc report lists as dangling
d = json.load(open(sys.argv[3]))
want = [(v['items'][0]['pos']['x'], v['items'][0]['pos']['y']) for v in d['violations'] if v['type'] == 'via_dangling']
b = pcbnew.LoadBoard(sys.argv[1])
vs = [(t, t.GetPosition().x / 1e6, t.GetPosition().y / 1e6) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
n = 0
for t, x, y in vs:
    if any(abs(x - wx) < 0.002 and abs(y - wy) < 0.002 for wx, wy in want):
        b.Remove(t)
        n += 1
pcbnew.SaveBoard(sys.argv[2], b)
print('VIADANG removed', n, 'of', len(want))
