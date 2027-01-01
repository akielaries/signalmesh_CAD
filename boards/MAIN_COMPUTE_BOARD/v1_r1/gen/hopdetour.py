import collections
import heapq
import json
import math
import os
import re
import sys

import numpy as np
import pcbnew

# hopdetour.py <in> <out> <bans.json> <changes.json> [clearance mm]: remove two-via layer hops by a short
# detour on the layer the rest of the net uses (grid search, 0/45/90, turns of 45 degrees only)
# a hop is a short track between two vias of a signal net whose other tracks both sit on one other layer
# env HOP_MAX: longest hop track, HOP_EXTRA: how much longer than the straight line the detour may be,
# HOP_ONLY: comma list of nets; ddr nets, coupled pairs and power nets are left alone
# HOP_MERGE=1: where no detour exists, carry the hop layer on to the next via of the net instead, which
# removes one via and the short piece on the other layer
b = pcbnew.LoadBoard(sys.argv[1])
bans = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else []
CLR = float(sys.argv[5]) if len(sys.argv) > 5 else 0.14
MAXLEN = float(os.environ.get('HOP_MAX', '4.0'))
EXTRA = float(os.environ.get('HOP_EXTRA', '3.0'))
ONLY = set(os.environ['HOP_ONLY'].split(',')) if os.environ.get('HOP_ONLY') else None
SKIP = set(os.environ.get('HOP_SKIP', '').split(','))
MERGE_MAX = float(os.environ.get('HOP_MERGE_MAX', '8'))
# a detour much longer than the straight line looks worse than the hop it replaces
RATIO = float(os.environ.get('HOP_RATIO', '1.3'))
MM = 1e6
P = 0.025
MARG = float(os.environ.get('HOP_MARG', '2.5'))
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
sh = lambda n: n.split('/')[-1]
names = {sh(n.GetNetname()) for n in b.GetNetInfo().NetsByName().values()}


def is_pair(n):
    for a, c in (('_P', '_N'), ('_N', '_P'), ('P', 'N'), ('N', 'P'), ('_DP', '_DM'), ('_DM', '_DP'), ('DP', 'DM'), ('DM', 'DP'), ('+', '-'), ('-', '+'), ('H', 'L'), ('L', 'H')):
        m = re.match(r'^(.*)' + re.escape(a) + r'(\d*)$', n)
        if m and m.group(1) + c + m.group(2) in names:
            return True
    return False


CU = [l for l in b.GetEnabledLayers().CuStack()]
TR = []
VI = []
tr = collections.defaultdict(list)
vi = collections.defaultdict(dict)
for t in b.GetTracks():
    n = sh(t.GetNetname())
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition()
        vi[n][(p.x, p.y)] = t
        VI.append((n, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2))
    elif t.GetClass() == 'PCB_TRACK':
        tr[n].append(t)
        TR.append([n, t.GetLayer(), t.GetStart().x / MM, t.GetStart().y / MM, t.GetEnd().x / MM, t.GetEnd().y / MM, t.GetWidth() / MM / 2, id(t)])
PADS = []
padpts = collections.defaultdict(set)
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        c = p.GetPosition()
        tht = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        padpts[sh(p.GetNetname())].add((c.x, c.y))
        lays = set(CU) if tht else {pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu}
        PADS.append((sh(p.GetNetname()), lays, bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM))
ZN = collections.defaultdict(list)
for i in range(len(b.Zones())):
    z = b.Zones()[i]
    if z.GetIsRuleArea() and not z.GetDoNotAllowTracks():
        continue
    if not z.GetIsRuleArea() and (z.GetNetname() in ('GND', '') or z.GetTeardropAreaType() != 0):
        continue
    bb = z.GetBoundingBox()
    for ly in z.GetLayerSet().CuStack():
        ZN[ly].append((z, bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM, sh(z.GetNetname())))
edge = b.GetBoardEdgesBoundingBox()
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


