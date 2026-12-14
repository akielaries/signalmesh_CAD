import heapq
import sys

import numpy as np
import pcbnew

# lay an escape for one boxed-in net: fine-grid search from the net's copper inside a window to the window's
# far side, over the given layers with vias where one fits on every layer. tracks follow 0/45/90.
# usage: escape.py <board> <net> <x0> <y0> <x1> <y1> <exit side n|s|e|w> <track> <clearance> <via dia> <via drill> <layer> ...
PCB, NET = sys.argv[1], sys.argv[2]
X0, Y0, X1, Y1 = [float(v) for v in sys.argv[3:7]]
SIDE = sys.argv[7]
TW, CL, VD, VDR = [float(v) for v in sys.argv[8:12]]
LAYERS = sys.argv[12:]
b = pcbnew.LoadBoard(PCB)
M, G = 1e6, 0.05
nx, ny = int(round((X1 - X0) / G)) + 1, int(round((Y1 - Y0) / G)) + 1
ys, xs = np.mgrid[0:ny, 0:nx]
cx, cy = X0 + xs * G, Y0 + ys * G
ALL = [b.GetLayerName(l) for l in b.GetEnabledLayers().CuStack()]
occ = {ly: np.zeros((ny, nx), bool) for ly in ALL}
vocc = np.zeros((ny, nx), bool)
own = {ly: np.zeros((ny, nx), bool) for ly in ALL}
short = lambda n: n.split('/')[-1]


def segd(x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    t = np.clip(((cx - x0) * dx + (cy - y0) * dy) / L2, 0, 1) if L2 else 0
    return np.hypot(cx - x0 - t * dx, cy - y0 - t * dy)


def near(xa, ya, xb, yb):
    return not (max(xa, xb) < X0 - 2 or min(xa, xb) > X1 + 2 or max(ya, yb) < Y0 - 2 or min(ya, yb) > Y1 + 2)


netobj = None
for t in b.Tracks():
    mine = short(t.GetNetname()) == NET
    if mine:
        netobj = t.GetNet()
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        if not near(p.x / M, p.y / M, p.x / M, p.y / M):
            continue
        d = segd(p.x / M, p.y / M, p.x / M, p.y / M)
        r = t.GetWidth(pcbnew.F_Cu) / M / 2
        for ly in ALL:
            if mine:
                own[ly] |= d <= r
            else:
                occ[ly] |= d < r + CL + TW / 2
        if not mine:
            vocc |= d < r + CL + VD / 2
    else:
        s, e = t.GetStart(), t.GetEnd()
        if not near(s.x / M, s.y / M, e.x / M, e.y / M):
            continue
        ly = b.GetLayerName(t.GetLayer())
        d = segd(s.x / M, s.y / M, e.x / M, e.y / M)
        w = t.GetWidth() / M / 2
        if mine:
            own[ly] |= d <= w
        else:
            occ[ly] |= d < w + CL + TW / 2
            vocc |= d < w + CL + VD / 2
for f in b.GetFootprints():
    for p in f.Pads():
        c = p.GetPosition()
        if not near(c.x / M, c.y / M, c.x / M, c.y / M):
            continue
        mine = short(p.GetNetname()) == NET
        if mine:
            netobj = p.GetNet()
        bb = p.GetBoundingBox()
        d = np.maximum(np.abs(cx - c.x / M) - bb.GetWidth() / M / 2, np.abs(cy - c.y / M) - bb.GetHeight() / M / 2)
        tht = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        for ly in ALL:
            if tht or ly == ('B.Cu' if f.IsFlipped() else 'F.Cu'):
                if mine:
                    own[ly] |= d <= 0
                else:
                    occ[ly] |= d < CL + TW / 2
        if not mine:
            vocc |= d < CL + VD / 2
L = len(LAYERS)
free = np.stack([~occ[ly] for ly in LAYERS])
goal = np.zeros((ny, nx), bool)
if SIDE == 'e':
    goal[:, -2:] = True
elif SIDE == 'w':
    goal[:, :2] = True
elif SIDE == 'n':
    goal[:2, :] = True
else:
    goal[-2:, :] = True
dist = np.full(free.shape, 1e9)
prev = {}
pq = []
for l, ly in enumerate(LAYERS):
    for j, i in zip(*np.where(own[ly] & free[l])):
        dist[l, j, i] = 0
        heapq.heappush(pq, (0.0, l, int(j), int(i), 0, 0))
end = None
MOV = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
while pq:
    d, l, j, i, pj, pi = heapq.heappop(pq)
    if d > dist[l, j, i]:
        continue
    if goal[j, i]:
        end = (l, j, i)
        break
    for dj, di in MOV:
        jj, ii = j + dj, i + di
        if 0 <= jj < ny and 0 <= ii < nx and free[l, jj, ii]:
            nd = d + (1.414 if dj and di else 1.0) + (0.6 if (dj, di) != (pj, pi) else 0)
            if nd < dist[l, jj, ii]:
                dist[l, jj, ii] = nd
                prev[(l, jj, ii)] = (l, j, i)
                heapq.heappush(pq, (nd, l, jj, ii, dj, di))
    if not vocc[j, i] and all(not own[a][j, i] or True for a in ALL):
        for l2 in range(L):
            if l2 != l and free[l2, j, i] and d + 40 < dist[l2, j, i]:
                dist[l2, j, i] = d + 40
                prev[(l2, j, i)] = (l, j, i)
                heapq.heappush(pq, (d + 40, l2, j, i, 0, 0))
if end is None:
    raise SystemExit('no escape found in this window')
path = [end]
while path[-1] in prev:
    path.append(prev[path[-1]])
path.reverse()
V = lambda i, j: pcbnew.VECTOR2I(int(round((X0 + i * G) * M)), int(round((Y0 + j * G) * M)))
runs, nvia = [], 0
cur = [path[0]]
for a, z in zip(path, path[1:]):
    if a[0] != z[0]:
        runs.append(cur)
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(V(a[2], a[1]))
        v.SetWidth(pcbnew.F_Cu, int(VD * M))
        v.SetDrill(int(VDR * M))
        v.SetNet(netobj)
        b.Add(v)
        nvia += 1
        cur = [z]
    else:
        cur.append(z)
runs.append(cur)
nseg = 0
for run in runs:
    k = 0
    while k < len(run) - 1:
        d0 = (run[k + 1][1] - run[k][1], run[k + 1][2] - run[k][2])
        m = k + 1
        while m < len(run) - 1 and (run[m + 1][1] - run[m][1], run[m + 1][2] - run[m][2]) == d0:
            m += 1
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(run[k][2], run[k][1]))
        t.SetEnd(V(run[m][2], run[m][1]))
        t.SetWidth(int(TW * M))
        t.SetLayer(b.GetLayerID(LAYERS[run[k][0]]))
        t.SetNet(netobj)
        b.Add(t)
        nseg += 1
        k = m
b.Save(PCB)
print('%s: escape laid, %d segments, %d vias, ends at %.2f,%.2f on %s' % (NET, nseg, nvia, X0 + end[2] * G, Y0 + end[1] * G, LAYERS[end[0]]))
