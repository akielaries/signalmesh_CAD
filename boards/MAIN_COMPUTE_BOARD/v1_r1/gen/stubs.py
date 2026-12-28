import json
import re
import sys
import pcbnew
# remove dangling copper reported by drc: everything on fully connected nets, and on open nets only
# track stubs shorter than MAXLEN (longer ones and escape vias may be partial routes worth keeping)
# usage: stubs.py <board> <drc.json> [maxlen mm]
PCB, DRC = sys.argv[1:3]
MAXLEN = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
d = json.load(open(DRC))
net_of = lambda s: (re.search(r'\[([^\]]+)\]', s) or [None, ''])[1]
open_nets = {net_of(i['description']) for u in d['unconnected_items'] for i in u['items']}
bad = {}
for x in d['violations']:
    if x['type'] in ('track_dangling', 'via_dangling'):
        for i in x['items']:
            bad[i['uuid']] = (x['type'], net_of(i['description']))
b = pcbnew.LoadBoard(PCB)
kill = []
for t in b.Tracks():
    k = bad.get(t.m_Uuid.AsString())
    if not k:
        continue
    if k[1] not in open_nets:
        kill.append(t)
    elif k[0] == 'track_dangling' and pcbnew.ToMM(t.GetLength()) < MAXLEN:
        kill.append(t)
for t in kill:
    b.Remove(t)
b.Save(PCB)
print('removed', len(kill))
