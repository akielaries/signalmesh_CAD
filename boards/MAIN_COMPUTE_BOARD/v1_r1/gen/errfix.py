import json
import os
import subprocess
import sys

import pcbnew

# drop new copper that breaks a drc rule: every track or via named in a drc violation (clearance, holes,
# shorts, ...) that is not in the reference board (the last kept state) is removed, so a pass that gained
# connections but left a few violations can still be kept. old copper is never touched.
# usage: errfix.py <board> <reference board>
PCB, REF = sys.argv[1], sys.argv[2]
SKIP = ('unconnected_items', 'track_dangling', 'via_dangling', 'isolated_copper')
rpt = PCB + '.ef.json'
subprocess.run(['kicad-cli', 'pcb', 'drc', '--format', 'json', '--refill-zones', '-o', rpt, PCB],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
d = json.load(open(rpt))
os.remove(rpt)
bad = set()
for v in d.get('violations', []):
    if v['type'].startswith('silk') or v['type'].startswith('text') or v['type'] in SKIP:
        continue
    for it in v.get('items', []):
        bad.add(it.get('uuid'))
if not bad:
    print('errfix: no violations')
    sys.exit(0)
r = pcbnew.LoadBoard(REF)
rt = r.Tracks()
old = {rt[i].m_Uuid.AsString() for i in range(len(rt))}
b = pcbnew.LoadBoard(PCB)
ts = b.Tracks()
kill = [ts[i] for i in range(len(ts)) if ts[i].m_Uuid.AsString() in bad and ts[i].m_Uuid.AsString() not in old]
for t in kill:
    b.Remove(t)
GRAVE = kill
b.Save(PCB)
print('errfix: %d violating items, removed %d new tracks/vias' % (len(bad), len(kill)))
