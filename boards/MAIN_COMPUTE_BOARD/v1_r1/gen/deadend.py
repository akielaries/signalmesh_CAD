import json
import math
import re
import sys

import pcbnew

# deadend.py <board> <drc.json> <ref.json>: remove tracks the drc newly reports as dangling, any length,
# keeping each removal only if the board stays connected
B, D, R = sys.argv[1:4]
t = json.load(open(D)); r = json.load(open(R))
old = {(i['description'].split(',')[0], round(i['pos']['x'], 2), round(i['pos']['y'], 2)) for v in r['violations'] if v['type'] == 'track_dangling' for i in v['items']}
want = [i for v in t['violations'] if v['type'] == 'track_dangling' for i in v['items'] if (i['description'].split(',')[0], round(i['pos']['x'], 2), round(i['pos']['y'], 2)) not in old]
b = pcbnew.LoadBoard(B)
tr = [(x, x.GetNetname(), x.GetLayerName(), x.GetStart().x / 1e6, x.GetStart().y / 1e6, x.GetEnd().x / 1e6, x.GetEnd().y / 1e6) for x in b.GetTracks() if x.Type() != pcbnew.PCB_VIA_T]
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); c0 = b.GetConnectivity().GetUnconnectedCount(False)
n = 0
for i in want:
    m = re.match(r'Track \[(.*?)\] on (\S+)', i['description'])
    px, py = i['pos']['x'], i['pos']['y']
    for x, net, lay, a, c, d, e in tr:
        if net == m.group(1) and lay == m.group(2) and min(math.hypot(a - px, c - py), math.hypot(d - px, e - py)) < 0.02:
            b.Remove(x); b.BuildConnectivity()
            if b.GetConnectivity().GetUnconnectedCount(False) > c0:
                b.Add(x)
            else:
                n += 1
            break
pcbnew.SaveBoard(B, b)
print('dead ends removed', n, 'of', len(want))
