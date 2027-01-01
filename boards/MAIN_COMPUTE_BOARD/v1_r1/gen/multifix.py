import collections
import json
import math
import sys

import pcbnew

# multifix.py <in> <out> <multi.json>: remove track that only repeats a connection made on another layer
# first every track on a plane layer, then for via pairs joined on two layers the longer route (both when
# a pour of the net joins them anyway); each segment goes only if nothing opens
SRC, DST, MJ = sys.argv[1:4]
found = json.load(open(MJ))
b = pcbnew.LoadBoard(SRC)
PL = {b.GetLayerID(n) for n in ('In1.Cu', 'In3.Cu', 'In4.Cu', 'In6.Cu')}
tr = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK']
key = lambda t: (t.GetNetname().split('/')[-1], t.GetLayerName(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)
info = {id(t): key(t) for t in tr}
bykey = {info[id(t)]: t for t in tr}
order = [(t, 'plane') for t in tr if t.GetLayer() in PL]
for f in found:
    if len(f['tracks']) < 2 or math.hypot(f['a'][0] - f['b'][0], f['a'][1] - f['b'][1]) < 1.0:
        continue
    comps = sorted(((l, v) for l, v in f['tracks'].items() if v < 12 and l not in ('In1.Cu', 'In3.Cu', 'In4.Cu', 'In6.Cu')), key=lambda c: -c[1])
    if not f['pour']:
        comps = comps[:max(0, len(comps) - 1)] if len(comps) == len(f['tracks']) else comps
    for l, v in comps:
        for s in f['segs'][l]:
            t = bykey.get((f['net'], l, s[0], s[1], s[2], s[3]))
            if t is not None:
                order.append((t, 'pair'))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
c0 = b.GetConnectivity().GetUnconnectedCount(False)
seen = set()
rm = collections.Counter()
kept = collections.Counter()
for t, why in order:
    if id(t) in seen:
        continue
    seen.add(id(t))
    k = info[id(t)]
    b.Remove(t)
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0:
        b.Add(t)
        kept[(k[0], k[1])] += 1
    else:
        rm[(k[0], k[1], why)] += 1
print('removed', sum(rm.values()), sorted(rm.items()))
print('needed, kept', sum(kept.values()), sorted(kept.items()))
pcbnew.SaveBoard(DST, b)
