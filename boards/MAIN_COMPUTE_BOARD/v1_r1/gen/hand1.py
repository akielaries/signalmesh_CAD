import sys
import pcbnew
# hand1.py <in> <out>: two junctions where a track overshot the joint instead of meeting it
b = pcbnew.LoadBoard(sys.argv[1])
V = lambda x, y: (int(round(x * 1e6)), int(round(y * 1e6)))
W = lambda p: pcbnew.VECTOR2I(p[0], p[1])
TR = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
XY = lambda p: (p.x, p.y)
def seg(net, lay, a, c):
    for t in TR:
        if t.GetNetname().split('/')[-1] == net and t.GetLayerName() == lay:
            s, e = XY(t.GetStart()), XY(t.GetEnd())
            if (s == V(*a) and e == V(*c)) or (s == V(*c) and e == V(*a)):
                return t
    raise SystemExit('missing %s %s %s' % (net, a, c))
def move(t, old, new):
    if XY(t.GetStart()) == V(*old):
        t.SetStart(W(V(*new)))
    else:
        assert XY(t.GetEnd()) == V(*old)
        t.SetEnd(W(V(*new)))
# fmc_a13: run straight on, then one diagonal into the via centre
move(seg('FMC_A13', 'In2.Cu', (144.3, 106.8), (146.5, 106.8)), (146.5, 106.8), (146.8, 106.8))
t = seg('FMC_A13', 'In2.Cu', (146.5, 106.8), (147.1, 106.2))
t.SetStart(W(V(146.8, 106.8))); t.SetEnd(W(V(147.0, 106.6)))
b.Remove(seg('FMC_A13', 'In2.Cu', (147.0, 106.6), (147.1, 106.5)))
# eth_mdc: vertical carries on to the diagonal, the offset jog goes
move(seg('ETH_MDC', 'In5.Cu', (153.3, 93.2), (153.3, 92.8)), (153.3, 92.8), (153.3, 92.5))
move(seg('ETH_MDC', 'In5.Cu', (153.4, 92.6), (152.5, 91.7)), (153.4, 92.6), (153.3, 92.5))
b.Remove(seg('ETH_MDC', 'In5.Cu', (153.3, 92.8), (153.5, 92.6)))
pcbnew.SaveBoard(sys.argv[2], b)
print('hand fixes done')
