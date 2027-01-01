import sys, pcbnew
# vstat.py board [net...]: board via count, total track length, vias of the named nets
b = pcbnew.LoadBoard(sys.argv[1]); nets = sys.argv[2:]; v = 0; L = 0.0; c = dict.fromkeys(nets, 0)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        v += 1; n = t.GetNetname().split('/')[-1]
        if n in c: c[n] += 1
    else: L += t.GetLength() / 1e6
print('STAT', v, round(L), sum(c.values()))
