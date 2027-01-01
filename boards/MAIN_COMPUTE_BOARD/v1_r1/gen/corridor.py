import collections
import math
import re
import sys

import numpy as np
import pcbnew
from scipy import ndimage

# corridor.py <board> <own net regex> x0 y0 x1 y1 sx sy gx gy: widest free straight-ish corridor per layer
# between two points, ignoring the bus's own copper (which would be re-laid)
B, RX = sys.argv[1:3]
X0, Y0, X1, Y1, SX, SY, GX, GY = [float(v) for v in sys.argv[3:11]]
G = 0.1
b = pcbnew.LoadBoard(B)
MM = 1e6
W, H = int((X1 - X0) / G), int((Y1 - Y0) / G)
rx = re.compile(RX)
for lname in ('F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu'):
    lay = b.GetLayerID(lname)
    occ = np.zeros((H, W), bool)

    def disc(x, y, r):
        cx, cy, rr = int((x - X0) / G), int((y - Y0) / G), int(math.ceil(r / G))
        for yy in range(max(0, cy - rr), min(H, cy + rr + 1)):
            for xx in range(max(0, cx - rr), min(W, cx + rr + 1)):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= rr * rr:
                    occ[yy, xx] = True
    for t in b.GetTracks():
        if rx.search(t.GetNetname().split('/')[-1]):
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            if X0 - 1 < p.x / MM < X1 + 1 and Y0 - 1 < p.y / MM < Y1 + 1:
                disc(p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / 2 / MM)
        elif t.GetLayer() == lay:
            s, e = t.GetStart(), t.GetEnd()
            if max(s.x, e.x) / MM < X0 - 1 or min(s.x, e.x) / MM > X1 + 1 or max(s.y, e.y) / MM < Y0 - 1 or min(s.y, e.y) / MM > Y1 + 1:
                continue
            L = t.GetLength() / MM
            k = max(1, int(L / (G / 2)))
            for i in range(k + 1):
                disc((s.x + (e.x - s.x) * i / k) / MM, (s.y + (e.y - s.y) * i / k) / MM, t.GetWidth() / 2 / MM)
    for p in b.GetPads():
        if p.IsOnLayer(lay) and not rx.search(p.GetNetname().split('/')[-1]):
            q = p.GetPosition()
            if X0 - 2 < q.x / MM < X1 + 2 and Y0 - 2 < q.y / MM < Y1 + 2:
                bb = p.GetBoundingBox()
                a0, a1 = max(0, int((bb.GetLeft() / MM - X0) / G)), min(W, int((bb.GetRight() / MM - X0) / G) + 1)
                c0, c1 = max(0, int((bb.GetTop() / MM - Y0) / G)), min(H, int((bb.GetBottom() / MM - Y0) / G) + 1)
                if a1 > a0 and c1 > c0:
                    occ[c0:c1, a0:a1] = True
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.IsOnLayer(lay) and z.GetNetname() != 'GND':
            bb = z.GetBoundingBox()
            if bb.GetWidth() / MM < 60:
                a0, a1 = max(0, int((bb.GetLeft() / MM - X0) / G)), min(W, int((bb.GetRight() / MM - X0) / G) + 1)
                c0, c1 = max(0, int((bb.GetTop() / MM - Y0) / G)), min(H, int((bb.GetBottom() / MM - Y0) / G) + 1)
                if a1 > a0 and c1 > c0:
                    occ[c0:c1, a0:a1] = True
    dist = ndimage.distance_transform_edt(~occ) * G
    s = (int((SY - Y0) / G), int((SX - X0) / G)); g = (int((GY - Y0) / G), int((GX - X0) / G))
    best = 0
    for half in (1.6, 1.3, 1.1, 0.9, 0.7, 0.5, 0.35, 0.25):
        free = dist >= half
        lab, _ = ndimage.label(free, structure=np.ones((3, 3)))
        # nearest free cell to each end within 2.5 mm
        def near(pt):
            r = int(2.5 / G)
            sub = lab[max(0, pt[0] - r):pt[0] + r, max(0, pt[1] - r):pt[1] + r]
            return set(np.unique(sub)) - {0}
        if near(s) & near(g):
            best = half
            break
    print(lname, 'free share %.0f%%' % (100 * (~occ).mean()), 'widest corridor joining the ends: %.1f mm' % (2 * best), '= about %d lanes at 0.254 pitch' % int((2 * best - 0.127) / 0.254 + 1) if best else '')
