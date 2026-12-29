import sys, math, pcbnew
# pg_1v8 ran twice between the fpga side and U12: drop the redundant branch that crosses the fmc channel on In5 and
# rides the stm32 north edge on F, by cutting one segment and pruning back to the next junction on both sides
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
NET = 'PG_1V8'
items = [t for t in b.GetTracks() if t.GetNetname().split('/')[-1] == NET]
pads = [(mm(p.GetPosition().x), mm(p.GetPosition().y), [b.GetLayerName(l) for l in p.GetLayerSet().CuStack()], mm(max(p.GetSize().x, p.GetSize().y)) / 2)
        for f in b.GetFootprints() for p in f.Pads() if p.GetNetname().split('/')[-1] == NET]
def ends(t): return [(mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y))]
def pseg(p, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; L = dx * dx + dy * dy
    u = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)
def held(t, p, live):
    # is this end of track t attached to anything else on its layer
    ly = t.GetLayerName()
    for q in pads:
        if ly in q[2] and math.hypot(p[0] - q[0], p[1] - q[1]) < q[3]: return True
    for o in live:
        if o is t: continue
        if o.Type() == pcbnew.PCB_VIA_T:
            if math.hypot(p[0] - mm(o.GetPosition().x), p[1] - mm(o.GetPosition().y)) < 0.2: return True
        elif o.GetLayerName() == ly and pseg(p, *ends(o)) < 0.02: return True
    return False
live = list(items)
seed = [t for t in live if t.Type() != pcbnew.PCB_VIA_T and t.GetLayerName() == 'In5.Cu' and abs(mm(t.GetStart().y) - 94.02) < 0.01 and abs(mm(t.GetEnd().y) - 94.02) < 0.01]
assert len(seed) == 1
dead = [seed[0]]; live.remove(seed[0])
while True:
    kill = []
    for t in live:
        # only the branch east of the fpga west side is in scope
        if mm(t.GetPosition().x) < 100.6 or (t.Type() != pcbnew.PCB_VIA_T and min(mm(t.GetStart().x), mm(t.GetEnd().x)) < 100.6): continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = (mm(t.GetPosition().x), mm(t.GetPosition().y))
            n = sum(1 for o in live if o.Type() != pcbnew.PCB_VIA_T and pseg(p, *ends(o)) < 0.2)
            onpad = any(math.hypot(p[0] - q[0], p[1] - q[1]) < q[3] for q in pads)
            if n + onpad < 2: kill.append(t)
        elif not all(held(t, p, live) for p in ends(t)): kill.append(t)
    if not kill: break
    for t in kill: live.remove(t); dead.append(t)
for t in dead:
    e = ends(t) if t.Type() != pcbnew.PCB_VIA_T else [(mm(t.GetPosition().x), mm(t.GetPosition().y))] * 2
    print('  rm', 'via' if t.Type() == pcbnew.PCB_VIA_T else t.GetLayerName(), '%.2f %.2f %.2f %.2f' % (e[0] + e[1]))
print('removed', len(dead), 'of', len(items))
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[2], b)
