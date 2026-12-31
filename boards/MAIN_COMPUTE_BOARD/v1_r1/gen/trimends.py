import sys, json, re, math, pcbnew
# trimends.py board drc.json base.json: a newly dangling signal track that runs on past its last junction is
# cut back to that junction (the free overshoot is removed, nothing else moves)
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP)')
d = json.load(open(sys.argv[2])); base = json.load(open(sys.argv[3]))
old = {i['uuid'] for v in base['violations'] if v['type'] in ('track_dangling', 'via_dangling') for i in v['items']}
bad = {i['uuid'] for v in d['violations'] if v['type'] == 'track_dangling' for i in v['items']} - old
b = pcbnew.LoadBoard(sys.argv[1]); n = 0
for t in list(b.GetTracks()):
    if t.m_Uuid.AsString() not in bad or t.GetClass() != 'PCB_TRACK' or POWER.search(t.GetNetname().split('/')[-1]): continue
    s, e = (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y); dx, dy = e[0] - s[0], e[1] - s[1]; L2 = dx * dx + dy * dy
    if L2 == 0: continue
    pts = []
    for o in b.GetTracks():
        if o.GetNetCode() != t.GetNetCode() or o.m_Uuid == t.m_Uuid: continue
        if o.Type() == pcbnew.PCB_VIA_T: pts.append((o.GetPosition().x, o.GetPosition().y))
        elif o.GetLayer() == t.GetLayer(): pts += [(o.GetStart().x, o.GetStart().y), (o.GetEnd().x, o.GetEnd().y)]
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetCode() == t.GetNetCode() and p.IsOnLayer(t.GetLayer()): pts.append((p.GetPosition().x, p.GetPosition().y))
    par = []
    for x, y in pts:
        k = ((x - s[0]) * dx + (y - s[1]) * dy) / L2
        if -0.001 <= k <= 1.001 and math.hypot(x - s[0] - k * dx, y - s[1] - k * dy) < 3000: par.append((min(1, max(0, k)), x, y))
    if len(par) < 1: continue
    lo, hi = min(par), max(par); L = math.sqrt(L2)
    if lo[0] * L > 5000 and hi[0] > lo[0]: t.SetStart(pcbnew.VECTOR2I(int(lo[1]), int(lo[2]))); n += 1
    elif (1 - hi[0]) * L > 5000 and hi[0] > lo[0]: t.SetEnd(pcbnew.VECTOR2I(int(hi[1]), int(hi[2]))); n += 1
pcbnew.SaveBoard(sys.argv[1], b); print('trimmed', n, 'of', len(bad))
