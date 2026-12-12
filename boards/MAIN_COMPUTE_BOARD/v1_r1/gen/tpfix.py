import math
import sys

import pcbnew

import pslib

# test points must not have vias in their pads. each test point whose pad holds a via (its own net's feed
# via, or another net's) is moved off it: to the nearest spot, on a 0/45/90 line from its own feed via, where
# the pad clears every via and every other net's copper, and a short stub on the pad's layer joins the pad
# to that via. only copper absent from the user list is removed (the old stubs inside the pad).
# usage: tpfix.py <board 10.0> <user uuid file>
PCB, USERF = sys.argv[1:3]
MM = 1e6
GAP = 0.15
user = set(open(USERF).read().split())
b = pcbnew.LoadBoard(PCB)
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))


def sd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    k = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - k * dx, py - ay - k * dy)


def scan():
    ts = b.Tracks()
    its = [ts[i] for i in range(len(ts))]
    vias = [(t.GetPosition().x / MM, t.GetPosition().y / MM, t.Cast().GetWidth(pcbnew.F_Cu) / 2 / MM, t.GetNetname(), t) for t in its if t.GetClass() == 'PCB_VIA']
    segs = [(t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM, t.GetWidth() / 2 / MM, t.GetNetname(), t.GetLayer(), t) for t in its if t.GetClass() == 'PCB_TRACK']
    return vias, segs


pads = [(p.GetBoundingBox(), p.GetNetname(), p) for p in b.GetPads()]
moved, failed = [], []
refs = sorted((f.GetReference() for f in b.Footprints() if f.GetReference().startswith('TP')), key=lambda s: int(s[2:]))
for ref in refs:
    vias, segs = scan()
    pl = pslib.Placer(b)
    f = pl.fps[ref]
    p = f.Pads()[0]
    n = p.GetNetname()
    x, y = p.GetPosition().x / MM, p.GetPosition().y / MM
    r = p.GetSize().x / 2 / MM
    ly = pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu
    inpad = [v for v in vias if math.hypot(v[0] - x, v[1] - y) < r + v[2] + (0 if v[3] == n else 0.127)]
    if not inpad:
        continue
    own = [v for v in inpad if v[3] == n]
    if not own:
        failed.append((ref, 'only other nets vias in the pad, no feed via of its own'))
        continue
    fv = min(own, key=lambda v: math.hypot(v[0] - x, v[1] - y))

    def clear(cx, cy):
        for vx, vy, vr, vn, _ in vias:
            if math.hypot(vx - cx, vy - cy) < r + vr + GAP:
                return False
        for x1, y1, x2, y2, hw, sn, sl, _ in segs:
            if sn != n and sl == ly and sd(cx, cy, x1, y1, x2, y2) < r + hw + GAP:
                return False
        for bb, pn, q in pads:
            if q is p or pn == n or not q.IsOnLayer(ly):
                continue
            qx, qy = bb.GetCenter().x / MM, bb.GetCenter().y / MM
            if max(abs(qx - cx) - bb.GetWidth() / MM / 2, 0) ** 2 + max(abs(qy - cy) - bb.GetHeight() / MM / 2, 0) ** 2 < (r + GAP) ** 2:
                return False
        # stub from the feed via to the pad centre
        for k in range(1, 21):
            sx, sy = fv[0] + (cx - fv[0]) * k / 20, fv[1] + (cy - fv[1]) * k / 20
            for vx, vy, vr, vn, _ in vias:
                if vn != n and math.hypot(vx - sx, vy - sy) < vr + 0.125 + GAP:
                    return False
            for x1, y1, x2, y2, hw, sn, sl, _ in segs:
                if sn != n and sl == ly and sd(sx, sy, x1, y1, x2, y2) < hw + 0.125 + GAP:
                    return False
            for bb, pn, q in pads:
                if q is p or pn == n or not q.IsOnLayer(ly):
                    continue
                if bb.GetLeft() / MM - 0.125 - GAP < sx < bb.GetRight() / MM + 0.125 + GAP and bb.GetTop() / MM - 0.125 - GAP < sy < bb.GetBottom() / MM + 0.125 + GAP:
                    return False
        return True

    old = (f.GetPosition().x, f.GetPosition().y)
    got = None
    for step in range(0, 30):
        d = r + fv[2] + GAP + 0.05 + 0.2 * step
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            k = d / math.hypot(dx, dy)
            cx, cy = fv[0] + dx * k, fv[1] + dy * k
            if not clear(cx, cy):
                continue
            f.SetPosition(V(cx + (f.GetPosition().x / MM - x), cy + (f.GetPosition().y / MM - y)))
            if pl.ok(f, gap=0.15):
                got = (cx, cy)
                break
            f.SetPosition(pcbnew.VECTOR2I(*old))
        if got:
            break
    if not got:
        failed.append((ref, 'no free spot within 6 mm'))
        continue
    # old stubs of mine on the pad's layer that lived inside the old pad go; the new stub is added
    for x1, y1, x2, y2, hw, sn, sl, t in segs:
        if sn == n and sl == ly and t.m_Uuid.AsString() not in user and math.hypot(x1 - x, y1 - y) < r + 0.05 and math.hypot(x2 - x, y2 - y) < r + 0.05:
            b.Remove(t)
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(V(fv[0], fv[1]))
    t.SetEnd(V(*got))
    t.SetWidth(int(0.25 * MM))
    t.SetLayer(ly)
    t.SetNet(p.GetNet())
    b.Add(t)
    moved.append((ref, n, round(math.hypot(got[0] - x, got[1] - y), 2)))
b.Save(PCB)
for ref, n, d in moved:
    print('%s (%s): moved %.2f mm off its via' % (ref, n, d))
for ref, why in failed:
    print('%s: NOT fixed (%s)' % (ref, why))
