import collections
import json
import math
import os
import re
import sys

import pcbnew

# debump.py <in> <out> <bans.json> <changes.json>: a signal run that leaves its line and comes back to the same
# line within DB_MAX mm (a v or a notch, up to 4 pieces) is replaced by the straight piece. no via, pad or branch
# may sit on the bump. env DB_MAX, DB_SKIP (regex), DB_KEEP (dumpk rows of copper that must stay)
b = pcbnew.LoadBoard(sys.argv[1])
bans = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else []
MM = 1e6
MAXLEN = float(os.environ.get('DB_MAX', '3.0'))
SKIP = re.compile(os.environ.get('DB_SKIP', r'^DDR_|VREF_DDR|GTP|MEZZ|GBTCLK|USB|ETH_T|ETH_R|FFC_D|FFC_CLK|REFCLK|_TD_|_RD_|C2C|(_P|_N)\d*$|^(\+|-\d|GND|VTT|VCC|VBUS|VCAP)'))
sh = lambda n: n.split('/')[-1]
keep = collections.defaultdict(set)
if os.environ.get('DB_KEEP'):
    for k in json.load(open(os.environ['DB_KEEP'])):
        if k[0] == 'PCB_TRACK':
            keep[k[2]].add((round((k[3] + k[5]) / 2 / 1e4), round((k[4] + k[6]) / 2 / 1e4)))
T = [(t, sh(t.GetNetname()), t.GetLayer(), (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetWidth(), t.GetNet())
     for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetLength() > 0]
fix = set()
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        fix.add((sh(t.GetNetname()), t.GetPosition().x, t.GetPosition().y))
for f in b.GetFootprints():
    for p in f.Pads():
        fix.add((sh(p.GetNetname()), p.GetPosition().x, p.GetPosition().y))
at = collections.defaultdict(list)
for i, r in enumerate(T):
    at[(r[1], r[2], r[3])].append(i)
    at[(r[1], r[2], r[4])].append(i)
kept = lambda r: (round((r[3][0] + r[4][0]) / 2 / 1e4), round((r[3][1] + r[4][1]) / 2 / 1e4)) in keep[r[2]]


def dseg(px, py, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]
    t = max(0, min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)


dead, add, log = set(), [], []
for i0, r0 in enumerate(T):
    n, ly = r0[1], r0[2]
    if SKIP.search(n) or i0 in dead:
        continue
    for start, nxt in ((r0[3], r0[4]), (r0[4], r0[3])):
        h0 = math.atan2(nxt[1] - start[1], nxt[0] - start[0])
        cur, prev, dist, mid = nxt, i0, 0.0, []
        for _ in range(5):
            ids = at[(n, ly, cur)]
            if len(ids) != 2 or (n,) + cur in fix:
                break
            j = ids[0] if ids[1] == prev else ids[1]
            rj = T[j]
            if j in dead or rj[5] != r0[5]:
                break
            to = rj[4] if rj[3] == cur else rj[3]
            h = math.atan2(to[1] - cur[1], to[0] - cur[0])
            if not mid and abs(math.remainder(h - h0, 2 * math.pi)) < 1e-3:
                break
            dist += math.hypot(to[0] - cur[0], to[1] - cur[1]) / MM
            if dist > MAXLEN:
                break
            mid.append(j)
            cur, prev = to, j
            off = abs(-(cur[0] - nxt[0]) * math.sin(h0) + (cur[1] - nxt[1]) * math.cos(h0))
            fwd = (cur[0] - nxt[0]) * math.cos(h0) + (cur[1] - nxt[1]) * math.sin(h0)
            if len(mid) >= 2 and off < 3 and fwd > 0:
                if not any(kept(T[m]) for m in mid) and not any(m in dead for m in mid) \
                        and not any(dseg(bx * MM, by * MM, nxt, cur) < 0.3 * MM for bx, by in bans):
                    dead.update(mid)
                    add.append((nxt, cur, r0[5], ly, r0[6]))
                    log.append([n, b.GetLayerName(ly), nxt[0] / MM, nxt[1] / MM, cur[0] / MM, cur[1] / MM, round(dist, 3), len(mid)])
                break
for pa, pc, w, ly, net in add:
    s = pcbnew.PCB_TRACK(b)
    s.SetStart(pcbnew.VECTOR2I(*pa))
    s.SetEnd(pcbnew.VECTOR2I(*pc))
    s.SetWidth(w)
    s.SetLayer(ly)
    s.SetNet(net)
    b.Add(s)
for i in dead:
    b.Remove(T[i][0])
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(log, open(sys.argv[4], 'w'))
print('DEBUMP bumps removed', len(log), 'pieces', len(dead))
