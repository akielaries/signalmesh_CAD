import sys, pcbnew
# redund.py board net...: on the named nets remove every track (longest first) and then every via whose removal
# leaves the board's connectivity unchanged: loop branches and dead ends go, the connecting tree stays
b = pcbnew.LoadBoard(sys.argv[1]); nets = set(sys.argv[2:]); b.BuildConnectivity(); c0 = b.GetConnectivity().GetUnconnectedCount(False); n = 0
items = [t for t in b.GetTracks() if t.GetNetname().split('/')[-1] in nets]
tr = sorted([t for t in items if t.Type() != pcbnew.PCB_VIA_T], key=lambda t: -t.GetLength()); vs = [t for t in items if t.Type() == pcbnew.PCB_VIA_T]
for rnd in range(3):
    ch = 0
    for t in tr + vs:
        if t is None: continue
        b.Remove(t); b.BuildConnectivity()
        if b.GetConnectivity().GetUnconnectedCount(False) > c0: b.Add(t)
        else: n += 1; ch += 1; (tr if t in tr else vs)[(tr if t in tr else vs).index(t)] = None
    b.BuildConnectivity()
    if not ch: break
pcbnew.SaveBoard(sys.argv[1], b); print('removed', n, 'items')
