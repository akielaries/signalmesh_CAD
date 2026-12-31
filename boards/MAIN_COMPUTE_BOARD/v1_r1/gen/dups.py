import sys, collections, math, re, json, pcbnew
# dups.py board [out.json]: survey of duplicate copper: identical segments, collinear overlaps, stacked vias,
# and closed loops (two routes between the same points) per net
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
POWER = re.compile(r'^(\+|-\d|GND|VTT|VREF|VADJ|VCC|VBUS|ETH_AVDD|ETH_VDDCR|P\dV|VCAP)')
segs = collections.defaultdict(list); vias = collections.defaultdict(list)
for t in b.GetTracks():
    n = t.GetNetname()
    if t.Type() == pcbnew.PCB_VIA_T: vias[n].append((t.GetPosition().x, t.GetPosition().y, t))
    elif t.GetClass() == 'PCB_TRACK': segs[n].append((t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetWidth(), t))
exact = []; over = []; stack = []; loops = {}
def onseg(p, s, tol):
    x0, y0, x1, y1 = s[1:5]; dx, dy = x1 - x0, y1 - y0; L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(p[0] - x0, p[1] - y0) <= tol
    t = ((p[0] - x0) * dx + (p[1] - y0) * dy) / L2
    if t < -1e-9 or t > 1 + 1e-9: return False
    return math.hypot(p[0] - x0 - t * dx, p[1] - y0 - t * dy) <= tol
for n, ss in segs.items():
    seen = {}
    for s in ss:
        k = (s[0],) + tuple(sorted([(s[1], s[2]), (s[3], s[4])]))
        if k in seen: exact.append((n, s))
        else: seen[k] = s
    by = collections.defaultdict(list)
    for s in ss: by[s[0]].append(s)
    for ly, L in by.items():
        L.sort(key=lambda s: min(s[1], s[3]))
        for i, a in enumerate(L):
            ax1 = max(a[1], a[3])
            for c in L[i + 1:]:
                if min(c[1], c[3]) > ax1: break
                if a is c: continue
                # collinear and overlapping over more than a track width
                cr = (a[3] - a[1]) * (c[4] - c[2]) - (a[4] - a[2]) * (c[3] - c[1])
                la = math.hypot(a[3] - a[1], a[4] - a[2]); lc = math.hypot(c[3] - c[1], c[4] - c[2])
                if la < 1000 or lc < 1000 or abs(cr) > 1e-4 * la * lc: continue
                sh, lg = (a, c) if la <= lc else (c, a)
                ins = [onseg((sh[1], sh[2]), lg, 2000), onseg((sh[3], sh[4]), lg, 2000)]
                if all(ins) and (sh, lg) != (lg, sh) and not (set([(sh[1], sh[2]), (sh[3], sh[4])]) == set([(lg[1], lg[2]), (lg[3], lg[4])])):
                    over.append((n, sh, lg))
    vs = vias.get(n, [])
for n, vs in vias.items():
    vs2 = sorted(vs, key=lambda v: v[:2])
    for a, c in zip(vs2, vs2[1:]):
        if math.hypot(a[0] - c[0], a[1] - c[1]) < 50000: stack.append((n, a))
# loops: union-find over end points (snapped), vias join layers, per net; an edge joining already-joined nodes closes a loop
for n, ss in segs.items():
    if POWER.search(n.split('/')[-1]): continue
    par = {}
    def find(x):
        while par.setdefault(x, x) != x: par[x] = par[par[x]]; x = par[x]
        return x
    for v in vias.get(n, []):
        for ly in range(0, 64): pass
    vset = {(v[0], v[1]) for v in vias.get(n, [])}
    node = lambda ly, x, y: ('v', x, y) if (x, y) in vset else (ly, x, y)
    cyc = []
    for s in ss:
        a, c = find(node(s[0], s[1], s[2])), find(node(s[0], s[3], s[4]))
        if a == c and (s[1], s[2]) != (s[3], s[4]): cyc.append(s)
        else: par[a] = c
    if cyc: loops[n] = cyc
P = lambda s: (b.GetLayerName(s[0])[:3], round(mm(s[1]), 2), round(mm(s[2]), 2), round(mm(s[3]), 2), round(mm(s[4]), 2))
print('identical segments', len(exact), collections.Counter(n.split('/')[-1] for n, _ in exact).most_common(12))
print('collinear overlaps', len(over), collections.Counter(n.split('/')[-1] for n, _, _ in over).most_common(12))
print('stacked vias', len(stack), [(n.split('/')[-1], round(mm(a[0]), 2), round(mm(a[1]), 2)) for n, a in stack][:10])
print('signal nets with loops', len(loops)); 
for n, c in sorted(loops.items()): print('  ', n.split('/')[-1], len(c), [P(s) for s in c][:3])
if len(sys.argv) > 2:
    json.dump({'exact': [s[6].m_Uuid.AsString() for _, s in exact], 'over': [s[6].m_Uuid.AsString() for _, s, _ in over], 'stack': [a[2].m_Uuid.AsString() for _, a in stack]}, open(sys.argv[2], 'w'))
