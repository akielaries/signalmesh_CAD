import sys, pcbnew
# c2c ring on the backplane, added in place: each slot's send pair (a14/c14) goes to the receive pair (a16/c16)
# of the next slot. between slots the pair runs on the front along the row 15 line, between the reset and
# alert lanes, with one via per net at each end. the slot 5 to slot 0 return runs on In2 between rows 16 and 17
# usage: c2c.py <board in> <board out>
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; F = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(F(x), F(y))
SLOTS, X0, DX, W = 6, 100.0, 26.6, 0.2
slots = sorted([f for f in b.GetFootprints() if f.GetValue().startswith('SLOT')], key=lambda f: f.GetPosition().x)
assert len(slots) == SLOTS
def net(n):
    ni = b.FindNet(n)
    if ni is None:
        ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni)
    return ni
for i, f in enumerate(slots):
    pads = {p.GetNumber(): p for p in f.Pads()}
    pads['a14'].SetNet(net('BP_C2C%d_P' % i)); pads['c14'].SetNet(net('BP_C2C%d_N' % i))
    pads['a16'].SetNet(net('BP_C2C%d_P' % ((i - 1) % SLOTS))); pads['c16'].SetNet(net('BP_C2C%d_N' % ((i - 1) % SLOTS)))
def trk(n, ly, *pts):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1)); t.SetWidth(F(W)); t.SetLayer(b.GetLayerID(ly)); t.SetNet(net(n)); b.Add(t)
def via(n, x, y):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(pcbnew.F_Cu, F(0.6)); v.SetDrill(F(0.3)); v.SetNet(net(n)); b.Add(v)
ALL = list(b.GetTracks()); dead = []
near = lambda p, x, y: abs(mm(p.x) - x) < 0.02 and abs(mm(p.y) - y) < 0.02
ends = [(t.GetStart(), t.GetEnd()) for t in ALL if t.Type() != pcbnew.PCB_VIA_T]
# ground stitching vias on the row 15 line between slots sit where the pair runs
for t in ALL:
    if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == 'GND' and abs(mm(t.GetPosition().y) - 91.56) < 0.05:
        x = mm(t.GetPosition().x); k = (x - X0) / DX
        if 0 < k < 5 and 6 < (x - X0) % DX < 25.5:
            used = any(near(s, x, 91.56) or near(e, x, 91.56) for s, e in ends)
            print('ground via at %.2f' % x, 'kept, has a track' if used else 'removed')
            if not used: dead.append(t)
# the slot 5 clock jumper stands in the send path of slot 4: shift it 3.3 mm right
XJ, XN = 214.0, 217.3
for t in ALL:
    if t.GetNetname() != 'BP_SYNC_CLK_S5': continue
    s, e = t.GetStart(), t.GetEnd()
    if t.Type() == pcbnew.PCB_VIA_T:
        if abs(mm(s.x) - XJ) < 0.02 and 88.9 < mm(s.y) < 94.2: t.SetPosition(V(XN, mm(s.y)))
    elif abs(mm(s.x) - XJ) < 0.02 and abs(mm(e.x) - XJ) < 0.02:
        y0, y1 = sorted((mm(s.y), mm(e.y)))
        if y0 > 88.9: t.SetStart(V(XN, mm(s.y))); t.SetEnd(V(XN, mm(e.y)))
        else:
            ya = 89.02 - (XN - XJ); t.SetStart(V(XJ, y0)); t.SetEnd(V(XJ, ya)); t.SetLayer(t.GetLayer())
            n = pcbnew.PCB_TRACK(b); n.SetStart(V(XJ, ya)); n.SetEnd(V(XN, 89.02)); n.SetWidth(t.GetWidth()); n.SetLayer(t.GetLayer()); n.SetNet(t.GetNet()); b.Add(n)
    elif abs(mm(s.y) - 95.37) < 0.02 and abs(mm(e.y) - 95.37) < 0.02 and (abs(mm(s.x) - XJ) < 0.02 or abs(mm(e.x) - XJ) < 0.02):
        if abs(mm(s.x) - XJ) < 0.02: t.SetStart(V(XN, 95.37))
        else: t.SetEnd(V(XN, 95.37))
def send(i, xv):
    # pins to the via pair on the back: n leaves along the row 14 line, p in the gap below it
    xa = X0 + DX * i; P, N = 'BP_C2C%d_P' % i, 'BP_C2C%d_N' % i
    trk(N, 'B.Cu', (xa + 5.08, 89.02), (xv - 2.04, 89.02), (xv, 91.06))
    trk(P, 'B.Cu', (xa, 89.02), (xa + 1.27, 90.29), (xv - 1.77, 90.29), (xv, 92.06))
    via(N, xv, 91.06); via(P, xv, 92.06)
for i in range(SLOTS - 1):
    xa = X0 + DX * i; xb = xa + DX; xv, xr = xa + 8.62, xb - 2.04; P, N = 'BP_C2C%d_P' % i, 'BP_C2C%d_N' % i
    send(i, xv)
    trk(N, 'F.Cu', (xv, 91.06), (xv + 0.3, 91.36), (xr - 0.3, 91.36), (xr, 91.06))
    trk(P, 'F.Cu', (xv, 92.06), (xv + 0.3, 91.76), (xr - 0.3, 91.76), (xr, 92.06))
    via(N, xr, 91.06); via(P, xr, 92.06)
    trk(P, 'B.Cu', (xr, 92.06), (xb, 94.1))
    trk(N, 'B.Cu', (xr, 91.06), (xr + 1.77, 92.83), (xb + 5.08 - 1.27, 92.83), (xb + 5.08, 94.1))
# return: slot 5 to slot 0 on In2, n in the upper lane so it rises into c16 first
i = SLOTS - 1; xa = X0 + DX * i; xv = xa + 9.9; P, N = 'BP_C2C%d_P' % i, 'BP_C2C%d_N' % i
send(i, xv)
trk(N, 'In2.Cu', (xv, 91.06), (xv - 4.11, 95.17), (X0 + 5.08 + 1.07, 95.17), (X0 + 5.08, 94.1))
trk(P, 'In2.Cu', (xv, 92.06), (xv - 3.51, 95.57), (X0 + 1.47, 95.57), (X0, 94.1))
for t in dead: b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[2], b)
