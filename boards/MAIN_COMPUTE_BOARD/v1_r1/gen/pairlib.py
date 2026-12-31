import math, heapq
import numpy as np
import pcbnew

# coupled pair router: a* on the pair centerline over one layer, then offset into two tracks
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


class Grid:
    def __init__(self, r, layer, box, own, half, step=0.1, clr=0.15, clr_in=0.09, inbox=None, slack=0.03):
        self.r, self.layer, self.step = r, layer, step
        self.x0, self.y0, self.x1, self.y1 = box
        self.nx = int(round((self.x1 - self.x0) / step)) + 1
        self.ny = int(round((self.y1 - self.y0) / step)) + 1
        xs = self.x0 + np.arange(self.nx) * step
        ys = self.y0 + np.arange(self.ny) * step
        self.xs, self.ys = xs, ys
        blk = np.zeros((self.ny, self.nx), bool)
        X, Y = np.meshgrid(xs, ys)
        if inbox:
            C = np.where((X > inbox[0]) & (X < inbox[2]) & (Y > inbox[1]) & (Y < inbox[3]), clr_in, clr)
        else:
            C = np.full(X.shape, clr)
        C = C + half + slack
        cmax = clr + half + slack

        def mark(ax, ay, bx, by, rad):
            m = rad + cmax
            i0 = max(0, int((min(ax, bx) - m - self.x0) / step)); i1 = min(self.nx, int((max(ax, bx) + m - self.x0) / step) + 2)
            j0 = max(0, int((min(ay, by) - m - self.y0) / step)); j1 = min(self.ny, int((max(ay, by) + m - self.y0) / step) + 2)
            if i0 >= i1 or j0 >= j1:
                return
            xx, yy = X[j0:j1, i0:i1], Y[j0:j1, i0:i1]
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            t = np.zeros(xx.shape) if l2 < 1e-12 else np.clip(((xx - ax) * dx + (yy - ay) * dy) / l2, 0, 1)
            d = np.hypot(xx - ax - t * dx, yy - ay - t * dy)
            blk[j0:j1, i0:i1] |= d < rad + C[j0:j1, i0:i1]

        def rect(a, b, c, d):
            m = cmax
            i0 = max(0, int((a - m - self.x0) / step)); i1 = min(self.nx, int((c + m - self.x0) / step) + 2)
            j0 = max(0, int((b - m - self.y0) / step)); j1 = min(self.ny, int((d + m - self.y0) / step) + 2)
            if i0 >= i1 or j0 >= j1:
                return
            xx, yy = X[j0:j1, i0:i1], Y[j0:j1, i0:i1]
            dd = np.hypot(np.maximum(np.maximum(a - xx, xx - c), 0), np.maximum(np.maximum(b - yy, yy - d), 0))
            blk[j0:j1, i0:i1] |= dd < C[j0:j1, i0:i1]

        for t in r.tr:
            if t[0] == layer and t[6] not in own:
                mark(t[1], t[2], t[3], t[4], t[5] / 2)
        for v in r.vi:
            if v[3] not in own:
                mark(v[0], v[1], v[0], v[1], v[2] / 2)
        for p in r.pd:
            if layer in p[5] and p[4] not in own:
                rect(p[0], p[1], p[2], p[3])
        lid = r.b.GetLayerID(layer)
        for z in r.b.Zones():
            if z.GetIsRuleArea() and z.IsOnLayer(lid) and z.GetDoNotAllowTracks():
                bb = z.GetBoundingBox()
                rect(pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
        # holes of pads on other layers (npth, th) are in r.pd already as all-layer pads
        e = r.b.GetBoardEdgesBoundingBox()
        ex0, ey0, ex1, ey1 = pcbnew.ToMM(e.GetX()), pcbnew.ToMM(e.GetY()), pcbnew.ToMM(e.GetRight()), pcbnew.ToMM(e.GetBottom())
        blk |= (X < ex0 + 0.5 + half) | (X > ex1 - 0.5 - half) | (Y < ey0 + 0.5 + half) | (Y > ey1 - 0.5 - half)
        self.blk = blk

    def cell(self, x, y):
        return int(round((x - self.x0) / self.step)), int(round((y - self.y0) / self.step))

    def astar(self, starts, goals, turn=1.5, minrun=4, maxpop=4000000):
        # starts: (x, y, dir) states; goals: set of (x, y, dir) states the centre line may end in
        nx, ny, blk = self.nx, self.ny, self.blk
        G = {}
        for gx, gy, gd in goals:
            i, j = self.cell(gx, gy)
            if not blk[j, i]: G[(i, j, gd)] = 1
        if not G:
            return None, 'all goals blocked'
        ci = sum(k[0] for k in G) / len(G); cj = sum(k[1] for k in G) / len(G)
        rad = max(math.hypot(k[0] - ci, k[1] - cj) for k in G) + 2
        S2 = math.sqrt(2)
        def h(i, j):
            dx, dy = abs(i - ci), abs(j - cj)
            return max(0.0, max(dx, dy) + (S2 - 1) * min(dx, dy) - rad)
        best = {}; prev = {}; pq = []
        for sx, sy, sd in starts:
            si, sj = self.cell(sx, sy)
            if blk[sj, si]:
                continue
            st = (si, sj, sd, 1)
            best[st] = 0.0; pq.append((h(si, sj), 0.0, st))
        if not pq:
            return None, 'all starts blocked'
        heapq.heapify(pq)
        pops = 0
        while pq:
            f, g, s = heapq.heappop(pq)
            if best.get(s, 1e18) < g - 1e-9:
                continue
            i, j, d, run = s
            if run >= minrun and (i, j, d) in G:
                pts = [(i, j)]
                while s in prev:
                    s = prev[s]; pts.append((s[0], s[1]))
                pts.reverse()
                return [(self.x0 + a * self.step, self.y0 + b * self.step) for a, b in pts], 'ok'
            pops += 1
            if pops > maxpop:
                return None, 'search limit'
            for dd in ((0, -1, 1) if run >= minrun else (0,)):
                nd = (d + dd) % 8
                a, b = i + DIRS[nd][0], j + DIRS[nd][1]
                if a < 0 or b < 0 or a >= nx or b >= ny or blk[b, a]:
                    continue
                ng = g + (S2 if nd % 2 else 1.0) + (turn / self.step * 0.1 if dd else 0.0)
                ns = (a, b, nd, min(minrun, run + 1) if dd == 0 else 1)
                if ng < best.get(ns, 1e18) - 1e-9:
                    best[ns] = ng; prev[ns] = s
                    heapq.heappush(pq, (ng + h(a, b), ng, ns))
        return None, 'no path'


def corners(pts):
    out = [pts[0]]
    for k in range(1, len(pts) - 1):
        a, b, c = pts[k - 1], pts[k], pts[k + 1]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-9:
            out.append(b)
    out.append(pts[-1])
    return out


def offset(pts, d):
    # left side for d > 0 when y grows downward and heading east: left is north
    res = []
    n = len(pts)
    def nrm(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        l = math.hypot(dx, dy)
        return (dy / l, -dx / l)
    for k in range(n):
        if k == 0:
            m = nrm(pts[0], pts[1]); res.append((pts[0][0] + m[0] * d, pts[0][1] + m[1] * d))
        elif k == n - 1:
            m = nrm(pts[-2], pts[-1]); res.append((pts[-1][0] + m[0] * d, pts[-1][1] + m[1] * d))
        else:
            m1, m2 = nrm(pts[k - 1], pts[k]), nrm(pts[k], pts[k + 1])
            q = 1 + m1[0] * m2[0] + m1[1] * m2[1]
            res.append((pts[k][0] + (m1[0] + m2[0]) * d / q, pts[k][1] + (m1[1] + m2[1]) * d / q))
    return [(round(x, 6), round(y, 6)) for x, y in res]


def length(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def link(v, p, d):
    # one straight leg (axis or diagonal) from v onto the line through p with direction d; returns the join point
    best = None
    for e in DIRS:
        den = e[0] * d[1] - e[1] * d[0]
        if abs(den) < 1e-9:
            continue
        # v + a e = p + t d
        a = ((p[0] - v[0]) * d[1] - (p[1] - v[1]) * d[0]) / den
        if a < 1e-6:
            continue
        q = (v[0] + a * e[0], v[1] + a * e[1])
        t = ((q[0] - p[0]) * d[0] + (q[1] - p[1]) * d[1]) / (d[0] * d[0] + d[1] * d[1])
        la = a * math.hypot(*e)
        if best is None or la < best[0]:
            best = (la, (round(q[0], 6), round(q[1], 6)), t)
    return best


def links(v, p, d):
    # all single-leg joins from v onto the line through p with direction d, shortest first
    res = []
    for e in DIRS:
        den = e[0] * d[1] - e[1] * d[0]
        if abs(den) < 1e-9:
            continue
        a = ((p[0] - v[0]) * d[1] - (p[1] - v[1]) * d[0]) / den
        if a < 1e-6:
            continue
        q = (v[0] + a * e[0], v[1] + a * e[1])
        t = ((q[0] - p[0]) * d[0] + (q[1] - p[1]) * d[1]) / (d[0] * d[0] + d[1] * d[1])
        res.append((a * math.hypot(*e), (round(q[0], 6), round(q[1], 6)), t))
    return sorted(res)
