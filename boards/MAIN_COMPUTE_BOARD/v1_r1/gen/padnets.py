import re
import sys

import pcbnew

# bring the board's pad nets for one footprint in line with a new schematic netlist (a pin swap), and remove
# every track and via of the nets that moved, so they can be routed again from their new pins.
# usage: padnets.py <in board> <out.net> <ref> <out board>
SRC, NET, REF, DST = sys.argv[1:5]
t = open(NET).read()
want = {}
for blk in re.split(r'\n\t\t\(net\b', t)[1:]:
    n = re.search(r'\(name "([^"]*)"\)', blk).group(1)
    for r, p in re.findall(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
        if r == REF:
            want[p] = n
b = pcbnew.LoadBoard(SRC)
f = b.FindFootprintByReference(REF)
moved = set()
changes = []
for p in f.Pads():
    n = want.get(p.GetNumber())
    if n is None or p.GetNetname() == n:
        continue
    old = p.GetNetname()
    ni = b.FindNet(n)
    if ni is None:
        ni = pcbnew.NETINFO_ITEM(b, n)
        b.Add(ni)
    p.SetNet(ni)
    changes.append((p.GetNumber(), old, n))
    for x in (old, n):
        if x and not x.startswith('unconnected'):
            moved.add(x)
gone = [x for x in b.Tracks() if x.GetNetname() in moved]
for x in gone:
    b.Remove(x)
b.Save(DST)
for c in changes:
    print('%s: %s -> %s' % c)
print('ripped %d items on %s' % (len(gone), sorted(moved)))
