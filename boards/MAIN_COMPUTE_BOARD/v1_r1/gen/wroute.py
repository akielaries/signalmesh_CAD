import heapq
import math
import sys

import numpy as np
import pcbnew

# wroute.py <in> <out> <net> <width mm> <src ref.pad> <dst ref.pad> <x0> <y0> <x1> <y1> [layers]
# route one wide track between two pads of a net on a 0.25 mm grid, 0/45/90, through vias
SRC, DST, NET, W, PA, PB = sys.argv[1:7]
X0, Y0, X1, Y1 = [float(v) for v in sys.argv[7:11]]
MM = 1e6
P = 0.25
HW = float(W) / 2
VR, VD = [float(v) for v in __import__('os').environ.get('WVIA', '0.3,0.3').split(',')]
P = float(__import__('os').environ.get('WGRID', '0.25'))
CL = 0.16
b = pcbnew.LoadBoard(SRC)
LAYS = [b.GetLayerID(n) for n in (sys.argv[11].split(',') if len(sys.argv) > 11 else ['F.Cu', 'In2.Cu', 'In5.Cu', 'B.Cu'])]
def pad(spec):
    r, n = spec.split('.')
    return next(p for p in b.FindFootprintByReference(r).Pads() if p.GetNumber() == n)
class Pt:
    # a bare point on a layer, standing in for a pad
    def __init__(self, spec):
        x, y, l = spec[3:].split(',')
        self.p = pcbnew.VECTOR2I(int(float(x) * MM), int(float(y) * MM)); self.l = b.GetLayerID(l)
    def GetPosition(self): return self.p
    def GetNetCode(self): return b.FindNet(NET).GetNetCode() if b.FindNet(NET) else [n for n in b.GetNetsByName().values() if str(n.GetNetname()).split('/')[-1] == NET][0].GetNetCode()
    def GetParentFootprint(self): return self
    def GetLayer(self): return self.l
pa = Pt(PA) if PA.startswith('xy:') else pad(PA)
pb = Pt(PB) if PB.startswith('xy:') else pad(PB)
net = pb.GetNetCode()
assert pa.GetNetCode() == net
ox, oy = pb.GetPosition().x / MM, pb.GetPosition().y / MM
# grid passes through the destination pad centre
gx0 = math.floor((X0 - ox) / P)
gy0 = math.floor((Y0 - oy) / P)
NX = int((X1 - X0) / P) + 1
NY = int((Y1 - Y0) / P) + 1
cx = ox + (gx0 + np.arange(NX)) * P
cy = oy + (gy0 + np.arange(NY)) * P
R = HW + CL
RV = VR + CL
blk = {l: np.zeros((NX, NY), bool) for l in LAYS}
vblk = {l: np.zeros((NX, NY), bool) for l in LAYS}


def stamp(l, ax, ay, bx, by, r0, rect=None):
    r = r0 + RV
    i0 = max(0, int((min(ax, bx) - r - cx[0]) / P)); i1 = min(NX, int((max(ax, bx) + r - cx[0]) / P) + 2)
    j0 = max(0, int((min(ay, by) - r - cy[0]) / P)); j1 = min(NY, int((max(ay, by) + r - cy[0]) / P) + 2)
    if i0 >= i1 or j0 >= j1:
        return
    gx, gy = np.meshgrid(cx[i0:i1], cy[j0:j1], indexing='ij')
    dx, dy = bx - ax, by - ay
    d2 = dx * dx + dy * dy
    t = np.zeros_like(gx) if d2 == 0 else np.clip(((gx - ax) * dx + (gy - ay) * dy) / d2, 0, 1)
    d = np.hypot(gx - ax - t * dx, gy - ay - t * dy)
    if rect:
        d = np.hypot(np.maximum(np.maximum(rect[0] - gx, gx - rect[2]), 0), np.maximum(np.maximum(rect[1] - gy, gy - rect[3]), 0))
    blk[l][i0:i1, j0:j1] |= d < r0 + R
    vblk[l][i0:i1, j0:j1] |= d < r0 + RV


