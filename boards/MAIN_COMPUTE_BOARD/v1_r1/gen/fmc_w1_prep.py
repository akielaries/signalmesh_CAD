import sys, pcbnew
# prep for fmc_d17: lift fmc_d16 (In5 lane, stm32 fan-out), fmc_d10's front lane west of the stm32 courtyard and
# the rdwr_b fan-out inside the ball field, so d16 can leave on the front and d17 takes the In5 row
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
def at(p, x, y, r=0.03): return abs(mm(p.x) - x) < r and abs(mm(p.y) - y) < r
dead = []
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]; v = t.Type() == pcbnew.PCB_VIA_T; a, e = t.GetStart(), t.GetEnd(); ly = t.GetLayerName()
    xs = (mm(a.x), mm(e.x))
    if n == 'FMC_D16' and (v and at(a, 152.8, 101.8) or not v and ly == 'In5.Cu' or not v and ly == 'F.Cu' and min(xs) > 150): dead.append(t)
    elif n == 'FMC_D10' and not v and ly == 'F.Cu' and max(xs) < 149.45: dead.append(t)
    elif n == 'FPGA_RDWR_B' and (v and at(a, 152.0, 102.6) or not v and ly in ('F.Cu', 'In2.Cu') and min(xs) > 149.85): dead.append(t)
print('  rm', len(dead), 'items')
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
