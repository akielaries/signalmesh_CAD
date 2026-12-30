import sys, math
sys.path.insert(0, '.')
from rt import RT
import pairlib
from pairlib import Grid, corners, offset, length
# c2c pairs on gtp lane 2: front escape from the balls to a staggered via pair north of the A row, coupled pair on
# an inner layer to a via pair west of the coupling caps, back-layer stubs to the caps and on to J21 rows 14/16
src, out = sys.argv[1:3]
LAYERS = sys.argv[3].split(',')
ORDER = sys.argv[4]
LAYER = None
r = RT(src)
W, GAP = 0.09, 0.15
D = (W + GAP) / 2
HALF = GAP / 2 + W
FP = (109.455, 79.455, 134.545, 104.545)
def esc(tp, tn, bp, bn, vp, vn, cx):
    # p ball in the B row leaves north-west between two A-row balls, n ball in the A row goes straight north
    r.path(tp, 'F.Cu', 0.1, [bp, (bp[0] - 0.5, bp[1] - 0.5), (bp[0] - 0.5, vp[1] + (bp[0] - 0.5 - vp[0])), vp] if abs(bp[0] - 0.5 - vp[0]) > 1e-6 else [bp, (bp[0] - 0.5, bp[1] - 0.5), vp], 0.09)
    r.path(tn, 'F.Cu', 0.1, [bn, vn], 0.09)
    r.via(tp, vp[0], vp[1], 0.45, 0.2, 0.09); r.via(tn, vn[0], vn[1], 0.45, 0.2, 0.09)
def seg_d(a, b, c, d):
    return r.sseg((a[0], a[1], b[0], b[1]), (c[0], c[1], d[0], d[1]))
def leg_ok(a, b, own, layer):
    for v in r.vi:
        if v[3] not in own and abs(v[0] - a[0]) < 3 and abs(v[1] - a[1]) < 3 and r.pseg(v[0], v[1], a[0], a[1], b[0], b[1]) < max(v[2] / 2 + 0.09, 0.3) + W / 2 + 0.01: return False
    for t in r.tr:
        if t[0] == layer and t[6] not in own and abs(t[1] - a[0]) < 3 and abs(t[2] - a[1]) < 3 and r.sseg((a[0], a[1], b[0], b[1]), t[1:5]) < t[5] / 2 + W / 2 + 0.1: return False
    return True
def joins(st, dn, vp, vn, own, layer):
    # join legs from the two vias onto the pair lines that leave st in direction dn; none if they do not fit
    d = pairlib.DIRS[dn]; L = math.hypot(*d); u = (d[0] / L, d[1] / L)
    left = (u[1], -u[0])
    res = None
    for sp in (1, -1):
        op = (st[0] + left[0] * D * sp, st[1] + left[1] * D * sp); on = (st[0] - left[0] * D * sp, st[1] - left[1] * D * sp)
        ep = (op[0] + u[0] * 0.35, op[1] + u[1] * 0.35); en = (on[0] + u[0] * 0.35, on[1] + u[1] * 0.35)
        for lp, qp, tp_ in pairlib.links(vp, op, d):
            if tp_ * L > 0.2 or tp_ * L < -1.2: continue
            if min(r.pseg(vn[0], vn[1], vp[0], vp[1], qp[0], qp[1]), r.pseg(vn[0], vn[1], qp[0], qp[1], ep[0], ep[1])) < 0.37: continue
            if not (leg_ok(vp, qp, own, layer) and leg_ok(qp, ep, own, layer)): continue
            for ln, qn, tn_ in pairlib.links(vn, on, d):
                if tn_ * L > 0.2 or tn_ * L < -1.2: continue
                if min(r.pseg(vp[0], vp[1], vn[0], vn[1], qn[0], qn[1]), r.pseg(vp[0], vp[1], qn[0], qn[1], en[0], en[1])) < 0.37: continue
                if min(seg_d(vp, qp, vn, qn), seg_d(vp, qp, qn, en), seg_d(qp, ep, vn, qn)) < 0.235: continue
                if not (leg_ok(vn, qn, own, layer) and leg_ok(qn, en, own, layer)): continue
                c = lp + ln
                if res is None or c < res[0]: res = (c, sp, qp, qn)
    return res