for t in b.GetTracks():
    if t.GetNetCode() == net:
        continue
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition()
        for l in LAYS:
            stamp(l, p.x / MM, p.y / MM, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / 2 / MM)
    elif t.GetLayer() in blk:
        a, e = t.GetStart(), t.GetEnd()
        stamp(t.GetLayer(), a.x / MM, a.y / MM, e.x / MM, e.y / MM, t.GetWidth() / 2 / MM)
for p in b.GetPads():
    bb = p.GetBoundingBox()
    hx, hy = bb.GetWidth() / 2 / MM, bb.GetHeight() / 2 / MM
    c = bb.GetCenter()
    r = min(hx, hy)
    # pad as a fat segment along its long axis
    if hx >= hy:
        sg = (c.x / MM - (hx - r), c.y / MM, c.x / MM + (hx - r), c.y / MM)
    else:
        sg = (c.x / MM, c.y / MM - (hy - r), c.x / MM, c.y / MM + (hy - r))
    same = p.GetNetCode() == net
    ls = LAYS if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD else [p.GetParentFootprint().GetLayer()]
    for l in ls:
        if l in blk and not same:
            stamp(l, bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM, 0.0, rect=(bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))
for z in b.Zones():
    if z.GetNetCode() == net or z.GetZoneName() in ('GND_F', 'GND_B'):
        continue
    for l in LAYS:
        if not z.IsOnLayer(l):
            continue
        bb = z.GetBoundingBox()
        if z.GetIsRuleArea():
            if not z.GetDoNotAllowTracks():
                continue
            poly = z.Outline()
        else:
            poly = z.GetFilledPolysList(l)
        i0 = max(0, int((bb.GetLeft() / MM - cx[0]) / P)); i1 = min(NX, int((bb.GetRight() / MM - cx[0]) / P) + 2)
        j0 = max(0, int((bb.GetTop() / MM - cy[0]) / P)); j1 = min(NY, int((bb.GetBottom() / MM - cy[0]) / P) + 2)
        for i in range(i0, i1):
            for j in range(j0, j1):
                if not blk[l][i, j] and poly.Contains(pcbnew.VECTOR2I(int(cx[i] * MM), int(cy[j] * MM)), -1, int(R * MM)):
                    blk[l][i, j] = True
                    vblk[l][i, j] = True
# board edge
edge = b.GetBoardEdgesBoundingBox()
for l in LAYS:
    blk[l][cx < edge.GetLeft() / MM + 0.6, :] = True
    blk[l][cx > edge.GetRight() / MM - 0.6, :] = True
    blk[l][:, cy < edge.GetTop() / MM + 0.6] = True
    blk[l][:, cy > edge.GetBottom() / MM - 0.6] = True
viablk = np.zeros((NX, NY), bool)
for l in LAYS:
    viablk |= vblk[l]
# same-net vias: keep hole spacing
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T and t.GetNetCode() == net:
        p = t.GetPosition()
        i0 = int((p.x / MM - 0.8 - cx[0]) / P); j0 = int((p.y / MM - 0.8 - cy[0]) / P)
        for i in range(max(0, i0), min(NX, i0 + 8)):
            for j in range(max(0, j0), min(NY, j0 + 8)):
                if 0 < math.hypot(cx[i] - p.x / MM, cy[j] - p.y / MM) < 0.55:
                    viablk[i, j] = True
