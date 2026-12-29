import sys, pcbnew
# rdwr_b: drop the two moat vias, the back column and the front stubs at the stm32; R70 goes to the back at the fpga end
b = pcbnew.LoadBoard(sys.argv[1]); mm, FM = pcbnew.ToMM, pcbnew.FromMM
def at(p, x, y, r=0.03): return abs(mm(p.x) - x) < r and abs(mm(p.y) - y) < r
dead = []
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]; a, e = t.GetStart(), t.GetEnd(); v = t.Type() == pcbnew.PCB_VIA_T
    if n == 'FPGA_RDWR_B':
        if v and (at(t.GetPosition(), 150.75, 102.2) or at(t.GetPosition(), 150.75, 108.55)): dead.append(t)
        if not v and t.GetLayerName() == 'B.Cu' and mm(a.x) > 149: dead.append(t)
        if not v and t.GetLayerName() == 'F.Cu' and mm(a.x) > 149: dead.append(t)
    if n == '+3V3' and not v and t.GetLayerName() == 'F.Cu' and (at(a, 153.02, 108.55) or at(e, 153.02, 108.55) or at(a, 153.02, 109.46) and at(e, 153.04, 109.48)): dead.append(t)
for t in dead:
    a, e = t.GetStart(), t.GetEnd(); print('  rm', 'via' if t.Type() == pcbnew.PCB_VIA_T else t.GetLayerName(), t.GetNetname().split('/')[-1], round(mm(a.x), 2), round(mm(a.y), 2), round(mm(e.x), 2), round(mm(e.y), 2))
for t in dead: b.Remove(t)
f = b.FindFootprintByReference('R70')
f.SetPosition(pcbnew.VECTOR2I(FM(131.0), FM(104.0)))
if not f.IsFlipped(): f.Flip(f.GetPosition(), False)
f.SetOrientationDegrees(0)
pp = {p.GetNumber(): (round(mm(p.GetPosition().x), 2), round(mm(p.GetPosition().y), 2)) for p in f.Pads()}
if pp['1'][0] > pp['2'][0]: f.SetOrientationDegrees(180)
f.Reference().SetPosition(pcbnew.VECTOR2I(FM(131.0), FM(105.0)))
print('R70', f.GetLayerName(), [(p.GetNumber(), p.GetNetname().split('/')[-1], round(mm(p.GetPosition().x), 2), round(mm(p.GetPosition().y), 2)) for p in f.Pads()])
pcbnew.SaveBoard(sys.argv[2], b)
