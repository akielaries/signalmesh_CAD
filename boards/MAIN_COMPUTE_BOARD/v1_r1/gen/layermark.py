import sys

import pcbnew

# layer-order marker: the number of each copper layer etched on that layer, in a strip kept free of pours on
# every layer and with the solder mask opened on both sides. the first half reads from the front, the second
# half is mirrored to read from the back. usage: layermark.py <board> <x> <y> (top-left corner of the strip, mm)
PCB, X, Y = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
MM = 1e6
b = pcbnew.LoadBoard(PCB)
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
layers = [l for l in b.GetEnabledLayers().CuStack()]
PITCH, H = 2.25, 3.4
W = 1.6 * 2 + PITCH * (len(layers) - 1)
z = pcbnew.ZONE(b)
z.SetIsRuleArea(True)
z.SetDoNotAllowZoneFills(True)
z.SetDoNotAllowTracks(False)
z.SetDoNotAllowVias(False)
z.SetDoNotAllowPads(False)
z.SetDoNotAllowFootprints(False)
z.SetZoneName('LAYER_MARK')
z.SetLayerSet(pcbnew.LSET.AllCuMask())
o = z.Outline()
o.NewOutline()
for x, y in ((X, Y), (X + W, Y), (X + W, Y + H), (X, Y + H)):
    o.Append(int(x * MM), int(y * MM))
b.Add(z)
for i, ly in enumerate(layers):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(str(i + 1))
    t.SetLayer(ly)
    t.SetPosition(V(X + 1.6 + i * PITCH, Y + H / 2))
    t.SetTextSize(pcbnew.VECTOR2I(int(1.8 * MM), int(1.8 * MM)))
    t.SetTextThickness(int(0.3 * MM))
    t.SetMirrored(i >= len(layers) / 2)
    b.Add(t)
for mask in (pcbnew.F_Mask, pcbnew.B_Mask):
    r = pcbnew.PCB_SHAPE(b)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(V(X + 0.2, Y + 0.2))
    r.SetEnd(V(X + W - 0.2, Y + H - 0.2))
    r.SetLayer(mask)
    r.SetFilled(True)
    r.SetWidth(0)
    b.Add(r)
b.Save(PCB)
print('layer marker: %d numbers, strip %.1f x %.1f mm at %.1f,%.1f' % (len(layers), W, H, X, Y))
