import json
import math
import re
import sys

import pcbnew

# trim2.py <in> <out> <drc.json>: every track the drc reports as dangling is cut back to its last junction
# (track end, crossing, via or pad of the same net), or removed if it has none; kept only if nothing opens
SRC, DST, D = sys.argv[1:4]
MM = 1e6
t = json.load(open(D))
want = [i for v in t['violations'] if v['type'] == 'track_dangling' for i in v['items']]
b = pcbnew.LoadBoard(SRC)
tr = [x for x in b.GetTracks()]
info = {id(x): (x.GetNetname(), x.GetLayer(), x.GetLayerName(), x.GetStart().x, x.GetStart().y, x.GetEnd().x, x.GetEnd().y, x.GetWidth()) for x in tr if x.Type() != pcbnew.PCB_VIA_T}
vias = [(x.GetNetname(), x.GetPosition().x, x.GetPosition().y, x.GetWidth(pcbnew.F_Cu)) for x in tr if x.Type() == pcbnew.PCB_VIA_T]
pads = list(b.GetPads())
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
c0 = b.GetConnectivity().GetUnconnectedCount(False)


def proj(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    u = ((px - ax) * dx + (py - ay) * dy) / d2
    return u, math.hypot(px - ax - u * dx, py - ay - u * dy)


def cross(a, c):
    # parameter along a where segment c crosses it
    x1, y1, x2, y2 = a
    x3, y3, x4, y4 = c
    den = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if den == 0:
        return None
    u = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / den
    w = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / den
    return u if 0 <= u <= 1 and 0 <= w <= 1 else None


n = 0
for i in want:
    m = re.match(r'Track \[(.*?)\] on (\S+), length ([0-9.]+)', i['description'])
    px, py = i['pos']['x'] * MM, i['pos']['y'] * MM
    me = None
    for x in tr:
        k = info.get(id(x))
        if k and k[0] == m.group(1) and k[2] == m.group(2) and min(math.hypot(k[3] - px, k[4] - py), math.hypot(k[5] - px, k[6] - py)) < 20000 and abs(math.hypot(k[5] - k[3], k[6] - k[4]) / MM - float(m.group(3))) < 0.002:
            me = x
            break
    if me is None:
        print('not found', i['description'][:50])
        continue
    net, lay, _, ax, ay, bx, by, w = info[id(me)]
    us = []
    for x in tr:
        k = info.get(id(x))
        if not k or x is me or k[0] != net or k[1] != lay:
            continue
        for qx, qy in ((k[3], k[4]), (k[5], k[6])):
            u, d = proj(qx, qy, ax, ay, bx, by)
            if -0.001 <= u <= 1.001 and d < 2000:
                us.append(u)
        u = cross((ax, ay, bx, by), (k[3], k[4], k[5], k[6]))
        if u is not None:
            us.append(u)
    for vn, vx, vy, vw in vias:
        if vn == net:
            u, d = proj(vx, vy, ax, ay, bx, by)
            if -0.001 <= u <= 1.001 and d < 2000:
                us.append(u)
    for p in pads:
        if p.GetNetname() == net and p.IsOnLayer(lay):
            u, d = proj(p.GetPosition().x, p.GetPosition().y, ax, ay, bx, by)
            if -0.001 <= u <= 1.001 and d < 2000:
                us.append(u)
            else:
                for s in range(41):
                    q = pcbnew.VECTOR2I(int(ax + (bx - ax) * s / 40), int(ay + (by - ay) * s / 40))
                    if p.HitTest(q):
                        us.append(s / 40)
    us = [min(1, max(0, u)) for u in us]
    name = net.split('/')[-1]
    if not us or max(us) - min(us) < 1e-6:
        b.Remove(me)
        b.BuildConnectivity()
        if b.GetConnectivity().GetUnconnectedCount(False) > c0:
            b.Add(me)
            print('kept', name, 'removal opens the net')
        else:
            n += 1
            print('removed', name, m.group(2), m.group(3))
        continue
    lo, hi = min(us), max(us)
    P = lambda u: pcbnew.VECTOR2I(int(round(ax + (bx - ax) * u)), int(round(ay + (by - ay) * u)))
    s0, e0 = me.GetStart(), me.GetEnd()
    me.SetStart(P(lo))
    me.SetEnd(P(hi))
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0:
        me.SetStart(s0)
        me.SetEnd(e0)
        print('kept', name, 'trim opens the net')
    else:
        n += 1
        print('trimmed', name, m.group(2), m.group(3), '->', round(me.GetLength() / MM, 3))
pcbnew.SaveBoard(DST, b)
print('fixed', n, 'of', len(want))
