import collections
import json
import math
import sys

import pcbnew

# pairneck.py <in> <out> <spec.json> <log.json>: pull a wide, loosely spaced pair back to its rule width and gap
# spec rows: [ref net, partner net, layer, old pitch, new width, new gap]
# the ref net (the member without tuning meanders) gives the path; both members are re-laid beside the old centre
# line, so the new copper stays inside the old pair's footprint. leads to vias and pads keep their path and only
# change width. meanders on the partner are dropped: skew has to be tuned again afterwards
b = pcbnew.LoadBoard(sys.argv[1])
spec = json.load(open(sys.argv[3]))
MM = 1e6
TOL = 0.02
sh = lambda n: n.split('/')[-1]
log = []
ALL = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
dead = []


def chain(net, layer, wmin):
    its = [t for t in ALL if sh(t.GetNetname()) == net and t.GetLayerName() == layer
           and t.GetWidth() / MM >= wmin]
    ends = collections.defaultdict(list)
    for t in its:
        for p in ((t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)):
            ends[p].append(t)
    assert all(len(v) <= 2 for v in ends.values()), 'branch on ' + net
    tips = [p for p, v in ends.items() if len(v) == 1]
    assert len(tips) == 2, '%s: %d chain tips' % (net, len(tips))
    cur, out, used = tips[0], [], set()
    while True:
        nx = [t for t in ends[cur] if id(t) not in used]
        if not nx:
            break
        t = nx[0]
        used.add(id(t))
        a, c = (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)
        a, c = (a, c) if a == cur else (c, a)
        out.append((t, (a[0] / MM, a[1] / MM), (c[0] / MM, c[1] / MM)))
        cur = (int(round(c[0])), int(round(c[1])))
    assert len(out) == len(its), net + ' chain not a single path'
    return out


def unit(a, c):
    L = math.hypot(c[0] - a[0], c[1] - a[1])
    return ((c[0] - a[0]) / L, (c[1] - a[1]) / L), L


def isect(p, u, q, v):
    d = u[0] * v[1] - u[1] * v[0]
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / d
    return (p[0] + u[0] * t, p[1] + u[1] * t)


def foot(x, p, u):
    t = (x[0] - p[0]) * u[0] + (x[1] - p[1]) * u[1]
    return (p[0] + u[0] * t, p[1] + u[1] * t)


def build(start, lines, end):
    # lines: [point on line, unit direction, ref vertex at its start or None]; consecutive lines are joined at their
    # intersection, or by a 45 degree jog at the ref vertex when they are parallel
    pts = [start]
    for (p0, u0, _), (p1, u1, v1) in zip(lines, lines[1:]):
        if abs(u0[0] * u1[1] - u0[1] * u1[0]) > 1e-6:
            pts.append(isect(p0, u0, p1, u1))
            continue
        a = foot(v1, p0, u0)
        bb = foot(v1, p1, u1)
        d = math.hypot(a[0] - bb[0], a[1] - bb[1])
        if d < 1e-6:
            continue
        pts.append((a[0] - u0[0] * d / 2, a[1] - u0[1] * d / 2))
        pts.append((bb[0] + u0[0] * d / 2, bb[1] + u0[1] * d / 2))
    pts.append(end)
    return pts


def check(pts, name):
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-6:
            out.append(p)
    for a, c in zip(out, out[1:]):
        ang = math.degrees(math.atan2(c[1] - a[1], c[0] - a[0])) % 45
        assert min(ang, 45 - ang) < 0.05, '%s: off angle %.3f at %s' % (name, ang, a)
    for a, c, d in zip(out, out[1:], out[2:]):
        u, _ = unit(a, c)
        v, _ = unit(c, d)
        assert u[0] * v[0] + u[1] * v[1] > -0.1, '%s: fold back at %s' % (name, c)
    return out


