import sys, pcbnew
# swap fpga balls of FMC_NBL2 (E17) and FMC_NBL3 (J17); rename the west copper, drop the old NBL2 layer hops
b = pcbnew.LoadBoard(sys.argv[1]); MM = 1e6
n2 = b.FindNet('FMC_NBL2'); n3 = b.FindNet('FMC_NBL3')
u = b.FindFootprintByReference('U100')
rows = []
for t in b.GetTracks():
    n = t.GetNetname()
    if n not in ('FMC_NBL2', 'FMC_NBL3'): continue
    if t.Type() == pcbnew.PCB_VIA_T: rows.append((t, n, 'via', t.GetPosition().x / MM, t.GetPosition().x / MM, t.GetPosition().y / MM))
    else: rows.append((t, n, t.GetLayerName(), min(t.GetStart().x, t.GetEnd().x) / MM, max(t.GetStart().x, t.GetEnd().x) / MM, t.GetStart().y / MM))
for p in u.Pads():
    if p.GetNumber() == 'E17': p.SetNet(n3)
    if p.GetNumber() == 'J17': p.SetNet(n2)
kill = []; ren = 0
for t, n, ly, xa, xb, y in rows:
    if n == 'FMC_NBL2':
        if xb <= 137.11 and ly in ('F.Cu', 'In5.Cu', 'via'): t.SetNet(n3); ren += 1      # e17 escape
        elif xa >= 154.0: pass                                                           # east in5 leg and ball end stay
        else: kill.append(t)                                                             # b lane, hops, vias
    else:
        if xb <= 151.41: t.SetNet(n2); ren += 1                                          # j17 lane to the stm32 edge
        elif ly == 'In5.Cu' and xb <= 152.21: kill.append(t)
for t in kill: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b); print('NBLSWAP renamed', ren, 'removed', len(kill))
