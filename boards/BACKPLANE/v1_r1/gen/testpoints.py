import math
import os
import re
import sys
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import Geo  # noqa: E402

# rail test points on an existing backplane board, edit in place: one 1.5 mm pad per rail, set on front
# copper that already carries the rail (a track or a filled pour), so nothing is routed or moved.
# usage: testpoints.py <board in> <board out> <netlist>
SRC, DST, NET = sys.argv[1:4]
R, GAP = 0.75, 0.3
# rail -> where to look first
WANT = {'GND': (60.0, 138.0), '+12V': (60.0, 40.0), '+5V': (70.0, 133.5), '+3V3': (70.0, 129.9), '+3V3_SW': (62.0, 110.0)}
b = pcbnew.LoadBoard(SRC)
g = Geo(SRC)
F = pcbnew.F_Cu
mm = lambda v: int(round(v * 1e6))
e = b.GetBoardEdgesBoundingBox()
EX0, EY0, EX1, EY1 = e.GetX() / 1e6, e.GetY() / 1e6, e.GetRight() / 1e6, e.GetBottom() / 1e6
boxes = []
for f in b.GetFootprints():
    q = f.GetBoundingBox(True)
    boxes.append((q.GetX() / 1e6, q.GetY() / 1e6, q.GetRight() / 1e6, q.GetBottom() / 1e6))
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.F_SilkS:
        q = d.GetBoundingBox()
        boxes.append((q.GetX() / 1e6, q.GetY() / 1e6, q.GetRight() / 1e6, q.GetBottom() / 1e6))
zones = [z for z in b.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(F)]
ring = [(0.0, 0.0)] + [(1.1 * math.cos(a * math.pi / 4), 1.1 * math.sin(a * math.pi / 4)) for a in range(8)]


def filled(z, x, y):
    return z.HitTestFilledArea(F, pcbnew.VECTOR2I(mm(x), mm(y)), 0)


def ok(name, x, y, on_zone):
    if not (EX0 + 3 < x < EX1 - 3 and EY0 + 3 < y < EY1 - 3):
        return False
    m = R + GAP + 0.6
    if any(x + m > o[0] and x - m < o[2] and y + m > o[1] and y - m < o[3] for o in boxes):
        return False
    if g.clear('F.Cu', x, y, x, y, 2 * R, name, GAP):
        return False
    inside = False
    for z in zones:
        hits = [filled(z, x + dx, y + dy) for dx, dy in ring]
        if z.GetNetname() == name:
            inside = inside or all(hits)
        elif z.GetNetname() != 'GND' and any(hits):
            return False
    if on_zone and not inside:
        return False
    return True


def spot(name):
    wx, wy = WANT[name]
    cand = []
    for o in g.obs['F.Cu']:
        # along the rail's own tracks
        if o[5] != name or o[4] < 0.15 or (o[0] == o[2] and o[1] == o[3]):
            continue
        n = int(math.hypot(o[2] - o[0], o[3] - o[1]) / 0.5)
        for i in range(n + 1):
            t = i / max(n, 1)
            cand.append((o[0] + t * (o[2] - o[0]), o[1] + t * (o[3] - o[1]), False))
    for z in zones:
        if z.GetNetname() != name:
            continue
        q = z.GetBoundingBox()
        x = max(q.GetX() / 1e6, wx - 40)
        while x < min(q.GetRight() / 1e6, wx + 40):
            y = max(q.GetY() / 1e6, wy - 40)
            while y < min(q.GetBottom() / 1e6, wy + 40):
                cand.append((round(x * 2) / 2, round(y * 2) / 2, True))
                y += 0.5
            x += 0.5
    for x, y, oz in sorted(cand, key=lambda c: abs(c[0] - wx) + abs(c[1] - wy)):
        if ok(name, x, y, oz):
            return x, y
    return None


text = open(NET).read()
head, nets = text[:text.index('(libparts')], text[text.index('(nets'):]
tps = {}
for blk in re.split(r'\(comp\s', head)[1:]:
    ref = re.search(r'\(ref "([^"]+)"', blk).group(1)
    if not ref.startswith('TP'):
        continue
    sp = re.search(r'\(sheetpath\s*\(names "[^"]*"\)\s*\(tstamps "([^"]*)"\)', blk).group(1)
    tps[ref] = [re.search(r'\(value "([^"]*)"', blk).group(1), sp + re.findall(r'\(tstamps "([^"]*)"\)', blk)[-1], None]
for blk in re.split(r'\(net\s', nets)[1:]:
    name = re.search(r'\(name "([^"]*)"', blk).group(1)
    for ref, pin in re.findall(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
        if ref in tps:
            tps[ref][2] = name
out = []
for ref in sorted(tps, key=lambda r: int(r[2:])):
    val, path, name = tps[ref]
    assert b.FindFootprintByReference(ref) is None, ref + ' is already on the board'
    p = spot(name)
    if p is None:
        out.append('%s %s: no spot' % (ref, name)); continue
    f = pcbnew.FootprintLoad('/usr/share/kicad/footprints/TestPoint.pretty', 'TestPoint_Pad_D1.5mm')
    f.SetReference(ref); f.SetValue(val); f.SetFPID(pcbnew.LIB_ID('TestPoint', 'TestPoint_Pad_D1.5mm'))
    f.SetPath(pcbnew.KIID_PATH(path)); f.SetPosition(pcbnew.VECTOR2I(mm(p[0]), mm(p[1])))
    f.Reference().SetVisible(False)
    b.Add(f)
    for pad in f.Pads():
        pad.SetNet(b.FindNet(name))
    g.add('F.Cu', p[0], p[1], p[0], p[1], 2 * R, name)
    boxes.append((p[0] - R, p[1] - R, p[0] + R, p[1] + R))
    # rail name beside the pad
    t = pcbnew.PCB_TEXT(b)
    t.SetText(name.lstrip('+')); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(pcbnew.VECTOR2I(mm(p[0]), mm(p[1] - 1.7)))
    t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.12)); b.Add(t)
    q = t.GetBoundingBox(); boxes.append((q.GetX() / 1e6, q.GetY() / 1e6, q.GetRight() / 1e6, q.GetBottom() / 1e6))
    out.append('%s %s at %.1f, %.1f' % (ref, name, p[0], p[1]))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(DST)
print('testpoints: ' + '; '.join(out))
