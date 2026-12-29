import sys, pcbnew
# swap U18 (WSON-8 1 Gbit) for a 24-ball bga 2 Gbit nor and clear the copper that ended on the old pads
b = pcbnew.LoadBoard(sys.argv[1]); mm, FM = pcbnew.ToMM, pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(FM(x), FM(y))
CX, CY = 161.0, 111.05
BALLS = {'B2': 'QSPI_CLK', 'B3': 'GND', 'B4': '+3V3', 'C2': 'QSPI_NCS', 'C4': 'QSPI_BK1_IO2',
         'D2': 'QSPI_BK1_IO1', 'D3': 'QSPI_BK1_IO0', 'D4': 'QSPI_BK1_IO3'}
short = lambda t: t.GetNetname().split('/')[-1]
net = {}
for n in b.GetNetsByName():
    net[str(n).split('/')[-1]] = b.GetNetsByName()[n]
def near(p, x, y, r=0.03): return abs(mm(p.x) - x) < r and abs(mm(p.y) - y) < r
dead = []
for t in b.GetTracks():
    n = short(t); s, e = t.GetStart(), t.GetEnd(); via = t.Type() == pcbnew.PCB_VIA_T
    ly = '' if via else t.GetLayerName()
    if n.startswith('QSPI_BK1_IO') and mm(s.y) >= 106.29 and mm(e.y) >= 106.29: dead.append(t)
    elif n == 'QSPI_NCS' and (ly in ('In5.Cu', 'B.Cu') or mm(s.y) > 106): dead.append(t)
    elif n == 'QSPI_CLK' and (mm(s.y) > 107.6 and mm(e.y) > 107.6): dead.append(t)
    elif n == '+3V3' and (near(s, 157.3, 110.41) or near(s, 157.3, 111.2) or (abs(mm(s.x) - 163.75) < 0.03 and 108.5 < mm(s.y) < 109.3) or (via and near(s, 168.77, 112.75))): dead.append(t)
    elif n == 'GND' and ((156.2 < mm(s.x) < 160.1 and 110.4 < mm(s.y) < 113.1 and 156.2 < mm(e.x) < 160.1 and 110.4 < mm(e.y) < 113.1) or (via and (near(s, 169.73, 112.75) or near(s, 168.5, 111.52)))): dead.append(t)
    elif n == 'USBH_DM' and ly == 'F.Cu' and mm(max(s.y, e.y)) > 106.7 and mm(max(s.x, e.x)) > 155.7: dead.append(t)
for t in dead:
    s, e = t.GetStart(), t.GetEnd()
    print('  rm', 'via' if t.Type() == pcbnew.PCB_VIA_T else t.GetLayerName(), short(t), round(mm(s.x), 2), round(mm(s.y), 2), round(mm(e.x), 2), round(mm(e.y), 2))
for t in dead: b.Remove(t)
# trim the lane ends under the stm32 so the new bends start on them
TRIM = {('QSPI_BK1_IO1', 155.6): 105.6, ('QSPI_BK1_IO2', 156.4): 105.8}
dm = []
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: continue
    k = (short(t), round(mm(t.GetEnd().x), 2))
    if t.GetLayerName() == 'B.Cu' and k in TRIM and near(t.GetEnd(), k[1], 106.3): t.SetEnd(V(k[1], TRIM[k]))
    if short(t) == 'USBH_DM' and t.GetLayerName() == 'F.Cu' and near(t.GetStart(), 161.2, 105.4) and near(t.GetEnd(), 161.2, 106.6): dm.append(t)
for t in dm[1:]: b.Remove(t)
dm[0].SetEnd(V(161.2, 106.3))

old = b.FindFootprintByReference('U18')
new = pcbnew.FootprintLoad('/usr/share/kicad/footprints/Package_BGA.pretty', 'BGA-24_6x8mm_Layout5x5_P1.0mm')
new.SetFPID(pcbnew.LIB_ID('Package_BGA', 'BGA-24_6x8mm_Layout5x5_P1.0mm'))
new.SetReference('U18'); new.SetValue('MX66L2G45GXRI00')
new.SetPath(old.GetPath()); new.SetSheetname(old.GetSheetname()); new.SetSheetfile(old.GetSheetfile())
new.SetField('LCSC', 'C2802777')
for f in new.GetFields():
    if f.GetName() == 'LCSC': f.SetVisible(False)
b.Add(new)
new.SetPosition(V(CX, CY))
for ang in (90, 270):
    new.SetOrientationDegrees(ang)
    p = [q for q in new.Pads() if q.GetNumber() == 'B2'][0].GetPosition()
    if near(p, CX + 1, CY - 1): break
else: raise SystemExit('no rotation puts B2 north-east')
for q in new.Pads():
    if q.GetNumber() in BALLS: q.SetNet(net[BALLS[q.GetNumber()]])
new.Reference().SetPosition(V(CX + 5.6, CY)); new.Reference().SetTextAngleDegrees(90)
b.Remove(old)
def put(ref, x, y, ang, back):
    c = b.FindFootprintByReference(ref)
    if c.IsFlipped() != back: c.Flip(c.GetPosition(), False)
    c.SetPosition(V(x, y)); c.SetOrientationDegrees(ang)
    print(ref, [(q.GetNumber(), short(q), round(mm(q.GetPosition().x), 2), round(mm(q.GetPosition().y), 2)) for q in c.Pads()])
# c96 moves 0.2 south to clear the bga courtyard; its looped stubs are replaced in the routing step
c96 = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'F.Cu' and short(t) in ('+3V3', 'GND')
       and all(160.5 < mm(p.x) < 164.5 and 115.2 < mm(p.y) < 116.8 for p in (t.GetStart(), t.GetEnd()))]
print('c96 stubs removed', len(c96))
for t in c96: b.Remove(t)
put('C96', 162.25, 115.95, b.FindFootprintByReference('C96').GetOrientationDegrees(), False)
put('C114', 163.5, 111.05, 90, True)
put('C115', 164.6, 111.05, 90, True)
put('R61', 161.5, 108.1, 90, True)
print('U18', new.GetOrientationDegrees(), [(q.GetNumber(), short(q), round(mm(q.GetPosition().x), 2), round(mm(q.GetPosition().y), 2)) for q in new.Pads() if q.GetNumber() in BALLS or q.GetNumber() in ('A4', 'A5', 'A2', 'E1')])
pcbnew.SaveBoard(sys.argv[2], b)
