import sys
import pcbnew
# layermark.py <in> <out>: un-mirror the inner-layer digits of the layer-number strip (b.cu stays mirrored)
b = pcbnew.LoadBoard(sys.argv[1])
cu = set(b.GetEnabledLayers().CuStack())
for d in b.GetDrawings():
    if d.GetClass() == 'PCB_TEXT' and d.GetLayer() in cu and d.GetText().strip() in list('12345678'):
        bb0 = d.GetBoundingBox().GetCenter()
        if d.IsMirrored() and d.GetLayer() != pcbnew.B_Cu:
            d.SetMirrored(False)
            bb1 = d.GetBoundingBox().GetCenter()
            d.Move(pcbnew.VECTOR2I(bb0.x - bb1.x, bb0.y - bb1.y))
        bb = d.GetBoundingBox()
        print('MARK', d.GetText(), d.GetLayerName(), d.IsMirrored(), round(bb.GetLeft() / 1e6, 2), round(bb.GetRight() / 1e6, 2))
pcbnew.SaveBoard(sys.argv[2], b)
