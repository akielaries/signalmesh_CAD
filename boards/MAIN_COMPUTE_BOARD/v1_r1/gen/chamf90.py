import collections
import json
import math
import os
import re
import sys

import pcbnew

# chamf90.py <in> <out> <bans.json> <changes.json>: cut 90 degree corners of signal runs with a 45 degree piece
# a corner is a joint of two same-width tracks with no via, pad or branch; each leg is cut back by CH_D mm
# (or by the shorter leg, which then disappears). env CH_D, CH_SKIP (regex on the net), CH_KEEP (dumpk rows)
b = pcbnew.LoadBoard(sys.argv[1])
bans = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else []
MM = 1e6
D = float(os.environ.get('CH_D', '0.4')) * MM
SKIP = re.compile(os.environ.get('CH_SKIP', r'^DDR_|VREF_DDR|GTP|MEZZ|GBTCLK|USB|ETH_T|ETH_R|FFC_D|FFC_CLK|REFCLK|_TD_|_RD_|C2C|(_P|_N)\d*$|^(\+|-\d|GND|VTT|VCC|VBUS|VCAP)'))
sh = lambda n: n.split('/')[-1]
keep = collections.defaultdict(set)
if os.environ.get('CH_KEEP'):
    for k in json.load(open(os.environ['CH_KEEP'])):
        if k[0] == 'PCB_TRACK':
            keep[k[2]].add((round((k[3] + k[5]) / 2 / 1e4), round((k[4] + k[6]) / 2 / 1e4)))
T = [[t, sh(t.GetNetname()), t.GetLayer(), (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetWidth(), t.GetNet()]
     for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetLength() > 0]
fix = set()
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        fix.add((sh(t.GetNetname()), t.GetPosition().x, t.GetPosition().y))
for f in b.GetFootprints():
    for p in f.Pads():
        fix.add((sh(p.GetNetname()), p.GetPosition().x, p.GetPosition().y))
at = collections.defaultdict(list)
for r in T:
    at[(r[1], r[2], r[3])].append(r)
    at[(r[1], r[2], r[4])].append(r)
kept = lambda r: (round((r[3][0] + r[4][0]) / 2 / 1e4), round((r[3][1] + r[4][1]) / 2 / 1e4)) in keep[r[2]]
used, kill, add, log = set(), [], [], []
for (n, ly, p), rs in list(at.items()):
    if len(rs) != 2 or (n,) + p in fix or SKIP.search(n):
        continue
    r1, r2 = rs
    if r1[5] != r2[5] or id(r1) in used or id(r2) in used or kept(r1) or kept(r2):
        continue
    if any(math.hypot(p[0] / MM - bx, p[1] / MM - by) < 0.3 for bx, by in bans):
        continue
    a = r1[3] if r1[4] == p else r1[4]
    c = r2[3] if r2[4] == p else r2[4]
    la, lc = math.hypot(a[0] - p[0], a[1] - p[1]), math.hypot(c[0] - p[0], c[1] - p[1])
    dot = ((a[0] - p[0]) * (c[0] - p[0]) + (a[1] - p[1]) * (c[1] - p[1])) / (la * lc)
    if abs(dot) > 0.02:
        continue
    d = min(D, la, lc)
    if d < 15000:
        continue
    pa = a if d >= la - 1 else (int(round(p[0] + (a[0] - p[0]) / la * d)), int(round(p[1] + (a[1] - p[1]) / la * d)))
    pc = c if d >= lc - 1 else (int(round(p[0] + (c[0] - p[0]) / lc * d)), int(round(p[1] + (c[1] - p[1]) / lc * d)))
    # the new piece must be on a 0/45/90 axis after rounding
    dx, dy = abs(pa[0] - pc[0]), abs(pa[1] - pc[1])
    if not (dx < 3 or dy < 3 or abs(dx - dy) < 3):
        continue
    for r, far, q in ((r1, a, pa), (r2, c, pc)):
        if q == far:
            kill.append(r[0])
        else:
            r[3], r[4] = far, q
            r[0].SetStart(pcbnew.VECTOR2I(*far))
            r[0].SetEnd(pcbnew.VECTOR2I(*q))
    add.append((pa, pc, r1[5], ly, r1[6]))
    used.update((id(r1), id(r2)))
    log.append([n, b.GetLayerName(ly), p[0] / MM, p[1] / MM, d / MM])
for pa, pc, w, ly, net in add:
    s = pcbnew.PCB_TRACK(b)
    s.SetStart(pcbnew.VECTOR2I(*pa))
    s.SetEnd(pcbnew.VECTOR2I(*pc))
    s.SetWidth(w)
    s.SetLayer(ly)
    s.SetNet(net)
    b.Add(s)
for t in kill:
    b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(log, open(sys.argv[4], 'w'))
print('CHAMF90 corners cut', len(log), 'legs removed', len(kill))
