import json
import re
import sys

import pcbnew

# delete dangling track ends and vias reported by drc, but only on nets that are otherwise fully connected:
# a stub on an open net may be a deliberate escape waiting to be routed. usage: undangle.py <board> <drc.json>
PCB, DRC = sys.argv[1:3]
SKIP = set(sys.argv[3:])
d = json.load(open(DRC))
net_of = lambda s: (re.search(r'\[([^\]]+)\]', s) or [None, ''])[1]
open_nets = {net_of(i['description']) for u in d['unconnected_items'] for i in u['items']}
bad = {}
for x in d['violations']:
    if x['type'] in ('track_dangling', 'via_dangling'):
        for i in x['items']:
            n = net_of(i['description'])
            if n and n not in open_nets and n.split('/')[-1] not in SKIP:
                bad[i['uuid']] = n
b = pcbnew.LoadBoard(PCB)
kill = [t for t in b.Tracks() if t.m_Uuid.AsString() in bad]
for t in kill:
    b.Remove(t)
b.Save(PCB)
print('removed %d dangling items on complete nets: %s' % (len(kill), ' '.join(sorted({bad[t.m_Uuid.AsString()].split('/')[-1] for t in kill}))[:300]))
