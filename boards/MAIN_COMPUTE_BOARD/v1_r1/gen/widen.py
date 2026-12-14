import collections
import math
import re
import sys

import pcbnew

# widen thin tracks that are outside the bga escape areas: single-ended and ddr tracks under 0.12 mm go to
# 0.127 mm and power tracks under 0.2 mm go to 0.25 mm, each only where the wider track still clears every
# other net's copper on its layer. pair nets keep their rule width. usage: widen.py <board> <clearance mm>
PCB, CLR = sys.argv[1], float(sys.argv[2])
MM = 1e6
b = pcbnew.LoadBoard(PCB)
short = lambda n: n.split('/')[-1]
PAIR = re.compile(r'^(MEZZ_|GTP|/FPGA_GTP)|SFP\d_(TD|RD)|USB.*_[PN]$|USBHS_D[PM]|USBH_D[PM]|ETH_(TX|RX)[PN]$|REFCLK')
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ$|VCAP|VBUS|VCC)')
cy = []
for r in ('U11', 'U100', 'U21'):
    c = b.FindFootprintByReference(r).GetCourtyard(pcbnew.F_CrtYd).BBox()
    cy.append((c.GetLeft() / MM - 0.4, c.GetTop() / MM - 0.4, c.GetRight() / MM + 0.4, c.GetBottom() / MM + 0.4))
inside = lambda x, y: any(q[0] <= x <= q[2] and q[1] <= y <= q[3] for q in cy)
CELL = 2.0
obs = collections.defaultdict(list)


def put(ly, x0, y0, x1, y1, r, net, key):
    for cx in range(int((min(x0, x1) - r - 1) // CELL), int((max(x0, x1) + r + 1) // CELL) + 1):
        for cyy in range(int((min(y0, y1) - r - 1) // CELL), int((max(y0, y1) + r + 1) // CELL) + 1):
            obs[(ly, cx, cyy)].append((x0, y0, x1, y1, r, net, key))


CU = [l for l in b.GetEnabledLayers().CuStack()]
T = []
for k, t in enumerate(b.Tracks()):
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        for ly in CU:
            put(ly, p.x / MM, p.y / MM, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, t.GetNetname(), k)
    else:
        s, e = t.GetStart(), t.GetEnd()
        rec = (t, s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM, t.GetLayer(), t.GetNetname(), k)
        T.append(rec)
        put(rec[6], rec[1], rec[2], rec[3], rec[4], rec[5] / 2, rec[7], k)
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
            put(ly, seg[0], seg[1], seg[2], seg[3], r * 1.12, p.GetNetname(), -1)


def gap(ax, ay, bx, by, o):
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.05))
    x0, y0, x1, y1 = o[:4]
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    best = 1e9
    for k in range(n + 1):
        px, py = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
        t = 0 if L2 == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L2))
        best = min(best, math.hypot(px - x0 - t * dx, py - y0 - t * dy))
    return best - o[4]


done = collections.Counter()
kept = collections.Counter()
for t, x0, y0, x1, y1, w, ly, net, key in T:
    sn = short(net)
    if PAIR.search(sn) or PAIR.search(net) or not net:
        continue
    power = bool(POWER.search(sn))
    target = 0.25 if power else 0.127
    if w >= (0.2 if power else 0.12) or inside(x0, y0) or inside(x1, y1):
        continue
    ok = True
    seen = set()
    for cx in range(int(min(x0, x1) // CELL), int(max(x0, x1) // CELL) + 1):
        for cyy in range(int(min(y0, y1) // CELL), int(max(y0, y1) // CELL) + 1):
            for o in obs.get((ly, cx, cyy), ()):
                if o[5] == net or id(o) in seen:
                    continue
                seen.add(id(o))
                if gap(x0, y0, x1, y1, o) < target / 2 + CLR:
                    ok = False
                    break
            if not ok:
                break
        if not ok:
            break
    grp = 'power' if power else 'ddr' if sn.startswith('DDR_') else 'single-ended'
    if ok:
        t.SetWidth(int(target * MM))
        done[grp] += 1
    else:
        kept[grp] += 1
b.Save(PCB)
print('widened %s; left thin for lack of room %s' % (dict(done), dict(kept)))
