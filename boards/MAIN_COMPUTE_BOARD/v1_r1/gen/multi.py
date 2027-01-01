import collections
import itertools
import json
import math
import sys

import pcbnew

# multi.py <board> [out.json]: find pairs of vias or through-hole pads of one net that are joined by
# track on more than one layer, or by track on one layer while a pour of the net already joins them
b = pcbnew.LoadBoard(sys.argv[1])
MM = 1e6
segs = collections.defaultdict(list)
nodes = collections.defaultdict(list)
names = {}
for t in b.GetTracks():
    nc = t.GetNetCode()
    names[nc] = t.GetNetname().split('/')[-1]
    if t.Type() == pcbnew.PCB_VIA_T:
        nodes[nc].append((t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu) / 2, 'via'))
    elif t.GetClass() == 'PCB_TRACK':
        segs[(nc, t.GetLayer())].append((t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetWidth(), t.GetLength()))
for p in b.GetPads():
    if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetNetCode() > 0:
        nodes[p.GetNetCode()].append((p.GetPosition().x, p.GetPosition().y, min(p.GetSize(pcbnew.F_Cu).x, p.GetSize(pcbnew.F_Cu).y) / 2, p.GetParentFootprint().GetReference() + '.' + p.GetNumber()))
zones = collections.defaultdict(list)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
for z in b.Zones():
    if not z.GetIsRuleArea():
        for l in z.GetLayerSet().CuStack():
            zones[z.GetNetCode()].append((l, z.GetFilledPolysList(l)))


def dps(px, py, s):
    dx, dy = s[2] - s[0], s[3] - s[1]
    d2 = dx * dx + dy * dy
    u = 0 if d2 == 0 else max(0, min(1, ((px - s[0]) * dx + (py - s[1]) * dy) / d2))
    return math.hypot(px - s[0] - u * dx, py - s[1] - u * dy)


found = []
joined = collections.defaultdict(dict)
members = {}
for (nc, lay), ss in segs.items():
    par = list(range(len(ss)))
    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    grid = collections.defaultdict(list)
    for i, s in enumerate(ss):
        for q in ((s[0], s[1]), (s[2], s[3])):
            grid[(q[0] // 500000, q[1] // 500000)].append(i)
    for i, s in enumerate(ss):
        # touch test against segment ends in nearby cells along this segment
        n = max(1, int(s[5] // 400000))
        seen = set()
        for k in range(n + 1):
            cx, cy = s[0] + (s[2] - s[0]) * k // n, s[1] + (s[3] - s[1]) * k // n
            for gx in (-1, 0, 1):
                for gy in (-1, 0, 1):
                    for j in grid.get((cx // 500000 + gx, cy // 500000 + gy), ()):
                        if j != i and j not in seen:
                            seen.add(j)
                            o = ss[j]
                            if min(dps(o[0], o[1], s), dps(o[2], o[3], s)) < (s[4] + o[4]) / 4:
                                par[find(i)] = find(j)
    comp = collections.defaultdict(list)
    for ni, nd in enumerate(nodes[nc]):
        hit = {find(i) for i, s in enumerate(ss) if abs(s[0] - nd[0]) < s[5] + 2 * MM and abs(s[1] - nd[1]) < s[5] + 2 * MM and dps(nd[0], nd[1], s) < nd[2]}
        for c in hit:
            comp[c].append(ni)
    for c, nl in comp.items():
        mem = [s[:5] for i, s in enumerate(ss) if find(i) == c]
        ln = sum(s[5] for i, s in enumerate(ss) if find(i) == c)
        for a, d in itertools.combinations(sorted(set(nl)), 2):
            joined[(nc, a, d)][lay] = ln
            members[(nc, a, d, lay)] = mem
for (nc, a, d), lays in joined.items():
    A, D = nodes[nc][a], nodes[nc][d]
    zl = [l for l, poly in zones[nc] if poly.Contains(pcbnew.VECTOR2I(A[0], A[1])) and poly.Contains(pcbnew.VECTOR2I(D[0], D[1]))]
    if len(lays) > 1 or zl:
        found.append({'net': names[nc], 'a': [round(A[0] / MM, 3), round(A[1] / MM, 3), A[3]], 'b': [round(D[0] / MM, 3), round(D[1] / MM, 3), D[3]], 'tracks': {b.GetLayerName(l): round(v / MM, 2) for l, v in lays.items()}, 'pour': [b.GetLayerName(l) for l in zl], 'segs': {b.GetLayerName(l): members[(nc, a, d, l)] for l in lays}})
two = [f for f in found if len(f['tracks']) > 1]
pour = [f for f in found if len(f['tracks']) == 1 and f['pour']]
print('joined by track on 2+ layers:', len(two), collections.Counter(f['net'] for f in two).most_common(30))
print('joined by track and by own pour:', len(pour), collections.Counter(f['net'] for f in pour).most_common(12))
for f in two[:60]:
    print(f['net'], f['a'], f['b'], f['tracks'], f['pour'])
if len(sys.argv) > 2:
    json.dump(found, open(sys.argv[2], 'w'))
