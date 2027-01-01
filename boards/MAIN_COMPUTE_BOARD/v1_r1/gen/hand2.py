import sys
import pcbnew
# hand2.py <in> <out>: ddr_ba2 junction triangle and the thin duplicate pg_1v8 track beside its main one
b = pcbnew.LoadBoard(sys.argv[1])
V = lambda x, y: (int(round(x * 1e6)), int(round(y * 1e6)))
W = lambda p: pcbnew.VECTOR2I(p[0], p[1])
XY = lambda p: (p.x, p.y)
TR = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
def seg(net, lay, a, c):
    for t in TR:
        if t.GetNetname().split('/')[-1] == net and t.GetLayerName() == lay and {XY(t.GetStart()), XY(t.GetEnd())} == {V(*a), V(*c)}:
            return t
    raise SystemExit('missing %s %s %s' % (net, a, c))
dup = [seg('PG_1V8', 'B.Cu', *p) for p in (((100.975, 111.3), (100.975, 112.3)), ((100.975, 112.3), (95.775, 117.5)), ((93.75, 117.5), (91.55, 119.7)), ((91.55, 119.7), (91.55, 121.2)), ((91.55, 121.2), (89.675, 123.075)))]
dia = seg('DDR_BA2', 'In2.Cu', (116.9, 120.8), (117.2, 120.5))
hor = seg('DDR_BA2', 'In2.Cu', (117.2, 120.5), (117.6, 120.5))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
c0 = b.GetConnectivity().GetUnconnectedCount(False)
n = 0
for g in (dup[:2], dup[2:]):
    for t in g:
        b.Remove(t)
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0:
        for t in g:
            b.Add(t)
        print('pg_1v8 group kept, removal opens the net')
    else:
        n += len(g)
# branch leaves the vertical at a right angle
b.Remove(dia)
if XY(hor.GetStart()) == V(117.2, 120.5):
    hor.SetStart(W(V(117.0, 120.5)))
else:
    hor.SetEnd(W(V(117.0, 120.5)))
b.BuildConnectivity()
print('pg_1v8 duplicate segments removed', n, 'open', c0, '->', b.GetConnectivity().GetUnconnectedCount(False))
pcbnew.SaveBoard(sys.argv[2], b)