def route(n, M, p, q, w, skip_ids):
    # grid through p; q is reached at its nearest node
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
    R = w / 2 + CLR

    def seg(ax, ay, bx, by, r):
        if max(ax, bx) + r < x0 or min(ax, bx) - r > x1 or max(ay, by) + r < y0 or min(ay, by) - r > y1:
            return
        a0 = max(0, int((min(ax, bx) - r - cx[0]) / P))
        a1 = min(NX, int((max(ax, bx) + r - cx[0]) / P) + 2)
        c0 = max(0, int((min(ay, by) - r - cy[0]) / P))
        c1 = min(NY, int((max(ay, by) + r - cy[0]) / P) + 2)
        if a0 >= a1 or c0 >= c1:
            return
        sx, sy = gx[a0:a1, c0:c1], gy[a0:a1, c0:c1]
        dx, dy = bx - ax, by - ay
        d2 = dx * dx + dy * dy
        t = np.zeros_like(sx) if d2 == 0 else np.clip(((sx - ax) * dx + (sy - ay) * dy) / d2, 0, 1)
        blk[a0:a1, c0:c1] |= np.hypot(sx - ax - t * dx, sy - ay - t * dy) < r

    for s in TR:
        if s[1] != M or s[7] in skip_ids:
            continue
        if s[0] != n:
            seg(s[2], s[3], s[4], s[5], s[6] + R)
            continue
        # own copper is kept off too so the detour cannot close a loop; the tracks that arrive at the two
        # vias are pulled back a little so the detour can leave the via
        ax, ay, bx, by = s[2:6]
        ln = math.hypot(bx - ax, by - ay)
        for e in (p, q):
            if math.hypot(ax - e[0], ay - e[1]) < 1e-4 and ln > 0:
                k = min(1.0, 0.45 / ln)
                ax, ay = ax + (bx - ax) * k, ay + (by - ay) * k
            elif math.hypot(bx - e[0], by - e[1]) < 1e-4 and ln > 0:
                k = min(1.0, 0.45 / ln)
                bx, by = bx + (ax - bx) * k, by + (ay - by) * k
        if math.hypot(bx - ax, by - ay) > 1e-6:
            seg(ax, ay, bx, by, s[6] + w / 2 + 0.02)
    for v in VI:
        if (v[1], v[2]) in (p, q):
            continue
        seg(v[1], v[2], v[1], v[2], v[3] + (R if v[0] != n else w / 2 + 0.02))
    for pn, lays, l, t_, r_, bt in PADS:
        if M not in lays or pn == n:
            continue
        if r_ + R < x0 or l - R > x1 or bt + R < y0 or t_ - R > y1:
            continue
        ddx = np.maximum(np.maximum(l - gx, gx - r_), 0)
        ddy = np.maximum(np.maximum(t_ - gy, gy - bt), 0)
        blk |= np.hypot(ddx, ddy) < R
    for z, l, t_, r_, bt, zn in ZN.get(M, ()):
        if zn == n or r_ < x0 or l > x1 or bt < y0 or t_ > y1:
            continue
        o = z.Outline()
        for i in range(0, NX, 4):
            for j in range(0, NY, 4):
                if o.Contains(pcbnew.VECTOR2I(int(cx[i] * MM), int(cy[j] * MM))):
                    blk[max(0, i - 8):i + 9, max(0, j - 8):j + 9] = True
    blk |= (gx < edge.GetLeft() / MM + 0.5) | (gx > edge.GetRight() / MM - 0.5) | (gy < edge.GetTop() / MM + 0.5) | (gy > edge.GetBottom() / MM - 0.5)
    si, sj = -i0, -j0
    ti, tj = int(round((q[0] - cx[0]) / P)), int(round((q[1] - cy[0]) / P))
    # a via that is off the grid is reached by a last stub shorter than the grid pitch, hidden in its pad
    offgrid = math.hypot(cx[ti] - q[0], cy[tj] - q[1]) > 0.0005
    # the via pads themselves are free ground
    for ci, cj in ((si, sj), (ti, tj)):
        k = int(0.3 / P)
        sub = blk[max(0, ci - k):ci + k + 1, max(0, cj - k):cj + k + 1]
        ii, jj = np.meshgrid(np.arange(max(0, ci - k), max(0, ci - k) + sub.shape[0]), np.arange(max(0, cj - k), max(0, cj - k) + sub.shape[1]), indexing='ij')
        sub[np.hypot(ii - ci, jj - cj) * P < 0.12] = False
    direct = math.hypot(q[0] - p[0], q[1] - p[1])
    limit = direct + EXTRA
    TURN = 0.25
    best = {}
    pq = [(0.0, 0.0, si, sj, -1)]
    prev = {}
    goal = None
    while pq:
        f, g, i, j, d = heapq.heappop(pq)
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
            if ng + math.hypot(a - ti, c - tj) * P > limit + 8 * TURN:
                continue
            if ng < best.get((a, c, nd), 1e9):
                best[(a, c, nd)] = ng
                prev[(a, c, nd)] = (i, j, d)
                heapq.heappush(pq, (ng + math.hypot(a - ti, c - tj) * P, ng, a, c, nd))
    if goal is None:
        return None, 'no path'
    pts = []
    k = goal
    while k in prev:
        pts.append(k)
        k = prev[k]
    pts.append(k)
    pts.reverse()
    out = [(float(cx[pts[0][0]]), float(cy[pts[0][1]]))]
    for a, c_ in zip(pts[1:], pts[2:] + [None]):
        if c_ is None or c_[2] != a[2]:
            out.append((float(cx[a[0]]), float(cy[a[1]])))
    out[0] = p
    if offgrid:
        out.append(q)
    else:
        out[-1] = q
    # tidy: replace any stretch by one straight plus one diagonal when that is free (checked on the grid
    # eroded by one cell; the real drc is the judge)
    er = blk.copy()
    for di, dj in DIRS:
        er[1:-1, 1:-1] &= blk[1 + di:NX - 1 + di, 1 + dj:NY - 1 + dj]

    def free(a, z):
        k = max(2, int(math.hypot(z[0] - a[0], z[1] - a[1]) / (P / 2)))
        for u in range(k + 1):
            x, y = a[0] + (z[0] - a[0]) * u / k, a[1] + (z[1] - a[1]) * u / k
            i, j = int(round((x - cx[0]) / P)), int(round((y - cy[0]) / P))
            if not (0 <= i < NX and 0 <= j < NY) or er[i, j]:
                return False
        return True

    def opts(a, z):
        dx, dy = z[0] - a[0], z[1] - a[1]
        d = min(abs(dx), abs(dy))
        sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
        yield [a, (a[0] + sx * d, a[1] + sy * d), z]
        yield [a, (z[0] - sx * d, z[1] - sy * d), z]

    res, i = [out[0]], 0
    while i < len(out) - 1:
        hit = False
        for j in range(len(out) - 1, i + 1, -1):
            for o in opts(out[i], out[j]):
                o = [o[0]] + [pt for k, pt in enumerate(o[1:]) if math.hypot(pt[0] - o[k][0], pt[1] - o[k][1]) > 1e-6]
                if all(free(a, z) for a, z in zip(o, o[1:])):
                    res += o[1:]
                    i, hit = j, True
                    break
            if hit:
                break
        if not hit:
            res.append(out[i + 1])
            i += 1
    out = res
    L = sum(math.hypot(z[0] - a[0], z[1] - a[1]) for a, z in zip(out, out[1:]))
    if L > limit or L > RATIO * direct + 0.3:
        return None, 'too long'
    return out, L


