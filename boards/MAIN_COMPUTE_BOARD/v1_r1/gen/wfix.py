import json
import math
import sys

import pcbnew

# set the width of the tracks named in a drc report's track_width violations to the rule's target, but only
# where the wider track still clears every other net's copper on its layer by the net's clearance. tracks
# that would get too close keep their width and are listed. usage: wfix.py <board 10.0> <drc.json>
PCB, DRC = sys.argv[1:3]
MM = 1e6
TARGET = {'USB90': 0.11, 'SE50': 0.127, 'DDR': 0.127}
CLR = {'USB90': 0.15, 'SE50': 0.127, 'DDR': 0.15}
b = pcbnew.LoadBoard(PCB)
d = json.load(open(DRC))
want = {i['uuid'] for v in d['violations'] if v['type'] == 'track_width' for i in v['items']}
ts = b.Tracks()
its = [ts[i] for i in range(len(ts))]
pads = list(b.GetPads())


def sd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    k = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - k * dx, py - ay - k * dy)


def seg_seg(a, b_):
    # distance between two segments (endpoints against the other segment, sampled; tracks are short)
    (ax, ay, bx, by), (cx, cy, ex, ey) = a, b_
    best = min(sd(ax, ay, cx, cy, ex, ey), sd(bx, by, cx, cy, ex, ey), sd(cx, cy, ax, ay, bx, by), sd(ex, ey, ax, ay, bx, by))
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.02))
    for k in range(n + 1):
        t = k / n
        best = min(best, sd(ax + t * (bx - ax), ay + t * (by - ay), cx, cy, ex, ey))
    return best


done, kept = [], []
for t in its:
    if t.m_Uuid.AsString() not in want or t.GetClass() != 'PCB_TRACK':
        continue
    nc = t.GetNetClassName().split(',')[0]
    if nc not in TARGET:
        kept.append((t.GetNetname(), 'netclass %s' % nc))
        continue
    w, clr = TARGET[nc], CLR[nc]
    a = (t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM)
    worst = 9.0
    for o in its:
        if o.GetNetname() == t.GetNetname():
            continue
        if o.GetClass() == 'PCB_VIA':
            q = o.GetPosition()
            g = sd(q.x / MM, q.y / MM, *a) - o.Cast().GetWidth(t.GetLayer()) / 2 / MM - w / 2
        elif o.GetLayer() == t.GetLayer():
            c = (o.GetStart().x / MM, o.GetStart().y / MM, o.GetEnd().x / MM, o.GetEnd().y / MM)
            if max(c[0], c[2]) < min(a[0], a[2]) - 1 or min(c[0], c[2]) > max(a[0], a[2]) + 1 or max(c[1], c[3]) < min(a[1], a[3]) - 1 or min(c[1], c[3]) > max(a[1], a[3]) + 1:
                continue
            g = seg_seg(a, c) - o.GetWidth() / 2 / MM - w / 2
        else:
            continue
        worst = min(worst, g)
    for p in pads:
        if p.GetNetname() == t.GetNetname() or not p.IsOnLayer(t.GetLayer()):
            continue
        bb = p.GetBoundingBox()
        cx, cy = bb.GetCenter().x / MM, bb.GetCenter().y / MM
        if abs(cx - a[0]) > 3 and abs(cx - a[2]) > 3:
            continue
        r = max(bb.GetWidth(), bb.GetHeight()) / 2 / MM
        worst = min(worst, sd(cx, cy, *a) - r - w / 2)
    if worst >= clr - 0.001:
        t.SetWidth(int(round(w * MM)))
        done.append(t.GetNetname())
    else:
        kept.append((t.GetNetname(), 'only %.3f mm to a neighbour at %.2f mm' % (worst, w)))
b.Save(PCB)
print('widened %d tracks: %s' % (len(done), dict((n, done.count(n)) for n in set(done))))
for n, why in kept:
    print('  kept %s: %s' % (n, why))
