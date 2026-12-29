import sys, pcbnew
# In2 south lanes get re-spaced for two more: lift the moat, channel and approach parts of the five east lanes and
# the fpga-side part of fmc_d18 (the stm32 columns and the ball-field ends that stay are kept or dropped with the ball moves)
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
five = ('FMC_NE1', 'FMC_CLK', 'FMC_D26', 'FMC_D23', 'FMC_D25')
dead = []
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]
    if t.Type() == pcbnew.PCB_VIA_T or t.GetLayerName() != 'In2.Cu': continue
    xs = (mm(t.GetStart().x), mm(t.GetEnd().x)); ys = (mm(t.GetStart().y), mm(t.GetEnd().y))
    if n in five and (min(xs) < 149.85 and max(xs) > 130 and min(ys) > 104.4 or min(ys) >= 106.25 and min(xs) > 149): dead.append(t)
    elif n in five and max(xs) < 130 and min(ys) > 104.25: dead.append(t)
    elif n == 'FMC_D18' and max(xs) < 145.3: dead.append(t)
print('  rm', len(dead), 'In2 segments')
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
