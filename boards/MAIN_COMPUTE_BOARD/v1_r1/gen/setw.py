import sys
import pcbnew
# setw.py <in> <out> net:layer:width_mm ...: set every track of a net on one layer to one width
b = pcbnew.LoadBoard(sys.argv[1])
for spec in sys.argv[3:]:
    net, ly, w = spec.rsplit(':', 2)
    n = 0
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_TRACK' and t.GetNetname().split('/')[-1] == net and t.GetLayerName() == ly and t.GetWidth() != int(float(w) * 1e6):
            t.SetWidth(int(float(w) * 1e6)); n += 1
    print('SETW', net, ly, w, n)
pcbnew.SaveBoard(sys.argv[2], b)