def pair(tp, tn, vp, vn, fv, cy, LAYER):
    # vp, vn: near vias, fv: far p and n vias, cy: centre line y at the far end
    tv = min(fv[0][0], fv[1][0])
    x0, y0 = 106.05, 53.05
    g = Grid(r, LAYER, (x0, y0, x0 + 90.0, y0 + 48.0), {tp, tn}, HALF, inbox=FP)
    mx, my = (vp[0] + vn[0]) / 2, (vp[1] + vn[1]) / 2
    starts = []
    for i in range(-12, 13):
        for j in range(-14, 6):
            sx = x0 + round((mx - x0) / 0.1) * 0.1 + i * 0.1; sy = y0 + round((my - y0) / 0.1) * 0.1 + j * 0.1
            for dn in (4, 5, 6, 7, 0):
                if joins((sx, sy), dn, vp, vn, {tp, tn}, LAYER): starts.append((sx, sy, dn))
    gx = x0 + math.floor((tv - 1.0 - x0) / 0.1 + 1e-6) * 0.1
    pts, msg = g.astar(starts, (gx, cy), 0)
    if not pts:
        print(tp, 'pair failed:', msg, len(starts), 'starts'); return False
    c = corners(pts)
    d0 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    dn = [k for k, e in enumerate(pairlib.DIRS) if abs(e[0] * d0[1] - e[1] * d0[0]) < 1e-9 and e[0] * d0[0] + e[1] * d0[1] > 0][0]
    cost, sp, qp, qn = joins(c[0], dn, vp, vn, {tp, tn}, LAYER)
    P, N = offset(c, D * sp), offset(c, -D * sp)
    u = pairlib.DIRS[dn]; lf = (u[1], -u[0])
    if (P[0][0] - c[0][0]) * lf[0] * sp + (P[0][1] - c[0][1]) * lf[1] * sp < 0: P, N = N, P
    assert P[-1][1] < N[-1][1], 'pair order wrong at the far end'
    n0 = len(r.bad)
    for net, o, v, q, f in ((tp, P, vp, qp, fv[0]), (tn, N, vn, qn, fv[1])):
        k2 = abs(f[1] - o[-1][1])
        full = [v, q] + o[1:-1] + [(round(f[0] - k2, 6), o[-1][1]), f]
        r.path(net, LAYER, W, full, 0.127)
        r.via(net, f[0], f[1], 0.45, 0.2, 0.127)
        print(' ', net, LAYER, 'len %.2f' % length(full), 'corners', len(o) - 2, 'start', c[0], 'join', q)
    # the partner track sits at the pair gap by design
    r.bad[n0:] = [x for x in r.bad[n0:] if not ((x.startswith(tp) and 'near track ' + tn in x) or (x.startswith(tn) and 'near track ' + tp in x))]
    return True
ok = True
# rx first: it is the inner route
esc('GTP2_RX_P', 'GTP2_RX_N', (120.5, 82.5), (120.5, 81.5), (119.95, 80.55), (120.5, 80.85), 120.25)
esc('GTP2_TX_P', 'GTP2_TX_N', (116.5, 82.5), (116.5, 81.5), (116.0, 80.4), (116.5, 80.75), 116.3)
# BP_RS485_A front column beside J21 c14 moves 0.05 west: c14 now carries a DIFF100 net (0.15 clearance)
import pcbnew
def nudge(net, old, new):
    n = 0
    for t in r.b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname().split('/')[-1] != net or t.GetLayerName() != 'F.Cu': continue
        for get, put in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
            p = get()
            if abs(pcbnew.ToMM(p.x) - old[0]) < 1e-3 and abs(pcbnew.ToMM(p.y) - old[1]) < 1e-3:
                put(pcbnew.VECTOR2I(pcbnew.FromMM(new[0]), pcbnew.FromMM(new[1]))); n += 1
    for t in r.tr:
        if t[6] == net and t[0] == 'F.Cu':
            if abs(t[1] - old[0]) < 1e-3 and abs(t[2] - old[1]) < 1e-3: t[1], t[2] = new
            if abs(t[3] - old[0]) < 1e-3 and abs(t[4] - old[1]) < 1e-3: t[3], t[4] = new
    assert n == 2, (net, old, n)
nudge('BP_RS485_A', (191.65, 93.2), (191.6, 93.25))
nudge('BP_RS485_A', (191.65, 94.1), (191.6, 94.05))
# far vias: p in line with its cap, n one step south-west so the two back-layer stubs are not parallel
FV = {'tx': ((189.0, 93.2), (189.6, 94.58)), 'rx': ((189.0, 98.2), (189.6, 99.58))}
for which in ORDER.split(','):
    if which == 'rx':
        ok = pair('GTP2_RX_P', 'GTP2_RX_N', (119.95, 80.55), (120.5, 80.85), FV['rx'], 98.75, LAYERS[0]) and ok
    else:
        ok = pair('GTP2_TX_P', 'GTP2_TX_N', (116.0, 80.4), (116.5, 80.75), FV['tx'], 93.75, LAYERS[1]) and ok
# back-layer stubs: far vias to the caps, caps to the connector rows
r.path('GTP2_TX_P', 'B.Cu', 0.1, [FV['tx'][0], (190.28, 93.2)])
r.path('GTP2_TX_N', 'B.Cu', 0.1, [FV['tx'][1], (190.28, 93.9)])
r.path('GTP2_RX_P', 'B.Cu', 0.1, [FV['rx'][0], (190.28, 98.2)])
r.path('GTP2_RX_N', 'B.Cu', 0.1, [FV['rx'][1], (190.28, 98.9)])
r.path('BP_C2C_TX_N', 'B.Cu', 0.1, [(190.92, 93.9), (191.15, 93.67), (192.62, 93.67)])
r.path('BP_C2C_TX_P', 'B.Cu', 0.1, [(190.92, 93.2), (191.72, 92.4), (196.43, 92.4), (197.7, 93.67)])
r.path('BP_C2C_RX_N', 'B.Cu', 0.1, [(190.92, 98.9), (191.07, 98.75), (192.62, 98.75)])
r.path('BP_C2C_RX_P', 'B.Cu', 0.1, [(190.92, 98.2), (191.64, 97.48), (196.43, 97.48), (197.7, 98.75)])
print('complaints', len(r.bad))
for x in r.bad[:30]: print('  ', x)
if ok: r.save(out)
