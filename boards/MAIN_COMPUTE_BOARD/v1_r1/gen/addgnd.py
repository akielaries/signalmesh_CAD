import sys

import pcbnew

# addgnd.py <board in> <board out>: ground pours on F.Cu and B.Cu, lowest priority, thermal pads
SRC, DST = sys.argv[1:3]
MM = 1000000
b = pcbnew.LoadBoard(SRC)
gnd = b.FindNet('GND')
bb = b.GetBoardEdgesBoundingBox()
for lay, name in ((pcbnew.F_Cu, 'GND_F'), (pcbnew.B_Cu, 'GND_B')):
    if any(z.GetZoneName() == name for z in b.Zones()):
        continue
    z = pcbnew.ZONE(b)
    z.SetLayer(lay)
    z.SetNet(gnd)
    z.SetZoneName(name)
    z.SetAssignedPriority(0)
    o = z.Outline()
    o.NewOutline()
    for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
        o.Append(x, y)
    z.SetLocalClearance(int(0.25 * MM))
    z.SetMinThickness(int(0.2 * MM))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(int(0.25 * MM))
    z.SetThermalReliefSpokeWidth(int(0.3 * MM))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetFillMode(pcbnew.ZONE_FILL_MODE_POLYGONS)
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(DST, b)
print('zones added')
