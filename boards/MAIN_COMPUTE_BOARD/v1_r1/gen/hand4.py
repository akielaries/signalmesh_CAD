import sys
import pcbnew
# hand4.py <in> <out>: narrow the +12v_jack pieces that no longer clear h4 and a +3v3 via at 1.0 mm,
# and drop one of two gnd vias placed on top of each other
b = pcbnew.LoadBoard(sys.argv[1])
near = lambda p, x, y: abs(p.x / 1e6 - x) < 0.02 and abs(p.y / 1e6 - y) < 0.02
n = 0
for t in list(b.GetTracks()):
    if t.Type() == pcbnew.PCB_VIA_T:
        if t.GetNetname() == 'GND' and near(t.GetPosition(), 139.7, 71.7):
            b.Remove(t); n += 1
    elif t.GetNetname().split('/')[-1] == '+12V_JACK' and t.GetLayerName() == 'In2.Cu' and t.GetWidth() == 1000000:
        for a, c in (((183.52, 59.0), (185.17, 60.65)), ((185.17, 60.65), (192.62, 60.65)), ((93.19, 55.03), (95.23, 55.03))):
            if (near(t.GetStart(), *a) and near(t.GetEnd(), *c)) or (near(t.GetStart(), *c) and near(t.GetEnd(), *a)):
                t.SetWidth(600000); n += 1
pcbnew.SaveBoard(sys.argv[2], b)
print('hand4 items', n)
