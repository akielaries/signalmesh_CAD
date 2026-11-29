import json
import math
import os
import re
import subprocess
import sys

import pcbnew

# clear half-routed vita la pairs for the pair router: every pair with either half open in drc loses all
# its copper except the fanout at both ends (stubs and vias within FAN mm of its own fpga ball or j20 pin),
# so pairroute.py can lay it as a coupled pair. usage: larip.py <board>
PCB = sys.argv[1]
MM = 1e6
FAN = 0.95
rpt = PCB + '.larip.json'
subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--refill-zones', '-o', rpt, PCB],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
d = json.load(open(rpt))
os.remove(rpt)
open_ = set()
for v in d.get('unconnected_items', []):
    m = re.search(r'\[(MEZZ_[^\]]+)_([PN])\]', v['items'][0]['description'])
    if m:
        open_.add(m.group(1))
nets = {b + s for b in open_ for s in ('_P', '_N')}
b = pcbnew.LoadBoard(PCB)
ends = {}
for ref in ('U100', 'J20'):
    f = b.FindFootprintByReference(ref)
    for k in range(len(f.Pads())):
        p = f.Pads()[k]
        if p.GetNetname() in nets:
            ends.setdefault(p.GetNetname(), []).append((p.GetPosition().x / MM, p.GetPosition().y / MM))
near = lambda n, x, y: any(math.hypot(x - ex, y - ey) <= FAN for ex, ey in ends.get(n, ()))
ts = b.Tracks()
kill = []
for i in range(len(ts)):
    t = ts[i]
    n = t.GetNetname()
    if n not in nets:
        continue
    if t.GetClass() == 'PCB_VIA':
        keep = near(n, t.GetPosition().x / MM, t.GetPosition().y / MM)
    else:
        keep = near(n, t.GetStart().x / MM, t.GetStart().y / MM) and near(n, t.GetEnd().x / MM, t.GetEnd().y / MM)
    if not keep:
        kill.append(t)
for t in kill:
    b.Remove(t)
GRAVE = kill
b.Save(PCB)
print('larip: %d half-open pairs cleared to their fanouts (%d items removed)' % (len(open_), len(kill)))
