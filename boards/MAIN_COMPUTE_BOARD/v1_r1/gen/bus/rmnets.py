import pcbnew, sys, json
# remove all copper of the given nets inside a box
b = pcbnew.LoadBoard(sys.argv[1]); nets = set(json.load(open(sys.argv[2]))); x0, y0, x1, y1 = map(float, sys.argv[3:7])
k = 0
for t in list(b.GetTracks()):
    if t.GetNetname() in nets:
        p = t.GetPosition() if t.GetClass() == 'PCB_VIA' else t.GetStart()
        if x0 <= p.x / 1e6 <= x1 and y0 <= p.y / 1e6 <= y1:
            b.Remove(t); k += 1
b.Save(sys.argv[1]); print('removed', k)
