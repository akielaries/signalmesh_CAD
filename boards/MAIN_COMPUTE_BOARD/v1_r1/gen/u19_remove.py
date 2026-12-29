import sys, pcbnew
# drop the second qspi flash u19 with its two caps, their copper, and the bank 2 fan-out; pull-up r61 moves to the ncs via
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; FM = pcbnew.FromMM
ALL = list(b.GetTracks()); dead = set()
gone = [b.FindFootprintByReference(r) for r in ('U19', 'C116', 'C117')]
boxes = []
for f in gone:
    for p in f.Pads():
        bb = p.GetBoundingBox()
        for l in p.GetLayerSet().CuStack(): boxes.append((bb.GetX(), bb.GetY(), bb.GetRight(), bb.GetBottom(), l, p.GetNetname()))
hit = lambda pt, ly, net: any(x0 <= pt.x <= x1 and y0 <= pt.y <= y1 and l == ly and n == net for x0, y0, x1, y1, l, n in boxes)
key = lambda p: (p.x, p.y)
for i, t in enumerate(ALL):
    n = t.GetNetname().split('/')[-1]
    if n.startswith('QSPI_BK2') or (n == 'QSPI_NCS' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'B.Cu'): dead.add(i)
    elif n == '+3V3' and abs(mm(t.GetStart().x) - 156.95) < 0.01 and 112.0 < mm(t.GetStart().y) < 112.8 and abs(mm(t.GetEnd().x) - 156.95) < 0.01: dead.add(i)
    elif t.Type() == pcbnew.PCB_VIA_T and n in ('+3V3', 'GND') and any(x0 <= t.GetPosition().x <= x1 and y0 <= t.GetPosition().y <= y1 and nn == t.GetNetname() for x0, y0, x1, y1, l, nn in boxes): dead.add(i)
    elif t.Type() != pcbnew.PCB_VIA_T and (hit(t.GetStart(), t.GetLayer(), t.GetNetname()) or hit(t.GetEnd(), t.GetLayer(), t.GetNetname())): dead.add(i)
# vias left with no track once the stubs are gone
ends = {}
for i, t in enumerate(ALL):
    if t.Type() != pcbnew.PCB_VIA_T:
        for p in (t.GetStart(), t.GetEnd()): ends.setdefault(key(p), []).append(i)
for i, t in enumerate(ALL):
    if t.Type() == pcbnew.PCB_VIA_T and i not in dead:
        tr = ends.get(key(t.GetPosition()), [])
        if tr and all(j in dead for j in tr): dead.add(i)
for i in sorted(dead):
    t = ALL[i]; print('  rm', t.GetNetname().split('/')[-1], t.GetClass()[4:], t.GetLayerName(), round(mm(t.GetStart().x), 2), round(mm(t.GetStart().y), 2), round(mm(t.GetEnd().x), 2), round(mm(t.GetEnd().y), 2))
for i in dead: b.Remove(ALL[i])
for f in gone: b.Remove(f)
u = b.FindFootprintByReference('U11')
for p in u.Pads():
    if p.GetNetname().split('/')[-1].startswith('QSPI_BK2'):
        nm = 'unconnected-(U11-%s-Pad%s)' % ({'A10': 'PG9', 'D8': 'PG14', 'N2': 'PH2', 'P2': 'PH3'}[p.GetNumber()], p.GetNumber()); ni = pcbnew.NETINFO_ITEM(b, nm); b.Add(ni); p.SetNet(ni); print(' ', nm)
r = b.FindFootprintByReference('R61'); r.SetPosition(pcbnew.VECTOR2I(FM(157.3), FM(109.9))); r.SetOrientationDegrees(90)
if {q.GetNumber(): q for q in r.Pads()}['1'].GetPosition().y > FM(109.9): r.SetOrientationDegrees(270)
print([(q.GetNumber(), q.GetNetname().split('/')[-1], round(mm(q.GetPosition().x), 2), round(mm(q.GetPosition().y), 2)) for q in r.Pads()])
pcbnew.SaveBoard(sys.argv[2], b)
