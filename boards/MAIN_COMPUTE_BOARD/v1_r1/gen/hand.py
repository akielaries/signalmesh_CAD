import json, sys, pcbnew
# hand edit spec in mm -> removal list for strip_items.py and per-net add items for accept.py
# spec: {"rm": [[net, layer, x0, y0, x1, y1] | [net, "via", x, y]], "add": [[net, layer, w, [[x, y], ...]] | [net, "via", x, y, dia, drill]]}
b = pcbnew.LoadBoard(sys.argv[1]); spec = json.load(open(sys.argv[2])); FM = pcbnew.FromMM
full = {}
for k in b.GetNetsByName().keys():
    full.setdefault(str(k).split('/')[-1], str(k))
rm = []; add = {}
for e in spec.get('rm', []):
    if e[1] == 'via': rm.append(['PCB_VIA', full[e[0]], 0, FM(e[2]), FM(e[3]), FM(e[2]), FM(e[3])])
    else: rm.append(['PCB_TRACK', full[e[0]], b.GetLayerID(e[1]), FM(e[2]), FM(e[3]), FM(e[4]), FM(e[5])])
for e in spec.get('add', []):
    L = add.setdefault(e[0], [])
    if e[1] == 'via': L.append(['PCB_VIA', full[e[0]], b.GetLayerID('F.Cu'), FM(e[2]), FM(e[3]), FM(e[2]), FM(e[3]), FM(e[4]), FM(e[5])])
    else:
        for p, q in zip(e[3], e[3][1:]):
            dx, dy = abs(p[0] - q[0]), abs(p[1] - q[1])
            assert dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-4, ('not 0/45/90', e[0], p, q)
            L.append(['PCB_TRACK', full[e[0]], b.GetLayerID(e[1]), FM(p[0]), FM(p[1]), FM(q[0]), FM(q[1]), FM(e[2]), 0])
json.dump(rm, open(sys.argv[3], 'w')); json.dump(add, open(sys.argv[4], 'w'))
print('rm', len(rm), 'add', {k: len(v) for k, v in add.items()})
