import sys, json, collections, pcbnew
# port.py old.json new.json target out: apply the track/via difference old -> new onto target
co = collections.Counter(tuple(k) for k in json.load(open(sys.argv[1]))); cn = collections.Counter(tuple(k) for k in json.load(open(sys.argv[2])))
rem = co - cn; add = cn - co; miss = 0; t = pcbnew.LoadBoard(sys.argv[3]); have = collections.defaultdict(list)
for x in t.GetTracks():
    v = x.Type() == pcbnew.PCB_VIA_T
    have[(x.GetClass(), x.GetNetname(), 0 if v else x.GetLayer(), x.GetStart().x, x.GetStart().y, x.GetEnd().x, x.GetEnd().y, x.GetWidth(pcbnew.F_Cu) if v else x.GetWidth(), x.GetDrill() if v else 0)].append(x)
for k, c in rem.items():
    for _ in range(c):
        if have[k]: t.Remove(have[k].pop())
        else: miss += 1
na = 0
for k, c in add.items():
    for _ in range(c):
        if k[0] == 'PCB_VIA':
            y = pcbnew.PCB_VIA(t); y.SetPosition(pcbnew.VECTOR2I(k[3], k[4])); y.SetWidth(pcbnew.F_Cu, k[7]); y.SetDrill(k[8]); y.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        elif k[0] == 'PCB_TRACK':
            y = pcbnew.PCB_TRACK(t); y.SetStart(pcbnew.VECTOR2I(k[3], k[4])); y.SetEnd(pcbnew.VECTOR2I(k[5], k[6])); y.SetWidth(k[7]); y.SetLayer(k[2])
        else: miss += 1; continue
        y.SetNet(t.FindNet(k[1])); t.Add(y); na += 1
pcbnew.SaveBoard(sys.argv[4], t); print('removed', sum(rem.values()) - miss, 'missing', miss, 'added', na)
