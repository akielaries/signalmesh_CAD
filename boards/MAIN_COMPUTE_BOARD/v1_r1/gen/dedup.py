import sys, collections, math, pcbnew
# dedup.py board: remove copper that lies entirely on other copper of the same net and layer: identical
# segments (the widest stays), segments inside a longer collinear one that is at least as wide, zero-length
# segments. nothing is moved, so connections stay as they are
b = pcbnew.LoadBoard(sys.argv[1]); total = collections.Counter(); nets = set()
def inside(p, s, tol=2000):
    x0, y0, x1, y1 = s[1:5]; dx, dy = x1 - x0, y1 - y0; L2 = dx * dx + dy * dy
    t = ((p[0] - x0) * dx + (p[1] - y0) * dy) / L2
    return -1e-9 <= t <= 1 + 1e-9 and math.hypot(p[0] - x0 - t * dx, p[1] - y0 - t * dy) <= tol
while True:
    segs = collections.defaultdict(list)
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_TRACK': segs[(t.GetNetname(), t.GetLayer())].append((t.GetWidth(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t))
    kill = {}
    for (n, ly), L in segs.items():
        ends = collections.Counter(p for s in L for p in ((s[1], s[2]), (s[3], s[4])))
        for s in L:
            if (s[1], s[2]) == (s[3], s[4]) and ends[(s[1], s[2])] > 2: kill[id(s)] = (s, 'zero', n)
        L = [s for s in L if id(s) not in kill and (s[1], s[2]) != (s[3], s[4])]
        L.sort(key=lambda s: -math.hypot(s[3] - s[1], s[4] - s[2]) * 1e3 - s[0])
        cells = collections.defaultdict(list); C = 2000000
        for big in L:
            # is this one covered by a longer or equal, at least as wide segment already kept
            cand = cells.get((big[1] // C, big[2] // C), ())
            hit = None
            for k in cand:
                if k[0] >= big[0] and inside((big[1], big[2]), k) and inside((big[3], big[4]), k): hit = k; break
            if hit:
                same = {(big[1], big[2]), (big[3], big[4])} == {(hit[1], hit[2]), (hit[3], hit[4])}
                kill[id(big)] = (big, 'identical' if same else 'covered', n); continue
            x0, x1 = sorted((big[1], big[3])); y0, y1 = sorted((big[2], big[4]))
            for cx in range(x0 // C, x1 // C + 1):
                for cy in range(y0 // C, y1 // C + 1): cells[(cx, cy)].append(big)
    if not kill: break
    for s, why, n in kill.values(): b.Remove(s[5]); total[why] += 1; nets.add(n.split('/')[-1])
pcbnew.SaveBoard(sys.argv[1], b)
print('removed', dict(total), 'on', len(nets), 'nets')
