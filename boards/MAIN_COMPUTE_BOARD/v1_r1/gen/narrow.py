import sys, pcbnew
# usage: narrow.py <board> <width mm> <net> ...  (tracks wider than width come down to it)
b = pcbnew.LoadBoard(sys.argv[1]); w = int(float(sys.argv[2]) * 1e6); nets = set(sys.argv[3:])
n = 0
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() in nets and t.GetWidth() > w:
        t.SetWidth(w); n += 1
b.Save(sys.argv[1]); print('narrowed', n)
