import sys, pcbnew
# led series resistors next to their leds; drops the long resistor-to-led routes
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; FM = pcbnew.FromMM
dead = [t for t in b.GetTracks() if t.GetNetname().split('/')[-1] in ('MCU_LED0_LED', 'MCU_LED1_LED')]
print('removed', len(dead), 'of which vias', sum(1 for t in dead if t.Type() == pcbnew.PCB_VIA_T))
for t in dead: b.Remove(t)
for ref, x in (('R38', 150.79), ('R39', 154.1)):
    f = b.FindFootprintByReference(ref); f.SetPosition(pcbnew.VECTOR2I(FM(x), FM(114.6))); f.SetOrientationDegrees(90)
    p = {q.GetNumber(): q for q in f.Pads()}
    if p['2'].GetPosition().y < p['1'].GetPosition().y: f.SetOrientationDegrees(270)
    print(ref, [(q.GetNumber(), q.GetNetname().split('/')[-1], round(mm(q.GetPosition().x), 2), round(mm(q.GetPosition().y), 2)) for q in f.Pads()])
# r38 label above the part, clear of the led outline
c = b.FindFootprintByReference('R38')
c.Reference().SetPosition(c.GetPosition() + pcbnew.VECTOR2I(0, FM(-1.45))); c.Reference().SetTextAngleDegrees(0)
pcbnew.SaveBoard(sys.argv[2], b)
