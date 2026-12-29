import sys, pcbnew
# ffc_io prep: drop the redundant front +1V8 links between the fpga top row and J20 (the vias stay tied on inner layers)
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
ALL = [t for t in b.GetTracks() if t.GetNetname().split('/')[-1] == '+1V8' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'F.Cu']
vias = {(t.GetPosition().x, t.GetPosition().y) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname().split('/')[-1] == '+1V8'}
pads = {(p.GetPosition().x, p.GetPosition().y) for f in b.GetFootprints() for p in f.Pads() if p.GetNetname().split('/')[-1] == '+1V8'}
ends = {}
for i, t in enumerate(ALL):
    for p in (t.GetStart(), t.GetEnd()): ends.setdefault((p.x, p.y), []).append(i)
dead = set(); front = [k for k in ends if 124.9 < mm(k[0]) < 133.0 and 79.5 < mm(k[1]) < 82.3]
seen = set()
while front:
    k = front.pop()
    if k in seen: continue
    seen.add(k)
    for i in ends.get(k, []):
        if i in dead: continue
        dead.add(i); t = ALL[i]
        for p in (t.GetStart(), t.GetEnd()):
            q = (p.x, p.y)
            # stop at vias, pads and branch points
            if q not in seen and q not in vias and q not in pads and len(ends[q]) <= 2: front.append(q)
for i in sorted(dead):
    t = ALL[i]; print('  rm +1V8 F', round(mm(t.GetStart().x), 2), round(mm(t.GetStart().y), 2), round(mm(t.GetEnd().x), 2), round(mm(t.GetEnd().y), 2))
for i in dead: b.Remove(ALL[i])
pcbnew.SaveBoard(sys.argv[2], b)
