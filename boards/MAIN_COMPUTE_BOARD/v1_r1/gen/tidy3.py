import collections
import math
import sys

import pcbnew

# tidy3.py <in> <out>: remove tracks lying inside a wider same-net track, and vias that connect nothing
# on nets without a plane; every removal is kept only if the board stays fully connected
SRC, DST = sys.argv[1:3]
MM = 1000000
b = pcbnew.LoadBoard(SRC)
znets = {z.GetNetCode() for z in b.Zones() if not z.GetIsRuleArea()}
tracks = list(b.GetTracks())
segs = [(t, t.GetNetCode(), t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetWidth(), t.GetLength(), t.GetNetname().split('/')[-1]) for t in tracks if t.Type() != pcbnew.PCB_VIA_T]
vias = [(t, t.GetNetCode(), t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu), t.GetNetname().split('/')[-1]) for t in tracks if t.Type() == pcbnew.PCB_VIA_T]


def dps(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    t = 0 if d2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / d2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


by = collections.defaultdict(list)
for i, s in enumerate(segs):
    by[(s[1], s[2])].append(i)
cand = []
for key, ids in by.items():
    for i in ids:
        a = segs[i]
        for j in ids:
            if i == j:
                continue
            c = segs[j]
            if c[7] < a[7] or c[8] < a[8] or (c[8] == a[8] and c[7] == a[7] and j > i):
                continue
            tol = (c[7] - a[7]) // 2 + 10000
            if dps(a[3], a[4], c[3], c[4], c[5], c[6]) <= tol and dps(a[5], a[6], c[3], c[4], c[5], c[6]) <= tol:
                cand.append(i)
                break
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
c0 = b.GetConnectivity().GetUnconnectedCount(False)
rt = collections.Counter()
for i in cand:
    b.Remove(segs[i][0])
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0:
        b.Add(segs[i][0])
    else:
        rt[segs[i][9]] += 1
rv = collections.Counter()
for v in vias:
    if v[1] in znets:
        continue
    b.Remove(v[0])
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0:
        b.Add(v[0])
    else:
        rv[v[5]] += 1
b.BuildConnectivity()
print('open', c0, '->', b.GetConnectivity().GetUnconnectedCount(False), 'covered tracks removed', sum(rt.values()), 'of', len(cand), rt.most_common(8), 'vias removed', sum(rv.values()), rv.most_common(12))
pcbnew.SaveBoard(DST, b)
