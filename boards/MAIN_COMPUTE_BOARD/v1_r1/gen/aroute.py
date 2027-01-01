import collections
import heapq
import json
import math
import os
import sys

import numpy as np
import pcbnew

# aroute.py <in> <out> <net> <layer> <x,y> <x,y> <width mm> <clearance mm> [margin mm] [grid mm]
# lay one track of a net on one layer between two points: grid search, 0/45/90, turns of 45 degrees only,
# bends cost 0.4 mm each. nothing is removed. prints the path, or NOPATH and writes nothing
# env AROUTE_DRY=1: only report, AROUTE_POURS=0: power pours do not block (the board-wide +12V pour on B.Cu)
SRC, DST, NET, LY = sys.argv[1:5]
p = tuple(float(v) for v in sys.argv[5].split(','))
q = tuple(float(v) for v in sys.argv[6].split(','))
W, CLR = float(sys.argv[7]), float(sys.argv[8])
MARG = float(sys.argv[9]) if len(sys.argv) > 9 else 3.0
P = float(sys.argv[10]) if len(sys.argv) > 10 else 0.05
MM = 1e6
b = pcbnew.LoadBoard(SRC)
sh = lambda n: n.split('/')[-1]
L = b.GetLayerID(LY)
x0, y0 = min(p[0], q[0]) - MARG, min(p[1], q[1]) - MARG
x1, y1 = max(p[0], q[0]) + MARG, max(p[1], q[1]) + MARG
i0 = math.floor((x0 - p[0]) / P)
j0 = math.floor((y0 - p[1]) / P)
NX = int((x1 - x0) / P) + 1
NY = int((y1 - y0) / P) + 1
cx = p[0] + (i0 + np.arange(NX)) * P
cy = p[1] + (j0 + np.arange(NY)) * P
gx, gy = np.meshgrid(cx, cy, indexing='ij')
blk = np.zeros((NX, NY), bool)
R = W / 2 + CLR


def seg(ax, ay, bx, by, r):
    if max(ax, bx) + r < x0 or min(ax, bx) - r > x1 or max(ay, by) + r < y0 or min(ay, by) - r > y1:
        return
    a0 = max(0, int((min(ax, bx) - r - cx[0]) / P)); a1 = min(NX, int((max(ax, bx) + r - cx[0]) / P) + 2)
    c0 = max(0, int((min(ay, by) - r - cy[0]) / P)); c1 = min(NY, int((max(ay, by) + r - cy[0]) / P) + 2)
    if a0 >= a1 or c0 >= c1:
        return
    sx, sy = gx[a0:a1, c0:c1], gy[a0:a1, c0:c1]
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    t = np.zeros_like(sx) if d2 == 0 else np.clip(((sx - ax) * dx + (sy - ay) * dy) / d2, 0, 1)
    blk[a0:a1, c0:c1] |= np.hypot(sx - ax - t * dx, sy - ay - t * dy) < r


netobj = None
for t in b.GetTracks():
    n = sh(t.GetNetname())
    if n == NET:
        netobj = t.GetNet()
    if t.Type() == pcbnew.PCB_VIA_T:
        c = t.GetPosition()
        if n == NET and min(math.hypot(c.x / MM - e[0], c.y / MM - e[1]) for e in (p, q)) < 1e-3:
            continue
        seg(c.x / MM, c.y / MM, c.x / MM, c.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2 + (R if n != NET else W / 2 + 0.02))
    elif t.GetClass() == 'PCB_TRACK' and t.GetLayer() == L and n != NET:
        seg(t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM, t.GetWidth() / MM / 2 + R)
for f in b.GetFootprints():
    for pd in f.Pads():
        if sh(pd.GetNetname()) == NET or not pd.IsOnLayer(L):
            continue
        bb = pd.GetBoundingBox()
        l, t_, r_, bt = bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM
        if r_ + R < x0 or l - R > x1 or bt + R < y0 or t_ - R > y1:
            continue
        blk |= np.hypot(np.maximum(np.maximum(l - gx, gx - r_), 0), np.maximum(np.maximum(t_ - gy, gy - bt), 0)) < R
