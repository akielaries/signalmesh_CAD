import sys, math, json
sys.path.insert(0, '.')
from rt import RT
import pairlib
from pairlib import Grid, corners, offset, length
# FFC_D1 pair: dog-bone vias at the fpga balls, coupled pair on an inner layer, staggered vias north of J20 pins 5/6
# and short front stubs down to the pins. both ends use validated single-leg joins; the side (which track is p)
# is fixed by the via positions and must agree at both ends
src, out, LAYER = sys.argv[1:4]
r = RT(src)
W, GAP = 0.095, 0.17
D = (W + GAP) / 2; HALF = GAP / 2 + W
FP = (109.455, 79.455, 134.545, 104.545)
TP, TN = 'FFC_D1_P', 'FFC_D1_N'
def seg_d(a, b, c, d): return r.sseg((a[0], a[1], b[0], b[1]), (c[0], c[1], d[0], d[1]))
def leg_ok(a, b, own):
    for v in r.vi:
        if v[3] not in own and abs(v[0] - a[0]) < 3 and abs(v[1] - a[1]) < 3 and r.pseg(v[0], v[1], a[0], a[1], b[0], b[1]) < max(v[2] / 2 + 0.15, 0.3) + W / 2 + 0.01: return False
    for t in r.tr:
        if t[0] == LAYER and t[6] not in own and abs(t[1] - a[0]) < 3 and abs(t[2] - a[1]) < 3 and r.sseg((a[0], a[1], b[0], b[1]), t[1:5]) < t[5] / 2 + W / 2 + 0.16: return False
    return True
def joins(st, dn, vp, vn, sp):
    # legs from the two vias onto the pair lines leaving st in direction dn, p on the left for sp = 1
    d = pairlib.DIRS[dn]; L = math.hypot(*d); u = (d[0] / L, d[1] / L); left = (u[1], -u[0]); own = {TP, TN}
    op = (st[0] + left[0] * D * sp, st[1] + left[1] * D * sp); on = (st[0] - left[0] * D * sp, st[1] - left[1] * D * sp)
    ep = (op[0] + u[0] * 0.35, op[1] + u[1] * 0.35); en = (on[0] + u[0] * 0.35, on[1] + u[1] * 0.35)
    best = None
    for lp, qp, tp_ in pairlib.links(vp, op, d):
        if tp_ * L > 0.2 or tp_ * L < -1.5: continue
        if min(r.pseg(vn[0], vn[1], vp[0], vp[1], qp[0], qp[1]), r.pseg(vn[0], vn[1], qp[0], qp[1], ep[0], ep[1])) < 0.42: continue
        if not (leg_ok(vp, qp, own) and leg_ok(qp, ep, own)): continue
        for ln, qn, tn_ in pairlib.links(vn, on, d):
            if tn_ * L > 0.2 or tn_ * L < -1.5: continue
            if min(r.pseg(vp[0], vp[1], vn[0], vn[1], qn[0], qn[1]), r.pseg(vp[0], vp[1], qn[0], qn[1], en[0], en[1])) < 0.42: continue
            if min(seg_d(vp, qp, vn, qn), seg_d(vp, qp, qn, en), seg_d(qp, ep, vn, qn)) < 0.235: continue
            if not (leg_ok(vn, qn, own) and leg_ok(qn, en, own)): continue
            if best is None or lp + ln < best[0]: best = (lp + ln, qp, qn)
    return best
NV = ((130.0, 86.0), (131.0, 86.0))          # near vias p, n
FVS = json.loads(sys.argv[4]) if len(sys.argv) > 4 else [[143.25, 75.6], [142.75, 74.9]]
FV = (tuple(FVS[0]), tuple(FVS[1]))
x0, y0 = 120.0, 66.0
def cands(vp, vn, sp, rev):
    mx, my = (vp[0] + vn[0]) / 2, (vp[1] + vn[1]) / 2; res = []
    for i in range(-14, 15):
        for j in range(-14, 15):
            sx = x0 + round((mx - x0) / 0.1) * 0.1 + i * 0.1; sy = y0 + round((my - y0) / 0.1) * 0.1 + j * 0.1
            for dn in range(8):
                if joins((sx, sy), dn, vp, vn, sp): res.append((round(sx, 2), round(sy, 2), (dn + 4) % 8 if rev else dn))
    return res
g = Grid(r, LAYER, (x0, y0, x0 + 34.0, y0 + 32.0), {TP, TN}, HALF, inbox=FP, slack=0.004)
found = None
for sp in (1, -1):
    st = cands(NV[0], NV[1], sp, False)
    # at the far end the pair is seen backwards, so p sits on the other side
    go = cands(FV[0], FV[1], -sp, True)
    print(LAYER, 'side', sp, 'starts', len(st), 'goals', len(go), flush=True)
    if not st or not go: continue
    pts, msg = g.astar(st, set(go))
    print('  ', msg, flush=True)
    if pts and (found is None or length(pts) < length(found[1])): found = (sp, pts)
if not found: sys.exit('no pair path on ' + LAYER)
sp, pts = found; c = corners(pts)
dirn = lambda a, b: [k for k, e in enumerate(pairlib.DIRS) if abs(e[0] * (b[1] - a[1]) - e[1] * (b[0] - a[0])) < 1e-9 and e[0] * (b[0] - a[0]) + e[1] * (b[1] - a[1]) > 0][0]
d0 = dirn(c[0], c[1]); d1 = dirn(c[-1], c[-2])
_, qp0, qn0 = joins(c[0], d0, NV[0], NV[1], sp); _, qp1, qn1 = joins(c[-1], d1, FV[0], FV[1], -sp)
P, N = offset(c, D * sp), offset(c, -D * sp)
u = pairlib.DIRS[d0]; lf = (u[1], -u[0])
if ((P[0][0] - c[0][0]) * lf[0] + (P[0][1] - c[0][1]) * lf[1]) * sp < 0: P, N = N, P
# front escapes and stubs
r.path(TP, 'F.Cu', 0.1, [(129.5, 86.5), NV[0]], 0.09); r.path(TN, 'F.Cu', 0.1, [(130.5, 86.5), NV[1]], 0.09)
r.via(TP, NV[0][0], NV[0][1], 0.45, 0.2, 0.09); r.via(TN, NV[1][0], NV[1][1], 0.45, 0.2, 0.09)
n0 = len(r.bad)
for net, o, v0, q0, q1, v1 in ((TP, P, NV[0], qp0, qp1, FV[0]), (TN, N, NV[1], qn0, qn1, FV[1])):
    full = [v0, q0] + o[1:-1] + [q1, v1]
    r.path(net, LAYER, W, full, 0.127); r.via(net, v1[0], v1[1], 0.4, 0.2, 0.127)
    print(' ', net, LAYER, 'len %.2f' % length(full), 'corners', len(o) - 2)
r.bad[n0:] = [x for x in r.bad[n0:] if not ((x.startswith(TP) and 'near track ' + TN in x) or (x.startswith(TN) and 'near track ' + TP in x))]
r.path(TP, 'F.Cu', 0.1, [FV[0], (FV[0][0], 76.3), (143.25, 76.35), (143.25, 76.85)]); r.path(TN, 'F.Cu', 0.1, [FV[1], (FV[1][0], 76.2), (142.75, 76.3), (142.75, 76.85)])
print('complaints', len(r.bad))
for x in r.bad[:12]: print('  ', x[:170])
r.save(out)
