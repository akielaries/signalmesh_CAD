import collections
import math
import sys

import pcbnew

# acute.py <board>: list joints where two same-net tracks meet at under 90 degrees
b = pcbnew.LoadBoard(sys.argv[1])
MM = 1e6
at = collections.defaultdict(list)
vias = collections.defaultdict(list)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        vias[t.GetNetCode()].append((t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu)))
        continue
    if t.GetClass() != 'PCB_TRACK' or t.GetLength() == 0:
        continue
    s, e = (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)
    at[(t.GetNetCode(), t.GetLayer(), s)].append((e, t.GetWidth(), t.GetNetname().split('/')[-1]))
    at[(t.GetNetCode(), t.GetLayer(), e)].append((s, t.GetWidth(), t.GetNetname().split('/')[-1]))
pads = list(b.GetPads())
for (nc, lay, p), lst in sorted(at.items(), key=lambda k: k[1][0][2]):
    for i in range(len(lst)):
        for j in range(i + 1, len(lst)):
            a, c = lst[i][0], lst[j][0]
            v1 = (a[0] - p[0], a[1] - p[1])
            v2 = (c[0] - p[0], c[1] - p[1])
            ang = math.degrees(math.acos(max(-1, min(1, (v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))))))
            if ang < 89:
                inv = any(math.hypot(x - p[0], y - p[1]) < w / 2 for x, y, w in vias[nc])
                inp = [q.GetParentFootprint().GetReference() + '.' + q.GetNumber() for q in pads if q.GetNetCode() == nc and q.IsOnLayer(lay) and q.HitTest(pcbnew.VECTOR2I(p[0], p[1]))]
                r = lambda q: (round(q[0] / MM, 3), round(q[1] / MM, 3))
                print(lst[i][2], b.GetLayerName(lay), 'at', r(p), 'ang', round(ang), 'legs', r(a), lst[i][1] / MM, r(c), lst[j][1] / MM, 'n', len(lst), 'via' if inv else '', inp)
