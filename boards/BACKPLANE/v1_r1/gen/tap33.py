import json
import math
import re
import sys

import pcbnew

# local supply island: a pour of NET on In2 over the box x0..x1, y0..y1 (above the In2 ground fill), then a
# dog-bone tap (short stub on the pad's own layer + via) from every open pad of NET inside the box down to it.
# never a via in a pad. usage: tap33.py <board> <drc.json> <net> <x0> <y0> <x1> <y1>
PCB, DRC, NET = sys.argv[1:4]
X0, Y0, X1, Y1 = [float(v) for v in sys.argv[4:8]]
MM = 1e6
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
CLR, W, VIAS = 0.2, 0.25, ((0.6, 0.3), (0.45, 0.2))
b = pcbnew.LoadBoard(PCB)
net = b.FindNet(NET)
lid = {b.GetLayerName(l): l for l in b.GetEnabledLayers().CuStack()}
ALL = list(lid.values())
segs = []                                    # (layer, x0, y0, x1, y1, half width, net)
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        for ly in ALL:
            segs.append((ly, p.x / MM, p.y / MM, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, t.GetNetname()))
    else:
        s, e = t.GetStart(), t.GetEnd()
        segs.append((t.GetLayer(), s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM / 2, t.GetNetname()))
pads = []
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        w, h = bb.GetWidth() / MM, bb.GetHeight() / MM
        c = p.GetPosition()
        x, y = c.x / MM, c.y / MM
        r = min(w, h) / 2
        s = (x - (w / 2 - r), y, x + (w / 2 - r), y) if w >= h else (x, y - (h / 2 - r), x, y + (h / 2 - r))
        tht = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        lys = ALL if tht else [pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu]
        for ly in lys:
            segs.append((ly, s[0], s[1], s[2], s[3], r, p.GetNetname()))
        pads.append((f, p, x, y, lys[0]))


def sd(px, py, s):
    x0, y0, x1, y1 = s[1:5]
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L2))
    return math.hypot(px - x0 - t * dx, py - y0 - t * dy) - s[5]


def seg_ok(ax, ay, bx, by, ly, hw):
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.04))
    for s in segs:
        if s[0] != ly or s[6] == NET:
            continue
        if max(s[1], s[3]) + 3 < min(ax, bx) or min(s[1], s[3]) - 3 > max(ax, bx) or max(s[2], s[4]) + 3 < min(ay, by) or min(s[2], s[4]) - 3 > max(ay, by):
            continue
        for k in range(n + 1):
            if sd(ax + (bx - ax) * k / n, ay + (by - ay) * k / n, s) < hw + CLR:
                return False
    return True


# the island: kept clear of every in2 track of another net by checking the box against them
z = pcbnew.ZONE(b)
z.SetNet(net)
z.SetLayer(lid['In2.Cu'])
z.SetZoneName('SW_3V3_ISLAND')
z.SetAssignedPriority(5)
z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
z.SetLocalClearance(int(0.25 * MM))
z.SetMinThickness(int(0.25 * MM))
o = z.Outline()
o.NewOutline()
for x, y in ((X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)):
    o.Append(int(x * MM), int(y * MM))
b.Add(z)
crossing = [s for s in segs if s[0] == lid['In2.Cu'] and s[6] != NET and not s[6].endswith('GND') and
            not (max(s[1], s[3]) < X0 or min(s[1], s[3]) > X1 or max(s[2], s[4]) < Y0 or min(s[2], s[4]) > Y1)]
print('in2 copper of other nets inside the island box: %d' % len(crossing))
d = json.load(open(DRC))
want = set()
for u in d['unconnected_items']:
    for i in u['items']:
        if '[%s]' % NET in i['description'] and i['description'].startswith('Pad'):
            want.add((round(i['pos']['x'], 2), round(i['pos']['y'], 2)))
done = miss = 0
for f, p, x, y, ly in pads:
    if p.GetNetname() != NET or not (X0 + 0.6 < x < X1 - 0.6 and Y0 + 0.6 < y < Y1 - 0.6):
        continue
    if (round(x, 2), round(y, 2)) not in want:
        continue
    fc = f.GetPosition()
    ox, oy = x - fc.x / MM, y - fc.y / MM
    # outward normal from the part's centre, snapped to an axis
    nx, ny = (1 if ox > 0 else -1, 0) if abs(ox) >= abs(oy) else (0, 1 if oy > 0 else -1)
    placed = False
    for vd, dr in VIAS:
        for dist in (0.9, 1.1, 1.3, 1.5, 1.8, 2.1, 2.5):
            for ang in (0, 45, -45):
                a = math.radians(ang)
                dx = nx * math.cos(a) - ny * math.sin(a)
                dy = nx * math.sin(a) + ny * math.cos(a)
                k = dist if ang == 0 else dist / math.sqrt(2) * math.sqrt(2)
                vx, vy = round((x + dx * k) * 100) / 100, round((y + dy * k) * 100) / 100
                if ang:
                    # keep the stub at exactly 45 degrees
                    t_ = abs(vx - x)
                    vy = y + math.copysign(t_, vy - y) if abs(vy - y) > 1e-6 else vy
                if not (X0 + 0.5 < vx < X1 - 0.5 and Y0 + 0.5 < vy < Y1 - 0.5):
                    continue
                if not all(seg_ok(vx, vy, vx, vy, l, vd / 2) for l in ALL):
                    continue
                if not seg_ok(x, y, vx, vy, ly, W / 2):
                    continue
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(V(x, y))
                t.SetEnd(V(vx, vy))
                t.SetWidth(int(W * MM))
                t.SetLayer(ly)
                t.SetNet(net)
                b.Add(t)
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(V(vx, vy))
                v.SetWidth(pcbnew.F_Cu, int(vd * MM))
                v.SetDrill(int(dr * MM))
                v.SetNet(net)
                b.Add(v)
                for l in ALL:
                    segs.append((l, vx, vy, vx, vy, vd / 2, NET))
                segs.append((ly, x, y, vx, vy, W / 2, NET))
                placed = True
                break
            if placed:
                break
        if placed:
            break
    done += placed
    miss += not placed
    if not placed:
        print('no room for a tap at %s pad %s (%.2f, %.2f)' % (f.GetReference(), p.GetNumber(), x, y))
b.Save(PCB)
print('island added; taps placed: %d, no room: %d' % (done, miss))
