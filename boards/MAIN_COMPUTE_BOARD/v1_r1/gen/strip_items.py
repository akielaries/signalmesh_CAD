import gc, json, os, sys, pcbnew
# remove exactly the listed tracks and vias (the pieces a local repair cut out)
gc.disable(); gone = []
b = pcbnew.LoadBoard(sys.argv[1]); rm = json.load(open(sys.argv[3])); n = 0
def same(t, k):
    if k[0] == 'PCB_VIA':
        return t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == k[1] and abs(t.GetPosition().x - k[3]) < 3000 and abs(t.GetPosition().y - k[4]) < 3000
    if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() != k[1] or t.GetLayer() != k[2]: return False
    a, c = t.GetStart(), t.GetEnd()
    return (abs(a.x - k[3]) < 3000 and abs(a.y - k[4]) < 3000 and abs(c.x - k[5]) < 3000 and abs(c.y - k[6]) < 3000) or (abs(c.x - k[3]) < 3000 and abs(c.y - k[4]) < 3000 and abs(a.x - k[5]) < 3000 and abs(a.y - k[6]) < 3000)
bynet = {}
for k in rm: bynet.setdefault(k[1], []).append(k)
for t in list(b.GetTracks()):
    ks = bynet.get(t.GetNetname())
    if not ks: continue
    for k in ks:
        if same(t, k): b.Remove(t); gone.append(t); ks.remove(k); n += 1; break
left = sum(len(v) for v in bynet.values())
b.Save(sys.argv[2]); print('removed %d items, %d not found' % (n, left)); sys.stdout.flush(); os._exit(0)
