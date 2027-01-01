import collections
import math
import re
import sys

import pcbnew

# wsurvey.py <board>: joints where a track changes width mid-run (two segments, no pad or via there)
b = pcbnew.LoadBoard(sys.argv[1])
MM = 1e6
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
at = collections.defaultdict(list)
vias = collections.defaultdict(list)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        vias[t.GetNetCode()].append((t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu)))
    elif t.GetClass() == 'PCB_TRACK':
        for p in ((t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)):
            at[(t.GetNetCode(), t.GetLayer(), p)].append(t)
pads = collections.defaultdict(list)
for p in b.GetPads():
    pads[p.GetNetCode()].append(p)
cy = [(f.GetReference(), f.GetCourtyard(f.GetLayer()).BBox()) for f in b.GetFootprints() if f.GetReference() in ('U100', 'U21', 'U11')]
sig = collections.Counter(); pw = collections.Counter(); ex = collections.defaultdict(list); inbga = 0
for (nc, lay, p), lst in at.items():
    if len(lst) != 2 or lst[0].GetWidth() == lst[1].GetWidth():
        continue
    if any(math.hypot(x - p[0], y - p[1]) < w / 2 for x, y, w in vias[nc]) or any(q.IsOnLayer(lay) and q.HitTest(pcbnew.VECTOR2I(p[0], p[1])) for q in pads[nc]):
        continue
    name = lst[0].GetNetname().split('/')[-1]
    if any(bb.Contains(pcbnew.VECTOR2I(p[0], p[1])) for _, bb in cy):
        inbga += 1
        continue
    (pw if POWER.search(name) else sig)[name] += 1
    ex[name].append((b.GetLayerName(lay), round(p[0] / MM, 1), round(p[1] / MM, 1), sorted(t.GetWidth() / MM for t in lst)))
print('inside bga courtyards (neck-downs, skipped)', inbga)
print('signal width changes', sum(sig.values()), 'nets', len(sig), sig.most_common(45))
print('power width changes', sum(pw.values()), 'nets', len(pw), pw.most_common(30))
print('+12V', ex.get('+12V'))
wc = collections.Counter()
for n in sig:
    for e in ex[n]:
        wc[tuple(e[3])] += 1
print('signal width pairs', wc.most_common(15))
