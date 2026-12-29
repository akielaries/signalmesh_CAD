import collections
import json
import sys

import pcbnew

# merge a routed copy back when the router was allowed to rip and re-route other nets: every net whose copper
# differs between the before and after dumps (addonly.py dump) is replaced as a whole, everything else is untouched
# usage: replmerge.py <orig board> <before.json> <after.json> <out board>   prints the nets it replaced
b = pcbnew.LoadBoard(sys.argv[1])
bef, aft = json.load(open(sys.argv[2])), json.load(open(sys.argv[3]))
by = lambda items: {n: collections.Counter(tuple(k) for k in items if k[1] == n) for n in set(k[1] for k in items)}
A, Z = by(bef), by(aft)
changed = sorted(n for n in set(A) | set(Z) if A.get(n) != Z.get(n))
kill = [t for t in b.GetTracks() if t.GetNetname() in changed]
for t in kill:
    b.Remove(t)
n = 0
for net in changed:
    ni = b.FindNet(net)
    if ni is None:
        continue
    for k in Z.get(net, collections.Counter()).elements():
        cls, _, layer, sx, sy, ex, ey, w, drill = k
        if cls == 'PCB_VIA':
            t = pcbnew.PCB_VIA(b)
            t.SetPosition(pcbnew.VECTOR2I(sx, sy))
            t.SetWidth(pcbnew.F_Cu, w)
            t.SetDrill(drill)
        elif cls == 'PCB_TRACK':
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(sx, sy))
            t.SetEnd(pcbnew.VECTOR2I(ex, ey))
            t.SetWidth(w)
            t.SetLayer(layer)
        else:
            continue
        t.SetNet(ni)
        b.Add(t)
        n += 1
b.Save(sys.argv[4])
print('replaced nets:', ' '.join(changed), '| removed', len(kill), 'added', n)
