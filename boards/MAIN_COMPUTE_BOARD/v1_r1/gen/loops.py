import sys, math, collections, re, json, pcbnew
# loops.py board [apply]: find closed loops on signal nets (two copper routes between the same points, including
# ones that close through a t-junction on a track body) and, with "apply", remove the costliest branch of each
# loop (length plus 4 mm per via). tracks are split at junctions so only the redundant part goes
b = pcbnew.LoadBoard(sys.argv[1]); APPLY = len(sys.argv) > 2
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP|VDD|AVDD)')
tracks = collections.defaultdict(list); vias = collections.defaultdict(list); pads = collections.defaultdict(list)
for t in b.GetTracks():
    n = t.GetNetname()
    if not n or POWER.search(n.split('/')[-1]): continue
    if t.Type() == pcbnew.PCB_VIA_T: vias[n].append(t)
    elif t.GetClass() == 'PCB_TRACK': tracks[n].append(t)
    else: tracks[n].append(None)          # arcs: leave the net alone
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname() in tracks: pads[p.GetNetname()].append(p)
SNAP = 3000
report = []; removed_len = 0.0; nfix = 0
reverted = []
if APPLY: b.BuildConnectivity(); C0 = b.GetConnectivity().GetUnconnectedCount(False)
for n, ts in sorted(tracks.items()):
    if None in ts or len(ts) < 3: continue
    # points that can split a track: every track end and via centre of the net
    pts = collections.defaultdict(list)
    for t in ts:
        for p in ((t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)): pts[t.GetLayer()].append(p)
    vpos = [(v.GetPosition().x, v.GetPosition().y) for v in vias[n]]
    sub = []                               # (track index, layer, p, q)
    for i, t in enumerate(ts):
        s, e = (t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y); dx, dy = e[0] - s[0], e[1] - s[1]; L2 = dx * dx + dy * dy
        if L2 == 0: continue
        cut = {0.0: s, 1.0: e}
        for p in pts[t.GetLayer()] + vpos:
            k = ((p[0] - s[0]) * dx + (p[1] - s[1]) * dy) / L2
            if 0.0005 < k < 0.9995 and math.hypot(p[0] - s[0] - k * dx, p[1] - s[1] - k * dy) <= max(SNAP, t.GetWidth() * 0.25):
                if all(abs(k - k2) * math.sqrt(L2) > SNAP for k2 in cut): cut[k] = (int(round(s[0] + k * dx)), int(round(s[1] + k * dy)))
        ks = sorted(cut)
        for a, c in zip(ks, ks[1:]): sub.append((i, t.GetLayer(), cut[a], cut[c]))
    # nodes: snapped points per layer; vias and pads merge layers
    par = {}
    def find(x):
        par.setdefault(x, x)
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    def key(ly, p): return (ly, int(round(p[0] / SNAP)), int(round(p[1] / SNAP)))
    lays = {t.GetLayer() for t in ts}
    # snap neighbours: points within SNAP on a layer share a node
    grid = collections.defaultdict(list)
    for _, ly, p, q in sub:
        for x in (p, q): grid[(ly, x[0] // 20000, x[1] // 20000)].append(x)
    def node(ly, p):
        best = None
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                for x in grid.get((ly, p[0] // 20000 + gx, p[1] // 20000 + gy), ()):
                    if abs(x[0] - p[0]) <= SNAP and abs(x[1] - p[1]) <= SNAP and (best is None or x < best): best = x
        return find(('n', ly) + (best or p))
    special = set()
    for v in vias[n]:
        p = (v.GetPosition().x, v.GetPosition().y); r = v.GetWidth(pcbnew.F_Cu) / 2; ids = []
        for _, ly, a, c in sub:
            for x in (a, c):
                if math.hypot(x[0] - p[0], x[1] - p[1]) <= r * 0.6: ids.append(node(ly, x))
        root = find(('v',) + p)
        for i_ in ids: par[find(i_)] = root
        special.add(('v',) + p)
    for pd in pads[n]:
        bb = pd.GetBoundingBox(); root = find(('p', pd.GetPosition().x, pd.GetPosition().y, id(pd)))
        for _, ly, a, c in sub:
            if not pd.IsOnLayer(ly): continue
            for x in (a, c):
                if bb.Contains(pcbnew.VECTOR2I(x[0], x[1])): par[find(node(ly, x))] = find(root)
        special.add(('p', pd.GetPosition().x, pd.GetPosition().y, id(pd)))
    spec = {find(x) for x in special}
    edges = [(find(node(ly, p)), find(node(ly, q)), math.hypot(q[0] - p[0], q[1] - p[1]), k) for k, (i, ly, p, q) in enumerate(sub)]
    edges = [e for e in edges if e[0] != e[1]]
    gone = set()
    while True:
        adj = collections.defaultdict(list)
        for u, v, L, k in edges:
            if k in gone: continue
            adj[u].append((v, k, L)); adj[v].append((u, k, L))
        # edges on a cycle = non-bridges (iterative dfs lowlink)
        idx = {}; low = {}; onc = set(); c = 0
        for root in list(adj):
            if root in idx: continue
            stack = [(root, None, iter(adj[root]))]; idx[root] = low[root] = c; c += 1
            while stack:
                u, pe, it = stack[-1]
                for v, k, L in it:
                    if k == pe: continue
                    if v not in idx:
                        idx[v] = low[v] = c; c += 1; stack.append((v, k, iter(adj[v]))); break
                    low[u] = min(low[u], idx[v])
                else:
                    stack.pop()
                    if stack:
                        pu = stack[-1][0]; low[pu] = min(low[pu], low[u])
        cyc = {k for u, v, L, k in edges if k not in gone and not (low[v] > idx[u] or low[u] > idx[v]) }
        # bridge test above is approximate for non tree edges; confirm with a direct check
        def connected_without(k0):
            u0, v0 = next((u, v) for u, v, L, k in edges if k == k0); seen = {u0}; st = [u0]
            while st:
                x = st.pop()
                for y, k, L in adj[x]:
                    if k != k0 and y not in seen: seen.add(y); st.append(y)
            return v0 in seen
        cyc = {k for k in cyc if connected_without(k)}
        if not cyc: break
        # chains of cycle edges between junctions (degree in the cycle graph != 2, or a pad)
        cadj = collections.defaultdict(list)
        for u, v, L, k in edges:
            if k in cyc: cadj[u].append((v, k, L)); cadj[v].append((u, k, L))
        ends = {u for u in cadj if len(cadj[u]) != 2 or u in spec and find(u) in {find(x) for x in special if x[0] == 'p'}}
        if not ends: ends = {next(iter(cadj))}
        best = None; seenk = set()
        for u in ends:
            for v, k, L in cadj[u]:
                if k in seenk: continue
                chain = [k]; cost = L; cur = v; prev = k; nv = 0
                while cur not in ends:
                    if cur in spec: nv += 1
                    nx = [(w, k2, L2) for w, k2, L2 in cadj[cur] if k2 != prev]
                    if not nx: break
                    w, k2, L2 = nx[0]; chain.append(k2); cost += L2; prev = k2; cur = w
                seenk.update(chain)
                score = cost + nv * 4e6
                if best is None or score > best[0]: best = (score, chain, cost, nv)
        gone.update(best[1]); removed_len += best[2] / 1e6; nfix += 1
        p0 = sub[best[1][0]][2]; report.append((n.split('/')[-1], round(best[2] / 1e6, 2), best[3], round(p0[0] / 1e6, 1), round(p0[1] / 1e6, 1)))
    if not gone or not APPLY: continue
    # rebuild the tracks that lost parts; drop vias left with no kept edge
    bytrack = collections.defaultdict(list)
    added = []; taken = []
    for k, (i, ly, p, q) in enumerate(sub): bytrack[i].append((k, p, q))
    for i, parts in bytrack.items():
        if not any(k in gone for k, _, _ in parts): continue
        t = ts[i]; runs = []; cur = None
        for k, p, q in parts:
            if k in gone: cur = None; continue
            if cur is None: cur = [p, q]; runs.append(cur)
            else: cur[1] = q
        for r in runs:
            y = pcbnew.PCB_TRACK(b); y.SetStart(pcbnew.VECTOR2I(r[0][0], r[0][1])); y.SetEnd(pcbnew.VECTOR2I(r[1][0], r[1][1])); y.SetWidth(t.GetWidth()); y.SetLayer(t.GetLayer()); y.SetNet(t.GetNet()); b.Add(y); added.append(y)
        b.Remove(t); taken.append(t)
    # the board's own connectivity decides: a net that opens gets its copper back
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > C0:
        for y in added: b.Remove(y)
        for t in taken: b.Add(t)
        b.BuildConnectivity(); reverted.append(n.split('/')[-1])
print('loops', nfix, 'removed mm', round(removed_len, 1), 'reverted nets', reverted); print(report[:60])
if APPLY: pcbnew.SaveBoard(sys.argv[1], b)
