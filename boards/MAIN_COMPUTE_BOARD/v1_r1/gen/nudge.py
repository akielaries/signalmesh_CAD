import sys, pcbnew
# nudge.py in out net x y dx dy: move a via and every same-net track end on it
b = pcbnew.LoadBoard(sys.argv[1]); net = sys.argv[3]; x, y, dx, dy = map(float, sys.argv[4:8]); FM = pcbnew.FromMM; n = 0
hit = lambda p: abs(p.x - FM(x)) < 2000 and abs(p.y - FM(y)) < 2000
new = pcbnew.VECTOR2I(FM(x + dx), FM(y + dy))
for t in b.GetTracks():
    if t.GetNetname().split('/')[-1] != net: continue
    if t.Type() == pcbnew.PCB_VIA_T:
        if hit(t.GetPosition()): t.SetPosition(new); n += 1
    else:
        if hit(t.GetStart()): t.SetStart(new); n += 1
        if hit(t.GetEnd()): t.SetEnd(new); n += 1
pcbnew.SaveBoard(sys.argv[2], b); print('moved', n)
