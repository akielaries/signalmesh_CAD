import pcbnew, sys
# hand fixes for the small power gaps near U22 and under U100
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; F = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(F(x), F(y))
net = lambda n: [c for k, c in b.GetNetsByName().items() if str(k).split('/')[-1] == n][0]
def near(p, x, y): return abs(mm(p.x) - x) < 0.003 and abs(mm(p.y) - y) < 0.003
ALL = list(b.GetTracks()); DEAD = []
def rm_trk(n, ly, x0, y0, x1, y1):
    k = 0
    for t in ALL:
        if t.Type() == pcbnew.PCB_VIA_T or t.GetLayerName() != ly or t.GetNetname().split('/')[-1] != n: continue
        s, e = t.GetStart(), t.GetEnd()
        if (near(s, x0, y0) and near(e, x1, y1)) or (near(s, x1, y1) and near(e, x0, y0)):
            DEAD.append(t); k += 1
    print('rm', n, ly, x0, y0, x1, y1, k)
def rm_via(n, x, y):
    k = 0
    for t in ALL:
        if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname().split('/')[-1] == n and near(t.GetPosition(), x, y):
            DEAD.append(t); k += 1
    print('rmvia', n, x, y, k)
def trk(n, ly, w, *pts):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(x0, y0)); t.SetEnd(V(x1, y1)); t.SetWidth(F(w)); t.SetLayer(b.GetLayerID(ly)); t.SetNet(net(n)); b.Add(t)
def via(n, x, y, d=0.45, h=0.2):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(pcbnew.F_Cu, F(d)); v.SetDrill(F(h)); v.SetNet(net(n)); b.Add(v)
if 'u22' in sys.argv[3:]:
    for a in [(95.829, 127.196, 96.025, 127.0), (95.232, 127.278, 95.232, 127.196), (95.232, 127.196, 95.829, 127.196), (94.5, 128.01, 95.232, 127.278), (94.5, 128.01, 93.999, 127.508), (94.5, 128.01, 94.0, 128.51)]:
        rm_trk('VTT_REFIN', 'F.Cu', *a)
    for a in [(94.5, 126.99, 94.5, 126.27), (96.025, 128.5, 94.723, 128.941), (94.48, 129.25, 95.19, 129.25), (95.19, 129.25, 94.892, 129.053), (94.48, 129.25, 94.723, 129.007), (94.723, 129.007, 94.723, 128.941)]:
        rm_trk('GND', 'F.Cu', *a)
    for a in [(94.5, 126.27), (94.723, 128.941), (95.19, 129.25)]: rm_via('GND', *a)
    r = b.FindFootprintByReference('R123'); r.SetOrientationDegrees(270); r.SetPosition(V(94.5, 127.65))
    print([(p.GetNumber(), p.GetNetname(), round(mm(p.GetPosition().x), 3), round(mm(p.GetPosition().y), 3)) for p in r.Pads()])
    trk('VTT_REFIN', 'F.Cu', 0.2, (96.025, 127.0), (94.5, 127.0))
    trk('VTT_REFIN', 'F.Cu', 0.2, (93.999, 127.508), (94.5, 127.007))
    trk('VTT_REFIN', 'F.Cu', 0.127, (93.999, 127.508), (93.899, 127.608), (93.899, 128.409), (94.0, 128.51))
    trk('GND', 'F.Cu', 0.25, (94.5, 128.16), (94.5, 128.9)); via('GND', 94.5, 128.9)
    trk('GND', 'F.Cu', 0.25, (96.025, 128.5), (97.0, 128.5))
    trk('+1V35', 'F.Cu', 0.25, (96.025, 127.5), (95.2, 127.5)); via('+1V35', 95.2, 127.5)
    trk('VTT_DDR', 'F.Cu', 0.25, (96.025, 128.0), (95.45, 128.0), (95.2, 128.25), (95.2, 128.5)); via('VTT_DDR', 95.2, 128.5)
    for z in b.Zones():
        if z.GetZoneName() == 'P1V35_DDR':
            o = z.Outline().Outline(0)
            for i in range(o.PointCount()):
                if near(o.CPoint(i), 93.0, 129.1):
                    for j, q in enumerate([(94.95, 129.1), (94.95, 127.3), (97.3, 127.3), (97.3, 129.1)]):
                        o.Insert(i + 1 + j, V(*q))
                    print('tab added'); break
            z.SetNeedRefill(True)
    b.FindFootprintByReference('TP28').SetPosition(V(96.5, 128.5))
if '3v3' in sys.argv[3:]:
    trk('+3V3', 'B.Cu', 0.1, (118.796, 97.2), (119.571, 97.975), (120.0, 97.975))
if '1v8' in sys.argv[3:]:
    # tms changes layer at its ball via so the slot beside R11 is free for a +1V8 via
    rm_via('FPGA_TMS', 121.975, 95.8)
    rm_trk('FPGA_TMS', 'In2.Cu', 122.175, 96.0, 123.0, 96.0); rm_trk('FPGA_TMS', 'In2.Cu', 121.975, 95.8, 122.175, 96.0)
    rm_trk('FPGA_TMS', 'In5.Cu', 121.975, 95.8, 121.575, 95.4)
    trk('FPGA_TMS', 'In5.Cu', 0.1, (123.0, 96.0), (122.4, 95.4), (121.575, 95.4))
    trk('+1V8', 'F.Cu', 0.15, (121.5, 95.5), (122.0, 96.0)); via('+1V8', 122.0, 96.0, 0.4, 0.2)
    trk('+1V8', 'B.Cu', 0.1, (122.0, 96.0), (122.65, 95.35))
if 'u22' in sys.argv[3:]:
    # old +1V35 feed stub that never reached U22
    for t in ALL:
        if t.GetNetname().split('/')[-1] != '+1V35': continue
        s, e = t.GetStart(), t.GetEnd()
        if all(93.0 < mm(p.x) < 93.6 and 129.2 < mm(p.y) < 129.7 for p in (s, e)) and (t.Type() == pcbnew.PCB_VIA_T or t.GetLayerName() == 'F.Cu'):
            DEAD.append(t)
    print('dead', len(DEAD))
if 'j26' in sys.argv[3:]:
    b.FindFootprintByReference('J26').SetValue('PANEL FFC')
for t in DEAD: b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[2], b)
