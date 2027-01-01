import collections
import json
import math
import os
import re
import sys

import pcbnew

# hopfix.py <in> <out> <bans.json> <changes.json> [clearance mm]: remove two-via layer hops
# a hop is a short track between two vias of a signal net whose other tracks both sit on one other layer
# the hop is replaced by a direct 0/45/90 track on that layer when it clears everything, and both vias go
# ddr nets, coupled pairs and power nets are left alone
b = pcbnew.LoadBoard(sys.argv[1])
bans = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else []
CLR = float(sys.argv[5]) if len(sys.argv) > 5 else 0.14
MAXLEN = float(os.environ.get('HOP_MAX', '3.0'))
MM = 1e6
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
sh = lambda n: n.split('/')[-1]
names = {sh(n.GetNetname()) for n in b.GetNetInfo().NetsByName().values()}


def is_pair(n):
    for a, c in (('_P', '_N'), ('_N', '_P'), ('P', 'N'), ('N', 'P'), ('_DP', '_DM'), ('_DM', '_DP'), ('DP', 'DM'), ('DM', 'DP'), ('+', '-'), ('-', '+')):
        m = re.match(r'^(.*)' + re.escape(a) + r'(\d*)$', n)
        if m and m.group(1) + c + m.group(2) in names:
            return True
    return False


CU = [l for l in b.GetEnabledLayers().CuStack()]
obs = collections.defaultdict(list)
CELL = 2.0


def put(ly, x0, y0, x1, y1, r, net):
    for cx in range(int((min(x0, x1) - r - 1) // CELL), int((max(x0, x1) + r + 1) // CELL) + 1):
        for cy in range(int((min(y0, y1) - r - 1) // CELL), int((max(y0, y1) + r + 1) // CELL) + 1):
            obs[(ly, cx, cy)].append((x0, y0, x1, y1, r, net))


tr = collections.defaultdict(list)
vi = collections.defaultdict(dict)
for t in b.GetTracks():
    n = sh(t.GetNetname())
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition()
        vi[n][(p.x, p.y)] = t
        for ly in CU:
            put(ly, p.x / MM, p.y / MM, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, n)
    elif t.GetClass() == 'PCB_TRACK':
        tr[n].append(t)
        s, e = t.GetStart(), t.GetEnd()
        put(t.GetLayer(), s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM / 2, n)
padpts = collections.defaultdict(set)
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        w, h = bb.GetWidth() / MM, bb.GetHeight() / MM
        c = p.GetPosition()
        x, y = c.x / MM, c.y / MM
        r = min(w, h) / 2
        seg = (x - (w / 2 - r), y, x + (w / 2 - r), y) if w >= h else (x, y - (h / 2 - r), x, y + (h / 2 - r))
        tht = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        padpts[sh(p.GetNetname())].add((c.x, c.y))
        for ly in (CU if tht else [pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu]):
            put(ly, seg[0], seg[1], seg[2], seg[3], r * 1.12, sh(p.GetNetname()))
zones = collections.defaultdict(list)
for i in range(len(b.Zones())):
    z = b.Zones()[i]
    if z.GetIsRuleArea() and not z.GetDoNotAllowTracks():
        continue
    if not z.GetIsRuleArea() and (z.GetNetname() in ('GND', '') or z.GetTeardropAreaType() != 0):
        continue
    for ly in z.GetLayerSet().CuStack():
        zones[ly].append(z)


def sdist(ax, ay, bx, by, o):
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.04))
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
    seen = set()
    for cx in range(int(min(ax, bx) // CELL), int(max(ax, bx) // CELL) + 1):
        for cy in range(int(min(ay, by) // CELL), int(max(ay, by) // CELL) + 1):
            for o in obs.get((ly, cx, cy), ()):
                if o[5] == net or id(o) in seen:
                    continue
                seen.add(id(o))
                if sdist(ax, ay, bx, by, o) < w / 2 + o[4] + CLR:
                    return False
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.2))
    for z in zones.get(ly, ()):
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
    ex, ey = dx - sx * d, dy - sy * d
    for f in (0.5, 0.25, 0.75):
        m = (p[0] + ex * f, p[1] + ey * f)
        yield [p, m, (m[0] + sx * d, m[1] + sy * d), q]


changes = []
why = collections.Counter()
for n, segs in tr.items():
    if POWER.match(n) or n.startswith('DDR_') or is_pair(n) or len(vi[n]) < 2:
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
            # walk the run on layer L from v1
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
            M = next(iter(o1))
            p, q = (v1[0] / MM, v1[1] / MM), (v2[0] / MM, v2[1] / MM)
            if any(math.hypot(x - bx, y - by) < 1.0 for x, y in (p, q) for bx, by in bans):
                why['banned'] += 1
                continue
            w = max(t.GetWidth() for pt in (v1, v2) for t in ends[pt] if t.GetLayer() == M)
            wmin = min(t.GetWidth() for pt in (v1, v2) for t in ends[pt] if t.GetLayer() == M)
            if w != wmin:
                why['widths differ'] += 1
                continue
            path = None
            for opt in options(p, q):
                if all(clear(a[0], a[1], z[0], z[1], M, w / MM, n) for a, z in zip(opt, opt[1:]) if a != z):
                    path = opt
                    break
            if path is None:
                why['blocked'] += 1
                continue
            net = run[0].GetNet()
            for t in run:
                b.Remove(t)
                tr[n].remove(t)
            for pt in (v1, v2):
                b.Remove(vi[n][pt])
                gone.add(pt)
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
                put(M, a[0], a[1], z[0], z[1], w / MM / 2, n)
            changes.append((n, b.GetLayerName(L), b.GetLayerName(M), p, q, round(tot, 3)))
            break
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(changes, open(sys.argv[4], 'w'))
print('HOP removed', len(changes), [c[0] for c in changes], 'not done', dict(why))
