import collections
import json
import math
import sys

import pcbnew

# vkink.py <board> <out.json>: list v shaped kinks on signal runs
# a kink is a vertex of an unbranched run (two same-width tracks, no via or pad) where the track turns 90 degrees
# or more, or a short detour where the run leaves its heading and comes back to it within MAXLEN mm
b = pcbnew.LoadBoard(sys.argv[1])
MM = 1e6
MAXLEN = 1.5
sh = lambda n: n.split('/')[-1]
T = [(sh(t.GetNetname()), t.GetLayerName(), (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetWidth())
     for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetLength() > 0]
fix = set()
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        fix.add((sh(t.GetNetname()), t.GetPosition().x, t.GetPosition().y))
for f in b.GetFootprints():
    for p in f.Pads():
        fix.add((sh(p.GetNetname()), p.GetPosition().x, p.GetPosition().y))
at = collections.defaultdict(list)
for i, (n, ly, a, c, w) in enumerate(T):
    at[(n, ly, a)].append(i)
    at[(n, ly, c)].append(i)


def heading(i, frm):
    n, ly, a, c, w = T[i]
    to = c if a == frm else a
    return math.atan2(to[1] - frm[1], to[0] - frm[0]), to


out = {'sharp': [], 'right': [], 'bump': []}
for (n, ly, p), ids in at.items():
    if len(ids) != 2 or (n,) + p in fix:
        continue
    h1, q1 = heading(ids[0], p)
    h2, q2 = heading(ids[1], p)
    # turn angle of the path q1 -> p -> q2: 0 is straight
    turn = abs(math.degrees(math.remainder(h2 - (h1 + math.pi), 2 * math.pi)))
    row = [n, ly, p[0] / MM, p[1] / MM, round(turn)]
    if turn > 95:
        out['sharp'].append(row)
    elif turn > 85:
        out['right'].append(row)
# bumps: walk runs, look for heading h, then deviation, then heading h again within MAXLEN
seen = set()
for i0 in range(len(T)):
    n, ly, a, c, w = T[i0]
    for start, nxt in ((a, c), (c, a)):
        ids = at[(n, ly, nxt)]
        if len(ids) != 2 or (n,) + nxt in fix:
            continue
        h0 = math.atan2(nxt[1] - start[1], nxt[0] - start[0])
        cur, prev, dist, pts = nxt, i0, 0.0, [nxt]
        for _ in range(4):
            ids = at[(n, ly, cur)]
            if len(ids) != 2 or (n,) + cur in fix:
                break
            j = ids[0] if ids[1] == prev else ids[1]
            h, to = heading(j, cur)
            if abs(math.remainder(h - h0, 2 * math.pi)) < 1e-3:
                if len(pts) > 1:
                    # lateral offset between the two parallel parts
                    off = abs(-(cur[0] - nxt[0]) * math.sin(h0) + (cur[1] - nxt[1]) * math.cos(h0)) / MM
                    key = (n, ly, min(nxt, cur), max(nxt, cur))
                    if off < 0.02 and key not in seen:
                        seen.add(key)
                        out['bump'].append([n, ly, nxt[0] / MM, nxt[1] / MM, cur[0] / MM, cur[1] / MM, round(dist, 3), len(pts) - 1])
                break
            dist += math.hypot(to[0] - cur[0], to[1] - cur[1]) / MM
            if dist > MAXLEN * 3:
                break
            cur, prev = to, j
            pts.append(cur)
json.dump(out, open(sys.argv[2], 'w'))
print('VKINK sharp', len(out['sharp']), 'right', len(out['right']), 'bump', len(out['bump']))
