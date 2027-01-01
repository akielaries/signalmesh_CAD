import collections
import json
import math
import os
import re
import sys

import pcbnew

# snapends.py <in> <out> <bans.json> <changes.json>: make track ends meet exactly
# a lone end inside a same-net via, or touching another track end, is moved onto that point: along its own
# axis when the point is on it, else with a short 45 degree leg so every angle stays 0/45/90
# a joint of two tracks buried off-centre in a via is treated the same way, one track at a time
# coupled pairs are left alone
b = pcbnew.LoadBoard(sys.argv[1])
bans = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else []
sh = lambda n: n.split('/')[-1]
names = {sh(n.GetNetname()) for n in b.GetNetInfo().NetsByName().values()}


def is_pair(n):
    for a, c in (('_P', '_N'), ('_N', '_P'), ('P', 'N'), ('N', 'P'), ('_DP', '_DM'), ('_DM', '_DP'), ('DP', 'DM'), ('DM', 'DP'), ('+', '-'), ('-', '+')):
        m = re.match(r'^(.*)' + re.escape(a) + r'(\d*)$', n)
        if m and m.group(1) + c + m.group(2) in names:
            return True
    return False


banned = lambda x, y: any(math.hypot(x / 1e6 - bx, y / 1e6 - by) < 0.4 for bx, by in bans)
tr = collections.defaultdict(list)
vi = collections.defaultdict(list)
for t in b.GetTracks():
    n = sh(t.GetNetname())
    if t.Type() == pcbnew.PCB_VIA_T:
        vi[n].append((t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu)))
    elif t.GetClass() == 'PCB_TRACK':
        tr[n].append(t)
pads = collections.defaultdict(set)
for p in b.GetPads():
    pads[sh(p.GetNetname())].add((p.GetPosition().x, p.GetPosition().y))
changes = []
skipped = collections.Counter()
new = []


def retarget(t, side, C, kind):
    # move end `side` (0 start, 1 end) of track t onto point C
    A = t.GetEnd() if side == 0 else t.GetStart()
    E = t.GetStart() if side == 0 else t.GetEnd()
    ax, ay, ex, ey = A.x, A.y, E.x, E.y
    L = math.hypot(ex - ax, ey - ay)
    if L < 1000:
        skipped['zero'] += 1
        return False
    dx, dy = (ex - ax) / L, (ey - ay) / L
    tt = (C[0] - ax) * dx + (C[1] - ay) * dy
    fx, fy = ax + tt * dx, ay + tt * dy
    p = math.hypot(C[0] - fx, C[1] - fy)
    if p <= 1500:
        if tt < 20000:
            skipped['short'] += 1
            return False
        K = None
    else:
        if tt - p < 30000:
            skipped['short'] += 1
            return False
        K = (int(round(ax + (tt - p) * dx)), int(round(ay + (tt - p) * dy)))
    setp = t.SetStart if side == 0 else t.SetEnd
    if K is None:
        setp(pcbnew.VECTOR2I(C[0], C[1]))
    else:
        setp(pcbnew.VECTOR2I(K[0], K[1]))
        s = pcbnew.PCB_TRACK(b)
        s.SetStart(pcbnew.VECTOR2I(K[0], K[1]))
        s.SetEnd(pcbnew.VECTOR2I(C[0], C[1]))
        s.SetWidth(t.GetWidth())
        s.SetLayer(t.GetLayer())
        s.SetNet(t.GetNet())
        new.append(s)
    changes.append((kind, sh(t.GetNetname()), t.GetLayerName(), ex / 1e6, ey / 1e6, C[0] / 1e6, C[1] / 1e6, round(p / 1e6, 4)))
    return True


for n, segs in tr.items():
    if is_pair(n):
        continue
    ends = collections.defaultdict(list)
    for t in segs:
        ends[(t.GetLayer(), t.GetStart().x, t.GetStart().y)].append((t, 0))
        ends[(t.GetLayer(), t.GetEnd().x, t.GetEnd().y)].append((t, 1))
    vset = {(x, y) for x, y, w in vi[n]}
    done = set()
    for (ly, x, y), own in list(ends.items()):
        if (x, y) in vset or (x, y) in pads[n] or banned(x, y):
            continue
        # via close by
        best = None
        for vx, vy, vw in vi[n]:
            d = math.hypot(x - vx, y - vy)
            lim = vw / 2 + own[0][0].GetWidth() / 2 if len(own) == 1 else vw / 2
            if d < lim and (best is None or d < best[0]):
                best = (d, vx, vy)
        if best:
            C = (best[1], best[2])
            # a track that already runs from this joint to the via centre makes the joint a real corner
            if any(((t.GetEnd() if s == 0 else t.GetStart()).x, (t.GetEnd() if s == 0 else t.GetStart()).y) == C for t, s in own):
                continue
            if len(own) > 2:
                skipped['branch'] += 1
                continue
            for t, s in own:
                retarget(t, s, C, 'via' if len(own) == 1 else 'jogv')
            continue
        if len(own) != 1 or (ly, x, y) in done:
            continue
        t, s = own[0]
        # another end close by
        for (l2, x2, y2), o2 in ends.items():
            if l2 != ly or (x2, y2) == (x, y):
                continue
            d = math.hypot(x - x2, y - y2)
            if d < (t.GetWidth() + o2[0][0].GetWidth()) / 2 and all(q[0] is not t for q in o2):
                if retarget(t, s, (x2, y2), 'end'):
                    done.add((l2, x2, y2))
                break
for s in new:
    b.Add(s)
pcbnew.SaveBoard(sys.argv[2], b)
json.dump(changes, open(sys.argv[4], 'w'))
print('SNAP changes', len(changes), dict(collections.Counter(c[0] for c in changes)), 'skipped', dict(skipped), 'bans', len(bans))
