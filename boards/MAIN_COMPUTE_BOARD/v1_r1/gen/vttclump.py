import pcbnew, sys, collections
# remove the dead via and stub clump north of U22: items that were VTT_DDR in the reference board, inside the box
mm = pcbnew.ToMM
key = lambda t: (t.Type(), t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)
ref = pcbnew.LoadBoard(sys.argv[1]); old = collections.defaultdict(list)
for t in ref.GetTracks(): old[key(t)].append(t.GetNetname())
b = pcbnew.LoadBoard(sys.argv[2]); dead = []; chg = collections.Counter()
inb = lambda p: 92.4 < mm(p.x) < 96.8 and 124.7 < mm(p.y) < 126.95
for t in b.GetTracks():
    o = old.get(key(t))
    if o and t.GetNetname() not in o: chg[(o[0], t.GetNetname())] += 1
    if o and 'VTT_DDR' in o and inb(t.GetStart()) and inb(t.GetEnd()): dead.append(t)
print('net changes against reference', dict(chg), 'dead', len(dead), collections.Counter(t.GetNetname() for t in dead))
if len(sys.argv) > 3:
    for t in dead: b.Remove(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[3], b)
