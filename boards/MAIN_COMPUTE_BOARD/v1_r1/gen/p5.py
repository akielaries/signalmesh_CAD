import math
import sys

import pcbnew

# p5.py <in> <out>: local +5V pour on In2 at the buck converters, then drop the +5V copper it replaces
SRC, DST = sys.argv[1:3]
MM = 1000000
X0, Y0, X1, Y1 = 92.6, 108.7, 99.0, 117.6
b = pcbnew.LoadBoard(SRC)
net = b.FindNet('+5V')
nc = net.GetNetCode()
z = pcbnew.ZONE(b)
z.SetLayer(pcbnew.In2_Cu)
z.SetNet(net)
z.SetZoneName('+5V_BUCK')
z.SetAssignedPriority(1)
o = z.Outline()
o.NewOutline()
for x, y in ((X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)):
    o.Append(int(x * MM), int(y * MM))
z.SetLocalClearance(int(0.2 * MM))
z.SetMinThickness(int(0.2 * MM))
z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
b.Add(z)
tracks = [t for t in b.GetTracks() if t.GetNetCode() == nc]
segs = [(t, t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y, t.GetWidth(), t.GetLength()) for t in tracks if t.Type() != pcbnew.PCB_VIA_T]
vias = [(t, t.GetPosition().x, t.GetPosition().y) for t in tracks if t.Type() == pcbnew.PCB_VIA_T]
pads = [p for p in b.GetPads() if p.GetNetCode() == nc]
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
c0 = b.GetConnectivity().GetUnconnectedCount(False)
poly = z.GetFilledPolysList(pcbnew.In2_Cu)
inbox = lambda x, y: X0 * MM - MM <= x <= X1 * MM + MM and Y0 * MM - MM <= y <= Y1 * MM + MM
onpad = lambda x, y, lay: any(p.IsOnLayer(lay) and p.HitTest(pcbnew.VECTOR2I(x, y)) for p in pads)
rm = 0
# buried in2 tracks first, then outer-layer jumpers that do not start on a pad, longest first
cand = [s for s in segs if s[1] == pcbnew.In2_Cu and all(poly.Contains(pcbnew.VECTOR2I(s[2] + (s[4] - s[2]) * i // 4, s[3] + (s[5] - s[3]) * i // 4), -1, s[6] // 2) for i in range(5))]
cand += sorted([s for s in segs if s[1] != pcbnew.In2_Cu and inbox(s[2], s[3]) and inbox(s[4], s[5]) and not onpad(s[2], s[3], s[1]) and not onpad(s[4], s[5], s[1])], key=lambda s: -s[7])
for s in cand:
    b.Remove(s[0])
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0:
        b.Add(s[0])
    else:
        rm += 1
# vias that no longer join a track or pad on any layer but the pour
left = [s for s in segs if s[0].GetParentGroup() is not None or True]
b.BuildConnectivity()
live = [(t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y) for t in b.GetTracks() if t.GetNetCode() == nc and t.Type() != pcbnew.PCB_VIA_T]
rv = 0
for v, x, y in vias:
    if not inbox(x, y):
        continue
    r = v.GetWidth(pcbnew.F_Cu) / 2
    touch = any(min(math.hypot(a - x, c - y), math.hypot(d - x, e - y)) < r for lay, a, c, d, e in live)
    if touch or onpad(x, y, pcbnew.F_Cu) or onpad(x, y, pcbnew.B_Cu):
        continue
    b.Remove(v)
    b.BuildConnectivity()
    if b.GetConnectivity().GetUnconnectedCount(False) > c0:
        b.Add(v)
    else:
        rv += 1
b.BuildConnectivity()
print('open before', c0, 'after', b.GetConnectivity().GetUnconnectedCount(False), 'tracks removed', rm, 'vias removed', rv)
pcbnew.SaveBoard(DST, b)
