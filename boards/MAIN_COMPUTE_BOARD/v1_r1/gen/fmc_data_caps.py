import sys, pcbnew
# fmc step 1 prep: slide the channel decoupling caps south out of the bus lanes, with their vias and stubs
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; FM = pcbnew.FromMM
GROUPS = ((('C154', 'C159', 'C162'), (136.9, 97.8, 140.1, 101.3), 3.2, 6.0), (('C69',), (142.1, 100.1, 142.9, 101.9), 2.0, 4.8))
for refs, (x0, y0, x1, y1), dx, dy in GROUPS:
    inb = lambda p: x0 <= mm(p.x) <= x1 and y0 <= mm(p.y) <= y1
    n = 0
    for t in list(b.GetTracks()):
        if t.GetNetname().split('/')[-1] in ('+3V3', 'GND') and inb(t.GetStart()) and inb(t.GetEnd()):
            t.Move(pcbnew.VECTOR2I(FM(dx), FM(dy))); n += 1
    for r in refs:
        b.FindFootprintByReference(r).Move(pcbnew.VECTOR2I(FM(dx), FM(dy)))
    print(refs, 'moved with', n, 'copper items')
pcbnew.SaveBoard(sys.argv[2], b)
