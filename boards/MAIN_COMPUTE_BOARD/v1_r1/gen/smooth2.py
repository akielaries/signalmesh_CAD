import collections
import math
import os
import sys

import pcbnew

# straighten jagged autorouted tracks: along each unbranched run of a net (same layer, same width) replace
# stair-steps by the longest straight + 45 degree shortcut that still clears every other net's copper, the
# non-ground pours and the keep-outs on that layer. vias, pads, junctions and width changes stay where they are.
# usage: smooth.py <board> <clearance mm> <net> ...
PCB, CLR = sys.argv[1], float(sys.argv[2])
NETS = set(sys.argv[3:])
# plane layers where pours refill around tracks, so they are not obstacles (env SMOOTH_NOZONE, space separated)
NOZONE = set(os.environ.get('SMOOTH_NOZONE', '').split())
MM = 1e6
b = pcbnew.LoadBoard(PCB)
short = lambda n: n.split('/')[-1]
obs = collections.defaultdict(list)          # (layer, cell) -> (x0, y0, x1, y1, r, net)
CELL = 2.0


def put(ly, x0, y0, x1, y1, r, net):
    for cx in range(int((min(x0, x1) - r - 1) // CELL), int((max(x0, x1) + r + 1) // CELL) + 1):
        for cy in range(int((min(y0, y1) - r - 1) // CELL), int((max(y0, y1) + r + 1) // CELL) + 1):
            obs[(ly, cx, cy)].append((x0, y0, x1, y1, r, net))


CU = [l for l in b.GetEnabledLayers().CuStack()]
# everything needed from tracks and pads is read up front: pcbnew hands back untyped points once zones are touched
TR = [(t, (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetWidth(), t.GetLayer(), t.GetNetname())
      for t in b.Tracks() if t.GetClass() != 'PCB_VIA' and short(t.GetNetname()) in NETS]
FIX = collections.defaultdict(set)
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA' and short(t.GetNetname()) in NETS:
        FIX[t.GetNetname()].add((t.GetPosition().x, t.GetPosition().y))
for f in b.GetFootprints():
    for p in f.Pads():
        if short(p.GetNetname()) in NETS:
            FIX[p.GetNetname()].add((p.GetPosition().x, p.GetPosition().y))
for t in b.Tracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        for ly in CU:
            put(ly, p.x / MM, p.y / MM, p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / MM / 2, t.GetNetname())
    else:
        s, e = t.GetStart(), t.GetEnd()
        put(t.GetLayer(), s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM / 2, t.GetNetname())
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
            put(ly, seg[0], seg[1], seg[2], seg[3], r * 1.12, p.GetNetname())
# attach points per net: via centres (any layer), pad centres, track ends (their layer)
ATT = collections.defaultdict(list)
for t in b.Tracks():
    n = t.GetNetname()
    if short(n) not in NETS: continue
    if t.GetClass() == 'PCB_VIA':
        ATT[n].append((t.GetPosition().x, t.GetPosition().y, None, 0, t.GetWidth(pcbnew.F_Cu) / MM / 2))
    else:
        pass
for r_ in TR:
    ATT[r_[5]].append((r_[1][0], r_[1][1], r_[4], id(r_), 0.0)); ATT[r_[5]].append((r_[2][0], r_[2][1], r_[4], id(r_), 0.0))
for f in b.GetFootprints():
    for p in f.Pads():
        if short(p.GetNetname()) in NETS:
            bb = p.GetBoundingBox(); ATT[p.GetNetname()].append((p.GetPosition().x, p.GetPosition().y, None, 0, min(bb.GetWidth(), bb.GetHeight()) / MM / 2))
zones = collections.defaultdict(list)
for i in range(len(b.Zones())):
    z = b.Zones()[i]
    if z.GetIsRuleArea() and not z.GetDoNotAllowTracks():
        continue
    if not z.GetIsRuleArea() and z.GetNetname() in ('GND', ''):
        continue
    for ly in z.GetLayerSet().CuStack():
        if not z.GetIsRuleArea() and b.GetLayerName(ly) in NOZONE:
            continue
        zones[ly].append(z)
e = b.GetBoardEdgesBoundingBox()


def sdist(ax, ay, bx, by, o):
    # distance between segment a-b and obstacle segment, sampled along a-b (tracks here are short)
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.05))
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
    if min(ax, bx) < e.GetLeft() / MM + 0.5 or max(ax, bx) > e.GetRight() / MM - 0.5 or min(ay, by) < e.GetTop() / MM + 0.5 or max(ay, by) > e.GetBottom() / MM - 0.5:
        return False
    seen = set()
    for cx in range(int(min(ax, bx) // CELL), int(max(ax, bx) // CELL) + 1):
        for cy in range(int(min(ay, by) // CELL), int(max(ay, by) // CELL) + 1):
            for o in obs.get((ly, cx, cy), ()):
                if o[5] == net or id(o) in seen:
                    continue
                seen.add(id(o))
                if sdist(ax, ay, bx, by, o) < w / 2 + o[4] + CLR:
                    return False
    n = max(2, int(math.hypot(bx - ax, by - ay) / 0.25))
    for z in zones.get(ly, ()):
        if z.GetNetname() == net and not z.GetIsRuleArea():
            continue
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
    # straight, diagonal, straight: the diagonal placed part way along the longer axis
    ex, ey = dx - sx * d, dy - sy * d
    for f in (0.5, 0.25, 0.75):
        m = (p[0] + ex * f, p[1] + ey * f)
        yield [p, m, (m[0] + sx * d, m[1] + sy * d), q]


total_before = total_after = 0
# env SMOOTH_BANS: json list of [x, y] points, runs passing within 1 mm are left alone
# env SMOOTH_KEEP: json dump (dumpk.py rows) of copper that must not be touched
import json
BANS = json.load(open(os.environ['SMOOTH_BANS'])) if os.environ.get('SMOOTH_BANS') else []
KEEP = collections.defaultdict(list)
if os.environ.get('SMOOTH_KEEP'):
    for k in json.load(open(os.environ['SMOOTH_KEEP'])):
        if k[0] == 'PCB_TRACK':
            KEEP[k[2]].append(((k[3] + k[5]) / 2 / MM, (k[4] + k[6]) / 2 / MM))
changed = []
for net in sorted({r[5] for r in TR}):
    for ly in CU:
        segs = [r for r in TR if r[5] == net and r[4] == ly]
        if len(segs) < 3:
            continue
        adj = collections.defaultdict(list)
        for r in segs:
            adj[r[1]].append(r)
            adj[r[2]].append(r)
        fixed = set(FIX[net])
        for k, ts in adj.items():
            if len(ts) != 2 or ts[0][3] != ts[1][3]:
                fixed.add(k)
        used = set()
        for start in [k for k in adj if k in fixed]:
            for t0 in adj[start]:
                if id(t0) in used:
                    continue
                chain, pts, cur, t = [t0], [start], start, t0
                while True:
                    used.add(id(t))
                    nxt = t[2] if t[1] == cur else t[1]
                    pts.append(nxt)
                    cur = nxt
                    if cur in fixed:
                        break
                    t = [u for u in adj[cur] if u is not t][0]
                    chain.append(t)
                if len(pts) < 4:
                    continue
                # something of this net joins the run along its body (t-junction, via on the track): leave it
                ends = (pts[0], pts[-1]); inner = set(pts[1:-1]); mine = {id(u) for u in chain}; tee = False
                for a_, z_ in zip(pts, pts[1:]):
                    for q in ATT[net]:
                        if q[2] is not None and q[2] != ly: continue
                        if q[3] in mine: continue
                        qq = (q[0], q[1])
                        if qq in ends: continue
                        if sdist(q[0] / MM, q[1] / MM, q[0] / MM, q[1] / MM, (a_[0] / MM, a_[1] / MM, z_[0] / MM, z_[1] / MM)) < chain[0][3] / MM / 2 + q[4]:
                            tee = True; break
                    if tee: break
                if tee:
                    continue
                w = chain[0][3] / MM
                P = [(x / MM, y / MM) for x, y in pts]
                if any(math.hypot(x - bx, y - by) < 1.0 for x, y in P for bx, by in BANS):
                    continue
                if any(math.hypot((a[0] + z[0]) / 2 - kx, (a[1] + z[1]) / 2 - ky) < 0.05 for a, z in zip(P, P[1:]) for kx, ky in KEEP[ly]):
                    continue
                out, i = [P[0]], 0
                while i < len(P) - 1:
                    done = False
                    for j in range(len(P) - 1, i + 1, -1):
                        for opt in options(P[i], P[j]):
                            if all(clear(a[0], a[1], z[0], z[1], ly, w, net) for a, z in zip(opt, opt[1:]) if a != z):
                                out += [p for p in opt[1:] if p != out[-1]]
                                i, done = j, True
                                break
                        if done:
                            break
                    if not done:
                        out.append(P[i + 1])
                        i += 1
                if len(out) >= len(P):
                    continue
                changed.append([short(net), b.GetLayerName(ly), P, out])
                total_before += len(P) - 1
                total_after += len(out) - 1
                for t in chain:
                    b.Remove(t[0])
                for a, z in zip(out, out[1:]):
                    if (int(round(a[0] * MM)), int(round(a[1] * MM))) == (int(round(z[0] * MM)), int(round(z[1] * MM))): continue
                    n_ = pcbnew.PCB_TRACK(b)
                    n_.SetStart(pcbnew.VECTOR2I(int(round(a[0] * MM)), int(round(a[1] * MM))))
                    n_.SetEnd(pcbnew.VECTOR2I(int(round(z[0] * MM)), int(round(z[1] * MM))))
                    n_.SetWidth(chain[0][3])
                    n_.SetLayer(ly)
                    n_.SetNet(chain[0][0].GetNet())
                    b.Add(n_)
                    put(ly, a[0], a[1], z[0], z[1], w / 2, net)
b.Save(PCB)
if os.environ.get('SMOOTH_LOG'):
    json.dump(changed, open(os.environ['SMOOTH_LOG'], 'w'))
print('smoothed runs: %d segments -> %d' % (total_before, total_after))
