import sys, pcbnew
# prep for fmc_d19: lift the start of rdwr_b's In2 lane (moat via to the 102.5 line) so it can step off row 102.2
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
dead = [t for t in b.GetTracks() if t.GetNetname().split('/')[-1] == 'FPGA_RDWR_B' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'In2.Cu' and max(mm(t.GetStart().x), mm(t.GetEnd().x)) > 149.0]
print('  rm', len(dead), 'items')
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
