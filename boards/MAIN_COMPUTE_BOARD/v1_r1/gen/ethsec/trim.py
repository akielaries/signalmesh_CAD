import sys, math, pcbnew
# tidy named leftovers in the section: drop idle vias and stubs, shorten tracks whose free end overshoots a tee joint
b = pcbnew.LoadBoard(sys.argv[1])
VIAS = [('ETH_A1V8', 176.25, 83.075), ('ETH_AVDD', 181.25, 76.9), ('ETH2_CT_RX', 180.6, 88.67)]
STUBS = [('ETH_AVDD', 180.75, 76.9, 181.25, 76.9), ('ETH2_CT_RX', 179.01, 88.67, 180.6, 88.67)]
TRIM = [('BP_CANL', 188.06, 76.47)]
near = lambda p, x, y: abs(p.x / 1e6 - x) < 0.01 and abs(p.y / 1e6 - y) < 0.01
rm = []
tr = [t for t in b.GetTracks()]
for t in tr:
    n = t.GetNetname().split('/')[-1]
    if t.GetClass() == 'PCB_VIA':
        if any(n == v[0] and near(t.GetPosition(), v[1], v[2]) for v in VIAS):
            rm.append(t)
        continue
    s, e = t.GetStart(), t.GetEnd()
    if any(n == q[0] and ((near(s, q[1], q[2]) and near(e, q[3], q[4])) or (near(e, q[1], q[2]) and near(s, q[3], q[4]))) for q in STUBS):
        rm.append(t)
    for net, x, y in TRIM:
        if n == net and (near(s, x, y) or near(e, x, y)) and t.GetLayerName() == 'B.Cu':
            free, fix = (s, e) if near(s, x, y) else (e, s)
            # joints: ends of other same-net tracks on this layer lying on the segment
            best = None
            for u in tr:
                if u is t or u.GetClass() == 'PCB_VIA' or u.GetNetname() != t.GetNetname() or u.GetLayer() != t.GetLayer():
                    continue
                for q in (u.GetStart(), u.GetEnd()):
                    dx, dy = free.x - fix.x, free.y - fix.y
                    L2 = dx * dx + dy * dy
                    k = ((q.x - fix.x) * dx + (q.y - fix.y) * dy) / L2
                    d = math.hypot(q.x - fix.x - k * dx, q.y - fix.y - k * dy)
                    if 0 <= k < 0.999 and d < 30000 and (best is None or k > best[0]):
                        best = (k, q.x, q.y)
            print(net, 'free end', free.x / 1e6, free.y / 1e6, 'joint', best and (round(best[0], 2), best[1] / 1e6, best[2] / 1e6))
            if best:
                p = pcbnew.VECTOR2I(best[1], best[2])
                if near(s, x, y): t.SetStart(p)
                else: t.SetEnd(p)
print('removed', len(rm))
for t in rm:
    b.Remove(t)
b.Save(sys.argv[1])
