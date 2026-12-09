import math
import sys

import pcbnew

# regular power / ground fanout under the fpga core, for a neat decoupling array: every VCCINT / VCCAUX /
# GND ball inside BOX gets its dogbone via moved to the same diagonal offset (the direction that frees the
# most balls), so power and ground vias form a regular checkerboard. a ball keeps its current via if the new
# spot would touch any other net's copper on any layer, or if anything besides its own stub uses the old
# via. only those dogbones change. usage: corefan.py <board (10.0 format)>   (edits the file in place)
PCB = sys.argv[1]
MM = 1e6
BOX = (116.3, 87.3, 124.7, 97.7)
NETS = {'+1V0', '+1V8', 'GND'}
GAP = 0.10
b = pcbnew.LoadBoard(PCB)
u = b.FindFootprintByReference('U100')
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
ts = b.Tracks()
items = [ts[i] for i in range(len(ts))]
vias = [t for t in items if t.GetClass() == 'PCB_VIA']
segs = [t for t in items if t.GetClass() == 'PCB_TRACK']
P = lambda q: (q.x / MM, q.y / MM)


def seg_dist(p, a, z):
    dx, dy = z[0] - a[0], z[1] - a[1]
    L2 = dx * dx + dy * dy
    k = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - k * dx, p[1] - a[1] - k * dy)


balls = []
for p in u.Pads():
    n = p.GetNetname()
    x, y = P(p.GetPosition())
    if n in NETS and BOX[0] < x < BOX[2] and BOX[1] < y < BOX[3]:
        own = [v for v in vias if v.GetNetname() == n and math.hypot(P(v.GetPosition())[0] - x, P(v.GetPosition())[1] - y) < 0.95]
        v = min(own, key=lambda v: math.hypot(P(v.GetPosition())[0] - x, P(v.GetPosition())[1] - y)) if own else None
        stub = [s for s in segs if v is not None and s.GetNetname() == n and s.GetLayer() == pcbnew.F_Cu and
                (p.GetBoundingBox().Contains(s.GetStart()) or p.GetBoundingBox().Contains(s.GetEnd()))]
        balls.append((p, n, x, y, v, stub))
import os
REBUILD = os.environ.get('REBUILD') == '1'
orig_via = {id(bb[0]): (P(bb[4].GetPosition()) if bb[4] is not None else None) for bb in balls}
if REBUILD:
    inb = lambda q: BOX[0] - 0.6 < q[0] < BOX[2] + 0.6 and BOX[1] - 0.6 < q[1] < BOX[3] + 0.6
    kill = [s for s in segs if s.GetNetname() in NETS and inb(P(s.GetStart())) and inb(P(s.GetEnd()))]
    kv = [v for v in vias if v.GetNetname() in NETS and inb(P(v.GetPosition()))]
    # a via also used by a track that leaves the box is kept (it joins the core to the outside)
    keepv = set()
    for v in kv:
        vp = P(v.GetPosition())
        for s in segs:
            if s.GetNetname() == v.GetNetname() and s not in kill and (math.hypot(P(s.GetStart())[0] - vp[0], P(s.GetStart())[1] - vp[1]) < 0.02 or math.hypot(P(s.GetEnd())[0] - vp[0], P(s.GetEnd())[1] - vp[1]) < 0.02):
                keepv.add(id(v))
    kv = [v for v in kv if id(v) not in keepv]
    print('rebuild: clearing %d core power/gnd tracks and %d vias (kept %d vias that join the outside)' % (len(kill), len(kv), len(keepv)))
    for q in kill + kv:
        b.Remove(q)
    GRAVE0 = kill + kv
    vias = [v for v in vias if v not in kv]
    segs = [s for s in segs if s not in kill]
    balls = [(p, n, x, y, None, []) for p, n, x, y, v, stub in balls]
movable = []
for p, n, x, y, v, stub in balls:
    if v is None:
        if REBUILD:
            movable.append((p, n, x, y, None, []))
        continue
    vp = P(v.GetPosition())
    users = [s for s in segs if s.GetNetname() == n and s not in stub and
             (math.hypot(P(s.GetStart())[0] - vp[0], P(s.GetStart())[1] - vp[1]) < 0.02 or math.hypot(P(s.GetEnd())[0] - vp[0], P(s.GetEnd())[1] - vp[1]) < 0.02)]
    if not users:
        movable.append((p, n, x, y, v, stub))
moving_vias = {id(m[4]) for m in movable}
moving_stubs = {id(s) for m in movable for s in m[5]}
fixed_vias = [(P(v.GetPosition()), v.Cast().GetWidth(pcbnew.F_Cu) / 2 / MM, v.GetNetname()) for v in vias if id(v) not in moving_vias]
fixed_segs = [(P(s.GetStart()), P(s.GetEnd()), s.GetWidth() / 2 / MM, s.GetNetname(), s.GetLayer()) for s in segs if id(s) not in moving_stubs]
pads_all = [(P(q.GetPosition()), q.GetBoundingBox(), q.GetNetname(), q) for q in b.GetPads()]


