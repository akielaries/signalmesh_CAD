import json
import math
import os
import sys

import pcbnew

# viagrow.py <in> <out> <survey.json> <bans.json>: vias sitting in a power track wider than themselves are
# grown to the track width (drill half the pad), so the via no longer shows as a dot inside a fat trace
d = json.load(open(sys.argv[3]))['vfat']
bans = json.load(open(sys.argv[4])) if os.path.exists(sys.argv[4]) else []
want = {}
for net, ly, x, y, w in d:
    if any(math.hypot(x - bx, y - by) < 0.8 for bx, by in bans):
        continue
    want[(net, x, y)] = max(want.get((net, x, y), 0), w)
b = pcbnew.LoadBoard(sys.argv[1])
n = 0
for t in b.GetTracks():
    if t.Type() != pcbnew.PCB_VIA_T:
        continue
    k = (t.GetNetname().split('/')[-1], round(t.GetPosition().x / 1e6, 4), round(t.GetPosition().y / 1e6, 4))
    if k in want:
        w = int(want[k] * 1e6)
        t.SetWidth(pcbnew.F_Cu, w)
        t.SetDrill(w // 2)
        n += 1
pcbnew.SaveBoard(sys.argv[2], b)
print('VIAGROW', n, 'of', len(want))
