import sys, pcbnew
# qspi_clk off In2: lift its In2 run, move R61 under the flash beside the NCS via, drop R61's old via and stubs
b = pcbnew.LoadBoard(sys.argv[1]); mm, FM = pcbnew.ToMM, pcbnew.FromMM
def near(p, x, y, r=0.03): return abs(mm(p.x) - x) < r and abs(mm(p.y) - y) < r
dead = []
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]; a, e = t.GetStart(), t.GetEnd()
    if n == 'QSPI_CLK' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'In2.Cu': dead.append(t)
    if n == '+3V3' and t.Type() == pcbnew.PCB_VIA_T and near(t.GetPosition(), 161.5, 106.8): dead.append(t)
    if n == '+3V3' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'B.Cu' and near(a, 161.5, 107.59, 0.9) and near(e, 161.5, 107.59, 0.9) and abs(mm(a.x) - 161.5) < 0.03 and abs(mm(e.x) - 161.5) < 0.03: dead.append(t)
    if n == 'QSPI_NCS' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'B.Cu' and abs(mm(a.x) - 161.5) < 0.03 and abs(mm(e.x) - 161.5) < 0.03: dead.append(t)
for t in dead:
    a, e = t.GetStart(), t.GetEnd(); print('  rm', 'via' if t.Type() == pcbnew.PCB_VIA_T else t.GetLayerName(), t.GetNetname().split('/')[-1], round(mm(a.x), 2), round(mm(a.y), 2), round(mm(e.x), 2), round(mm(e.y), 2))
for t in dead: b.Remove(t)
f = b.FindFootprintByReference('R61')
f.SetPosition(pcbnew.VECTOR2I(FM(161.56), FM(110.8))); f.SetOrientationDegrees(f.GetOrientationDegrees() + 180)
f.Reference().SetPosition(pcbnew.VECTOR2I(FM(162.3), FM(113.1)))
print('R61', [(p.GetNumber(), p.GetNetname().split('/')[-1], round(mm(p.GetPosition().x), 2), round(mm(p.GetPosition().y), 2), round(mm(p.GetBoundingBox().GetWidth()), 2), round(mm(p.GetBoundingBox().GetHeight()), 2)) for p in f.Pads()])
pcbnew.SaveBoard(sys.argv[2], b)