changes = []
why = collections.defaultdict(list)
for n, segs in tr.items():
    if POWER.match(n) or n.startswith('DDR_') or is_pair(n) or len(vi[n]) < 2 or n in SKIP or (ONLY and n not in ONLY):
        continue
    ends = collections.defaultdict(list)
    for t in segs:
        ends[(t.GetStart().x, t.GetStart().y)].append(t)
        ends[(t.GetEnd().x, t.GetEnd().y)].append(t)
    gone = set()
    for v1 in list(vi[n]):
        if v1 in gone or v1 in padpts[n]:
            continue
        for L in {t.GetLayer() for t in ends[v1]}:
            start = [t for t in ends[v1] if t.GetLayer() == L]
            if len(start) != 1:
                continue
            run, cur, t, tot = [], v1, start[0], 0.0
            ok = True
            while True:
                run.append(t)
                nxt = (t.GetEnd().x, t.GetEnd().y) if (t.GetStart().x, t.GetStart().y) == cur else (t.GetStart().x, t.GetStart().y)
                tot += math.hypot(nxt[0] - cur[0], nxt[1] - cur[1]) / MM
                cur = nxt
                if cur in vi[n] or tot > MAXLEN:
                    break
                more = [u for u in ends[cur] if u is not t and u.GetLayer() == L]
                if len(more) != 1 or cur in padpts[n] or any(u.GetLayer() != L for u in ends[cur]):
                    ok = False
                    break
                t = more[0]
            v2 = cur
            if not ok or tot > MAXLEN or v2 not in vi[n] or v2 == v1 or v2 in gone or v2 in padpts[n]:
                continue
            o1 = {t.GetLayer() for t in ends[v1]} - {L}
            o2 = {t.GetLayer() for t in ends[v2]} - {L}
            if len(o1) != 1 or o1 != o2 or len([t for t in ends[v2] if t.GetLayer() == L]) != 1:
                continue
            if (v2, v1) in why['seen']:
                continue
            why['seen'].append((v1, v2))
            M = next(iter(o1))
            p, q = (v1[0] / MM, v1[1] / MM), (v2[0] / MM, v2[1] / MM)
            if any(math.hypot(x - bx, y - by) < 1.0 for x, y in (p, q) for bx, by in bans):
                why['banned'].append(n)
                continue
            mt = [t for pt in (v1, v2) for t in ends[pt] if t.GetLayer() == M]
            w = min(t.GetWidth() for t in mt)
            if w != max(t.GetWidth() for t in mt) and not os.environ.get('HOP_ANYW'):
                why['widths differ'].append(n)
                continue
            path, info = route(n, M, p, q, w / MM, set())
            if path is None and os.environ.get('HOP_MERGE'):
                done = False
                hw = run[0].GetWidth()
                for e, o in ((v2, v1), (v1, v2)):
                    # walk the other-layer run from hop via e to the next via
                    t = [u for u in ends[e] if u.GetLayer() == M][0]
                    mrun, cur, mt_ = [], e, 0.0
                    good = True
                    while True:
                        mrun.append(t)
                        nxt = (t.GetEnd().x, t.GetEnd().y) if (t.GetStart().x, t.GetStart().y) == cur else (t.GetStart().x, t.GetStart().y)
                        mt_ += math.hypot(nxt[0] - cur[0], nxt[1] - cur[1]) / MM
                        cur = nxt
                        if cur in vi[n]:
                            break
                        more = [u for u in ends[cur] if u is not t and u.GetLayer() == M]
                        if len(more) != 1 or cur in padpts[n] or mt_ > MERGE_MAX or any(u.GetLayer() != M for u in ends[cur]):
                            good = False
                            break
                        t = more[0]
                    if not good or cur in gone or cur in padpts[n] or cur in (v1, v2) or mt_ > MERGE_MAX:
                        continue
                    N = cur
                    if any(u.GetLayer() == L for u in ends[N]):
                        continue
                    pe, pn = (e[0] / MM, e[1] / MM), (N[0] / MM, N[1] / MM)
                    if any(math.hypot(x - bx, y - by) < 1.0 for x, y in (pe, pn) for bx, by in bans):
                        continue
                    path, info = route(n, L, pe, pn, hw / MM, set())
                    if path is None:
                        continue
                    net = run[0].GetNet()
                    for t in mrun:
                        b.Remove(t)
                        tr[n].remove(t)
                        for s_ in TR:
                            if s_[7] == id(t):
                                s_[1] = -1
                        for k_ in ends:
                            if t in ends[k_]:
                                ends[k_].remove(t)
                    b.Remove(vi[n][e])
                    gone.add(e)
                    VI[:] = [v for v in VI if not (v[0] == n and (v[1], v[2]) == pe)]
                    for a, z in zip(path, path[1:]):
                        ia = (int(round(a[0] * MM)), int(round(a[1] * MM)))
                        iz = (int(round(z[0] * MM)), int(round(z[1] * MM)))
                        if ia == iz:
                            continue
                        s_ = pcbnew.PCB_TRACK(b)
                        s_.SetStart(pcbnew.VECTOR2I(*ia))
                        s_.SetEnd(pcbnew.VECTOR2I(*iz))
                        s_.SetWidth(hw)
                        s_.SetLayer(L)
                        s_.SetNet(net)
                        b.Add(s_)
                        TR.append([n, L, a[0], a[1], z[0], z[1], hw / MM / 2, id(s_)])
                    changes.append((n + ' (merged)', b.GetLayerName(M), b.GetLayerName(L), pe, pn, round(mt_, 3), round(info, 3), path))
                    done = True
                    break
                if done:
                    break
                why['no detour, no merge'].append(n)
                continue
            if path is None:
                why[info].append(n)
                continue
            net = run[0].GetNet()
            for t in run:
                b.Remove(t)
                tr[n].remove(t)
                for s in TR:
                    if s[7] == id(t):
                        s[1] = -1
            for pt in (v1, v2):
                b.Remove(vi[n][pt])
                gone.add(pt)
            VI[:] = [v for v in VI if not (v[0] == n and (v[1], v[2]) in (p, q))]
            for a, z in zip(path, path[1:]):
                ia = (int(round(a[0] * MM)), int(round(a[1] * MM)))
                iz = (int(round(z[0] * MM)), int(round(z[1] * MM)))
                if ia == iz:
                    continue
                s = pcbnew.PCB_TRACK(b)
                s.SetStart(pcbnew.VECTOR2I(*ia))
                s.SetEnd(pcbnew.VECTOR2I(*iz))
                s.SetWidth(w)
                s.SetLayer(M)
                s.SetNet(net)
                b.Add(s)
                TR.append([n, M, a[0], a[1], z[0], z[1], w / MM / 2, id(s)])
            changes.append((n, b.GetLayerName(L), b.GetLayerName(M), p, q, round(tot, 3), round(info, 3), path))
            break
why.pop('seen', None)
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(changes, open(sys.argv[4], 'w'))
print('HOPDETOUR removed', len(changes), [(c[0], c[5], c[6]) for c in changes], 'not done', dict(why))
