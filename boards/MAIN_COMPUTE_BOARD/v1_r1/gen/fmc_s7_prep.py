import sys, pcbnew
# prep for fmc_noe: drop the idle +3v3 via left from R70's old spot, lift R67's +3v3 via and stub (re-laid 0.5 south),
# lift the In2 parts of fmc_d23 and fmc_d25 inside the fpga courtyard (they shift one column east there so noe gets the last one)
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
def at(p, x, y, r=0.03): return abs(mm(p.x) - x) < r and abs(mm(p.y) - y) < r
dead = []
for t in b.GetTracks():
    n = t.GetNetname().split('/')[-1]; v = t.Type() == pcbnew.PCB_VIA_T; a, e = t.GetStart(), t.GetEnd()
    if n == '+3V3' and v and (at(a, 153.04, 109.48) or at(a, 154.16, 108.74)): dead.append(t); print('  via', mm(t.GetWidth(pcbnew.F_Cu)), mm(t.GetDrill()))
    if n == '+3V3' and not v and t.GetLayerName() == 'F.Cu' and (at(a, 154.73, 108.17) or at(e, 154.73, 108.17)): dead.append(t); print('  stub w', mm(t.GetWidth()))
    if n in ('FMC_D23', 'FMC_D25') and not v and t.GetLayerName() == 'In2.Cu' and min(mm(a.x), mm(e.x)) < 126 and max(mm(a.y), mm(e.y)) < 104.55: dead.append(t)
print('  rm', len(dead), 'items')
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
