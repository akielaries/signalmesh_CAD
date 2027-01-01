import collections
import json
import math
import re
import sys

import pcbnew

# chamfer.py <in> <out> <bans.json> <changes.json>: square off 45 degree corners
# the shorter leg leaves the longer one at a right angle a little way back from the tip; a tip that
# reaches nothing else is cut off. coupled pairs and joints buried in a pad or via are left alone
SRC, DST, BANS, CHG = sys.argv[1:5]
MM = 1000000
R = 300000
SKIP = re.compile(r'(GTP\d|GTP_REFCLK|MEZZ|GBTCLK|REFCLK|USB|ETH_[TR]X|_TD_|_RD_|FFC_D\d|DDR_DQS|DDR_CK|C2C|RS485_[AB]$|FPGA_PROGRAM_B|DDR_A11$)')
bans = set(json.load(open(BANS)))
b = pcbnew.LoadBoard(SRC)
at = collections.defaultdict(list)
vias = collections.defaultdict(list)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        vias[t.GetNetCode()].append((t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu)))
    elif t.GetClass() == 'PCB_TRACK' and t.GetLength() > 0:
        for p in ((t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)):
            at[(t.GetNetCode(), t.GetLayer(), p)].append(t)
pads = collections.defaultdict(list)
for p in b.GetPads():
    pads[p.GetNetCode()].append(p)
names = {t.GetNetCode(): t.GetNetname().split('/')[-1] for t in b.GetTracks()}
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
c0 = b.GetConnectivity().GetUnconnectedCount(False)
XY = lambda q: (q.x, q.y)
W = lambda q: pcbnew.VECTOR2I(int(round(q[0])), int(round(q[1])))
far = lambda t, p: XY(t.GetEnd()) if XY(t.GetStart()) == p else XY(t.GetStart())


def setnear(t, p, q):
    if XY(t.GetStart()) == p:
        t.SetStart(W(q))
    else:
        t.SetEnd(W(q))


changes = []
done = set()
for (nc, lay, p), lst in list(at.items()):
    name = names.get(nc, '')
    k = '%d,%d,%d,%d,%d' % (p[0], p[1], p[0], p[1], lay)
    if SKIP.search(name) or k in bans or len(lst) != 2 or any(id(t) in done for t in lst):
        continue
    t1, t2 = sorted(lst, key=lambda t: -t.GetLength())
    a, q = far(t1, p), far(t2, p)
    l1, l2 = math.hypot(a[0] - p[0], a[1] - p[1]), math.hypot(q[0] - p[0], q[1] - p[1])
    d1 = ((a[0] - p[0]) / l1, (a[1] - p[1]) / l1)
    d2 = ((q[0] - p[0]) / l2, (q[1] - p[1]) / l2)
    ang = math.degrees(math.acos(max(-1, min(1, d1[0] * d2[0] + d1[1] * d2[1]))))
    if not 44.5 < ang < 45.5:
        continue
    r = min(l2, R)
    f = r * math.cos(math.radians(45))
    if r < 150000 or f > l1 - 50000:
        continue
    cover = [w / 2 for x, y, w in vias[nc] if math.hypot(x - p[0], y - p[1]) < w / 2]
    inpad = [pd for pd in pads[nc] if pd.IsOnLayer(lay) and pd.HitTest(W(p))]
    F = (p[0] + d1[0] * f, p[1] + d1[1] * f)
    Rp = (p[0] + d2[0] * r, p[1] + d2[1] * r)
    if cover or inpad:
        # only worth it when the wedge shows outside the pad or via
        if (cover and r <= max(cover) + 50000) or any(pd.HitTest(W(Rp)) for pd in inpad):
            continue
    new = None
    s1, e1, s2, e2 = t1.GetStart(), t1.GetEnd(), t2.GetStart(), t2.GetEnd()
    if r < l2:
        setnear(t2, p, Rp)
        new = pcbnew.PCB_TRACK(b)
        new.SetStart(W(F)); new.SetEnd(W(Rp)); new.SetWidth(t2.GetWidth()); new.SetLayer(lay); new.SetNetCode(nc)
        b.Add(new)
    else:
        setnear(t2, p, F)
    if not cover and not inpad:
        setnear(t1, p, F)
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0:
        t1.SetStart(s1); t1.SetEnd(e1); t2.SetStart(s2); t2.SetEnd(e2)
        if new:
            b.Remove(new)
        continue
    done.update((id(t1), id(t2)))
    changes.append({'k': k, 'what': 'ch', 'net': name, 'seg': [p[0], p[1], p[0], p[1]], 'layer': b.GetLayerName(lay)})
json.dump(changes, open(CHG, 'w'))
pcbnew.SaveBoard(DST, b)
print('corners squared', len(changes), collections.Counter(c['net'] for c in changes).most_common(40))
