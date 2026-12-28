import collections
import math
import sys

import pcbnew

# replace every track segment that is not at 0/45/90 by a straight + 45 degree pair between the same two
# end points, where that clears every other net's copper, the non-ground pours and the keep-outs on its layer
# usage: octfix.py <board> <clearance mm> <net> ...
PCB, CLR = sys.argv[1], float(sys.argv[2])
NETS = set(sys.argv[3:])
MM = 1e6
b = pcbnew.LoadBoard(PCB)
short = lambda n: n.split('/')[-1]
obs = collections.defaultdict(list)          # (layer, cell) -> (x0, y0, x1, y1, r, net)
CELL = 2.0


def put(ly, x0, y0, x1, y1, r, net):
    for cx in range(int((min(x0, x1) - r - 1) // CELL), int((max(x0, x1) + r + 1) // CELL) + 1):
        for cy in range(int((min(y0, y1) - r - 1) // CELL), int((max(y0, y1) + r + 1) // CELL) + 1):
            obs[(ly, cx, cy)].append((x0, y0, x1, y1, r, net))


CU = [l for l in b.GetEnabledLayers().CuStack()]
# everything needed from tracks and pads is read up front: pcbnew hands back untyped points once zones are touched
TR = [(t, (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetWidth(), t.GetLayer(), t.GetNetname())
      for t in b.Tracks() if t.GetClass() != 'PCB_VIA' and short(t.GetNetname()) in NETS]
FIX = collections.defaultdict(set)
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA' and short(t.GetNetname()) in NETS:
        FIX[t.GetNetname()].add((t.GetPosition().x, t.GetPosition().y))
for f in b.GetFootprints():
    for p in f.Pads():
        if short(p.GetNetname()) in NETS:
            FIX[p.GetNetname()].add((p.GetPosition().x, p.GetPosition().y))
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        for ly in CU:
            put(ly, p.x / MM, p.y / MM, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, t.GetNetname())
    else:
        s, e = t.GetStart(), t.GetEnd()
        put(t.GetLayer(), s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM / 2, t.GetNetname())
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        w, h = bb.GetWidth() / MM, bb.GetHeight() / MM
        c = p.GetPosition()
        x, y = c.x / MM, c.y / MM
        r = min(w, h) / 2
        seg = (x - (w / 2 - r), y, x + (w / 2 - r), y) if w >= h else (x, y - (h / 2 - r), x, y + (h / 2 - r))
        tht = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        for ly in (CU if tht else [pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu]):
            put(ly, seg[0], seg[1], seg[2], seg[3], r * 1.12, p.GetNetname())
zones = collections.defaultdict(list)
for i in range(len(b.Zones())):
    z = b.Zones()[i]
    if z.GetIsRuleArea() and not z.GetDoNotAllowTracks():
        continue
    if not z.GetIsRuleArea() and z.GetNetname() in ('GND', ''):
        continue
    for ly in z.GetLayerSet().CuStack():
        zones[ly].append(z)
e = b.GetBoardEdgesBoundingBox()


def sdist(ax, ay, bx, by, o):
    # distance between segment a-b and obstacle segment, sampled along a-b (tracks here are short)
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.05))
    x0, y0, x1, y1 = o[:4]
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    best = 1e9
    for k in range(n + 1):
        px, py = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
        t = 0 if L2 == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L2))
        best = min(best, math.hypot(px - x0 - t * dx, py - y0 - t * dy))
    return best


def clear(ax, ay, bx, by, ly, w, net):
    if min(ax, bx) < e.GetLeft() / MM + 0.5 or max(ax, bx) > e.GetRight() / MM - 0.5 or min(ay, by) < e.GetTop() / MM + 0.5 or max(ay, by) > e.GetBottom() / MM - 0.5:
        return False
    seen = set()
    for cx in range(int(min(ax, bx) // CELL), int(max(ax, bx) // CELL) + 1):
        for cy in range(int(min(ay, by) // CELL), int(max(ay, by) // CELL) + 1):
            for o in obs.get((ly, cx, cy), ()):
                if o[5] == net or id(o) in seen:
                    continue
                seen.add(id(o))
                if sdist(ax, ay, bx, by, o) < w / 2 + o[4] + CLR:
                    return False
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.25))
    for z in zones.get(ly, ()):
        if z.GetNetname() == net and not z.GetIsRuleArea():
            continue
        o = z.Outline()
        for k in range(n + 1):
            if o.Contains(pcbnew.VECTOR2I(int((ax + (bx - ax) * k / n) * MM), int((ay + (by - ay) * k / n) * MM))):
                return False
    return True


def options(p, q):
    dx, dy = q[0] - p[0], q[1] - p[1]
    d = min(abs(dx), abs(dy))
    sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
    yield [p, (p[0] + sx * d, p[1] + sy * d), q]
    yield [p, (q[0] - sx * d, q[1] - sy * d), q]


fixed = left = 0
for r in TR:
    t, a, z, wd, ly, net = r
    dx, dy = z[0] - a[0], z[1] - a[1]
    if not dx or not dy or abs(abs(dx) - abs(dy)) <= 2000 or math.hypot(dx, dy) < 0.1 * MM:
        continue
    p, q = (a[0] / MM, a[1] / MM), (z[0] / MM, z[1] / MM)
    w = wd / MM
    for opt in options(p, q):
        if all(clear(m[0], m[1], n[0], n[1], ly, w, net) for m, n in zip(opt, opt[1:]) if m != n):
            b.Remove(t)
            for m, n in zip(opt, opt[1:]):
                if m == n:
                    continue
                k = pcbnew.PCB_TRACK(b)
                k.SetStart(pcbnew.VECTOR2I(int(round(m[0] * MM)), int(round(m[1] * MM))))
                k.SetEnd(pcbnew.VECTOR2I(int(round(n[0] * MM)), int(round(n[1] * MM))))
                k.SetWidth(wd)
                k.SetLayer(ly)
                k.SetNet(t.GetNet())
                b.Add(k)
                put(ly, m[0], m[1], n[0], n[1], w / 2, net)
            fixed += 1
            break
    else:
        left += 1
b.Save(PCB)
print('off-angle segments fixed: %d, left: %d' % (fixed, left))
