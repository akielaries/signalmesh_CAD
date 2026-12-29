import sys, pcbnew
# lift fmc_d24's In5 run south of the stm32 courtyard (re-laid one moat line further south so d22 fits beside it)
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
dead = [t for t in b.GetTracks() if t.GetNetname().split('/')[-1] == 'FMC_D24' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'In5.Cu' and mm(t.GetStart().y) > 106.99 and mm(t.GetEnd().y) > 106.99 and mm(t.GetStart().x) > 149.4]
print('  rm', len(dead), 'fmc_d24 In5 segments')
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
