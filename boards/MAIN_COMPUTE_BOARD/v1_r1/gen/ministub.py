import sys, json, pcbnew
# ministub.py in drc.json out: remove dangling tracks shorter than 0.06 mm named in the drc report
b = pcbnew.LoadBoard(sys.argv[1]); t = json.load(open(sys.argv[2])); FM = pcbnew.FromMM; n = 0
spots = [(v['items'][0]['pos']['x'], v['items'][0]['pos']['y']) for v in t['violations'] if v['type'] == 'track_dangling']
for tr in list(b.GetTracks()):
    if tr.Type() == pcbnew.PCB_VIA_T or tr.GetLength() > FM(0.06): continue
    for (x, y) in spots:
        if (abs(tr.GetStart().x - FM(x)) < 3000 and abs(tr.GetStart().y - FM(y)) < 3000) or (abs(tr.GetEnd().x - FM(x)) < 3000 and abs(tr.GetEnd().y - FM(y)) < 3000):
            b.Remove(tr); n += 1; break
pcbnew.SaveBoard(sys.argv[3], b); print('removed', n)
