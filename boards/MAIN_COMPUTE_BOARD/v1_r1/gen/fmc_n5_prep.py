import sys, pcbnew
# lift the qspi_clk In2 hop and its via, and the fpga-side ends of fmc_a7 (In2) and fmc_d7 (In5), for re-laying
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
dead = []
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]; v = t.Type() == pcbnew.PCB_VIA_T
    xs = (mm(t.GetStart().x), mm(t.GetEnd().x)); ys = (mm(t.GetStart().y), mm(t.GetEnd().y))
    if n == 'QSPI_CLK' and (not v and t.GetLayerName() == 'In2.Cu' or v and abs(xs[0] - 160.8) < 0.03 and abs(ys[0] - 96.2) < 0.03 or not v and t.GetLayerName() == 'B.Cu' and max(ys) < 96.65): dead.append(t)
    if not v and (n == 'FMC_A7' and t.GetLayerName() == 'In2.Cu' and max(xs) < 134.65 or n == 'FMC_D7' and t.GetLayerName() == 'In5.Cu' and max(xs) < 149.45): dead.append(t)
print('  rm', len(dead), 'items')
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
