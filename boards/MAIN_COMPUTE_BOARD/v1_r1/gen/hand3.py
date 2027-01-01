import sys
import pcbnew
# hand3.py <in> <out>: +12v on in5 near fb8, the v-shaped detour becomes straight down then one diagonal
b = pcbnew.LoadBoard(sys.argv[1])
V = lambda x, y: (int(round(x * 1e6)), int(round(y * 1e6)))
W = lambda p: pcbnew.VECTOR2I(p[0], p[1])
XY = lambda p: (p.x, p.y)
TR = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname().split('/')[-1] == '+12V' and t.GetLayerName() == 'In5.Cu']
def seg(a, c):
    for t in TR:
        if {XY(t.GetStart()), XY(t.GetEnd())} == {V(*a), V(*c)}:
            return t
    raise SystemExit('missing %s %s' % (a, c))
a = seg((80.275, 110.6), (81.825, 109.05))
c = seg((80.275, 110.6), (82.125, 112.45))
d = seg((82.125, 112.45), (83.975, 114.3))
a.SetStart(W(V(81.825, 109.05))); a.SetEnd(W(V(81.825, 112.15))); a.SetWidth(600000)
d.SetStart(W(V(81.825, 112.15))); d.SetEnd(W(V(83.975, 114.3))); d.SetWidth(600000)
b.Remove(c)
pcbnew.SaveBoard(sys.argv[2], b)
print('hand3 done')
