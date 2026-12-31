import sys, math, collections, re, pcbnew
# fixacute.py board: where two segments of a signal net meet at 45 degrees or sharper (track doubling back) with
# nothing else at the joint, cut the tip off: the longer leg is shortened and joined to the other leg at a right
# angle, so the corner becomes 135 + 90 degrees. the new piece lies inside the old wedge
b = pcbnew.LoadBoard(sys.argv[1]); POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP)')
PAIR = re.compile(r'(DDR_DQ|USB|GTP|MEZZ|REFCLK|ETH_[TR]X|_TD_|_RD_|FFC_|DDR_DQS|DDR_CK|C2C|RS485_[AB]$)')
at = collections.defaultdict(list); fixed = set()
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: fixed.add((t.GetNetCode(), t.GetPosition().x, t.GetPosition().y)); continue
    if t.GetClass() != 'PCB_TRACK': continue
    for p in ((t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)): at[(t.GetNetCode(), t.GetLayer(), p)].append(t)
for f in b.GetFootprints():
    for p in f.Pads(): fixed.add((p.GetNetCode(), p.GetPosition().x, p.GetPosition().y))
n = 0; out = []
for (nc, ly, p), ts in list(at.items()):
    if len(ts) != 2 or (nc, p[0], p[1]) in fixed: continue
    name = ts[0].GetNetname().split('/')[-1]
    if POWER.search(name) or PAIR.search(name) or ts[0].GetWidth() != ts[1].GetWidth(): continue
    far = lambda t: (t.GetEnd().x, t.GetEnd().y) if (t.GetStart().x, t.GetStart().y) == p else (t.GetStart().x, t.GetStart().y)
    a, c = far(ts[0]), far(ts[1]); v1 = (a[0] - p[0], a[1] - p[1]); v2 = (c[0] - p[0], c[1] - p[1]); l1, l2 = math.hypot(*v1), math.hypot(*v2)
    if min(l1, l2) < 150000: continue
    cosang = (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)
    if cosang < 0.17: continue                      # 80 degrees or wider: leave
    # long leg L, short leg S: point Q on S at distance d from the tip, foot F on L with QF perpendicular to S
    (tl, vl, ll), (tsh, vs, ls) = sorted(((ts[0], v1, l1), (ts[1], v2, l2)), key=lambda x: -x[2])
    d = min(400000, ls * 0.8, ll * cosang * 0.8)
    if d < 100000: continue
    q = (p[0] + vs[0] / ls * d, p[1] + vs[1] / ls * d); r = d / cosang; f_ = (p[0] + vl[0] / ll * r, p[1] + vl[1] / ll * r)
    Q = pcbnew.VECTOR2I(int(round(q[0])), int(round(q[1]))); F = pcbnew.VECTOR2I(int(round(f_[0])), int(round(f_[1])))
    for t, pt in ((tsh, Q), (tl, F)):
        if (t.GetStart().x, t.GetStart().y) == p: t.SetStart(pt)
        else: t.SetEnd(pt)
    k = pcbnew.PCB_TRACK(b); k.SetStart(Q); k.SetEnd(F); k.SetWidth(tl.GetWidth()); k.SetLayer(ly); k.SetNet(tl.GetNet()); b.Add(k); n += 1; out.append((name, round(p[0] / 1e6, 1), round(p[1] / 1e6, 1)))
pcbnew.SaveBoard(sys.argv[1], b); print('fixed', n, out)
