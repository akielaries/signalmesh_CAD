import collections
import heapq
import json
import math
import re
import sys

import pcbnew

# buslen.py <board> <out.json>: routed length pad to pad (shortest path along the tracks, stubs not counted) for
# the buses that need matching, with the via count on that path
b = pcbnew.LoadBoard(sys.argv[1])
MM = 1e6
sh = lambda n: n.split('/')[-1]
GROUPS = [('FMC data', r'^FMC_D\d+$', 'U100', 'U11'), ('FMC address', r'^FMC_A\d+$', 'U100', 'U11'), ('FMC control', r'^FMC_(N|CLK)', 'U100', 'U11'),
          ('QSPI', r'^QSPI_', 'U11', None), ('ULPI', r'^ULPI_(D\d|DIR|NXT|STP|CK)$', 'U11', None),
          ('DDR byte 0', r'^DDR_(DQ[0-7]|DM0|DQS0_[PN])$', 'U100', 'U21'), ('DDR byte 1', r'^DDR_(DQ([89]|1[0-5])|DM1|DQS1_[PN])$', 'U100', 'U21'),
          ('DDR addr/ctl', r'^DDR_(A\d+|BA\d|RAS_N|CAS_N|WE_N|CS_N|CKE|ODT|RESET_N|CK_[PN])$', 'U100', 'U21'),
          ('RMII', r'^ETH_(TXD\d|TX_EN|RXD\d|CRS_DV|REF_CLK)$', 'U11', None), ('SD', r'^SD_', 'U11', None)]
T = collections.defaultdict(list)
V = collections.defaultdict(list)
for t in b.GetTracks():
    n = sh(t.GetNetname())
    if t.Type() == pcbnew.PCB_VIA_T:
        V[n].append((t.GetPosition().x, t.GetPosition().y))
    else:
        T[n].append((t.GetLayer(), (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y), t.GetLength()))
P = collections.defaultdict(list)
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        P[sh(p.GetNetname())].append((f.GetReference(), p.GetNumber(), (p.GetPosition().x, p.GetPosition().y), [l for l in p.GetLayerSet().CuStack()],
                                     (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())))
out = {}
for name, pat, ra, rb in GROUPS:
    rows = []
    for n in sorted(T):
        if not re.search(pat, n):
            continue
        pads = P[n]
        pa = [p for p in pads if p[0] == ra]
        pb = [p for p in pads if (p[0] == rb if rb else p[0] != ra and not p[0].startswith(('R', 'C', 'TP')))]
        if not pb:
            pb = [p for p in pads if p[0] != ra]
        if not pa or not pb:
            continue
        adj = collections.defaultdict(list)
        for ly, a, c, L in T[n]:
            adj[(ly, a)].append(((ly, c), L, 0))
            adj[(ly, c)].append(((ly, a), L, 0))
        nodes = list(adj)
        for v in V[n]:
            here = [k for k in nodes if k[1] == v]
            for k1 in here:
                for k2 in here:
                    if k1 != k2:
                        adj[k1].append((k2, 0, 1))
        def attach(p):
            key = ('pad', p[0], p[1])
            for k in nodes:
                if k[0] in p[3] and p[4][0] <= k[1][0] <= p[4][2] and p[4][1] <= k[1][1] <= p[4][3]:
                    d = math.hypot(k[1][0] - p[2][0], k[1][1] - p[2][1])
                    adj[key].append((k, d, 0))
                    adj[k].append((key, d, 0))
            return key
        s = attach(pa[0])
        best = None
        for q in pb:
            e = attach(q)
            dist = {s: (0, 0)}
            cnt = 0
            pq = [(0, 0, 0, s)]
            while pq:
                d, nv, _, u = heapq.heappop(pq)
                if u == e:
                    break
                if d > dist[u][0]:
                    continue
                for w, L, dv in adj[u]:
                    if w not in dist or d + L < dist[w][0]:
                        dist[w] = (d + L, nv + dv)
                        cnt += 1
                        heapq.heappush(pq, (d + L, nv + dv, cnt, w))
            if e in dist and (best is None or dist[e][0] > best[0]):
                best = (dist[e][0], dist[e][1], q[0] + '.' + q[1])
        if best:
            rows.append([n, round(best[0] / MM, 2), best[1], best[2]])
    if rows:
        out[name] = rows
        ls = [r[1] for r in rows]
        lo, hi = min(rows, key=lambda r: r[1]), max(rows, key=lambda r: r[1])
        print('%-13s n=%2d  min %6.2f (%s)  max %6.2f (%s)  spread %6.2f  from %s' % (name, len(rows), lo[1], lo[0], hi[1], hi[0], hi[1] - lo[1], ra))
json.dump(out, open(sys.argv[2], 'w'), indent=1)