def spot_ok(n, q, r, ball_pad):
    for c, vr, vn in fixed_vias:
        if vn != n and math.hypot(c[0] - q[0], c[1] - q[1]) < vr + r + GAP:
            return False
    for a, z, hw, sn, ly in fixed_segs:
        if sn != n and seg_dist(q, a, z) < hw + r + GAP:
            return False
    for c, bb, pn, pad in pads_all:
        if pad is ball_pad or pn == n:
            continue
        if abs(c[0] - q[0]) < 1.2 and abs(c[1] - q[1]) < 1.2:
            hx, hy = bb.GetWidth() / MM / 2, bb.GetHeight() / MM / 2
            if max(abs(c[0] - q[0]) - hx, 0) ** 2 + max(abs(c[1] - q[1]) - hy, 0) ** 2 < (r + GAP) ** 2:
                return False
    return True


best = None
for d in ((0.5, 0.5), (0.5, -0.5), (-0.5, 0.5), (-0.5, -0.5)):
    ok = [m for m in movable if spot_ok(m[1], (m[2] + d[0], m[3] + d[1]), 0.2, m[0])]
    if best is None or len(ok) > len(best[1]):
        best = (d, ok)
d, ok = best
# per-ball fallback: a ball blocked in the preferred direction tries the other three
DIRS = [d] + [e for e in ((0.5, 0.5), (0.5, -0.5), (-0.5, 0.5), (-0.5, -0.5)) if e != d]
plan, placed_q = [], []
for p, n, x, y, v, stub in movable:
    for e in DIRS:
        q = (x + e[0], y + e[1])
        if spot_ok(n, q, 0.2, p) and all(math.hypot(q[0] - a[0], q[1] - a[1]) >= 0.4 + GAP + 0.25 for a in placed_q):
            plan.append((p, n, x, y, v, stub, q, e))
            placed_q.append(q)
            break
# balls still without a spot: their original via position, else a short F.Cu link to a placed same-net via
links = []
done_ids = {id(pl_[0]) for pl_ in plan}
for p, n, x, y, v, stub in movable:
    if id(p) in done_ids:
        continue
    q0 = orig_via.get(id(p))
    if q0 and spot_ok(n, q0, 0.2, p) and all(math.hypot(q0[0] - a[0], q0[1] - a[1]) >= 0.65 for a in placed_q):
        plan.append((p, n, x, y, v, stub, q0, 'orig'))
        placed_q.append(q0)
        continue
    cands = sorted([pl_ for pl_ in plan if pl_[1] == n and math.hypot(pl_[6][0] - x, pl_[6][1] - y) < 1.6], key=lambda pl_: math.hypot(pl_[6][0] - x, pl_[6][1] - y))
    for pl_ in cands:
        q = pl_[6]
        clear = True
        for c, bb_, pn, pad in pads_all:
            if pad is p or pn == n or abs(c[0] - (x + q[0]) / 2) > 1.5 or abs(c[1] - (y + q[1]) / 2) > 1.5:
                continue
            hx, hy = bb_.GetWidth() / MM / 2, bb_.GetHeight() / MM / 2
            for k in range(11):
                sx, sy = x + (q[0] - x) * k / 10, y + (q[1] - y) * k / 10
                if max(abs(c[0] - sx) - hx, 0) ** 2 + max(abs(c[1] - sy) - hy, 0) ** 2 < (0.075 + GAP) ** 2:
                    clear = False
        for a, z, hw, sn, ly in fixed_segs:
            if clear and sn != n and ly == pcbnew.F_Cu:
                for k in range(11):
                    if seg_dist((x + (q[0] - x) * k / 10, y + (q[1] - y) * k / 10), a, z) < hw + 0.075 + GAP:
                        clear = False
                        break
        if clear:
            links.append((p, n, q))
            break
ok = plan
GRAVE = []
for p, n, q in links:
    t_ = pcbnew.PCB_TRACK(b)
    t_.SetStart(p.GetPosition())
    t_.SetEnd(V(*q))
    t_.SetWidth(int(0.15 * MM))
    t_.SetLayer(pcbnew.F_Cu)
    t_.SetNet(p.GetNet())
    b.Add(t_)
    GRAVE.append(t_)
moved = 0
for p, n, x, y, v, stub, q, e in ok:
    if v is not None and math.hypot(P(v.GetPosition())[0] - q[0], P(v.GetPosition())[1] - q[1]) < 0.02:
        continue
    w = stub[0].GetWidth() if stub else int(0.15 * MM)
    nv = pcbnew.PCB_VIA(b)
    nv.SetPosition(V(*q))
    nv.SetWidth(int(0.4 * MM))
    nv.SetDrill(int(0.2 * MM))
    nv.SetViaType(pcbnew.VIATYPE_THROUGH)
    nv.SetNet(p.GetNet())
    b.Add(nv)
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(p.GetPosition())
    t.SetEnd(V(*q))
    t.SetWidth(w)
    t.SetLayer(pcbnew.F_Cu)
    t.SetNet(p.GetNet())
    b.Add(t)
    for s in stub:
        b.Remove(s)
    if v is not None:
        b.Remove(v)
    GRAVE += [nv, t] + stub + ([v] if v is not None else [])
    moved += 1
b.Save(PCB)
import collections
print('core power/gnd balls: %d; given a via: %d (preferred direction (%+.1f, %+.1f): %d, other directions: %d); no spot: %d' % (
    len(balls), moved, d[0], d[1], sum(1 for o_ in ok if o_[7] == d), sum(1 for o_ in ok if o_[7] != d), len(movable) - len(ok) - len(links)))
print('  of those, back at their original via spot: %d; linked to a neighbour via on F.Cu: %d' % (sum(1 for o_ in ok if o_[7] == 'orig'), len(links)))
