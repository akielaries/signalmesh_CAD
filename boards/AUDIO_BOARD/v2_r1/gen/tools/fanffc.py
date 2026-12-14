import sys

import pcbnew

# planned fan-out for the fine-pitch cable connectors: every signal net on a connector pad is ripped, then each
# pad gets a short straight stub pointing into the board, so the pads leave as a parallel bundle and no net
# can wall in its neighbour. prints the ripped nets for re-routing. usage: fanffc.py <board> <ref> ...
PCB, REFS = sys.argv[1], sys.argv[2:]
MM = 1e6
STUB = 0.7
b = pcbnew.LoadBoard(PCB)
RAIL = lambda n: n == '' or 'GND' in n or '5V' in n or '12V' in n or n.startswith('unconnected')
nets = set()
stubs = []
for ref in REFS:
    f = b.FindFootprintByReference(ref)
    c = f.GetCourtyard(pcbnew.F_CrtYd).BBox().GetCenter()
    pads = [p for p in f.Pads() if p.GetNumber().isdigit()]
    xs = {p.GetPosition().x for p in pads}
    along_y = len(xs) == 1                      # pads in a column: stubs run along x
    for p in pads:
        n = p.GetNetname()
        if RAIL(n):
            continue
        nets.add(n)
        bb = p.GetBoundingBox()
        q = p.GetPosition()
        if along_y:
            s = 1 if q.x > c.x else -1
            end = ((bb.GetRight() if s > 0 else bb.GetLeft()) + int(s * STUB * MM), q.y)
        else:
            s = 1 if q.y > c.y else -1
            end = (q.x, (bb.GetBottom() if s > 0 else bb.GetTop()) + int(s * STUB * MM))
        stubs.append((p, end))
kill = [t for t in b.Tracks() if t.GetNetname() in nets]
for t in kill:
    b.Remove(t)
for p, end in stubs:
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(p.GetPosition())
    t.SetEnd(pcbnew.VECTOR2I(int(end[0]), int(end[1])))
    t.SetWidth(int(0.2 * MM))
    t.SetLayer(pcbnew.F_Cu)
    t.SetNet(p.GetNet())
    b.Add(t)
b.Save(PCB)
print(' '.join(sorted(nets)))
print('ripped %d items on %d nets, %d stubs' % (len(kill), len(nets), len(stubs)), file=sys.stderr)
