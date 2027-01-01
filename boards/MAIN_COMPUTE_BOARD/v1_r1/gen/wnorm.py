import collections
import json
import math
import re
import sys

import pcbnew

# wnorm.py <in> <out> <levels.json> <changes.json>: one width per run of track
# a run is the chain of segments between pads, vias and branches, outside the bga escape areas
# power: widest width that at least 30% of the run already has, stepping down a ladder on drc trouble
# signals: the width most of the run has, else the other one; pairs: one width per pair and layer or no change
SRC, DST, LV, CHG = sys.argv[1:5]
MM = 1000000
LAD = [2.0, 1.0, 0.6, 0.4, 0.25, 0.2, 0.15, 0.127, 0.1]
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
PAIR = re.compile(r'^(.*?)(_P|_N|DP|DM|_DP|_DM|P|N)$')
levels = json.load(open(LV))
b = pcbnew.LoadBoard(SRC)
boxes = [f.GetCourtyard(f.GetLayer()).BBox() for f in b.GetFootprints() if f.GetReference() in ('U100', 'U21', 'U11')]
areas = [z.Outline() for z in b.Zones() if z.GetIsRuleArea() and z.GetZoneName() in ('FPGA_ESC', 'STM32_ESC')]


def inside(x, y):
    p = pcbnew.VECTOR2I(int(x), int(y))
    return any(bb.Contains(p) for bb in boxes)


def inesc(x, y):
    p = pcbnew.VECTOR2I(int(x), int(y))
    return any(a.Contains(p) for a in areas)


at = collections.defaultdict(list)
vias = collections.defaultdict(list)
segs = []
names = set()
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        vias[t.GetNetCode()].append((t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu)))
    elif t.GetClass() == 'PCB_TRACK' and t.GetLength() > 0:
        s, e = (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)
        if inside(*s) or inside(*e) or inside((s[0] + e[0]) / 2, (s[1] + e[1]) / 2):
            continue
        i = len(segs)
        segs.append((t, t.GetNetCode(), t.GetLayer(), s, e, t.GetWidth(), t.GetLength(), t.GetNetname().split('/')[-1], inesc(*s) or inesc(*e)))
        names.add(segs[-1][7])
        at[(t.GetNetCode(), t.GetLayer(), s)].append(i)
        at[(t.GetNetCode(), t.GetLayer(), e)].append(i)
pads = collections.defaultdict(list)
for p in b.GetPads():
    pads[p.GetNetCode()].append(p)


def base(n):
    m = PAIR.match(n)
    if not m:
        return None
    for a, c in (('_P', '_N'), ('DP', 'DM'), ('_DP', '_DM'), ('P', 'N')):
        if m.group(2) in (a, c) and (m.group(1) + (c if m.group(2) == a else a)) in names:
            return m.group(1)
    return None


par = list(range(len(segs)))
def find(i):
    while par[i] != i:
        par[i] = par[par[i]]
        i = par[i]
    return i
for (nc, lay, p), lst in at.items():
    if len(lst) != 2:
        continue
    if any(math.hypot(x - p[0], y - p[1]) < w / 2 for x, y, w in vias[nc]) or any(q.IsOnLayer(lay) and q.HitTest(pcbnew.VECTOR2I(p[0], p[1])) for q in pads[nc]):
        continue
    par[find(lst[0])] = find(lst[1])
groups = collections.defaultdict(list)
for i, s in enumerate(segs):
    bs = base(s[7])
    if bs is not None:
        if not s[8]:
            groups[('pair', bs, s[2])].append(i)
    else:
        groups[('run', find(i))].append(i)
changes = []
stat = collections.Counter()
for g, ids in groups.items():
    ws = collections.Counter()
    for i in ids:
        ws[segs[i][5]] += segs[i][6]
    if len(ws) < 2:
        continue
    tot = sum(ws.values())
    name = segs[ids[0]][7]
    if name in ('+12V_JACK', '12V_FUSED'):
        continue
    first = min((segs[i][3] + segs[i][4]) for i in ids)
    lay = b.GetLayerName(segs[ids[0]][2])
    if g[0] == 'pair':
        key = 'pair|%s|%s' % (g[1], lay)
        lad = [max(ws, key=ws.get)]
        kind = 'pair'
    elif POWER.search(name):
        key = '%s|%s|%d,%d' % (name, lay, first[0], first[1])
        top = max(w for w in ws if sum(v for u, v in ws.items() if u >= w) >= 0.3 * tot)
        lad = [top] + [int(w * MM) for w in LAD if min(ws) < int(w * MM) < top] + [min(ws)]
        kind = 'power'
    else:
        key = '%s|%s|%d,%d' % (name, lay, first[0], first[1])
        maj = max(ws, key=ws.get)
        out = collections.Counter()
        for i in ids:
            if not segs[i][8]:
                out[segs[i][5]] += segs[i][6]
        lad = [maj, ('split', max(out, key=out.get) if out else min(ws), min(ws))]
        kind = 'signal'
    lv = levels.get(key, 0)
    if lv >= len(lad):
        stat[kind + ' left as is'] += 1
        continue
    w0 = lad[lv]
    stat[kind + (' one neck at the escape area' if isinstance(w0, tuple) else ' made uniform')] += 1
    for i in ids:
        s = segs[i]
        w = (w0[2] if s[8] else w0[1]) if isinstance(w0, tuple) else w0
        if s[5] != w:
            s[0].SetWidth(int(w))
        changes.append({'k': key, 'seg': [s[3][0], s[3][1], s[4][0], s[4][1]]})
json.dump(changes, open(CHG, 'w'))
pcbnew.SaveBoard(DST, b)
print('wnorm', dict(stat))
