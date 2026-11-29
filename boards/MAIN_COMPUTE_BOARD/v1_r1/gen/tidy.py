import collections
import math
import sys

import pcbnew

# geometry-preserving tidy: (1) chains of collinear segments (same net, layer and width, nothing else at the
# joint: no pad, no via, no third segment) are merged into one segment; (2) vias whose tracks all sit on a
# single layer (and that touch no pad) are removed, since they join nothing. the copper outline is unchanged,
# so clearances and connectivity cannot change. usage: tidy.py <board>
PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
GRAVE = []
K = lambda v: (v.x // 1000, v.y // 1000)       # 1 um grid key


def pad_points():
    pts = set()
    for p in b.GetPads():
        pts.add((K(p.GetPosition()), p.GetNetCode()))
    return pts


pads = pad_points()
# (2) pointless vias
ts = b.Tracks()
at = collections.defaultdict(list)
for i in range(len(ts)):
    t = ts[i]
    if t.GetClass() == 'PCB_TRACK':
        at[(K(t.GetStart()), t.GetNetCode())].append(t)
        at[(K(t.GetEnd()), t.GetNetCode())].append(t)
vk = []
for i in range(len(ts)):
    v = ts[i]
    if v.GetClass() != 'PCB_VIA' or v.IsLocked():
        continue
    key = (K(v.GetPosition()), v.GetNetCode())
    if key in pads:
        continue
    segs = at.get(key, [])
    if len(segs) >= 1 and len({s.GetLayer() for s in segs}) == 1:
        vk.append(v)
# zones: a via inside a same-net pour stitches it, so keep any via on a plane net
zs = b.Zones()
plane = {zs[i].GetNetCode() for i in range(len(zs)) if not zs[i].GetIsRuleArea()}
vk = [v for v in vk if v.GetNetCode() not in plane]
# disabled: a track ending anywhere inside a via's ring also connects through it, so this test is unsafe
vk = []
for v in vk:
    b.Remove(v)
GRAVE.extend(vk)
# (1) collinear merges, repeated until nothing changes
merged = 0
while True:
    ts = b.Tracks()
    vias = {(K(ts[i].GetPosition()), ts[i].GetNetCode()) for i in range(len(ts)) if ts[i].GetClass() == 'PCB_VIA'}
    ends = collections.defaultdict(list)
    for i in range(len(ts)):
        t = ts[i]
        if t.GetClass() == 'PCB_TRACK':
            for e in (t.GetStart(), t.GetEnd()):
                ends[(K(e), t.GetNetCode(), t.GetLayer())].append(t)
    used = set()
    n0 = merged
    for (pt, net, ly), segs in list(ends.items()):
        if len(segs) != 2 or (pt, net) in vias or (pt, net) in pads:
            continue
        a, c = segs
        if a.m_Uuid.AsString() in used or c.m_Uuid.AsString() in used or a.GetWidth() != c.GetWidth() or a.IsLocked() or c.IsLocked():
            continue
        # the far ends of each segment, seen from the shared joint
        fa = a.GetEnd() if K(a.GetStart()) == pt else a.GetStart()
        fc = c.GetEnd() if K(c.GetStart()) == pt else c.GetStart()
        jx, jy = pt[0] * 1000, pt[1] * 1000
        v1 = (jx - fa.x, jy - fa.y)
        v2 = (fc.x - jx, fc.y - jy)
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 == 0 or l2 == 0:
            continue
        cross = (v1[0] * v2[1] - v1[1] * v2[0]) / (l1 * l2)
        dot = (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)
        if abs(cross) > 1e-4 or dot < 0.999:
            continue
        nt = pcbnew.PCB_TRACK(b)
        nt.SetStart(fa)
        nt.SetEnd(fc)
        nt.SetWidth(a.GetWidth())
        nt.SetLayer(a.GetLayer())
        nt.SetNet(a.GetNet())
        b.Add(nt)
        GRAVE.append(nt)
        for s in (a, c):
            used.add(s.m_Uuid.AsString())
            b.Remove(s)
            GRAVE.append(s)
        merged += 1
    if merged == n0:
        break
b.Save(PCB)
print('tidy: merged %d collinear joints, removed %d pointless vias' % (merged, len(vk)))