idx = lambda x, y: (int(round((x - cx[0]) / P)), int(round((y - cy[0]) / P)))
la = pa.GetParentFootprint().GetLayer()
lb = pb.GetParentFootprint().GetLayer()
s = idx(pa.GetPosition().x / MM, pa.GetPosition().y / MM)
d = idx(ox, oy)
# free the pad areas themselves
for (i, j), l in ((s, la), (d, lb)):
    blk[l][max(0, i - 2):i + 3, max(0, j - 2):j + 3] = False
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
VIA, TURN = 12.0, 1.5
LI = {l: n for n, l in enumerate(LAYS)}
start = (LI[la], s[0], s[1], 8)
best = {start: 0.0}
prev = {}
h = lambda i, j: math.hypot(i - d[0], j - d[1])
pq = [(h(s[0], s[1]), 0.0, start)]
goal = None
pops = 0
while pq:
    f, g, st = heapq.heappop(pq)
    if best.get(st, 1e18) < g:
        continue
    li, i, j, dr = st
    pops += 1
    if (i, j) == d and li == LI[lb]:
        goal = st
        break
    L = LAYS[li]
    for k, (dx, dy) in enumerate(DIRS):
        ni, nj = i + dx, j + dy
        if not (0 <= ni < NX and 0 <= nj < NY) or blk[L][ni, nj]:
            continue
        if dr != 8 and (k - dr) % 8 not in (0, 1, 7):
            continue
        c = g + (1.4142 if dx and dy else 1.0) + (TURN if dr not in (8, k) else 0)
        ns = (li, ni, nj, k)
        if c < best.get(ns, 1e18):
            best[ns] = c; prev[ns] = st
            heapq.heappush(pq, (c + h(ni, nj), c, ns))
    if not viablk[i, j]:
        for l2 in range(len(LAYS)):
            if l2 != li and not blk[LAYS[l2]][i, j]:
                ns = (l2, i, j, 8)
                c = g + VIA
                if c < best.get(ns, 1e18):
                    best[ns] = c; prev[ns] = st
                    heapq.heappush(pq, (c + h(i, j), c, ns))
if not goal:
    bx = [(st[1], st[2]) for st in best]
    print('reached x', round(float(cx[min(q[0] for q in bx)]), 1), round(float(cx[max(q[0] for q in bx)]), 1), 'y', round(float(cy[min(q[1] for q in bx)]), 1), round(float(cy[max(q[1] for q in bx)]), 1), 'blocked share', {b.GetLayerName(l): round(float(blk[l].mean()), 2) for l in LAYS}, 'dst blocked', {b.GetLayerName(l): bool(blk[l][d[0], d[1]]) for l in LAYS})
    print('NO ROUTE pops', pops)
    sys.exit(1)
path = [goal]
while path[-1] in prev:
    path.append(prev[path[-1]])
path.reverse()
V = lambda i, j: pcbnew.VECTOR2I(int(round(cx[i] * MM)), int(round(cy[j] * MM)))
segs = 0; nv = 0; length = 0.0
run = [path[0]]
def flush(run):
    global segs, length
    if len(run) < 2:
        return
    a = run[0]
    for q in range(1, len(run)):
        last = q == len(run) - 1
        if last or (run[q + 1][1] - run[q][1], run[q + 1][2] - run[q][2]) != (run[q][1] - run[q - 1][1], run[q][2] - run[q - 1][2]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(V(a[1], a[2])); t.SetEnd(V(run[q][1], run[q][2])); t.SetWidth(int(float(W) * MM)); t.SetLayer(LAYS[a[0]]); t.SetNetCode(net)
            b.Add(t); segs += 1; length += t.GetLength() / MM
            a = run[q]
for q in range(1, len(path)):
    if path[q][0] != path[q - 1][0]:
        flush(run)
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(V(path[q][1], path[q][2])); v.SetWidth(pcbnew.F_Cu, int(2 * VR * MM)); v.SetDrill(int(VD * MM)); v.SetNetCode(net)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        b.Add(v); nv += 1
        run = [path[q]]
    else:
        run.append(path[q])
flush(run)
pcbnew.SaveBoard(DST, b)
print('ROUTED segs', segs, 'vias', nv, 'length', round(length, 1), 'pops', pops)
