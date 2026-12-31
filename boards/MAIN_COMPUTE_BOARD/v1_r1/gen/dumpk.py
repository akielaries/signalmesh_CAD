import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); out = []
for t in b.GetTracks():
    v = t.Type() == pcbnew.PCB_VIA_T
    out.append([t.GetClass(), t.GetNetname(), 0 if v else t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetWidth(pcbnew.F_Cu) if v else t.GetWidth(), t.GetDrill() if v else 0])
json.dump(out, open(sys.argv[2], 'w'))
