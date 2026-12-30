import json, sys, pcbnew
# add a list of dumped track/via items to a board
b = pcbnew.LoadBoard(sys.argv[1]); n = 0
for cls, net, layer, sx, sy, ex, ey, w, drill in json.load(open(sys.argv[2])):
    ni = b.FindNet(net)
    if ni is None: continue
    if cls == 'PCB_VIA':
        t = pcbnew.PCB_VIA(b); t.SetPosition(pcbnew.VECTOR2I(sx, sy)); t.SetWidth(pcbnew.F_Cu, w); t.SetDrill(drill)
    elif cls == 'PCB_TRACK':
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(sx, sy)); t.SetEnd(pcbnew.VECTOR2I(ex, ey)); t.SetWidth(w); t.SetLayer(layer)
    else: continue
    t.SetNet(ni); b.Add(t); n += 1
b.Save(sys.argv[3]); print('added', n)
