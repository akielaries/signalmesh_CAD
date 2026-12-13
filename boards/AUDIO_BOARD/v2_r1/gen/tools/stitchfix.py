import json
import sys

import pcbnew

# remove stitching vias / stubs (listed in <board>.stitch) that drc flags. usage: stitchfix.py <board> <drc.json>
PCB, DRC = sys.argv[1:3]
mine = set(open(PCB + '.stitch').read().split())
bad = set()
for x in json.load(open(DRC))['violations']:
    if x['type'] in ('clearance', 'shorting_items', 'hole_clearance', 'hole_to_hole', 'copper_edge_clearance', 'tracks_crossing', 'solder_mask_bridge'):
        bad |= {i['uuid'] for i in x['items'] if i['uuid'] in mine}
b = pcbnew.LoadBoard(PCB)
kill = [t for t in b.Tracks() if t.m_Uuid.AsString() in bad]
for t in kill:
    b.Remove(t)
b.Save(PCB)
print('removed %d flagged stitch items' % len(kill))
