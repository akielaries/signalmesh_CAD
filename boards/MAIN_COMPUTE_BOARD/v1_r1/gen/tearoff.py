import json
import math
import re
import sys
import pcbnew
# tearoff.py <board> <drc.json>: switch teardrops off again where one lands in a keep-out, and give pads
# whose thermal relief a teardrop starved a solid connection
b = pcbnew.LoadBoard(sys.argv[1])
t = json.load(open(sys.argv[2]))
n = 0
for v in t['violations']:
    if v['type'] == 'items_not_allowed':
        for i in v['items']:
            m = re.match(r'Teardrop \[(.*?)\]', i['description'])
            if not m:
                continue
            x, y = i['pos']['x'] * 1e6, i['pos']['y'] * 1e6
            c = [(math.hypot(q.GetPosition().x - x, q.GetPosition().y - y), q) for q in list(b.GetPads()) + [k for k in b.GetTracks() if k.Type() == pcbnew.PCB_VIA_T] if q.GetNetname() == m.group(1)]
            for d, q in sorted(c, key=lambda e: e[0])[:1]:
                if d < 2e6:
                    q.SetTeardropsEnabled(False); n += 1
    elif v['type'] == 'starved_thermal':
        for i in v['items']:
            m = re.search(r'[Pp]ad (\S+) \[.*?\] of (\S+)', i['description'])
            if m:
                for p in b.FindFootprintByReference(m.group(2)).Pads():
                    if p.GetNumber() == m.group(1):
                        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL); n += 1
pcbnew.SaveBoard(sys.argv[1], b)
print('tearoff items', n)
