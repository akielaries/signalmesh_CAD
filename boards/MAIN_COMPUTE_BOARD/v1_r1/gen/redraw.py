import sys
import pcbnew
# redraw.py <in> <out> <net> <layer> <width mm> <x0,y0,x1,y1 box> <x,y> <x,y> ...: remove the net's tracks on
# that layer lying wholly inside the box and lay one polyline in their place
SRC, DST, NET, LY, W, BOX = sys.argv[1:7]
pts = [tuple(float(v) for v in a.split(',')) for a in sys.argv[7:]]
x0, y0, x1, y1 = [float(v) for v in BOX.split(',')]
b = pcbnew.LoadBoard(SRC)
ins = lambda p: x0 <= p.x / 1e6 <= x1 and y0 <= p.y / 1e6 <= y1
old = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetNetname().split('/')[-1] == NET and t.GetLayerName() == LY and ins(t.GetStart()) and ins(t.GetEnd())]
net = old[0].GetNet()
for t in old:
    b.Remove(t)
for a, z in zip(pts, pts[1:]):
    s = pcbnew.PCB_TRACK(b)
    s.SetStart(pcbnew.VECTOR2I(int(round(a[0] * 1e6)), int(round(a[1] * 1e6))))
    s.SetEnd(pcbnew.VECTOR2I(int(round(z[0] * 1e6)), int(round(z[1] * 1e6))))
    s.SetWidth(int(float(W) * 1e6)); s.SetLayer(b.GetLayerID(LY)); s.SetNet(net)
    b.Add(s)
pcbnew.SaveBoard(DST, b)
print('REDRAW', NET, 'removed', len(old), 'added', len(pts) - 1)
