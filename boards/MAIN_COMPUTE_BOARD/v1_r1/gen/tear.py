import sys
import pcbnew
# tear.py <in> <out>: switch teardrops on for vias and for pads outside the bgas
b = pcbnew.LoadBoard(sys.argv[1])
nv = npd = 0
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        t.SetTeardropsEnabled(True); nv += 1
for f in b.GetFootprints():
    if f.GetReference() in ('U100', 'U21', 'U11', 'U18'):
        continue
    for p in f.Pads():
        if p.GetNetCode() > 0:
            p.SetTeardropsEnabled(True); npd += 1
pcbnew.SaveBoard(sys.argv[2], b)
print('teardrops enabled on vias', nv, 'pads', npd)
