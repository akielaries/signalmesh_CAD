import sys, pcbnew
# vcap rework step 1: drop the long vcap links, keep the ball stubs, move the two caps to the package edge
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; F = pcbnew.FromMM
KEEP = ((150.8, 100.5, 152.2, 101.5), (164.3, 97.3, 164.5, 97.8), (161.9, 105.3, 162.3, 105.5))
inb = lambda p: any(k[0] <= mm(p.x) <= k[2] and k[1] <= mm(p.y) <= k[3] for k in KEEP)
dead = [t for t in b.GetTracks() if t.GetNetname().split('/')[-1] == 'VCAP' and not (inb(t.GetStart()) and inb(t.GetEnd()))]
print('removed vcap items', len(dead))
for t in dead: b.Remove(t)
for ref, x, y in (('C76', 167.4, 97.72), ('C77', 167.4, 106.35)):
    f = b.FindFootprintByReference(ref); f.SetPosition(pcbnew.VECTOR2I(F(x), F(y))); f.SetOrientationDegrees(0)
    p = {q.GetNumber(): q for q in f.Pads()}
    if p['1'].GetPosition().x > p['2'].GetPosition().x: f.SetOrientationDegrees(180)
    print(ref, [(q.GetNumber(), q.GetNetname().split('/')[-1], round(mm(q.GetPosition().x), 2), round(mm(q.GetPosition().y), 2)) for q in f.Pads()])
pcbnew.SaveBoard(sys.argv[2], b)
