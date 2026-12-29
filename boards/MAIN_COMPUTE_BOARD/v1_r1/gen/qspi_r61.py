import sys, pcbnew
# move the chip select pull-up next to the back flash pin 1 and drop its old +3V3 stubs and vias
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; F = pcbnew.FromMM
dead = []
for t in b.GetTracks():
    if t.GetNetname() != '+3V3': continue
    s, e = t.GetStart(), t.GetEnd()
    box = lambda p: 154.9 < mm(p.x) < 155.5 and 109.9 < mm(p.y) < 110.7
    if box(s) and box(e) and (t.Type() == pcbnew.PCB_VIA_T or t.GetLayerName() in ('B.Cu', 'F.Cu')): dead.append(t)
print('removed', len(dead))
for t in dead: b.Remove(t)
r = b.FindFootprintByReference('R61'); r.SetPosition(pcbnew.VECTOR2I(F(156.95), F(113.25))); r.SetOrientationDegrees(90)
p = {q.GetNumber(): q for q in r.Pads()}
if mm(p['1'].GetPosition().y) < 113.25: r.SetOrientationDegrees(270)
print([(q.GetNumber(), q.GetNetname().split('/')[-1], round(mm(q.GetPosition().x), 2), round(mm(q.GetPosition().y), 2)) for q in r.Pads()])
pcbnew.SaveBoard(sys.argv[2], b)
