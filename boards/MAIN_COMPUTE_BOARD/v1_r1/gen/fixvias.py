import json, sys
# merge two vias of one net that sit closer than a drill apart: tracks that end on the second are moved to the first
d = json.load(open(sys.argv[1])); n = 0
for net, items in d.items():
    if net.startswith('__'): continue
    vias = [it for it in items if it[0] == 'PCB_VIA']
    for a in range(len(vias)):
        for b in range(a + 1, len(vias)):
            v1, v2 = vias[a], vias[b]
            if v2 not in items or v1 not in items: continue
            if abs(v1[3] - v2[3]) < 450000 and abs(v1[4] - v2[4]) < 450000:
                ok = True; new = []
                for it in items:
                    if it[0] != 'PCB_TRACK': continue
                    e = list(it)
                    if (e[3], e[4]) == (v2[3], v2[4]): e[3], e[4] = v1[3], v1[4]
                    if (e[5], e[6]) == (v2[3], v2[4]): e[5], e[6] = v1[3], v1[4]
                    dx, dy = abs(e[3] - e[5]), abs(e[4] - e[6])
                    if not (dx == 0 or dy == 0 or abs(dx - dy) < 2000): ok = False
                    new.append((it, e))
                if not ok:
                    # second way: the short link between the two vias moves to the layer the far tracks use
                    p1, p2 = (v1[3], v1[4]), (v2[3], v2[4])
                    link = [it for it in items if it[0] == 'PCB_TRACK' and {(it[3], it[4]), (it[5], it[6])} == {p1, p2}]
                    at2 = [it for it in items if it[0] == 'PCB_TRACK' and it not in link and p2 in ((it[3], it[4]), (it[5], it[6]))]
                    at1 = [it for it in items if it[0] == 'PCB_TRACK' and it not in link and p1 in ((it[3], it[4]), (it[5], it[6]))]
                    if link and at2 and len({it[2] for it in at2}) == 1:
                        link[0][2] = at2[0][2]; items[:] = [it for it in items if it is not v2 and it not in link[1:]]; n += 1
                    elif link and at1 and len({it[2] for it in at1}) == 1:
                        link[0][2] = at1[0][2]; items[:] = [it for it in items if it is not v1 and it not in link[1:]]; n += 1
                    else: print('cannot merge', net, v1[3:5], v2[3:5])
                    continue
                for it, e in new:
                    k = items.index(it)
                    items[k] = e
                items[:] = [it for it in items if it is not v2 and not (it[0] == 'PCB_TRACK' and it[3] == it[5] and it[4] == it[6])]
                n += 1
json.dump(d, open(sys.argv[2], 'w')); print('merged', n)
