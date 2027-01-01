import json
import math
import re
import sys

import pcbnew

# therm.py <in> <out> <drc.json>: pads the drc reports with a starved thermal relief get a solid
# connection to the pour (all same-numbered pads of a thermal pad together); also one stacked bp_canh stub
SRC, DST, D = sys.argv[1:4]
t = json.load(open(D))
b = pcbnew.LoadBoard(SRC)
want = set()
for v in t['violations']:
    if v['type'] != 'starved_thermal':
        continue
    for i in v['items']:
        m = re.search(r'[Pp]ad (\S+) \[.*?\] of (\S+)', i['description'])
        if m:
            want.add((m.group(2), m.group(1)))
n = 0
for ref, num in sorted(want):
    f = b.FindFootprintByReference(ref)
    many = sum(1 for p in f.Pads() if p.GetNumber() == num) > 1
    for p in f.Pads():
        if p.GetNumber() == num and (many or True):
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            n += 1
XY = lambda q: (q.x, q.y)
for x in list(b.GetTracks()):
    if x.Type() != pcbnew.PCB_VIA_T and x.GetNetname().split('/')[-1] == 'BP_CANH' and {XY(x.GetStart()), XY(x.GetEnd())} == {(183000000, 90650000), (183000000, 91150000)}:
        b.Remove(x)
        print('bp_canh stacked stub removed')
        break
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
print('pads set solid', n, 'footprints', sorted({r for r, _ in want}), 'open', b.GetConnectivity().GetUnconnectedCount(False))
pcbnew.SaveBoard(DST, b)
