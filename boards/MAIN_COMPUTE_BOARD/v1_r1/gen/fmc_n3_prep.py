import sys, pcbnew
# lift the In2 hop of qspi_clk (re-laid one ball row north so row 95.0 is free for fmc_a3)
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
dead = [t for t in b.GetTracks() if t.GetNetname().split('/')[-1] == 'QSPI_CLK' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'In2.Cu']
print('  rm', len(dead), 'qspi_clk In2 segments')
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
