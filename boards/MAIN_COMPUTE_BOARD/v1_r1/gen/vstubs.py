import sys, json, re, pcbnew
# vstubs.py board drc.json base.json: remove newly dangling tracks and vias on signal nets one at a time, each
# checked with the board's own connectivity (pours filled): an item whose removal opens anything is put back
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP)')
d = json.load(open(sys.argv[2])); base = json.load(open(sys.argv[3]))
old = {i['uuid'] for v in base['violations'] if v['type'] in ('track_dangling', 'via_dangling') for i in v['items']}
bad = {i['uuid'] for v in d['violations'] if v['type'] in ('track_dangling', 'via_dangling') for i in v['items']} - old
b = pcbnew.LoadBoard(sys.argv[1])
ref = {t.m_Uuid.AsString(): t for t in b.GetTracks() if t.m_Uuid.AsString() in bad and not POWER.search(t.GetNetname().split('/')[-1]) and (t.Type() == pcbnew.PCB_VIA_T or t.GetLength() < 4000000)}
cand = list(ref)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); c0 = b.GetConnectivity().GetUnconnectedCount(False)
gone = []
for u in cand:
    t = ref[u]; b.Remove(t); b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0: b.Add(t); b.BuildConnectivity()
    else: gone.append(u)
b2 = pcbnew.LoadBoard(sys.argv[1])
for t in [t for t in b2.GetTracks() if t.m_Uuid.AsString() in gone]: b2.Remove(t)
pcbnew.SaveBoard(sys.argv[1], b2); print('removed', len(gone), 'of', len(cand), 'candidates; baseline open', c0)
