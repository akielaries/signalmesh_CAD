import collections
import json
import sys

import pcbnew

# merge only the NEW tracks and vias of a routed copy into the original, ignoring anything the router removed
# or rewrote, so existing copper is never lost. two steps because pcbnew cannot load two boards in one process
# usage: addonly.py dump <board> <out.json>   |   addonly.py add <orig board> <before.json> <after.json> <out board>
key = lambda t: [t.GetClass(), t.GetNetname(), t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y,
                 t.GetWidth(pcbnew.F_Cu) if t.GetClass() == 'PCB_VIA' else t.GetWidth(), t.GetDrill() if t.GetClass() == 'PCB_VIA' else 0]
if sys.argv[1] == 'dump':
    b = pcbnew.LoadBoard(sys.argv[2])
    json.dump([key(t) for t in b.Tracks()], open(sys.argv[3], 'w'))
else:
    b = pcbnew.LoadBoard(sys.argv[2])
    have = collections.Counter(tuple(k) for k in json.load(open(sys.argv[3])))
    new = collections.Counter(tuple(k) for k in json.load(open(sys.argv[4]))) - have
    n = 0
    for k in new.elements():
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
    b.Save(sys.argv[5])
    print('added %d new items; nets: %s' % (n, ' '.join(sorted({k[1].split('/')[-1] for k in new.elements()}))[:600]))
