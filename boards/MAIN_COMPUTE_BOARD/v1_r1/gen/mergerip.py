import collections
import json
import sys

import pcbnew

# merge a rip-up-and-reroute result into the original: for the nets named as allowed (the target and the nets
# the router was told it may move) take the router's copper exactly, removals included; for every other net
# only add new copper, never remove. usage: mergerip.py <orig board> <before.json> <after.json> <out board> <net> ...
ORIG, BJ, AJ, OUT = sys.argv[1:5]
allowed = set(sys.argv[5:])
short = lambda n: n.split('/')[-1]
ok = lambda n: n in allowed or short(n) in allowed
key = lambda t: (t.GetClass(), t.GetNetname(), t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y,
                 t.GetWidth(pcbnew.F_Cu) if t.GetClass() == 'PCB_VIA' else t.GetWidth(), t.GetDrill() if t.GetClass() == 'PCB_VIA' else 0)
b = pcbnew.LoadBoard(ORIG)
have = collections.Counter(tuple(k) for k in json.load(open(BJ)))
aft = collections.Counter(tuple(k) for k in json.load(open(AJ)))
gone = have - aft
kill, moved = [], collections.Counter()
for t in b.Tracks():
    k = key(t)
    if gone[k] > 0 and ok(k[1]) and t.GetClass() in ('PCB_VIA', 'PCB_TRACK'):
        gone[k] -= 1
        kill.append(t)
        moved[short(k[1])] += 1
for t in kill:
    b.Remove(t)
n = 0
for k in (aft - have).elements():
    cls, net, layer, sx, sy, ex, ey, w, drill = k
    ni = b.FindNet(net)
    if ni is None:
        continue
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
b.Save(OUT)
print('removed %d existing items on %s; added %d' % (len(kill), dict(moved), n))
