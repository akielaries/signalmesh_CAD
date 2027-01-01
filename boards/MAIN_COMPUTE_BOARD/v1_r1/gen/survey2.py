import collections
import json
import math
import re
import sys

import pcbnew

# survey2.py <board> <out.json>: count the patterns the owner listed on 2026-12-31
# offc: track end inside a same-net via but off its centre
# jogv: joint of two tracks buried inside a via, off its centre
# offe: track end touching another same-net track end without sharing the point
# offt: track end on the body of a same-net track but off its axis
# stair: unbranched run with 3 or more short segments in a row
# hop: short track between two vias whose other tracks share a layer
# vpair: same-net vias closer than 1 mm
# vfat: via sitting inside a track wider than itself
# wvia: width change across a via on the same layer
b = pcbnew.LoadBoard(sys.argv[1])
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|12V|VDD|AVDD)')
PAIR = re.compile(r'(_[NP]|[NP]|_DP|_DM|DP|DM)\d*$')
sh = lambda n: n.split('/')[-1]
tr = collections.defaultdict(list)
vi = collections.defaultdict(list)
for t in b.GetTracks():
    n = sh(t.GetNetname())
    if t.Type() == pcbnew.PCB_VIA_T:
        vi[n].append((t.GetPosition().x, t.GetPosition().y, t.GetWidth(pcbnew.F_Cu)))
    elif t.GetClass() == 'PCB_TRACK':
        tr[n].append((t.GetLayerName(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetWidth()))
pads = collections.defaultdict(list)
for p in b.GetPads():
    pads[sh(p.GetNetname())].append((p.GetPosition().x, p.GetPosition().y, p))


def dseg(px, py, s):
    ax, ay, bx, by = s[1:5]
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.hypot(px - ax, py - ay), 0.0
    u = ((px - ax) * dx + (py - ay) * dy) / L2
    uc = max(0.0, min(1.0, u))
    return math.hypot(px - ax - uc * dx, py - ay - uc * dy), u


out = collections.defaultdict(list)
mm = lambda v: round(v / 1e6, 4)
for n, segs in tr.items():
    ends = collections.defaultdict(list)
    for i, s in enumerate(segs):
        ends[(s[0], s[1], s[2])].append(i)
        ends[(s[0], s[3], s[4])].append(i)
    vset = {(x, y) for x, y, w in vi[n]}
    pset = {(x, y) for x, y, p in pads[n]}
    for (ly, x, y), own in ends.items():
        for vx, vy, vw in vi[n]:
            d = math.hypot(x - vx, y - vy)
            if 1000 < d < vw / 2 + segs[own[0]][5] / 2 and len(own) == 1 and (x, y) not in pset:
                out['offc'].append((n, ly, mm(x), mm(y), mm(d), mm(vx), mm(vy)))
            elif 1000 < d < vw / 2 and len(own) > 1:
                out['jogv'].append((n, ly, mm(x), mm(y), mm(d), mm(vx), mm(vy)))
        if (x, y) in vset or (x, y) in pset:
            continue
        if len(own) > 1:
            continue
        hit = False
        for j, s in enumerate(segs):
            if j in own or s[0] != ly:
                continue
            for ex, ey in ((s[1], s[2]), (s[3], s[4])):
                d = math.hypot(x - ex, y - ey)
                if 0 < d < (s[5] + segs[own[0]][5]) / 2:
                    out['offe'].append((n, ly, mm(x), mm(y), mm(d)))
                    hit = True
                    break
            if hit:
                break
            d, u = dseg(x, y, s)
            if 0 < u < 1 and 1000 < d < (s[5] + segs[own[0]][5]) / 2:
                out['offt'].append((n, ly, mm(x), mm(y), mm(d)))
                hit = True
                break
    # unbranched runs
    deg = {k: len(v) + (1 if (k[1], k[2]) in vset or (k[1], k[2]) in pset else 0) for k, v in ends.items()}
    used = set()
    for i0 in range(len(segs)):
        if i0 in used:
            continue
        run = [i0]
        used.add(i0)
        for side in (0, 1):
            s = segs[i0]
            k = (s[0], s[1], s[2]) if side == 0 else (s[0], s[3], s[4])
            cur = i0
            while deg[k] == 2 and len(ends[k]) == 2:
                nx = ends[k][0] if ends[k][1] == cur else ends[k][1]
                if nx in used:
                    break
                used.add(nx)
                run.append(nx) if side else run.insert(0, nx)
                s2 = segs[nx]
                k = (s2[0], s2[3], s2[4]) if (s2[0], s2[1], s2[2]) == k else (s2[0], s2[1], s2[2])
                cur = nx
        lens = [math.hypot(segs[i][3] - segs[i][1], segs[i][4] - segs[i][2]) for i in run]
        c = 0
        best = 0
        for L in lens[1:-1]:
            c = c + 1 if L < 1200000 else 0
            best = max(best, c)
        if best >= 3 and not PAIR.search(n):
            s = segs[run[len(run) // 2]]
            out['stair'].append((n, s[0], mm(s[1]), mm(s[2]), best, len(run)))
        # hop: whole run between two vias and short
        s0, s1 = segs[run[0]], segs[run[-1]]
        tot = sum(lens)
        pts = [(s0[1], s0[2]), (s0[3], s0[4]), (s1[1], s1[2]), (s1[3], s1[4])]
        ev = [p for p in pts if p in vset]
        if len(set(ev)) == 2 and tot < 3000000 and not POWER.match(n):
            ly = s0[0]
            oth = []
            for p in set(ev):
                oth.append({l for (l, x, y), o in ends.items() if (x, y) == p and l != ly})
            com = oth[0] & oth[1]
            if com:
                out['hop'].append((n, ly, mm(s0[1]), mm(s0[2]), mm(tot), sorted(com)))
    vs = vi[n]
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            d = math.hypot(vs[i][0] - vs[j][0], vs[i][1] - vs[j][1])
            if d < 1000000:
                out['vpair'].append((n, mm(vs[i][0]), mm(vs[i][1]), mm(vs[j][0]), mm(vs[j][1]), mm(d)))
    for vx, vy, vw in vs:
        wl = collections.defaultdict(set)
        for s in segs:
            if (s[1], s[2]) == (vx, vy) or (s[3], s[4]) == (vx, vy):
                wl[s[0]].add(s[5])
            elif s[5] > vw:
                d, u = dseg(vx, vy, s)
                if d < s[5] / 2:
                    out['vfat'].append((n, s[0], mm(vx), mm(vy), mm(s[5])))
        for ly, ws in wl.items():
            if len(ws) > 1:
                out['wvia'].append((n, ly, mm(vx), mm(vy), sorted(mm(w) for w in ws)))
        for s in segs:
            if ((s[1], s[2]) == (vx, vy) or (s[3], s[4]) == (vx, vy)) and s[5] > vw:
                out['vfat'].append((n, s[0], mm(vx), mm(vy), mm(s[5])))
out['vfat'] = sorted(set(out['vfat']))
json.dump(out, open(sys.argv[2], 'w'))
for k, v in sorted(out.items()):
    sig = sum(1 for e in v if not POWER.match(e[0]))
    print('SURVEY', k, len(v), 'signal', sig, 'power', len(v) - sig)
