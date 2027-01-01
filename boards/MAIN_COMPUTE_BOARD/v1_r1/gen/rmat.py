import sys
import pcbnew
# rmat.py <in> <out> kind:net:x,y[:layer] ...: remove named vias or tracks (kind via or track, track matched by an end point)
b = pcbnew.LoadBoard(sys.argv[1])
n = 0
# read once: the track list comes back untyped after a removal
ALL = [(t, t.Type() == pcbnew.PCB_VIA_T, t.GetNetname().split('/')[-1]) for t in b.GetTracks()]
for spec in sys.argv[3:]:
    f = spec.split(':')
    x, y = map(float, f[2].split(','))
    near = lambda p: abs(p.x / 1e6 - x) < 0.003 and abs(p.y / 1e6 - y) < 0.003
    for t, v, net in ALL:
        if net != f[1]:
            continue
        if f[0] == 'via' and v and near(t.GetPosition()):
            b.Remove(t); n += 1
        elif f[0] == 'track' and not v and (near(t.GetStart()) or near(t.GetEnd())) and (len(f) < 4 or t.GetLayerName() == f[3]):
            print('RM track', t.GetLayerName(), t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6, t.GetWidth() / 1e6)
            b.Remove(t); n += 1
pcbnew.SaveBoard(sys.argv[2], b)
print('RM removed', n)
