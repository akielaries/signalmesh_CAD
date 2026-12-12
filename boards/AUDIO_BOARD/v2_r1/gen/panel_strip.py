import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
ec = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
for d in ec: b.Remove(d)
b.Save(sys.argv[2]); print('removed', len(ec), 'edge shapes')