for ref, par, layer, d0, w1, g1 in spec:
    p1 = w1 + g1
    R = chain(ref, layer, 0.15)
    Q = chain(par, layer, 0.15)
    qs = [(a, c) for t, a, c in Q if t.GetClass() == 'PCB_TRACK']
    # coupled intervals of the ref chain
    cp = []
    for i, (t, a, c) in enumerate(R):
        assert t.GetClass() == 'PCB_TRACK', ref + ' has arcs, use the other member as ref'
        u, L = unit(a, c)
        for qa, qc in qs:
            v, _ = unit(qa, qc)
            if abs(u[0] * v[1] - u[1] * v[0]) > 1e-4:
                continue
            side = u[0] * (qa[1] - a[1]) - u[1] * (qa[0] - a[0])
            if abs(abs(side) - d0) > TOL:
                continue
            s0 = (qa[0] - a[0]) * u[0] + (qa[1] - a[1]) * u[1]
            s1 = (qc[0] - a[0]) * u[0] + (qc[1] - a[1]) * u[1]
            lo, hi = max(0.0, min(s0, s1)), min(L, max(s0, s1))
            if hi - lo > 0.05:
                cp.append((i, lo, hi, 1 if side > 0 else -1))
    assert cp, ref + ' no coupled part'
    sides = collections.Counter()
    for i, lo, hi, sg in cp:
        sides[sg] += hi - lo
    sg = sides.most_common(1)[0][0]
    cp = [c for c in cp if c[3] == sg]
    ia, sa = min((i, lo) for i, lo, hi, _ in cp)
    ib, sb = max((i, hi) for i, lo, hi, _ in cp)
    nrm = lambda u: (-u[1] * sg, u[0] * sg)

    def relay(C, ia, pa, ib, pb, lines_mid, name):
        # keep C[:ia] and C[ib+1:], re-lay from the start of item ia to the end of item ib
        ta, a, c = C[ia]
        if math.hypot(pa[0] - a[0], pa[1] - a[1]) < 0.002 and ia > 0:
            ia -= 1
            ta, a, c = C[ia]
        tb, a2, c2 = C[ib]
        if math.hypot(pb[0] - c2[0], pb[1] - c2[1]) < 0.002 and ib < len(C) - 1:
            ib += 1
            tb, a2, c2 = C[ib]
        assert ta.GetClass() == 'PCB_TRACK' and tb.GetClass() == 'PCB_TRACK', name + ' lead ends on an arc'
        lines = []
        if math.hypot(pa[0] - a[0], pa[1] - a[1]) >= 0.002:
            lines.append([a, unit(a, c)[0], None])
        else:
            lines.append([a, lines_mid[0][1], None])
        first = True
        for p, u in lines_mid:
            lines.append([p, u, pa if first else None])
            first = False
        if math.hypot(pb[0] - c2[0], pb[1] - c2[1]) >= 0.002:
            lines.append([c2, unit(a2, c2)[0], pb])
        else:
            lines.append([c2, lines_mid[-1][1], c2])
        # ref vertices for corner joins in the middle are unused
        for k in range(len(lines)):
            if lines[k][2] is None:
                lines[k][2] = lines[k][0]
        pts = check(build(a, lines, c2), name)
        return ia, ib, pts

    # ref: coupled lines shifted toward the partner
    dR = (d0 - p1) / 2
    dQ = (d0 + p1) / 2
    midR, midQ = [], []
    for i in range(ia, ib + 1):
        t, a, c = R[i]
        u, _ = unit(a, c)
        n = nrm(u)
        midR.append(((a[0] + n[0] * dR, a[1] + n[1] * dR), u))
        midQ.append(((a[0] + n[0] * dQ, a[1] + n[1] * dQ), u))
    ua, _ = unit(R[ia][1], R[ia][2])
    ub, _ = unit(R[ib][1], R[ib][2])
    ra = (R[ia][1][0] + ua[0] * sa, R[ia][1][1] + ua[1] * sa)
    rb = (R[ib][1][0] + ub[0] * sb, R[ib][1][1] + ub[1] * sb)
    na, nb = nrm(ua), nrm(ub)
    qa = (ra[0] + na[0] * d0, ra[1] + na[1] * d0)
    qb = (rb[0] + nb[0] * d0, rb[1] + nb[1] * d0)

    def locate(C, x):
        best = None
        for i, (t, a, c) in enumerate(C):
            if t.GetClass() != 'PCB_TRACK':
                continue
            f = foot(x, a, unit(a, c)[0])
            u, L = unit(a, c)
            s = (f[0] - a[0]) * u[0] + (f[1] - a[1]) * u[1]
            d = math.hypot(f[0] - x[0], f[1] - x[1])
            if -0.003 <= s <= L + 0.003 and d < TOL and (best is None or d < best[0]):
                best = (d, i, f)
        assert best, '%s: partner point %s not found' % (par, x)
        return best[1], best[2]
    qia, qpa = locate(Q, qa)
    qib, qpb = locate(Q, qb)
    if qia > qib:
        Q = [(t, c, a) for t, a, c in reversed(Q)]
        qia, qpa = locate(Q, qa)
        qib, qpb = locate(Q, qb)
    assert qia <= qib
    jobs = [(ref, R) + relay(R, ia, ra, ib, rb, midR, ref), (par, Q) + relay(Q, qia, qpa, qib, qpb, midQ, par)]
    for name, C, i0, i1, pts in jobs:
        net, ly = C[0][0].GetNet(), C[0][0].GetLayer()
        old = sum(t.GetLength() for t, _, _ in C) / MM
        for k, (t, a, c) in enumerate(C):
            if i0 <= k <= i1:
                dead.append(t)
            else:
                t.SetWidth(int(round(w1 * MM)))
        new = 0.0
        ip = [(int(round(p[0] * MM)), int(round(p[1] * MM))) for p in pts]
        ip[0] = (int(round(C[i0][1][0] * MM)), int(round(C[i0][1][1] * MM)))
        ip[-1] = (int(round(C[i1][2][0] * MM)), int(round(C[i1][2][1] * MM)))
        for a, c in zip(ip, ip[1:]):
            if a == c:
                continue
            s = pcbnew.PCB_TRACK(b)
            s.SetStart(pcbnew.VECTOR2I(*a))
            s.SetEnd(pcbnew.VECTOR2I(*c))
            s.SetWidth(int(round(w1 * MM)))
            s.SetLayer(ly)
            s.SetNet(net)
            b.Add(s)
            new += s.GetLength() / MM
        keep = sum(t.GetLength() for k, (t, _, _) in enumerate(C) if not i0 <= k <= i1) / MM
        log.append([name, layer, len(C), i1 - i0 + 1, len(ip) - 1, round(old, 3), round(new + keep, 3)])
        print('PAIRNECK %-10s %s items %d relaid %d -> %d  length %.2f -> %.2f' % (name, layer, len(C), i1 - i0 + 1, len(ip) - 1, old, new + keep))
for t in dead:
    b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(log, open(sys.argv[4], 'w'))