for i in range(len(b.Zones())):
    z = b.Zones()[i]
    if z.GetIsRuleArea() and not z.GetDoNotAllowTracks():
        continue
    if not z.GetIsRuleArea() and (os.environ.get('AROUTE_POURS') == '0' or z.GetNetname() in ('GND', '') or z.GetTeardropAreaType() != 0 or sh(z.GetNetname()) == NET):
        continue
    if L not in list(z.GetLayerSet().CuStack()):
        continue
    bb = z.GetBoundingBox()
    if bb.GetRight() / MM < x0 or bb.GetLeft() / MM > x1 or bb.GetBottom() / MM < y0 or bb.GetTop() / MM > y1:
        continue
    o = z.Outline()
    for i_ in range(0, NX, 4):
        for j_ in range(0, NY, 4):
            if o.Contains(pcbnew.VECTOR2I(int(cx[i_] * MM), int(cy[j_] * MM))):
                blk[max(0, i_ - 6):i_ + 7, max(0, j_ - 6):j_ + 7] = True
si, sj = -i0, -j0
ti, tj = int(round((q[0] - cx[0]) / P)), int(round((q[1] - cy[0]) / P))
off = math.hypot(cx[ti] - q[0], cy[tj] - q[1]) > 0.0005
blk[si, sj] = False
blk[ti, tj] = False
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
TURN = float(os.environ.get('AROUTE_TURN', '0.4'))
best = {}
prev = {}
pq = [(0.0, 0.0, si, sj, -1)]
goal = None
while pq:
    f_, g, i, j, d = heapq.heappop(pq)
    if best.get((i, j, d), 1e9) < g:
        continue
    if (i, j) == (ti, tj):
        goal = (i, j, d)
        break
    for nd, (di, dj) in enumerate(DIRS):
        if d >= 0 and min((nd - d) % 8, (d - nd) % 8) > 1:
            continue
        a, c = i + di, j + dj
        if not (0 <= a < NX and 0 <= c < NY) or blk[a, c]:
            continue
        ng = g + P * (1.41421356 if di and dj else 1.0) + (TURN if d >= 0 and nd != d else 0)
        if ng < best.get((a, c, nd), 1e9):
            best[(a, c, nd)] = ng
            prev[(a, c, nd)] = (i, j, d)
            h = max(abs(a - ti), abs(c - tj)) * P
            heapq.heappush(pq, (ng + h, ng, a, c, nd))
if goal is None:
    near = min(best, key=lambda k: (k[0] - ti) ** 2 + (k[1] - tj) ** 2) if best else (si, sj, -1)
    print('AROUTE NOPATH', NET, LY, 'states', len(best), 'closest', round(float(cx[near[0]]), 3), round(float(cy[near[1]]), 3))
    sys.exit(0)
pts = []
k = goal
while k in prev:
    pts.append(k)
    k = prev[k]
pts.append(k)
pts.reverse()
out = [p]
for a, c_ in zip(pts[1:], pts[2:] + [None]):
    if c_ is None or c_[2] != a[2]:
        out.append((float(cx[a[0]]), float(cy[a[1]])))
if off:
    out.append(q)
else:
    out[-1] = q
ln = sum(math.hypot(z[0] - a[0], z[1] - a[1]) for a, z in zip(out, out[1:]))
print('AROUTE', NET, LY, 'len', round(ln, 2), 'bends', len(out) - 2, json.dumps([[round(v, 4) for v in pt] for pt in out]))
if os.environ.get('AROUTE_DRY'):
    sys.exit(0)
for a, z in zip(out, out[1:]):
    s = pcbnew.PCB_TRACK(b)
    s.SetStart(pcbnew.VECTOR2I(int(round(a[0] * MM)), int(round(a[1] * MM))))
    s.SetEnd(pcbnew.VECTOR2I(int(round(z[0] * MM)), int(round(z[1] * MM))))
    s.SetWidth(int(round(W * MM))); s.SetLayer(L); s.SetNet(netobj)
    b.Add(s)
pcbnew.SaveBoard(DST, b)
